# Cerato OS: contexto do projeto

Este documento junta tudo o que importa da conversa em que a **Argo OS** foi feita (sessão
"Launcher personalizado York K1000", 5/12/2026) e o que muda para o novo carro. Serve para
continuar o trabalho em qualquer sessão nova sem perder o histórico.

## 1. O carro novo

| | Argo OS (original) | **Cerato OS (este repositório)** |
|---|---|---|
| Carro | Fiat Argo 2022 1.0 Firefly, manual, branco | **Kia Cerato 2012 SX3, preto** |
| Placa | RNH0F33 (Mercosul) | **PFD3G95** (Mercosul) |
| Câmbio | manual 5 marchas | **automático** |
| Central | Essgoo 9"/10", Android, **1 GB de RAM** (fraca) | **York K1000, Android 15, octa-core, 4 GB de RAM** (confirmado pelo dono em 07/12/2026; antes estava anotado 2 GB) |
| Região do mapa | Vale do Paranhana (Taquara, Parobé, Igrejinha, Três Coroas) | **Rio Grande do Sul inteiro**, base em Três Coroas |
| Pacote Android | `io.github.argoos` | `io.github.ceratoos` (instala ao lado, não substitui) |
| Onde fica o código | `argo-launcher`, branch `main` | repositório próprio **`cerato-os`**, branch `main` (público) |

## 2. O que é o sistema

Uma **launcher** (tela inicial) própria para a central multimídia, com visual escuro e detalhes em
vermelho, inspirado no painel da Tesla. Não tem ligação com a rede do carro (CAN/OBD): todos os dados
vêm do GPS da central, do celular por Bluetooth e do que o dono digita.

**Arquitetura**
- `web/index.html` (~75 KB, um arquivo só): toda a interface, em HTML/CSS/JS + three.js. Roda no
  navegador como **simulador** e é o mesmo código empacotado no APK. Tela de projeto 1280x720,
  escalada para caber em qualquer tela.
- `android/`: casca nativa em Kotlin com uma WebView carregando `web/`.
  - `MainActivity.kt`: WebView, botão Voltar (`window.ceratoBack()`), pedido de tela inicial.
  - `Bridge.kt`: ponte `window.CeratoNative.*` (GPS, abrir apps, tela dividida, mídia, volume).
  - `PhoneListenerService.kt`: NotificationListener que lê a sessão de mídia (Spotify) e notificações.
  - `Updater.kt`: lê `dist/version.json` no GitHub, baixa o APK e chama o instalador.
  - `Bus.kt`: eventos nativo → página (`window.ceratoNativeEvent(tipo, dados)`).
- `tools/build-apk.sh`: gera o APK assinado (precisa de JDK 17+ e Android SDK).
- `tools/mkregion.py`: monta `web/region.json` a partir do Overpass (OpenStreetMap).
- `tools/convert_dae.py` e `tools/lowpoly.mjs`: pipeline do carro 3D (export do SketchUp → GLB
  com Draco → versões leve e low poly). Os nomes de material (`Carro_Pintura`, `Carro_Vidros`, …)
  vêm do modelo do Argo.

**Telas**
1. **Início**: carro 3D girando (showroom), tanque e autonomia estimados, km do dia, média,
   lembretes (óleo, rodízio, licenciamento), música, clima, apps.
2. **Dirigir**: estrada 3D estilo Tesla seguindo a rota real, carro visto de trás, velocidade, placa
   de limite, marcha sugerida, card de curva (compacto, cresce perto da manobra), previsão de
   chegada, música e mapa em PiP (arrastável, ampliável).
3. **Ajustes**: cor do carro, cor de destaque, Desempenho (Básico / Leve / Alta qualidade), Celular
   (permissão de música e notificações), Atualizações pelo GitHub, simulação de viagem.

**Mapa e navegação**: mapa próprio offline (OpenStreetMap, rota por Dijkstra na central, sem
internet nem chave de API); opção online com MapLibre + OpenFreeMap; Waze/Google Maps abertos em
tela dividida (o Android não deixa uma launcher embutir outro app).

**Celular**: Spotify no celular → Bluetooth (AVRCP) → a central publica uma sessão de mídia que a
launcher lê. Notificações que chegam na central aparecem na tela e abaixam o volume por 4 s.
Detalhes e alternativas em [celular.md](celular.md).

## 3. Histórico da Argo OS (12 commits, 5/12/2026)

1. Simulador com mapa OpenStreetMap do Vale do Paranhana.
2. Simulador em tela inteira; controles de simulação nos Ajustes.
3. Modo Dirigir segue a rota real em 3D.
4. Início só com o carro 3D real; mapa e navegação ficam na tela Dirigir.
5. Placa Mercosul RNH0F33 no Argo 3D (dianteira e traseira).
6. Card de curva compacto; notificações do celular com volume abaixado.
7. **v0.3.0**: APK Android com GPS real, música, notificações e atualização pelo GitHub.
8. APK em `dist/` com link fixo; atualizador lê `dist/version.json`.
9. **v0.3.1**: só como tela inicial (HOME), sem ícone.
10. **v0.3.2**: modo de teste como aplicativo (ícone na gaveta, Voltar sai do app).
11. **v0.3.3**: modo leve. O dono disse: *"a passagem de tela de uma para outra é muito pesada,
    tudo travado"*.
12. **v0.3.4**: modo básico low poly. O dono pediu: *"uma visualização bem básica, low poly, que
    não gaste muito processamento. A minha central multimídia tem só 1 GB."*

Simulador publicado (artifact): https://claude.ai/artifact/BmmfNxB83FsnNiR5NaQmgS

## 4. Lições de desempenho (valem para o Cerato também)

Medidas num ambiente deliberadamente fraco (CPU 4x mais lenta, gráfico por software):

| | v0.3.2 | v0.3.3 (Leve) | v0.3.4 (Básico) |
|---|---|---|---|
| Início | 4 fps | 28 fps | 58 fps |
| Dirigir | 5 fps | 19 fps | 50 fps |
| Troca de tela | 1,4 s | 0,1 s | 0,05 s |

O que travava e como foi resolvido:
- `backdrop-filter: blur` nos cards: o Android refazia o desfoque a cada quadro do 3D. Agora usa
  fundo sólido.
- Trocar de tela ligava e desligava a neblina (fog), o que obriga o three.js a recompilar todos os
  shaders. Agora a neblina fica sempre ligada e só a distância muda; os shaders são pré-compilados.
- Carro pesado: 415 mil triângulos → 190 mil (Leve) → **17 mil (Básico)**.
- 3D na resolução real da tela (não 2x); Início a 20 qps, Dirigir a 30 qps; o 3D para quando um
  painel está aberto ou o app está em segundo plano.
- Decodificador Draco em WebAssembly.
- Básico: sem reflexos, sem brilho, sem antialias; os modelos grandes nem são carregados.

A York K1000 é octa-core com Android 15, provavelmente mais forte que a Essgoo de 1 GB. O padrão no
APK ainda é **Básico**; depois de testar no carro dá para subir o padrão para Leve ou Alta.

## 5. O que já foi adaptado neste branch

- Nome do app **Cerato OS**, pacote `io.github.ceratoos`, ponte JS `CeratoNative`, armazenamento
  `ceratoos.*` (não mistura com a Argo OS).
- Texto da tela: "Cerato 2012 · SX3"; cor padrão do carro **Preto**; "Cor do Cerato" nos Ajustes.
- Atualizador lê `cerato-os`, branch `main` (`UPDATE_REPO`/`UPDATE_BRANCH`; até a v0.3.1 era `argo-launcher`, branch `cerato`), para nunca instalar o APK do Argo por cima. Como o repositório é público, a central atualiza e baixa o mapa sem login.
- Versão reiniciada em 0.1.0 (versionCode 1). `dist/` sem APK até o primeiro build.
- Documentação: Essgoo → York K1000.

## 5b. Feito na segunda rodada (6/12/2026)

- **Placa PFD3G95** no carro 3D.
- **Câmbio automático**: o quadro "Marcha sugerida" virou **Rumo** (bússola pelo GPS: N, NE, L, SE, S,
  SO, O, NO e graus). Sem ligação com o carro não dá para saber P/R/N/D.
