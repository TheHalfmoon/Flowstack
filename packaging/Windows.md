# Flowstack for Windows x64

Local engineering build. Extract the entire ZIP. Windows 11 x64 with Microsoft Edge is the test target. The unsigned package includes Python, SQLite and the web interface. Edge is an OS prerequisite for the app window. Network access and a Python installation are unnecessary for core analysis.

## Run

Open **Flowstack\Flowstack.exe** to start without installing. Close the app window to end the local server. A new profile is empty. Use Data & backup to load the fictional demo or preview an authorized JSON or CSV file. Keep personal data under your own OS account. Edge uses a separate temporary profile for each window. Window preferences may reset at the next launch.

For a persistent application folder, run **install.cmd** from the extracted directory. Start **%LOCALAPPDATA%\Programs\Flowstack\Flowstack.exe**. Launchers can also take an alternate database file with the --db option. The default profile is **%LOCALAPPDATA%\Flowstack\workspace.sqlite3**. Keep user files and backups outside the install folder.

## Restore or upgrade

1. Export a backup under Data & backup, keep it private and confirm it opens in a disposable workspace. Close all sessions before replacing the application.
2. To upgrade, extract the new package separately and run its install.cmd. It verifies the currently installed file inventory before replacing that folder. If extra files or modified binaries are present, the operation stops. Save unrelated files and use a separate destination.
3. To remove, close the app and run **remove.cmd** from the extracted package. User data remains under the profile path. Both scripts accept a separate destination as the first argument. Use the identical path for installation and removal.
4. To recover, launch with a new database path, review the backup in Data & backup, confirm the import and check historical results before resuming work. Never use an earlier application to open a later database.

## Local tools

Run from the directory containing the executables. Each command below addresses the same disposable profile. Omit --allow-writes for a read-only MCP session.

~~~powershell
.\Flowstack-CLI.exe --db "$env:TEMP\example.sqlite3" demo --approve
.\Flowstack-CLI.exe --db "$env:TEMP\example.sqlite3" call diagnose
.\Flowstack-MCP.exe --db "$env:TEMP\example.sqlite3"
.\Flowstack-Server.exe --db "$env:TEMP\example.sqlite3" --open
~~~

The desktop host binds to loopback. Keep sensitive data away from other processes with local access. The app window uses a dedicated Edge session and blocks normal external DNS lookups. Edge itself follows OS and administrator policies. Optional public providers, Postral transfers, native media experiments, speech, OCR and FFmpeg need their own dependencies and approvals. The installer does not fetch them. Source-side tools for these optional features carry separate qualification requirements.

The pinned CPython 3.14.7 embeddable package is from [python.org](https://www.python.org/downloads/release/python-3147/). The original archive digest and installed file inventory are in build.json. The bundled Python and dependency terms are in runtime\LICENSE.txt. OpenCreative principles are adapted under the MIT terms in third_party\opencreative\LICENSE, copyright 2026 Volume Marketing LLC.
