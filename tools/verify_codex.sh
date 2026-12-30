#!/usr/bin/env bash
# Run on the disposable hosted Ubuntu runner, after installing the Django test dependencies.
set -euo pipefail
if [[ ${GITHUB_ACTIONS:-} != true || ${RUNNER_ENVIRONMENT:-} != github-hosted ||
      ${RUNNER_OS:-} != Linux || ${RUNNER_ARCH:-} != X64 ]]; then
    echo 'Requires an isolated GitHub-hosted Linux x64 runner' >&2
    exit 2
fi
scratch=$(mktemp -d "${RUNNER_TEMP:?}/flow-codex.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
archive="$scratch/codex.tgz"
digest=27834356eb39a264c22bea2737e6bc28551c5e63f675d737141fc53e292b1907c8539789c8c67fe60bb96efa78f7ef696dbbf1d98c0ee950ccaa64fe6ab73242
curl --proto '=https' --fail --silent --show-error --max-time 120 --retry 1 \
    https://registry.npmjs.org/@openai/codex/-/codex-0.180.0-linux-x64.tgz -o "$archive"
printf '%s  %s\n' "$digest" "$archive" | sha512sum --check --status
tar -xzf "$archive" -C "$scratch" --strip-components=3 package/vendor/x86_64-unknown-linux-musl
test -x "$scratch/bin/codex"

# Namespace setup is the only privileged step. Hand control back to the runner
# before executing any application, Python or downloaded code.
sudo -- /usr/bin/unshare --net -- /bin/bash -euc '
    ip link set dev lo up
    exec /usr/bin/setpriv --reuid "$1" --regid "$2" --clear-groups --no-new-privs \
        /usr/bin/env -i PATH=/usr/bin:/bin HOME="$3" TMPDIR="$3" LANG=C.UTF-8 \
        LD_LIBRARY_PATH="$5" DJANGO_SETTINGS_MODULE=saas.test_settings \
        FLOW_TEST_CODEX=1 FLOW_CODEX_BIN="$3/bin/codex" \
        "$4" -B -m django test saas.test_codex.CodexTest.test_codex_streamable_http --verbosity 2
' _ "$(id -u)" "$(id -g)" "$scratch" "$(command -v python)" "${LD_LIBRARY_PATH:-}"
