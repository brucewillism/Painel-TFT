#!/usr/bin/env bash
# Configura o Raspberry Pi OS para o cluster 1920×720 do Painel TFT.
# Idempotente: pode rodar de novo sem duplicar linhas de boot nem serviços.
#
#   sudo ./scripts/setup-pi-kiosk.sh
#   sudo ./scripts/setup-pi-kiosk.sh --hdmi HDMI-A-2
#   sudo ./scripts/setup-pi-kiosk.sh --with-overlay
#   sudo ./scripts/setup-pi-kiosk.sh --now
#
# HDMI e consoleblank só passam a valer depois de reiniciar.
# Alimentação, fusível, overlay e HAT X728: seção do README
# "Cluster 12,3\" 1920×720".
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WITH_OVERLAY=0
WITH_CAN=0
WITH_HOTSPOT=0
FAST_BOOT=0
NOW=0
CAN_OSC="${PAINEL_CAN_OSC:-12000000}"
HDMI="${PAINEL_HDMI:-HDMI-A-1}"

usage() {
  cat <<'EOF'
Uso: sudo ./scripts/setup-pi-kiosk.sh [opções]

  --hdmi HDMI-A-1|HDMI-A-2   saída de vídeo (padrão HDMI-A-1, a do lado da USB-C no Pi 4)
  --user NOME                usuário do desktop e do serviço (padrão: quem chamou o sudo)
  --with-overlay             liga o filesystem só de leitura (raspi-config). Precisa reiniciar.
  --with-can                 overlay do MCP2515 (can0, INT BCM 25) e sobe can0 no boot. Precisa reiniciar.
  --can-osc 12000000|8000000|16000000
                             cristal do HAT (padrão 12000000, Waveshare Rev 2.1 de 12 MHz).
  --with-hotspot             hotspot Wi-Fi PainelTFT no boot, para a central Android 10".
  --fast-boot                boot_delay=0, sem splash do Pi e cursor do console. Precisa reiniciar.
  --now                      sobe o backend agora; o Chromium entra no próximo login gráfico
  -h, --help                 esta ajuda

O script força 1920×720, desliga o descanso de tela, esconde o cursor,
instala o serviço lancer-painel e abre o Chromium em
http://localhost:8080/?layout=cluster
EOF
}

for _arg in "$@"; do
  if [[ "$_arg" == "-h" || "$_arg" == "--help" ]]; then
    usage
    exit 0
  fi
done

if [[ "${EUID}" -ne 0 ]]; then
  exec sudo --preserve-env=PAINEL_USER,PAINEL_HDMI,PAINEL_CAN_OSC \
    env "PAINEL_USER=${PAINEL_USER:-$USER}" \
    "$0" "$@"
fi

PI_USER="${PAINEL_USER:-${SUDO_USER:-pi}}"
HDMI="${PAINEL_HDMI:-HDMI-A-1}"
WITH_OVERLAY=0
WITH_CAN=0
WITH_HOTSPOT=0
FAST_BOOT=0
NOW=0
CAN_OSC="${PAINEL_CAN_OSC:-12000000}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --hdmi) HDMI="${2:-}"; shift ;;
    --user) PI_USER="${2:-}"; shift ;;
    --with-overlay) WITH_OVERLAY=1 ;;
    --with-can) WITH_CAN=1 ;;
    --can-osc) CAN_OSC="${2:-}"; shift ;;
    --with-hotspot) WITH_HOTSPOT=1 ;;
    --fast-boot) FAST_BOOT=1 ;;
    --now) NOW=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Opção desconhecida: $1" >&2; usage; exit 2 ;;
  esac
  shift
done

if [[ "$CAN_OSC" != "8000000" && "$CAN_OSC" != "12000000" && "$CAN_OSC" != "16000000" ]]; then
  echo "Cristal CAN inválido: $CAN_OSC (use 8000000, 12000000 ou 16000000)" >&2
  exit 2
fi

if [[ "$HDMI" != "HDMI-A-1" && "$HDMI" != "HDMI-A-2" ]]; then
  echo "HDMI inválido: $HDMI (use HDMI-A-1 ou HDMI-A-2)" >&2
  exit 2
