#!/usr/bin/env bash
set -euo pipefail

repo="tails1154/1154codex"
api_url="${RELEASE_API_URL:-https://api.github.com/repos/${repo}/releases/latest}"
install_dir="${INSTALL_DIR:-${HOME}/.local/bin}"

case "$(uname -s):$(uname -m)" in
  Linux:x86_64|Linux:amd64)
    asset_name="1154codex-x86_64-unknown-linux-gnu.tar.gz"
    binary_name="1154codex-x86_64-unknown-linux-gnu"
    ;;
  *)
    echo "No precompiled 1154codex release is available for $(uname -s)/$(uname -m)." >&2
    echo "Build from source with ./build.sh or set RELEASE_API_URL to a compatible release." >&2
    exit 1
    ;;
esac

if ! command -v curl >/dev/null 2>&1 || ! command -v python3 >/dev/null 2>&1; then
  echo "1154codex installation requires curl and python3." >&2
  exit 1
fi

temp_dir="$(mktemp -d)"
trap 'rm -rf "${temp_dir}"' EXIT

release_json="${temp_dir}/release.json"
archive="${temp_dir}/${asset_name}"
curl --fail --location --silent --show-error \
  --header 'Accept: application/vnd.github+json' \
  "${api_url}" > "${release_json}"

asset_url="$(python3 - "${release_json}" "${asset_name}" <<'PY'
import json
import sys

release = json.load(open(sys.argv[1], encoding='utf-8'))
name = sys.argv[2]
for asset in release.get('assets', []):
    if asset.get('name') == name:
        print(asset['browser_download_url'])
        break
else:
    raise SystemExit(f'release has no asset named {name}')
PY
)"

echo "Downloading ${asset_name} from the latest 1154codex release..."
curl --fail --location --silent --show-error "${asset_url}" -o "${archive}"
tar -xzf "${archive}" -C "${temp_dir}"

mkdir -p "${install_dir}" "${HOME}/.1154codex"
install -m 0755 "${temp_dir}/${binary_name}" "${install_dir}/1154codex"

echo "Installed 1154codex to ${install_dir}/1154codex"
echo "Data directory: ${HOME}/.1154codex"
case ":${PATH}:" in
  *":${install_dir}:"*) ;;
  *) echo "Add ${install_dir} to PATH to run 1154codex from any directory." ;;
esac
