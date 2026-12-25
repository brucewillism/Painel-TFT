#!/usr/bin/env bash
# Hotspot Wi-Fi PainelTFT para a central Android 10" abrir o painel.
# A senha NÃO fica no git: nasce em /var/lib/painel-tft/hotspot.psk (modo 600).
#
#   sudo ./scripts/setup-hotspot.sh          # cria a conexão e sobe agora
#   sudo ./scripts/setup-hotspot.sh --up     # só sobe (usado pelo systemd)
set -euo pipefail

SSID="${PAINEL_HOTSPOT_SSID:-PainelTFT}"
CONN="PainelTFT"
STATE_DIR="${PAINEL_HOTSPOT_DIR:-/var/lib/painel-tft}"
PSK_FILE="$STATE_DIR/hotspot.psk"
IFACE="${PAINEL_HOTSPOT_IFACE:-wlan0}"
MODE="install"

usage() {
  cat <<'EOF'
Uso: sudo ./scripts/setup-hotspot.sh [--up] [--ssid NOME] [--iface wlan0]

  --up         só ativa a conexão já criada (boot)
  --ssid NOME  SSID (padrão PainelTFT)
  --iface IF   interface Wi-Fi (padrão wlan0)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --up) MODE="up" ;;
    --ssid) SSID="${2:-}"; CONN="$SSID"; shift ;;
    --iface) IFACE="${2:-}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opção desconhecida: $1" >&2; usage; exit 2 ;;
  esac
  shift
done

if [[ "${EUID}" -ne 0 ]]; then
  exec sudo --preserve-env=PAINEL_HOTSPOT_SSID,PAINEL_HOTSPOT_DIR,PAINEL_HOTSPOT_IFACE "$0" "$@"
fi

if ! command -v nmcli >/dev/null 2>&1; then
  echo "nmcli não encontrado. No Raspberry Pi OS Bookworm/Trixie instale network-manager." >&2
  exit 1
fi

mkdir -p "$STATE_DIR"
chmod 700 "$STATE_DIR"

ensure_psk() {
  if [[ -f "$PSK_FILE" ]]; then
    PSK="$(tr -d '\n' < "$PSK_FILE")"
    if [[ ${#PSK} -ge 8 ]]; then
      return
    fi
  fi
  PSK="$(python3 - <<'PY'
import secrets, string
alphabet = string.ascii_letters + string.digits
print("".join(secrets.choice(alphabet) for _ in range(12)))
PY
)"
  umask 077
  printf '%s\n' "$PSK" > "$PSK_FILE"
  chmod 600 "$PSK_FILE"
}

ensure_psk

if [[ "$MODE" == "install" ]]; then
  if ! nmcli -t -f NAME connection show | grep -Fxq "$CONN"; then
    nmcli connection add type wifi ifname "$IFACE" con-name "$CONN" autoconnect yes ssid "$SSID"
  fi
  nmcli connection modify "$CONN" \
    802-11-wireless.mode ap \
    802-11-wireless.band bg \
    ipv4.method shared \
    wifi-sec.key-mgmt wpa-psk \
    wifi-sec.psk "$PSK"
  echo "Hotspot $SSID pronto. Senha em $PSK_FILE (não versionar)."
  echo "Na central Android: conecte em $SSID e abra http://10.42.0.1:8080/?layout=multimidia"
fi

nmcli connection up "$CONN"
echo "Hotspot $SSID ativo em $IFACE."
