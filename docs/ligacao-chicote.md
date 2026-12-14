# Ligação do chicote do painel — Lancer CY / CX (2008–2016)

O Raspberry Pi trabalha em 3,3 V. **Nunca ligue 12 V, a lâmpada ou o fio do farol direto num GPIO.** Um pico da bobina ou do alternador queima o Pi. Toda entrada de 12 V passa por optoacoplador. Toda entrada de resistência (boia, sensor) passa pelo ADS1115, com o divisor do próprio módulo.

O painel original do Lancer não é um monte de lâmpadas soltas: a ETACS acende a maior parte das luzes-espia e manda o resto por CAN. Por isso a tabela abaixo não inventa pino. O manual de 2008 (Lancer CY, grupo 90, diagramas, e grupo 54A) mostra o medidor no conector **C-04**, mas o desenho é uma figura: daqui não deu para ler cada função com segurança. Meça no carro e preencha.

Fontes: manual de serviço 2008 Lancer CY publicado em [jdmfsm.info](https://www.jdmfsm.info/Auto/Japan/Mitsubishi/Lancer/CY%20CX%20Lancer%20Lancer%20Sportback%20(2008-2012)/2008%20Lancer%20CY%20Service%20Manual/site/s/72.html) (circuitos) e o PDF do grupo 54A no mesmo arquivo. Não use pinagem de Evo ou de outro ano sem conferir.

## Como medir com o multímetro

1. Desconecte a bateria no terminal negativo antes de soltar o conector do painel.
2. No conector do chicote (lado do carro, não o do medidor), ache massa: continuidade com a carroceria, resistência perto de zero. Anote o pino.
3. Religue a bateria só para medir, com o conector ainda solto do medidor. Procure +12 V permanente (bateria) e +12 V que só aparece com a chave em ON (IG1).
4. Para uma luz-espia, peça a alguém para ligar a seta, o farol ou puxar o freio de mão. O pino certo muda de 0 V para cerca de 12 V, ou o contrário, no ritmo do pisca. Anote o número do pino e se é ativo em 12 V.
5. A boia é resistência, não 12 V. Meça ohms entre o fio do marcador e a massa, com o tanque cheio e na reserva. Esses dois pontos entram na tabela `harness.analog.fuel_level.table` (ohm → %).
6. Desligue a bateria de novo antes de crimpar.

## Entrada digital de 12 V

Use um módulo de 8 canais com PC817 (entrada 3,6–24 V, saída isolada). O lado do carro alimenta o LED do opto, com resistor se o módulo não tiver. O lado do Pi é 3,3 V: coletor do opto no GPIO, emissor no GND do Pi. `harness.active_high: false` significa “GPIO vai a 0 quando o 12 V chega”, que é o que esses módulos fazem.

Não compartilhe o GND do carro com o GND do Pi através do fio de sinal. A massa do opto no lado do carro fica no carro; a massa do lado do Pi fica no Pi. É isso que isola.

Pinos BCM sugeridos, todos começando em `null` no `config.yaml` até você medir:

| Sinal | Pino do conector C-04 | BCM | Ativo |
| --- | --- | --- | --- |
| Seta esquerda |  |  | baixo |
| Seta direita |  |  | baixo |
| Farol alto |  |  | baixo |
| Farol baixo |  |  | baixo |
| Lanterna |  |  | baixo |
| Freio de mão |  |  | baixo |
| Freio (pedal) |  |  | baixo |
| Cinto |  |  | baixo |
| Porta aberta |  |  | baixo |
| Bateria |  |  | baixo |
| Óleo |  |  | baixo |
| Check engine |  |  | baixo |
| ABS |  |  | baixo |
| Airbag |  |  | baixo |
| Ré |  |  | baixo |
| Ignição (IG1) |  |  | baixo |

O velocímetro (VSS) e o sinal do tacômetro, se existirem como pulso no chicote, entram em GPIO também, mas são contagem de frequência (`harness.vss` e `harness.tach`), não liga/desliga. Calibre na rua: `pulsos_por_km = frequência × 3600 / km/h`.

## Analógico

ADS1115 em I2C (SDA pino 3, SCL pino 5, 3,3 V e GND). Endereço 0x48. Cada canal lê no máximo a escala do conversor (4,096 V na configuração do programa). A boia fica entre o canal e o GND, com pull-up de 220 Ω para 3,3 V no próprio módulo ou num resistor. Não ponha o sensor de 5 V ou 12 V direto no ADS.

| Canal | Uso | Tabela |
| --- | --- | --- |
| A0 | Boia | ohm → % no config |
| A1 | Temperatura | a preencher |
| A2 | Pressão de óleo | a preencher |
| A3 | Tensão da bateria, com divisor (ex.: 100 kΩ / 22 kΩ) para nunca passar de 4 V |  |

A prioridade `harness.priority` diz se o OBD ou o chicote ganha quando os dois existem. Com `enabled: false` o painel ignora o chicote e segue no ELM327 ou no simulador.

## CAN no lugar de alguns fios

Muita coisa do Lancer (marcha do CVT, parte das luzes) não está num fio do medidor: está no CAN dos pinos 6 (CAN-H) e 14 (CAN-L) do conector OBD, 500 kbit/s. O HAT MCP2515 escuta isso sem furar o chicote do painel. Os IDs estão em `profiles/can/lancer-2016.yaml` marcados como **a confirmar**. Ligue um sinal no YAML só depois de ver o quadro no sniffer de `/ajustes`.
