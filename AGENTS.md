# Cache Sentinel contributor guide

This guide applies to the main Cache Sentinel project and to any coding agent working in it. Run commands from the repository root. Consult the nearest directory instructions for more specific constraints. The experimental AutoRouter worktree is a separate project scope.

## Start with a verifiable outcome

1. Check `git status -sb` and the current branch. Preserve unrelated edits. Identify the affected entry point, its callers and the smallest reproducible input.
2. Define what a user should observe, what must survive the change and which command or interaction will demonstrate both. State important assumptions. For a bug, reproduce it or record the evidence and the limits of reproduction.
3. Trace the relevant path below. Add a focused regression test when existing tests miss the failure. Prefer synthetic fixtures, temporary directories, fixed timestamps and mocked process boundaries. Fix the owning layer and repeat the failing case before running broader checks.
4. Review `git diff --check`, the files changed and the resulting behavior. Report the observed outcome, tests run, remaining uncertainty and any unverified environments. Keep private evidence out of the report.

## Architecture and boundaries

| Area | Where to look | Contract |
| --- | --- | --- |
| CLI | `cache_sentinel/__main__.py`, `__init__.py` | Argument validation, version, date ranges, process control and reports. Global `--home` and `--state` precede the subcommand. |
| Usage ingestion | `reader.py` | Incrementally read local JSONL in `sessions` and `archived_sessions` under the Codex home. Track complete lines, sessions, compaction and file replacement. |
| Analysis | `report.py`, `advisor.py`, `pricing.py` | Aggregate counters, classify drops, check subsequent observations and estimate supported API text prices. See [measurement rules](docs/measurement.md). |
| Background monitor | `watch.py`, `desktop.py` | Lock the state directory, poll, save snapshots atomically, suppress duplicate alerts and submit notifications. Desktop also holds an installation lock and uses Windows Runtime notifications. |
| Assisted operation | `assist.py` | Preview an eligible interactive resume. Preserve terminal, identity, model and explicit confirmation checks. The watcher never invokes this action. |
| Distribution | `install.py`, `windows/`, `skills/cache-sentinel/SKILL.md` | The source installer builds a per-user Python zipapp. The Windows wizard bundles a private runtime. `windows/launch.py` handles desktop entry points, preferences and migration. The skill is optional. |

The Python package modules in the table live under `cache_sentinel/`. Use Python 3.10-compatible syntax, standard-library runtime dependencies, four-space indentation and the existing naming and error-handling patterns. Isolate platform-specific imports and preserve CLI exit codes, JSON fields and compatibility with older snapshots. When changing a module list, check both `install.py` and `windows/build.py`. Keep [English](README.md) and [Spanish](README.es.md) user instructions consistent.

## Privacy and measurement

- Treat Codex logs as sensitive, untrusted input. Use synthetic records in tests. Never commit, upload or print real prompts, responses, tool output, credentials, private paths or raw session identifiers in shared artifacts. Keep snapshots, reports, build inputs and personal backups outside version control. Use ignored `.local/` for private working files and `dist/` for deliverables.
- Keep reports pseudonymous. Truncated hashes can still be correlated. The explicitly authorized local resume preview can show a real ID. Redact it from shared evidence.
- Keep automatic monitoring offline. Avoid model requests, telemetry, cache warm-ups and automatic resume. Do not change Codex settings, user skills, startup entries or a running monitor as a side effect of routine development.
- Count `token_usage_record` once per response. Prefer primary records over legacy `event_msg` / `token_count` mirrors within the same session and cutoff, including archived copies. Preserve unknown counters. Divide known cached input by corresponding known input volume. Avoid double charging reasoning already included in output. Distinguish observed reuse, heuristic alerts, API estimates and subscription usage. Claim savings only with a controlled comparison.

## Verification by scope

The source CLI requires Python 3.10+. The [CI workflow](.github/workflows/tests.yml) runs on pushes and pull requests with Python 3.10 and 3.13 on Ubuntu and Windows. Run these commands locally when applicable.

