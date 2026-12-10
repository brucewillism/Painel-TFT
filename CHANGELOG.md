# Histórico

## 0.5.0

- Cluster 1920×720 para o LCD barra de 12,3" no lugar do painel de instrumentos: velocidade à esquerda, rotação à direita, e no centro marcha, combustível, temperatura, tensão, viagem, avisos, relógio e mapa. O HUD de 7" (800×480) continua igual.
- Escolha do formato por `ui.layout` (`auto`, `cluster`, `compact`), por `PAINEL_LAYOUT` / `LANCER_LAYOUT` e pela URL `?layout=cluster` ou `?layout=compact`. Em `auto`, 1920×720 cai no cluster. A URL tem prioridade. Para deixar o cluster fixo, `layout: cluster` ou o serviço que o kiosk instala.
- `scripts/setup-pi-kiosk.sh` (idempotente): HDMI 1920×720, sem descanso de tela, cursor oculto, `lancer-painel.service` no boot e Chromium em kiosk em `http://localhost:8080/?layout=cluster`. `--with-overlay` liga o filesystem só de leitura via `raspi-config`. O README descreve o conversor 12 V→5 V na ignição, o fusível e o HAT Geekworm X728.

## 0.4.3

- Versão anterior publicada: painel universal, HUD wireframe e perfis de veículo.