- **Mapa do RS inteiro, offline** (OpenStreetMap, extrato de openstreetmap.fr):
  - `tools/mkstate.py` gera o pacote: tiles de desenho em 3 níveis (estado / 64 km / 8 km),
    `graph.bin` com 577 mil cruzamentos e 783 mil trechos de rua, 11 mil lugares e 94 mil ruas
    para a busca. Zip: ~56 MB (`dist/mapa-rs.zip`); descompactado: ~125 MB.
  - Rota: A* num Web Worker (não trava a tela). Medido no computador: Três Coroas → Porto Alegre
    92,6 km / 78 min; → Uruguaiana 715 km; cada uma em ~0,6 s.
  - Tempo de viagem pela velocidade da via (placa `maxspeed` do OSM ou padrão por tipo de via).
  - O mapa da tela carrega só os tiles visíveis (no máximo ~80 na memória); a estrada 3D é montada
    com as ruas num raio de ~1 km do carro e refeita a cada 600 m.
  - Busca de destino com teclado: cidades, vilas, bairros, localidades e ruas ("Rua Tal, Cidade"),
    mais os destinos recentes.
  - O APK traz embutido só um mapa pequeno do Vale do Paranhana (`web/mapa-base/`, 2 MB). O pacote
    do RS é instalado uma vez em Ajustes → Mapa do RS (importar o zip ou baixar), fica em
    `files/mapa/` e a página lê em `/mapa/` (`MapPack.kt`, `WebViewAssetLoader`).
  - Simulador: crie `web/mapa/` com o pacote descompactado (fica fora do git).
- APK v0.1.0 (pacote `io.github.ceratoos`), assinado com chave nova (`android/keystore/`, fora do git).
- Modo de desempenho padrão: **Básico**. A central tem 4 GB (não 2 GB): dá para testar Leve em Ajustes → Desempenho e comparar pelo medidor de fluidez do Diagnóstico.

## 5c. Terceira rodada (v0.2.0)