fi
if ! id "$PI_USER" >/dev/null 2>&1; then
  echo "Usuário $PI_USER não existe." >&2
  exit 1
fi

if grep -q ' / overlay ' /proc/mounts 2>/dev/null || grep -q 'overlayroot=tmpfs' /proc/cmdline 2>/dev/null; then
  echo "Overlay ativo: remontando / como leitura-escrita para gravar a configuração."
  mount -o remount,rw / || echo "Não consegui remount,rw em /. Se a gravação falhar, desligue o overlay, rode de novo e religue."
fi

BOOT=""
for p in /boot/firmware /boot; do
  if [[ -f "$p/config.txt" || -f "$p/cmdline.txt" ]]; then
    BOOT="$p"
    break
  fi
done
if [[ -z "$BOOT" ]]; then
  echo "Não achei /boot/firmware nem /boot. Este script é para o Raspberry Pi OS. Nada foi alterado."
  exit 0
fi
mount -o remount,rw "$BOOT" 2>/dev/null || true

echo "==> Modo de vídeo 1920×720 em $BOOT ($HDMI)"
python3 "$ROOT/scripts/pi_kiosk_boot.py" --boot "$BOOT" --hdmi "$HDMI"
if [[ "$FAST_BOOT" -eq 1 || "$WITH_CAN" -eq 1 ]]; then
  echo "==> Boot rápido / CAN"
  python3 -c '
import sys
sys.path.insert(0, sys.argv[1])
import pi_kiosk_boot as boot
from pathlib import Path
boot_dir, fast, can = Path(sys.argv[2]), sys.argv[3] == "1", sys.argv[4] == "1"
cfg = boot_dir / "config.txt"
cmd = boot_dir / "cmdline.txt"
if fast and cfg.is_file():
    cfg.write_text(boot.patch_fast_text(cfg.read_text(encoding="utf-8")), encoding="utf-8")
if fast and cmd.is_file():
    cmd.write_text(boot.patch_cmdline_fast(cmd.read_text(encoding="utf-8")), encoding="utf-8")
if can and cfg.is_file():
    cfg.write_text(boot.patch_can_text(cfg.read_text(encoding="utf-8"), oscillator=int(sys.argv[5])), encoding="utf-8")
' "$ROOT/scripts" "$BOOT" "$FAST_BOOT" "$WITH_CAN" "$CAN_OSC"
fi

echo "==> Descanso de tela desligado"
if command -v raspi-config >/dev/null 2>&1; then
  raspi-config nonint do_blanking 1 || echo "raspi-config não desligou o blanking; seguem os arquivos locais."
fi
mkdir -p /etc/X11/xorg.conf.d
if [[ ! -f /etc/X11/xorg.conf.d/10-blanking.conf ]]; then
  cat > /etc/X11/xorg.conf.d/10-blanking.conf <<'EOF'
Section "ServerFlags"
    Option "BlankTime" "0"
    Option "StandbyTime" "0"
    Option "SuspendTime" "0"
    Option "OffTime" "0"
EndSection
Section "Monitor"
    Identifier "Monitor0"
    Option "DPMS" "false"
EndSection
EOF
fi
mkdir -p /etc/systemd/logind.conf.d
cat > /etc/systemd/logind.conf.d/painel-tft.conf <<'EOF'
[Login]
IdleAction=ignore
EOF
cat > /etc/profile.d/painel-tft-noblank.sh <<'EOF'
if command -v setterm >/dev/null 2>&1; then
  setterm -blank 0 -powerdown 0 >/dev/null 2>&1 || true
fi
EOF
chmod 644 /etc/profile.d/painel-tft-noblank.sh
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true
# labwc (Pi OS Bookworm/Trixie): tira o swayidle que apaga a tela
for f in "/home/$PI_USER/.config/labwc/autostart" /etc/xdg/labwc/autostart /etc/xdg/labwc-greeter/autostart; do
  if [[ -f "$f" ]] && grep -q swayidle "$f"; then
    grep -v swayidle "$f" > "$f.painel-tft" || true
    cat "$f.painel-tft" > "$f"
    rm -f "$f.painel-tft"
  fi
done

