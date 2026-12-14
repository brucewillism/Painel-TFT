# Peças para chegar perto do painel comercial

Preços vistos em 14 de dezembro de 2026. Loja e anúncio mudam; confira antes de comprar. O que não tinha preço claro na busca ficou sem número.

| Peça | Para quê | Onde | Preço visto |
| --- | --- | --- | --- |
| HAT Waveshare RS485/CAN (MCP2515 + SN65HVD230) | CAN 500 kbit/s nos pinos 6 e 14 do OBD, no lugar do ELM quando quiser | [Amazon.com.br B07VMB1ZKH](https://www.amazon.com.br/RS485-CAN-HAT-comunica%C3%A7%C3%A3o-Transceptor/dp/B07VMB1ZKH) | R$ 159,22 (anúncio internacional, taxas inclusas no preço mostrado) |
| Módulo optoacoplador PC817, 8 canais, entrada até 24 V | Isolar seta, farol, freio, porta e ignição. Um módulo cobre 8 sinais; o restante pede outro | [RoboBuilders](https://www.robobuilders.com.br/produto/modulo-isolador-optico-optoacoplador-pc817-8-canais-36-24v.html) | R$ 60,77 (ou R$ 57,73 no Pix, na página) |
| ADS1115, módulo I2C | Boia, temperatura e pressão, em 3,3 V | [Mercado Livre MLB2038776439](https://www.mercadolivre.com.br/modulo-conversor-analogico-digital-ads1115/p/MLB2038776439) | R$ 22,32 em 7 de dezembro de 2026 |
| Carlinkit CPC200-CCPA | CarPlay e Android Auto sem fio no Pi 4, com o receptor LIVI | [Amazon.com.br B09ZQJXWVW](https://www.amazon.com.br/CarlinKit-principal-atualiza%C3%A7%C3%A3o-aplicativo-integrado/dp/B09ZQJXWVW) | R$ 342,76 no anúncio; a parcela mostrava R$ 360,80. Há um Carlinkit 5.0 no Mercado Livre por R$ 305,99 ([MLB38283088](https://www.mercadolivre.com.br/adaptador-carlinkit-50-carplay-sem-fio-para-apple-android-auto-usb/p/MLB38283088), 6 de dezembro de 2026) — confira se o modelo é mesmo CCPA (USB 1314:152x). Dongle só de “CarPlay sem fio para rádio de fábrica” não serve |
| Conector do medidor e fios | Emenda no chicote, sem cortar o original se der para usar pino de reparo | loja de autoelétrico | não pesquisei um preço único |
| Geekworm X728 | Já está no orçamento do kiosk: desliga o Pi limpo e pode religar. O standby usa a ignição; o X728 entra no corte por bateria se você ligar `power.x728` | documentação do próprio HAT | — |

O receptor no Pi 4 é o [LIVI](https://github.com/BBleae/LIVI) (CarPlay e Android Auto, dongle CCPA, vídeo acelerado). O node-carplay / react-carplay antigo falha com iOS recente: em julho de 2026 um relato no Pi mostrou sessão aberta e nenhum quadro de vídeo ([Acid Alchamy](https://acidalchamy.com/blog/carplay-raspberry-pi-ios-26)). O LIVI pede Raspberry Pi OS Trixie no Pi 4 por causa do OpenGL ES 3. Sem o dongle, `/ajustes` abre a tela de multimídia simulada e a velocidade continua nas laterais.

CAN de injeção: FuelTech FTCAN 2.0 (pacotes simplificados do manual FT450/550/600) já decodifica. Haltech, Link, ECUMaster e AEM ficam no gancho até o YAML do seu firmware — o mapa não é único.
