# Histórico

## 0.11.0

- CAN: o overlay do MCP2515 deixa de assumir 16 MHz. `--can-osc` aceita 12 MHz (padrão, Waveshare Rev 2.1), 8 MHz e 16 MHz, com `spimaxfrequency` correspondente. README e `docs/can.md` explicam como ler o cristal e que a terminação de 120 Ω do HAT fica OFF no OBD2 do carro.
- `lancer-painel.service` respeita `source:` do `config.yaml`. `--with-can` instala `painel-tft-can0.service` (can0 a 500 kbit/s) e um drop-in `LANCER_SOURCE=can`.
- Se a ignição ainda não ligou, ou se OBD/CAN cai, o painel reconecta com backoff e mostra SEM ECU / LIGANDO.
- Sniffer real em `can0`, independente do simulador: IDs, bytes que mudam, exportação candump. ISO-TP aceita 0x7E8–0x7EF e manda flow-control para 0x7E0–0x7E7.
- Layout `multimidia` para central 10" 16:9 (1280×720 / 1024×600), com escala e barra de toque. Cluster 1920×720 e HUD 7" permanecem. `--with-hotspot` sobe o SSID PainelTFT.
- `config.yaml` tinha duas chaves `media:`; as duas configurações ficaram no mesmo bloco.
- Perfil CAN padrão `universal-obd2` (PID OBD2 ISO 15765). `/ajustes` troca o perfil do carro e o perfil CAN. Bitrate `auto` entre 500 e 250 kbit/s. Layout multimídia escala para qualquer central (1024×600, 1280×720, 1920×1080). O serviço `lancer-painel` e `LANCER_*` continuam iguais.

## 0.10.0


- Seis temas novos, cada um com desenho de medidor, tipo, moldura e disposição: Premium, Virtual, Corrida, Pista, Vidro e Showroom. Entram no ciclo da tecla T, em `?theme=` e nas miniaturas de `/ajustes`. As luzes-espia, a multimídia e os cartões de ECU continuam em todos.
- Corrida mostra a barra de shift light e volta/delta. Pista pisca vermelho quando um valor passa do limite.
- Papel de parede e vídeo de partida sobem por `/ajustes` para `app/static/uploads/` (fora do git). A foto escurece com `ui.wallpaper_dim`. O vídeo toca na abertura e pode ser pulado.

## 0.9.0

- Chicote opcional (`harness.enabled`): digitais com debounce e detecção de pisca, VSS/tacômetro por frequência e ADS1115 com tabela ohm→%. A prioridade por sinal escolhe OBD ou chicote. Luzes-espia novas no cluster (ABS, óleo, bateria, airbag, ré, freio), seta piscando. Esquema em `docs/ligacao-chicote.md`. 12 V nunca entra no GPIO.
- CAN: overlay MCP2515 no `setup-pi-kiosk.sh --with-can`. Escuta configurável. IDs do Lancer em `profiles/can/lancer-2016.yaml`, todos desligados e marcados a confirmar. FuelTech FTCAN 2.0 (pacotes simplificados do manual) decodifica boost, lambda/AFR, óleo e RPM. Haltech, Link, ECUMaster, AEM e MegaSquirt ficam no gancho. Sniffer em `/ajustes`. O modo `source: can` continua o OBD ISO 15765 no lugar do ELM.
- Multimídia simulada no centro (tecla M), com velocidade e RPM nas laterais. Dongle recomendado: Carlinkit CPC200-CCPA com o receptor LIVI. Ré ou airbag devolvem o cluster.
- Standby (`power.enabled`) em vez de desligar na hora: acorda com ignição, porta, desarme ou pulso, e pede corte depois de X minutos se a tensão cair. X728 fica opcional.
- `--fast-boot` grava `boot_delay=0`, sem splash e sem cursor do console. Atualização por git pull em `/ajustes`, desligada até `update.enabled`, com volta ao commit anterior se o pull falhar.
- Lista de peças e preços vistos em dezembro de 2026: `docs/pecas-ghost.md`.

## 0.8.0

