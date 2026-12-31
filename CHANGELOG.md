# Changelog

## 1.1.0-rc.2

- Consolidated managed startup shortcuts and the legacy command during migration. Status now identifies the watcher that wrote the last snapshot.
- Separated Windows shortcut integration from unit tests and preserved existing Codex skills during setup.

- Added a bilingual per-user Windows x64 installer, bundled CPython, Start menu controls and an uninstaller.
- Added desktop notification identity, multi-resolution artwork and separate choices for sign-in startup, alerts and the Codex skill.
- Windows upgrades preserve local usage history, the previous monitor policy and setup tasks. Modified skills survive removal.
- Kept the source ZIP and Python installer for existing users.

## 1.1.0-rc.1

Previous prerelease for Windows validation. Preserve the previous installation before updating.

### Added

- Optional per-user Windows sign-in shortcut with `python install.py --autostart on`, `off` and `status`. Defaults to off. Updates retain the choice.
- Regression tests for date boundaries, incomplete counters, recovery, hidden monitor state, installer rollback and Windows startup.
- Read-only process sampler for longer validation runs in the reviewed source package.

### Fixed

- Prioritize primary usage records over legacy mirrors across active and archived files within each thread. Apply the end date before processing changes to session metadata.
- Bound memory used for unusually large records. Preserve standard compaction markers and wait for complete lines.
- Separate transitions and growth from drop alerts. Invalidate recovery checks at boundaries and handle threshold rounding.
- Reject a Codex executable resolved in the working directory and verify the monitor's Codex home before assisted resume.
- Protect monitor snapshots and managed files with atomic writes. Check installation manifests and roll back completed file changes on recoverable I/O failures.
- Pseudonymize unknown models and skip linked input paths.

### Compatibility

Previously reported incident counts can change when history is recomputed. Unidentified legacy usage remains approximate. The source installer requires Python 3.10 or later. See [installation](docs/INSTALL.md) and [release notes](docs/RELEASE.md).

## 1.0.0

Original offline monitor, Cache Recovery Advisor, assisted resume, optional skill and per-user installer.