- **Carro 3D do Cerato 2012 SX3** feito em código (`tools/mkcerato.py` → `web/cerato-model.json`,
  ~5 mil triângulos, 100 KB), com as medidas oficiais do sedã (4530 x 1775 x 1460 mm, entre-eixos
  2650 mm, rodas 17"): faróis puxados para trás, grade estreita com moldura cromada, friso cromado
  nas janelas, coluna C larga, lanternas largas, rodas de liga de 5 raios, placa PFD3G95. O mesmo
  modelo é usado nos 3 modos de desempenho. Os modelos do Argo saíram (APK de 13,7 → 4,9 MB).
- **Radares fixos**: `tools/mkradares.py` → `web/radares.json` (589 radares do RS no OpenStreetMap,
  parte importada do Inmetro; vai dentro do APK). A base da ANTT (rodovias federais concedidas,
  CC-BY) não respondeu ao servidor daqui; dá para somar depois.
  - Radares sobre a rota (até 30 m dela, no sentido certo quando o radar tem direção) entram na rota.
  - A 200 m: aviso abre no alto com o limite (placa), a distância e o tempo até o radar, mais um
    bipe (desligável em Ajustes → Radares). Fica vermelho e bipa de novo se estiver acima do limite.
    Fecha sozinho depois de passar.
  - Fora da rota (GPS real), procura radar num cone de 25° à frente, em até 200 m.
- **Barra de progresso da viagem** no cartão do destino (tela Dirigir): km feitos, %, km que faltam,
  pontos amarelos nos radares (ficam cinza depois de passar) e o próximo radar. Barra fina também
  no cartão da rota no Início. Os radares também aparecem no mapa (PiP).
- Corrigido: a barra de status do topo ficava espremida (conflito de nome de estilo `.bar`).

## 5d. Quarta rodada (v0.3.0)

- **Km pelo GPS** (nada de OBD): o evento nativo `loc` soma distância só com precisão < 35 m, salto entre 4 e 400 m e velocidade > 1,2 m/s (ignora GPS "andando" com o carro parado). O modo simulação não soma no hodômetro.
- **Hodômetro** salvo em `store 'carm'` (`odo, oilAt, oilEv, oilDt, oilNt, tirAt, tirEv, lic`), gravado a cada 10 s e ao sair da tela.
- **Km do dia** em `store 'dia' {d:'AAAA-MM-DD', km}` vira à meia-noite; os últimos 7 dias ficam em `store 'hist'`. O card "Hoje" da Home mostra esse valor.
- **Tela Manutenção e km** (`#carSheet`): abre tocando nos lembretes da Home ou pelo card em Ajustes. Campos: km atual (acerta o hodômetro com o painel), km da última troca de óleo, intervalo (padrão 5.000), data, observação; rodízio (padrão 10.000) e mês do licenciamento. Os botões "Troquei agora" e "Fiz rodízio agora" gravam o km atual. Os lembretes ficam vermelhos quando faltam < 300 km ou quando estão atrasados.
- **Capas do Spotify**: o `PhoneListenerService` tenta ALBUM_ART, ART e DISPLAY_ICON da sessão de mídia; se nenhum vier, `Covers.kt` busca a capa no iTunes Search (600×600) e, como reserva, no Deezer. Fica em cache de 40 capas na memória. Precisa de internet, ou seja, do hotspot do celular.

## 5e. v0.3.1: Spotify pela notificação de mídia

- O `PhoneListenerService` (precisa de Acesso a notificações) pega a sessão de mídia de duas formas: pela lista de sessões ativas e pelo token `Notification.EXTRA_MEDIA_SESSION` da notificação MediaStyle do Spotify. Funciona com o Spotify instalado na central, sem Bluetooth.
- A escolha da sessão dá prioridade a quem está tocando e depois ao Spotify (`com.spotify.music`).
- Ordem da capa: bitmap da sessão, depois `ALBUM_ART_URI`/`ART_URI` (content:// ou https, via `Covers.fromUri`), depois o ícone grande da notificação (quando bate título e artista) e, por último, iTunes/Deezer.
- Controles: play/pausa/próxima/anterior pelo `transportControls`. Tocar na barra de progresso avança a música (`CeratoNative.mediaSeek(seg)`, só quando o app aceita ACTION_SEEK_TO). O cartão mostra o nome do app que está tocando. O botão Música abre o Spotify da central.

## 5f. v0.4.0: Meu carro, visual minimalista, GPS 3D suave, prédios, atualização automática

- **Visual minimalista**: um bloco CSS `/* MINIMAL */` por cima do estilo antigo. Tira bordas e caixas, usa tipografia leve e rótulos em caixa-alta pequena, e deixa a cor de destaque só no que importa.
- **GPS 3D mais suave**:
  - `frameAt` usa média móvel de ±8 m ao longo da rota (`smAt`), o que tira os "bicos" do traçado do OSM. O carro, a faixa da rota e as setas seguem a mesma curva suave.
  - No modo real, o carro avança pela velocidade entre um sinal de GPS e o seguinte e corrige devagar (`followGPS`). Teste com sinais a cada 1 s: avanço constante, sem para-e-anda.
  - A câmera também é suavizada (`S.cp`).
- **Ruas**: cada rua passa por um arredondamento Chaikin (1x no modo básico/leve, 2x no alta). Ganham contorno claro por baixo, juntas redondas e cores corrigidas para sRGB (`convertSRGBToLinear`).
- **Prédios 3D procedurais** (`buildRoads3D`):
  - Caixas com degradê num único `InstancedMesh`, colocadas ao lado de ruas de classe ≥2.
  - Só aparecem onde há muita rua (≥260 m de rua por quadrado de 160 m, ou seja, centro de cidade) e sem invadir nenhuma rua.
  - A altura cresce com a densidade de ruas. Ficam sempre iguais no mesmo lugar (hash da posição) e entram só os mais próximos do carro: 180 no básico, 300 no leve, 550 no alta.
- **Meu carro** (`#carSheet`, botão na barra inferior e nos lembretes da tela inicial):
  - Placa e 4 indicadores no topo: odômetro, consumo médio, gasto no mês e próximo vencimento (borda amarela quando faltam 30 dias ou menos, vermelha quando já venceu).
  - Abas: Visão geral (manutenção com barras e gráfico de km/L por tanque), Abastecimentos (formulário que calcula o terceiro valor a partir de dois entre litros, valor e preço; histórico com apagar), Manutenção (odômetro, km por dia e 9 itens com km e/ou data e intervalo, botão "Fiz agora"), Documentos (licenciamento, IPVA, seguro e CNH).
  - Dados guardados em `store`: `abast` `[{id,d,km,L,v,full}]`, `manut` `[{id,n,at,dt,ev,evd}]` e `docs` `[{id,n,dt}]`. Os dados antigos de óleo e rodízio da v0.3 são migrados.
  - Consumo calculado de tanque cheio a tanque cheio. Tanque do Cerato: 52 L (`TANK`). A autonomia usa o consumo real.
  - Aviso uma vez por dia (toast) de manutenção vencida ou documento a 30 dias ou menos do vencimento.
- **Atualização automática**:
  - `Updater.peek()` lê `dist/version.json` do `cerato-os` 15 s depois de abrir e a cada 3 h. Se houver versão nova, mostra o aviso "Atualização vX disponível" com Atualizar e Depois ("Depois" esconde até o dia seguinte).
  - Atualizar baixa o APK e abre o instalador do Android. Depois de atualizar, aparece o toast "Cerato OS atualizado para a vX".
  - **Para publicar**: aumentar `versionCode`/`versionName`, compilar com a mesma chave, copiar para `dist/cerato-os.apk`, atualizar `dist/version.json` (`version` e `notes`) e fazer push no `main`.

## 5g. v0.4.1: radares da Pardal, radar 3D, prédios fora das ruas, música e odômetro

- **Radares**:
  - `web/radares.json` agora vem da base aberta **Pardal** (github.com/murkiriel/pardal, pacote `pardal-RS.zip`), gerada com `tools/mkradares_pardal.py`. São 795 radares **ativos** no RS: 706 fixos, 85 de trecho e 4 de avanço de sinal. Fontes: DNIT, ANTT, INMETRO, EPTC e OSM.
  - Os desativados ficam de fora. Os radares do OSM antigo que a Pardal não conhece continuam.
  - Formato: `[x, y, limite, direção, tipo]`, com tipo 0 = fixo, 1 = trecho, 2 = avanço de sinal.
  - Licença ODbL 1.0: atribuição em `attr` e `tools/data/pardal-LICENCA.txt`.
- **Radar 3D** (`R3`, `place3d`, `pulse3d`): poste com câmera, braço, placa redonda com o limite (CanvasTexture) e anel âmbar piscando no chão. Fica na beira direita da pista quando o próximo radar está a 300 m ou menos, sem neblina para ser visto de longe. Liga/desliga em Ajustes > Radares.
- **Prédios fora das ruas**:
  - O índice de ruas (células de 40 m) recebe cada trecho em todas as células por onde ele passa; antes entrava só na célula do ponto do meio, e por isso caíam prédios sobre ruas compridas.
  - A rota também entra no índice. A margem é meia diagonal do prédio + 2 m (mais 0,45 m do contorno da rua).
  - Enquanto há tiles do mapa carregando, os prédios não são gerados.
  - Teste automático em 4 pontos da rota: nenhum canto encosta em rua (folga mínima de 2,7 m).
  - Liga/desliga em Ajustes > Prédios 3D (`store 'bld'`).
- **Música (Spotify)**:
  - Sem "Acesso a notificações" o play funciona, porque vira tecla de mídia, mas o nome e a capa não chegam.
  - No Android 13 ou mais novo, um app instalado por APK precisa antes de "Permitir configurações restritas" (Informações do app > menu ⋮).
  - O cartão de música mostra o aviso "Liberar nome e capa da música", que abre a tela `#musicSheet` com os 2 passos: `CeratoNative.openAppInfo()` e `openNotifAccess()`. Mostra também a situação ao vivo (`notifStatus()`: liberado/conectado/tocando).
  - Se o acesso estiver liberado e o serviço desligado, chama `requestRebind`. A cada 3 s, se não chegou música nova, relê a sessão (`mediaRefresh()`). Depois de um play sem sessão, relê as sessões em 0,8 s.
  - No APK, sem música, o cartão mostra "Nada tocando" no lugar da faixa de exemplo.
- **Teclado numérico próprio** (`#kp`, `kpOpen`): todos os campos numéricos do Meu carro (somente leitura) abrem esse teclado, em vez do teclado do Android, que falhava na central. Tocar em "Odômetro" na tela inicial ou no indicador do Meu carro abre o acerto do km direto.

## 5h. v0.5.0: GPS na posição real, modo livre e visual estilo Tesla

- **Por que o GPS não puxava a posição:** (1) no Android, a última posição conhecida chegava antes da página estar pronta e era descartada (`push` ignora até `pageReady`); (2) a tela não tinha modo livre: o carro ficava preso na viagem de exemplo Três Coroas → Igrejinha e, ao sair dela, recalculava para Igrejinha.
- **Android:** `Bus.lastLoc` guarda a última posição e é reenviada quando a página fica pronta. `startLocation(force)` liga todos os provedores ativos (GPS, rede, fused) mais o passivo (pega posições que a própria central já recebe). `bestLastKnown()` escolhe a melhor posição conhecida entre todos. Ponte nova: `gpsStatus()` (permissão, GPS ligado, última posição), `gpsRestart()`, `openLocationSettings()`. O evento `loc` agora traz `prov` e `age`.
- **Início no carro:** abre sempre em modo livre na posição do GPS; sem GPS ainda, usa a última posição do Android, depois a salva no app (`lastPos`, gravada a cada 8 s) e por fim o centro de Três Coroas. A viagem de exemplo só existe no simulador do navegador.
- **Modo livre (worker de rotas):** mensagem `snap {x,y,h,max,pe,pd,ahead,back}` acha a aresta mais próxima (distância + diferença de rumo, respeitando mão única) e devolve uma "rota virtual" de ~1,6 km à frente pela continuação mais reta (prefere o mesmo nome de rua) e 160 m atrás. Índice local das arestas num quadrado de 8 km, refeito ao sair dele (≈30 ms). Na tela: `freeAt`, `useFree`, `goFree`. `RT.free=true`, sem destino; `followGPS` refaz o snap quando o carro sai mais de 22 m da rua ou o rumo do GPS difere mais de 40° (virou numa esquina), e estende a rua perto do fim. Nome da rua e limite (maxspeed do OSM, ou estimado pela classe) aparecem no painel; radares à frente funcionam igual.
- **Destino:** a rota parte da posição do GPS. Botão **Encerrar** no cartão da chegada/ETA volta ao modo livre; ao chegar, volta sozinho ao modo livre depois de 20 s.
- **Status do GPS:** bolinha verde só com posição recente (âmbar sem posição há 10 s); avisa se falta permissão ou se o GPS da central está desligado; pede `gpsRestart()` a cada 30 s sem posição.
- **Visual estilo Tesla:** velocidade grande (136 px) com "KM/H" embaixo, placa do limite com "MÁX DA VIA" e o nome da rua; câmera mais alta (8 m, 15 m atrás, FOV 44) para a estrada ocupar a tela; faixas pintadas em todas as ruas (bordas brancas contínuas e eixo tracejado, na mesma malha das ruas); rota azul sólida e fina (1,3 m) na faixa do carro; sem rota no modo livre. Tema **Dia** claro (chão cinza claro, asfalto cinza médio, prédios brancos, painéis brancos) e **Noite** escuro; **Automático** troca às 6h e 18h30 (Ajustes → Visual do GPS 3D, store `tema3d`). O mini-mapa usa paleta clara de dia e rota azul.
- **Correção antiga encontrada:** `precompile()` podia rodar antes da rota existir (ao carregar o modelo do carro), quebrar no meio e deixar o fundo da estrada na tela Início. Agora restaura tudo no `finally`.
- Modo Básico: ~30 mil triângulos e 18 chamadas de desenho no Dirigir.

## 5i. v0.5.1: sempre escuro, rota vermelha

- Pedido do dono: o sistema fica sempre no tema escuro (cinza, branco e vermelho). Saíram o tema Dia e a opção "Visual do GPS 3D"; `applyTheme()` usa só `TH.night` (o CSS `.day` continua no arquivo, sem uso).
- A rota volta a usar a cor de destaque (vermelho por padrão), no 3D e no mini-mapa. O resto do visual estilo Tesla da v0.5.0 continua igual.

## 5j. v0.5.2: endereço com número, campos do Meu carro no toque, radar no modo livre

- **Busca com número:** `web/enderecos.json` (gerado por `tools/mkenderecos.py` do mesmo .pbf do RS: 166 mil endereços `addr:street` + `addr:housenumber` em 8.798 ruas, 3,3 MB, vai no APK). Aceita "Júlio de Castilhos 2580", "Rua Tal, 120" e "Rua Tal 120, Taquara". O número é exato quando o OSM tem; senão é estimado entre os números vizinhos da mesma rua (até 6 km do ponto da rua); sem dados, vai até a rua. Resultados: exato > aproximado > só a rua, depois o mais perto. As ruas agora são comparadas sem o "Rua/Avenida" na frente e a distância pesa mais. "BR 116", "RS 239" não viram número.
- **Meu carro:** os campos abrem o teclado próprio já no `pointerdown` (não dependem do clique em campo somente leitura nem do teclado do Android); as datas também usam o teclado próprio (DD/MM/AAAA, valida a data). O primeiro número digitado substitui o valor anterior; toques nos primeiros 450 ms depois de abrir o teclado são ignorados (clique fantasma da tela de toque caía no botão embaixo).
- **Radar no modo livre:** já funcionava pela rota virtual (testado: placa a 185 m, radar 3D a ~300 m, aviso de velocidade acima). Reforços: cada radar tem `id` e não bipa de novo quando a rua do modo livre é refeita; o áudio do bipe é destravado no primeiro toque na tela (`AudioContext.resume`).

## 5k. v0.6.0: "Para onde" dentro do GPS, com 3 rotas

- Saiu a tela separada `#destSheet`. No Dirigir há a caixa `#whereBtn` acima do mini-mapa ("Para onde?" ou o destino atual com tempo e distância restantes). O botão do dock e a caixa abrem o pop-up `#where`: busca à esquerda (mesma `#q` e lista `data-dests`) e mapa à direita (`#whMap`, `drawMap` com `o.alts`/`o.sel`).
- Ao escolher um lugar, `planTo(t)` calcula 3 rotas a partir do GPS (`makeRoute(..., mode)`): **mais rápida** (tempo), **sem pedágio** (tempo + 5 h de penalidade em aresta com pedágio) e **mais curta** (distância). Cada cartão mostra tempo, distância, número de praças de pedágio e "mesmo caminho da mais rápida" quando coincidem. A selecionada fica vermelha no mapa, as outras cinza. "Iniciar rota" (`whereGo`) aplica e fecha.
- Com rota ativa, o pop-up mostra "Destino atual" com **Recalcular** (refaz as 3 opções a partir de onde o carro está) e **Encerrar** (volta ao modo livre). "‹ Trocar destino" volta para a busca. O voltar do Android fecha o pop-up.
- **Pedágios:** `web/pedagios.json` (`tools/mkpedagios.py`: 54 praças `barrier=toll_booth` + nós das vias `toll=yes`, 1.465 pontos, 20 KB, vai no APK). O worker marca (`setTolls`) as arestas de classe ≤ 2 que passam a até 25 m de um ponto; enviado 6 s depois de abrir para não atrasar o início. A rota devolve `toll` (praças no caminho) e `time` agora é sempre o tempo real, também na mais curta.
- Exemplo testado, Três Coroas → Osório: mais rápida 92,4 km / 1 h 11 / 2 pedágios; sem pedágio 96,5 km / 1 h 24; mais curta 84,2 km / 1 h 38 / 1 pedágio.

## 5l. v0.7.0: lugares salvos (casa, trabalho, pinos) por latitude e longitude

- Store `favs`: `[{id, k:'casa'|'trab'|'pin', n, x, y, lat, lon}]`. Casa e Trabalho são únicos (salvar de novo substitui); "Outro" pede um nome.
- **Como salvar:** segurar o dedo 650 ms no GPS 3D ou no mini-mapa salva onde o carro está (GPS real, ou a posição na tela no simulador); segurar no mapa do pop-up "Para onde" salva o ponto tocado (`cv._tf` guarda a transformação do `drawMap` para converter o toque em metros). Botão "+ Salvar aqui" no cabeçalho do pop-up. Diálogo `#favDlg` mostra lat/lon e Casa / Trabalho / Outro.
- **Onde aparecem:** grade no topo do pop-up "Para onde" (um toque calcula as 3 rotas até o ponto; destino `[nome, 10, x, y]`, tipo "lugar salvo"); quando ainda não há Casa/Trabalho aparece o atalho com a dica "segure a tela do GPS". "Editar" mostra ✕ para apagar. Também entram na busca por nome, como pinos (ícone de casa/maleta/pino) no mini-mapa e no mapa do pop-up, e como pino 3D vermelho (poste + bola + anel) no GPS até 2 km do carro.
- O voltar do Android fecha o diálogo.

## 6. O que ainda falta

1. Carro 3D mais detalhado (opcional): "Kia Forte 2008" no Sketchfab (CC BY, uid
   `e8222efaf11c48caa4cf59857b46a97a`) exige conta para baixar.
2. **Consumo, tanque e autonomia**: valores do Argo 1.0 → tanque e médias do Cerato.
3. **Lembretes**: óleo/rodízio/licenciamento do Argo → do Cerato.
4. **Tela da York K1000**: confirmar resolução (1280x720? 1024x600? 2000x1200?) e testar o layout.
5. Testar na York K1000: mapa do RS, rotas longas, sessão de mídia do Bluetooth, volume pelo botão
   físico, tela dividida.
6. Ícone do app (hoje igual ao da Argo).
7. ~~Mover para um repositório só do Cerato~~: feito na v0.3.2 (`backup7856q-netizen/cerato-os`). O branch `cerato` antigo do `argo-launcher` pode ser apagado pelo dono.

## 5m. v0.7.1: tela preta na central (K4811, "Android 15")

- Sintoma: APK instalado e definido como tela inicial, tudo preto. Causas encontradas no código: (1) um `??` (precisa Chrome 80) derrubava o script inteiro em WebView antigo, e a camada `#load` (fundo quase preto, z 20) ficava para sempre; (2) `inset:` no CSS (Chrome 87): sem ele `#unit` e `#wrap` ficam com tamanho zero e a tela inteira some. Agora: todo `inset` virou top/right/bottom/left, o script passa no parser ES2017 (acorn) e há polyfill de `flatMap`/`flat`/`padStart`. O `gap` do flex (Chrome 84) só perde espaçamento.
- Script ES5 no `<head>` mostra qualquer erro numa faixa vermelha (antes de abrir) e manda para o nativo (`CeratoNative.jsError`).
- Sem WebGL (ou `?safe=1`), `R` vira um stub (Proxy) e o resto funciona; o mini-mapa abre grande. Faixa "Modo seguro · toque para voltar ao normal".
- Nativo: `createWeb()` recria o WebView; `onRenderProcessGone` recria (2 quedas → modo seguro, 4 → diagnóstico); se a página não chamar `CeratoNative.ready()` em 40 s, ou falhar o mapa (`bootFailed`), aparece a tela nativa de diagnóstico: versão, Android, modelo, versão do WebView, últimos erros, e botões Tentar de novo / Modo seguro / Continuar esperando / Configurações do Android / Trocar tela inicial / Atualizar WebView. Tirado o `LAYER_TYPE_HARDWARE` forçado.
- Manifest ganhou a categoria HOME + DEFAULT (o Android passa a oferecer a Cerato OS como tela inicial).

## 5n. v0.7.2: ainda preto na central (no celular abre normal)

- Tela nativa "Cerato OS · iniciando…" por cima até a página chamar `ready()`: se ficar só ela, o problema é a página; se ficar preto sem ela, é o app/Android.
- Erro fatal do app (`UncaughtExceptionHandler`) é salvo e mostrado no diagnóstico na abertura seguinte, já com modo seguro.
- Se a abertura anterior não chegou ao `ready()` (`failedBoots`), abre direto no modo seguro.
- Depois do `ready()`, `PixelCopy` confere se a tela tem algo aceso; se tudo preto (GPU da central não compõe o WebView): 1º modo seguro, 2º camada por software, 3º diagnóstico.
- Saída de emergência: 5 toques rápidos no canto superior esquerdo abrem o diagnóstico.

## 5o. v0.8.0: Início enxuto, troca de óleo e modo launcher

- Funcionou na central (fotos). Pedido: simplificar enquanto o app está em construção.
- **Início:** só "Rodado hoje" e "Velocidade" (atual, `#spdH`) + cartão `#oilCard` da troca de óleo (faltam X km, %, barra; amarelo ≤ 500 km ou ≤ 10 %, vermelho vencida). Saíram tanque, autonomia, média, rodízio e documentos.
- **Meu carro** saiu do dock e de Apps (o código do `#carSheet` continua, mas sem acesso). Óleo agora em `store 'oleo'` = `{dt, at, next, tipo}` (migra de `MAN.oleo`). Pop-up `#oilDlg`: data da troca, km da troca, km atual (acerta `CAR.odo`, que segue somando pelo GPS), km da próxima troca, tipo (atalhos + "Outro…" digitado). "Troquei hoje" registra no odômetro atual mantendo o intervalo (padrão 5.000 km). Aviso (toast) uma vez por dia quando perto ou vencida.
- **Player:** botões com tamanho fixo (`flex:none`), play 72 px no Início e 60 px no Dirigir. Polyfill de `gap` em flex para WebView < Chrome 84 (margens nos filhos), que era o que deixava os controles espremidos na central.
- **Launcher:** manifest com HOME/DEFAULT, `stateNotNeeded`, `clearTaskOnLaunch`; a casinha (`onNewIntent`) chama `ceratoHome()` (fecha tudo e volta ao Início); voltar no Início não sai do app quando é a tela inicial; na 1ª abertura sem ser a tela inicial, abre o pedido do Android (RoleManager).

## 5p. v0.8.1: Cerato novo em 3D, pinos e radares no GPS 3D, X no óleo

- **Modelo 3D refeito** (`tools/mkcerato.py`, só numpy, gera o .glb na mão): carroceria lisa por seções com perfis PCHIP tirados das fotos do PFD3G95 e das medidas oficiais; parte de cima em superelipse (vidros com tumblehome, teto arredondado; capô e tampa com coroa baixa); caixas de roda redondas. Detalhes colados por raio contra a própria malha: faróis puxados para trás (carcaça, lente, 2 projetores, pisca), grade larga com moldura cromada e filetes, logo, entrada de ar, faróis de neblina; lanternas em duas partes (para-lama dobrando a quina + tampa), friso cromado, nicho da placa, logo, refletores, difusor; vincos das portas, maçanetas cromadas, pisca lateral, coluna B e friso das janelas pretos, retrovisores elipsoides, antena, escape à direita; interior escuro com bancos e volante à esquerda; rodas 17" de 10 raios em 5 pares com pneu de perfil arredondado. ~15 mil triângulos (antes 5 mil), 462 KB.
- **Pinos dos lugares salvos no 3D:** placa flutuante (`Sprite`, sem teste de profundidade) com a gota vermelha, o ícone (casa, maleta, pino) e o nome; tamanho cresce com a distância para continuar legível; visíveis até 6 km; anel no chão pulsando.
- **Radares no 3D:** além do radar grande a 300 m, até 8 placas de velocidade com câmera (`radarsFrame`) para os radares a até 1,5 km, em qualquer direção (funciona no modo livre). Respeita "Radar 3D no GPS" nos Ajustes.
- **Óleo:** botão X (`oilCancel`) e toque fora fecham sem mexer em nada.

## 5q. v0.9.0: limpeza e visual (versão 1 do ROTEIRO.md)

- **Tirar/juntar:** dock com 5 ícones (saiu "Destinos"; a busca continua no "Para onde?" do Dirigir); saíram o cartão "Modo livre/Navegação" (`#goNav`) e o "Viagem atual" do Início (o clima ocupa o lugar; "Rodado hoje" fica nos dados do carro); "Hotspot" virou ícone; Desempenho, Prédios 3D e Simulação ficam dentro de "Avançado" (`<details class="adv">`) nos Ajustes.
- **Meu Carro apagado:** `#carSheet`, `MAN/DOCS/ABS/TANK/KML`, `renderCar`, `fuelCalc`, `dueCheck`, teclado dos campos e o consumo de `S.fuel`. O óleo migra direto de `store 'manut'` se ainda não houver `store 'oleo'`.
- **Visual:** cartões de vidro (degradê + brilho de 1 px no topo + sombra; sem `backdrop-filter`, pesado na central); ícones com traço fixo (`vector-effect:non-scaling-stroke`) e vermelho só em alerta; folhas e pop-ups entram em 200 ms; ao abrir o GPS a câmera desce do alto (`S.fly`, ~0,5 s).
- **Prédios transparentes:** `bMat.onBeforeCompile` descarta metade dos pixels (retícula) dos prédios a menos de 26 m da linha câmera→carro; não precisa ordenar transparência.
- **Mais leve:** no Início com o carro parado (< 2 km/h) desenha 1 de cada 4 quadros (~15 qps) e o giro do carro fica mais lento. Endereços (`loadAddr`) já só carregam ao digitar número na busca.

## 5r. v1.0.0: Início inteligente (versão 2 do ROTEIRO.md)

- **Sugestão de destino pelo horário** (`#sugg`, `suggest()`): 5h–11h sugere Trabalho, depois Casa; pula o lugar onde o carro já está (< 400 m). Usa os lugares salvos `casa`/`trab`. Tempo e distância vêm de uma rota real (`makeRoute`, modo rápido) refeita a cada 10 min ou ao andar 300 m; tocar inicia a rota direto (reaproveita a já calculada).
- **Atalhos de apps** (`#apps4`, `store 'atalhos'`): 4 quadrados, padrão Waze, Maps, Spotify, YT Music. Segurar abre a lista de apps em modo "escolher" (`S.pick`). Ícones reais pelo novo `CeratoNative.appIcon(pkg)` (PNG 96 px em data URL; sem ele, inicial colorida). A lista de Apps também ganhou os ícones.
- **Modo estacionado** (`#park`): relógio grande, data, clima e óleo em fundo preto; entra sozinho após 3 min sem toque no Início com o carro parado, ou tocando no relógio da barra de cima. Sai com um toque ou quando passa de 8 km/h. Baixa o brilho da janela (`CeratoNative.setBrightness(0.08)`, volta com -1), não desenha o 3D e desloca o relógio aos poucos para não marcar a tela.
- **Resumo ao chegar** (`tripStart/tripEnd`): distância, tempo ao volante, média e radares da rota no painel "Você chegou"; histórico em `store 'hist'` (últimas 200 viagens) com o total dos últimos 7 dias.
- **Abertura:** `#load` com silhueta do Cerato que acende lanterna e faróis, barra de progresso; some em 0,5 s e no 3D os faróis piscam e acendem (`S.ign`, `headMat.emissiveIntensity`).

## 5s. v1.1.0: GPS (versão 3 do ROTEIRO.md)

- **Dados novos:** `web/alertas.json` (140 KB, vai no APK) gerado por `tools/mkalertas.py` do .pbf do RS: 4.320 lombadas (`traffic_calming`), 54 praças de pedágio (`barrier=toll_booth`), 2.496 postos (`amenity=fuel`, bandeira ou nome) e 1.194 pontos de faixas (`turn:lanes`, ponto de chegada no cruzamento + rumo).
- **Na rota** (`routeExtras`, chamado no fim de `buildRoute` e quando o arquivo chega): `projFlat` projeta pontos na rota com a grade da própria rota (`routeGrid`); `R.bumps`, `R.tolls`, `R.fuel`; `R.curves` calculadas da geometria (> 50° em 60 m, só rodovias/estradas, longe das conversões); `steps[k].lanes` = turn:lanes do trecho que chega na manobra (≤ 45 m, rumo ± 40°).
- **Alertas estilo Waze** (`#alrt`, `updAlert`), um por vez com bipe curto na 1ª vez: trecho fiscalizado > lombada (170 m) > curva fechada (≥ 160 m ou 5 s, acima de 30 km/h, não mostra se há conversão antes) > limite que cai ≥ 15 km/h (350 m) > pedágio (2,5 km). Contorno vermelho quando está rápido demais. Liga/desliga em Ajustes → Radares.
- **Radar de trecho:** ao passar um radar `k=1` mede a média até o próximo `k=1` da rota (ou 5 km) e mostra média, limite e quanto falta; no fim, toast com a média.
- **Faixas** (`#lanes` no cartão da manobra, só perto): setas por faixa, acesas as que servem para a conversão.
- **Zoom automático** (`S.zm`): câmera afasta e sobe com a velocidade (45→95 km/h) e aproxima nos 220 m antes de uma conversão.
- **Postos:** placas verdes no 3D para até 4 postos da rota nos próximos 3 km; botão `#fuelBtn` ao lado do "Para onde?" abre a escolha de rota para o posto da rota nos próximos 8 km ou, se não houver, o mais perto (até 40 km).
- **Brilho pela hora** (`autoBright`, Ajustes → Tela): nascer/pôr do sol calculados para o RS; de dia devolve ao brilho do Android, no crepúsculo 55 %, à noite 30 %; o modo estacionado continua com 8 %.

## 5t. v1.1.1: ruas sumindo perto do carro no 3D

- Na central (foto do dono), as ruas não apareciam em volta do carro no GPS 3D, só mais longe; no PiP apareciam. Causa: a GPU da York tem buffer de profundidade de 16 bits; o chão (y −0,05) e as ruas (y +0,004…0,05) ficavam com a mesma profundidade e o chão cobria as ruas. Reproduzido no simulador com `cam.near` 256× menor.
- Correção: tudo que é chão é desenhado em camadas, sem profundidade: `gnd` (renderOrder −3), `roadMesh` (−2, a ordem dos triângulos já faz contorno → asfalto → faixas), `lineMesh`/`dashMesh` (−1), todos `depthTest:false, depthWrite:false`; a faixa da rota e as setas são transparentes sem escrever profundidade. Prédios e carro continuam com profundidade normal e ficam por cima.

## 5u. v1.1.2: carro sempre na faixa da direita

- Antes o carro (e a faixa vermelha da rota, e as setas) ficava a 1,7 m fixos à direita do eixo da via: em avenidas e rodovias largas (desenhadas com 11–13 m) parecia andar no meio. Agora `laneW(i)` = ¼ da largura desenhada da via (`RW[classe]/4`, mínimo 1,7 m), o centro da faixa da direita, em qualquer sentido (ida ou volta). A troca de largura entre vias é suavizada (`S.lane`).

## 5v. v1.1.3: rota "pela faixa", curvas suaves, ruas que falham tentam de novo

- **"Pela faixa (rodovia)"** (modo `hwy` no worker de rotas): o tempo de cada trecho é multiplicado por `WC=[0.6,0.75,1.3,1.7,2.2]` conforme a classe (rodovias ficam "mais baratas", ruas de bairro "mais caras"); heurística com 200 km/h para continuar admissível. Aparece como 2ª opção na escolha de rota.
- **Curvas suaves:** as ruas do 3D usam 2 passadas de Chaikin em todas as qualidades (antes 1 no Básico/Leve).
- **Tiles que falham** (`fetch` com erro) não ficam mais vazios até reabrir o app: depois de 4 s o tile é pedido de novo e o 3D é refeito.
- Fotos de 14:02–14:03 (ruas sumindo perto do carro, carro no meio) eram da versão anterior à v1.1.1/v1.1.2; no simulador, a mesma rota (Rua das Nações → Fernando Ferrari → Av. João Corrêa) aparece com as ruas.

## 5w. v1.1.4: ruas faltando no 3D (mesmas do mapa pequeno)

- Causa real das ruas faltando (Rua das Nações, Rua Araranguá e outras perto da casa do dono): `buildRoads3D` tirava ruas repetidas entre tiles com a chave `x0,y0,nº de pontos`. Duas ruas diferentes saindo do mesmo cruzamento com o mesmo nº de pontos (comum em ruas retas de 2 pontos) tinham a mesma chave e a segunda era descartada. Só no tile de Três Coroas eram 35 ruas. O PiP não deduplica, por isso mostrava todas.
- Chave nova: classe, nome, primeiro, último e ponto do meio, nº de pontos. Conferido desenhando o `roadMesh` visto de cima sobre as linhas do tile: agora batem.
- Alerta de curva fechada só em vias com limite ≥ 60 km/h (não avisa esquina de bairro).

## 5x. v1.1.5: Spotify não pausa, carro espera no cruzamento, registro de fechamentos

- **Spotify pausava ao trocar de tela:** o `AudioContext` do WebView era retomado a cada toque (`acOn` no pointerdown) e pedia o foco de áudio do Android, que pausa o Spotify. No app (com `CeratoNative`) o WebView não cria mais `AudioContext`: os bipes vão para `CeratoNative.beep(n)` (ToneGenerator em STREAM_MUSIC, sem pedir foco). Teste: 0 AudioContext criados.
- **Carro adivinhando o lado no cruzamento:** com GPS real o carro não avança mais "às cegas" pela velocidade; segue só a posição do GPS projetada na rota (`followGPS`). Antes de uma conversão o carro para 1 m antes dela até o GPS passar do cruzamento; se o rumo do GPS diverge da rota (> 0,9 rad) não projeta e, após 2,5 s fora, recalcula a rota.
- **App fechando sozinho:** agora fica registrado. `MainActivity` lê `getHistoricalProcessExitReasons` (Android 11+) a cada abertura e grava o motivo (memória baixa, travou, erro, encerrado pelo sistema…), além de quedas do renderizador do WebView, `onTrimMemory` e exceções. Lista em Ajustes → Avançado → Diagnóstico; ao abrir após um fechamento recente aparece um aviso.
- **Menos memória:** cache de tiles 40 (corta para 30); em memória baixa (`onTrimMemory ≥ 15`) a página chama `ceratoTrim()` (fica com 12 tiles e limpa texturas de postos); renderizador do WebView com prioridade importante; queda por memória não liga mais o modo seguro (só 2 quedas reais seguidas).

## 5y. v1.1.6: vigia contra tela preta travada, retomada de rota, menos trabalho por quadro

- **Relato:** o app fechou ao abrir o GPS pela tela inicial, ficou todo preto e não dava para sair. Antes, se a página (JS) ou a GPU travasse, nada reabria a tela: o Voltar esperava uma resposta do JS que nunca chegava.
- **Vigia (`MainActivity.watchdog`):** a página chama `CeratoNative.alive(rf)` a cada 2 s com o nº de quadros desenhados. Com o app na frente e a página aberta, se não chegar sinal por 12 s ("parou de responder") ou o nº de quadros não mudar por 12 s ("parou de desenhar (GPU)"), `recover()` grava no Diagnóstico e recria o WebView (com a tela "reabrindo a tela…" em vez de preto). Voltar ou Início sem resposta em 4 s também recriam. 4 seguidas → tela de socorro nativa.
- **GPU perdeu o contexto (`webglcontextlost`):** grava no Diagnóstico; se o contexto não voltar em 3 s, `CeratoNative.reloadPage()` reabre a tela. Se voltar, o three.js refaz tudo sozinho (testado com `WEBGL_lose_context`: imagem igual antes/depois).
- **Rota retomada:** a rota em andamento fica em `store 'nav'` (destino + hora); ao reabrir (até 20 min), quando o GPS tiver posição, recalcula e continua ("Rota retomada").
- **Mais leve:** as ~25 escritas no DOM a cada 0,1 s agora só acontecem quando o texto muda (`tx()`), barra/tempo da música idem; o modelo do carro em base64 (620 KB) é liberado depois de decodificado.
- Perfil no simulador: JS usa < 1 % do tempo no GPS (o custo é a GPU); heap JS ~13 MB.
- `ceratoDebug.V3` expõe tema/materiais para testes de estilo. Página de referências visuais (Tesla, Google Immersive Navigation, Apple, BMW/Mapbox, Mercedes) com 3 estilos protótipo: aguardando escolha do dono.

## 5z. v1.1.7: visual "A · Grafite claro" no GPS 3D (escolha do dono)

- `TH.night`: chão `0x272a30`, ruas `0x474a52…0x3f4249` (mais escuras que o chão, invertendo o tema antigo), contorno `0x5a5d65`, faixas `0xe2e3e6`/`0xb4b6bc`, prédios claros e foscos `b:[0.80,0.42,0.62]`, névoa 160–650 m.
- Céu em degradê (`SKYT`, canvas 2×256: `#16181d` → `#2f333a` no horizonte); a névoa usa a cor do horizonte, então o chão some suave nele. `applyTheme` também atualiza `lineMat`/`dashMat`.
- Textos soltos sobre o 3D (km/h, MÁX DA VIA, velocidade, nome da rua) com sombra e cinza mais claro.
- Próximo passo proposto (visual "imersivo" sem custo): prédios reais do OpenStreetMap (1,5 milhão no RS, ~36 mil no Vale do Paranhana; quase sem altura, estimar por área/tipo) no pacote do mapa, relevo do SRTM/Copernicus DEM, faixas de pedestre (`highway=crossing`).

## 6a. v1.2.0: marcas no asfalto, setas correndo, visão do cruzamento, clima real (escolhas do dono)

- **Dados novos em `web/alertas.json`** (`tools/mkalertas.py`, agora ~500 KB): `c` faixas de pedestre (`highway=crossing`/`crossing=*`, 14.562 no RS), `s` placas de PARE (`highway=stop`, 6.991), `t` semáforos (4.339). Na rota: `R.cross` (≤ 4 m da linha), `R.stops` (≤ 3 m, para não pegar a placa da rua lateral), `R.sigs` (≤ 4 m). Na região de Três Coroas há poucos (o OSM local tem pouco); em Novo Hamburgo há muitos.
- **Setas que correm pela rota** (`flowMesh`, `flowTex` com `RepeatWrapping`): geometria nos 170 m à frente com `uv.v = distância/7 m`; a cada quadro só `flowTex.offset.y` muda (custo zero de CPU). Substituem as setas paradas que ficavam perto da conversão. `renderOrder`: rota 1, setas 2, marcas 3.
- **Marcas pintadas** (`buildMarks`, chamado em `rebuildAhead`): zebra na largura toda da via; linha de parada no nosso lado no PARE (com "PARE" escrito antes, `pareTex`) e 5 m antes do semáforo; setas no asfalto 38 m e 20 m antes de cada conversão — com `turn:lanes` uma por faixa (acesas as que servem, cinza as outras), sem dados uma só na nossa faixa (`ARW`).
- **Visão do cruzamento**: em conversão "difícil" (`hardTurn`: tem faixas, é retorno, é fechada > 110° ou há outra conversão em ≤ 120 m) a câmera sobe até 58 m e olha o cruzamento a partir de 110 m antes, até 12 m depois; transição suave (`S.xv`). Liga/desliga em Ajustes → Tela (`xvOn`).
- **Clima real** (Open-Meteo, grátis e sem chave; só com internet): temperatura e condição na barra de cima, cartão do Início (cidade mais perta, mín/máx) e modo estacionado. Atualiza a cada 20 min (tenta de novo a cada 2 min sem internet); guardado em `store 'clima'` e mostrado até 3 h. Com rota, chance de chuva no destino na hora prevista de chegada aparece no cartão da rota se ≥ 30 %. A posição vai arredondada a 2 casas (~1 km).

## 6b. v1.3.0: semáforo 3D, saída da rotatória, histórico de viagens (escolhas do dono)

- **Rotatórias** (`alertas.json 'r'`, `mkalertas.py`): anéis `junction=roundabout|circular` unidos por nós em comum (vários pedaços de via viram um anel), centro, raio (≤ 120 m) e pontos de saída = nós do anel tocados por outra via que SAI dele (mão única que só entra não conta). 1.127 rotatórias no RS. Na rota (`rbOf`): trecho dentro do anel (raio + 4 m), saídas projetadas entre a entrada e a saída da rota contam as que passam; saída tomada = passadas + 1. As manobras do roteador dentro do anel viram uma só `turn:'rb'` (`ex`, `nm` da rua de saída): "Na rotatória, pegue a 2ª saída · Rua X", ícone de rotatória com o número (`#navEx`). Rotatória conta como conversão difícil (visão de cima) e não ganha seta pintada.
- **Semáforo 3D** (`SIG`, `sigFrame` dentro de `buildMarks`): até 4 semáforos da rota nos próximos 260 m, poste na calçada da direita, braço sobre a nossa faixa e foco virado para o carro, na linha de parada (5 m antes do nó). Lentes com cores apagadas (o estado real não é conhecido).
- **Histórico de viagens**: grava todo trajeto (com ou sem rota) a cada 2 s — começa acima de 8 km/h, termina após 3 min parado; ponto novo a cada 25 m, simplificado (Douglas-Peucker 6 m) ao salvar. `store 'viagens'` (últimas 40: início/fim, km, minutos andando, máxima, saída/chegada como "rua, cidade", trajeto). Viagem em andamento em `store 'trkCur'` (sobrevive à tela reaberta). Tela "Viagens" (`#tripSheet`): resumo de 7 e 30 dias, lista e mapa do trajeto (ruas dos tiles + linha vermelha, saída verde, chegada vermelha). Abre tocando em "Rodado hoje" no Início ou no botão do resumo de chegada.
- **Corrigido:** `store 'hist'` guardava ao mesmo tempo km por dia (`[dia,km]`) e viagens (`{t,km}`): a virada do dia apagava as viagens. Agora `histDia` e `viagens` (migração automática).
- **Placa de posto**: só até 1,5 km e escondida quando cai atrás dos cartões da tela (projeção na câmera).

## 6c. v1.3.1: removida a visão de cima nos cruzamentos
- A câmera que subia para uma vista de cima antes de curvas fortes/rotatórias (6a) ficou ruim no uso real e foi retirada a pedido do dono.
- Saíram: a opção `xvOn` em Ajustes, a função `hardTurn` e o bloco de câmera `S.xv`. A câmera agora é sempre `cam.lookAt(S.cp + frente*12)`.

## 6d. v1.4.0: caminho diferente e evitar estrada de chão (escolhas do dono)
- **Mapa:** `tools/mkstate.py` marca cada trecho de terra no bit 4 das flags do `graph.bin` (`surface` = unpaved/dirt/gravel/ground/compacted etc. ou `tracktype` grade3-5) e grava `"terra":1` no `meta.json`. No RS são ~231 mil de 783 mil trechos. O restante do pacote (tiles, nomes, busca) é idêntico ao anterior. `dist/mapa-rs.zip` e `web/mapa-base/` foram gerados de novo.
- **Roteador (Worker):** a busca A* virou `run(PEN)`. Com `terra` ligado, o custo de um trecho de terra é multiplicado por 4: ele ainda é usado no fim do caminho, mas evitado quando há asfalto. A rota devolve `dirt` (metros de terra).
- **Caminho diferente** (modo `alt`): calcula a mais rápida e depois busca de novo com as ruas dela 80% mais caras. Se o resultado for igual, a tela mostra "não há outro caminho bom".
- **Tela "Escolha a rota":** 5 opções; cada uma mostra "x km de terra" quando tem 300 m ou mais. Há uma chave **Evitar estrada de chão** (store `semTerra`) que vale também para os recálculos e para a retomada. Com o mapa antigo (sem `terra`), o app pede para baixar o mapa de novo.

## 6e. v1.4.1: tela escura na central
- O dono reclamou que a tela ficava escura. Havia duas causas no app: (1) o brilho noturno caía para 0,55 no anoitecer e 0,3 à noite, somando com o escurecer da própria York quando o farol liga; (2) a tela de descanso entrava após 3 min parado no Início, com fundo preto e brilho 0,08.
- Ajustes → Tela:
  - **Brilho à noite**: Não escurecer / Pouco (0,9/0,75, padrão) / Médio (0,75/0,55) / Bastante (0,55/0,35). Fica no store `brNivel`; a chave antiga `brOn` saiu.
  - **Tela de descanso**: Desligada (padrão) / 5 min / 15 min (store `pkMin`). Tocar no relógio ainda liga a tela de descanso na hora. O brilho dela passou a ser 0,2, ou o do sistema se o brilho à noite estiver em "Não escurecer".

## 6f. v1.4.2: brilho máximo e sem tela de descanso
- O dono deixa o brilho da central no máximo e mesmo assim achava a tela escura dentro do app (fora dele, clareava). A causa era o brilho próprio da janela (`screenBrightness`), que o app baixava.
- Agora `MainActivity.fullBright()` trava a janela em 1.0 no `onCreate` e no `onResume`, e a página não escurece mais nada. Saíram o brilho por horário, os níveis, `sunTimes` e o card "Tela" dos Ajustes.
- A tela de descanso (relógio, `#park`) foi removida inteira, a pedido do dono.

## 6g. v1.5.0: GPS 3D estilo 4 com seta flutuante e mais fluidez (escolhas do dono)
Antes, o dono avaliou imagens de teste no artefato "GPS 3D: proposta rua larga" e escolheu o estilo 4 (noite), com rota vermelha e a seta flutuante da opção A.

**Fluidez** (medida no simulador com a CPU 4x mais lenta; NH → POA):
- Antes da mudança, o pior quadro de JS chegava a 125–176 ms e a montagem de ruas e prédios levava 100–136 ms de uma vez.
- **Montagem em pedaços:** a montagem de ruas e prédios virou o gerador `r3dGen()`. No frame, `r3dStart()` + `r3dStep(5–7 ms)` montam aos poucos, e as malhas só são trocadas no fim. `buildRoads3D()` síncrono ficou só para o início da rota e para o primeiro "modo livre".
- **Linha da rota:** `rebuildAhead()` só refaz quando o carro andou 15 m (antes refazia a cada 0,12 s, umas 8 vezes por segundo). A faixa começa 30 m atrás do carro.
- **Blocos de mapa:** os que chegam em sequência agora causam uma só remontagem, no máximo a cada 2,5 s. Antes, cada bloco refazia tudo.
- **Resultado:** o pior quadro de JS ficou em ~30–45 ms, e a montagem de ruas gasta no máximo ~22–30 ms por quadro. As pausas que sobram no simulador vêm do desenho por software (SwiftShader).
- **Medidor** (`PERF`, `ceratoDebug.PERF`): em Ajustes → Avançado → Diagnóstico aparece um resumo por minuto dirigindo (store `perf`, as últimas 6 linhas): quadros/s, travadas acima de 70 ms, maior pausa, montagem e velocidade.

**Visual:**
- **Correção de cor:** o chão (`gnd`) era pintado sem `convertSRGBToLinear` e aparecia cinza claro. Era o "cinza" das versões anteriores.
- **Tema `TH.night`:** chão 0x1d2025, asfalto ~0x383b42, calçada 0x464a52 (2,2 m de cada lado), prédios escuros com contorno claro. O contorno é feito no shader pelo uv da caixa (`uEdge`).
- **Larguras e faixas:** `RW=[16,14,11.5,9.5,8]`. O eixo é amarelo, duplo contínuo nas classes 0–2 e tracejado nas outras. As avenidas (classes 0–1) têm divisória branca tracejada a ±W/4.
- **Faixa do carro:** nas avenidas, o carro anda na faixa de dentro (W/8). `laneAt(d,i)` passa para a faixa da direita nos últimos ~90 m antes de virar à direita, e a rota acompanha.
- **Rota:** pinta a faixa inteira (±1,45 m), com as setas brancas correndo (±0,85 m).
- **Setas no chão:** as setas pintadas foram desligadas (o `if(false)` em `buildMarks`).
- **Seta flutuante (`FA`, `faFrame`):** seta 3D vermelha extrudada com contorno branco, brilho, feixe até o chão e anel pulsando.
  - Aparece a 170 m da conversão, cresce até a esquina, flutua e some 6 m depois.
  - Fica do lado da conversão, sobre a entrada da rua. Na rotatória fica no centro da entrada, com o número da saída.
- **Câmera:** um pouco mais baixa e mais perto (`zd=14.5`, `zh=7.2`, olha 16 m à frente).

## 6h. Versão 1.5.1 — aviso único em popup no topo
- `#nav` (cartão da manobra) só aparece perto da conversão (<400 m), entrando e saindo como popup; longe dela some.
- `#alrt` (lombada, curva, limite que cai, pedágio, trecho fiscalizado) saiu da lateral e virou popup no mesmo lugar do topo.
- Prioridade: conversão > radar > alerta. Com conversão perto, o alerta vai na linha de baixo do cartão ("⚠ Lombada · 50 m").
- O radar sobe para o topo (58px) e desce para 186px só quando há conversão perto (classes `#stage.tnear` / `.radon`).

## 6i. Versão 1.5.2 — fluidez real na central (vídeo do dono)
- Vídeo da central mostrou: sem faixa vermelha (estava sem destino), linhas brancas riscando a tela e trancos a ~13 km/h.
- Trancos: o filtro do odômetro descartava a posição quando o carro andava <4 m entre leituras e zerava `G.t` → a previsão voltava para trás. Agora o odômetro tem âncora própria (`G.odo`) e só segura a posição parado de verdade (vel. <0,8 m/s).
- Posição repetida (GPS + passivo) é usada uma vez; com GPS bom nos últimos 6 s, posições de rede/Wi-Fi são ignoradas (faziam o carro pular). Previsão vai até 2 s após o último GPS.
- Origem local nas geometrias (`geoOf`/`swapMesh` e prédios): vértices perto de 0 e a posição grande no objeto (precisão dupla no JS). Evita linhas riscando em GPUs de menor precisão.
- Básico agora desenha todo quadro no modo GPS (antes 1 de cada 2); minimapa a 20 qps no Básico (antes 10).
- Modo livre (sem destino) mostra a faixa vermelha nos próximos 160 m da rua atual.
- Android: A-GPS (`force_time_injection`, `force_psds_injection`/`force_xtra_injection`, permissão ACCESS_LOCATION_EXTRA_COMMANDS) ao ligar o GPS, no máximo a cada 30 min ou quando a página pede reinício.

## 6j. Versão 1.5.3 — Waze/Google Maps na tela inicial (teste)
- Pedido do dono: "igual ao Dudu launcher", Waze na tela inicial ao ligar o carro. O Dudu é o sistema da própria central (Mekede/DUDU) com permissões de sistema; app instalado não consegue embutir outro app (ActivityView/TaskView exigem chave da plataforma).
- O que dá para tentar sem ser sistema: `ActivityOptions.setLaunchBounds` + `setLaunchWindowingMode(5)` por reflexão (janela livre) e `FLAG_ACTIVITY_LAUNCH_ADJACENT` (tela dividida). Só funciona se a central tiver janela livre / multi-janela.
- Bridge: `winInfo()` (freeform, pip, enable_freeform_support, force_resizable_activities, apps instalados, tamanho da tela), `openWin(pkg, modo, uri, l,t,r,b)` e `takeBoot()` (uma vez por processo).
- Ajustes: cartão "Waze / Google Maps na tela inicial (teste)" substitui o antigo "Mapa no PiP" (que só mostrava toast). Janela padrão: 66% da largura à esquerda (WBOX). "Ao ligar a central": Nada / Em janela / Lado a lado / Tela cheia (store `bootNav`), abre 4 s depois do primeiro carregamento.

## 6k. Versão 1.6.0 — Waze de fundo com cartões por cima
- Ideia do dono: manter a tela inicial, abrir o Waze em tela cheia e mostrar os cartões da Cerato por cima, com botão de esconder (só mapa). O teste de janela da 1.5.3 saiu da tela de Ajustes (as funções `winInfo`/`openWin` continuam na ponte).
- Android: `Ovl.kt` usa a permissão "sobrepor a outros apps" (SYSTEM_ALERT_WINDOW) e cria duas janelas TYPE_APPLICATION_OVERLAY:
  - degradê preto na esquerda (60% da largura), NOT_TOUCHABLE e alpha 0.8 (no Android 12+ o toque só atravessa janelas ≤80% opacas);
  - coluna de cartões (`web/overlay.html`, 360 px na escala 1280, `setInitialScale`), que vira uma aba 72×150 no meio da borda esquerda quando escondida.
- Ponte `CeratoOvl` (cmd música, setHidden, home, stop, ready). `MainActivity`: no `onPause` com o modo ligado a página NÃO é pausada (manda evento `bg`), as janelas aparecem; no `onResume` somem.
- Página principal: com `S.bg`, um relógio de 250 ms segue o GPS (`followGPS`) sem 3D e manda `ovlData` (velocidade, limite e rua, música com capa só quando muda, óleo, km do dia, clima).
- Tela inicial: botão "Waze de fundo" (vira "Voltar ao Waze" com o modo ligado). Ajustes: cartão "Waze de fundo" (Waze/Google Maps, permitir sobrepor, abrir agora, abrir sozinho ao ligar a central).
- Cartão da música maior: capa de 118 px, fundo com a capa desfocada, barra com tempo e botões grandes.
