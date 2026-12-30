"""Follow rollouts in binary mode. Only numeric usage and routing metadata survive parsing."""

import hashlib
import json
import os
import re
import stat
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .pricing import RATES


def digest(value):
    return hashlib.sha256(str(value).encode("utf-8", "replace")).hexdigest()[:16]


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("invalid timestamp")
    # Python 3.10 only accepts 3 or 6 fractional digits.
    value = re.sub(r"(?<=:\d\d)\.(\d+)(?=Z|[+-])", lambda m: "." + m[1][:6].ljust(6, "0"), value)
    dt = datetime.fromisoformat(value.removesuffix("Z") + ("+00:00" if value.endswith("Z") else ""))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    try:
        return dt.astimezone(timezone.utc).timestamp()
    except OverflowError as exc:
        raise ValueError("invalid timestamp") from exc


def utc(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def model_name(value):
    if isinstance(value, str) and (value in RATES or value == "codex-auto-review"):
        return value
    return "custom-" + digest(value) if isinstance(value, str) and value else "unknown"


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
    if counters[2] is not None and (counters[3] or 0) > counters[2]:
        raise ValueError("invalid reasoning")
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
    last_snapshot: list | None = None
    identified: bool = False

    def parse(self, line, until):
        # Skip large message/tool bodies before decoding the usual Codex envelope.
        if line.startswith(b'{"timestamp":') and b'"type":"response_item"' in line[:90]:
            return
        row = json.loads(line)
        kind, p = row.get("type"), row.get("payload")
        if not isinstance(p, dict):
            return
        if until != float("inf") and timestamp(row["timestamp"]) > until:
            return
        if kind == "session_meta":
            sid = p.get("id")
            if isinstance(sid, str) and sid:
                if self.sid != digest(sid):
                    self.samples.clear()
                    self.seen.clear()
                    self.last_total = None
                    self.last_snapshot = None
                    self.modern = self.compact = False
                    self.model = "unknown"
                self.sid = digest(sid)
                self.identified = True
                self.uuid = sid if re.fullmatch(r"[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}", sid) else None
            self.agent = isinstance(p.get("source"), dict) and "subagent" in p["source"]
        elif kind == "turn_context":
            self.model = model_name(p.get("model"))
        elif kind == "compacted" or (kind == "event_msg" and p.get("type") == "context_compacted"):
            self.compact = True
        elif kind == "token_usage_record":
            thread = p.get("thread_id")
            if isinstance(thread, str) and thread:
                if self.identified and digest(thread) != self.sid:
                    return
                self.sid = digest(thread)
                self.identified = True
            data = usage(p["usage"])
            t = timestamp(row["timestamp"])
            self.modern = True
            if "model" in p:
                self.model = model_name(p["model"])
            key = digest(p.get("response_id") or ("record", self.sid, t, data))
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
                if current == self.last_total or (self.last_total and current[0] < self.last_total[0]):
                    self.last_total = current
                    return
                if last:
                    data = usage(last)
                elif self.last_total:
                    previous = self.last_total
                    self.last_total = current
                    data = usage(dict(zip(
                        ("input_tokens", "cached_input_tokens", "output_tokens",
                         "reasoning_output_tokens", "cache_write_input_tokens"),
                        [a-b if a is not None and b is not None else None
                         for a, b in zip(current, previous)])))
                else:
                    self.last_total = current
                    return
                self.last_total = current
                key = digest((self.sid, current))
            else:
                data = usage(last)
                if data == self.last_snapshot:
                    return
                key = digest((self.sid, t, data))
            self.last_snapshot = data
            if any(data):
                self.append(t, key, data, "legacy")

    def append(self, t, key, data, source):
        if key not in self.seen:
            self.seen.add(key)
            self.samples.append(Sample(self.sid, key, t, self.model, self.agent,
                                       self.compact, source, *data))
            self.compact = False

    def read(self, path, until):
        st = path.stat()
        if not stat.S_ISREG(st.st_mode):
            return 0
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
            while line := stream.readline(1024 * 1024):
                if not line.endswith(b"\n") and len(line) == 1024 * 1024:
                    # Large compacted histories can contain tens of MiB of message bodies.
                    header = re.match(rb'^\{"timestamp":"([^"]+)",(?:"ordinal":\d+,)?"type":"(\w+)","payload":\{', line[:256])
                    while chunk := stream.readline(65536):
                        if chunk.endswith(b"\n"):
                            break
                    if not chunk:
                        break
                    if header and header[2] == b"compacted":
                        line = b'{"timestamp":"' + header[1] + b'","type":"compacted","payload":{}}\n'
                    else:
                        if not header or header[2] not in (b"response_item", b"event_msg") or (
                                header[2] == b"event_msg" and b'"type":"token_count"' in line[:200]):
                            self.bad += 1
                        self.offset = stream.tell()
                        continue
                if not line.endswith(b"\n"):
                    break
                try:
                    self.parse(line, until)
                except (ValueError, AttributeError, KeyError, TypeError, OverflowError, RecursionError):
                    self.bad += 1
                self.offset = stream.tell()
        self.modified = st.st_mtime_ns
        return self.offset - start


class Reader:
    def __init__(self, home, until=float("inf")):
        self.home = Path(home)
        self.until = until
        self.tails = {}
        self.errors = 0

    def poll(self):
        self.errors = 0
        count = 0
        self.changed = False
        paths = set()
        for directory in ("sessions", "archived_sessions"):
            root = self.home / directory
            if not root.is_dir() or self._linked(root):
                continue
            for base, dirs, files in os.walk(root, onerror=self._error):
                dirs[:] = [d for d in dirs if not self._linked(Path(base, d))]
                for name in files:
                    if not name.endswith(".jsonl"):
                        continue
                    path = Path(base, name)
                    if self._linked(path):
                        continue
                    paths.add(path)
                    if path not in self.tails:
                        self.tails[path] = Tail(digest(name))
                    tail = self.tails[path]
                    try:
                        samples = tail.samples
                        before = (len(samples), tail.bad, tail.modern)
                        count += tail.read(path, self.until)
                        if samples is not tail.samples or before != (len(samples), tail.bad, tail.modern):
                            self.changed = True
                    except OSError as exc:
                        self._error(exc)
        for path in self.tails.keys() - paths:
            del self.tails[path]
        return count

    def _error(self, _):
        self.errors += 1

    def _linked(self, path):
        try:
            st = path.lstat()
            return stat.S_ISLNK(st.st_mode) or bool(
                getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
        except OSError as exc:
            self._error(exc)
            return True

    def samples(self, until=float("inf")):
        unique = {}
        primary = set()
        for path in sorted(self.tails):
            tail = self.tails[path]
            for item in tail.samples:
                if item.time > until:
                    continue
                if item.source == "record":
                    primary.add(item.sid)
                old = unique.get(item.key)
                if old is None or item.time < old.time:
                    unique[item.key] = item
        # Legacy snapshots can also be inherited from a parent or copied into an archive.
        return sorted((s for s in unique.values() if s.source == "record"
                       or s.sid not in primary), key=lambda s: s.time)
