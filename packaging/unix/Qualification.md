# Linux and macOS qualification

## Linux · local server workflows passed on WSL2

The integration run used Python 3.14.4 in Ubuntu on Linux 6.18.33.1-microsoft-standard-WSL2-x86_64. A temporary user and network namespace exposed only loopback. The test read a verified V1 sibling and wrote temporary private profiles. Python and the system browser remain host dependencies.

From the V2 root on Windows run the following to bind the result to the final checkout.

```
rtk proxy wsl -d Ubuntu -- bash -lc 'python3 -B packaging/unix/verify.py --out ../../work/v2/unix-build'
```

The [runner](verify.py) builds the candidate twice, compares hashes, extracts the package and records the tested archive digest and every runtime file hash in linux-check.json next to Flowstack-Linux.tar.gz. Rebuilding on different Python or zlib versions may change archive bytes. Use the final evidence copy to identify the exact package.

Nine check groups passed during integration.

|Check|Assertion|
|---|---|
|Repeatability|The two builds produced identical archive hashes.|
|Clean install|An empty store was created with private permissions and seven HTTP assets matched the package byte for byte.|
|Local controls|An unapproved write was rejected, an approved demo supplied 66 rows and the expected leader, and a stale backup request returned 409.|
|Restart|The CLI returned the same ranked data as the prior HTTP process.|
|MCP|A stdio child initialized, returned the matching ranking, and denied an unapproved write.|
|Recovery|Export and fresh restore preserved evidence and changed the collection identity.|
|Child process|Closing the parent pipe shut down the Python helper cleanly.|
|Removal|Unknown files and a held installer lock blocked changes. Reinstall retained state, and removal left the database digest unchanged.|
|Upgrade|The real V1 application initialized a store. Upgrading the runtime to V2 preserved the collection, rows and top results.|

Scope excludes independent physical Linux hardware, a native Linux desktop, remote hosting and graphical browser testing on Linux. This is an installation check for loopback service workflows.

## macOS · HOLD

The [native Swift launcher](Flowstack.swift), [helper](mac_host.py) and [build procedure](README.md) are provided in source. No Apple SDK, Mac or Apple signing identity was used for this run. A Mac operator must build locally, verify the executable and permissions, open the app from a fresh profile, test imports and downloads with both scripts, check subprocess shutdown on close, exercise restore, upgrade and removal, and retest the exact package. An ad hoc signature does not qualify public distribution.
