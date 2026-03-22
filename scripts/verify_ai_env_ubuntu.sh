#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]] && ! command -v sudo >/dev/null 2>&1; then
  echo "[ERROR] This script needs root or sudo privileges."
  exit 1
fi

run_cmd() {
  if [[ "${EUID}" -eq 0 ]]; then
    "$@"
  else
    sudo "$@"
  fi
}

log() {
  echo "[INFO] $*"
}

warn() {
  echo "[WARN] $*"
}

ok() {
  echo "[OK] $*"
}

is_ubuntu_2204() {
  if [[ -f /etc/os-release ]]; then
    # shellcheck disable=SC1091
    source /etc/os-release
    [[ "${ID:-}" == "ubuntu" && "${VERSION_ID:-}" == "22.04" ]]
    return
  fi
  return 1
}

if is_ubuntu_2204; then
  ok "Detected Ubuntu 22.04."
else
  warn "This script is designed for Ubuntu 22.04. Continuing anyway."
fi

APT_UPDATED=0
ensure_apt_package() {
  local pkg="$1"
  if dpkg -s "${pkg}" >/dev/null 2>&1; then
    ok "APT package installed: ${pkg}"
    return
  fi
  warn "APT package missing: ${pkg} (installing)"
  if [[ "${APT_UPDATED}" -eq 0 ]]; then
    run_cmd apt-get update -y
    APT_UPDATED=1
  fi
  run_cmd apt-get install -y "${pkg}"
  ok "APT package installed now: ${pkg}"
}

ensure_cmd() {
  local cmd="$1"
  local pkg="$2"
  if command -v "${cmd}" >/dev/null 2>&1; then
    ok "Command available: ${cmd}"
    return
  fi
  warn "Command missing: ${cmd} (from ${pkg})"
  ensure_apt_package "${pkg}"
}

log "Checking system commands and packages..."
ensure_cmd python3.11 python3.11
ensure_apt_package python3.11-venv
ensure_cmd pip3 python3-pip
ensure_cmd git git
ensure_cmd nginx nginx
ensure_cmd supervisord supervisor
ensure_cmd systemctl systemd
ensure_apt_package postgresql
ensure_apt_package redis-server

log "Ensuring runtime libs for image dependencies..."
ensure_apt_package libgl1
ensure_apt_package libglib2.0-0

log "Checking and installing Python packages..."
PYTHON_BIN="python3.11"

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "[ERROR] python3.11 not found after install step."
  exit 1
fi

run_cmd "${PYTHON_BIN}" -m pip install --upgrade pip

declare -A PIP_PACKAGE_BY_IMPORT=(
  ["fastapi"]="fastapi"
  ["uvicorn"]="uvicorn"
  ["sqlalchemy"]="sqlalchemy"
  ["psycopg"]="psycopg[binary]"
  ["redis"]="redis"
  ["httpx"]="httpx"
  ["multipart"]="python-multipart"
  ["pydantic_settings"]="pydantic-settings"
  ["cv2"]="opencv-python-headless"
  ["PIL"]="Pillow"
)

for import_name in "${!PIP_PACKAGE_BY_IMPORT[@]}"; do
  if "${PYTHON_BIN}" -c "import ${import_name}" >/dev/null 2>&1; then
    ok "Python import available: ${import_name}"
    continue
  fi
  pkg="${PIP_PACKAGE_BY_IMPORT[${import_name}]}"
  warn "Python import missing: ${import_name} (installing ${pkg})"
  run_cmd "${PYTHON_BIN}" -m pip install "${pkg}"
  "${PYTHON_BIN}" -c "import ${import_name}" >/dev/null 2>&1
  ok "Python import available now: ${import_name}"
done

log "Checking PostgreSQL and Redis services..."
if systemctl list-unit-files >/dev/null 2>&1; then
  if systemctl list-unit-files | grep -Eq '^postgresql(\@.*)?\.service'; then
    run_cmd systemctl enable postgresql >/dev/null 2>&1 || true
    run_cmd systemctl restart postgresql
    if command -v pg_lsclusters >/dev/null 2>&1; then
      pg_unit="$(pg_lsclusters | awk 'NR>1 && $3==\"online\" {print \"postgresql@\"$1\"-\"$2\".service\"; exit}')"
      if [[ -n "${pg_unit}" ]]; then
        run_cmd systemctl enable "${pg_unit}" >/dev/null 2>&1 || true
        run_cmd systemctl restart "${pg_unit}" || true
      fi
    fi
    ok "PostgreSQL service check completed."
  else
    warn "PostgreSQL unit not found in systemd unit files."
  fi

  if systemctl list-unit-files | grep -Eq '^redis-server(\@.*)?\.service'; then
    run_cmd systemctl enable redis-server >/dev/null 2>&1 || true
    run_cmd systemctl restart redis-server
    ok "Redis service check completed."
  else
    warn "Redis unit not found in systemd unit files."
  fi
else
  warn "systemctl list-unit-files failed in current environment; skipping service enable/restart."
fi

echo
echo "========== Final Verification =========="
for c in python3.11 pip3 git nginx supervisord systemctl; do
  if command -v "${c}" >/dev/null 2>&1; then
    echo "[OK] ${c}: $(command -v "${c}")"
  else
    echo "[FAIL] ${c}: not found"
  fi
done

for m in fastapi uvicorn sqlalchemy psycopg redis httpx multipart pydantic_settings cv2 PIL; do
  if "${PYTHON_BIN}" -c "import ${m}" >/dev/null 2>&1; then
    echo "[OK] python import ${m}"
  else
    echo "[FAIL] python import ${m}"
  fi
done

if command -v psql >/dev/null 2>&1; then
  echo "[OK] psql: $(psql --version)"
else
  echo "[FAIL] psql: not found"
fi

if command -v redis-server >/dev/null 2>&1; then
  echo "[OK] redis-server: $(redis-server --version | head -n 1)"
else
  echo "[FAIL] redis-server: not found"
fi

echo "========================================"
echo "Done."
