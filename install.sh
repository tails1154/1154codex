#!/usr/bin/env bash
set -euo pipefail

repo="tails1154/1154codex"
api_url="${RELEASE_API_URL:-https://api.github.com/repos/${repo}/releases/latest}"
install_dir="${INSTALL_DIR:-${HOME}/.local/bin}"

case "$(uname -s):$(uname -m)" in
  Linux:x86_64|Linux:amd64)
    asset_name="1154codex-x86_64-unknown-linux-gnu.tar.gz"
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
extract_dir="${temp_dir}/package"
mkdir -p "${extract_dir}"
tar -xzf "${archive}" -C "${extract_dir}"

if [[ ! -f "${extract_dir}/codex-package.json" ]]; then
  echo "The release is missing its complete package layout." >&2
  exit 1
fi

read -r package_version package_target < <(python3 - "${extract_dir}/codex-package.json" <<'PY'
import json
import sys
manifest = json.load(open(sys.argv[1], encoding='utf-8'))
print(manifest['version'], manifest['target'])
PY
)
release_root="${HOME}/.1154codex/packages/standalone"
release_dir="${release_root}/releases/${package_version}-${package_target}"
mkdir -p "${release_root}/releases" "${install_dir}" "${HOME}/.1154codex"
if [[ -e "${release_dir}" ]]; then
  find "${release_dir}" -mindepth 1 -delete
else
  mkdir -p "${release_dir}"
fi
cp -a "${extract_dir}/." "${release_dir}/"
ln -sfn "${release_dir}" "${release_root}/current"
launcher="${install_dir}/1154codex"
if [[ -e "${launcher}" || -L "${launcher}" ]]; then
  rm -f "${launcher}"
fi
cat > "${launcher}" <<'LAUNCHER'
#!/usr/bin/env bash
set -e
export CODEX_HOME="${CODEX_HOME:-$HOME/.1154codex}"
exec "$CODEX_HOME/packages/standalone/current/bin/codex" "$@"
LAUNCHER
chmod 0755 "${launcher}"

echo "Installed 1154codex to ${install_dir}/1154codex"
echo "Data directory: ${HOME}/.1154codex"
case ":${PATH}:" in
  *":${install_dir}:"*) ;;
  *) echo "Add ${install_dir} to PATH to run 1154codex from any directory." ;;
esac
