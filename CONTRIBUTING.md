# Reviewing changes

Viral Coach is available under the [MIT license](LICENSE). For help, [open an issue](https://github.com/Starcatraz/viral-coach/issues) with your version and steps using fictional data. Keep account details, keys, local files and personal screenshots private.

Use Python 3.12+ with Tk on Windows. Run the demo without third-party packages. The full test suite needs tzdata on Windows. It does not need credentials, connected services or an actual Telegram chat. Use a fresh extraction and a separate test environment.

    py -3.12 -m venv .venv
    $python = '.\.venv\Scripts\python.exe'
    & $python -m pip install tzdata Pillow
    & $python -B -m unittest discover -s tests -v
    & $python -B run.py demo --json
    & '.\Start Viral Coach.cmd' --window-check

Use an already approved Ruff tool for optional code checks.

    ruff check .
    ruff format --check .

Start with a failing offline test. Keep changes small. Review the staged file names and diff for credentials, saved filters, local paths, personal details and generated reports. Scan for secrets before sharing. Package a clean commit with git archive. Never zip a working installation.

For behavior checks follow [the review checklist](TRIAL.md). For design history see [delivery claims](docs/adr/0001-local-delivery.md), [desktop](docs/adr/0002-desktop.md) and [source boundaries](docs/adr/0003-review.md).

## Windows build

Use a clean Python 3.12 x64 build environment with Tk, the pinned dependencies in packaging/windows.txt, and the portable [NSIS compiler](https://nsis.sourceforge.io/Download) 3.13. Use an empty output path outside the source checkout and keep the signing or release process separate.

    python -m pip install --only-binary=:all: -r packaging/windows.txt
    python -B packaging/build_windows.py C:\build\ViralCoach C:\tools\nsis-3.13\Bin\makensis.exe

The builder creates a local one-folder PyInstaller distribution, app icon, notices, explicit file list for uninstall and Viral-Coach-Setup.exe. Keep the installer outside Git. The installer sets up a per-user shortcut and registered uninstaller at the default location. An explicit NSIS /D override creates only an adjacent shortcut and leaves the shell and registry alone. For a smoke test use an empty disposable directory, set LOCALAPPDATA in the test process to a separate scratch location, set VC_WINDOW_CHECK=1 and start the installed program. Expect exit 0. Check the shortcut target, then run its uninstaller. Always check the normal installation on a clean Windows PC before public release.
