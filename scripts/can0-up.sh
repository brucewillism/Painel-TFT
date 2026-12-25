#!/usr/bin/env bash
# Sobe can0. BITRATE=auto tenta 500000 e depois 250000; se não houver tráfego, fica em 500000.
set -euo pipefail

IFACE="${CAN_IFACE:-can0}"
BITRATE="${CAN_BITRATE:-auto}"
IP_BIN="${IP_BIN:-/sbin/ip}"
if [[ ! -x "$IP_BIN" ]]; then
  IP_BIN="$(command -v ip || true)"
fi
if [[ -z "$IP_BIN" ]]; then
  echo "comando ip não encontrado (instale iproute2)" >&2
  exit 1
fi

for _ in 1 2 3 4 5 6 7 8 9 10; do
  if "$IP_BIN" link show "$IFACE" >/dev/null 2>&1; then
    break
  fi
  sleep 0.3
done

if ! "$IP_BIN" link show "$IFACE" >/dev/null 2>&1; then
  echo "interface $IFACE ainda não existe (overlay MCP2515 / reboot?)" >&2
  exit 1
fi

bring_up() {
  local rate="$1"
  "$IP_BIN" link set "$IFACE" down >/dev/null 2>&1 || true
  "$IP_BIN" link set "$IFACE" up type can bitrate "$rate"
}

heard() {
  if command -v candump >/dev/null 2>&1; then
    timeout 0.6 candump -n 1 "$IFACE" >/dev/null 2>&1
    return $?
  fi
  return 1
}

if [[ "$BITRATE" == "auto" ]]; then
  chosen=500000
  locked=0
  for rate in 500000 250000; do
    bring_up "$rate"
    if heard; then
      chosen="$rate"
      locked=1
      break
    fi
  done
  if [[ "$locked" -eq 0 ]]; then
    bring_up 500000
    chosen=500000
    echo "$IFACE up type can bitrate $chosen (auto, sem tráfego ainda)"
  else
    echo "$IFACE up type can bitrate $chosen (auto, tráfego detectado)"
  fi
else
  bring_up "$BITRATE"
  echo "$IFACE up type can bitrate $BITRATE"
fi
