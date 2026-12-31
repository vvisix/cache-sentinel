# Windows setup · 1.1.0-rc.2

[Español](WINDOWS.es.md)

Tested on Windows 11 x64 with local Codex logs. Windows 10 x64 version 1809 and later remains a target pending validation. Per-user setup includes Python and works offline.

1. Download [CacheSentinel-Setup.exe](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe) and its [checksum file](https://github.com/vvisix/cache-sentinel/releases/download/v1.1.0-rc.2/CacheSentinel-Setup.exe.sha256) from the same [prerelease](https://github.com/vvisix/cache-sentinel/releases/tag/v1.1.0-rc.2). Open the checksum file in Notepad. In Command Prompt, run `certutil -hashfile CacheSentinel-Setup.exe SHA256` from the download folder. Cancel installation if the result differs from the first value in the file.
2. Open the executable, choose **English** and follow the wizard. Setup installs in your local user programs folder.
3. Choose your options. Sign-in startup and the skill are opt-in. Notifications are selected on a first install.
4. Leave the launch checkbox selected to start immediately. The monitor runs in the background. Use **Cache Sentinel** and **Stop Cache Sentinel** from Start. At sign-in, the monitor can wait for the first local Codex files.

This candidate is unsigned. SmartScreen may display “Windows protected your PC” or an unknown publisher. Keep Windows protections enabled. Cancel installation if the origin or integrity is uncertain or Windows blocks the application. A matching checksum checks integrity. Publisher verification requires a trusted signature.

## Preferences and privacy

Run setup again to change the options. Windows can silence Cache Sentinel under System → Notifications. Monitor mode also silences alerts. Technical notification messages use English. The optional skill allows Codex to consult local reports on request. Setup automatically keeps a pre-existing or locally edited skill and hides the installation option for it. Restart Codex if it has yet to detect the skill.

Cache Sentinel reads local Codex session files. The watcher sends no telemetry or model requests. Keep reports private because they include timestamps, pseudonymous identifiers and usage counts.

## Updating, uninstalling and reverting

For a wizard installation, run the newer setup from the same account. Setup stops the watcher belonging to that installation and remembers selected tasks. On launch it restores a valid mode and idle threshold from the last local snapshot. The monitor recomputes statistics using the remaining Codex logs. Retain those logs.

When migrating from the Python installer, keep your previous package and back up your data. Setup checks the hashes in the original manifest and preserves the skill. It backs up the managed command and retires the old sign-in shortcut. Choose startup in the wizard to use the new shortcut. The original command now calls the desktop version and reads the same statistics. Uninstalling the desktop version restores the original command and sign-in link if the managed files still match. Custom launchers, edited shortcuts and custom state locations need manual review.

Start and sign-in share one monitor lock. Reopening a running monitor is safe. The Start menu stop shortcut confirms the outcome. For diagnostics, check the JSON status fields `running`, `watcher_version` and `watcher_pid`. The latter two describe the last snapshot writer. The `--version` flag reports the command being invoked.

To uninstall, open **Settings → Apps → Installed apps → Cache Sentinel → Uninstall**. This removes the managed files, shortcuts, notification registration and an unchanged skill owned by the installer. Private reports stay in %LOCALAPPDATA%\CacheSentinel\data. Before deleting them manually, check for another monitor and keep a backup if desired.

To revert, stop monitoring, back up the current state, uninstall the candidate and reinstall the previous distribution. For older Python installations see [rollback](INSTALL.md). An interrupted upgrade may require rerunning setup. The [Python source ZIP](INSTALL.md) remains available.
