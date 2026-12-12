# Building MG Storage 1.6.2 locally

The Windows service and desktop console share native/storage.py. The desktop launcher uses a private runtime. No GitHub Actions workflow is required.

Use Linux with Bash, Python 3.11 or later with Tk, GCC targeting x86-64, GNU binutils with i386pep support, curl, unzip and NSIS with the amd64-unicode target. From a clean checkout run these commands.

```bash
set -eu
cd native
for test in test*.py; do python "$test"; done
python resource.py
bash build.sh
cp stub.exe MGStorage.exe
curl -fLO https://www.python.org/ftp/python/3.15.3/python-3.15.3-amd64.zip
echo "dbc2e800084e725942726e67cc8d9e65574b3c8287f3f09bb89429a8ac284307  python-3.15.3-amd64.zip" | sha256sum -c -
unzip -q python-3.15.3-amd64.zip -d runtime
makensis setup.nsi
```

The installer is written to the repository root. The launcher has its own version metadata. Use the installer version and the System tab for the application version. Automated tests simulate storage, GitHub and service behavior. Validate installation, upgrades, Windows credential protection, unattended sync and network permissions on a Windows 11 test machine before production rollout.