```text
python -m cache_sentinel --version
python -m cache_sentinel --help
python -m unittest discover -s tests -v
```

On Windows, also run the separate real shortcut integration. It uses Windows PowerShell and WScript.Shell with a temporary shortcut. Unit tests mock the creation boundary. Keep the real integration and its timeouts.

```text
python -m unittest discover -s tests/integration -v
```

For an isolated end-to-end CLI check, use a new temporary directory containing a synthetic Codex home with a `sessions` subdirectory. Follow the JSONL helpers in `tests/test_sentinel.py`. Replace both placeholders with distinct temporary directories.

```text
python -m cache_sentinel --home "<fixture-home>" --state "<test-state>" analyze --json
```

For watcher changes, use the same explicit directories with `start --mode monitor`, `status --json` and `stop`. Stop the test watcher in cleanup even after an assertion fails. Both installers share the user's default state. Avoid operating on it during tests.

For example, two synthetic responses of 10,000 input and 9,500 cached tokens each, plus one duplicate response ID, should yield 20,000 input, 19,000 cached and a 0.95 hit ratio. Compare the analysis with the running snapshot, then verify `running` is false after stopping.

| Change | Acceptance evidence |
| --- | --- |
| Reader, accounting or pricing | Exact synthetic totals and coverage, repeat reads without duplicates, incomplete lines and unknown values handled, historical cutoff honored. |
| Advisor, reports or alerts | Demonstrate the expected classification and subsequent verification. Check model changes, compaction, cache-preserving growth, subagent suppression and cooldowns as relevant. |
| Monitoring or migration | One live owner per state directory, repeat launch preserves the PID, stop releases the lock, prior counters and preferences survive restart. Preserve user-edited files and existing skills. |
| Windows setup or notifications | Test installation, upgrade and removal in a disposable Windows account. Distinguish submission from visual receipt and shortcut invocation from real sign-in. |
| Documentation only | Verify links, flags and examples against the checkout. Preserve bilingual warnings and document remaining limitations. |

Windows x64 is the installer target. See the [English](docs/WINDOWS.md) and [Spanish](docs/WINDOWS.es.md) guides. Keep native desktop and Python installation instructions distinct. Windows 10 and real sign-in remain pending in rc.2. Client support depends on compatible local records. Preserve the [documented limitations](docs/RELEASE.md) until verified.

## Packaging and releases

1. Confirm scope and authorization before publishing, pushing, tagging or changing visibility. Check the target branch, clean working tree, intended commit, MIT license, [changelog](CHANGELOG.md), bilingual guides and release notes. Keep experimental branches separate. Align `cache_sentinel.VERSION` with the setup version and four-part file version in `windows/setup.iss`. Preserve the desktop AppId for upgrades.
2. Follow [build prerequisites and license checks](windows/BUILD.md) on Windows x64. Verify the official embedded Python archive, Inno Setup compiler and build-only Pillow dependency. With the documented staging inputs, run `python windows/build.py --test` followed by `python windows/smoke.py` in a disposable Windows account. The smoke test installs a separate test identity and can send a simulated notification.
3. Keep the root `AGENTS.md` in Git for contributors. The ZIP builder skips exactly that path. Keep the file, module and staging checks enabled. The test build skips ZIP creation, so verify packaging changes with the full build in an isolated checkout.
4. Run `python windows/build.py`. Expect `dist/CacheSentinel-Setup.exe`, `dist/cache-sentinel-<VERSION>.zip` and a matching `.sha256` file for each. Inspect the staged runtime, ZIP contents and metadata for private material and unexpected files. The builder reads working-tree bytes of tracked files. Compare the ZIP against the intended commit minus the root guide, extract it and rerun tests. Keep the test installer and private validation logs local.
5. Require green CI on the exact release commit. Check signing status and SmartScreen guidance. Calculate final SHA-256 values after any signing. With explicit release authorization, target the verified commit, use the matching `v<VERSION>` tag and mark release candidates as prereleases. Attach the EXE, ZIP and both checksum files. Download them again, verify hashes and confirm repository visibility, tag and release state. Keep existing tags and released binaries intact.
