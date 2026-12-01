#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${REPO_ROOT}"

export DEBIAN_FRONTEND=noninteractive

SHELLCHECK_VERSION="0.10.0"
SHELLCHECK_SHA256="6c881ab0698e4e6ea235245f22832860544f17ba386442fe7e9d629f8cbedf87"

YQ_VERSION="4.53.6"
YQ_SHA256="c5f056448f973ae7d39b5401949648a78f2dc1947d6a8eb65be60d5c504b9385"

GITLEAKS_VERSION="8.30.1"
GITLEAKS_SHA256="551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb"

ACTIONLINT_VERSION="1.7.12"
ACTIONLINT_SHA256="8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8"

sudo apt-get update
sudo apt-get install -y --no-install-recommends \
  bats \
  ca-certificates \
  curl \
  python3-pip \
  python3-venv \
  ruby \
  xz-utils

install_shellcheck() {
  if /usr/local/bin/shellcheck --version 2>/dev/null | grep -q "version: ${SHELLCHECK_VERSION}"; then
    return 0
  fi
  local archive tmp
  archive="shellcheck-v${SHELLCHECK_VERSION}.linux.x86_64.tar.xz"
  tmp="$(mktemp -d)"
  curl --proto '=https' --tlsv1.2 --silent --show-error --fail --location \
    "https://github.com/koalaman/shellcheck/releases/download/v${SHELLCHECK_VERSION}/${archive}" \
    --output "${tmp}/${archive}"
  echo "${SHELLCHECK_SHA256}  ${tmp}/${archive}" | sha256sum -c -
  tar -xJf "${tmp}/${archive}" -C "${tmp}"
  sudo install -m 0755 "${tmp}/shellcheck-v${SHELLCHECK_VERSION}/shellcheck" /usr/local/bin/shellcheck
  rm -rf "${tmp}"
}

install_yq() {
  if /usr/local/bin/yq --version 2>/dev/null | grep -q "${YQ_VERSION}"; then
    return 0
  fi
  local tmp
  tmp="$(mktemp)"
  curl --proto '=https' --tlsv1.2 --silent --show-error --fail --location \
    "https://github.com/mikefarah/yq/releases/download/v${YQ_VERSION}/yq_linux_amd64" \
    --output "${tmp}"
  echo "${YQ_SHA256}  ${tmp}" | sha256sum -c -
  sudo install -m 0755 "${tmp}" /usr/local/bin/yq
  rm -f "${tmp}"
}

install_gitleaks() {
  if /usr/local/bin/gitleaks version 2>/dev/null | grep -q "${GITLEAKS_VERSION}"; then
    return 0
  fi
  local archive tmp
  archive="gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz"
  tmp="$(mktemp -d)"
  curl --proto '=https' --tlsv1.2 --silent --show-error --fail --location \
    "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/${archive}" \
    --output "${tmp}/${archive}"
  echo "${GITLEAKS_SHA256}  ${tmp}/${archive}" | sha256sum -c -
  tar -xzf "${tmp}/${archive}" -C "${tmp}" gitleaks
  sudo install -m 0755 "${tmp}/gitleaks" /usr/local/bin/gitleaks
  rm -rf "${tmp}"
}

install_actionlint() {
  if /usr/local/bin/actionlint -version 2>/dev/null | head -n 1 | grep -q "${ACTIONLINT_VERSION}"; then
    return 0
  fi
  local archive tmp
  archive="actionlint_${ACTIONLINT_VERSION}_linux_amd64.tar.gz"
  tmp="$(mktemp -d)"
  curl --proto '=https' --tlsv1.2 --silent --show-error --fail --location \
    "https://github.com/rhysd/actionlint/releases/download/v${ACTIONLINT_VERSION}/${archive}" \
    --output "${tmp}/${archive}"
  echo "${ACTIONLINT_SHA256}  ${tmp}/${archive}" | sha256sum -c -
  tar -xzf "${tmp}/${archive}" -C "${tmp}" actionlint
  sudo install -m 0755 "${tmp}/actionlint" /usr/local/bin/actionlint
  rm -rf "${tmp}"
}

install_shellcheck
install_yq
install_gitleaks
install_actionlint

/usr/bin/python3 -m venv "${REPO_ROOT}/.venv"
PIP_CONFIG_FILE=/dev/null \
  "${REPO_ROOT}/.venv/bin/pip" install --index-url https://pypi.org/simple \
  -r requirements-dev.txt -r requirements-agent.txt

# Wrappers, not symlinks: a symlink to the venv interpreter resolves through
# to system Python and never sees pyvenv.cfg. Remove any existing path first
# so install cannot follow a symlink into /usr/bin.
for tool in python python3; do
  dest="/usr/local/bin/${tool}"
  tmp="$(mktemp)"
  cat > "${tmp}" <<EOF
#!/bin/sh
exec "${REPO_ROOT}/.venv/bin/${tool}" "\$@"
EOF
  sudo rm -f "${dest}"
  sudo install -m 0755 "${tmp}" "${dest}"
  rm -f "${tmp}"
  if [[ -L "${dest}" || "$(readlink -f "${dest}")" == /usr/bin/* ]]; then
    echo "Refusing Python wrapper that points at the system interpreter: ${dest}" >&2
    exit 1
  fi
done

for tool in pytest ruff yamllint pre-commit pip-audit; do
  sudo ln -sfn "${REPO_ROOT}/.venv/bin/${tool}" "/usr/local/bin/${tool}"
done

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  "${REPO_ROOT}/.venv/bin/pre-commit" install-hooks
fi
