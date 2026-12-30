"""Follow rollouts in binary mode. Only numeric usage and routing metadata survive parsing."""

import hashlib
import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


def digest(value):
    return hashlib.sha256(str(value).encode("utf-8", "replace")).hexdigest()[:16]


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc).timestamp()


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def model_name(value):
    if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9][\w.-]{0,79}", value, re.ASCII):
        return value
    return "unknown"


@dataclass
class Sample:
    sid: str
    key: str
    time: float
    model: str
    agent: bool
    compact: bool
    source: str
    input: int
    cached: int | None
    output: int | None
    reasoning: int | None
    writes: int | None

    @property
    def ratio(self):
        return self.cached / self.input if self.input and self.cached is not None else None

    @property
    def uncached(self):
        return None if self.cached is None else self.input - self.cached


def usage(u):
    counters = [u["input_tokens"], u.get("cached_input_tokens"), u.get("output_tokens"),
                u.get("reasoning_output_tokens"), u.get("cache_write_input_tokens")]
    if any(type(v) is not int or not 0 <= v <= 2**63-1 for v in counters if v is not None):
        raise ValueError("invalid counter")
    if counters[0] is None or (counters[1] or 0) > counters[0]:
        raise ValueError("invalid input")
    return counters


@dataclass
class Tail:
    sid: str
    offset: int = 0
    identity: tuple = ()
    modified: int = 0
    agent: bool = False
    model: str = "unknown"
    compact: bool = False
    modern: bool = False
    last_total: list | None = None
    bad: int = 0
    samples: list = field(default_factory=list)
    seen: set = field(default_factory=set)
    uuid: str | None = None

    def parse(self, line):
        # Skip large message/tool bodies before decoding the usual Codex envelope.
        if line.startswith(b'{"timestamp":') and b'"type":"response_item"' in line[:90]:
            return
        row = json.loads(line)
        kind, p = row.get("type"), row.get("payload")
        if not isinstance(p, dict):
            return
        if kind == "session_meta":
            sid = p.get("id")
            if isinstance(sid, str) and sid:
                if self.sid != digest(sid):
                    self.samples.clear()
                    self.seen.clear()
                    self.last_total = None
                    self.modern = self.compact = False
                    self.model = "unknown"
                self.sid = digest(sid)
                self.uuid = sid if re.fullmatch(r"[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}", sid) else None
            self.agent = isinstance(p.get("source"), dict) and "subagent" in p["source"]
        elif kind == "turn_context":
            self.model = model_name(p.get("model"))
        elif kind == "compacted" or (kind == "event_msg" and p.get("type") == "context_compacted"):
            self.compact = True
        elif kind == "token_usage_record":
            thread = p.get("thread_id")
            if self.uuid and thread and thread != self.uuid:
                return
            data = usage(p["usage"])
            t = timestamp(row["timestamp"])
            if not self.modern:
                # A response and its token_count mirror can land in different polls.
                self.samples.clear()
                self.seen.clear()
                self.modern = True
            self.model = model_name(p.get("model", self.model))
            key = digest(p.get("response_id") or (self.sid, t, data))
            self.append(t, key, data, "record")
        elif kind == "event_msg" and p.get("type") == "token_count" and not self.modern:
            info = p.get("info")
            if not info:
                return
            t = timestamp(row["timestamp"])
            total = info.get("total_token_usage")
            last = info.get("last_token_usage")
            if total:
                current = usage(total)
                if current == self.last_total:
                    return
                if last:
                    data = usage(last)
                elif self.last_total and current[0] >= self.last_total[0]:
                    data = usage(dict(zip(
                        ("input_tokens", "cached_input_tokens", "output_tokens",
                         "reasoning_output_tokens", "cache_write_input_tokens"),
                        [a-b if a is not None and b is not None else None
                         for a, b in zip(current, self.last_total)])))
                else:
                    self.last_total = current
                    return
                self.last_total = current
            else:
                data = usage(last)
            self.append(t, digest((self.sid, t, data)), data, "legacy")

    def append(self, t, key, data, source):
        if key not in self.seen:
            self.seen.add(key)
            self.samples.append(Sample(self.sid, key, t, self.model, self.agent,
                                       self.compact, source, *data))
            self.compact = False

    def read(self, path):
        st = path.stat()
        identity = (st.st_dev, st.st_ino)
        if (identity != self.identity or st.st_size < self.offset or
                (st.st_size == self.offset and self.modified != st.st_mtime_ns)):
            self.__init__(digest(path.name))
            self.identity = identity
        if self.offset == st.st_size:
            self.modified = st.st_mtime_ns
            return 0
        start = self.offset
        with path.open("rb") as stream:
            stream.seek(start)
            while line := stream.readline():
                if not line.endswith(b"\n"):
                    break
                try:
                    self.parse(line)
                except (ValueError, AttributeError, KeyError, TypeError, OverflowError, RecursionError):
                    self.bad += 1
                self.offset = stream.tell()
        self.modified = st.st_mtime_ns
        return self.offset - start


class Reader:
    def __init__(self, home):
        self.home = Path(home)
        self.tails = {}
        self.errors = 0

    def poll(self):
        self.errors = 0
        count = 0
        self.changed = False
        paths = set()
        for directory in ("sessions", "archived_sessions"):
            root = self.home / directory
            if not root.is_dir():
                continue
            for base, _, files in os.walk(root, onerror=self._error):
                for name in files:
                    if not name.endswith(".jsonl"):
                        continue
                    path = Path(base, name)
                    if path.is_symlink():
                        continue
                    paths.add(path)
                    tail = self.tails.setdefault(path, Tail(digest(name)))
                    try:
                        samples = tail.samples
                        before = (len(samples), tail.bad, tail.modern)
                        count += tail.read(path)
                        if samples is not tail.samples or before != (len(samples), tail.bad, tail.modern):
                            self.changed = True
                    except OSError as exc:
                        self._error(exc)
        for path in self.tails.keys() - paths:
            del self.tails[path]
        return count

    def _error(self, _):
        self.errors += 1

    def samples(self):
        unique = {}
        for tail in self.tails.values():
            for item in tail.samples:
                unique[item.key] = item
        return sorted(unique.values(), key=lambda item: item.time)
