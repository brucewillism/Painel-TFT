# CAN — universal e Lancer HL 2016

O perfil padrão é `profiles/can/universal-obd2.yaml`: OBD2 ISO 15765, sem
IDs proprietários. Troque o perfil em `/ajustes` (Universal, Lancer 2016,
FuelTech…). O bitrate `auto` tenta 500 kbit/s e depois 250 kbit/s.

HAT: **Waveshare RS485 CAN HAT**. A revisão atual (2.1) traz cristal de
**12 MHz**. A revisão antiga (1.0) usava 8 MHz. Alguns clones usam 16 MHz.
O overlay do Linux precisa do valor certo; senão `can0` até aparece, mas
o bitrate sai errado e o barramento fica mudo.

## Como ler o cristal

Na face do HAT há um cristal metálico de dois terminais. A inscrição é
parecida com `12.000`, `8.000` ou `16.000` (MHz). Esse número, em hertz,
é o `oscillator=` do `config.txt`.

```bash
sudo ./scripts/setup-pi-kiosk.sh --with-can --can-osc 12000000
# 8 MHz:  --can-osc 8000000
# 16 MHz: --can-osc 16000000
```

O padrão é `12000000` com `spimaxfrequency=2000000`. Em 8 MHz o SPI cai
para `1000000`, como no wiki da Waveshare.

## Terminação de 120 Ω

O HAT tem chave ou jumper de resistor de 120 Ω entre CAN-H e CAN-L.
**No OBD2 do Lancer essa terminação fica OFF.** O carro já tem resistores
nas duas pontas do barramento. Uma terceira carga baixa demais a
impedância e a comunicação falha (erros, ECU que some, ELM que não fala).

Ligue só:

- OBD pino 6 → CAN-H do HAT
- OBD pino 14 → CAN-L do HAT
- OBD pino 4 ou 5 → GND do HAT

Não alimente o HAT pelo 12 V do pino 16. O Pi já alimenta o HAT pelo
conector de 40 pinos.

## Boot

`--with-can` instala `painel-tft-can0.service`, que espera `can0` e executa:

```bash
sudo ip link set can0 up type can bitrate 500000
```

`lancer-painel.service` sobe depois disso. Sem `--with-can`, a fonte
continua a do `config.yaml` (`simulator`, `obd` ou `can`).
`CAN_BITRATE=auto` (padrão do serviço) tenta 500000 e 250000.

## Sniffer

Com `source: can` (ou `can.mode: listen`) o painel abre um segundo socket
em `can0` e publica os quadros em `/ajustes`. Dá para ver ID, bytes,
contador, quais bytes mudaram e exportar `/api/can/sniff/export` no
formato `candump`. Os IDs em `profiles/can/lancer-2016.yaml` continuam
`enabled: false` até você confirmar no carro.

Pedido OBD: `0x7DF`. Respostas aceitas: `0x7E8`–`0x7EF`. O flow-control
ISO-TP sai no ID físico da ECU (`0x7E8` → `0x7E0`), não no broadcast.
