# Flowstack · Unix local application

Use an installed Python 3.11 or newer with SQLite, your system browser for Linux and a dedicated application directory. The package ships the Flowstack runtime, local assets, tool contracts and OpenCreative license. Python, system decoders, speech models and OCR are separate dependencies. The core workflow requires no network, model or paid API.

## Install, run and remove

Extract the tar archive and open a terminal in its Flowstack-Linux or Flowstack-macOS folder. Keep this package for verification and removal. The following example selects an application directory outside the profile.

```sh
prefix="$HOME/Applications/Flowstack"
python3 -B installer.py install --prefix "$prefix"
python3 -B installer.py verify --prefix "$prefix"
"$prefix/flowstack" open
```

The open command starts a per-user loopback server. Leave the terminal running while working. Stop it with Control-C. Use serve instead of open for a printed URL without launching the browser. Use stdio for read-only local MCP. Use cli --db /absolute/path/workspace.sqlite3 state for inspection. The service never binds to a public address. Keep the profile private. The default database is ~/.local/share/Flowstack/workspace.sqlite3 on Linux or ~/Library/Application Support/Flowstack/workspace.sqlite3 on macOS. An explicitly set LOCALAPPDATA overrides this location. Keep database files, media sidecars and exports outside the installation directory.

Export data before upgrading. Close all Flowstack processes first. In the extracted newer package run the upgrade command below. The installer checks the existing application receipt and verifies the replacement before installation. Unknown files block replacement. If the process is interrupted and the application is absent, inspect the sibling .Flowstack.previous directory and restore it to its former name before retrying. Roll back a database by opening the backup with its matching prior software.

```sh
python3 -B installer.py upgrade --prefix "$prefix"
python3 -B installer.py remove --prefix "$prefix"
```

Remove deletes only the verified application directory. Your external profile remains. Handle deletion of backups and raw media separately. The sibling .Flowstack.installing lock prevents overlapping installer actions. After an unexpected power loss check that no installer is running, inspect the application and any retained sibling directories, and only then clear a stale lock.

## Build from a verified checkout

Run `python3 -B packaging/unix/package.py --out /tmp/flowstack-build` from the source root on the target OS. Check the archive SHA-256 against the build evidence. The integrity receipt is not a publisher signature.

Run `python3 -B packaging/unix/verify.py --out ../../work/v2/unix-build` on Linux for the offline integration check. It expects the verified sibling Flowstack V1 project and Linux unshare with user namespace support and iproute2. Use --v1 PATH to locate the preserved baseline. This test uses an isolated network namespace with only loopback and private temporary profiles. The fixture exercises local browser assets over HTTP without launching a graphical browser.

## macOS · independent qualification pending

Build on macOS 13 or later with the Apple command line developer tools, Swift and codesign. The build targets only the current architecture. Use the same installer commands then open Flowstack.app in the selected application folder. The AppKit window hosts WKWebView and starts a scoped local Python service. The Swift launcher searches for Python under Homebrew, /usr/local, the official Python framework and finally /usr/bin. The first executable must be version 3.11 or newer with SQLite. If Python is missing, install a supported local interpreter before retrying. Use a new filename for every download. The web view uses transient browser storage.

Local ad hoc signing carries no Apple developer identity. There is no notarization or distribution claim. Native compilation, WKWebView imports and downloads, shutdown, backup recovery, upgrade and removal still require a physical Mac or approved native Mac runner. Do not treat a Linux run of the Python subprocess as macOS verification.
