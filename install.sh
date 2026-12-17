#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
install_dir="${INSTALL_DIR:-${HOME}/.local/bin}"

echo "Building 1154codex..."
"${repo_root}/build.sh"

mkdir -p "${install_dir}" "${HOME}/.1154codex"
install -m 0755 "${repo_root}/codex-rs/target/debug/codex" "${install_dir}/1154codex"

echo "Installed 1154codex to ${install_dir}/1154codex"
echo "Data directory: ${HOME}/.1154codex"
case ":${PATH}:" in
  *":${install_dir}:"*) ;;
  *) echo "Add ${install_dir} to PATH to run 1154codex from any directory." ;;
esac
