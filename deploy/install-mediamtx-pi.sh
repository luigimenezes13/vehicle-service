#!/usr/bin/env bash
# Instalador de MediaMTX no Raspberry Pi (Debian/Raspberry Pi OS).
# Uso: scp -r deploy/ luigibmenezes@lprhost:/tmp/vehicle-deploy/
#      ssh luigibmenezes@lprhost "sudo bash /tmp/vehicle-deploy/install-mediamtx-pi.sh"

set -euo pipefail

MEDIAMTX_VERSION="${MEDIAMTX_VERSION:-1.9.3}"
ARCH="linux_arm64v8"  # Raspberry Pi 4/5 64-bit
TARBALL="mediamtx_v${MEDIAMTX_VERSION}_${ARCH}.tar.gz"
URL="https://github.com/bluenviron/mediamtx/releases/download/v${MEDIAMTX_VERSION}/${TARBALL}"
DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Este script precisa rodar como root (sudo)." >&2
  exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
  apt-get update
  apt-get install -y curl
fi

tmpdir=$(mktemp -d)
trap 'rm -rf "$tmpdir"' EXIT

echo "Baixando MediaMTX v${MEDIAMTX_VERSION}..."
curl -fsSL "${URL}" -o "${tmpdir}/${TARBALL}"
tar -xzf "${tmpdir}/${TARBALL}" -C "${tmpdir}"
install -m 0755 "${tmpdir}/mediamtx" /usr/local/bin/mediamtx

install -d -m 0755 /etc/mediamtx
install -m 0644 "${DEPLOY_DIR}/mediamtx.yml" /etc/mediamtx/mediamtx.yml

install -m 0644 "${DEPLOY_DIR}/mediamtx.service" /etc/systemd/system/mediamtx.service
install -m 0644 "${DEPLOY_DIR}/vehicle.service" /etc/systemd/system/vehicle.service

systemctl daemon-reload
systemctl enable --now mediamtx.service
systemctl restart vehicle.service

echo "Pronto. Status:"
systemctl --no-pager status mediamtx.service vehicle.service | head -40
echo
echo "HLS deve estar em http://$(hostname -I | awk '{print $1}'):8888/cam-default/index.m3u8"
