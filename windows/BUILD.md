# Windows x64 packaging

Build from the release branch with Git, Python 3.10+ and Pillow 12.3.0. These tools are for maintainers. The end user only needs the setup executable. Keep build inputs and test profiles under the ignored .local/build-win directory. Start with a fresh checkout.

## Inputs and licenses

| Component | Role and terms |
| --- | --- |
| [Inno Setup 6.7.4](https://github.com/jrsoftware/issrc/releases/tag/is-6_7_4) | Per-user wizard, language packs, Start links and uninstall support. The [Inno Setup license](https://jrsoftware.org/files/is/license.txt) allows use and distribution subject to its terms. Retain the original compiler license. |
| [CPython 3.13.17 embeddable package, Windows 64-bit](https://www.python.org/downloads/release/python-31317/) | Private interpreter and standard library under the [Python license](https://www.python.org/psf/license/). The installer preserves the bundled LICENSE.txt. The launchers are renamed copies of python.exe and pythonw.exe. The isolated module path lists only python313.zip and the application directory. |
| [Pillow](https://pillow.readthedocs.io/en/stable/about.html#license) | Artwork conversion at build time under the HPND license. |
| [PyInstaller](https://pyinstaller.org/en/stable/license.html) | Evaluated as an alternative. Its GPL exception permits distribution of bundled applications under their own licenses subject to dependency terms. It supports Windows GUI programs. Using the official embedded distribution keeps a single runtime in the installation directory and avoids per-launch extraction. |
| [NSIS](https://nsis.sourceforge.io/License) | Alternative Windows installer with a zlib/libpng-style license for the core and separate component terms. Inno provides the bilingual setup, remembered tasks and uninstaller used here. |

Use the official [Windows embedded distribution](https://docs.python.org/3.13/using/windows.html#the-embeddable-package). The program uses the Windows Runtime directly for desktop alerts. Setup assigns the same [AppUserModelID](https://learn.microsoft.com/en-us/windows/win32/shell/enable-desktop-toast-with-appusermodelid) to the user shortcut and the notification sender. The registry and Start menu entries belong to the current user.

## Build

1. Verify the official Inno Setup 6.7.4 installer hash against GitHub and its Authenticode signature. Install the portable compiler in .local/build-win/compiler using the vendor's portable option. Verify ISCC.exe exists there. The tested installer SHA-256 was `a549929319f9120716677c685535ca4671e4b937b5fdc87e2585f32d8eb30e8c`.
2. Save the official python-3.13.17-embed-amd64.zip as .local/build-win/embed.zip. The builder checks its SHA-256 before extracting. Install Pillow on the build machine only. Use a clean Git checkout. The source ZIP uses tracked files.
3. Run the commands below from the repository root. The smoke script uses its own application ID, temporary profile paths, synthetic records, an isolated Start menu folder and a Windows test notification. Use a disposable Windows test account.

```bat
python -m unittest discover -s tests
python -m unittest discover -s tests/integration -v
python windows/build.py --test
python windows/smoke.py
python windows/build.py
```

The production outputs in dist are CacheSentinel-Setup.exe, the versioned source ZIP and their SHA-256 text files. Keep the test build private. The build uses the repository logo and banner, a ten-size icon and a fresh staging directory. Inno packages only staged runtime and application files. The embedded distribution includes its own Microsoft C runtime libraries. The compiler and Pillow remain build tools.

Use the same AppId for later desktop updates. Bump the package version and the four-part Windows file version together. A release build requires a separate signing and validation step before wider distribution. Verify final hashes after signing.