- Em `/ajustes`, busca de modelos 3D no Sketchfab (miniatura, autor, licença, faces) com paginação. Licenças NC aparecem em destaque. Sem internet a busca avisa e os modelos já baixados continuam.
- O token pessoal fica só em `data/sketchfab_token` (modo 600). A página mostra “conectado” e não devolve o token. Se o token não baixar, o README descreve o OAuth (client_id em `companion.sketchfab_client_id`).
- O download prefere GLB; se vier zip glTF, vira GLB. Draco/meshopt tenta o gltf-transform quando há Node; senão a biblioteca avisa. Textura acima de 20 MB (ou a opção leve) desce para 2048 ou 1024. Rotação Y, escala e pintura ficam salvas por modelo. O cluster troca o carro ativo pelo WebSocket, sem reiniciar.

## 0.7.1

- A vista Carro passa a ser um visor glTF/GLB com PBR, reflexo de ambiente, sombra suave, cor de pintura e luz conforme o tema. Teto de 30 fps; se o quadro cair, o último frame fica parado.
- Não há um GLB de Lancer no repositório. O modelo incluso é o sedã CC0 da Innerscene. Um .glb seu entra por `/ajustes` (até 20 MB, sem Draco) em `app/static/models/uploads/car.glb`.

## 0.7.0

- Vistas do cluster (tecla **V**): info/mapa, carro, gráficos ao vivo, falhas, computador de viagem e galeria de temas. Os medidores laterais ficam no lugar.
- Carro 2.5D no centro (Lancer sedã 2008–2017 e outras silhuetas), cor escolhida, desenho que dá para parar no Pi 4.
- Gráficos de RPM, velocidade, temperatura e acelerador. Consumo em km/l (MAF, ou MAP/IAT se não houver MAF), média, distância, tempo e combustível da viagem.
- Falhas OBD em português (tabela local P0xxx), gravadas e pendentes. O simulador começa com P0420 e P0301. Apagar pede confirmação.
- Fundo animado opcional (`ui.cluster_fx`), desligado no tema Noite quando está em automático.
- Abertura com o logo PAINEL TFT e a varredura dos ponteiros. Página `/ajustes` no celular (PIN da rede) para tema, carro, cartões, vista e falhas.

## 0.6.0

- Temas visuais completos no cluster 1920×720 (medidor, tipo, moldura e fundo): HUD (padrão, wireframe ciano), Clássico (analógico, aro cromado, ponteiro laranja), Moderno, Gamer, Esportivo e Retrô. O tema Noite reduz o brilho para dirigir no escuro.
- Escolha por `ui.theme`, `PAINEL_THEME` / `LANCER_THEME`, URL `?theme=` e, sem toque, a tecla **T** ou `POST /api/theme/cycle`. À noite (`ui.night_mode`) o brilho dos números cai sem trocar o tema.
- No layout de 7" o Clássico continua nos medidores vermelhos; os outros temas só recolorem o HUD, sem mudar a grade.

## 0.5.0

- Cluster 1920×720 para o LCD barra de 12,3" no lugar do painel de instrumentos: velocidade à esquerda, rotação à direita, e no centro marcha, combustível, temperatura, tensão, viagem, avisos, relógio e mapa. O HUD de 7" (800×480) continua igual.
- Escolha do formato por `ui.layout` (`auto`, `cluster`, `compact`), por `PAINEL_LAYOUT` / `LANCER_LAYOUT` e pela URL `?layout=cluster` ou `?layout=compact`. Em `auto`, 1920×720 cai no cluster. A URL tem prioridade. Para deixar o cluster fixo, `layout: cluster` ou o serviço que o kiosk instala.
- `scripts/setup-pi-kiosk.sh` (idempotente): HDMI 1920×720, sem descanso de tela, cursor oculto, `lancer-painel.service` no boot e Chromium em kiosk em `http://localhost:8080/?layout=cluster`. `--with-overlay` liga o filesystem só de leitura via `raspi-config`. O README descreve o conversor 12 V→5 V na ignição, o fusível e o HAT Geekworm X728.

## 0.4.3

- Versão anterior publicada: painel universal, HUD wireframe e perfis de veículo.