echo "==> Pacotes (Chromium e cursor)"
if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -y
  apt-get install -y curl ca-certificates python3 python3-venv || true
  apt-get install -y chromium || apt-get install -y chromium-browser || echo "AVISO: Chromium não instalado."
  apt-get install -y unclutter || apt-get install -y unclutter-xfixes || echo "AVISO: unclutter não instalado (o cluster esconde o cursor via CSS)."
  if [[ "$WITH_CAN" -eq 1 ]]; then
    apt-get install -y can-utils iproute2 || echo "AVISO: can-utils/iproute2 não instalados."
  fi
  if [[ "$WITH_HOTSPOT" -eq 1 ]]; then
    apt-get install -y network-manager || echo "AVISO: network-manager não instalado (nmcli)."
  fi
fi

if [[ ! -x "$ROOT/.venv/bin/python" ]]; then
  echo "==> Ambiente virtual"
  sudo -u "$PI_USER" python3 -m venv "$ROOT/.venv"
  sudo -u "$PI_USER" "$ROOT/.venv/bin/pip" install --upgrade pip
  sudo -u "$PI_USER" "$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
fi
chmod +x "$ROOT/scripts/"*.sh "$ROOT/scripts/pi_kiosk_boot.py" || true

echo "==> Lançador do kiosk"
cat > /usr/local/bin/painel-tft-kiosk <<EOF
#!/bin/bash
# Gerado por scripts/setup-pi-kiosk.sh — pode rodar de novo.
set -euo pipefail
export LANCER_URL="http://localhost:8080/?layout=cluster&page=gauges&nointro=1"
export LANCER_WINDOW="1920,720"
export LANCER_SCALE="1"
HDMI="${HDMI}"
if command -v wlr-randr >/dev/null 2>&1; then
  wlr-randr --output "\$HDMI" --mode 1920x720@60Hz >/dev/null 2>&1 \\
    || wlr-randr --output "\$HDMI" --mode 1920x720 >/dev/null 2>&1 \\
    || true
fi
if [[ -n "\${DISPLAY:-}" ]] && command -v xrandr >/dev/null 2>&1; then
  OUT="\$(xrandr --query 2>/dev/null | awk '/ connected/{print \$1; exit}')"
  if [[ -n "\$OUT" ]]; then
    xrandr --output "\$OUT" --mode 1920x720 >/dev/null 2>&1 || true
  fi
fi
exec "$ROOT/scripts/kiosk.sh"
EOF
chmod 755 /usr/local/bin/painel-tft-kiosk

echo "==> Serviço do painel"
SERVICE_DST=/etc/systemd/system/lancer-painel.service
DROPIN_DIR=/etc/systemd/system/lancer-painel.service.d
mkdir -p "$DROPIN_DIR"
sed "s|__ROOT__|$ROOT|g; s|__USER__|$PI_USER|g" "$ROOT/systemd/lancer-painel.service" > /tmp/lancer-painel.service.painel
install -m 644 /tmp/lancer-painel.service.painel "$SERVICE_DST"
install -m 644 "$ROOT/systemd/lancer-painel.service.d/cluster.conf" "$DROPIN_DIR/cluster.conf"
rm -f /tmp/lancer-painel.service.painel
if [[ "$WITH_CAN" -eq 1 ]]; then
  echo "==> SocketCAN can0 no boot (cristal ${CAN_OSC} Hz)"
  CAN_UNIT=/etc/systemd/system/painel-tft-can0.service
  sed "s|__ROOT__|$ROOT|g" "$ROOT/systemd/painel-tft-can0.service" > "$CAN_UNIT"
  chmod 644 "$CAN_UNIT"
  install -m 644 "$ROOT/systemd/lancer-painel.service.d/can.conf" "$DROPIN_DIR/can.conf"
  echo "Chave de 120 Ω do HAT: deixe OFF no OBD2 do carro. CAN-H pino 6, CAN-L pino 14, GND."
else
  rm -f "$DROPIN_DIR/can.conf"
fi
if [[ "$WITH_HOTSPOT" -eq 1 ]]; then
  echo "==> Hotspot Wi-Fi PainelTFT"
  HOTSPOT_UNIT=/etc/systemd/system/painel-tft-hotspot.service
  sed "s|__ROOT__|$ROOT|g" "$ROOT/systemd/painel-tft-hotspot.service" > "$HOTSPOT_UNIT"
  chmod 644 "$HOTSPOT_UNIT"
  "$ROOT/scripts/setup-hotspot.sh" || echo "AVISO: hotspot não subiu agora; o serviço tenta no boot."
fi

HAS_DESKTOP=0
if [[ -x /usr/bin/labwc || -x /usr/bin/wayfire || -d /etc/lightdm || -d /usr/share/xsessions || -d /usr/share/wayland-sessions ]]; then
  HAS_DESKTOP=1
fi

AUTOSTART_DIR="/home/$PI_USER/.config/autostart"
mkdir -p "$AUTOSTART_DIR" /etc/xdg/autostart
cat > "$AUTOSTART_DIR/lancer-painel-kiosk.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Painel TFT Cluster
Comment=Cluster 1920x720 em tela cheia
Exec=/usr/local/bin/painel-tft-kiosk
X-GNOME-Autostart-enabled=true
Terminal=false
EOF
cp "$AUTOSTART_DIR/lancer-painel-kiosk.desktop" /etc/xdg/autostart/lancer-painel-kiosk.desktop
chown "$PI_USER:$PI_USER" "/home/$PI_USER/.config" "$AUTOSTART_DIR" "$AUTOSTART_DIR/lancer-painel-kiosk.desktop"

CLUSTER_UNIT=/etc/systemd/system/painel-tft-cluster.service
sed "s|__USER__|$PI_USER|g" "$ROOT/systemd/painel-tft-cluster.service" > "$CLUSTER_UNIT"
chmod 644 "$CLUSTER_UNIT"

systemctl daemon-reload
systemctl enable lancer-painel.service
if [[ "$WITH_CAN" -eq 1 ]]; then
  systemctl enable painel-tft-can0.service
fi
if [[ "$WITH_HOTSPOT" -eq 1 ]]; then
  systemctl enable painel-tft-hotspot.service
fi
if [[ "$HAS_DESKTOP" == "1" ]]; then
  systemctl disable --now painel-tft-cluster.service >/dev/null 2>&1 || true
  systemctl disable --now lancer-painel-kiosk.service >/dev/null 2>&1 || true
  echo "Kiosk no autostart gráfico de $PI_USER (sem segundo Chromium pelo systemd)."
else
  systemctl enable painel-tft-cluster.service
  echo "Sem desktop detectado: serviço painel-tft-cluster.service habilitado (DISPLAY=:0)."
fi

if [[ "$NOW" == "1" ]]; then
  systemctl restart lancer-painel.service
  echo "Backend reiniciado."
else
  if systemctl is-active --quiet lancer-painel.service; then
    systemctl try-restart lancer-painel.service || true
  else
    systemctl start lancer-painel.service || true
  fi
fi

if [[ "$WITH_OVERLAY" == "1" ]]; then
  echo "==> Overlay somente leitura"
  if command -v raspi-config >/dev/null 2>&1; then
    raspi-config nonint do_overlayfs 0
    echo "Overlay pedido. Confirme depois do reboot com: grep overlayroot /proc/cmdline"
    echo "Atenção: data/ (viagens, SQLite) fica na memória e some ao desligar, a menos que você use outra partição gravável."
  else
    echo "raspi-config ausente. Instale o pacote raspi-config ou veja o README (overlayroot=tmpfs)." >&2
    exit 1
  fi
fi

cat <<EOF

Pronto.
  Tela:    ${HDMI} em 1920×720 (reinicie para o vídeo e o consoleblank valerem)
  Painel:  systemctl status lancer-painel
  Kiosk:   http://localhost:8080/?layout=cluster
  Android: http://10.42.0.1:8080/?layout=multimidia  (se --with-hotspot)
  CAN:     cristal ${CAN_OSC} Hz; terminação 120 Ω do HAT OFF no carro
  Usuário: ${PI_USER}

Alimentação: conversor 12 V → 5 V na ignição (ACC), com fusível no 12 V.
Corte seco da chave corrompe o cartão — use --with-overlay ou um HAT
de desligamento (Geekworm X728). Detalhes no README.
EOF
