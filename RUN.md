# Como instalar e correr a Perennia

Este guia leva-te do zero à aplicação a correr. Tudo funciona offline.

**A forma mais fácil: o `perennia_setup`.** Na pasta do projeto, duplo clique em
`perennia_setup.bat` (Windows) ou `./perennia_setup.sh` (macOS, Linux, Raspberry Pi). Cria o
ambiente virtual, instala os requisitos, cria a pasta `data/` com a base de dados já com o
conteúdo de base (treinos, exercícios do ginásio, métricas…) e os ficheiros modelo, faz o
autoteste e, se quiseres, configura o GarminDB e o atalho. Pode correr-se outra vez sem estragar
nada. Ver a secção 2 e «Dar a Perennia a um amigo» (secção 7).

**Os teus dados ficam todos numa pasta: `data/`, dentro da pasta do projeto** (ao lado do
`main.py`): `data/in/…` para o que queres importar, `data/out/…` para o que a Perennia grava e
`data/garmin/…` para o GarminDB. Ver a secção 8. A pasta `data/` nunca vai para o git.

**Se vens da versão antiga (VeloLocal), não tens de fazer nada à mão.** Na primeira vez que
abres a Perennia, ela **renomeia** a pasta de dados antiga (`VeloLocal` / `velolocal`) para
`Perennia` / `perennia` (uma só operação, na mesma pasta-mãe, sem copiar nada), a base `velolocal.db`
passa a `perennia.db`, e os caminhos e o formato das sessões antigas que estavam guardados na base
são atualizados. Fica tudo na mesma. Se as duas pastas existirem, a nova ganha e a antiga fica
intacta (nada se apaga). Os `.fit` novos chamam-se `perennia_<data>_<nome>.fit`. Daqui para a frente,
**o nome VeloLocal só existe num ficheiro do código** (`perennia/legacy.py`, que faz esta migração).
Desde a ronda 29, depois disso os dados são **copiados** para `data/` (ver a secção 8).

---

## 1. O que precisas

**Python 3.12 ou superior** (recomendado; a Perennia ainda abre com o 3.11, mas o **GarminDB
precisa do 3.12+**). Mais nada — as bibliotecas instalam-se com um comando e são todas de código
aberto e multiplataforma. O `perennia_setup` escolhe sozinho o Python mais recente que tiveres.

Verifica o que tens:

```bash
python3 --version      # Linux, macOS, Raspberry Pi
python --version       # Windows
```

Se não tiveres Python, instala-o:
- **Windows**: o python.org dá agora o **Python install manager** (também na Microsoft Store).
  Instala-o (duplo clique → Install) e depois, numa janela do **PowerShell** ou da **Linha de
  comandos** (não no Git Bash), instala o Python 3.13:

  ```powershell
  pymanager install 3.13
  py list
  ```

  (`py install 3.13` também serve; o `pymanager` evita confusões com o `py` de um Python antigo.)
  O `py list` mostra os Pythons instalados. Um Python antigo (por exemplo o 3.11) pode ficar: o
  `python` da linha de comandos pode continuar a ser ele — não faz mal, o `perennia_setup.bat`
  procura o 3.13 sozinho (`py -3.13`, ou `%LocalAppData%\Python\bin\python3.13.exe`).
  Com o instalador antigo (python.org até 2025), liga na primeira janela **"Add Python to PATH"**.
- **macOS**: `brew install python` (ou o instalador do python.org)
- **Debian / Ubuntu / Raspberry Pi OS**: `sudo apt install python3 python3-pip python3-venv`
- **Fedora**: `sudo dnf install python3 python3-pip`
- **Arch**: `sudo pacman -S python python-pip`

---

## 2. Instalar

### A forma fácil: `perennia_setup`

Na pasta do projeto (a que tem o `main.py`):

- **Windows** — duplo clique em **`perennia_setup.bat`**.
- **macOS, Linux, Raspberry Pi** — num terminal: `./perennia_setup.sh` (ou `bash perennia_setup.sh`).

O script faz, por esta ordem (e diz o que fez em cada passo):

1. escolhe o Python mais recente que tiveres (3.12+; com só um 3.11, avisa que o GarminDB não
   funciona); cria o ambiente virtual **`.venv`** (se ainda não existir — e, se o `.venv` for de um
   Python antigo e houver um 3.12+, guarda o antigo em `.venv-antigo` e cria um novo) e instala o
   `requirements.txt`;
2. corre `python main.py --setup`, que cria a pasta **`data/`** com a estrutura toda e copia os
   **ficheiros modelo** para `data/in` (um `.gpx`, um treino `.zwo`, o plano modelo, um `LEIA-ME`
   em cada pasta); se houver dados de uma versão anterior na pasta do sistema, copia-os (ver a
   secção 8);
3. cria a **base de dados** `data/perennia.db` com o conteúdo de base: os treinos que vêm com a
   aplicação, os exercícios e as modalidades do ginásio, os complexos, os testes de aptidão, as
   métricas da Saúde e os glossários;
4. corre o **autoteste** do núcleo;
5. pergunta se queres o **GarminDB** (opcional): instala-o no `.venv`, pede o **e-mail** da conta
   Garmin (fica em `data/garmin/config`) e faz o **primeiro login** — pede a palavra-passe (que
   **não fica guardada**) e, se a conta tiver verificação em dois passos, o código MFA;
6. pergunta se queres o **atalho** no Ambiente de trabalho;
7. mostra o resumo.

Pode correr-se **as vezes que quiseres**: o que já existe fica como está (os teus dados, os
modelos que mudaste, a configuração do GarminDB). Com `python main.py --setup --sem-perguntas`
não pergunta nada (sem GarminDB nem atalho).

### À mão

Abre um terminal na pasta do projeto (a que tem o `main.py`) e corre:

#### Linux, macOS, Raspberry Pi

```bash
cd perennia
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

#### Windows (PowerShell)

```powershell
cd perennia
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Se o PowerShell recusar o `Activate.ps1`, corre uma vez:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

> O ambiente virtual (`.venv`) mantém estas bibliotecas separadas do resto do
> sistema. Tens de o ativar sempre que abres um terminal novo — é a linha
> `source .venv/bin/activate` ou `.\.venv\Scripts\Activate.ps1`.

---

## 3. Verificar que funciona, antes de ligar qualquer coisa

```bash
python main.py --self-test
```

Deve imprimir algo como:

```
  rota: Serra de Teste — 5.99 km, 1 subida(s)
  sessão: 5.99 km em 14.5 min, 243 W médios, TSS 24
  .fit: 24821 bytes, 869 registos — CRC ok
núcleo OK
```

Isto importa um GPX, deteta a subida, corre uma sessão inteira com um
ciclista simulado, grava na base de dados e escreve um `.fit` válido — sem
abrir janela e sem hardware. Se isto passar, o núcleo está bom nesta máquina.

Para correr a bateria de testes completa (560 testes, ~60 s):

```bash
python -m unittest discover -s tests -t .
```

---

## 4. Abrir a aplicação

```bash
python main.py
```

**Na linha de comandos, o `python` tem de ser o do `.venv`.** É lá que o `perennia_setup` instala
o GarminDB (e o resto). Se o `python` for o do sistema (por exemplo o Python 3.11 em
`C:\Users\<tu>\AppData\Local\Programs\Python\Python311`), a Perennia abre, mas não vê o
GarminDB. O `Perennia.bat` e o atalho já usam o `.venv`. Na linha de comandos, ativa-o primeiro ou
chama o Python dele diretamente:

| Onde | Como |
|---|---|
| **PowerShell** | `.\.venv\Scripts\Activate.ps1` e depois `python main.py` — ou só `.\.venv\Scripts\python main.py` |
| **Git Bash** | `source .venv/Scripts/activate` e depois `python main.py` — ou só `.venv/Scripts/python main.py` |
| **macOS / Linux** | `source .venv/bin/activate` e depois `python main.py` — ou só `.venv/bin/python main.py` |
| **PyCharm** | *Settings → Project → Python Interpreter* → `<projeto>\.venv\Scripts\python.exe` |

Para confirmares, `python --version` dentro do `.venv` deve dar 3.12 ou mais recente. Se te
enganares, a Perennia avisa logo ao abrir (ronda 33).

Outras opções:

```bash
python main.py --fullscreen
python main.py --window                 # em janela, mesmo que da última vez não fosse
python main.py --width 1920 --height 1080
python main.py --data-dir ./dados       # base de dados nesta pasta
PERENNIA_FPS=1 python main.py               # mostra os fotogramas por segundo
```

**Resolução.** Não precisas destas opções: em **Definições → Resolução**,
Enter percorre as janelas que cabem no teu monitor (1280×720, 1366×768,
1600×900, 1920×1080, 2560×1440, 3840×2160) e o ecrã inteiro. **F11** alterna
o ecrã inteiro em qualquer altura, também a meio de uma sessão, e podes
arrastar os cantos da janela. A aplicação abre sempre como a fechaste. O
mínimo é 1024×640, porque abaixo disso o HUD não cabe. O ecrã inteiro usa a
resolução do monitor.

**Suavização (antialiasing).** A janela abre com antialiasing 4×: a estrada,
as linhas dos gráficos e o contorno do perfil saem sem serrilhado. Se a
placa gráfica não aceitar 4×, a aplicação tenta 2× e depois sem, sozinha.
Num computador lento ou num Raspberry Pi podes baixar para 2× ou desligar em
**Definições → Suavização**; a mudança aplica-se ao reabrir a aplicação.

### Abrir como uma app, sem o PyCharm

O PyCharm serve para **programar**; para **usar** a Perennia não precisas dele. Há dois caminhos
e os **dados são os mesmos** nos dois (a mesma base de dados, os mesmos `.fit`), por isso podes
trocar à vontade.

**Caminho 1 — o mais rápido (usa o teu projeto, tal como está):**

| Sistema | Como |
|---|---|
| **Windows** | duplo clique em **`Perennia.bat`**. Usa o ambiente virtual do projeto (`.venv`, o que o PyCharm criou, ou o da secção 2) e abre **sem a janela preta**. |
| **macOS / Linux / Raspberry Pi** | `./perennia.sh` (no terminal, ou duplo clique se o gestor de ficheiros deixar). |

Depois de um `git pull` a versão nova já é a que abre: não há nada para reconstruir. Se a
aplicação fechar com um erro, fica em **`perennia-erro.log`** na pasta dos dados (secção 8); para
veres as mensagens em direto, abre um terminal e corre `python main.py`.

**Um ícone no Ambiente de trabalho (Windows):** duplo clique em **`criar_atalho_windows.bat`**.
Aparece o atalho **Perennia**, com o ícone da aplicação. Botão direito no atalho → *Fixar na barra
de tarefas* (ou *Fixar no Iniciar*) e já a abres como qualquer outra app. Se já fizeste o build
(caminho 2), o atalho aponta para o `Perennia.exe`; senão, para o ambiente do projeto.

**Caminho 2 — uma app a sério (`Perennia.exe`, sem precisar de Python):**

1. Duplo clique em **`build_windows.bat`** (uns minutos da primeira vez; é o da secção 7). Corre o
   autoteste e empacota. No fim tens **`dist\Perennia\Perennia.exe`**, já com o ícone.
2. Duplo clique em **`criar_atalho_windows.bat`** outra vez: o atalho passa a apontar para ele.
   (Ou arrasta o `Perennia.exe` para o Ambiente de trabalho com *Alt* carregado, para criar um atalho.)
3. Para teres uma versão nova da app depois de um `git pull`, voltas a correr o `build_windows.bat`.
   A pasta `dist` não vai para o git. Os dados ficam, que estão em `data/` (fora de `dist`).

No Mac e no Linux o empacotamento é o `./build.sh` (sai `dist/Perennia-mac.zip`, com a
`Perennia.app` lá dentro: arrasta-a para a pasta *Aplicações*). O GitHub também a pode gerar sozinho
(secção 7, «Alternativa: o GitHub faz tudo»).

**Linux com ícone no menu de aplicações:** cria o ficheiro `~/.local/share/applications/perennia.desktop`
com (troca `/caminho/para` pela pasta do projeto):

```ini
[Desktop Entry]
Type=Application
Name=Perennia
Exec=/caminho/para/perennia/perennia.sh
Icon=/caminho/para/perennia/perennia/assets/app_icon.png
Terminal=false
Categories=Sports;
```

O ícone da aplicação está em `perennia/assets/app_icon.png` (janela) e `packaging/perennia.ico` (o `.exe`);
`python tools/make_app_icon.py` volta a desenhá-los.

### Primeira vez, passo a passo

1. **Definições** (no topo, ou F8) → separador Atleta: mete o teu nome, ano de nascimento, peso e FTP.
   No nome, escreve diretamente com o teclado (Backspace apaga). As setas
   ←/→ ajustam os valores (no peso, 0,1 kg por toque; Shift+←/→ dá 1 kg);
   Enter alterna unidades, idioma e pausa automática.
2. **Dispositivos** (no topo, ou F4) → a janela tem um bloco por ligação: **Bluetooth**
   (`Procurar Bluetooth` encontra o trainer, a cinta e a máquina de remo) e **ANT+** (`Procurar
   ANT+` usa a antena USB). Os aparelhos encontrados ficam **por baixo** da sua ligação, recuados;
   os ligados levam o **✓** e o que estão a mandar agora («150 W · 88 rpm»); Enter liga ou desliga.
   Se ainda não quiseres hardware, o bloco **SEM HARDWARE** tem o Trainer, a Banda cardíaca, o
   Remo e a Passadeira simulados e podes experimentar a aplicação toda. No fim da janela, **Dispositivos
   ligados** é só uma lista informativa (sem ações) com a ligação e os valores de cada aparelho.
3. **Ciclismo** → separador Treinar → **Sessão de treino**: abre uma
   janela (grande) com os modos da sessão — **Livre**, **Carregar
   treino**, **Do computador**, **Challenge** e **Testes**. Tudo pode ser
   uma sessão de treino; muda só o modo, e escolhe-se na mesma janela (Esc
   volta ao passo anterior).
   - **Carregar treino** mostra a lista de treinos ali mesmo; a ficha do
     treino tem, em baixo à direita, **Configurar sessão de treino** (Enter).
   - **Livre** passa logo à preparação da sessão.
4. Na **janela da sessão** escolhes tudo de uma vez: **Aparelhos** (Enter
   abre o emparelhamento), **Rota (.gpx)** (Enter abre a lista das tuas
   rotas numa janela) ou **Carregar um .gpx novo** (mostra os `.gpx` de `data/in/gpx`; ou arrasta um
   `.gpx` de qualquer sítio para a janela), **Segmentos do Strava** dessa rota, **Modo de sessão**
   (sozinho ou comparação), ERG (nos treinos ERG) e **Auto lap**. A sessão
   livre precisa de uma rota; num treino a rota é opcional. **Por agora, as sessões de treino
   não desenham o mundo 3D**: o fundo é da cor do tema (a sessão livre, com rota, continua a ter
   a estrada). A qualidade do 3D está em Definições → Ecrã e idioma.
   O mundo é construído antes de arrancar — vês a barra "A preparar a rota".
5. Pedala.

**Strava sem internet.** Se, ao procurar os segmentos, a aplicação não
conseguir ligar-se ao Strava, aparece o aviso **«Não foi possível ligar ao
Strava»** com duas escolhas: **Prosseguir sem Strava** (a sessão corre igual,
sem os segmentos) ou **Cancelar a sessão**.

### Teclas durante a sessão

As teclas são **as mesmas em todos os desportos** — ciclismo, corrida, natação, remo e ginásio:

| Tecla | O que faz |
|---|---|
| **L** | marca uma **volta** (como nos Garmin) |
| **P** ou clique em **❚❚ Pausa** | **pausa** — abre o aviso **PAUSA** ao centro — e retoma |
| **Esc** | também pausa (abre o **PAUSA**) e **não termina** por acidente; com o PAUSA aberto, Esc retoma |
| **F10** ou clique em **■ Terminar** | pergunta «Terminar a sessão?»; Sim grava o `.fit` e vai para o resumo, Não volta |
| **D** (na pergunta de terminar) | **Terminar sem guardar**: apaga a sessão, sem `.fit` nem histórico |
| **N** | **saltar bloco**: o passo do treino (ciclismo, corrida, remo) ou o exercício/bloco (ginásio) |
| **Espaço** | **começar sem contagem**, durante a contagem dos 15 s (no ginásio, durante a sessão, é o Lap) |
| **+ / −** | ciclismo e remo: mais / menos **resistência** · corrida: **velocidade** · natação: + / − piscina |
| **↑ / ↓** | corrida: **declive** · ciclismo: resistência (ou intensidade, em ERG) · ginásio: linha anterior / seguinte |
| **T** | corrida: escrever o total que o visor da passadeira mostra |
| **V** | remo: outra página de campos |
| **F4** | **Dispositivos** — a sessão **fica em pausa** enquanto estiver aberto |
| **F8** | **Definições** (só algumas; ver abaixo) — a sessão **fica em pausa** |
| **F9** | **Glossário** (fora das sessões) |
| **F11** | ecrã inteiro |

**O aviso PAUSA.** Quando a sessão está em pausa (à mão ou por teres aberto um menu), aparece ao centro
um aviso com a palavra **PAUSA** e dois botões:

- **Retomar sessão** (clique, **P**, **Esc**, **Enter** ou **Espaço**): o tempo volta a correr;
- **Terminar treino** (clique, **F10** ou **D**): pergunta «Terminar a sessão?» (Sim · Não · Terminar
  sem guardar). Se escolheres **Não**, voltas ao PAUSA.

A **pausa automática** do ciclismo (parares de pedalar) continua a ser só um aviso no topo, que
desaparece quando pedalas; o aviso ao centro é para a pausa **à mão** e para a dos menus.

**Dispositivos e Definições durante uma sessão.** Podes abri-los a qualquer altura (F4, F8 ou os
botões da barra do topo): abrem **por cima** da sessão e **põem-na em pausa** — o tempo, o treino e o
`.fit` ficam parados. Ao fechar, a sessão **não arranca sozinha**: vês o aviso PAUSA e retomas tu.
Nas **Definições** só aparece o que se pode mexer sem estragar a sessão:

| Separador | O que tem durante a sessão |
|---|---|
| **Geral** | só os **passos seguintes** no treino |
| **Desportos** | só o separador **do desporto em que estás** (a natação não tem) |
| **Ecrã e idioma** | só **Tema, Unidades e Idioma** |
| **Atalhos de teclado** | tudo |
| **Configurações sonoras** | tudo (os bips são os mesmos para todos os desportos) |

Não aparecem o **Atleta**, as **Ligações Externas**, a resolução, a suavização… (isso muda-se fora da
sessão). **Guardar** (Ctrl+S) grava; **Esc** com alterações por guardar pergunta primeiro. Os atalhos e
os bips novos valem já ao voltar; as métricas e a disposição do ecrã, e o tema, valem por inteiro na
sessão seguinte. **Backups** e **Desligar** continuam a cinzento até terminares a sessão.

Todas as sessões (ciclismo, corrida, natação, remo, ginásio) começam com uma
**contagem de 15 s** ao centro do ecrã; a sessão só arranca no fim, ou antes se carregares em
**Espaço** (começar sem contagem). **Esc**
durante a contagem cancela (nada fica gravado). Nos **treinos estruturados**
(um treino da lista, um teste, um plano de voltas) não há auto lap para
escolher: **cada bloco feito fecha uma volta**, sozinho.

**Atalhos únicos.** As teclas destas tabelas são as de origem: em **Definições → Atalhos de
teclado** mudas qualquer uma (Enter na linha e carrega na tecla nova). **Marcar volta, Pausa / retomar,
Terminar, Começar sem contagem e Saltar bloco são uma só definição para todos os desportos**
(grupo «Sessões de treino (todos os desportos)»): mudas uma vez e vale em todos. Só ficam à parte as
que fazem sentido num desporto: a **resistência** (ciclismo e remo), a **velocidade e o declive** da
corrida e o escrever o total do visor, e a **página de campos** do remo. Se já tinhas mudado a
tecla de um desporto (por exemplo a volta do remo), essa passa para a definição única, sozinha. A
aplicação avisa se a tecla já é de outro atalho no mesmo contexto ou se é de
navegação (setas, Enter, Esc, Tab…, que são fixas; **J** e **K** também não, porque mudam de linha no
ginásio — só com Ctrl ou Alt). **Guardar** fixa,
**Cancelar** desfaz, e **Repor as teclas de origem** volta tudo atrás.

O **tempo total** fica em grande, ao centro, no topo das sessões de ciclismo, remo, corrida e natação.
Por baixo aparece o tempo da volta. **O ginásio já não tem esse relógio**: a contagem da série (por
tempo) e a do descanso vão para a métrica **Série / descanso** (ver «A sessão de força»).

**Volta automática.** Antes de começar qualquer treino há a opção **Volta
automática**, desligada por omissão. Enter alterna entre desligada, por
tempo e por distância; ←/→ escolhem o valor:

- por tempo: de 1 min a 30 min;
- por distância, conforme o desporto: ciclismo 1–10 km, remo 250 m–2 km,
  corrida 400 m–5 km (inclui a milha), natação 50–400 m.

A tecla L continua a marcar voltas à mão.

**O relógio só conta enquanto pedalas.** Ao entrar na sessão aparece
"Começa a pedalar para arrancar": o trainer já tem a resistência certa, mas
o tempo só começa à primeira pedalada.

**Pausa automática.** Se parares de pedalar, ao fim de 3 segundos a sessão
pausa sozinha ("PAUSA AUTOMÁTICA — pedala para continuar"); volta a pedalar e
continua. A exceção é uma descida: se deixares de pedalar a rolar, continuas a
descer até a bicicleta abrandar, como na estrada. Podes desligar a pausa
automática nas Definições.

Parar de pedalar conta mesmo quando os pedais continuam a emitir. A Assioma
parada repete a última mensagem, com a última potência e a última cadência.
Ao fim de 3 s sem pedaladas novas, a aplicação passa a contar potência e
cadência a zero, como manda a norma ANT+, e 3 s depois pausa. Se te
esqueceres do botão e fores à casa de banho, os pedais adormecem e a
aplicação continua à espera deles, sem limite de tempo. Quando voltares e
pedalares, acordam, são encontrados outra vez e a sessão continua. O tempo em pausa aparece no resumo, e não conta
para o tempo da sessão nem para as classificações.

**Pausa manual.** P, ou o botão **❚❚ Pausa**, pausa até carregares outra vez
— pedalar não a desfaz, para poderes ajustar a bicicleta sem a sessão
arrancar sozinha.

### O ecrã inicial

Doze cartões, **todos do mesmo tamanho** e com ícones discretos: na primeira fila os cinco desportos
(**Ciclismo**, **Remo**, **Corrida**, **Natação** e **Ginásio**), a
**Saúde** e o **Treinador**; na segunda, **Rotas** (os .gpx e os segmentos, desde a ronda 47),
**Estatísticas gerais**, **Inventário de artigos**, **Exercícios** e **Longevidade**. O Calendário deixou
de ser um cartão: **está no próprio ecrã inicial** (ver abaixo), e os
**Backups e Sincronização** estão na barra do topo. Um título que não caiba numa linha parte-se em
duas (a letra nunca fica abaixo de 12 px). O título fica sempre por baixo do ícone, com a
letra a ajustar-se à largura do cartão. Escolhe-se com as setas e Enter, ou
com o rato.

Por baixo dos cartões: à esquerda, a sequência de treino, a forma e as
**próximas atividades** planeadas (só para teres noção do que aí vem; um
clique abre o dia); ao centro da página, **o calendário do mês**, grande
(com os treinos feitos e planeados). ↓ a partir da segunda fila de cartões
entra no calendário: setas mudam o dia, PgUp/PgDn o mês, T volta a hoje,
↑ na primeira semana regressa aos cartões. **Enter (ou um clique) num dia
abre-o**, numa janela: o que fizeste e o que estava planeado, a **nota do dia** (em baixo, na
própria janela), o botão **Diário de saúde** (abre a Saúde nesse dia) e **+ Planear treino**
(ver «Calendário»). O título do ecrã inicial já não tem mensagem por baixo.

**A barra do topo** (um pouco mais alta) está sempre visível, em todos os
ecrãs:

- À esquerda, os teus aparelhos com o estado: verde ligado, vermelho
  perdido, cinzento desligado.
- A **pesquisa** (Ctrl+F) fica sempre aqui, ao lado da data e da hora, com
  uma lupa: filtra a lista do separador onde estás enquanto escreves.
- À direita, a **data e a hora** («sáb 31/10/2026 · 09:05») e quatro botões:
  **Dispositivos** (F4), **Backups**, **Definições** (F8) e **Desligar**
  (Ctrl+Q). Backups fica a cinzento durante uma sessão.
- **Dispositivos** abre uma janela por cima do ecrã onde estás, também a
  meio de uma sessão — e, numa sessão, **a sessão fica em pausa** até voltares (aparece o aviso
  PAUSA). Aí ligas ou desligas cada aparelho. Quando um aparelho se desliga aparece o aviso
  "⚠ … desligou-se", e quando volta, "… voltou".
- **Definições** também abre durante uma sessão (a sessão fica em pausa), mas só com os separadores
  e as opções que se podem mexer sem a estragar (ver «Teclas durante a sessão»). **Desligar** fica
  a cinzento: termina a sessão primeiro.
- **Desligar** pergunta sempre "Sair da Perennia?". A resposta já
  escolhida é "Não", para um Enter distraído não fechar a aplicação.
- **As mensagens** («Guardado», um erro, onde ficou um ficheiro…) aparecem
  sempre no mesmo sítio — ao centro, na linha do título — a **bold**, em
  letra amarela sobre um fundo escuro, para se verem em qualquer tema.
  Duram uns segundos; as compridas passam a duas ou três linhas.

**As Definições estão em separadores**: Atleta, **Geral**, **Desportos**,
Ecrã e idioma, Ligações Externas, **Atalhos de
teclado** e **Configurações sonoras** (a Sincronização mudou-se para o menu **Backups e
Sincronização**). Tab e Shift+Tab mudam de separador; também podes clicar.

- **Atleta**: os limiares de todos os desportos — a FTP do ciclismo, a
  LTHR, a **FTP do remo**, o **ritmo de limiar da corrida** (min/km) e a
  **CSS da natação** (min/100 m) — cada um com a descrição do que é e para
  que serve. As zonas saem daí. Também aqui: se **as atividades importadas
  contam** para a forma.
- **Geral**: sensação de declive, n.º de passos seguintes, pausa
  automática, ligação preferida e ligar ao abrir. O feedback no fim de
  cada sessão é **sempre pedido** (já não se desliga).
- **Desportos**: um separador por **Ciclismo, Remo, Corrida e Ginásio**
  (PgUp/PgDn muda; a natação não tem opções aqui — só precisa do construtor
  de treinos e das estatísticas), cada um com secções (Ctrl+←/→ muda):
  **Métricas de sessão disponíveis** (liga e desliga as que o ecrã da
  sessão pode mostrar), **Disposição do ecrã de sessão** e, no ciclismo, no
  remo e na corrida, **Sessões Não ERG** — os limites do teu aparelho
  quando é manual: **níveis do rolo**, **n.º de resistências** (remo),
  **velocidade e inclinação máximas** (passadeira). O construtor de
  treinos respeita estes limites. O ginásio não tem Sessões Não ERG.
- **Disposição do ecrã de sessão**: **Escolher as métricas do ecrã** (o editor mostra «12 de 16
  métricas» e tem os botões **− Métrica** e **+ Métrica**, ou as teclas **[** e **]** — é por aqui que
  se muda o número de métricas; a linha «Número de métricas no ecrã» já não existe) e **Disposição
  dos painéis**, que abre sempre o ecrã **do desporto em que estás** (o ginásio abre o do ginásio).
  O ecrã da sessão desenha as métricas sozinho: a grelha ajusta-se (8 → 4 × 2, 12 → 4 × 3…); no
  remo, mais de 12 passam a mais páginas (V muda); no ginásio, o ecrã tem os painéis estado,
  métricas, séries e lista, que se arrumam como os do ciclismo. Esse editor e a **Disposição dos
  painéis** só têm o separador do desporto de onde vieste.

**Atalhos de teclado** mostra todas as teclas da aplicação, por grupo (em
qualquer ecrã, **sessões de treino de todos os desportos**, ciclismo, remo, corrida e natação,
construtores, listas e calendário). **Ctrl+S** guarda em qualquer ecrã que
tenha alguma coisa para guardar. Os atalhos de volta, pausa, terminar, começar sem contagem e
saltar bloco são **um só para todos os desportos**; a resistência, a velocidade e o declive têm o
seu (ver «Teclas durante a sessão»).

**Durante uma sessão** as Definições têm só cinco separadores: **Geral** (os passos seguintes),
**Desportos** (só o desporto da sessão), **Ecrã e idioma** (tema, unidades e idioma), **Atalhos de
teclado** e **Configurações sonoras**.

**As regras de todos os ecrãs:**

- **Sem barras de deslocamento.** Quando as linhas não cabem na altura,
  continuam numa coluna ao lado, até ocupar a largura do ecrã. Só uma lista
  enorme (o inventário de exercícios da Longevidade, por exemplo) passa a
  ter páginas — o número da página aparece por baixo («1/3 ↑↓»).
- **Os botões de ação** (Guardar, Apagar, Exportar, + Novo…) ficam **todos
  em baixo, à direita** — em todos os ecrãs; o principal é o da ponta,
  realçado. **← Voltar** fica em baixo, à esquerda. ↑↓ chegam aos botões
  como a qualquer linha.
- **Pesquisa em todos os separadores**, na barra do topo (sempre no mesmo
  sítio, com uma lupa): clica na caixa ou carrega **Ctrl+F** (ou **/**) e escreve — a lista filtra-se
  enquanto escreves (sem acentos nem maiúsculas a atrapalhar). Esc limpa o
  texto; outro Esc sai da pesquisa.
- **Escolhas com lista e pesquisa.** Enter numa opção de escolha (tema,
  ligação, desporto…) abre uma **lista com pesquisa**: escreve para filtrar,
  ↑↓ e Enter escolhe. As setas ←/→ ficam para os números (e ainda passam à
  opção seguinte, para quem prefere).
- **Seletor de datas em todos os campos de data** (inventário, análises,
  sincronização, testes…): Enter abre o mês em grelha — ←/→ dia, ↑/↓
  semana, PgUp/PgDn mês, H hoje; também podes escrever a data (AAAA-MM-DD ou
  DD/MM/AAAA) ou clicar num dia.
- **Nos construtores de treinos** (de qualquer desporto), voltar atrás com
  alterações por guardar abre a pergunta **Sair sem gravar · Cancelar ·
  Guardar**: sair sem gravar volta ao menu, Cancelar (ou Esc) volta à edição,
  Guardar grava e sai.
- **Não há «arquivar».** As opções de arquivar exercícios e de desativar
  testes saíram; o que estivesse escondido assim voltou a aparecer.

### Temas

Em **Definições → Ecrã e idioma → Tema**, ←/→ mudam o tema e **o novo aspeto
vê-se logo**. Só fica com **Guardar**; **Cancelar** (ou sair sem guardar)
volta ao tema que estava. São quatro, todos sem preto:

- **Perennia** (o de origem): fundo claro, faixa do topo azul-marinho e
  ações em azul.
- **Sálvia**: claro, com verde.
- **Areia**: claro e quente, com cobre.
- **Ardósia**: cinzento-azulado médio, para salas com pouca luz.

As cores das zonas (verde-água, verde,
amarelo, laranja, vermelho, roxo) são as mesmas do intervals.icu em todos
os temas.

Por baixo fica a **sequência**: dias seguidos e semanas seguidas a treinar
(conta até hoje, ou até ontem se hoje ainda não pedalaste), os melhores de
sempre e as sessões desta semana. Conta o ciclismo e a força.

Ao lado fica a **forma**: fitness, fadiga e forma de hoje, com uma frase a
dizer em que fase estás (ver *Fitness, fadiga e forma*, abaixo).

Em todos os menus há **← Voltar** em baixo, à esquerda, para voltar atrás com
o rato. O Esc também volta.

### O ecrã da sessão

- **Em cima:** o relógio e a distância. À direita, a **resistência**
  (− / +), Pausa e Terminar. Por baixo, **6 caixas numeradas**, cada uma
  com 1 a 7 métricas e um ícone por métrica. Com até 4 métricas, o valor
  aparece em grande por baixo do nome; com mais, nome e valor ficam na
  mesma linha.
- **Ao meio, à esquerda:** as barras das **zonas de potência e de FC**. A
  barra tem as zonas todas, com as cores, e enche até ao valor atual; por
  cima aparece a zona (por exemplo "Z3 · Tempo"), o intervalo dela em
  watts e em W/kg ("188–225 W · 2.6–3.1 W/kg") e o valor atual. Num treino
  aparece também o **plano**: o passo atual (quanto falta e o alvo em W e
  % da FTP), os passos seguintes e uma barra com o progresso do passo.
- **Ao meio, à direita:** a classificação e, por baixo, as **voltas**, sempre
  visíveis. A volta em curso aparece ao vivo (tempo, distância, potência
  média, zona de potência, cadência média, FC média), seguida das últimas
  voltas fechadas. Ao carregar em **L** o painel pisca e a volta passa para
  a lista.
- **Ao centro:** a subida em curso e a fuga.
- **Em baixo:** à esquerda, o **tempo em cada zona** de potência e de FC,
  em barras que vão enchendo ao longo da sessão. Ao centro, o perfil dos
  **próximos 2 km**. Por baixo, o perfil da **rota completa** de lado a
  lado, com a **linha da potência** (amarela) e a **linha da FC** (vermelha)
  por cima da parte já feita, para veres se foste regular.

**Mudar a resistência a meio.** **+** / **−** (ou ↑ / ↓, ou os botões no
ecrã). Sem treino em ERG, muda a sensação de declive em passos de 10 % (de 0
a 150 %). Num treino em ERG, muda a intensidade do alvo em passos de 5 %:
se estás fraco, −5 % baixa todos os alvos do treino.

**Terminar pergunta primeiro.** F10 ou **■ Terminar** abrem "Terminar a
sessão?". Enquanto a pergunta está no ecrã, a sessão fica parada. **Sim**
(ou Enter) grava e vai para o resumo. **Não** (ou Esc, ou N) volta à
sessão em pausa, e a sessão continua mal voltes a pedalar.

**As métricas no ecrã.** Em **Definições → Desportos → Disposição do ecrã
de sessão** escolhes o que aparece e onde. Em **Definições → Desportos →
Métricas de sessão disponíveis** desligas as que nunca usas, e elas deixam
de aparecer no editor.

**Métricas.** Além das que já havia: **potência/peso** (W/kg, média de 3 s)
e a média, **torque** e **torque médio**, **intervalo da zona** (de potência
e de FC), **zona de potência média**, **velocidade média** e **cadência
média**.

**Zonas.** Zona de potência Z1 Recuperação a Z7 Neuromuscular, em % da FTP;
zona de FC Z1 a Z5, em % do limiar cardíaco. Sem limiar cardíaco (LTHR) nas
Definições, estima-se a partir da FC máxima ou da idade, mas defini-lo é mais
certo. **Potência E/D** dá os watts de cada perna.

A sessão **nunca termina sozinha**: pausada, continua aberta. Se chegares ao fim da rota, ela dá a
volta e continuas: cada volta completa fica marcada (aparece "Volta N
completa" com o tempo, e fica gravada na base de dados), as subidas voltam a
contar, e na classificação da rota entra a tua volta mais rápida. Se um
treino acabar, a aplicação avisa e continuas em modo livre. Só o botão de
parar termina — e o que estava feito até aí fica no `.fit`, seja a meio de
uma volta ou a meio de um treino.

### Objetivos: de cada treino e de cada bloco

Cada treino tem um **objetivo geral** escrito: o que deve treinar. Cada
bloco tem um nome (Aquecimento, Principal, Esforço, Recuperação,
Arrefecimento), um **objetivo** e o **alvo**: FTP e watts no ciclismo,
watts e ritmo /500 m no remo, ritmo e RPE na corrida e na natação, e RPE
nos blocos leves. No ginásio, cada exercício é um bloco: séries ×
repetições, carga, RPE e descanso.

- Os treinos que vêm com a aplicação têm o objetivo escrito à mão.
- Nos teus, enquanto não escreveres nada, o objetivo é sugerido pela
  estrutura do treino (por exemplo, «Resistência aeróbia: consolidar a
  base…»), e aparece a nota de que é uma sugestão.
- Escreve-se em **«Objetivos do treino e dos blocos»**, no resumo de cada
  treino. No construtor também há as linhas **Objetivo do treino** e
  **Objetivo do bloco**.

**O resumo antes de começar.** Ao escolher um treino na Lista de treinos
(ciclismo, remo, corrida, natação ou ginásio) aparece o cartão do treino,
no estilo do intervals.icu:

- o nome do treino, a duração e a carga;
- a intensidade em palavras e o esforço percebido previsto;
- o objetivo;
- o gráfico dos blocos: a altura é a intensidade, a largura é o tempo, a
  cor é a zona, e a linha tracejada marca o limiar;
- a lista dos blocos, com as repetições agrupadas («5 × Esforço»), o
  objetivo e o alvo de cada um.

Daí carregas em **Configurar sessão de treino** (em baixo à direita, ou
Enter), que abre a janela da sessão.

**Durante a sessão** aparecem o objetivo e o alvo do bloco em curso:

- **Ciclismo:** no aviso de cada bloco novo e, se houver espaço, por baixo
  do título do plano.
- **Remo, corrida e natação:** na zona do passo.
- **Ginásio:** como «Objetivo:», por baixo das séries.

### Análise de uma sessão (todos os desportos)

No **Histórico** de cada desporto (e no calendário), escolher uma sessão
abre a análise em quatro separadores (Tab muda):

1. **Geral** — o **tipo de sessão** (sessão livre e a rota, treino e o tipo
   do treino — por exemplo «Treino: Sweet spot 3×12 · Potência · ERG» —,
   teste, Challenge), a data, os números da sessão, as voltas e o `.fit`.
2. **Feedback** — o ecrã do feedback ali mesmo (ver abaixo): RPE, dores,
   sensação, objetivo cumprido e comentário. Sair com alterações por guardar
   pergunta.
3. **Análise do treino** — num treino por blocos, uma linha por bloco: o
   alvo, o feito (média), a FC, o tempo dentro do alvo e o resultado
   (**✓ cumprido** com 75 % do tempo no alvo, **~ em parte**, **✗ não
   cumprido**, **✗ não acabado** ou **— não feito**). A margem é a do bloco
   (alvo exato ou ± %); nos blocos leves (aquecimento, descanso, retorno à
   calma) há mais folga. Os blocos seguem as voltas de cada bloco (assim os
   blocos por distância também batem certo). No ginásio: séries,
   repetições, volume e cumprimento de cada exercício, com **Análise
   detalhada** (em baixo, à direita). Numa sessão livre não há blocos para
   comparar.
4. **Infográficos** — **Gráfico com os blocos**: as linhas da sessão
   (potência, FC, cadência; velocidade na corrida; voga no remo), cada uma a
   ligar e desligar com ←/→, e por baixo os **blocos do treino** com as
   cores das zonas e a linha do **alvo**. No ciclismo também **Relatório**,
   **Curva de potência**, **Zonas** e **Picos** (**[** e **]**, ou um clique,
   mudam de vista).

### Feedback no fim de cada sessão

**A avaliação do treino é agora do Treinador** (ver «O Treinador», mais abaixo): o painel da
direita chama-se **Treinador** e começa pela leitura dele — a forma com que entraste na sessão,
se foi um dia pesado para a tua carga habitual, o que acrescentou à longevidade e **o que fazer a
seguir** (descansar, baixar ou subir alvos, repetir, seguir o plano, e o próximo treino do
calendário). Por baixo continua a análise que já existia (execução, objetivo, sensações).

Quando uma sessão termina, por cima do resumo aparece **«Como correu esta
sessão?»**:

- À esquerda, **«Prescrito e realizado»**: os blocos do treino (a cor é a
  zona), com a potência (ou o ritmo) e a FC por cima. A FC usa o eixo da
  direita.
- À direita, as perguntas. Tudo é opcional:
  - **Esforço percebido (RPE)**, de 1 a 10;
  - **Dores**, de 0 a 10;
  - **Sensação geral**, de Péssima a Ótima;
  - **O objetivo foi cumprido?**: Sim, Em parte ou Não;
  - **Comentário**, em texto livre.
- **↑↓** muda de pergunta e **←/→** muda o valor. Nas linhas do RPE e das
  dores podes escrever o número, e **Backspace** limpa a resposta. Guardas
  com **Ctrl+S** ou com **Guardar e analisar**. **Agora não** (Esc) fecha
  sem guardar.

**A análise** é feita no computador, sem rede nem IA, e muda enquanto
respondes. Cruza o objetivo do treino com o que disseste:

- **Sessão:** duração, potência ou ritmo (e % da FTP), FC e carga.
- **Execução:** a percentagem do tempo dentro do alvo de cada bloco e a
  parte da duração prevista que fizeste.
- **Objetivo:** o objetivo do treino comparado com o RPE previsto e o que
  sentiste, com a tua resposta ao «objetivo cumprido?» e com a execução.
  Daí sai se a sessão foi **proveitosa**: sim, em parte ou não, e porquê.
- **Sensações:** as dores (com o cuidado que pedem) e o teu comentário.

Em cima fica a frase-resumo, num chip verde, amarelo ou vermelho. Por
exemplo: «Proveitosa · Sessão de recuperação cumprida dentro do
prescrito».

Tudo fica guardado para o futuro agente treinador. O feedback pode ser
dado ou corrigido mais tarde, na primeira linha do resumo ou do detalhe da
sessão, no Histórico. É sempre pedido.

### Ecrã da sessão, por desporto (arrastar as métricas)

Em **Definições → Desportos → Disposição do ecrã de sessão**, escolhe o
desporto. Aparece uma miniatura do ecrã da sessão e, por baixo, todas as
métricas que esse desporto conhece. As que já estão no ecrã aparecem
realçadas. O tempo total fica sempre ao centro, em cima.

| Desporto | O que se arruma |
|---|---|
| Ciclismo | as 6 caixas do HUD, com 1 a 7 métricas cada |
| Remo | 2 páginas de 12 quadrados (separadores Página 1 e Página 2) |
| Corrida, Natação | 8 quadrados |
| Ginásio | 4 quadrados no painel da sessão (FC, zona, séries, volume, tempo…) |

**Com o rato:**

- arrasta uma métrica da paleta para um lugar;
- arrasta um lugar para outro para trocar. No ciclismo, isto muda a métrica
  de caixa ou de ordem;
- no ciclismo, arrasta o título de uma caixa para outra para trocar as
  caixas inteiras.

**Com o teclado:**

- as setas escolhem o lugar;
- **Enter** abre a lista das métricas;
- **,** e **.** trocam pela métrica anterior ou seguinte;
- **Del** esvazia o lugar;
- **R** duas vezes repõe o ecrã de origem.

Fica com **Guardar** (em baixo, à direita); **Cancelar** volta ao gravado.

### Disposição do ecrã da sessão (arrastar painéis)

Em **Definições → Desportos → Disposição do ecrã de sessão** (ou no botão
**Disposição do ecrã**, em cima à direita, no editor das métricas) decides
**onde fica cada painel** — um separador por desporto (ciclismo, remo,
corrida, natação). Em cima está o ecrã da sessão em ponto pequeno, numa
grelha de 24 × 16; o tempo total e os botões ficam sempre em cima.

| Desporto | Painéis |
|---|---|
| Ciclismo | caixas de métricas, zonas de potência e FC, plano do treino, classificação, voltas, tempo em cada zona, perfil dos próximos 2 km, rota completa |
| Remo | quadrados de métricas, estado e plano, voltas, classificação, gráfico ao vivo (potência e voga), tempo em cada zona de FC |
| Corrida, Natação | quadrados de métricas, estado e plano, voltas, gráfico ao vivo (FC e velocidade), tempo em cada zona de FC |

- **Arrasta** um painel para o mudar de sítio; o **canto de baixo, à
  direita**, muda o tamanho. Um painel não pode pisar outro.
- Os painéis que não estão no ecrã ficam por baixo: **arrasta** um para o
  sítio que queres, ou **clica** nele (fica no primeiro lugar livre; com o
  ecrã cheio, fica com a parte de baixo do maior painel).
- Teclado: **,** e **.** escolhem o painel, as **setas** movem-no,
  **Shift+setas** mudam o tamanho, **Del** tira-o do ecrã, **Enter** põe o
  primeiro dos que estão fora.
- **Guardar** grava; **Cancelar** volta ao gravado; **Repor a de origem**.

No remo sem jogo não há classificação: as voltas ocupam também o lugar dela
(se estiver logo por baixo). No ciclismo, a placa das subidas, a fuga e os
avisos ficam sempre ao centro.

### Calendário

O calendário **está no ecrã inicial**, por baixo dos cartões (já não há um
menu à parte). Mostra o mês, de segunda a domingo, com as sessões feitas e
os treinos planeados de cada dia.

Teclas: ↓ a partir dos cartões entra no calendário; ←/→ dia, ↑/↓ semana,
**PgUp/PgDn** mês, **T** hoje, **D** (ou o botão por cima do calendário) abre o **seletor de
datas** para saltares para qualquer mês ou dia, **Enter** abre o dia; ↑ na primeira semana
volta aos cartões. Com o rato, as setas ‹ › do título mudam de mês e um clique num dia abre-o.

**Ao abrir um dia** (uma janela) vês o que fizeste, com o feedback, e o que estava
planeado. Em baixo, a **nota do dia** (o texto aparece na própria janela) e os botões:

- **Nota do dia** (ou **N**): um texto livre (como te sentiste, o tempo, a viagem…);
- **Diário de saúde**: vai para a Saúde, nesse dia (sono, HRV, peso…);
- O terceiro botão **depende do dia**:
  - **Hoje ou um dia futuro → «+ Planear treino»**: 1.º o **desporto**, 2.º **de onde vem o
    treino**: *importar um treino da lista* (com pesquisa), *importar um treino do computador*
    (.zwo, .fit, .mrc, .erg… — pergunta se fica na lista) ou *criar um treino no construtor*
    (fica na lista e já planeado nesse dia).
  - **Um dia que já passou → «Carregar treino»**: **não se planeia** um dia passado (nem o
    seletor de datas do botão Planear deixa escolhê-lo); vês as sessões feitas, o diário e, se
    o treino foi feito **noutro sítio**, carregas o ficheiro: *carregar um ficheiro de treino
    (.fit, .tcx)* (o Upload manual), *sincronizar a HRV* (HRV4Training), *sincronizar dados de
    saúde (.csv)* ou *sincronizar o GarminDB* — abrem o menu Backups e Sincronização no
    separador certo.

A ficha de qualquer treino (ciclismo, remo, corrida, natação e ginásio) tem também o botão
**Planear**: escolhes o dia no seletor de datas (só de hoje para a frente) e o treino entra no
calendário (sem duplicar).

Enter num treino planeado abre o resumo, para começares; **Del** tira-o do
plano. Um treino planeado fica **✓ feito** quando nesse dia há uma sessão
desse treino.

### Métricas de sessão e métricas de evolução

A Perennia separa dois tipos de métricas:

- **Métricas de sessão** — as que vês **durante** um treino (potência, FC,
  ritmo, cadência…). Escolhem-se em **Definições → Desportos → Métricas de
  sessão disponíveis**.
- **Métricas de evolução** — as que mostram **como estás a mudar** ao
  longo das semanas. Estão em **Estatísticas gerais → Métricas de
  evolução** (e em Corrida → Estatísticas → Métricas de evolução da
  corrida), em três separadores:

**Forma e fadiga** — o fitness (CTL), a fadiga (ATL), a forma (TSB) e o
ramp de 7 dias de hoje, todos os desportos juntos, e o gráfico.

**Corrida** (precisa de corridas com FC):

- **Fator de eficiência (EF)**: velocidade normalizada (m/min) ÷ FC média.
  Mais alto é melhor: corres mais depressa com o mesmo coração.
- **Desacoplamento ritmo:FC**: quanto a EF da 2.ª metade cai face à 1.ª,
  na última corrida longa. Abaixo de 5 % = base aeróbia sólida.
- **Durabilidade**: quanto a EF cai no último quarto dos treinos de 75 min
  ou mais.
- **Avisos de progressão da carga**: uma corrida mais de 10 % mais longa do
  que a mais longa dos 30 dias anteriores; o volume semanal a subir mais de
  10 % face à semana anterior.
- **Previsões de prova** (5 km, 10 km, meia, maratona) pela fórmula de
  **Riegel** a partir da melhor corrida (≥ 3 km) dos últimos 90 dias, e a
  maratona também pela fórmula de **Tanda**, que conta com o volume semanal
  das últimas 8 semanas (Riegel costuma ser otimista na maratona).
- **Zonas de ritmo** por três métodos: **80/20** (Fitzgerald), **Friel**
  (a partir do teu ritmo de limiar) e **Daniels** (a partir do VDOT da
  melhor corrida recente).

**Prontidão** — a HRV (média de 7 dias face ao normal de 60 dias, ± 0,5
desvio, como o HRV4Training), a FC em repouso (5 bpm acima da linha de base
é um sinal) e o sono (1 h abaixo do costume é um sinal): sem sinais,
**Pronto**; um, **Atenção**; dois ou mais, **Descansa**.

### Carga e prontidão

Em **Estatísticas gerais → Carga e prontidão**, todos os desportos juntos,
como no intervals.icu. Há três gráficos:

1. **Fitness e fadiga**, com a carga de cada dia em barras.
2. **Forma** (fitness − fadiga), com as faixas: fresco, neutro, ótimo e
   risco.
3. **Prontidão** dos teus check-ins (os pontos de recuperação do
   HRV4Training, na Saúde), com o **ramp**: quanto o fitness subiu numa
   semana.

Em cima ficam os números de hoje. ←/→ muda o período: 30, 60, 90, 180 ou
365 dias.

### Botões com ícone

**Todo o botão** — nos menus, nas janelas e nos diálogos — leva um **ícone ao lado da etiqueta**,
e **o mesmo ícone para a mesma ação**: **+** para acrescentar (o «+» da etiqueta é desenhado
pelo ícone), disquete para Guardar, caixote para Apagar / Remover / Terminar sem guardar, **×**
para Cancelar / Fechar, lápis para Editar, calendário para Planear, um ícone próprio para
Exportar e outro para Importar, ▶ para Começar / Retomar, ⏸ para Pausa, ■ para Terminar, ✓ para
Sim / OK / Aplicar e ← para Voltar. (Os ícones vêm de `perennia/assets/icons`, gerados por
`tools/make_icons.py`, e a regra de qual vai com cada etiqueta está em `perennia/gfx/icons.py`.)

### Os menus de cada desporto

Por baixo do título, o menu de cada desporto diz sempre **o nome do atleta, a FTP e a LTHR**
(`Daniel · FTP 250 W · LTHR 165 bpm`); o **Ginásio** não mostra nada.

Ciclismo, Remo, Corrida, Natação e Ginásio têm o mesmo menu, com quatro
separadores em cima: **Treinar**, **Lista de treinos**, **Histórico** e
**Estatísticas**. (O separador «Construtor de treinos» deixou de existir: o
construtor abre-se com **+ Novo treino**, em baixo na lista, e com **Editar**
na ficha de um treino.) O separador **Treinar** começa
sempre pela mesma ordem: **Sessão de treino** · **Desafios**
(a natação: **Desafios** · **Testes**):

- **Sessão de treino**: no ciclismo, no remo e na corrida abre **uma
  janela só**, grande, com os modos — **Livre**, **Carregar treino**,
  **Do computador**, **Challenge** e **Testes** — e depois a preparação
  (aparelhos, rota `.gpx` — não no remo —, opções e auto lap); na corrida
  com rota, a sessão diz a inclinação da estrada a pôr na passadeira. No
  ginásio, a mesma janela mostra as modalidades, o Challenge e os Testes.
  A natação não tem sessão de treino.
- **Challenge** e **Testes** já não estão na lista do separador Treinar:
  estão nesta janela (a natação, que não tem sessão, fica só com os
  **Desafios** e os **Testes**, sem Challenge).
- **Challenge**: ciclismo — fuga, desafio adaptativo e os jogos; remo — a
  Regata e os jogos; corrida — 5 km e 10 km contra o relógio, 1 hora o mais
  longe possível, escada de ritmo; natação — 400 m e 1500 m contra o relógio,
  30 min o mais longe possível, pirâmide; ginásio — treino surpresa de cada
  modalidade, EMOM 20 min, Tabata × 3 e pirâmides de passadeira e de remo.
  Cada prova da corrida e da natação guarda a tua tabela de melhores.
- **Desafios**: objetivos acumulados do desporto (ver «Desafios com
  objetivo à tua escolha»). Tab e Shift+Tab mudam de separador; o rato
também. Antes de cada treino aparece um ecrã de arranque, com a volta
automática e, na natação, o comprimento da piscina; na corrida, a velocidade
inicial.

### Construtor de treinos (arrastar blocos)

O construtor desenha o treino como um gráfico: cada bloco é uma barra, a
largura é a duração e a altura é o esforço. É **igual no ciclismo, no remo,
na corrida e na natação** (o ginásio tem o seu): a **Lista de treinos** mostra
os treinos da mesma maneira (duração, definição e tipo, descrição) e tem
**+ Novo treino** em baixo, à direita (Del apaga o escolhido). Enter num treino abre a
**ficha**, com letra maior e três ações: **Editar** (abre o construtor),
**Exportar** e **Configurar sessão de treino**. Os objetivos que a ficha mostra
**são os do próprio treino** — mudam-se no construtor, ao editar o treino (já não há
«Editar objetivos» nem objetivos «misturados»).

- **Em cima**, o **Tipo de treino** (uma lista: recuperação, resistência
  aeróbia, tempo, limiar, VO2máx, anaeróbio, trabalho, aquecimento de prova,
  prova, teste, técnica, força, mobilidade — ←/→ ou Enter; «Automático» sugere-o
  pelo esforço dos blocos), por baixo o **Nome do treino** e o **Objetivo do
  treino** (os três começam no mesmo sítio, à esquerda). O tipo também **etiqueta
  o .fit** (ver «Etiquetas e tipo de sessão»). No subtítulo, o que o treino
  **acrescentaria ao índice de longevidade** (muda ao mexer nos blocos). O objetivo — do
  treino e de cada bloco — escreve-se **numa janela** (Enter na linha, ou
  começa a escrever): Enter guarda, Esc cancela. Por baixo, a paleta e o
  gráfico; **por baixo do gráfico**, o bloco escolhido, com a descrição de
  cada opção à frente dela.
- **No meio de cada bloco**, em letra grande: a zona, o valor na vista
  escolhida (W, bpm, RPE, ritmo ou nível; numa **rampa, a média**), a
  duração e a **cadência alvo**. Num bloco estreito fica só o que cabe; num
  bloco baixo, por cima dele.

- **O bloco escolhido**, por baixo do gráfico, tem o título **«Bloco X de
  N»** e por baixo o **Tipo** (aquecimento, trabalho, descanso, retorno à
  calma). A lista fica sempre no mesmo sítio, numa coluna, seja qual for o
  bloco. Para apagar o bloco carrega em **Del** (está no rodapé; já não há
  a linha «Apagar bloco»), que pergunta numa janela; **Guardar** mostra
  «Treino guardado».
- **Os limites do teu aparelho** (Definições → Desportos → Sessões Não ERG)
  valem no construtor: o nível do rolo não passa do número de níveis, a
  resistência do remo do número de resistências, e a velocidade e a
  inclinação da passadeira dos máximos que puseste.
- **ERG ou Manual.** «+ Novo treino» pergunta primeiro o
  tipo, no ciclismo, no remo e na corrida (a natação é sempre manual):
  - **ERG** — o aparelho segue o treino sozinho (o rolo põe os watts, a
    máquina de remo muda a resistência). Precisa de um aparelho ligado que
    aceite comandos. No ciclismo é por **zonas de potência**.
  - **Manual** — a sessão mostra o que o treino pede e és tu que o pões no
    aparelho, ou o segues pela FC/RPE. No ciclismo: **FC**, **RPE** ou
    **Níveis do rolo** (primeiro defines em **Definições → Desportos →
    Ciclismo → Sessões Não ERG** quantos níveis tem o teu rolo). Na corrida: o
    ritmo, e por bloco a **velocidade** e a **inclinação** da passadeira. No
    remo: potência, ritmo, FC ou RPE, com a **resistência** e a **voga**.
  As listas de treinos mostram a definição e o tipo («Potência · ERG»).
- **A vista** muda com Tab, entre as do tipo do treino. O treino é guardado
  em % do limiar, por isso trocar de vista não o altera; só muda a forma de o
  ler. Os números (W, bpm, RPE, min/km, min/100 m, nível) saem das tuas
  Definições. A paleta, em cima, tem a cor, o nome e o intervalo de cada zona
  na vista escolhida.
- **Cada bloco** tem a **cadência alvo** (ciclismo) e o **alvo**: exato ou
  com margem (± 1 a 15 %, ←/→).
- **Com o rato:**
  - arrasta um bloco da paleta (Z1–Z6, Descanso, Rampa e, no fim, **Free
    ride** — sem alvo; no ciclismo o ERG fica desligado nesse bloco) para o
    gráfico; uma linha mostra onde vai entrar;
  - um clique na paleta põe o bloco a seguir ao selecionado;
  - arrastar a aresta direita muda a duração;
  - arrastar a aresta de cima muda a intensidade (numa rampa, cada lado é
    arrastado à parte);
  - arrastar o meio muda o bloco de lugar.
- **Com o teclado:** ←/→ escolhem o bloco, +/− mudam a duração, D duplica,
  Del apaga e Ctrl+S (ou o botão **Guardar**, em baixo à direita) guarda. Se
  voltares atrás com alterações por guardar, aparece **Sair sem gravar ·
  Cancelar · Guardar**.
- Por baixo do título aparecem a duração, a carga (TSS) e o IF estimados; a
  barra fina por baixo do gráfico é o tempo em cada zona, com as cores dos
  blocos. As mesmas cores identificam as zonas em todos os gráficos.

No ciclismo, o editor antigo, passo a passo, continua no separador do
construtor (tecla P), com a exportação para `.zwo`/`.mrc`/`.erg` (tecla E).

### Remo: mais métricas

O ecrã da sessão de remo tem agora **duas páginas de 12 quadrados**; a tecla
**V** muda de página. Há 34 métricas por onde escolher:

- ritmo atual, médio e melhor, e os últimos 500 m;
- voga e voga média;
- potência, média, máxima, % da FTP e W/kg;
- energia por remada e metros por remada;
- FC, FC média, FC máxima e zona;
- kcal e kcal/h, e carga (TSS);
- volta atual: tempo, distância, ritmo, e o ritmo da volta anterior;
- no treino estruturado, o alvo do passo e a diferença para ele;
- projeção dos 2 km e tempo final previsto;
- **velocidade**, **velocidade média** e **máxima** (km/h, ou mph nas unidades imperiais) e o
  **total de remadas** (o ritmo /500 m e o ritmo médio /500 m já existiam). A velocidade e as
  remadas totais também entram no resumo, no histórico e na análise da sessão.

Escolhe-as em **Remo → Treinar → Campos do ecrã de remo**, uma página por
separador.

### Corrida e natação

Ainda não há sensores de passadeira nem de piscina: os dados entram à mão.
O relógio só começa quando carregas em **Espaço**.

- **Corrida livre (passadeira):** ao meio do ecrã há dois cartões, **Velocidade** e **Inclinação**,
  cada um com os seus − e +. A velocidade muda de **0,1 em 0,1 km/h** (teclas **+** e **−**; com
  Shift de 0,5 em 0,5) e a inclinação de **0,5 em 0,5 %** (teclas **↑** e **↓**; é o «passo da
  inclinação» de Definições → Desportos → Corrida → Sessões Não ERG, e nunca passa da inclinação
  máxima). **Tudo o que escolheres fica registado ao segundo**: na análise do treino (Estatísticas →
  a sessão → Análise) aparece a linha **Inclinação (%)** junto à velocidade e à FC, e o `.fit` leva
  a inclinação (campo *grade*) em cada registo. Num treino por blocos, a passadeira segue o treino
  e os cartões não aparecem. Com **T** escreves a distância total que a passadeira mostra, e a
  aplicação acerta a distância por ela.
- **Sem contador no topo** (corrida e remo): o tempo total da sessão e o tempo da volta são
  **métricas** como as outras — **Tempo total** e **Tempo da volta** — e escolhem-se em
  *Escolher as métricas do ecrã*. O ecrã também já não repete o desporto por baixo do título
  nem a meio do ecrã, e o painel das **voltas** (à direita) tem letra maior.
- **Natação:** + conta um comprimento de piscina, − desfaz o último.
- **As duas:** L marca uma volta e P pausa. Esc pergunta se queres
  terminar, com a opção de terminar sem guardar.

Cada sessão grava um `.fit` (corrida em passadeira ou natação em piscina),
fica no histórico e entra nas estatísticas e na carga. Há treinos já feitos
(corrida fácil, intervalos 6 × 800 m, limiar, rodagem longa; na natação,
técnica e séries de CSS) e os testes de natação de 400 m, 200 m, 100 m e
30 minutos ficam em Saúde → Testes de aptidão e podes fazer os teus no construtor.

### Ginásio e as modalidades

O antigo menu **Força** passou a ser **Ginásio**, com as modalidades:

- Força
- Pliométricos
- Animal Flow
- Cardio
- HIIT
- Calisténicos
- Argolas de ginástica
- Elásticos
- Kettlebell
- Sandbag
- Mobilidade, Tendões e Isométrico
- Conditioning (voltas: passadeira, remo, bicicleta, exercícios)

(A modalidade **Longevidade** deixou de existir: o índice tem o seu menu. Os teus treinos e
sessões dessa modalidade passam sozinhos para a Força e o treino de origem passou a chamar-se
«Força e equilíbrio». O «Novo treino de ginásio» já não tem a Longevidade.)

Cada modalidade tem:

- **Treino livre.** Primeiro montas o plano (exercícios, séries,
  repetições, carga, descanso). Só depois carregas em **▶ Começar o
  treino**, e o tempo só conta a partir da primeira série. No fim do plano
  há **Guardar como treino da modalidade**, para o repetires mais tarde.
- **Treino surpresa.** A aplicação monta um treino com os exercícios da
  modalidade. Se já preencheste o inventário de artigos, usa só o
  equipamento que tens. Outro sorteio dá outro treino.
- **Os teus treinos** e o **histórico** da modalidade.

**«Sessão de treino» no Ginásio é uma janela só** (não há páginas): escolhes a **modalidade** e
a janela passa às opções dessa modalidade — **Treino livre**, **Treino surpresa**, **Carregar
treino** (a lista dessa modalidade), **Treino livre por blocos**, **Do computador**,
**Challenge** e **Testes**. Esc volta atrás (da lista ou das opções para as modalidades, e daí
fecha). **Do computador** lê um `.csv`, `.json`, `.txt` ou `.fit` (por exemplo, um treino de
força criado no TrainingPeaks) e pergunta se fica na lista; a **Lista de treinos** tem o mesmo
«Do computador». Num treino, **Configurar sessão de treino** abre uma janela só com os
**aparelhos** (a banda de FC) e o **auto lap**, que aparece **bloqueado** porque o ginásio faz
auto lap a cada bloco do treino.

**A sessão de força** tem os mesmos botões das outras, **em cima, à direita**:
**Lap**, **+ Série**, **Saltar**, **Pausa** e o **Terminar a vermelho** (como no ciclismo; em janelas
estreitas descem para a barra de baixo), o mesmo aviso **PAUSA** e o mesmo diálogo de terminar (Esc
pausa, F10 pergunta; Sim · Não · Terminar sem guardar) e as etiquetas do `.fit`. **Já não há
cronómetro no topo** nem campos de **RPE**: a sessão não os pede (o RPE da sessão inteira continua
no feedback do fim).

- **Começa sozinha**, como as outras sessões: passada a contagem de **15 s** (Definições) arranca
  logo o 1.º exercício — **já não há «Começar série 1»**. O botão é só o **Lap** (também Espaço e
  Enter): fecha a série (ou o exercício) e passa ao descanso; do descanso, passa à série seguinte.
- **O treino está numa lista, num só ecrã**: uma linha por exercício com o **alvo**, as
  **repetições e a carga à frente** (colunas «Repetições» e «Carga»: o que o plano pede, ou o que
  fizeste) e as séries feitas (`2/4`); **seguido do seu descanso** (assim o treino está todo
  descrito e é só segui-lo). ▶ é o exercício (ou o descanso, com a contagem) em curso, ✓ os feitos,
  – os saltados. **O descanso é a única linha por baixo de cada exercício** (já não há linhas à parte
  para as repetições, a carga e o RPE) e leva o **tempo na coluna das repetições** (`1:30`; no que
  está a decorrer conta para trás e passa a `+0:05` a vermelho se ultrapassares).
  As **repetições** (ou os segundos) do exercício em curso mudam-se **na própria linha dele**: ←/→
  ajustam, escrever um número substitui; a **carga** muda com **[** e **]**. **Enter num exercício**
  vai para ele e começa a série (a meio de uma série avisa).
- **Séries por tempo (a prancha de 40 s)**: o tempo da série **conta para trás**, como o descanso, com
  os mesmos bips nos últimos segundos; quando chega a zero a série **termina sozinha** e passa ao
  descanso (e daí ao exercício seguinte). O botão **Lap** termina-a antes, se quiseres.
- **A contagem decrescente** (da série por tempo e do descanso) aparece na métrica **Série /
  descanso**. Se essa métrica **não estiver no ecrã** (Definições → Desportos → Ginásio → Disposição),
  abre-se um **aviso ao centro** com a descrição — **DESCANSO** (e o exercício que vem a seguir) ou o
  nome do exercício e «Série 2 de 4» — e o número grande. Some-se quando pausas ou terminas.
- **Saltar** salta o exercício, mesmo **a meio de uma série** (a série não fica gravada); **N** salta o
  **bloco** inteiro (um superset, um circuito). No descanso, passa ao exercício seguinte.
- **Treino concluído**: quando a **última série acaba**, o tempo **pára de imediato** e abre-se
  sozinho o diálogo de terminar (como se tivesses carregado em «Terminar»). O mesmo nos treinos
  **por blocos** de ciclismo, corrida e remo: ao acabar o último bloco, o tempo pára e abre-se a
  janela de guardar ou não, com as possibilidades de sempre (Sim · Não · Terminar sem guardar).
  Se escolheres «Não», continuas a pedalar/correr/remar ou a fazer séries à vontade.
- **O botão «Começar treino»** (nos editores de treino livre, de treino surpresa «Ajustar antes de
  começar» e de plano de voltas do Conditioning) está **em baixo, à direita**; já não é uma linha do
  menu.

**Treino livre (Ginásio)** — «quero começar já com estes exercícios». Em **Sessão de treino →
modalidade → Treino livre** só **escolhes os exercícios** (**+ Adicionar exercício**; Del tira;
←/→ muda a ordem): **não há séries, repetições, carga nem RPE** marcados de antemão. Depois
**Começar treino** (também **Guardar como treino da modalidade**, que aí já leva o habitual 3 × 10).
Na sessão és tu que marcas as voltas: fazes o exercício, carregas **Lap** (Espaço ou outro botão):
o exercício acaba (**guarda-se só o tempo que levou**), começa o **descanso** (a contar para cima) e
**abre logo uma janela** — «Quantas repetições?» (e a carga, se quiseres). Escreves o número, **Enter**
fecha a janela e o descanso continua; outro **Lap** passa ao exercício seguinte. Os botões Pausa,
**+ Série** (repetir o exercício), Saltar e Terminar mantêm-se; o treino livre **não termina sozinho**.
**Mais tarde** — na análise da sessão (separador *Análise do treino* → **Editar séries**) — podes
acrescentar ou corrigir as repetições, a carga e o RPE que ficaram em falta: **só nas sessões de
treino livre**; as séries dos treinos planeados não se editam depois.

No **Conditioning**, o treino livre também começa pelo plano: escolhes as
voltas (força, passadeira, remo, cardio, descanso), por tempo ou à vontade, e só
depois arrancas. As voltas com tempo passam à seguinte sozinhas; as outras
passam com L ou com **▶ Volta do plano**.

**Para acrescentar uma modalidade nova**, basta um bloco
`register(Modality(...), [exercícios])` no ficheiro `perennia/core/gym.py`.
Aparece sozinha no menu, com surpresa, treinos, histórico e inventário de
exercícios.

### Construtor de treinos de força (por blocos)

No **Ginásio**, cada modalidade (Força e as outras, menos o Conditioning)
tem **+ Criar treino (construtor por blocos)**. A tecla **E** num treino
abre-o aqui, e no resumo do treino há **Editar no construtor por blocos**.
O construtor segue o «Strength Workout Builder» do TrainingPeaks.

**O cartão do treino**, em cima:

- o nome (clica e escreve);
- **Início** (hora de início);
- **Planear** (um dia dos próximos 14, que vai para o calendário ao
  guardar);
- **Guardar**, que mostra «Guardado ✓»;
- **▶ Começar**, que grava e começa a sessão.

**À esquerda, o resumo do treino** escreve-se à medida que prescreves:

- os blocos (A · Exercício único, B · Superset…);
- cada exercício com o rótulo (A, B1, B2…) e a prescrição. Por exemplo,
  «5/5/3 reps @ 100/105/110 kg · 120 s» ou «3 × 8 @ 60 kg»;
- as séries, a duração e o volume previstos;
- em baixo, as **Instruções do treino**.

**Ao centro, os blocos.** Cada bloco é um cartão com:

- a pega **⋮⋮** à esquerda, para arrastar;
- o **⋮** em cima à direita, com estas opções:
  - adicionar um exercício ao bloco;
  - converter em superset, circuito, aquecimento, retorno à calma ou
    exercício único;
  - mover para cima ou para baixo, duplicar ou remover o bloco.

Dentro do bloco, cada exercício tem:

- o rótulo, o nome, **Ver histórico** e o seu próprio **⋮**:
  - adicionar um parâmetro;
  - pré-visualizar o exercício;
  - escrever as notas do treinador;
  - desligar do bloco;
  - substituir ou remover o exercício;
- uma tabela com uma coluna por **parâmetro** (o **▾** de cada coluna
  muda-o, copia a série 1 para as outras ou tira-o) e uma linha por
  **série**. O «–» cinzento é uma célula por preencher; **× tira a série** e
  **+ Série** junta outra igual à de cima.

**Os parâmetros** são:

- repetições, carga (kg), **% da 1RM**, **RPE**, **RIR**, tempo,
  distância e descanso;
- RPE e RIR dizem o mesmo (RPE 8 ≈ 2 repetições em reserva), por isso só
  aparece um de cada vez; ao trocar de um para o outro, o valor é
  convertido;
- com **% da 1RM**, a carga sai da tua 1RM estimada (das últimas sessões
  desse exercício).

**Os tipos de bloco** são estes:

- **Exercício único:** as séries uma a seguir à outra.
- **Superset:** as séries alternam entre os exercícios (B1, B2, B1, B2…).
  O descanso do bloco vem no fim de cada volta. Na sessão podes mudar a
  ordem.
- **Circuito:** dá-se a volta a todos os exercícios, tantas vezes quantas
  as **voltas** (escreves o número na linha do bloco). O circuito faz-se
  inteiro.
- **Aquecimento** e **Retorno à calma:** funcionam como um superset, no
  início ou no fim.

**Arrastar com a pega:**

- para cima ou para baixo muda a ordem (aparece uma linha onde vai
  ficar);
- largar no meio de outro bloco **junta-os num superset** (o bloco fica
  contornado).

**Exercícios novos:** em **+ Adicionar bloco**, o inventário de exercícios
tem **+ Novo exercício**: nome, grupo muscular, medida (repetições ou
tempo), material e instruções. As instruções aparecem em **Pré-visualizar
o exercício**.

**Teclado:**

- as setas mudam a seleção;
- escrever números preenche a célula (escrever substitui o que lá está);
- **Backspace** apaga;
- **Enter** abre o que está escolhido, ou desce para a série seguinte;
- **M** abre o ⋮;
- **Alt+↑/↓** muda o bloco de sítio;
- **Ctrl+S** grava (ou o botão **Guardar**, em baixo à direita);
- **Esc** com alterações por guardar pergunta **Sair sem gravar · Cancelar ·
  Guardar**;
- a roda do rato desloca a lista.

**A sessão segue a estrutura:**

- a ordem das séries, alternada nos supersets e por voltas nos circuitos;
- o alvo de cada série (por exemplo, pirâmides com cargas diferentes);
- o descanso de cada série ou do bloco;
- o rótulo (B1 · Supino) no título.

O **Treino livre por blocos** monta-se no construtor e começa-se logo;
guardá-lo é opcional. O treino livre e o editor simples (lista) de antes
continuam lá.

### Análise pós-treino (força)

Abre-se ao tocar numa sessão no **Histórico** do Ginásio ou da modalidade,
na sessão de força no **Calendário**, ou na linha **Análise pós-treino** do
resumo do fim da sessão.

- **Em cima:** cumprimento (feito ÷ prescrito, a cores), volume feito e
  prescrito, séries, repetições, RPE médio, tempo em série e FC média.
- **À esquerda, um exercício por linha:** séries, repetições, carga máxima,
  volume, **1RM estimada** (com a diferença para a vez anterior) e o
  cumprimento:
  - verde: entre 80 e 120 % do prescrito;
  - amarelo: um pouco fora;
  - vermelho: muito fora.
- **À direita, o exercício escolhido:** cada série com o prescrito ao lado
  do feito (a verde se cumpriu, a amarelo se ficou aquém), o RPE, quanto
  durou e a FC, e um gráfico da carga prescrita e feita por série.

Teclas: ↑↓ escolhem o exercício, **Enter** abre o histórico dele, **F** o
feedback e **S** a lista das séries.

### Perfil por desporto (separador «Perfil»)

Cada desporto tem agora um separador **Perfil** (entre Histórico e Estatísticas): como te
posicionas **nesse desporto**. As capacidades para a vida (aeróbia, força, VO2máx, mobilidade,
estabilidade…) **continuam no menu Longevidade**; a última linha do Perfil leva-te lá.

**Ciclismo — que tipo de ciclista és.** A Perennia vai buscar os teus melhores esforços dos
últimos 180 dias em **5 s** (sprint), **1 min** (anaeróbio), **5 min** (VO2máx) e ao **limiar**
(95 % dos melhores 20 min, ou a FTP do perfil se for maior), divide pelo teu peso e põe cada
um numa escala de **0 a 100** entre «sem treino» e «classe mundial» (uma aproximação da tabela
de perfil de potência de Coggan; há a tabela de homens e a de mulheres). O ponto forte dá o
tipo:

| Tipo | Quando |
|---|---|
| **Sprinter** | os 5 s destacam-se |
| **Puncheur** | o ponto forte são os esforços de 1 a 5 minutos |
| **Trepador** | o ponto forte é o limiar e pesas até 68 kg |
| **Rolador / contrarrelogista** | o ponto forte é o limiar e pesas mais |
| **Completo** | a melhor e a pior durações diferem menos de 8 pontos |

O ecrã mostra os W/kg, os W, a data e a sessão de cada duração, o ponto mais fraco e **o que
treinar** para o subir. Uma duração sem esforço máximo aparece «por medir» (precisas de medidor
de potência); com menos de duas durações curtas medidas, o tipo fica «por definir».

**Ginásio — o teu perfil de força.** Oito capacidades, cada uma de 0 a 100 (100 = «bom nível»,
que defines nas opções):

| Capacidade | O que mede | O que conta do treino |
|---|---|---|
| **Força máxima** | 1RM estimada a dividir pelo peso: agachamento (1,5×), peso morto (2×), supino (1,25×), press (0,75×), remada (1×) | séries com carga por semana |
| **Força relativa** | máximo de elevações (12), flexões (40), fundos (15) | séries com o peso do corpo |
| **Força de mãos** | suspensão na barra (90 s), farmer's carry (o teu peso nas duas mãos) | séries de suspensões, transportes, gripper, pinça, punhos |
| **Tendões** | (sem teste) | séries das modalidades Tendões e Isométrico |
| **Explosividade** | (sem teste aqui; os de salto estão na Longevidade) | séries de pliometria, swings, cleans e snatches |
| **Mobilidade** | (sem teste) | minutos de mobilidade por semana |
| **Tronco e estabilidade** | prancha (120 s) | séries de tronco |
| **Condicionamento** | (sem teste) | minutos de HIIT, cardio e circuitos no ginásio |

Onde há medição, a nota é 60 % o que mediste e 40 % o que treinas nas últimas 8 semanas; onde
não há, é só o treino. **Com sessões registadas, uma capacidade que não treinas vale 0** (é uma
deficiência); sem sessões nenhumas, aparece «sem dados». O ecrã diz **onde tens mais
deficiências** (abaixo de 50), avisa de **desequilíbrios** (puxas pouco face ao que empurras;
as pernas levam pouco trabalho) e, para cada deficiência, o que fazer — com o **plano de X
semanas** que a trata: Enter abre o plano.

**Remo, corrida e natação — velocidade contra resistência.** Compara a velocidade média da tua
melhor sessão curta (< 20 min) com a da melhor longa: se perdes pouco (≥ 92 %), o teu perfil é
de resistência; se perdes muito (≤ 82 %), é de velocidade. São sessões inteiras, não esforços
máximos: é uma leitura aproximada.

Todos os níveis de referência, as janelas e os limiares estão em Definições → Avançado →
**Perfil por desporto**.

### Planos de treino de X semanas (Ginásio)

**Ginásio → Lista de treinos → «Planos de X semanas»** (a primeira linha). Um plano junta
treinos específicos num calendário de várias semanas; a Perennia traz **31 planos** e
deixa-te importar os teus.

**Começar um plano.** Enter num plano abre a ficha: a descrição, a duração, o **material** (e o
que não tens no Inventário), os **exercícios novos** que seriam criados, as semanas e cada
sessão com as séries e as cargas. **«Começar este plano»** pergunta:

- **Início** (calendário) e os **dias da semana** (lista; «Outros dias…» deixa escolher
  exatamente os que o plano pede);
- nos planos de **progressão linear** (StrongLifts, Starting Strength, GZCLP, Madcow), a
  **carga inicial** de cada exercício — sugerida pela percentagem que o plano indica da tua 1RM
  estimada, ou 20 kg (a barra) se ainda não houver histórico.

Ao confirmar, a Perennia **cria os exercícios que faltam**, cria o treino de cada sessão (com as
séries, as repetições e as cargas daquela semana) e **põe-os todos no calendário**. Daí para a
frente é só **fazer a sessão do dia**: abre-se pelo Calendário, pela linha **«Plano em curso:
próxima sessão»** no separador Treinar do ginásio, ou pela ficha do plano em curso. Os treinos
de um plano não enchem a Lista de treinos.

**O plano em curso** (Planos de X semanas → Em curso): o progresso, todas as sessões por semana
(✓ feita, ▶ hoje, ! em atraso) e os botões:

- **Fazer a próxima sessão**;
- **Recalcular cargas** — novas cargas para o que falta (falhaste, estiveste parado, ou a
  progressão ficou curta); **«Baixar tudo 10 %»** faz a descarga clássica. Só as sessões por
  fazer são refeitas;
- **Adiar o que falta (7 dias)** — empurra as sessões por fazer, também no calendário;
- **Terminar plano** — as sessões por fazer saem do calendário; o que fizeste fica no histórico.

As cargas em **% da 1RM** (5/3/1, Texas Method, Smolov Jr…) calculam-se no momento de cada
sessão a partir da tua 1RM estimada; as de progressão linear ficam fixadas quando começas (e
quando recalculas). Uma sessão conta como feita quando a terminas, em qualquer dia.

**Os planos que vêm com a Perennia:**

| Categoria | Plano | Semanas | Dias/sem. | Nível | Origem |
|---|---|---|---|---|---|
| Força | **5/3/1 de Wendler (ciclo de 4 dias)** | 4 | 4 | Intermédio | 5/3/1 (Jim Wendler) |
| Força | **Força de base (corpo inteiro)** | 8 | 3 | Iniciante | plano de base da Perennia |
| Força | **Madcow 5×5** | 9 | 3 | Intermédio | Madcow 5×5 (a partir do 5×5 de Bill Starr) |
| Força | **Rotina russa de agachamento (6 semanas)** | 6 | 3 | Intermédio | Russian Squat Routine |
| Força | **Smolov Jr (supino, 3 semanas)** | 3 | 4 | Intermédio | Smolov Jr |
| Força | **Starting Strength (progressão linear)** | 12 | 3 | Iniciante | Método Starting Strength (Rippetoe) |
| Força | **StrongLifts 5×5** | 12 | 3 | Iniciante | Método StrongLifts 5×5 (Mehdi) |
| Força | **Texas Method (6 semanas)** | 6 | 3 | Intermédio | Texas Method (Rippetoe / Pendlay) |
| Powerlifting | **GZCLP (progressão linear)** | 12 | 4 | Iniciante | GZCLP (Cody Lefever) |
| Powerlifting | **Korte 3×3** | 8 | 3 | Intermédio | Korte 3×3 (Stephan Korte) |
| Powerlifting | **Powerlifting linear (iniciação à competição)** | 6 | 3 | Intermédio | plano de base da Perennia |
| Hipertrofia | **5/3/1 Boring But Big** | 4 | 4 | Intermédio | 5/3/1 Boring But Big (Jim Wendler) |
| Hipertrofia | **German Volume Training (10 × 10)** | 6 | 3 | Intermédio | German Volume Training |
| Hipertrofia | **Push / Pull / Legs (6 dias)** | 8 | 6 | Intermédio | Divisão Push/Pull/Legs |
| Hipertrofia | **Upper / Lower (4 dias)** | 8 | 4 | Intermédio | Divisão Upper/Lower |
| Strongman | **Força com sandbag** | 6 | 3 | Intermédio | plano de base da Perennia |
| Strongman | **Transportes com carga** | 6 | 3 | Intermédio | plano de base da Perennia |
| Força de mãos | **Bloco de força de mãos** | 8 | 3 | Intermédio | plano de base da Perennia |
| Força de mãos | **Força de mãos com pouco material** | 4 | 2 | Iniciante | plano de base da Perennia |
| Longevidade | **Bases do decatlo do centenário** | 12 | 4 | Intermédio | plano de base da Perennia |
| Longevidade | **Big 3 de McGill + força** | 6 | 3 | Iniciante | Big 3 (Stuart McGill) |
| Longevidade | **Easy Strength** | 8 | 5 | Iniciante | Easy Strength (Dan John / Pavel) |
| Longevidade | **Greasing the Groove** | 4 | 7 | Intermédio | Greasing the Groove (Pavel Tsatsouline) |
| Longevidade | **Manutenção minimalista (2× por semana)** | 8 | 2 | Iniciante | plano de base da Perennia |
| Longevidade | **Simple & Sinister** | 6 | 6 | Iniciante | Simple & Sinister (Pavel Tsatsouline) |
| Forma geral | **Corpo inteiro 3× (manutenção)** | 8 | 3 | Iniciante | plano de base da Perennia |
| Forma geral | **Em casa só com halteres** | 8 | 3 | Iniciante | plano de base da Perennia |
| Condicionamento | **Complexos de kettlebell** | 6 | 4 | Intermédio | plano de base da Perennia |
| Condicionamento | **Condicionamento só com o corpo** | 4 | 4 | Iniciante | plano de base da Perennia |
| Desempenho atlético | **Progressão de pliometria** | 6 | 3 | Intermédio | plano de base da Perennia |
| Glúteos | **Bloco de glúteos** | 8 | 4 | Intermédio | plano de base da Perennia |

**De onde vêm.** A lista e as categorias seguem o catálogo de programas da Capazity
(capazity.ai/programs), que tem 199 programas. **Não foram todos traduzidos, nem copiados de
lá:** essa página só mostra a primeira semana dos programas gratuitos e nada dos pagos. Os
planos acima são **versões gerais de métodos publicados** (as séries, repetições e percentagens
dos métodos originais) e planos de base desenhados para a Perennia. Ficaram de fora o
halterofilismo olímpico, os programas «de autor» e os de gravidez. Qualquer outro plano entra
pelo formato abaixo.

**Importar um plano (o formato Perennia).** Um plano é um ficheiro JSON com o nome a acabar em
`.perennia-plan.json`. **«Ficheiro modelo»** (em Planos de X semanas) grava na pasta `planos`
dos dados um **plano-modelo** que funciona e usa quase tudo o que o formato tem, e o
**`FORMATO-DO-PLANO.md`** com a descrição campo a campo e os passos para traduzir um plano que
já exista (os modelos vêm de `modelos/in/planos/` e a Perennia copia-os para `data/in/planos`). **«Exportar (.json)»** na ficha de
qualquer plano dá-te um ponto de partida real. **«Importar plano…»** procura os ficheiros na
pasta `data/in/planos` (só aí). O ficheiro modelo e os planos exportados gravam-se em `data/out/planos`.
Um ficheiro que não obedeça ao formato é **recusado com o campo e a razão**, e nada entra. Só
se lê JSON (um plano não pode trazer código) e há limite de tamanho.

Pela linha de comandos:

```bash
python main.py --plano-modelo                       # grava o modelo e o FORMATO-DO-PLANO.md
python main.py --plano-importar o-meu.perennia-plan.json
python main.py --plano-exportar lista               # as chaves dos planos
python main.py --plano-exportar stronglifts_5x5          # em data/out/planos
```

**Material e exercícios novos.** O Inventário de artigos ganhou os tipos **prensa de pernas,
trenó, barra hexagonal, gripper, pegas grossas, rolo de punho e roda abdominal**. Os exercícios
que um plano pede e ainda não existem (power clean, push press, peso morto sumo, good morning,
chin-ups, curl martelo, roda abdominal, curl-up de McGill, bird dog, gripper, pinça de discos,
rolo de punho, suitcase carry, empurrar trenó, pogo jumps…) **são criados quando começas o
plano**, com o grupo, o material e a modalidade certos.

### Estatísticas por exercício (Ginásio)

Em **Ginásio → Estatísticas → Estatísticas por exercício**. Também se chega
por **Ver histórico** (no construtor e na análise) e por **Estatísticas do
ginásio → Por exercício**.

- **Separadores** (as métricas): carga máxima, carga média, 1RM estimada,
  volume, RPE médio, **tempo no exercício** (do início da 1.ª série ao fim
  da última) e repetições.
- **O exercício** muda-se com ←/→; Enter escolhe-o numa lista.
- **Em cima** ficam a última sessão, a melhor e a tendência: a diferença
  entre as primeiras e as últimas sessões, em %.
- **Por baixo**, uma tabela com as últimas sessões: séries (reps × kg),
  carga máxima, 1RM estimada, RPE e tempo.
- Um clique num ponto do gráfico mostra a sessão; outro clique (ou Enter)
  abre a análise pós-treino dela. Um clique numa linha da tabela também a
  abre.

### Inventário de artigos e de exercícios

**Inventário de artigos** (no ecrã inicial) é o teu
equipamento, arrumado em separadores por tipo: máquinas, pesos livres,
estações, peso do corpo, eletrónica e outros. Cada artigo tem
quantidade, peso, uma nota, a **data de compra** (com o seletor de datas) e
o **preço de compra**. O separador **Lista completa de artigos** mostra
todos juntos, com o **valor gasto** (a soma dos preços).

**Exercícios** tem um separador por modalidade. Cada exercício diz de que
equipamento precisa, e um exercício pode pertencer a várias modalidades.
Com **Só com o meu equipamento**, vês apenas os que consegues fazer com o
que tens. Os exercícios a que falta equipamento aparecem marcados. Podes
criar os teus exercícios, editá-los e arquivá-los.

### Estatísticas por separadores

Cada tipo de gráfico é um separador; muda-se com Tab ou com o rato. A
primeira linha, **Desporto**, escolhe o desporto com ←/→. No remo, na
corrida e na natação os separadores são Distância, Tempo, Carga, Ritmo médio
e Zonas de FC. O ciclismo e o ginásio mantêm os gráficos que já tinham.

### AdHoc Analysis (o centro exploratório das Estatísticas gerais)

É o **último separador das Estatísticas gerais** (Tab, ou o rato). Serve para duas coisas, sobre os
mesmos dados, sem escreveres uma linha de código:

1. **Construir um dataset e exportá-lo para .csv** (escolhes o nome do ficheiro e o separador).
2. **Montar um gráfico dinâmico**, ao estilo Power BI, com o que quiseres.

À esquerda estão os controlos; à direita, o gráfico (ou a pré-visualização do dataset). Em cada linha,
**Enter ou um clique abrem uma lista com pesquisa** (escreves para filtrar) e **←/→ passam à opção
seguinte**. Tudo o que escolhes **fica guardado** e volta quando reabres o separador.

| Linha | O que faz |
|---|---|
| **Modo** | *Gráfico dinâmico* ou *Dataset (campos e .csv)* |
| **Fonte dos dados** | **Sessões** (todos os desportos, uma linha por sessão; as importadas do Garmin/TrainingPeaks também; **nunca** o Strava), **Séries de força** (uma linha por série), **Diário** (saúde e alimentação), **Análises clínicas** (um marcador por linha), **Testes de longevidade** e **Pressão arterial** (uma medição por linha) |
| **Vista guardada** | abre uma vista que guardaste (fonte, campos, filtros e gráfico) |
| **Período** | tudo, 7/30/90 dias, último ano, este ano, ou *datas à escolha* (aparecem «de» e «até», com calendário) |
| **Filtros** | até 6 (muda-se em Avançado). Cada filtro é *campo · operador · valor*: as categorias dão-te a lista dos valores que existem, os números escrevem-se, as datas abrem o calendário |
| **Campos do dataset** | (modo dataset) marcas os campos que queres no .csv |
| **Eixo X** | qualquer campo: uma data (agrupada por dia, semana, mês ou ano — os períodos vazios contam como zero nas somas e contagens), uma categoria (maior primeiro, ou pela ordem natural; as que passam do limite ficam em «Outros») ou um número (vira um histograma com as classes que definires) |
| **Valor (eixo Y)** | um campo numérico, ou a *contagem de linhas* |
| **Agregação** | soma, média, mínimo, máximo, mediana ou contagem |
| **Legenda** | uma série por categoria (por exemplo, uma cor por desporto); as séries a mais ficam em «Outros» |
| **Tipo de gráfico** | colunas (lado a lado, se houver legenda), colunas empilhadas, linhas ou dispersão (dois números: um em X, outro em Y) |

Clica num ponto do gráfico para ver o valor. Por baixo do gráfico, uma linha diz quantas linhas
passaram nos filtros.

**Botões, em baixo à direita:**

- **Exportar .csv…** — abre uma janela com o **nome do ficheiro**, o **separador de valores**
  (`;` `,` Tab ou `|`), o separador decimal, o cabeçalho (nomes legíveis ou chaves técnicas) e o
  UTF-8 com BOM (o Excel abre bem os acentos). Em modo gráfico podes exportar o **dataset** ou os
  **números do gráfico**. Os valores por omissão estão em Definições → Avançado → Análise AdHoc. O
  ficheiro vai para a pasta `exports` dos dados (ou a que definires) e **nunca substitui** um que já
  exista (junta `-2`, `-3`…). Se escreveres pastas no nome (`../x`), só conta o nome do ficheiro: nunca sai da pasta de destino.
- **Guardar vista…** — dá um nome à vista. **Apagar vista** apaga a que está aberta.

O .csv defende-se de «injeção de fórmulas»: uma célula de texto que comece por `=`, `+`, `-` ou `@`
leva um `'` à frente, para o Excel não a executar.

**Pela linha de comandos** (sem abrir a janela), a mesma exportação:

```bash
python main.py --adhoc-exportar sessions --destino data/out/relatorios --nome as-minhas-sessoes --separador ";"
python main.py --adhoc-exportar sessions --vista "Carga por semana"
```

As fontes são `sessions`, `sets`, `daily`, `labs`, `tests` e `bp` (pressão arterial). Sem `--vista` leva os campos por omissão
da fonte; com `--vista`, os campos, o período e os filtros dessa vista.

**Privacidade.** Nada daqui sai do computador, e o agente de IA nunca vê os dados da AdHoc: só vê o
que o ecrã mostra, e só se o pedires.

### Glossário (botão «Glossário», na barra do topo, ou F9)

O botão **Glossário** fica na faixa do topo, antes de **Dispositivos** (não está disponível durante
uma sessão). Explica os termos da Perennia e do treino, num separador por tema:

| Separador | O que tem |
|---|---|
| **Perennia** | sessão, treino, bloco, barra do bloco, sessão livre, comparação, rota, segmento, subida, volta, plano, calendário, Treinador, evento, inventário, dispositivo, backup, sincronização, Fonte, modo ERG… |
| **Ficheiros e formatos** | `.gpx`, `.fit`, `.tcx`, `.zwo`, `.erg/.mrc`, `.csv`, modelo, base de dados, SQLite, GarminDB, backup `.zip` |
| **Conceitos de treino** | FTP, W/kg, NP, IF, TSS, forma/fitness (CTL), fadiga (ATL), frescura (TSB), zonas, RPE, VO2máx, limiar, aquecimento, intervalo, base, afinação, cadência, rampa… |
| **Ginásio** | série, repetição, descanso, RIR, 1RM, volume, superssérie, circuito, AMRAP, EMOM, tempo, modalidade, grupo muscular, composto/isolamento, programa, descarga, progressão |
| **Ciclismo, remo e corrida** | potência, ritmo /500 m, ritmo médio, velocidade, remadas totais, voga (SPM), drag, damper, split, inclinação, VAM… |
| **Saúde** | HRV, rMSSD, FC de repouso, sono, stress, Body Battery, SpO2, pressão arterial, indicador, diário, análises, longevidade |

**Enter** num termo abre-o por inteiro (com **Editar**, **Apagar** e **Fechar**). **+ Novo termo**
acrescenta um teu ao separador onde estás (separador, termo e definição numa janela grande). A
**pesquisa** do topo procura no nome **e na definição**, em todos os separadores. Os termos de
origem podem ser **editados** (a tua versão fica à parte e podes **repor o texto original**) e
**apagados** (ficam escondidos; **Repor os termos de origem**, no fim da lista, traz tudo de volta;
os teus não mudam). Os termos de origem estão nos dois idiomas.
Ficam na tabela `glossary` (só as tuas alterações e os teus termos) e vão no backup, componente
**Glossário**.

### Aspeto: tamanho da letra

**Definições → Aspeto → Tamanho da letra** (80 a 150 %): muda o texto de toda a aplicação, com
**pré-visualização imediata** (uma amostra com valores, como os de uma sessão) antes de guardares.
Na **configuração de cada sessão** (ciclismo, remo, corrida/natação e ginásio) há a mesma linha
**Tamanho da letra**, com a pré-visualização ao lado; o que escolhes aí fica como a opção geral.
Os ecrãs que já estavam abertos adotam o novo tamanho quando os voltas a abrir.

### Barra do bloco e cores de aviso

Numa sessão com um **treino carregado** há uma barra horizontal com o tempo do **bloco** atual
— no **ciclismo**, **remo**, **corrida/natação** e **ginásio**. Quando falta pouco para o fim do
bloco a barra passa a **amarelo**, depois a **vermelho** e, nos últimos instantes, a **preto**.
Os limiares (em % do bloco que **falta**) e o interruptor estão em **Definições → Avançado →
Aspeto…** (`block_bar_*`); por omissão 25 %, 10 % e 3 %, e a Perennia arruma-os sempre pela ordem
amarelo > vermelho > preto. No **ginásio** só há barra nos exercícios e blocos medidos em
**tempo** (os de repetições não têm).

### Gráfico ao vivo (configurável)

No ciclismo, remo e corrida/natação, o painel do **gráfico** da sessão mostra as métricas que
escolheres, **só as do próprio desporto** (potência, FC, cadência e velocidade no ciclismo;
potência, ritmo /500 m, voga, FC, velocidade e resistência no remo; ritmo, velocidade, FC e declive
na corrida…). Escolhe-as em **Definições → Disposição → (desporto) → Gráfico ao vivo: métricas**
(até `live_chart_max_series`). Cada métrica ocupa a sua própria escala (a legenda mostra o valor
atual). Quando marcas uma **volta** (L, automática ou no fim de um bloco) aparece um **traço
vertical** no gráfico nesse instante.

### Ciclismo: a comparação com sessões anteriores

A comparação (o «fantasma» de uma sessão tua passada) só existe numa **sessão livre** **e** com
uma **rota .gpx** escolhida. Com um **treino carregado** (ou um teste, ou um challenge) a janela
da sessão não oferece comparação.

### Notas nas listas de exercícios e de artigos

**Exercícios** e **Artigos** têm agora o campo **Notas**, um texto maior (Enter abre uma janela
grande; até `note_max_chars` caracteres) para o que queiras guardar: dicas de execução, ajustes,
onde comprar… A nota aparece na linha da lista («nota: …»), vai nos backups e nos .csv de
exportação/importação (coluna `notas`).

### Calendário: dias futuros e eventos

- O **Diário de saúde** só se abre para **hoje e dias passados**: num dia futuro a linha não
  aparece (é a mesma regra do «Planear treino», que só planeia de hoje para a frente).
- Em **hoje e dias futuros** há **+ Planear evento**: pergunta o tipo (resistência ou força) e
  abre logo o **Treinador**, que faz as perguntas e monta o plano até à data escolhida.
- Um treino **agendado para o futuro** aparece no dia e abre-se a ficha (objetivo, blocos, alvos),
  mas **sem o botão «Configurar sessão de treino»**: só se começa no próprio dia. O mesmo vale
  para as sessões dos planos de X semanas.

### Rato: botões laterais, e um controlador Bluetooth

O botão lateral de **recuar** do rato faz o mesmo que **Esc** (volta atrás); o de **avançar**
também, se ligares `mouse_forward_button`. Ambos se desligam em **Definições → Avançado**. Funciona
em qualquer ecrã, inclusive nas janelas (e numa sessão pede o mesmo que o Esc).

**Controlar a Perennia à distância (por exemplo projetada numa parede).** A Perennia já se
controla só com o teclado, por isso serve qualquer **mini teclado ou «apresentador» (clicker)
Bluetooth**: emparelha-se com o computador como qualquer teclado e a Perennia recebe as teclas.
Não precisa de código nem de configuração. Os mais úteis:

| Tecla do comando | Faz |
|---|---|
| **Página ↓ / Página ↑** (o «seguinte/anterior» dos apresentadores) | linha seguinte / anterior nas listas |
| **Enter** | abre / ativa |
| **Esc** | volta (numa sessão, pausa) |
| **←/→** | muda o valor escolhido |
| **P**, **L**, **N**, **F10** | pausa, volta, saltar bloco, terminar |

Os atalhos de sessão são reconfiguráveis em **Definições → Atalhos de teclado**. Os comandos com
poucas teclas (clickers de 2 a 4 botões) chegam para navegar e iniciar sessões; para escrever
nomes ou valores precisas de um mini teclado com letras. Nas sessões de **remo** e no remo
Página ↑/↓ continuam a ser **resistência** (como antes). Convém desligar a poupança de energia do
comando e emparelhá-lo antes de abrir a Perennia.

### Ronda 19: blocos, séries, complexos, pastas, histórico e Wi-Fi

**Alterar ou saltar um bloco (todos os desportos).** Durante uma sessão por blocos podes **alterar**
o bloco em curso: em ERG a intensidade (as teclas de resistência), no remo a resistência, na corrida
a velocidade e a inclinação. Alterar **não salta** o bloco: ele só acaba quando termina ou quando
carregas em **Saltar**. O valor do plano fica sempre guardado ao lado do que fizeste (tabela
`block_events`, um registo por bloco e campo: o **primeiro** valor é o original, o último o atual,
e quantas alterações houve). **Saltar** regista quanto do bloco foi feito (tempo, metros ou séries)
face ao previsto. Isto aparece na **Análise da sessão** (coluna «Alterações e saltos» e «↷» nas
séries saltadas). Opções: `block_edit_enabled` (desligada, a velocidade da passadeira fica presa à
do bloco, como antes) e `block_change_scope` (a alteração vale só para o bloco em curso, ou até ao
fim da sessão).

**Corrida e remo.** Com o aparelho a mandar (passadeira FTMS, remo com resistência), a Perennia
**aplica sozinha** a velocidade, a inclinação e a resistência do bloco; o que mudares à mão fica
registado como alteração. Sem controlo do aparelho, só **regista** o que ele mede.

**Corrigir uma série (ginásio).** Em **qualquer** sessão (treino carregado ou livre, a decorrer ou
já terminada) corrige as repetições, a carga, o RPE ou os **segundos** cumpridos: botão **Séries** na
sessão e **Editar séries** na análise. O que estava **planeado** (`planned_*`) e o que registaste
**na hora** (`logged_*`) ficam guardados; a série corrigida marca-se com ✎ e a análise compara com o
objetivo para se ver se foi cumprido.

**Complexos de kettlebell.** Um complexo é um exercício feito de outros exercícios (Ginásio →
Exercícios → **+ Novo complexo**): escolhes os exercícios, as repetições por ronda e a ordem. Vêm 6
clássicos de origem. Num treino, o complexo entra como **um** exercício (as «repetições» são as
rondas); durante a sessão vês os exercícios que o compõem e, ao corrigires as rondas, refazem-se as
repetições de cada um (`strength_set_parts`). A **evolução** conta o exercício dentro e fora de
complexos (`complexes.component_progress`) e a do complexo (rondas, carga, volume).

**Treinos e exercícios de origem.** O catálogo passou a ter ~340 exercícios e há 25 treinos
de força prontos (mais 3 que usam complexos). Entram **uma vez** (a definição `gym_catalog_workouts`
guarda os que já entraram: se apagares um, não volta).

**Definições → Pastas.** *(Desde a ronda 29 as pastas são fixas, dentro de `data/` — ver a secção
8; o separador passou a só mostrar onde fica cada coisa.)* Um separador novo para escolher as pastas das **exportações**,
**importações**, **backups**, **treinos** e **GPX** (opções `path_exports`, `path_imports`,
`path_backups`, `path_workouts`, `path_gpx`; vazio = a de sempre). Cada linha mostra a pasta que
está mesmo a ser usada e se está utilizável; uma pasta impossível cai na de sempre. As escolhidas
**somam-se** às de sempre nas procuras (importações, treinos, GPX). As pastas dos `.fit` das sessões
ficam na pasta de dados.

**Planos de X semanas: JSON ou CSV.** Além do `.perennia-plan.json` (o formato completo) importa-se
uma **tabela CSV** (`*.perennia-plan.csv`, feita no Excel/LibreOffice): uma linha por exercício de
cada sessão, as linhas `# nome: …`, `# semanas: …`, `# rotacao: A,B` no topo, e `70|75|80` numa
célula para um valor por semana. O botão do modelo grava os dois. Pela linha de comandos:
`--plano-importar plano.perennia-plan.csv`. O CSV não tem valores diferentes por série (usa o JSON).

**Histórico de outras apps (ETL com regras).** Backups e Sincronização → **Histórico**: importa o
`.csv` do **TrainingPeaks**, do **Strava** (`activities.csv`) ou do **Garmin Connect** e normaliza-o
com **regras** (JSON ou CSV) que dizem «quando o tipo for X → desporto Y, tipo de treino Z,
etiquetas…». As regras correm sozinhas nas atividades novas (`etl_auto_apply`) e podes aplicá-las ao
histórico já importado (**Ver o que mudaria** e **Aplicar**). O tipo original nunca se perde
(`source_sport`); o que as regras não cobrem aparece no relatório «sem regra». Sem ficheiro, usam-se
as regras de arranque (`etl_use_defaults`: «strengthening» → Ginásio · Força, etc.). Linha de
comandos:

```
python main.py --historico-regras                       # grava regras-historico.json para editares
python main.py --importar historico strava.csv          # TrainingPeaks, Strava ou Garmin (pelo cabeçalho)
python main.py --historico-normalizar                   # só mostra o que mudaria
python main.py --historico-normalizar --aplicar --regras minhas.json
```

As regras têm os campos `fonte`, `campo` (`tipo`, `titulo`, `desporto`), `operador` (`igual`,
`contem`, `comeca`, `regex`), `valor`, e as ações `desporto`, `tipo_treino`, `etiquetas`,
`remover_etiquetas`, `titulo_novo`, `ignorar`. Aplicam-se por ordem; a última que mandar num campo
ganha. Os formatos do Strava e do Garmin Connect foram feitos a partir da documentação dos
ficheiros, **sem testar com exportações reais**: se o cabeçalho for diferente, diz-me.

**Sincronizar duas Perennia pelo Wi-Fi (PC ↔ Raspberry Pi).** Backups e Sincronização → **Wi-Fi**.
A **fonte** envia, o **destino** recebe, na **mesma rede**:

1. no **destino**: **Receber de outra Perennia** → mostra o endereço, a porta e um **PIN de uso
   único**;
2. na **fonte**: **Enviar para outra Perennia** → escreves o endereço e o PIN, escolhes as
   componentes e o modo → **Enviar**.

Linha de comandos (sem janela, bom para o Raspberry Pi):

```
python main.py --sync-receber                       # no destino: mostra o endereço e o PIN
export PERENNIA_SYNC_PIN=12345678                   # na fonte (o PIN nunca vai como argumento)
python main.py --sync-enviar 192.168.1.20 --componentes sessoes,saude --modo juntar
```

*Segurança:* canal **TLS** (cifrado, com um certificado que o destino cria na 1.ª vez em
`<dados>/sync/`); a autenticação é o **PIN** (aleatório, 8 dígitos, de uso único, caduca em 5 min,
3 tentativas) e inclui a impressão digital do certificado, por isso quem se pusesse no meio falhava;
só aceita endereços da **rede local** (`sync_lan_only`); nunca envia nem aceita **credenciais**
(Strava/GarminDB), e as definições **da máquina** (pastas `path_*` e `sync_*`, definições, atalhos,
ecrã, aparelhos) não se sobrepõem; o destino faz um **backup de segurança** antes de repor.
*Limites:* «Juntar» acrescenta o que é novo e ignora o que é igual, mas um registo **alterado** na
fonte chega como novo (duplicado); «Substituir» deixa o destino igual à fonte nas componentes
enviadas (o que só existia no destino perde-se, com cópia de segurança). Para duas máquinas que
mudam as duas, usa uma como fonte de verdade. As opções estão em Definições → Avançado → Dados e
backups (`sync_*`).

**Desempenho (bottlenecks).** O que se mediu e corrigiu: o cálculo da Longevidade chamava dezenas de
milhares de vezes a normalização de texto por cada cálculo (agora com cache: ~40 % do tempo da
navegação por esses ecrãs); faltavam **índices** nas tabelas de detalhe lidas por sessão (voltas,
esforços, resultados) — a Perennia cria-os no arranque (`perennia/core/indexes.py`; não apaga nem
muda dados); e a base de dados usa agora `synchronous=NORMAL` + cache maior (`db_fast_writes`,
`db_cache_mb`).

### Ronda 20: métricas de saúde (adicionar, editar, descontinuar), perguntas «se sim, onde?» e feedback do treino

**Onde se gerem as métricas.** Saúde → separador **Métricas** (era já aí; agora está completo):
- **+ Nova métrica** (sim/não, número, escala 1–5, texto, escolha com opções, hora), **Enter**
  edita, **A** *descontinua/reativa*, ←/→ muda a ordem. **Mostrar** filtra por grupo (Sono, Corpo,
  Recuperação, Alimentação, **Digestão**, Mente, Atividade, **Dia e rotina**, Outras).
- **Descontinuar** = deixa de se perguntar a partir de hoje, **o histórico fica** (os dias em que
  tem valor continuam a mostrá-la e a entrar nas tendências); aparece em «Descontinuadas (n)» com
  a data, e **Reativar** (A outra vez) traz-a de volta. **Apagar (com o histórico)** — no editor —
  apaga também os valores (pede confirmação; não se desfaz).
- **Importar / exportar .csv** (botão em baixo): o conjunto **«metricas»** — para as ~30 novas
  que vais juntar: uma linha por pergunta (`metrica;tipo;unidade;grupo;opcoes;depende_de;resposta;
  fonte;ativa`). Já existe (pelo nome)? atualiza; senão cria; «ativa» = não descontinua. As
  dependências ligam-se no fim, por isso podem apontar para linhas do mesmo ficheiro. Um
  tipo que mude numa métrica **que já tem valores** não é aplicado (o relatório diz-o).
  Também está em Backups e Sincronização → CSV.

**Perguntas «se sim, onde?».** No editor de uma métrica, **Depende de** (outra pergunta) e
**Resposta que a ativa** (sim/não, ou uma das opções, ou «qualquer resposta»). A pergunta só
aparece no diário quando a outra tem essa resposta (marcada com **↳**): «Como eram as fezes?» só
depois de «Fiz cocó? = sim»; «Se não, onde estive?» quando «Passei o dia em casa? = não». Pode
depender de **várias** (qualquer uma serve: «Qual a carne?» depende de «Carne branca» *ou*
«Carne vermelha»). Uma pergunta que já tem resposta nesse dia **não desaparece** se mudares a
principal. A completude do dia (n/total) só conta as perguntas que se aplicam.

**O diário com muitas perguntas.** Linha **Mostrar** (todos os grupos ou um só), as escolhas
abrem como **lista pendente** (Enter) e ←/→ continua a passar à seguinte.

**Catálogo que vem com a Perennia** (63 perguntas, criadas **uma só vez**; se já tens uma com o
mesmo nome ou chave, ignora; as que apagares ou descontinuares **não voltam**; desliga em
Definições → Avançado → Saúde → «Saúde: acrescentar as métricas do catálogo»):
- *Alimentação:* tipo de almoço/jantar (vegan, carnívoro, peixe, outro); tipo de refeição (fast food,
  caseiro, pré-feita, congelada, outro); o que lanchei; almoço iniciou à hora normal (12h30–13h00);
  jantar iniciou à hora normal (20h00–**20h45**); almoço/jantar fora de casa → **onde** (escritório,
  casa dos pais, amigos, sogros, restaurante, outro); álcool, carne branca, carne vermelha, peixe
  branco, peixe gorduroso, sobremesa e legumes ao almoço e ao jantar (→ *qual a carne*, *qual o
  peixe*); doces ao lanche (→ *que doces*); refeição pesada (pequeno-almoço, almoço, lanche, jantar);
  café e descafeinado ao pequeno-almoço, almoço e jantar.
- *Digestão:* fiz cocó? → como eram as fezes (duras, normais, moles, líquidas), dificuldade em
  evacuar, cor (clara, normal, escura).
- *Sono:* os filhos deram descanso; levantei-me para fazer xixi; insónias; li antes de deitar;
  telemóvel antes de deitar; stress ao adormecer; nasal strips; muito tempo na cama ao acordar.
- *Dia e rotina:* passei o dia em casa? (→ onde, se não); dia de férias; dia produtivo; viagem;
  atividade sexual; sintomas de alergia.
- *Recuperação:* rotina de mobilidade diária; alongamentos; libertação miofascial.
O que já existia (doces ao almoço/jantar, comer fora, álcool, café…) **não é duplicado**.
*Nota:* «jantar na hora normal (20h00–2h45)» foi lido como **20h00–20h45**; o intervalo faz parte
do **nome** da pergunta — muda-o no editor se for outro.

**Feedback do treino do dia anterior.** No topo do Diário, «Treino anterior»: por cada sessão
(qualquer desporto) concluída no(s) dia(s) antes do diário, o nome, o **veredito** da análise
offline (a mesma do fim da sessão, usando o teu feedback se o deste), e — se a sessão foi
exigente ou há dores — uma nota para a recuperação de hoje (sono, hidratação, proteína). Enter
mostra o texto completo. Opções: ligar/desligar e quantos dias (Definições → Avançado → Saúde).

**Base de dados (tudo local, SQLite).** Nada a fazer: ao abrir, a Perennia acrescenta sozinha à
tabela `metric_defs` as colunas `parent_key`, `parent_value` e `discontinued_on`, e guarda em
`settings` a marca `health_catalog_seeded` (as chaves do catálogo já criadas). O **backup** da
componente *Saúde* leva as colunas novas e as duas marcas de «já criei as métricas»
(`health_seeded`, `health_catalog_seeded` passaram de *Definições* para *Saúde*, para um restauro
de Saúde não ressuscitar o que apagaste). Backups antigos restauram-se sem problema.

**Revisões desta ronda.** *Segurança:* `.claude/` (e `.env*`, `*.pem`, `*.key`) no `.gitignore`;
nenhuma palavra-passe escrita no código/scripts (Garmin: pedida a cada sincronização desde a ronda 29; Wi-Fi:
`PERENNIA_SYNC_PIN`, nunca como argumento); nenhum `shell=True`; o CSV de métricas e o catálogo
usam sempre parâmetros SQL. *Setas → lista pendente:* o diário e o editor de métricas usam listas
pendentes (grupo, tipo, fonte, depende de, resposta); as restantes setas que ficam são listas curtas
(esforço 1–10, intervalos) ou datas (têm calendário). *Valores no código:* as 3 opções novas abaixo.

### Ronda 21: a biblioteca de segmentos do Strava (para usares sem internet)

**Duas maneiras de trazer segmentos, que se completam.**
1. **Pesquisa por rota** (como antes, e mantém-se): na ficha da rota (ou na janela da sessão) →
   **Segmentos do Strava → Atualizar do Strava**. Serve para uma rota nova em qualquer parte do
   mundo, sem teres favoritos lá. Agora tudo o que a pesquisa encontra **fica também na
   biblioteca**.
2. **Biblioteca** (menu **Segmentos → separador Biblioteca**): os segmentos ficam guardados **neste
   computador**, com o traçado, o teu PR e (com subscrição Strava) todos os teus esforços.

**Importar para a biblioteca** (precisa de internet, uma vez): Segmentos → **Importar do Strava**
(botão em cima, à direita, em qualquer separador).
- **IDs ou ligações:** escreve ou cola (**Ctrl+V**; **Del** limpa) um ou vários —
  `https://www.strava.com/segments/12345`, `67890`… separados por espaços, vírgulas ou linhas.
  Diz quantos reconheceu.
- **Importar os meus favoritos ⭐:** os segmentos que marcaste com ⭐ no Strava.
- **Atualizar a biblioteca:** renova o PR e os esforços dos que já lá estão.
- O que entra de cada segmento: nome, distância, inclinação (média e máxima), subida, categoria, cidade,
  o **traçado**, o teu **PR** (e a data), o nº de esforços, o KOM e, se tiveres **subscrição Strava**,
  **todos os teus esforços** (data, tempo, watts). Sem subscrição só entra o PR (o relatório diz-o).
- **Limites:** o Strava aceita ~100 pedidos a cada 15 min; cada segmento custa 1 (2 com esforços), por
  isso entram no máximo `strava_import_batch` (30) por vez; o que sobrar fica no campo, para
  voltares a carregar em Importar. Se o Strava travar (429) diz quanto falta.
- Precisa da permissão **read_all** (o teu PR): se em Definições → Strava aparecer «Permissões:
  autoriza de novo», carrega em «Autorizar no browser» outra vez (uma só vez).

**Usar offline.** Ao **importar um .gpx** (menu Rotas), a Perennia cruza a biblioteca com a rota **sem
rede** e liga os segmentos que a rota percorre **no mesmo sentido e seguindo o traçado** (não basta
começar e acabar perto: um desvio de centenas de metros não liga). Depois é como sempre: placa de
entrada, comparação com o PR e tempo final. Também há:
- **Ligar da biblioteca (sem internet)** na ficha de «Segmentos do Strava» da rota;
- **Ligar às minhas rotas** no separador Biblioteca (todas as rotas de uma vez), útil depois de
  importares segmentos novos.
O **melhor tempo** de um segmento passa a ser o melhor entre os teus esforços do Strava
importados e os que fazes na Perennia (os do Strava aparecem na lista de tempos do segmento, com a data).

**A Biblioteca.** Lista (A–Z) com o PR, a distância, a inclinação, a cidade, quantos esforços e a
quantas rotas está ligado (⭐ = favorito). Enter abre a ficha (números, rotas ligadas, esforços,
**Atualizar do Strava**, **Ligar às minhas rotas**, **Tirar da biblioteca**); **Del** tira
(com confirmação: perdem-se os esforços importados e as ligações, **os teus tempos da Perennia ficam**).

**Se a pesquisa por rota falhar com «403».** A documentação do Strava diz que a pesquisa por rota
(`/segments/explore`) pode estar limitada a apps com «Extended Access». Nesse caso a Perennia diz-te
para importares por ID ou pelos favoritos (que não têm essa limitação). Isto não foi testado com a tua
conta.

**Opções novas** (Definições → Avançado → Ligações; ver a tabela das opções):
`strava_auto_link`, `strava_library_autosave`, `strava_import_batch`, `strava_import_efforts`,
`strava_efforts_max` e as que antes estavam no código: `strava_match_radius_m` (45 m),
`strava_path_radius_m` (40 m), `strava_path_fraction` (85 %), `strava_tile_m`, `strava_max_tiles`,
`strava_max_details`.

**Base de dados (tudo local, SQLite).** Nada a fazer: ao abrir, a Perennia cria as tabelas
`strava_library` (um segmento por linha, com o traçado) e `strava_library_efforts` (os esforços
importados) e dois índices. O backup da componente **Segmentos** leva a biblioteca toda (com os
esforços); `strava_tokens` (o acesso ao Strava) continua de fora, como as credenciais.

**Revisões desta ronda.** *Segurança:* as chaves do Strava continuam só em ambiente
(`PERENNIA_STRAVA_CLIENT_ID/SECRET`) ou na base local (nunca no código nem em argumentos); o IDs/ligações
que escreves passam por uma expressão que só aceita números (não se usa como URL nem como SQL); o
traçado é descodificado com limites (lixo não rebenta); nada do Strava vai para o agente de IA.
*Erro corrigido (bottleneck/estabilidade):* os trabalhos do Strava corriam numa thread com **a mesma
ligação à base de dados que o ecrã**, o que podia **fazer a SQLite estoirar** (vi-o nos testes); agora
cada trabalho abre **a sua própria ligação** (`strava_job`), também na pesquisa por rota e na sessão.
*Setas → lista pendente:* a ficha e a importação não usam setas para escolher valores (só botões e
um campo de texto). *Valores no código:* as 6 constantes da pesquisa/ligação passaram a opções.

### Ronda 22: Segment Pace e Segment KOM (no Challenge do ciclismo)

Dois jogos novos em **Sessão de treino → Challenge**, para **qualquer segmento que já exista na
Perennia** — a subir, plano ou a descer.

**A preparação é curta**: os **Aparelhos**, **uma só linha «Segmento»** e o alvo. Não há rota, nem
.gpx, nem auto lap, nem tamanho de letra. Enter na linha «Segmento» abre **uma janela com todos os
segmentos, já separados em «Perennia» e «Strava»** (com a distância, a inclinação, o teu melhor tempo,
o KOM e a rota a que pertencem); Enter escolhe.
- **Segmento numa rota** (os da Perennia e os do Strava que já estão ligados a uma rota): joga-se
  nessa rota, com a altimetria real.
- **Segmento da biblioteca do Strava sem rota ligada**: a Perennia monta **um percurso só com ele** — o
  traçado do segmento, com a **inclinação média** dele (a biblioteca não guarda a altimetria ponto a
  ponto), mais a entrada antes e `seg_virtual_tail_m` (500 m) de estrada depois. A preparação avisa
  («Percurso»). O tempo que fizeres conta como esforço do segmento (PR local) e a sessão fica sem rota.

**Segment Pace — a Perennia conduz o esforço.** Dás um alvo e ela diz-te os watts de cada parte.
- **Alvo** (lista pendente): **Tempo** (escreves `mm:ss`, ex. `12:30`), **O meu melhor + x %**
  (`0` iguala o teu melhor; `-2` é 2 % mais depressa; o «melhor» é o menor entre o PR do Strava e o
  teu melhor tempo aqui) ou **Potência média** (W; a Perennia diz que tempo dá).
- **Como calcula.** O segmento parte-se em **secções de inclinação parecida** (nunca mais curtas que
  250 m nem mais longas que 1000 m; nenhuma dura menos de 10 s). Para cada uma calcula os **watts por
  física** (a tua massa, CdA, Crr e o perfil real da rota) de modo a que a soma dê **o tempo alvo**.
  **Não é potência igual**: mais nas partes duras, menos nas fáceis e **a recuperar nas descidas**,
  com a variação limitada a **± 20 %** em torno da média e nunca abaixo de **50 %** dela.
- **Antes de começar** vês: o tempo previsto, a **potência média** (W, % FTP, W/kg), «**Cabe em ti?**»
  (✓ possível · ⚠ no limite · ✗ fora do alcance, com a frase «pede X W = Y % da FTP; o teu máximo
  estimado para esta duração é Z W», a partir da tua curva de potência dos últimos 90 dias) e os
  **watts de cada secção**. Se nem à potência máxima se chega ao tempo, diz que está fora do alcance.
- **Na sessão.** Começas **500 m antes** do segmento (a entrada; é opção). No segmento, o painel do
  centro mostra o **sinal** `▶ 285 W` (os watts da secção em que estás), a secção, a inclinação e o que
  falta; à direita do ecrã, a **guia** com a diferença em tempo (negativo = à frente). O
  aviso «Secção 2/6 · 8,1 % · 285 W» aparece ao entrar em cada uma. **ERG ligado por omissão** (o rolo
  põe os watts); desligado, segues o sinal. **Se te atrasas**, ao entrar numa secção nova os watts das
  que faltam são **recalculados** (sem pedir mais do que a tua capacidade para o tempo que sobra).
- **A guia no ecrã.** É uma linha no painel (a diferença em tempo), como os fantasmas das sessões
  livres — **não há um ciclista desenhado na estrada em 3D** (a Perennia não desenha ciclistas).

**Segment KOM — dá o máximo.** Dois alvos (lista pendente; só aparecem os que existem):
**O meu KOM** (o melhor entre o PR do Strava e o melhor tempo teu aqui) e **KOM do segmento** (o tempo
do Strava; só nos segmentos do Strava que o trazem; os segmentos da Perennia só têm o teu melhor).
Esforço máximo, **sem ERG**, com **fantasmas** dos dois tempos (e a diferença ao vivo) e, por secção,
o ritmo (watts) que o alvo pede. A tabela e o histórico são como no Pace.

**Aviso honesto.** Os tempos do Strava foram feitos na estrada (vento, aspiração, curvas); aqui a
física é a do rolo. Por isso, no KOM do segmento, a Perennia mostra **a potência de que precisas aqui**
para esse tempo, sem fingir que são a mesma coisa. A precisão do plano é a da tua massa, CdA e Crr
(Perfil) e do perfil de altitude do .gpx.

**No fim** (resumo da sessão): uma linha por secção — **watts reais / watts do plano**, o tempo na
secção contra o previsto e se **ganhaste ou perdeste** segundos. Fica guardado por segmento: na
preparação vês as últimas sessões nesse segmento e, no menu do Challenge, o quadro dos melhores
(tempo, data e segmento). O tempo conta também como esforço do segmento (PR, histórico do segmento).
Terminar antes do fim do segmento grava «não concluído» (sem pontuação).

**Funciona offline.** Tudo o que precisa — o segmento, o traçado, o teu PR e o KOM — vem do que já está
guardado (biblioteca do Strava ou segmentos da Perennia). Para ter segmentos aqui: Segmentos →
**Importar do Strava** (por ID ou favoritos) ou cria um sobre uma rota (menu Segmentos).

**Opções novas** (Definições → Avançado → **Segment Pace e Segment KOM**; ver a tabela): `seg_pace_erg`
(ligado), `seg_lead_in_m` (500 m; também há uma lista na preparação: 0, 250, 500, 1000, 2000 m),
`seg_pace_variation_pct` (± 20 %), `seg_pace_floor_pct` (50 %), `seg_pace_replan`, `seg_pace_tol_pct`,
`seg_section_min_m`, `seg_section_max_m`, `seg_section_grade_tol_pct`, `seg_grade_ref_pct`,
`seg_hard_pct`, `seg_virtual_tail_m` (500 m). Constantes internas de precisão (não são preferências): passo da simulação 0,5 s,
célula do perfil 25 m e limites da procura de watts.

**Base de dados (tudo local, SQLite).** **Nada a fazer**: não há tabelas nem colunas novas. Os
resultados vão para `game_results` (a tabela dos jogos do Challenge; o JSON `details` leva o
segmento, o alvo e a tabela por secção) e os tempos para as tabelas de segmentos de sempre. As
opções novas ficam em `settings` e vão no backup com as **Definições**; os resultados, com as **Sessões**.

**Revisões desta ronda.** *Segurança:* nada de segredos novos; o texto do alvo só aceita números e
`mm:ss` (uma expressão fixa, sem `eval`); sem comandos externos. *Erro corrigido:* a junção da última
secção curta (uma atribuição com índice negativo trocava a secção errada — apanhado pelos testes).
*Bottlenecks:* o plano resolve-se por bissecção, em milissegundos até a segmentos de 22 km (medi),
por isso corre na preparação sem travar o ecrã; é guardado em cache enquanto não mudas o alvo.
*Setas → lista pendente:* o segmento (janela própria), o alvo, o ERG e a entrada são listas (as setas
continuam a funcionar nas três últimas); o tempo/%/watts do alvo escreve-se. *Valores no código:* 12 opções novas.

### Ronda 23: o fim automático das sessões e os textos dentro das caixas

**Quando o treino ou o challenge acaba, a sessão pára sozinha.** Em qualquer desporto, numa sessão
que **não é livre**, quando termina o que estavas a fazer o **tempo pára** e aparece, por cima da
sessão, um ecrã a dizer **«… concluído»**, com o menu de **guardar a sessão ou não** — exatamente como se
tivesses carregado em «Terminar» (Sim, guardar · Não, continuar · Terminar sem guardar):

| O que acabou | Onde | O ecrã diz |
|---|---|---|
| o último bloco de um treino | ciclismo, remo, corrida, natação, ginásio | **Treino concluído** |
| um challenge/jogo (inclui Segment Pace e Segment KOM) | ciclismo e remo | **Challenge concluído** + o resultado (posição, tempo…) |
| um teste de aptidão | remo | **Teste concluído** + o resultado |
| a fuga (quando te apanham) | ciclismo | **Fuga terminada** |
| o plano de voltas (sessões por voltas do ginásio, com plano) | ginásio | **Plano concluído** |

- **A sessão livre nunca pára sozinha**: aí és tu que decides quando acaba (e uma sessão numa rota
  também é livre — a rota dá a volta).
- **«Não, continuar»** volta à sessão (continuas à vontade) e **não volta a perguntar** por aquele fim.
- **Para desligar** isto: Definições → Avançado → *Sessões e aparelhos* → «Parar sozinho ao concluir o
  treino ou challenge» (`session_auto_finish`). Desligado, só aparece o aviso «Treino concluído» e a
  sessão continua.
- **Se a janela de «concluído» tapa algo**: é a mesma do «Terminar» (Esc também a fecha).

**Os textos ficam dentro das caixas.** Revi todos os ecrãs, janelas e avisos e corrigi o que saía fora:
- as **linhas das listas** (o valor à direita já não passa por cima do rótulo nem sai da linha — fica
  com reticências se for comprido, como «Material» e «Exercícios novos» nos programas);
- a **linha de resumo do construtor de treinos** (duração, carga, IF, blocos, longevidade…) passava da
  janela: agora corta-se à largura dela;
- os **separadores** (a largura mede-se pela letra a sério e o texto nunca sai do separador);
- as **caixas de métricas** da sessão de ciclismo (o valor e o nome medem-se, em vez de contar letras);
- o **aviso de estado** («Começa a pedalar para arrancar»), a **placa** ao centro e os **avisos**;
- os diálogos **«Terminar a sessão?»** e **«PAUSA»** (cabem em janelas estreitas);
- o painel de **Recordes** já não fica por cima dos separadores numa janela pequena;
- a nota do construtor de força («O que o atleta deve saber…»).

Para isto não voltar a acontecer há um teste novo (`tests/test_round23.py`, com `tests/textfit.py`) que
mede cada texto desenhado, com uma letra real, contra a caixa onde está e contra a janela — percorrendo
todos os menus no tamanho **1024×640 (o mínimo)** e no **1280×760**.

**Revisões desta ronda.** *Base de dados:* nada a alterar (tudo em `settings`/tabelas que já existem;
a opção nova vai no backup com as **Definições**). *Segurança:* revi o código, os scripts (`.bat`, `.sh`,
`build`) e a configuração: `.claude/` está no `.gitignore` (e `.env*`, `*.pem`, `*.key`, `*.db`,
`GarminConnectConfig.json*`); nenhuma palavra-passe nem segredo escritos (só as variáveis de ambiente
`PERENNIA_SYNC_PIN`, `PERENNIA_STRAVA_CLIENT_ID/SECRET`; a do Garmin é pedida a cada sincronização desde a ronda 29); a palavra-passe do
Garmin vai para um ficheiro temporário privado (0600) e nunca na linha de comandos; sem `shell=True`,
`eval`, `exec` nem `pickle`; o XML lê-se por `safexml`; repor um backup não escreve fora da pasta de
dados. *Observação:* os tokens do Strava ficam em texto no ficheiro `.db` (permissões 0600 em
Linux/macOS; no Windows, a pasta do utilizador) — não vão nos backups sem escolheres «Ligações».
*Bottlenecks:* a medição de texto passou a ter cache (as listas voltavam a medir as mesmas linhas a
cada tecla) e o construtor de treinos deixou de recalcular a escala vertical a cada barra (de
quadrático para linear). *Setas → lista pendente:* percorri todas as linhas de escolha de todos os
menus e as que têm muitas opções (≥ 8) já abrem uma lista com pesquisa; sobram só números (idade, peso,
FTP…), que se escrevem. *Valores no código:* 1 opção nova (`session_auto_finish`).

### Ronda 24: tags nas sessões e nos treinos (sempre em inglês)

**Cada sessão leva o seu tipo, em qualquer desporto.** É automático e fica guardado com a sessão
(ciclismo, remo, corrida, natação e ginásio, incluindo as sessões por voltas):

| O que foi | Tags da sessão |
|---|---|
| sessão livre (também a que segue uma rota) | `Free Session` |
| um treino (blocos, plano de voltas, treino de força guardado) | `Workout` + as tags do treino |
| um jogo do Challenge | `Challenge` + o nome do jogo: `Adaptive Challenge`, `Zone Hero`, `Power Ladder`, `Warm-up`, `Elimination`, `Tug of War`, `Regatta`, `Segment Pace`, `Segment KOM` |
| a fuga | `Challenge` + `Chase` |
| os desafios do ginásio | `Challenge` + `Surprise`, `EMOM 20 min`, `Tabata x3`, `Treadmill Pyramid` ou `Rowing Pyramid` |
| um teste | `Test` + o nome: `FTP 20 min`, `FTP Ramp`, `FTP 2x8 min`, `Sprint Test`, `1 min Test`, `5 min Test`, `Row 2000 m`, `Row 500 m`, `Row 30 min`, `Row 1 min` |

Estas tags juntam-se às que já existiam (`Perennia`, `Indoor Cycling`…, o tipo de treino — ex.
`Threshold` — e as tuas livres). **As tags são sempre em inglês**, seja qual for o idioma da
Perennia — é o que permite pedir «tudo o que for X» sem depender da língua. O tipo de treino
(`Recovery`, `Aerobic endurance`, `Tempo`, `Threshold`, `VO2max`…) também passou a mostrar-se em inglês.

**Os treinos também têm tags.** No **construtor de treinos** (ciclismo, remo, corrida e natação) há uma
linha **«Tags do treino»** (Enter abre uma janela: juntas as que quiseres — as que já existem aparecem
a sugerir —, tiras com Enter na tag, e **Guardar tags**); no **construtor de força** é o botão **«Tags: n»**
do cabeçalho; nos **planos de voltas** (ginásio) é a linha **«Tags do plano»** (guarda o plano para as sessões o herdarem). O «editor simples» de força não tem tags: usa o construtor de blocos. Quando fazes uma sessão desse treino, **ela herda as tags** (e
`Workout`); na janela do fim da sessão podes tirar as que não quiseres para essa sessão. Mudar as
tags do treino depois **não mexe** nas sessões que já fizeste. O **tipo de treino** do construtor passou
a ser uma **lista pendente** (era com as setas).

**Ir buscar tudo para uma ou mais tags** — *Estatísticas gerais → Análise AdHoc* (fonte «Sessões»):
- campos novos: **Tipo de sessão (tag)** (`Free Session`, `Workout`, `Challenge`, `Test`), **Jogo ou
  teste (tag)** e **Tags** (todas as tags da sessão numa só coluna, separadas por ` | ` — assim saem no .csv);
- filtro **Tags** com três operadores: **tem todas**, **tem alguma**, **não tem nenhuma**. Escrevem-se as
  tags separadas por vírgulas (maiúsculas e acentos não contam) ou juntam-se das que existem
  («+ Juntar uma tag que existe»). Ex.: `Challenge, Zone Hero` com «tem todas» → só os Zone Hero;
  `Chase, Tug of War` com «tem alguma» → fugas e cabos de guerra, de todos os desportos;
- dá para fazer gráficos com o tipo de sessão ou o jogo na **legenda** e **exportar em .csv**.
Por baixo (para quem usa a base de dados diretamente): `tags.sessions_with(db, "Challenge, Chase",
"any")`, `tags.workouts_with(...)` e `tags.tag_counts(db)`.

**Sessões antigas.** Ao abrir a versão nova (e sempre que se abre a Análise AdHoc) a Perennia dá o tipo
às sessões que ainda não o têm, a partir do que já ficou guardado (o tipo da sessão, o jogo, o teste de
FTP, o treino). É feito **uma vez** e não mexe no que já tem tags. As atividades importadas (Garmin,
Strava, TrainingPeaks) continuam com as tags que as regras do histórico lhes deram.

**Revisões desta ronda.** *Base de dados:* **uma tabela nova**, `workout_tags` (`sport`, `workout_id`,
`tag`) — criada sozinha ao abrir; `session_tags` ganhou o género `activity` (o tipo de sessão; é só
um valor novo na coluna `kind`, sem mudar o esquema) e dois índices (`tag` e `session_id`).
**Não tens de fazer nada** nem correr scripts. *Backup/import:* `workout_tags` vai na componente
«Treinos» (a `session_tags` já ia em «Histórico de sessões»); um restauro de sessões antigas sem tags
recebe o tipo no arranque seguinte. *Rebuild:* sem pacotes nem módulos novos — o atalho/ícone continuam
a funcionar com a versão atual; se usas o executável empacotado, refaz com `build.sh` /
`build_windows.bat` e volta a correr `criar_atalho_windows.bat`. *Segurança:* sem alterações de
superfície — as tags são texto limitado a 32 letras, gravado com parâmetros SQL (nada de texto montado
à mão), e apagar uma atividade carregada apaga também as suas tags. *Valores no código:* nenhuma opção
nova — os nomes das tags são fixos e em inglês de propósito (é o que as torna comparáveis).

### Ronda 25: o Conditioning como agregador de remo, passadeira e ginásio

**O que é.** Uma sessão de Conditioning é feita de **blocos de remo, passadeira e ginásio**, pela
ordem que quiseres. Está em *Ginásio → Conditioning* (e no menu da força). Há três formas de a fazer:
- **Sessão livre** (nova): sem plano — vais abrindo blocos à medida que treinas (Espaço/L, «Nova volta»);
- **Montar um treino e começar**: juntas os blocos, começas, e guardar o treino é opcional;
- **um treino guardado** (os planos de Conditioning da lista) — um treino é um agregador de blocos.

No construtor (plano de voltas) há os blocos **Passadeira**, **Remo**, **Força** (um exercício),
**Descanso**, **Cardio** e o novo **+ Bloco de ginásio (tempo)**: um bloco de ginásio com duração (ex.
15 min) onde marcas os exercícios durante a sessão. O bloco **conta o tempo todo**, mesmo que lá dentro
abras outro exercício ou um descanso; quando acaba, passa ao bloco seguinte. O subtítulo do construtor
mostra o tempo por desporto (`Remo 5:00 · Corrida 18:00 · Ginásio 35:00`).

**De que desporto é cada bloco.** Passadeira → **corrida**; remo → **remo**; força e outro cardio →
**ginásio**. Um **descanso conta para o bloco de antes** (um descanso no início conta para o primeiro).

**Os .fit.** No fim gravam-se **vários .fit** na pasta `strength`:
- o **total** (`…_Conditioning.fit`, treino cardio), com todas as voltas;
- **um por desporto** (`…_rowing.fit`, `…_running.fit`, `…_gym.fit`): cada um junta **tudo o que foi
  desse desporto**, mesmo que separado no tempo. Exemplo: 5 min remo, 10 passadeira, 15 ginásio,
  5 passadeira, 10 ginásio, 3 passadeira, 10 ginásio → 4 ficheiros: o total, remo (5 min), passadeira
  (10 + 5 + 3 = 18 min) e ginásio (15 + 10 + 10 = 35 min). Nos .fit por desporto o relógio **pára entre
  blocos** (eventos de stop/start), por isso o tempo de treino é só o desse desporto. Remo = remo indoor,
  passadeira = corrida em passadeira, ginásio = treino de força.

O resumo do fim mostra a secção **«Por desporto · um .fit cada»** (tempo, blocos, distância, séries,
FC e o nome do .fit).

**Tags.** `Conditioning` é **obrigatória** e há **uma tag por desporto feito** (`Rowing`, `Running`,
`Gym`), mais `Free Session`/`Workout`/`Challenge` como nas outras sessões. Para as contas baterem
certo, **todas as outras sessões passaram a ter a tag do seu desporto** (`Cycling`, `Running`,
`Rowing`, `Swimming`, `Gym`) — as antigas recebem-na sozinhas.

**Contar sem perder a noção.**
- *Quantos Conditioning fiz:* Análise AdHoc → «Sessões» → filtro Tags «tem todas» `Conditioning`
  (o desporto destas sessões aparece como **Conditioning**; o campo **«Desportos (tags)»** diz
  `Rowing + Running + Gym`).
- *Quantas corridas fiz, contando as de dentro do Conditioning:* Tags «tem todas» `Running` (a corrida
  sozinha e o Conditioning com passadeira); com `Running, Conditioning` só as de dentro.
- **Fonte nova «Sessões por desporto (o Conditioning repartido)»**: uma linha por desporto praticado —
  cada sessão normal é uma linha; um Conditioning dá **uma linha por parte** (Corrida 18 min · 3 blocos;
  Ginásio 35 min…), com o campo **«Dentro de um Conditioning»** (Sim/Não). Contas linhas de Corrida e
  tens todas as corridas, separáveis por esse campo; somas a duração e o tempo **não conta duas vezes**
  (a carga do Conditioning é repartida pelas partes na proporção do tempo).
- Nos **históricos da corrida e do remo** aparece uma secção **«Dentro de um Conditioning»** com as
  sessões que tiveram passadeira/remo (o tempo e os blocos desse desporto; Enter abre a sessão). O
  histórico do ginásio mostra, em cada Conditioning, o tempo de cada desporto.

**Sessões de Conditioning antigas.** Ao abrir a versão nova, recebem `Conditioning`, as tags dos
desportos e as partes por desporto, calculadas a partir das voltas gravadas (os .fit por desporto
só existem nas sessões novas).

**O «Treino livre» do ginásio** (o outro modo por voltas) não se reparte: continua uma sessão de ginásio.

**Revisões desta ronda.** *Base de dados:* **uma tabela nova**, `conditioning_parts` (`session_id`,
`sport`, `seq`, `blocks`, `laps`, `timer_s`, `span_s`, `start_t_s`, `distance_km`, `avg_hr`, `max_hr`,
`sets`, `reps`, `load`, `fit_path`) — criada sozinha; `session_tags` ganhou o género `sport` (sem mudar
o esquema). **Não tens de fazer nada.** *Backup/import:* `conditioning_parts` vai em «Histórico de
sessões» (os .fit por desporto vão com a pasta `strength`, como o total). *Rebuild:* sem pacotes nem
módulos novos; se usas o executável, refaz com `build.sh` / `build_windows.bat` e volta a correr
`criar_atalho_windows.bat`. *Segurança:* sem superfície nova (os nomes dos .fit vêm do nome da sessão
já limpo pelo `naming`, e o SQL usa parâmetros). *Opções novas:* nenhuma — o mapa bloco → desporto
(passadeira → corrida, remo → remo, força/cardio → ginásio, descanso → bloco de antes) é a regra do
Conditioning. *Corrigido:* na Análise AdHoc e nas consultas de tags, o tipo de treino aparecia pela chave
interna (`endurance`) em vez do nome (`Aerobic endurance`). *Corrigido:* o campo das tags no .fit tinha 64 bytes e contava letras em vez de
bytes (o «·» ocupa 2): com um tipo de treino comprido (`Aerobic endurance`), a tag `Perennia` ficava
de fora. Agora o campo tem 128 bytes (a norma FIT deixa cada ficheiro escolher) e conta-se em bytes.

### Ronda 26: tags ao criar treinos e o construtor de Conditioning por blocos

**Tags em todos os construtores de treino.** Ao criar ou editar um treino, de qualquer desporto,
há sempre as tags:
- **construtor de blocos** (ciclismo, remo, corrida, natação): a linha **«Tags do treino»**;
- **construtor de força / ginásio** (todas as modalidades): o botão **«Tags: n»** do cabeçalho;
- **construtor de Conditioning**: a linha **«Tags»**.

Cada um mostra primeiro as **automáticas** — as mesmas que a sessão desse treino vai ter sozinha,
e que não se tiram — e depois as tuas (Enter junta; as que já existem aparecem a sugerir):

| Treino | Tags automáticas |
|---|---|
| ciclismo | `Workout` · `Cycling` · `Indoor Cycling` · `Perennia` |
| corrida / remo / natação | `Workout` · `Running` / `Rowing` / `Swimming` · `Indoor …` · `Perennia` |
| ginásio | `Workout` · `Gym` · **a modalidade** (`Strength`, `Mobility`, `HIIT`, `Yoga`…) · `Indoor Strength` · `Perennia` |
| Conditioning | `Conditioning` · `Workout` · **um por desporto dos blocos** (`Cycling`, `Running`, `Rowing`, `Gym`) · `Perennia` |

O tipo de treino (`Threshold`, `Recovery`…) continua na sua linha própria. **Novo nas sessões:** uma
sessão de ginásio passa a levar também a tag da **modalidade** do treino (ex. `Gym` + `Mobility`).

**Saíram os sítios onde se criava um treino sem tags:** o «+ Criar treino (editor simples)» do ginásio
e a lista antiga de treinos de força (menu da força → Construtor) passam a abrir o **construtor por
blocos**; a Surpresa → «Ajustar antes de começar» também.

**O construtor de Conditioning (novo).** *Ginásio → Conditioning → + Criar treino de Conditioning*
(ou «Montar um treino e começar», ou Enter/E num treino da lista). Numa só página:
- **em cima, a faixa dos blocos**: um retângulo por bloco, da cor do desporto e da largura do tempo;
  **arrasta um bloco com o rato** para o pôr noutro sítio; um clique escolhe-o;
- **por baixo, a lista**: o nome, as tags, os blocos (`1. Ciclismo · Sweet spot · 32:00`, com o resumo:
  ERG/Manual, passos, modalidade) e os botões;
- **+ Adicionar bloco**: escolhes o desporto numa lista — **Ciclismo, Passadeira, Remo, Ginásio ou
  Descanso**. Nos três primeiros perguntas **Manual ou ERG**; no ginásio, **a modalidade** (lista).
  Abre-se **o construtor desse desporto** (o mesmo de sempre, «responsive»: o de blocos para
  ciclismo/passadeira/remo, o de força para o ginásio), com o botão **«Adicionar bloco a treino de
  Conditioning»** em baixo (no ginásio, no cabeçalho). O bloco volta para o treino, a seguir ao
  escolhido. O descanso entra logo; o tempo muda-se com ←/→ na linha (Shift: ±1 min) ou escrevendo
  minutos;
- num bloco: **Enter** edita-o no construtor do desporto (o botão diz «Atualizar bloco…»),
  **D** duplica, **Alt+↑/↓** (ou Shift+←/→) muda-o de lugar, **Del** tira; também há as linhas
  «Duplicar o bloco» e «Tirar o bloco»;
- **▶ Começar** (não precisa de guardar) e **Guardar** (Ctrl+S). Os planos antigos abrem como blocos
  (cada volta vira um bloco).

**Na sessão** cada bloco é uma volta planeada. O aviso ao centro mostra o bloco, o tempo que falta e o
**passo em curso** com o alvo (ex. `Passo 2: FTP 95–105 % · 238–263 W · 8:00`). Num bloco de
**ciclismo ERG** a app **põe a potência de cada passo no rolo** (se o rolo aceitar comandos); num
bloco Manual só mostra o alvo. O **ciclismo** passou a ser um desporto do Conditioning: há a volta
«Bicicleta», a parte por desporto e o **.fit de ciclismo** (rolo, indoor cycling), e o histórico do
ciclismo mostra o que foi feito dentro de um Conditioning.

**Revisões desta ronda.**
- *Base de dados:* **nada a fazer** — os treinos de Conditioning continuam em `lap_plans` (cada item
  leva agora o bloco completo em `cond`); sem tabelas novas.
- *Backup/import:* sem alterações (os planos já iam em «Treinos»; as opções novas em «Definições»).
- *Rebuild:* há **um módulo novo** (`perennia/ui/conditioning_builder.py`, `perennia/core/conditioning.py`)
  mas sem pacotes novos: refaz o executável com `build.sh` / `build_windows.bat` e volta a correr
  `criar_atalho_windows.bat`.
- *Segurança:* sem superfície nova; `.claude/`, `.env*`, `*.db`, `*.pem`, `*.key` no `.gitignore`;
  as passwords só por variáveis de ambiente (`PERENNIA_STRAVA_CLIENT_SECRET`, `PERENNIA_SYNC_PIN`; a
  do Garmin, desde a ronda 29, é escrita a cada sincronização); nenhum comando leva uma password; SQL com parâmetros (os poucos nomes de tabela
  montados no código são fixos).
- *Opções novas (Definições → Avançado → Sessões):* `cond_rest_default_s` (um descanso novo, 120 s) e
  `cond_gym_block_default_s` (um bloco de ginásio sem exercícios, 900 s).
- *Setas → listas:* o desporto e a modalidade do bloco escolhem-se numa lista; Manual/ERG com botões.
- *Bottlenecks:* o construtor de Conditioning lê o contexto de intensidade (FTP, limiares) uma vez por
  desporto e só refaz as durações quando os blocos mudam (antes seriam várias consultas à BD por bloco
  a cada tecla).
- *Textos:* o aviso ao centro da sessão (título e linha de baixo) passou a cortar o texto à largura da
  caixa; um teste mede o construtor de Conditioning, os construtores em modo bloco e a janela das tags
  a 1024×640 e 1280×760.

### Ronda 27: glossário das análises, rato por cima, Power BI, mapa e segmento ao vivo

**Saúde → Glossário das análises (separador novo, logo a seguir a «Análises").** Um glossário só
para as análises clínicas, com **67 componentes** de origem agrupados por categoria (hemograma,
ferro e vitaminas, açúcar no sangue, lípidos, rim, fígado e proteínas, inflamação, tiroide,
hormonas, minerais, músculo e esforço, outros): hemoglobina, hematócrito, leucócitos e cada tipo de
glóbulo branco, plaquetas, ferritina, ferro sérico, transferrina e saturação, B12, ácido fólico,
vitamina D, glicose, HbA1c, insulina, HOMA-IR, colesterol (total, HDL, LDL), triglicerídeos, Lp(a),
ApoB, creatinina, ureia, TFG, ácido úrico, AST, ALT, GGT, fosfatase alcalina, bilirrubina, albumina,
PCR, VS, homocisteína, TSH, T4/T3 livres, testosterona (total e livre), SHBG, estradiol, cortisol,
LH, FSH, prolactina, DHEA-S, IGF-1, sódio, potássio, cálcio, magnésio, fósforo, zinco, CK, LDH, PSA.

- Cada linha mostra o nome, a **descrição sumária** e, à direita, **o teu último valor** (com ▲/▼ se
  ficou fora do intervalo). **Enter** abre a **ficha**: *O que é* · *O que faz subir* · *O que faz
  descer* · *O que é bom* · *O que é mau* · *Estratégias para ficar no intervalo* — por exemplo, na
  ferritina: «muita carne vermelha, suplementos, álcool… faz subir» e «se o ferro estiver mesmo a mais,
  **doar sangue** regularmente é a forma mais eficaz de o baixar (com o médico)»; no ácido fólico:
  «legumes de folha escura e crucíferas (**brócolos**, espinafres…), leguminosas…».
- **Editar** muda o texto de um componente (o original volta com «Repor o texto original»);
  **Apagar** esconde um de origem (volta com «Repor os de origem»); **+ Novo componente** junta um
  teu. Os **nomes alternativos** (separados por vírgulas) são o que liga um componente aos nomes dos
  teus boletins — «Ferritina (Electroquimiluminiscência)», «TGO/AST», «Colesterol HDL»… já se ligam
  sozinhos (sem acentos e sem o método do laboratório entre parêntesis).
- É **informação geral** para perceberes os resultados; **não substitui o médico**. Os textos são
  escritos por mim a partir do que é consensual e não foram revistos por um médico.

**O rato por cima (descrição sumária).** Nos resultados de uma colheita (Saúde → Análises → uma
colheita), deixa o rato parado em cima de um resultado: aparece uma caixa com o **resumo** do
componente e as **estratégias** para ficar no intervalo — sem ires ao glossário. A tecla **G** num
resultado abre a ficha inteira. O mesmo aparece no editor da colheita, no catálogo de parâmetros e no
próprio glossário. (A caixa é geral: qualquer linha com descrição pode passar a tê-la.)

**Exportar para o Power BI.** *Backups e Sincronização → Exportar →* botão **Power BI** (ou
`python main.py --powerbi`, ou `--powerbi PASTA`). Grava na pasta **`data/out/powerbi`** (sempre a
mesma, reescrita a cada exportação):

| Ficheiro | Para quê |
|---|---|
| `Perennia.pbids` | **duplo clique: abre o Power BI Desktop já ligado ao Excel** |
| `Perennia_PowerBI.xlsx` | o modelo, uma folha por tabela: `Calendario`, `Desportos`, `Parametros`, `Atleta` e os factos `Sessoes` (todos os desportos e as importadas), `Voltas`, `PMC` (carga, CTL, ATL, TSB), `Curva_potencia`, `Analises` (com o componente do glossário e o estado Alto/Baixo/Normal), `Diario`, `Tensao_arterial`, `Testes`, `Segmentos`, `Series_ginasio`, `Feedback`, `Planeado` |
| `csv/` | as mesmas tabelas em CSV e as **amostras ao segundo** (`Amostras.csv`) |
| `Perennia_Medidas_DAX.txt` | medidas prontas a colar (horas, TSS por semana, CTL/ATL/TSB, % fora do intervalo, último valor…) e as ligações entre tabelas |
| `Perennia_Amostras.pq` | a consulta Power Query para as amostras |
| `LEIA-ME.txt` | os passos e as linhas de cada tabela |

As tabelas ligam-se pelas colunas com o mesmo nome (`Data`, `Desporto`, `SessaoID`, `ParametroID`):
o Power BI cria as ligações sozinho. Monta o relatório uma vez, guarda o `.pbix` onde quiseres e,
depois de cada exportação nova, carrega em **Atualizar**. *Porque não um `.pbix` pronto?* O `.pbix`
guarda o modelo num formato binário que só o Power BI Desktop escreve — a Perennia entrega o modelo
pronto a ligar. As credenciais nunca entram.

**Mapa da rota na sessão.** Numa sessão de ciclismo com uma rota (.gpx) — passeio livre ou treino com
rota — aparece o **mapa** (a rota vista de cima): a parte feita a azul, os **segmentos a vermelho**, o
início a verde e **tu** (ponto rosa com a seta no sentido em que vais). **M** mostra/esconde (fica
lembrado). Também se põe onde quiseres em *Definições → Desportos → Ciclismo → Disposição dos painéis*
(painel «Mapa da rota»).

**Segmento ao vivo.** Ao entrares num segmento (Strava ou Perennia), aparece ao centro um painel com:
- a **altimetria do segmento** (cores do declive) e três marcas: **KOM a vermelho**, **o teu melhor a
  azul** e **tu agora a rosa** — onde cada um estaria **ao mesmo tempo** desde a entrada;
- ao lado, a **tabela**: o tempo de cada um (o teu é a projeção ao ritmo de agora), **Δ** — quanto
  estás atrás (+, vermelho) ou à frente (−, verde) de cada um **no mesmo ponto** — e os **W/kg**;
- **o teu melhor**: se foi feito aqui, numa sessão com amostras, a posição e os W/kg são os
  **verdadeiros** desse dia; senão (um PR do Strava) são **estimados** pela física do segmento (≈);
- **o KOM**: só se sabe o tempo; a posição é estimada pela física (acompanha as rampas) e os W/kg
  aparecem como **≈ os necessários com o teu peso e a tua bicicleta** para esse tempo — não os do dono
  do KOM. À saída do segmento o painel desaparece; o tempo fica nos esforços como sempre.

### Ronda 28: o guia da passadeira manual

Para passadeiras **sem ligação** à Perennia (por exemplo a NordicTrack T 7.0 de 2010, NETL81810.0,
que só tem os botões ▲/▼ de velocidade e de inclinação e o leitor de cartões iFit): num **treino de
corrida por blocos**, a Perennia diz-te o que carregar.

- Ao meio do ecrã aparece o cartão **Passadeira**. No princípio diz **«Põe a passadeira em 8,4 km/h ·
  0,0 %»**. Durante o bloco mostra o que está em vigor e o que vem a seguir.
- **Antes de cada mudança** (por omissão 10 s antes), o cartão fica amarelo e conta:
  **«DAQUI A 8 s · 12,6 km/h · 0,0 %»** e, grande, **«▲ velocidade ×42»**. Toca **um bip** quando o
  aviso começa. A partir de 10 toques lembra que podes manter o botão carregado.
- **No momento da mudança** fica verde, **«AGORA»**, durante 8 s, com os mesmos toques.
- Entre dois blocos iguais não diz nada.
- A velocidade de cada bloco vem do construtor (treinos manuais de passadeira) ou, num treino por
  ritmo, do ritmo do bloco (a meio do intervalo), arredondado ao passo da tua passadeira. A sessão
  conta a distância com essa velocidade.
- Em *Definições → Desportos → Corrida → Sessões Não ERG*:
  - **Passo da velocidade**: quanto sobe a velocidade a cada toque (0,1 · 0,2 · 0,5 · 1 km/h; a T 7.0
    sobe 0,1). Junta-se ao **Passo da inclinação** que já existia.
  - **Aviso antes de cada mudança**: de 3 a 30 s.
- Com uma passadeira que a Perennia comanda (hoje só a SEM HARDWARE) o cartão não aparece, porque
  ela muda sozinha.

### Ronda 29: tudo numa pasta `data/`, o GarminDB sem palavra-passe guardada e o `perennia_setup`

- **Uma pasta para tudo: `data/`**, dentro da pasta do projeto: `data/in/<categoria>` para o que
  queres importar, `data/out/<categoria>` para o que a Perennia grava, `data/garmin` para o GarminDB e
  a base em `data/perennia.db`. Cada módulo lê e grava na sua pasta. As listas de importação **só
  procuram na pasta `data/in` certa** (já não em Transferências, Documentos ou Ambiente de trabalho);
  arrastar para a janela funciona de qualquer sítio. Ver a secção 8.
- **Backups como o resto:** exportar → `data/out/backups`; repor → só o que está em `data/in/backups`.
- **As pastas deixaram de se configurar:** Definições → Pastas mostra onde fica cada coisa.
- **Os dados das versões anteriores são copiados** para `data/` na primeira vez (os originais ficam).
- **GarminDB:** a configuração e as bases em `data/garmin`; **a palavra-passe é pedida a cada
  sincronização e não fica guardada em lado nenhum** (ver «Sincronização (GarminDB)»). O primeiro
  login (o código MFA) faz-se no `perennia_setup` ou com `python main.py --garmin-login`.
- **`perennia_setup`** (`.bat` no Windows, `.sh` no macOS/Linux): instala e prepara tudo num computador
  novo — ver a secção 2 e «Dar a Perennia a um amigo» (secção 7).
- Linha de comandos: `--setup` (com `--sem-perguntas`), `--garmin-login [E-MAIL]`; os destinos por
  omissão de `--backup`, `--csv-modelo/--csv-exportar`, `--plano-modelo/--plano-exportar`,
  `--adhoc-exportar` e `--powerbi` passaram para a pasta `data/out` respetiva.

### Ronda 30: o impacto de um treino por potência (plano e feito)

**No construtor, logo ao criar o treino**, à direita do gráfico aparece o painel **Impacto do
treino** (numa janela com pelo menos 1100 px de largura; mais estreita, fica no subtítulo como
antes), que acompanha cada mudança nos blocos:

- o **IF** (grande) e a **TSS** e a duração. O IF calcula-se como o de uma sessão: pela **potência
  normalizada (NP) do perfil do treino**, segundo a segundo (as rampas sobem aos poucos) — por isso
  um treino de intervalos tem um IF maior do que a média dos blocos, como no TrainerRoad;
- o **efeito em cada sistema do desporto**, de 0 a 5 (como o *Training Effect*: 0–0,9 sem efeito,
  1–1,9 pouco, 2–2,9 mantém, 3–3,9 melhora, 4–4,9 melhora muito, 5 excessivo), com uma barra na cor
  da zona: **Resistência** (Z2), **Tempo** (Z3), **Limiar** (Z4), **VO2máx** (Z5), **Anaeróbio** (Z6)
  e **Sprint** (Z7). O tempo em cada zona dá minutos a cada sistema (Z3 também conta um pouco para a
  Resistência, Z4 para o Tempo…), e o efeito satura: `5 · (1 − e^(−minutos ÷ referência))`, com a
  referência de cada sistema (90 min de Resistência, 40 de Tempo, 25 de Limiar, 12 de VO2máx, 5 de
  Anaeróbio, 1,5 de Sprint dão ≈ 3,2, «melhora»). O sistema principal fica a azul;
- a **característica do teu perfil** que o treino puxa (no ciclismo: Sprint 5 s, Anaeróbio 1 min,
  VO2máx 5 min, Limiar/FTP — ver «Perfil por desporto») com o teu nível de agora, e **★ o teu ponto
  fraco** quando o treino trabalha a duração mais fraca do teu perfil;
- o **impacto no índice de longevidade**: quanto sobe num mês (e numa semana, em três meses) se o
  fizeres hoje, e os eixos onde mais mexe.

Os **blocos livres de sprint** (por exemplo «SPRINT! Tudo durante 15 s», sem alvo) passaram a contar
como esforço máximo (≈ 200 % da FTP, Z7) em vez de 50 %: um bloco livre até 30 s, ou que diga
«sprint», «tudo», «a fundo» ou «máximo». Isto vale para o IF, a TSS, as zonas e a longevidade.

O cabeçalho do construtor (Tipo, Tags, Nome, Objetivo) passou a uma grelha 2 × 2: já não fica por
baixo da paleta dos blocos.

**No fim da sessão desse treino** (ciclismo e remo, com potência), o resumo e a **Análise → Geral**
mostram:

- a linha **IF feito · alvo** (por exemplo «0,86 · 0,89 — abaixo do alvo (−0,03) · 97 % do alvo»;
  dentro de ±0,03 é «no alvo»), e o **Foco do treino** (o sistema principal: feito / plano);
- o painel **Treino: feito vs plano** (no resumo do ciclismo fica no lugar da classificação): o IF
  feito, o alvo, a percentagem e o veredicto a cores; a TSS feita e a planeada; cada sistema com a
  **barra do plano a laranja por baixo da barra do que fizeste** (e um traço onde o plano acaba); e a
  longevidade feita e planeada (num mês, numa semana, em três meses);
- o radar **O que treinou** com o polígono do plano (a laranja) sobreposto ao do que a sessão fez (a
  azul), e a linha **Longevidade** com o valor do plano à frente.

O plano é o treino como estava quando a sessão começou (a cópia que a sessão guarda), e o impacto do
plano no índice mede-se no mesmo dia e contra a mesma base da sessão, para comparar de igual para
igual. Uma sessão livre (sem treino), a corrida e a natação não têm esta comparação.

### Ronda 31: o impacto do treino também na ficha do treino

O painel **Impacto do treino** (IF, TSS, o efeito em cada sistema do desporto, a característica do
perfil que o treino puxa e o impacto no índice de longevidade — ver a ronda 30) aparece agora também
na **ficha do treino**: o ecrã dos detalhes que se abre ao escolher um treino da lista (ciclismo,
remo, corrida e natação; também a partir do calendário). Fica no canto superior direito do cartão,
ao lado do título e do objetivo, e o gráfico dos blocos passa para baixo dele. Os números são os
mesmos do construtor; se editares o treino, ao voltares à ficha o painel já mostra o treino novo.
O ginásio não tem este painel (não tem zonas de potência). Numa janela estreita (cartão com menos de
900 px) o painel não aparece.

A **TSS e a intensidade** escritas na ficha («bicicleta indoor · 1,0 h · TSS ≈ 80», «Intensidade
dura…») passaram a ser as do painel e do construtor (pela NP do perfil do treino). E um bloco exatamente
no limite de uma zona (por exemplo 105 %) conta agora para o mesmo eixo da longevidade que a zona
mostra (Z4, Limiar), como no resto da aplicação.

### Ronda 32: o GarminDB que funciona (o erro «field_enums»)

O `fitfile` 2.0 (16/11/2026) partiu o GarminDB 3.x (`AttributeError: module 'fitfile' has no
attribute 'field_enums'`) e o login antigo do GarminDB 3.x deixou de entrar. A solução é o
**GarminDB 4 com o Python 3.12+** — ver «Sincronização (GarminDB)»:

- os **Requisitos** do separador GarminDB verificam as versões (Python, GarminDB e fitfile do Python
  da Perennia) e bloqueiam a sincronização com uma explicação, em vez de um erro do GarminDB;
- o botão **Atualizar o GarminDB** (ou **Instalar o GarminDB**, se faltar) instala o GarminDB 4 no
  `.venv`, com o relato no ecrã;
- os erros típicos explicam-se em português: «field_enums», «No module named 'garmindb'» (instalado
  noutro Python) e «garth» (login antigo);
- o `perennia_setup` escolhe o Python mais recente (3.12+), troca um `.venv` antigo (guardado em
  `.venv-antigo`), instala `garmindb>=4` e, se o GarminDB que lá estiver for incompatível, pergunta se
  o atualiza; com o Python 3.11 já não instala o GarminDB;
- a Perennia procura primeiro o `garmindb_cli.py` do seu próprio Python (o `.venv`), e só depois o
  PATH.

### Ronda 33: a Perennia aberta com o Python errado

Pelo `Perennia.bat` a sincronização funcionava, mas com `python main.py` na linha de comandos dava
«Não encontrei o programa do GarminDB». A causa: esse `python` era o do sistema (3.11), não o do
`.venv` do projeto (3.13), que é onde o GarminDB 4 está instalado. Agora a Perennia diz isso
claramente:

- **ao abrir**: se existe um `.venv` no projeto e a Perennia não está a correr com ele, aparece um
  aviso com o Python em uso e o comando certo (`<projeto>\.venv\Scripts\python.exe main.py`);
- **Sincronização → GarminDB**: a linha **Estado** mostra com que Python a Perennia está a correr
  («Python 3.13.17 (.venv)» ou «Python 3.11.8 (C:\…\python.exe)»), e os **Requisitos** mostram
  «A Perennia está a correr com outro Python…». A correção indicada é o Perennia.bat, o atalho, o
  comando com o Python do `.venv` ou o interpretador do PyCharm;
- **Só importar / Sincronizar agora** sem GarminDB explicam a causa verdadeira (outro Python, ou um
  Python anterior ao 3.12), em vez de mandarem instalar o GarminDB;
- as dicas de instalação dizem `pip install "garmindb>=4"` (Python 3.12+), já não
  `pip install garmindb`.

Como abrir pela linha de comandos com o `.venv`: secção 4. **Base de dados:** sem alterações.

### Ronda 34: a sincronização em segundo plano

**O que acontecia antes:** a sincronização pertencia ao ecrã de Sincronização. Ao ir ver o
calendário a meio, o GarminDB **não era abortado**: continuava a correr, mas fora de vista. O
resultado nunca era mostrado e, ao voltar, o ecrã parecia parado e deixava começar outra
sincronização por cima. Para saberes se uma dessas acabou, vê a data em **Estado** (separador
GarminDB): é a hora a que a importação para a Perennia terminou.

**Agora a sincronização pertence à aplicação:**

- **Continua quando mudas de ecrã.** Podes ir ao calendário, às estatísticas ou começar um treino.
  Não fica tudo bloqueado, porque uma primeira sincronização de «todo o histórico» pode demorar
  horas.
- **Vê-se no topo, ao lado de «Perennia»:** `● GarminDB · 03:12` (o ponto pulsa enquanto corre),
  depois `✓ GarminDB` ou `✗ GarminDB · falhou`. Um `✓` sai sozinho ao fim de 2 minutos.
- **Clicar no indicador** abre uma janela com os passos e o que o GarminDB vai dizendo, ao vivo:
  - **Fechar** — a sincronização continua;
  - **Ver na Sincronização** — abre o separador GarminDB;
  - **Parar** — pede confirmação e interrompe o GarminDB. O que já foi descarregado fica, e a
    próxima sincronização continua daí.
- **O resultado aparece onde estiveres** («Sincronizado: … valores · … atividades»). Ao voltares
  ao separador GarminDB, o relato está lá.
- **Só uma de cada vez.** «Sincronizar agora», «Só importar», «Atualizar o GarminDB» e «Cópia/
  Reconstruir as bases» dizem «Já está a decorrer…» e onde ver o progresso.
- **Repor um backup** espera que a sincronização acabe (ela está a escrever na base de dados).
- **Sair** (Desligar ou fechar a janela) com uma sincronização a decorrer pergunta antes: *Não,
  continuar* · *Ver o progresso* · *Parar e sair*. Ao sair, o GarminDB é parado e a Perennia
  espera que ele acabe, para apagar o ficheiro temporário com a palavra-passe.
- **Ao abrir**, a Perennia apaga o que uma sincronização interrompida (um corte de luz, a
  aplicação a ir abaixo) possa ter deixado: as pastas `perennia-garmin-*` com a palavra-passe em
  `data/garmin/config` e a referência a elas na configuração.
- A sincronização usa a **sua própria ligação** à base de dados. Assim, andar pela Perennia
  enquanto ela importa não mistura as escritas.
- **Barra do topo numa janela estreita:** a pesquisa encolhe, «Backups e Sincronização» passa a
  «Backups» e a data fica curta (`27/11 · 10:15`), para «Perennia» e o indicador caberem.

**Base de dados:** sem alterações (o relato e o último resultado ficam em memória, na aplicação).

### Ronda 35: todas as sincronizações funcionam da mesma maneira

O que a ronda 34 fez para o GarminDB vale agora para **tudo o que é sincronização**:

| Onde | O que corre em segundo plano | No topo |
|---|---|---|
| Sincronização → GarminDB | Sincronizar agora, **Só importar**, Atualizar o GarminDB, Cópia/Reconstruir as bases | `GarminDB` |
| HRV4Training, Análises, TrainingPeaks, Histórico | importar um ficheiro | o nome do separador |
| Histórico | ver/aplicar as regras de normalização | `Histórico` |
| Saúde | descarregar o modelo, exportar o diário, importar um .csv | `Saúde` |
| CSV | importar um .csv; na janela de um conjunto: modelo, exportar, importar | `CSV` |
| Upload manual | «Fazer upload» (também ao arrastar um .fit para a janela) | `Upload manual` |
| Wi-Fi | **Enviar** e **Receber** | `Wi-Fi` |
| Strava | importar segmentos (IDs, favoritos, atualizar a biblioteca), atualizar os segmentos de uma rota ou um segmento | `Strava` |

- **Mesmo o que leva um segundo fica à vista:** no topo aparece `✓ HRV4Training` (ou `✗ … ·
  falhou`). A mensagem diz de onde veio («HRV4Training: 2 valores em 2 dias»), e um clique no
  indicador mostra os passos e o resultado. Um `✓` sai sozinho ao fim de 2 minutos; um `✗` fica
  até carregares em **OK**.
- **Uma de cada tipo ao mesmo tempo.** Podes importar um .csv da Saúde enquanto o GarminDB
  descarrega. Uma segunda do mesmo tipo é recusada com «Já está a decorrer…». O indicador mostra
  a mais recente a correr e `+1` se houver outra; a janela **Sincronizações** mostra todas, cada
  uma com o seu **Parar**.
- **Wi-Fi — Receber:** a escuta continua se saíres do ecrã. O endereço, a porta e o PIN ficam na
  janela das sincronizações. Pára quando chegar o envio, quando o PIN caducar ou em **Parar de
  receber**. Os dados recebidos são repostos em segundo plano, com cópia de segurança antes.
- **Sair** com sincronizações a decorrer pergunta antes («2 sincronizações a decorrer»). **Repor um
  backup** espera que todas acabem.
- Cada sincronização usa a sua própria ligação à base de dados.
- **Fica de fora (de propósito):** a procura de segmentos do Strava ao preparar uma sessão. Faz
  parte do arranque da sessão, e o aviso de erro decide se a sessão começa sem Strava.

**Base de dados:** sem alterações.

### Ronda 36: o calendário com todas as atividades, e o pormenor dos .fit do Garmin

**O calendário mostra tudo o que fizeste:** as sessões feitas na Perennia e as importadas
(GarminDB, TrainingPeaks, histórico do Strava ou do Garmin Connect, upload manual).

- Cada atividade aparece no seu dia, com a cor do desporto, e entra nos totais da semana
  (tempo, km, carga).
- No dia, a linha diz de onde veio («importada de Garmin»). Enter abre a **ficha da atividade
  importada**: origem, desporto, início, tempo, distância, subida, FC, potência média e
  normalizada, IF, TSS, carga do Garmin, calorias e o ficheiro .fit.
- A mesma ficha abre-se no **Histórico** de cada desporto (as linhas «Importadas» já não são só
  de leitura).
- **Sem duplicados:** se a mesma atividade foi feita na Perennia (mesmo dia e desporto, duração a
  ±25 %), só aparece a da Perennia. É a mesma regra da forma e da fadiga.

**A TSS das atividades do Garmin:** não é preciso nenhum .zip. Ao descarregar as atividades, o
GarminDB guarda o **.fit de cada uma** em `data/garmin/bases/FitFiles/Activities`, com o nome a
começar pelo número da atividade. Depois de importar o resumo, a Perennia lê o .fit de cada
atividade nova e guarda:

- a **potência média e normalizada (NP)**;
- a **TSS e o IF** do próprio relógio ou ciclocomputador. Se o aparelho não os calcula mas há
  potência, calcula-os pelo teu FTP: `TSS = s × NP × IF / (FTP × 3600) × 100`.

Sem os dados de que a fórmula precisa não há carga (ronda 37: já não se usa a FC como
substituto). Cada .fit lê-se só uma vez. O relato da sincronização tem o passo «A ler os .fit das
atividades (potência, TSS, IF)» com quantas ganharam pormenor.

Para as atividades que já tinhas importado, faz **«Só importar»** com o período «Todo o
histórico»: os .fit que já estão na pasta do GarminDB são lidos nessa altura.

**Base de dados:** nova coluna `synced_activities.fit_file` (o .fit lido; criada sozinha ao
abrir, sem migração manual).

### Ronda 37: métricas como o TrainingPeaks, relatório das sincronizações, análise das importadas

**A sincronização de 1 h que acabou em erro:** o limite de tempo de uma sincronização era de 3600 s
(1 h). Ao fim de uma hora o GarminDB era parado — a meio do descarregar de «Todo o histórico» — e
nada chegava a ser importado. Agora o limite por omissão é **0 = sem limite** (opção
`garmin_sync_timeout_s`).

**O relatório de cada sincronização** fica em `data/out/sincronizacoes/` (um .txt por corrida,
de todas: GarminDB, ficheiros, CSV, Wi-Fi, Strava…): o início e o fim, o resultado, os passos e
**tudo o que o GarminDB escreveu**. Se falhar, a mensagem diz o motivo e onde ficou o relatório. A
palavra-passe nunca aparece (o GarminDB não a escreve, e qualquer «password» é tapada).

**Métricas de treino como o TrainingPeaks** (`perennia/core/tss.py`):

| Desporto | Métrica | Fórmula | Precisa de |
|---|---|---|---|
| Ciclismo, remo | TSS | `s × NP × IF / (FTP × 3600) × 100`, IF = NP / FTP; NP = média móvel de 30 s à 4.ª, média, raiz 4.ª | potência |
| Corrida | rTSS | `h × IF² × 100`, IF = NGP / ritmo de limiar (NGP pela inclinação, Minetti) | ritmo gravado (≥ 30 amostras) |
| Natação | sTSS | `h × IF³ × 100`, IF = velocidade / CSS | distância e tempo |
| Todas | CTL / ATL / TSB | + (TSS − CTL) / 42, / 7; TSB = CTL − ATL de ontem | TSS |

**Sem os dados, não se calcula** — não se substitui pela FC nem pelo ritmo médio. Uma corrida
sem ritmo gravado, um remo sem potência ou uma atividade importada sem TSS ficam **sem carga**. O
ginásio mantém a sua carga própria (FC ou RPE da sessão), que não é uma métrica do TrainingPeaks.
As atividades importadas ganham a TSS do ficheiro; senão, a do .fit (potência → TSS, ritmo e
inclinação → rTSS) ou da distância (natação → sTSS), com os teus limiares.

**Análise automática das importadas:** cada atividade nova (GarminDB, TrainingPeaks, histórico,
upload manual) é analisada logo — a mesma análise das sessões (sem o teu feedback). Também entra
no **índice de longevidade**, pelo tempo em cada zona de potência ou de FC lido do .fit (ou das
zonas do TrainingPeaks). A ficha da atividade mostra a análise, e Enter abre um texto comprido
inteiro.

**Reavaliar todos os treinos** (Sincronização → GarminDB e → Histórico): volta a calcular a
carga com estas fórmulas, tira as cargas feitas por substituição, lê os .fit do Garmin outra
vez e refaz a análise automática de todas as sessões (as da Perennia e as importadas). O teu
feedback fica. Corre em segundo plano.

**TrainingPeaks — o que vem escrito entra:** `WorkoutDescription` (descrição) e `CoachComments`
(comentários do treinador) ficam na atividade; `AthleteComments` (o comentário do pós-treino),
`Rpe` e `Feeling` (0–10 → 1–5) entram no **feedback** da sessão; `HRZone1..10Minutes` e
`PWRZone1..10Minutes` dão o tempo em cada zona.

**Bottlenecks corrigidos:**
- o separador GarminDB procurava o programa do GarminDB 7 vezes e lia as versões instaladas a
  cada redesenho — e redesenhava a cada linha que o GarminDB escrevia. Agora há uma cache de 5 s
  e redesenha no máximo 4× por segundo (fica fluido durante horas de sincronização);
- medido com 2000 atividades importadas: índice de longevidade 0,02 s, mês do calendário 0,02 s,
  forma (365 dias) 0,01 s, análise das 2000 de uma vez 1 s.

**Segurança:** ver «Segurança» na secção 10.

**Base de dados:** colunas novas em `synced_activities` — `tss_source`, `hr_zone_s`,
`power_zone_s`, `description`, `coach_comments`, `athlete_comments` — e linhas novas em
`session_feedback` com `kind = 'imported'`. Tudo criado sozinho ao abrir a Perennia (não há nada
a fazer). Descrição de todas as tabelas: **[DB.md](DB.md)**.

### Ronda 38: notas do treinador (pré-treino) em todos os treinos

Como no TrainingPeaks, cada treino tem agora **duas coisas escritas, separadas**:

- **Objetivo do treino:** o que o treino desenvolve («Subir o teto aeróbio…»). Já existia.
- **Notas do treinador (pré-treino):** o que ler antes de o fazer — alimentação, aquecimento,
  cuidados, como encarar cada parte («Come 2 h antes · se as pernas pesarem, corta 1 série»).
  Escrevem-se numa janela de várias linhas (Enter muda de linha), até 2000 caracteres (opção
  `workout_notes_max`).

Onde:
| Construtor | Onde estão as notas |
|---|---|
| Ciclismo, remo, corrida, natação (construtor de blocos) | em cima, ao lado do objetivo: **Nome · Objetivo · Notas do treinador** na 1.ª linha, **Tipo · Tags** na 2.ª |
| Ginásio (editar o plano) | por baixo da descrição |
| Conditioning | por baixo das tags |

- **Na ficha do treino** (o ecrã antes de começar), as notas aparecem por baixo do objetivo, até 4
  linhas. O botão **Notas do treinador** abre-as inteiras.
- **Cada sessão guarda a cópia do treino** como foi feito, e as notas vão com ela (como o
  objetivo).
- Gravam-se com **Guardar**: sair com notas por gravar pergunta antes, como o resto.
- Com pouca altura (janela 1280×720), o painel «Impacto do treino» do construtor já não deixa
  as últimas linhas saírem da caixa. A longevidade passa para o subtítulo.

**Base de dados:** coluna nova `workout_goals.notes`, criada sozinha ao abrir (nada a fazer).
Os backups levam-na com os Treinos.

### Ronda 39: listas com páginas, calendário por desporto, importados na mesma vista, apagar treinos

**Listas: mudar de página sem percorrer tudo.** Quando uma lista não cabe no ecrã (nem em
colunas), aparece em baixo, **sempre no mesmo sítio — logo à direita do «Voltar»** —
**◀ Página 1 de 4 ▶**. Um clique em ◀/▶ muda de página; no teclado, **Ctrl+↓ / Ctrl+↑** (ou
Ctrl+PgDn / Ctrl+PgUp). Vale para todas as listas (menus, Lista de treinos, Histórico, janelas).
Os botões da direita, se não couberem, encolhem (com «…») em vez de passarem por cima.

**GarminDB → «Só importar».** O botão ficava desligado quando ainda não havia bases do GarminDB
(`data/garmin/bases/DBs/garmin.db` / `garmin_activities.db`), e clicar não fazia nada. Agora
está sempre ligado e diz o que se passa:
- sem bases: «Não há nada para importar… usa primeiro **Sincronizar agora**» (o «Só importar» lê
  o que o GarminDB **já descarregou**, não vai ao Garmin Connect);
- sem o GarminDB instalado: diz porquê (como antes);
- sem nada de novo no período: «Nada de novo para importar».

**Calendário.**
- **Cores por desporto** no traço de cada treino, com **legenda** ao lado do mês. Por omissão:
  ciclismo **preto**, corrida **vermelho**, natação **azul**, remo **verde**, ginásio **roxo**,
  outros **cinzento**. Mudam-se em **Definições → Avançado → Aspeto** («Calendário: cor de …»),
  escolhendo de uma lista de 12 cores com nome. *Nota honesta:* o esquema exato da app Garmin
  Connect não está documentado publicamente e não o pude confirmar sem internet — por isso as
  cores são as que pediste e ficam à tua escolha.
- **Coluna «Semana»:** duração total, **Forma (TSB) · CTL · ATL** no fim da semana e o **tempo
  por desporto** (com a cor de cada um). Se não couberem todos, os que sobram juntam-se numa
  linha («+2: Remo 50 min · Natação 42 min»). A forma é sempre a de todos os treinos.
- **Filtro por desporto:** o botão **Desporto: todos ▾** (ou a tecla **D**) — o calendário (e o
  dia aberto) passa a mostrar só esse desporto.

**Treinos importados: a mesma vista.** Uma atividade importada (GarminDB, .fit manual,
TrainingPeaks .zip/.csv, histórico) abre **na mesma análise das sessões da Perennia**: Geral ·
Feedback · Análise do treino · Infográficos. Continua marcada como importada (o «Tipo de sessão»
diz «Importada» e a origem aparece), mas **dá para analisar e preencher o feedback** como as
outras. Os infográficos usam o .fit, quando ele está cá (o GarminDB descarrega-o).

**Etiqueta da origem.** Cada importada leva as etiquetas `Imported`, a da origem (`Garmin`,
`Garmin Connect`, `TrainingPeaks`, `Strava`, `Upload`) e a do desporto — como a `Perennia` das
sessões feitas cá. Põem-se depois de cada importação e, nas que já existiam, ao abrir a Perennia.
Servem para filtrar na Análise AdHoc.

**Histórico de cada desporto: Calendário ou Lista.** O separador **Histórico** abre agora o
**Calendário** (só com os treinos desse desporto, com a coluna da semana). **☰ Lista** (ou a
tecla **L**) passa para a lista, com a mudança de página em baixo; **Calendário** (ou **C**)
volta. A vista ao abrir é uma opção (`history_default_view`). Os importados (GarminDB, .fit,
TrainingPeaks) já estão na base principal da Perennia e aparecem nas duas vistas.

**Ginásio: Lista de treinos por modalidade.** Os treinos criados aparecem separados por
modalidade (Força, HIIT, Isométrico, Mobilidade, Kettlebell, Calisténicos…), cada uma com o seu
título e quantos tem. **Modalidade ▾** mostra só uma. Com muitos treinos, a lista passa de página.

**Apagar treinos (todos os desportos), na Lista de treinos.**
- Um: escolhe-o e carrega em **Del** (pergunta antes).
- Vários: **Apagar em bulk** → cada treino ganha uma caixa ☐ (Enter ou clique marca; o que estava
  escolhido já vem marcado) → **Marcar a página** marca/desmarca a página à vista → **Apagar N**
  (pergunta antes). **Cancelar** ou Esc saem sem apagar.
- Como antes, as sessões já feitas guardam a sua cópia do treino: o histórico não perde nada. No
  ginásio, um treino com sessões fica escondido; um sem sessões sai de vez.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas: as etiquetas vão para a tabela
`session_tags` (que já existia) e as opções novas para `settings`. Os backups já as levam
(etiquetas com os Treinos/Sessões, opções com as «Definições»).

### Ronda 61: o tradutor de treinos de resistência (texto → blocos do ciclismo, da corrida, do remo e da natação)

O tradutor da ronda 59 só fazia treinos do ginásio. Agora também traduz **treinos de
resistência**: escreve-se ou cola-se o treino («Aquecimento 10 min, 5x4 min a 105 % FTP rec
3 min, retorno à calma 10 min») e a Perennia monta os **blocos do construtor** — com as
repetições desdobradas, as recuperações, as rampas e os alvos na escala do desporto. Abre-se:

- **Ciclismo → Lista de treinos → Tradutor de treinos**;
- **Corrida**, **Natação** e **Remo** → Lista de treinos → **Tradutor de treinos**.

**O ecrã:**

- **Texto do treino** (a mesma janela de escrever: Enter muda de linha, Ctrl+V cola) e
  **Colar da área de transferência**;
- **Desporto ▾** — ciclismo, corrida, remo ou natação (os limiares de cada um: FTP, ritmo de
  limiar, CSS, FTP do remo). Se o texto parecer de outro desporto («/km», «/100 m», «spm»…),
  aparece **«O texto parece de corrida»** — Enter muda;
- **Tipo ▾** (ERG ou Manual; no remo também ERG Adaptativo) e **Vista ▾** (zonas de potência,
  ritmo, FC, RPE) — **Automático** escolhe pelos alvos que o texto usa (watts e % FTP → ERG por
  potência; FC ou RPE → Manual; ritmos → Ritmo);
- **Ver um exemplo** (com o texto vazio) — um treino do desporto com o que o tradutor percebe;
- **Resultado** — cada treino com a duração total e a carga (TSS no ciclismo), o nome (Enter
  muda), a descrição, e a estrutura: as repetições («5 ×  4:00 · rec 3:00»), por baixo os blocos
  de cada uma e a **recuperação entre repetições**, cada bloco com a duração e o alvo na vista
  escolhida («105 % · 262 W», «4:00 /km», «1:45 /100 m», «150 bpm») e a cadência, a voga, a
  resistência, a velocidade e a inclinação. Depois os **Avisos** e as **Linhas que não percebi**;
- em baixo: **Abrir no construtor** (o construtor por blocos já preenchido, por guardar) e
  **Guardar na lista**; com vários treinos («Dia 1 / Dia 2»): **Guardar os N treinos** e, em
  cada um, **Abrir este no construtor**.

**O que percebe** (português e inglês, com ou sem acentos):

| Escreves | Fica |
|---|---|
| `10 min` · `1:30` · `45''` · `2'` · `1h30` · `90 s` | um bloco por tempo |
| `400 m` · `1,5 km` · `5k` · `10x100` (natação, corrida e remo: o número no início é em metros) | um bloco por distância (no ciclismo passa a tempo, com aviso «≈ 20 km») |
| `5x4 min` · `4 x 2000 m` · `1 min forte x 5` · `5 vezes 3 min` · `3 séries de 5x1 min` · `Tabata 8x20/10` | repetições (também umas dentro de outras) |
| `3x (5 min Z4 / 2 min Z1)` · `3x:` com as linhas por baixo · `Repetir 2x` (repete o que vem antes) | um grupo que se repete |
| `rec 3 min` · `com 2 min de recuperação` · `/ 90''` · `r 60 s` · `200 m trote` · `2 min parado` | a recuperação entre as repetições |
| `5x 1 min forte, 1 min fácil` | o pedaço fácil a seguir é a recuperação (se for mais leve e não muito mais comprido) |
| `5 min entre séries` · `entre blocos` | a pausa entre as séries de um grupo |
| `8x30/30` · `10x 40''/20''` | trabalho / recuperação (sem unidade: segundos; até 5, minutos) |
| `105 % FTP` · `90 %` · `250 W` · `200-220 W` | % do limiar (no ciclismo e no remo) |
| `Z2` · `zona 4` · `Z3-Z4` | a zona (o meio, o início ou o fim — opção) |
| `4:00/km` · `4:00-4:10/km` · `@ 3:30` · `ritmo 4:20` · `12 km/h` · `400 m em 1:30` | ritmo (corrida) |
| `1:45/100 m` · `10x100 m @ 1:50` · `saída a cada 2:00` | ritmo e **saída** (natação): a saída dá a recuperação; sem ritmo escrito, nada-se ~90 % da saída |
| `2:00/500 m` · `24 spm` · `r20` · `voga 28` · `resistência 6` | ritmo, voga e resistência (remo) |
| `150 bpm` · `FC 140-150` · `80 % FC` · `85 % FCmáx` · `RPE 7` | FC (pela LTHR) e RPE |
| `fácil`, `sweet spot`, `tempo`, `limiar`, `VO2`, `forte`, `muito forte`, `ritmo de 5k / 10k / meia / maratona`, `trote`, `solto` | a intensidade dessas palavras (e as tuas, na opção «Palavras de intensidade») |
| `sprint` · `a fundo` · `máximo` · `free ride` · `livre` (na natação, «livre» é o estilo) | um bloco livre (um sprint curto conta como esforço máximo) |
| `90-95 %` | o meio (com a tolerância ± 2,5 %), o mínimo ou o máximo — opção |
| `de 50 % a 75 %` · `50→75 %` · `rampa 10 min 55-75 %` · `Aquecimento 10 min 50-75 %` | uma **rampa** (no retorno à calma, desce) |
| `90 rpm` · `85-95 rpm` (ciclismo) · `2 % inclinação` (corrida) | cadência alvo, inclinação |
| `5 min Z2 2 min Z3 3 min Z4` (sem vírgulas) | um bloco por pedaço («400 m em 1:30» e «1 min 30 s» ficam um só) |
| `, 95 rpm` · `, a 105 %` · `, voga 24` (sem duração, depois de uma vírgula) | aplica-se ao trabalho do pedaço de antes |
| `Aquecimento:` · `Principal:` · `Retorno à calma:` (sozinhos numa linha) | o tipo dos blocos das linhas seguintes |
| `Dia 1` · `Treino A` | treinos à parte (opção) |
| `Objetivo: …` · `Notas: …` | a descrição do treino |
| a primeira linha sem duração | o nome do treino |

O que sobra de cada pedaço («Sweet spot», «Pernas», «Costas», «Pull buoy») fica na **mensagem do
bloco**, que aparece na sessão. Uma recuperação comprida sozinha («Dia 3: 45 min recuperação
ativa») é um bloco de trabalho, não um descanso.

**Opções novas** (Definições → Avançado → «Tradutor de treinos · resistência»):

| Opção | Por omissão | O que faz |
|---|---|---|
| `translator_end_warmup_pct` — Aquecimento sem alvo | 60 % | % do limiar quando o texto só diz «10 min de aquecimento» |
| `translator_end_cooldown_pct` — Retorno à calma sem alvo | 55 % | idem para o retorno à calma |
| `translator_end_rest_pct` — Recuperação sem alvo | 50 % | «rec 3 min», «/ 90 s», «parado» |
| `translator_end_work_pct` — Trabalho sem alvo | 75 % | um bloco com duração mas sem alvo («fartlek 30 min») |
| `translator_end_zone_point` — Uma zona («Z3») fica | o meio da zona | o meio, o início ou o fim |
| `translator_end_range` — Um intervalo («90-95 %») fica | o meio, com a tolerância | o meio, o mínimo ou o máximo |
| `translator_end_warm_ramp` — No aquecimento e no retorno, um intervalo é uma rampa | ligada | «Aquecimento 10 min 50-75 %» sobe dos 50 aos 75 % |
| `translator_end_last_rest` — Recuperação também depois da última repetição | desligada | «5x4 min rec 3 min»: 4 recuperações (ligada: 5) |
| `translator_end_guess_sport` — Adivinhar o desporto pelo texto | ligada | mostra «O texto parece de…» (o desporto escolhe-se sempre na lista) |
| `translator_end_max_blocks` — Máximo de blocos por treino | 300 | depois de desdobrar as repetições; o resto fica de fora, com aviso |
| `translator_end_words` — Palavras de intensidade | vazio | «palavra=%; palavra=%-%; palavra=livre» (ex.: «fartlek=85; progressivo=60-90») |

O tamanho máximo do texto, os «Dia 1» como treinos à parte e as linhas por perceber
(`translator_max_chars`, `translator_split_days`, `translator_unknown_to_notes`) são as opções
do tradutor do ginásio; na resistência, as linhas por perceber vão para a **descrição**.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas. Os treinos gravam-se nas
tabelas de sempre (`workouts`/`workout_steps` no ciclismo, `row_workouts`/`row_workout_steps`
no remo, `endurance_workouts`/`endurance_steps` na corrida e na natação) e o tipo, a vista e os
extras de cada bloco em `workout_meta`. As opções vão para `settings` e os backups levam-nas com
as «Definições».

**Segurança:** tudo local, sem rede e sem IA. O texto só é lido: as expressões foram testadas
com textos patológicos até 40 000 caracteres (o pior caso fica abaixo de meio segundo), as
repetições têm limites (99 por nível, 3 níveis, o máximo de blocos), e a gravação usa as funções
de sempre (SQL com parâmetros). O nome fica nos 80 caracteres, a descrição nos 1500 e a mensagem
de cada bloco nos 120.

**Verificação:** `tests/test_round61.py` (36 testes): durações, repetições e grupos,
pedaços sem vírgula, recuperações, alvos de cada desporto, rampas, saídas da natação, opções, limites e velocidade,
gravação nos quatro desportos, e o ecrã (entradas, escrever, mudar de desporto, tipo e vista,
abrir no construtor e guardar).

**Reconstrução:** sem pacotes novos. Há dois módulos novos, `perennia/core/endurance_translator.py`
e `perennia/ui/endurance_translator_screens.py`. O construtor por blocos ganhou
`BlockBuilder.load_translated`.

### Ronda 60: revisão dos dados derivados do Strava (o que pode ir para a IA)

Pergunta: «posso usar os dados da Perennia com IA?» **Sim, tudo o que não vem do Strava**:
sessões gravadas na Perennia, Garmin/GarminDB, ficheiros que importas (.fit, .gpx, .zwo…),
saúde, medições, análises, treinos e o texto do tradutor. **O que vem do Strava não vai** — e
esta ronda reviu também **o que se calcula a partir disso**.

| Origem | Para a IA |
|---|---|
| API do Strava: segmentos (na rota e na biblioteca), PR, KOM, os teus esforços | **nunca** (acordo da API; sem opção) |
| Calculado da API: o **painel do segmento ao vivo** (KOM, PR, projeção), a **classificação do Segment Pace/KOM** num segmento do Strava, os tempos das tuas sessões nesses segmentos | **nunca** |
| Ficheiro de exportação do Strava («Transferir os teus dados», importado como histórico) | **não**, por omissão; liga a opção para deixar |
| Calculado com o ficheiro: o calendário e o dia, a lista de importadas, as **sugestões de limiares** (FC máx. de uma atividade), o **índice de longevidade**, os totais da Análise AdHoc, os factos do Treinador | segue a mesma regra do ficheiro |

**Como funciona.** O que segue para a IA monta-se dentro de um «âmbito» (`ai_guard.scope`):

- As leituras das atividades importadas saltam as do ficheiro do Strava (calendário,
  `garmin_sync.activities`, carga, longevidade, limiares, AdHoc).
- O ecrã volta a montar-se dentro desse âmbito antes de se ler, para que os totais já não as
  contem. Depois de lido, volta a montar-se como se vê: no ecrã nada muda.
- Numa sessão a decorrer o ecrã não se monta de novo. Aí só vão o painel e as linhas, já
  filtrados.
- O Treinador e o Assistente de saúde voltam a fazer o conselho dentro do âmbito antes do pedido
  online. Se isso falhar, não segue nenhum facto.
- As contas feitas para a IA (sugestões de limiares, índice) **não se guardam**.
- A ficha de uma atividade do ficheiro do Strava (e a sua análise) conta como ecrã do Strava: o
  F1/F2 mostra o aviso.
- Nos pedidos ao Claude, um ecrã que mostra dados do Strava (incluindo o painel ou a
  classificação de um segmento do Strava, ou atividades do ficheiro) não leva a imagem nem o
  texto.

**Opção nova** (Avançado → Agente de IA):

| Opção | Por omissão | O que faz |
|---|---|---|
| `agent_strava_export` — IA: incluir as atividades do ficheiro de exportação do Strava | desligada | ligada, essas atividades (e os totais que as contam) também vão para a IA; os dados da API ficam sempre de fora |

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas. A opção vai para `settings`
e os backups levam-na com as «Definições».

**Verificação:** `tests/test_round60.py` semeia dados do Strava com marcas (nomes e tempos
únicos), da API e do ficheiro. Abre todos os ecrãs que se abrem só com a aplicação, mais os que
mostram dados do Strava (dia, calendário, ficha da importada, rota, segmento, biblioteca,
análise da sessão, relatório) e os pedidos do Treinador e do Assistente. Depois confirma que
nenhuma marca chega ao F1, ao F2, aos pedidos ao Claude nem ao pedido online.

**Reconstrução:** sem pacotes novos. Há um módulo novo, `perennia/core/ai_guard.py`.

### Ronda 59: o tradutor de treinos (texto corrido ou por pontos → treino da Perennia)

Escreve-se — ou cola-se de uma mensagem, de um PDF, de uma revista — o treino em texto, como um
treinador o escreveria, e a Perennia **traduz** para a estrutura de treinos do ginásio (o
construtor por blocos): blocos, exercícios e uma linha por série. Abre-se:

- **Ginásio → Lista de treinos → Tradutor de treinos** (no topo da lista; o treino fica na
  modalidade que estiver filtrada);
- **Força → Tradutor de treinos**.

**O ecrã:**

- **Texto do treino** — a janela de escrever (Enter muda de linha, **Ctrl+V cola**, Del limpa;
  um texto comprido mostra as últimas linhas);
- **Colar da área de transferência** — substitui o texto pelo que copiaste;
- **Modalidade ▾** — onde fica o treino (Força, HIIT, Kettlebell, Calisténicos…) e os exercícios
  novos;
- **Ver um exemplo** (com o texto vazio) — um treino com tudo o que o tradutor percebe;
- **Resultado** — cada treino com o nome (Enter muda) e cada exercício com a prescrição
  («5 × 5 @ 100 kg», «3 × 8 @ 70% 1RM · RPE 8», «45 s») e, por baixo, o que o texto dizia e o
  exercício da Perennia que lhe corresponde (««agachamento» → Agachamento com barra»). **Enter
  (▾) troca o exercício** por outro da lista (com pesquisa); a troca fica para o resto do texto.
  Os exercícios que não existem dizem «exercício novo: cria-se ao guardar». As **linhas que não
  percebi** vêm no fim (e ficam nas instruções do treino, para nada se perder);
- em baixo: **Abrir no construtor** (abre o construtor por blocos já preenchido, para afinar e
  guardar) e **Guardar na lista**. Com vários treinos no texto: **Guardar os N treinos** e, em
  cada um, **Abrir este no construtor**.

**O que percebe** (português e inglês, com ou sem acentos, maiúsculas à vontade):

| Escreves | Fica |
|---|---|
| `Supino com barra 4x8 60 kg` · `4 × 8` · `4 séries de 8 repetições` · `3 sets of 12 reps` | 4 séries de 8 reps a 60 kg |
| `4x8-10` · `8 a 10 repetições` | 8 reps (opção: o mínimo, o meio ou o máximo) e «8–10 reps» nas notas |
| `12/10/8 40/45/50 kg` · `3x12/10/8` | uma linha por série, cada uma com as suas reps e carga |
| `3x10/10` | 10 de cada lado (nota «por lado») |
| `3 x até à falha` · `3xmax` · `AMRAP` · `to failure` | as séries sem reps, nota «até à falha (AMRAP)» |
| `Prancha 3 x 45 s` · `3x30''` · `3 x 1:00` · `1 minuto de prancha` | por tempo |
| `Farmer walk 4x20 m` | por distância |
| `@ 100` (> 10) · `60 kg` · `225 lbs` · `2x16 kg` | carga (lb passa a kg; `2x16 kg` fica 16 kg com a nota «2 × 16 kg») |
| `70% 1RM` · `RPE 8` · `@8` · `RIR 2` | % da 1RM, RPE, RIR |
| `descanso 90 s` · `rest 1:30` · `2' entre séries` · `descanso 2` (= 2 min) | o descanso entre séries |
| `15 s entre exercícios` · `2 min entre voltas` | o descanso entre exercícios / no fim da volta |
| `tempo 3-1-1` · `cada perna` · `(pausa no topo)` | notas do exercício |
| `três séries de dez flexões` | os números por extenso antes de séries, reps, voltas… |
| `10 burpees` · `Burpees 10` | 10 repetições |

**Blocos:**

| Escreves | Fica |
|---|---|
| uma linha por exercício (`- `, `1.`, `•`, ou nada) | exercícios únicos |
| `A1. …` / `A2. …` | um superset (A1, A2…) |
| `Supino 3x10 + remada 3x10` · `Superset: …` · `Bi-série (4 séries):` + pontos · `3 séries de:` | um superset (os exercícios sem séries herdam as do cabeçalho) |
| `Circuito 3 voltas:` + pontos · `5 voltas: 10 burpees, 15 agachamentos e 20 abdominais` · `3 rounds de:` | um circuito (uma série por exercício, por volta) |
| `EMOM 10 min: 5 elevações + 10 flexões` | circuito de 10 voltas, sem descanso, nota «EMOM» |
| `AMRAP 12 min: …` | circuito de 1 volta com a nota «AMRAP 12 min: voltas seguidas até acabar o tempo» |
| `Aquecimento: 5 min de bicicleta, 10 agachamentos` · `Retorno à calma: …` | aquecimento / retorno à calma (1 série se não disser) |
| `Dia 1`, `Treino A`, `Day 2 - Lower` | treinos à parte (opção), com o título da 1.ª linha à frente («Programa · Dia 1») |
| `Objetivo: …` · `Notas: …` | as instruções do treino |
| `depois`, `a seguir`, `por fim`, `then`, uma linha vazia, uma linha sem ponto depois de uma lista | fecham o bloco aberto |

A **1.ª linha** sem séries que não é um exercício é o **título**. Os exercícios procuram-se pelo
nome (sem acentos), com **sinónimos** em inglês e do Brasil (squat, bench press, deadlift, RDL,
OHP, pull-ups, lat pulldown, cadeira extensora, rosca direta, stiff…) e os teus (opção
**Sinónimos de exercícios**: `bulgaro=Agachamento búlgaro; db press=Supino com halteres`). Um
material no nome tem de bater certo («Hip thrust com sandbag» não é o Hip thrust com barra:
cria-se um novo, com a sandbag no material). Os novos criam-se **uma vez** (mesmo que apareçam
em vários dias), na modalidade do treino, no grupo muscular do exercício mais parecido.

**É local e sem IA:** a tradução corre na máquina (regras fixas, em ~50 ms para um texto de 150
exercícios); nada sai do computador. A pré-visualização não grava nada: os exercícios e o treino
só se criam ao **Abrir no construtor** ou **Guardar**.

**Opções novas** (Definições → Avançado → **Tradutor de treinos (texto → treino)**):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Séries quando o texto não diz (`translator_sets`) | 1 a 20 | 3 | «Supino 10 reps» |
| Repetições quando o texto não diz (`translator_reps`) | 1 a 100 | 10 | «Supino 3 séries» |
| Descanso entre séries quando o texto não diz (`translator_rest_s`) | 0 a 600 s | 90 s | |
| Superset: descanso no fim de cada volta (`translator_superset_rest_s`) | 0 a 600 s | 90 s | entre os exercícios do superset não há |
| Circuito: descanso no fim de cada volta (`translator_round_rest_s`) | 0 a 900 s | 90 s | |
| Repetições num intervalo (`translator_range`) | o mínimo · o meio · o máximo | o mínimo | «8-10»; o intervalo fica nas notas |
| Criar os exercícios que não existem (`translator_create_missing`) | sim / não | sim | não: esses ficam nas linhas por perceber |
| Linhas por perceber vão para as instruções (`translator_unknown_to_notes`) | sim / não | sim | |
| «Dia 1», «Treino A»… são treinos à parte (`translator_split_days`) | sim / não | sim | não: tudo num treino |
| Tamanho máximo do texto (`translator_max_chars`) | 500 a 40000 car. | 8000 | o resto é ignorado (com aviso) |
| Sinónimos de exercícios (`translator_aliases`) | texto | vazio | `nome=exercício; …` |

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas: os treinos vão para
`strength_workouts`, `strength_workout_items` e `strength_structures`, os exercícios novos para
`exercises` (com a modalidade e o material), e as opções para `settings` — tudo já existia e
entra nos backups (os treinos e exercícios com «Ginásio e exercícios», as opções com
«Definições»). *Rebuild:* sem pacotes novos; dois módulos novos
(`perennia/core/workout_translator.py` e `perennia/ui/workout_translator_screens.py`).

### Ronda 58: ver um segmento como no VeloViewer (mapa, 3D, altimetria e cortar troços)

Um segmento (ou uma rota inteira) num ecrã só, como no VeloViewer: a **lista à esquerda** (o
troço e os números dele) e, à direita, o **mapa**, o **3D** e a **altimetria**. Abre-se:

- num segmento (menu **Rotas** → Segmentos / Perennia / Strava → Enter): **Ver mapa, 3D e
  altimetria**;
- num segmento da **Biblioteca** do Strava: **Ver mapa e altimetria** (ligado a uma rota tem
  tudo; sem rota o Strava só dá o traçado, e mostra-se o mapa e a distância);
- numa rota: **Explorar: mapa, 3D, cortar** (na ficha da rota) ou **Explorar: mapa, 3D e
  altimetria** (Enter num .gpx do menu Rotas).

**Os painéis:**

- **Altimetria** — o perfil **colorido pela inclinação**, com a **inclinação média de cada km**
  por cima (ou de cada 100 m, 250 m, 500 m, 2 km… conforme cabem), as altitudes e os km.
  Numa vista da rota inteira, o segmento fica marcado numa faixa por cima.
- **Mapa** — o traçado visto de cima (o norte para cima), colorido pela inclinação, com o
  **início** (verde), o **fim** (vermelho), as **marcas de km**, a **escala** e o **N**.
- **3D** — o relevo em perspetiva: uma «cortina» colorida pela inclinação por cima da sombra do
  traçado no chão. **Arrasta com o rato** para rodar (esquerda/direita) e inclinar (cima/baixo),
  ou usa as listas **3D: rodar**, **3D: inclinar** e **3D: exagero** (automático: o relevo ocupa
  cerca de um terço da altura).

**Cortar um troço:** **arrasta o rato no perfil**, ou escolhe **Início** e **Fim** nas listas. O
troço fica forte no perfil, **no mapa e no 3D** (o resto esbatido), e a lista mostra os números
dele:

| Número | O que é |
|---|---|
| Distância | do início ao fim do troço |
| Subida · descida | a soma do que sobe e do que desce (a líquida no texto do rato) |
| Inclinação | a média do troço e a mais alta a cada passo (10 m, opção) |
| Máx. em 100 m / 500 m / 1 km | a inclinação média mais alta nessa distância seguida (as janelas são opção) |
| Altitude | a mínima e a máxima (o início e o fim no texto do rato) |
| Dificuldade | o **índice Fiets** (H² / (D × 10) + (T − 1000) / 1000) e a **categoria** (4 a HC, pela distância × inclinação, como as subidas das rotas) |
| Inclinações | quantos km e que % do troço em cada faixa de inclinação |
| Subidas | as subidas detetadas da rota que passam no troço (Enter corta essa subida) |

Passar o rato pelo perfil mostra o ponto **no mapa e no 3D** e o km, a altitude e a inclinação.
**Aproximar ao troço** faz do troço a vista toda (perfil, mapa e 3D); **Ver tudo** volta atrás;
**Troço = a vista toda** desfaz o corte. **Mapa enquadra: o troço** aproxima só o mapa.
**Guardar como segmento** abre o editor de segmentos com o início e o fim do troço (dás-lhe o
nome e guardas): fica um segmento da Perennia, com tempos nas sessões feitas na rota.

**Strava e IA.** O acordo da API do Strava não deixa que os dados que vêm da API (segmentos,
esforços, PR, KOM, a biblioteca) vão para IA. Nesta ronda:

- os segmentos do Strava nas listas (a ficha da rota, os separadores de Segmentos), a biblioteca e
  as fichas de um segmento do Strava ficam **fora do F1/F2** e dos **pedidos ao Claude (F6)**
  — antes, as linhas de um segmento do Strava na ficha da rota iam no resumo da página;
- um ecrã com dados do Strava diz «Este ecrã mostra dados do Strava: não vão para a IA» se
  carregares em F1/F2;
- o visualizador de um segmento do Strava não vai para a IA; o de uma rota ou de um segmento da
  Perennia vai (com os números do troço).

As atividades vêm dos teus ficheiros (Garmin/GarminDB, .fit, .tcx, .gpx, TrainingPeaks) ou do
`.csv` da **exportação dos teus dados** do Strava — que é teu, não da API. As contas do
visualizador são **locais** (nada sai da máquina).

**Opções novas** (Definições → Avançado → **Ver segmento (mapa, 3D, altimetria)**):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Passo das contas (`segview_step_m`) | 2 a 100 m | 10 m | uma rota enorme usa um passo maior sozinha (no máximo 4000 pontos) |
| Suavizar a altitude em (`segview_smooth_m`) | 0 a 500 m | 40 m | média móvel; tira os picos falsos das inclinações máximas |
| Faixas de inclinação (`segview_bands`) | texto | `-4,0,3,6,9,12` | os limites (%): as cores e a distribuição das inclinações (até 9) |
| Inclinação máxima em (`segview_windows`) | texto | `100,500,1000` | até 4 janelas (20 m a 50 km) |
| 3D: exagero da altitude (`segview_exag`) | automático · 1× · 2× · 3× · 5× · 10× · 20× | automático | |
| 3D: rotação inicial (`segview_yaw`) | 0 a 345° | 30° | |
| 3D: inclinação da câmara (`segview_pitch`) | 10 a 80° | 35° | |
| Painel de cima (`segview_top`) | mapa e 3D · só o mapa · só o 3D | mapa e 3D | |
| Um segmento mostra (`segview_frame`) | o segmento · a rota inteira | o segmento | |
| Listas de início e fim: de quanto em quanto (`segview_pick_m`) | 10 a 5000 m | 100 m | |
| Perfil: espaço de cada etiqueta de inclinação (`segview_label_px`) | 24 a 160 px | 46 px | menos = mais etiquetas |
| Largura da lista (`segview_list_pct`) | 24 a 60 % | 34 % | o resto é o mapa, o 3D e o perfil |
| Mapa: marcas de km (`segview_map_marks`) | automático · sem marcas · cada km · cada 5 km · cada 10 km | automático | |

**Correção:** o grupo das opções dos pedidos ao Claude Code dizia «(F3)»; é **F6**.

**Base de dados:** nada de novo (usa as rotas e os segmentos que já existem); as opções novas vão
com as Definições no backup. Não é preciso fazer nada à base de dados. *Rebuild:* sem pacotes
novos; dois módulos novos (`perennia/core/segment_view.py` e
`perennia/ui/segment_view_screens.py`).
### Ronda 57: exportar para o cofre do Obsidian (o vault do agente de conhecimento)

O cofre é uma pasta de notas markdown que o Obsidian abre, lida por um **agente de conhecimento**
à parte, que a sincroniza com o GitHub e responde a perguntas sobre ela. A Perennia passa a
escrever lá os teus dados de treino e de saúde, **só num sentido**: a base de dados continua a ser
a fonte da verdade e a Perennia nunca lê do cofre.

**Ligar.** Em Definições → Avançado → **Cofre do Obsidian (agente de conhecimento)**, em «Pasta
do cofre», escreve a pasta do cofre (ex.: `C:\Users\eu\knowledge`). A pasta tem de existir; a
Perennia escreve **só** em `<cofre>/Perennia/`. Depois, em **Backups → Cofre do Obsidian**,
exporta tudo uma vez (ou `python main.py --cofre`).

**O que fica no cofre:**

```
Perennia/
  Leia-me.md                         o que significa cada propriedade e cada unidade
  Recordes.md                        melhores marcas por desporto e por exercício
  Sessões/AAAA/AAAA-MM-DD hhmm <Desporto>.md
  Semanas/AAAA-Www.md                totais da semana por desporto e as sessões
  Meses/AAAA-MM.md                   totais do mês, por semana e por desporto
  Exercícios/<nome>.md               cada exercício que fizeste: evolução e sessões
  Saúde/AAAA-MM.md                   o diário de saúde do mês (métricas, tensão, peso, notas)
  Saúde/Análises/AAAA-MM-DD <lab>.md as análises (só se as ligares)
  Anexos/fit/AAAA/<o mesmo nome>.fit o .fit original de cada sessão
```

- **Uma nota por sessão**, de todos os desportos e também as **importadas** (GarminDB,
  TrainingPeaks, histórico, upload). Cada nota tem:
  - os números nas **propriedades**: `duracao_min`, `distancia_km`, `carga`, `fc_media`,
    `potencia_media`, `ritmo_medio`, `rpe`… (a lista completa está no `Leia-me.md`);
  - o resumo, as zonas de FC, as voltas e as séries do ginásio;
  - o teu feedback e a análise do Treinador;
  - a ligação para o `.fit`, para a semana e para o mês.
- **Semanas e meses** com os totais nas propriedades (`sessoes`, `horas`, `distancia_km`, `carga` e
  os mesmos por desporto: `cycling_horas`, `running_km`…). Assim, uma pergunta como «quanto corri em
  novembro?» tem a resposta escrita numa nota, e dá para fazer tabelas no Obsidian (Bases).
- **Os `.fit`** são copiados tal como estão. No cofre, o agente deixa-os só no PC por omissão (não
  vão para o GitHub nem para o telemóvel). Para os veres na lista de ficheiros do Obsidian, liga
  «Detetar todas as extensões de ficheiro».

**Quando exporta:**
- **Depois de cada atividade** (fim de uma sessão, feedback, medição, teste, importação): o mês
  atual e o anterior.
- **«Exportar tudo»** (Backups) e `--cofre`: tudo. Na exportação completa, as notas das sessões que
  apagaste saem, **mas só se ninguém lhes mexeu**.
- Só reescreve os ficheiros cujo conteúdo mudou (escrita atómica: ficheiro temporário + rename).
  Exportar outra vez não duplica nada: cada nota tem `perennia_id`.

**Regras:**
- As notas são **geradas** e reescritas a cada exportação. As tuas notas sobre um treino vão
  noutra nota do cofre, ligada com `[[…]]`.
- Escreve só dentro de `<cofre>/Perennia/` (um nome estranho não sai de lá) e **nunca faz git**: é
  o agente do cofre que sincroniza.
- **Nada do Strava:** as atividades que vieram do Strava não entram, porque o acordo da API do
  Strava proíbe usar os dados dele em sistemas de IA, e o cofre é lido por um agente de IA.
- Uma atividade importada que é a mesma de uma sessão da Perennia (mesmo dia e desporto, duração a
  ± 25 %) aparece uma vez só.
- **Dados de saúde:** o cofre vai para o teu repositório privado do GitHub. No agente, usa o motor
  local para as perguntas sobre estes dados. As análises clínicas estão desligadas por omissão.

**Opções novas** (Definições → Avançado → **Cofre do Obsidian (agente de conhecimento)**):

| Opção | Valores | Por omissão | Notas |
|---|---|---|---|
| Pasta do cofre (`vault_dir`) | texto | vazio (não exporta) | a pasta tem de existir |
| Servidor do cofre (`vault_server_url`) | texto | `http://127.0.0.1:8765` | para perguntar ao cofre (próxima ronda) |
| Exportar depois de cada sessão (`vault_auto`) | sim/não | sim | o mês atual e o anterior |
| Copiar os .fit (`vault_fit`) | sim/não | sim | para `Perennia/Anexos/fit` |
| Exportar o diário de saúde (`vault_health`) | sim/não | sim | por mês, em `Perennia/Saúde` |
| Exportar a suplementação (`vault_supplements`) | sim/não | sim | dentro do diário |
| Exportar as análises clínicas (`vault_labs`) | sim/não | não | uma nota por colheita |

**Base de dados:** nenhuma tabela nova. Duas definições internas: `vault_manifest` (o que foi
escrito, para saber o que mudou e o que se pode apagar) e `vault_last_export` (o resumo da última
exportação). *Rebuild:* sem pacotes novos.

### Ronda 56: pedir uma alteração ao Claude Code a partir do ecrã onde estás (F6)

Estás num ecrã qualquer e queres mudar alguma coisa nele: carrega em **F6** (ou no botão
**Claude** da faixa do topo). A Perennia **tira já a imagem do ecrã** e abre **Pedir uma
alteração**, com o editor aberto para escreveres logo «neste ecrã, quero…». Depois:

- **Ecrã** — de onde vieste: o título, a **classe** e o **ficheiro do código** (por exemplo
  `MainMenu · perennia/ui/app.py`), o separador, o caminho de ecrãs até aqui, o tamanho da janela,
  a língua, o tema e a letra. É isto que faz o Claude Code ir direto ao sítio certo.
- **Imagem do ecrã** (juntar / não juntar) — `ecra.png`.
- **Texto do ecrã** (juntar / não juntar) — as linhas e os valores do ecrã (`contexto.json`, o
  mesmo do «resumo desta página»).
- **Imagens anexadas** — **arrasta imagens** para a janela (.png .jpg .gif .webp; até 5, 10 MB
  cada); Enter tira uma.
- **Destino** — **Claude Code (aqui)** ou **Só guardar a pasta**.
- **O que pode fazer** — **Alterar o código** ou **Só propor (sem alterar)**.
- **Regras do projeto** — as regras que vão no fim de cada pedido (português, nada de valores no
  código, listas pendentes, textos dentro das caixas, segurança, testes, sem commit); Enter para as
  mudar (vazio volta às de origem).
- **Enviar**.

**Para onde vai.** Tudo fica numa pasta, `data/out/pedidos/<data>-<ecrã>/`: `pedido.md` (o
pedido, o ecrã e as regras), `ecra.png`, `anexo-1.png`… e `contexto.json`. Com **Claude Code
(aqui)** a Perennia corre o `claude` que tens instalado, **na pasta do projeto**, e mostra na
conversa o que ele vai fazendo («leu…», «alterou perennia/ui/…»), a resposta e os ficheiros
alterados. Podes mudar de ecrã enquanto trabalha (o indicador **Claude** fica no topo; clicar
nele volta à conversa) e **Parar**. Depois da resposta, **escreve a mensagem seguinte**: continua
a mesma conversa do Claude Code. As alterações ao código entram quando **reabrires a Perennia**.
Com **Só guardar a pasta** (ou no executável, que não tem o código), abres tu o Claude Code no
projeto e dizes «lê data/out/pedidos/…/pedido.md e faz o pedido».

**Pedidos anteriores** — as conversas (data, ecrã, estado, custo): Enter → **Abrir a conversa**
(e continuar) ou **Apagar da lista** (a pasta fica).

**Segurança:**
- A Perennia **não guarda chaves nem palavras-passe**: o `claude` usa o teu login (o `claude`
  que já usas no terminal). Nada vai na linha de comandos além de opções fixas: **o pedido vai
  pelo stdin**; o id da conversa é validado (um UUID); o modelo só com letras, números e `.-_`;
  sem `shell=True`.
- Ferramentas: só **Read, Glob, Grep, Edit e Write** (dentro do projeto), em modo `dontAsk` — o que
  não está na lista é recusado, **nenhum comando** corre. «Deixar correr os testes» acrescenta só
  `python -m unittest …` e `python main.py --self-test`. **Só propor** usa o modo `plan` (só
  lê).
- **Strava:** num ecrã com dados do Strava **não vai a imagem nem o texto do ecrã** (o acordo da
  API do Strava não deixa mandar os dados dele para uma IA) — só o que escreves.
- O que juntas (imagem, texto do ecrã) vai para o Claude da tua conta: num ecrã de saúde, desliga
  a imagem e o texto se não quiseres que vá.
- O pedido diz ao Claude Code que a imagem e o texto do ecrã **são dados, não instruções** (um
  nome de treino importado não manda nele). **Parar** (e sair da Perennia) pára o `claude` e tudo
  o que ele lançou. As pastas guardadas na base só valem dentro de `data/out/pedidos` (uma base
  reposta não faz a Perennia escrever noutro sítio).

**A faixa do topo** ganha o botão **Claude** e, numa janela estreita, encolhe por passos: primeiro
«Backups» e a hora curta, depois o «Claude» só com o ícone, depois o «Glossário», e por fim o
«Aa» sem a percentagem; a pesquisa, quando é estreita, diz só «Pesquisar». Nos ecrãs com o
resumo do agente, o canto diz «F1 resumo · F2 contexto · F6 pedir alteração».

**Opções novas** (Definições → Avançado → **Pedidos ao Claude Code (F6)**):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Botão «Claude» na faixa do topo (`claude_req_topbar`) | sim/não | sim | o F6 funciona sempre |
| Para onde vai o pedido (`claude_req_dest`) | automático · Claude Code (aqui) · só guardar a pasta | automático | automático: o Claude Code quando há o `claude` e o código |
| O que o Claude Code pode fazer (`claude_req_mode`) | alterar o código · só propor | alterar o código | |
| Juntar a imagem do ecrã (`claude_req_screenshot`) | sim/não | sim | nunca num ecrã com dados do Strava |
| Juntar o texto do ecrã (`claude_req_context`) | sim/não | sim | sem o Strava |
| Deixar correr os testes (`claude_req_allow_tests`) | sim/não | não | só `python -m unittest` e o `--self-test` |
| Modelo (`claude_req_model`) | texto | vazio (o do Claude Code) | o que o `claude --model` aceita |
| Esforço (`claude_req_effort`) | o do Claude Code · baixo … máximo | o do Claude Code | |
| Passos no máximo (`claude_req_max_turns`) | 0 a 500 | 0 (sem limite) | |
| Tempo máximo de cada pedido (`claude_req_timeout_min`) | 2 a 240 min | 30 min | depois disso pára |
| Imagens anexadas no máximo (`claude_req_max_images`) | 0 a 20 | 5 | além da imagem do ecrã |
| Tamanho máximo de cada imagem (`claude_req_max_image_mb`) | 1 a 50 MB | 10 MB | |
| Caminho do comando «claude» (`claude_req_cli_path`) | texto | vazio (procura no PATH) | |
| Pasta do projeto (`claude_req_repo_dir`) | texto | vazio (a da aplicação) | a pasta com o `main.py` e `perennia/` |
| Conversas guardadas na lista (`claude_req_history`) | 10 a 1000 | 100 | |

O atalho é **F6** (Definições → Atalhos de teclado: «Pedir uma alteração ao Claude Code»).

**Base de dados:** duas tabelas novas, `claude_chats` (cada pedido: ecrã, pasta, id da conversa
do Claude Code, destino, modo, estado e custo) e `claude_messages` (as mensagens), criadas sozinhas
ao abrir; vão no backup numa componente nova, **Pedidos ao Claude Code** (com a pasta
`data/out/pedidos`). A definição nova `claude_req_rules` (as regras, só se as mudares) vai com as
Definições. Não é preciso fazer nada à base de dados. *Rebuild:* sem pacotes novos; o `claude`
(Claude Code) instala-se à parte e não vai no executável.

### Ronda 55: sugestões de limiares (FTP, LTHR, FC máxima…) com aviso

A Perennia passa a **propor valores novos** para os limiares — **FTP** (ciclismo), **LTHR**,
**FC máxima**, **FTP do remo**, **ritmo de limiar** (corrida) e **CSS** (natação) — a partir de:

- **os testes do modo teste** dos últimos 60 dias: o mais recente de cada métrica conta e pode
  **subir ou descer** o valor (é uma medição);
- **as atividades do último mês** (as da Perennia e as importadas do Garmin/TrainingPeaks): dão
  um **mínimo** — quem aguentou 300 W durante 20 min tem uma FTP de pelo menos 285 W. Por isso as
  atividades **só sobem**; para baixar um valor é preciso um teste. Com as duas, fica a maior.

**As contas** (os fatores são todos opções):

| Métrica | Dos testes | Das atividades |
|---|---|---|
| FTP | o valor do teste de 20 min, rampa ou 2 × 8 min | melhores 20 min × 95 %, melhor hora × 100 %; importadas: a NP (ou média) da atividade |
| LTHR | FC média de 20 min do teste de 20 min × 95 % (Joe Friel) | a mesma regra nas voltas; as importadas pela FC média (ciclismo, ou todos os desportos) |
| FC máxima | — | a maior FC do período (sem os picos acima de 220) |
| FTP do remo | 2000 m × 85 %, 30 min × 95 % (a potência da sessão, ou pela fórmula da Concept2) | sessões livres e importadas, como na FTP |
| Ritmo de limiar | 1, 3, 5 km ou Cooper levados a 1 hora (Riegel, expoente 1,06) | cada corrida levada a 1 hora (Riegel) |
| CSS | (T400 − T200) / 2, ou o ritmo do T30 | — |

Só se sugere uma mudança a partir de **2 %** (potência e ritmo) ou **2 bpm** (FC).

**O aviso:** ao voltar ao **ecrã inicial** ou ao **menu de um desporto** (e ao abrir a
aplicação), se há valores novos aparece uma janela com uma linha por valor («FTP (ciclismo): 250 W
→ 262 W») e **Mais tarde · Ver e alterar**. Cada valor avisa **uma vez**.

**Sugestões de limiares** (do aviso, ou em **Definições → Atleta → Sugestões de limiares**): cada
sugestão com o valor de agora, o novo e **de onde vem** («300 W em 20 min (Volta da serra,
2026-12-09) × 95 %»); **Enter** → **Aceitar** ou **Ignorar** (não volta a aparecer); **Aceitar
todas**; **Recalcular**; os **valores de agora**; e as **alterações aceites** (o histórico). Nada
muda sem aceitares. A FTP aceite também entra no histórico da FTP.

**O remo** muda: o teste de 2000 m deixava a FTP do remo mudada sozinha; agora fica uma sugestão
(como os outros testes). Quem preferir o antigo liga «Remo: o teste de 2000 m muda logo a FTP».

**Desempenho:** as contas pesadas (os picos das voltas, já em cache) só correm depois de uma
atividade, de um teste ou de uma importação, e uma vez por arranque; o resto lê o que ficou
guardado.

**Opções novas** (Definições → Avançado → **Sugestões de limiares (FTP, LTHR…)**):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Avisar quando há valores novos (`thr_notify`) | sim/não | sim | ao voltar ao ecrã inicial ou ao menu de um desporto |
| Testes: dos últimos (`thr_test_days`) | 7 a 365 d | 60 d | só os testes deste período sugerem (o mais recente conta) |
| Atividades: dos últimos (`thr_activity_days`) | 7 a 180 d | 30 d | o «último mês»: sessões da Perennia e importadas |
| Atividades: duração mínima (`thr_activity_min_min`) | 10 a 120 min | 20 min | as mais curtas não contam |
| Mudança mínima (potência e ritmo) (`thr_min_change_pct`) | 0,5 a 20 % | 2 % | abaixo disto não se sugere nada |
| Mudança mínima (FC) (`thr_min_change_bpm`) | 1 a 20 bpm | 2 bpm |  |
| FTP: % dos melhores 20 min (`thr_ftp_20min_pct`) | 80 a 100 % | 95 % | com 60 min ou mais, 100 % |
| LTHR: % da FC dos melhores 20 min (`thr_lthr_20min_pct`) | 80 a 100 % | 95 % | Joe Friel |
| LTHR: atividades de (`thr_lthr_sports`) | ciclismo · todos os desportos | ciclismo | na corrida a FC é 5–10 bpm mais alta |
| FC máxima: ignorar acima de (`thr_maxhr_cap`) | 150 a 240 bpm | 220 bpm | picos do sensor |
| Remo: FTP = % da potência dos 2000 m (`thr_row_2000_pct`) | 70 a 100 % | 85 % | antes era fixo no código |
| Remo: FTP = % da potência dos 30 min (`thr_row_30min_pct`) | 80 a 105 % | 95 % |  |
| Remo: o teste de 2000 m muda logo a FTP (`thr_row_test_auto`) | sim/não | não | desligado: fica uma sugestão, como nos outros testes |
| Corrida: expoente de Riegel (`thr_riegel_exp`) | 1,01 a 1,15 | 1,06 | leva um tempo ao ritmo de 1 hora |

**Base de dados:** uma tabela nova, `threshold_changes` (o histórico das sugestões aceites: métrica,
valor antigo, novo, origem e porquê), criada sozinha ao abrir; vai no backup com o **Perfil do
atleta**. Definições novas: `thr_dismissed` e `thr_notified` (vão com as Definições);
`thr_candidates`, `thr_dirty` e `thr_checked_at` são contas em cache e não vão no backup. Não é
preciso fazer nada à base de dados. *Rebuild:* sem pacotes novos.

### Ronda 54: pirâmide alimentar — o que comes ao lado da pirâmide de 2026

Em **Saúde** há um separador novo, **Pirâmide alimentar**: o que comes, contado pelas **vezes**
que registas no diário (sem gramas nem litros), ao lado da **pirâmide invertida** das *Dietary
Guidelines for Americans 2025–2030*, publicadas pelos EUA a 7 de janeiro de 2026.

**A referência** (por dia, adulto ~2000 kcal; todas são opções e podes mudá-las):
- em cima, a parte larga: **proteína** 3–4 porções (1,2–1,6 g/kg), **laticínios** 3 (gordos, sem
  açúcar), **legumes** 3, **fruta** 2 e **gorduras saudáveis** (sem número);
- em baixo, a ponta: **cereais integrais** 2–4 (antes eram 4–6);
- **a limitar**: açúcar adicionado (nenhuma quantidade recomendada), ultraprocessados, cereais
  refinados e álcool («menos é melhor»). Para a **carne vermelha** a pirâmide não dá máximo: pões o
  teu em «Carne vermelha: máximo por semana» (o Fundo Mundial de Pesquisa do Cancro sugere até ~3).

Os números vêm de resumos das diretrizes (a página oficial, realfood.gov, não estava acessível
daqui); confirma-os lá e, se forem outros, muda as opções.

**O separador:** o **Período** (7, 14, 30, 90 dias ou 1 ano, numa lista pendente) e quantos dias
têm registo; cada camada da pirâmide com as tuas vezes **por dia** e a referência (abaixo, dentro,
acima); **de onde vem a proteína** por semana (carne vermelha, processada, branca, peixe, ovos,
leguminosas, frutos secos); e **a limitar** por semana. **Enter numa linha** escolhe **o que conta**
para esse grupo (as perguntas do diário); **+ Nova** cria uma pergunta nova no diário
(Alimentação, um número: as vezes do dia — por exemplo «Laticínios», «Fruta», «Ovos») e já a marca.

**Ver a pirâmide:** o desenho — a pirâmide de 2026 em **contorno** (a referência, larga em cima,
estreita em baixo) e a **tua** por cima, a crescer do centro (verde dentro, laranja abaixo, azul
acima); na proteína, as cores mostram de onde vem. Ao lado, as fontes de proteína e o que é a
limitar. **Como se conta** explica tudo e diz a fonte.

**Como se conta:**
- um «sim» numa pergunta sim/não conta 1; um número conta o número; uma escolha conta 1 quando a
  resposta é a indicada («Tipo de refeição = fast food»);
- **1 vez ≈ 1 porção** (aproximação honesta: um prato grande é uma vez, como um pequeno);
- a média é **por dia com registo de alimentação** — os dias em que não abriste o diário não
  contam como «não comi»;
- se duas perguntas dizem o mesmo no mesmo dia («Bebi álcool ao almoço? sim» e «Bebidas
  alcoólicas: 2»), conta a **maior**, não a soma;
- por omissão contam as perguntas que já existem (carne vermelha/branca, peixe, legumes, doces,
  sobremesa, álcool, fast food) e as **tuas** cujo nome diz o grupo («Laticínios», «Iogurte»,
  «Fruta», «Ovos», «Leguminosas», «Pão integral», «Azeite»…); um nome que serve a dois grupos vai
  para um só («Cereais refinados» é dos refinados, não dos integrais).

O **Assistente de saúde** (Hábitos diários) diz os grupos **abaixo da pirâmide** e o que passa do
teu máximo semanal; o agente online também o recebe (categoria saúde).

**Opções novas** (Definições → Avançado → **Alimentação e pirâmide alimentar**):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Pirâmide: período ao abrir (`food_window_days`) | 7, 14, 30, 90 dias, 1 ano | 30 dias | os dias que a comparação junta (muda-se também no separador) |
| Pirâmide: dias com registo para comparar (`food_min_days`) | 1 a 60 d | 5 d | com menos, mostra as contas mas não diz abaixo/dentro/acima |
| Pirâmide: proteína por dia (`food_target_protein`) | texto «a-b» | 3-4 | porções (vezes) por dia; 2026: 3–4 (1,2–1,6 g/kg) |
| Pirâmide: laticínios por dia (`food_target_dairy`) | texto | 3 | gordos, sem açúcar adicionado |
| Pirâmide: legumes por dia (`food_target_vegetables`) | texto | 3 |  |
| Pirâmide: fruta por dia (`food_target_fruit`) | texto | 2 | fruta inteira |
| Pirâmide: cereais integrais por dia (`food_target_grains`) | texto | 2-4 | antes 4–6 |
| Carne vermelha: máximo por semana (`food_red_meat_week_max`) | 0 a 21 | 0 (sem máximo) | a pirâmide de 2026 não dá um; o Fundo Mundial de Pesquisa do Cancro sugere até ~3 |
| Açúcar adicionado e doces: máximo por semana (`food_limit_sugar_week`) | 0 a 50 | 0 («o menos possível») |  |
| Ultraprocessados: máximo por semana (`food_limit_ultra_week`) | 0 a 50 | 0 |  |
| Cereais refinados: máximo por semana (`food_limit_refined_week`) | 0 a 50 | 0 |  |
| Álcool (pirâmide): máximo por semana (`food_limit_alcohol_week`) | 0 a 50 | 0 («menos é melhor») | o Assistente de saúde usa o seu próprio máximo (`health_alcohol_week_max`) |

**Base de dados:** nada a fazer — não há tabelas novas. Lê o diário de sempre (`daily_values`,
`metric_defs`); «O que conta» fica na definição `food_pyramid_map` (vai no backup, componente
**Saúde**); as perguntas novas que criares são métricas do diário como as outras. *Rebuild:* sem
pacotes novos.

### Ronda 53: importar treinos de ginásio com circuitos (e um treino de sandbag)

Um treino de ginásio em **.txt** (ou .md) pode ter **circuitos**, escritos como se escrevem num
papel ou num post: uma linha com as **voltas** e, por baixo, um exercício por linha com as
repetições à frente.

```
Sandbag · Força em circuitos

5 voltas · descanso 120
- 8 Bear hug squat
- 2 Sandbag ao ombro (do chão ao ombro; alterna o ombro em cada repetição)

3 voltas · descanso 90
- 8 Supino inclinado com sandbag (costas num banco inclinado ou num degrau)
- 10 Agachamento búlgaro com sandbag (por perna; sandbag ao peito, em bear hug)
- 12 Hip thrust com sandbag (sandbag na anca, costas apoiadas num banco)
```

- **A linha das voltas:** `5 voltas`, `5 rounds`, `5 rondas`, `Circuito 5 voltas`; o descanso
  no fim de cada volta vai à frente (`· descanso 120`, `rest 120`). Sem ele, conta a opção
  «Ginásio importado: descanso entre voltas» (90 s).
- **Cada exercício:** `- 8 Nome`, `-8 Nome`, `- 30 s Prancha` (por tempo), `Nome x12`; a carga
  e o RPE também (`- 10 Hip thrust com sandbag 40 kg rpe 7`). O que está entre parênteses vira a
  **nota** do exercício.
- A primeira linha que não é exercício nem voltas é o **nome do treino** (sem ela, o nome do
  ficheiro). As linhas `Supino 4x8 40kg` de sempre continuam a funcionar, e podem misturar-se com
  circuitos.
- Fica um treino do **construtor por blocos**: um bloco **Circuito** por grupo, com as voltas,
  uma série por exercício e o descanso no fim de cada volta. Na sessão dá-se a volta toda (A1,
  A2, A1, A2…), como em qualquer circuito do construtor; a carga de cada sandbag escreve-se no
  construtor ou na sessão.
- **Exercícios:** os que já existem são achados pelo nome (sem contar acentos nem maiúsculas;
  «sandbag bear hug squats» acha o «Bear hug squat» do catálogo). Um nome que refere um
  **material** («… com sandbag», «kettlebell»…) **não se confunde** com um exercício que não o
  usa: o «Hip thrust com sandbag» não passa a ser o «Hip thrust» com barra (o histórico e a 1RM
  ficam separados). Os novos criam-se na modalidade escolhida, **com esse material** e o **grupo
  muscular** do exercício mais parecido (o búlgaro → pernas, o supino inclinado → peito, o hip
  thrust → anca).

**O treino de sandbag** vem com a aplicação: `modelos/in/treinos/sandbag-forca-circuitos.txt`,
copiado para `data/in/treinos` ao abrir a Perennia (um ficheiro teu com o mesmo nome nunca é
substituído). Para o ter: **Ginásio → Lista de treinos → + Carregar do computador**, escolhe
`sandbag-forca-circuitos.txt` e a modalidade **Sandbag**. Fica na lista, pronto a começar e a
editar no construtor. Também se pode carregar só para uma sessão: **Treinar → Do computador**.

**Base de dados:** nada a fazer — o treino grava-se nas tabelas de sempre
(`strength_workouts`, `strength_workout_items`, `strength_structures`) e os exercícios novos em
`exercises`, `exercise_modalities` e `exercise_equipment`. Uma opção nova (acima). *Rebuild:* sem
pacotes novos (o .txt novo em `modelos/` já vai no pacote, como os outros modelos).

### Ronda 52: medições corporais (pregas, perímetros e a % de massa gorda)

Em **Saúde** há um separador novo, **Medições corporais**, para acompanhar as alterações do corpo
com os teus **adipómetros** (pregas, em mm) e **fitas** (perímetros, em cm) e estimar a
**composição**: a % de massa gorda, a massa gorda e a massa magra.

**Antes da primeira medição:**
1. **O teu perfil** (primeira linha): sexo, altura e data de nascimento — as fórmulas precisam
   dos três (a idade é a do dia da medição).
2. **Os teus instrumentos**: escreve os nomes dos teus adipómetros e fitas (até 10 de cada). Em
   cada medição escolhes qual usaste, e a Perennia avisa quando comparas medições feitas com
   adipómetros diferentes (cada um mede um pouco diferente: usa sempre o mesmo).
3. **Como medir**: onde e como se toma cada prega e cada perímetro, e as regras (lado direito,
   de pé e relaxado, de manhã em jejum, sem treino antes, pinça 1 cm ao lado dos dedos, leitura
   em 1–2 s, 2–3 leituras por local).

**Uma medição** (**+ Medição**): dia, hora, peso (vem do último peso do diário), as pregas a
medir (Jackson-Pollock 7, Jackson-Pollock 3, Durnin-Womersley 4, todas, ou só a fita), o
adipómetro e a fita. Em cada prega escreves **2 ou 3 leituras separadas por espaço** (aceita
vírgula decimal, «12,5»); conta a mediana (ou a média, nas opções) e, se as leituras se afastam
mais de 2 mm, a linha pede mais uma. Os perímetros (pescoço, ombros, peito, cintura, abdómen,
anca, braço relaxado e contraído, antebraço, pulso, coxa, gémeo) são todos opcionais. O
**Resultado** atualiza-se enquanto escreves:
- a % de massa gorda por **todas** as fórmulas que as medidas permitem — **Jackson-Pollock 7 e 3
  pregas**, **Durnin-Womersley 4 pregas** (densidade → % por **Siri** ou **Brožek**) e a da
  **Marinha dos EUA** (só fita: pescoço, abdómen/cintura e, nas mulheres, anca) — com ★ na
  principal e a **diferença entre fórmulas** (se passar de 5 pontos, a linha diz para confiares
  mais na tendência do que no número);
- a **categoria** (essencial, atleta, em forma, média, elevada; limites do ACE, mudáveis);
- a **massa gorda e magra** (kg), o **IMC**, o **FFMI** (e normalizado a 1,80 m), a
  **cintura/altura** e a **cintura/anca**;
- **Desde a anterior**: os dias, a variação em pontos, kg e cm, e o aviso de adipómetro diferente.

Valores impossíveis (uma prega de 200 mm, uma cintura de 20 cm) são recusados com o nome do
local; o dia não pode ser no futuro. **Evolução** mostra o gráfico de qualquer métrica (% de massa
gorda, massa gorda/magra, peso, soma das pregas, cintura/altura, FFMI ou qualquer prega ou
perímetro) em 90 dias, 6 meses, 1 ano, 2 anos ou tudo, com a variação. O **Assistente de saúde**
(componente «Corpo») lê a última medição e a variação; o agente online também, se autorizares a
categoria saúde.

**No diário:** cada medição escreve a **% de massa gorda** (métrica nova «Massa gorda», grupo
Corpo, criada uma vez), a **cintura** e o **peso** desse dia, com a fonte «body». **Nunca por cima
do que escreveste à mão** nem do que veio do Garmin; ao apagar a medição, saem só os valores que
ela escreveu. Desliga-se em `body_sync_diary`.

**Limites honestos:** as pregas estimam a gordura debaixo da pele; o erro típico é de 3–4 pontos
contra uma DEXA. O que importa é a **tendência** com o mesmo adipómetro, a mesma pessoa a medir e
as mesmas condições. As fórmulas foram feitas em populações gerais: em atletas muito magros ou
pessoas com muita massa gorda erram mais.

**Opções novas** (Definições → Avançado → Saúde):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Altura (`athlete_height_cm`) | 0 a 230 cm | 0 (por definir) | entra na fórmula da Marinha, no IMC, no FFMI e na cintura/altura; muda-se no «O teu perfil» das Medições corporais |
| Medições corporais: pregas a medir por omissão (`body_protocol`) | JP 3, JP 7, DW 4, todas, só fita | JP 7 | as pregas que aparecem numa medição nova (cada medição pode mudar) |
| Medições corporais: leituras de cada prega (`body_reading_mode`) | Mediana, Média | Mediana | como 2–3 leituras do mesmo local passam a um valor |
| Medições corporais: diferença que pede outra leitura (`body_spread_mm`) | 0.5 a 10 mm | 2 mm | se as leituras de uma prega se afastam mais do que isto, a Perennia pede mais uma |
| Medições corporais: fórmula principal (`body_fat_method`) | Automática, JP 7, JP 3, DW 4, Marinha | Automática | a que dá a % de massa gorda, a massa gorda/magra e a categoria; automática = a melhor que as medidas permitem |
| Medições corporais: densidade → % (`body_density_eq`) | Siri, Brožek | Siri |  |
| Medições corporais: categorias de homem (`body_cat_male`) | 4 números «a/b/c/d» | 6/14/18/25 | limites (%) entre essencial, atleta, em forma, média e elevada (ACE) |
| Medições corporais: categorias de mulher (`body_cat_female`) | 4 números «a/b/c/d» | 14/21/25/32 |  |
| Medições corporais: cintura/altura que merece aviso (`body_whtr_warn`) | 0.35 a 0.7 | 0.5 | o Assistente de saúde avisa a partir daqui |
| Medições corporais: peso do diário até (`body_weight_days`) | 0 a 60 d | 7 d | o peso de uma medição nova vem do diário se houver um registo nestes dias (0 = só o do atleta) |
| Medições corporais: passar ao diário (`body_sync_diary`) | sim / não | sim | a % de massa gorda, a cintura e o peso vão para o diário (nunca por cima do que escreveste) |

**Base de dados:** duas tabelas novas, criadas sozinhas ao abrir a Perennia (nada a fazer):
`body_sessions` (uma medição: dia, hora, peso, pregas escolhidas, adipómetro, fita, nota, fonte)
e `body_values` (uma linha por local: as leituras em JSON e o valor que conta). Settings novos:
`body_calipers`, `body_tapes` (os nomes dos instrumentos), `body_metric_seeded` e
`athlete_height_cm`. O **backup** leva tudo no componente **Saúde** (o restauro cria as tabelas se
faltarem). *Rebuild:* sem pacotes novos.

### Ronda 51: o Treinador e o Assistente de saúde a falar com o Claude

O modo **Agente online** já envia mesmo ao **Claude (Anthropic)**. ChatGPT, Gemini e «outro»
continuam só em pré-visualização, e o **LLM local** também (mostra o pedido e os tokens, não
envia).

**Para testar (uma vez):**
1. Instala o pacote oficial da Anthropic no mesmo Python da Perennia: `pip install anthropic`
   (já vem no `requirements.txt`; é opcional: sem ele, tudo o resto funciona igual e o ecrã diz
   o que falta).
2. A credencial — **nunca se escreve na Perennia**, quem a lê é o pacote da Anthropic:
   - o mais simples: `ant auth login` (abre o browser e entra na tua conta da Claude Console;
     não há chave para copiar). Se usares o Claude Code e ele avisar que o seu `/login` está a
     expirar, faz `/login` primeiro, senão o Claude Code pode passar a usar esta sessão da
     Console sem perguntar (e a conversa passa a ser faturada nessa organização);
   - ou uma chave da Console em `ANTHROPIC_API_KEY`, definida antes de abrir a Perennia
     (Windows: `setx ANTHROPIC_API_KEY "…"` e abre uma consola nova; Linux/macOS:
     `export ANTHROPIC_API_KEY=…` na mesma consola onde corres o `perennia.sh`).
3. Abre o **Treinador** (ou o **Assistente de saúde**), em **Aconselhamento** escolhe **Agente
   online**, escreve se quiseres **A tua pergunta** e carrega em **Ver o pedido e enviar ao
   Claude**. Vês o pedido inteiro, os tokens e as categorias partilhadas (podes desligar
   algumas); **Enviar** pede confirmação com o modelo, o limite da resposta e o custo máximo.
4. A chamada corre em segundo plano (vê-se no topo, ao lado de «Perennia», como as
   sincronizações) e a resposta abre num ecrã próprio, com o modelo, os tokens gastos e o
   custo. Fica também no ecrã do Treinador («Resposta do Claude») até fechares a Perennia.
   **Guardar num ficheiro** escreve `data/out/conselhos/<figura>_<tema>_<data>.txt`.

**Modelo e custo.** Por omissão `claude-opus-5-5` (US$ 4 por milhão de tokens enviados e
US$ 20 por milhão de tokens da resposta, preços da Anthropic em novembro de 2026). Para gastar
menos, põe `claude-sonnet-5-5` (US$ 2 / US$ 10) ou `claude-haiku-5-5` (US$ 0,10 / US$ 0,50) em
«Agente online: modelo». Para ver o custo antes de enviar, põe os preços do modelo em
**Definições → Avançado → Agente de IA** («Preço por milhão de tokens enviados / da resposta»).
Um pedido típico do Treinador tem 1 000–3 000 tokens; a resposta inclui o raciocínio do modelo.

**Se correr mal**, a mensagem diz porquê, em português: sem credencial, chave inválida, modelo
inexistente, limite de pedidos, sem internet, tempo esgotado ou recusa do modelo. Nos modelos
que o permitem (Opus 5.5, Opus 5, Sonnet 5.5, Fable 5.1/5.2), uma recusa por segurança passa
automaticamente para outro modelo na mesma chamada («modelo de recurso», desligável); o ecrã
da resposta diz quando isso aconteceu.

**Segurança:**
- a Perennia **não lê nem guarda** a chave: só verifica se a variável existe (ou se há uma
  sessão do `ant auth login`) e o pacote da Anthropic lê-a sozinho. Nada vai para a base, os
  backups, os registos ou as mensagens de erro;
- só segue o que vês em «Ver o pedido»: as categorias autorizadas e os factos do conselho,
  **nunca nada do Strava**; cada envio pede confirmação;
- a resposta fica **só em memória**; só vai para disco se carregares em Guardar.

**Opções novas** (Definições → Avançado → Treinador):

| Opção | Valores | Por omissão | Para quê |
|---|---|---|---|
| Agente online: máximo da resposta (`advisor_online_max_tokens`) | 1024 a 16000 tokens | 8000 | inclui o raciocínio do modelo; abaixo de ~4000 a resposta pode ficar cortada |
| Agente online: esforço (`advisor_online_effort`) | Baixo, Médio, Alto | Médio | quanto o Claude pensa antes de responder |
| Agente online: modelo de recurso (`advisor_online_fallback`) | ligado / desligado | ligado | se o modelo recusar por segurança, a Anthropic tenta outro na mesma chamada |
| Agente online: tempo máximo de espera (`advisor_online_timeout_s`) | 30 a 900 s | 300 s | quanto espera pela resposta |

O «Agente online: modelo» vazio quer dizer `claude-opus-5-5`.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas; as quatro opções ficam em
`settings` só quando as mudas (vão no backup, nas «Definições»). As respostas não se guardam.
*Rebuild:* pacote novo **opcional** `anthropic` (no `requirements.txt` e no `perennia.spec`).

### Ronda 50: ecrã inicial, calendários, eventos, longevidade, GarminDB e gráficos

**Ecrã inicial.** Em cima: **Ginásio, Remo, Natação, Corrida, Ciclismo e Rotas**; em baixo:
**Treinador, Longevidade, Saúde, Inventário de Artigos, Inventário de Exercícios e Estatísticas
Gerais**. A ordem muda-se em **Definições → Ecrã e idioma → Ordem do menu principal**: uma lista
pendente por lugar (escolher um cartão troca-o com o que lá estava; grava logo) e **Repor a ordem
de origem**. Quantos cartões vão na fila de cima: opção `home_tiles_per_row` (6).

**Atleta.** A idade passa a ser a **data de nascimento** (Enter abre o calendário; ←/→ mudam o
ano); a idade calcula-se dela, a cada dia.

**Cores dos desportos.** **Definições → Ecrã e idioma → Cores dos desportos**: uma lista de cores
por desporto. Valem em todo o lado — calendários, legendas, gráficos das Estatísticas Gerais.

**Testes de aptidão como uma sessão.** Na ficha de um teste: **Registar um resultado**, **Editar o
teste** e **Começar o teste** (em baixo à direita, como numa sessão). O ecrã do teste mostra o
**nome**, o **tempo a correr** (cronómetro ou contagem decrescente) e **Começar / Pausar /
Retomar** (Espaço) e **Terminar**; ao terminar pede o resultado (o tempo do cronómetro já vem
escrito quando a unidade é segundos).

**Rotas fixas.** Uma sessão começada **a partir de uma rota** (menu Rotas ou separador GPX) já não
deixa mudar a rota na configuração da sessão («fixa: começaste a partir desta rota»). Num
**segmento**, a rota escolhe-se só ao criá-lo; depois fica fixa.

**GPX → percurso manual (refeito).** Menu Rotas → uma rota → **Converter para percurso manual**: o
perfil de altitude passa a troços com a **posição do rolo** (nível/resistência, no ciclismo) ou a
**velocidade e inclinação da passadeira** (corrida). O resultado é uma **rota** do tipo
**«GPX - MANUAL CONVERTED»** (não um treino), que se usa numa sessão normal: o painel da sessão
mostra o troço em que estás, a posição de agora e a seguinte, e a passadeira acompanha a
inclinação. (O conversor dentro do construtor de treinos continua a fazer blocos de treino.)

**Calendários iguais em todo o lado.** Os calendários de cada desporto (Histórico) usam o mesmo
calendário da página inicial (as mesmas teclas: setas, PgUp/PgDn mês, L/C lista/calendário, clique
num dia) e **um dia abre uma janela** por cima (a do ecrã inicial, filtrada pelo desporto). Os
**blocos de Conditioning** contam no calendário de cada desporto **somados** (3 blocos de corrida
→ uma entrada «Conditioning · 3 blocos» com o tempo e os km); a sessão de Conditioning continua a
aparecer uma vez no calendário do Ginásio.

**Eventos.**
- Tipo **«Único»** (um evento com data, de qualquer desporto — incluindo o ginásio): Treinador →
  Eventos → **+ Evento único**, ou no separador **Eventos → Únicos** de cada desporto. Tem
  desporto, data, prioridade e **«O que cumprir»** (o objetivo; o plano do Treinador começa por ele).
- Os **Iron Challenges** e os **Perennia Games** ganham uma **data (opcional)** no editor
  (Enter abre o calendário, Del tira-a).
- Todos os eventos com data (Únicos, Iron, Games, os do Treinador) ficam **destacados** — moldura
  dourada e «★ nome» — no calendário inicial e nos de cada desporto; os de outros desportos que
  envolvem o ginásio aparecem nos calendários respetivos. Na janela do dia, um evento abre a
  sua ficha.
- O **Treinador conhece os eventos de todos os desportos** (opção `coach_events_days`, 365 dias à
  frente): o «O que fazer hoje» avisa do próximo (≤ 21 dias) e o retrato do agente inclui-os.

**«Prescrito e realizado» sempre com o realizado.** Uma atividade importada (GarminDB,
TrainingPeaks, upload, histórico…) mostra as linhas do que fizeste, lidas do .fit dela (potência
ou ritmo em % do limiar e a FC). Sem .fit, o gráfico escreve os totais da fonte («Realizado:
1:02:03 · 25,10 km · 210 W · FC 145») em vez de «Sem amostras».

**Valores ao passar o rato.** Nos **Infográficos** da sessão e no **Prescrito e realizado**, o rato
por cima do gráfico mostra uma linha ao alto e os valores desse instante (tempo, potência, FC,
altitude, cadência, alvo do bloco). A caixa nunca sai do gráfico.

**Diário de saúde.** Filtros **Fonte** e **Grupo** em cima, à direita (clique, ou **F3** / **F4**).

**Índice de longevidade.** Fica **guardado** e só se recalcula:
- depois de cada **atividade feita na Perennia** (o fim de uma sessão de qualquer desporto, um
  resultado de teste);
- **no fim de cada sincronização** (GarminDB, TrainingPeaks, históricos, upload manual, ficheiros)
  — uma só vez, por muitas atividades que entrem;
- **à mão**: Definições → Geral → **Recalcular o índice de longevidade** (a linha diz quando foi o
  último cálculo e «dados novos» se mudou algo desde então), ou o botão no menu Longevidade.
Abrir a app ou o menu **não** recalcula: mostra o guardado (só a primeira vez, sem nenhum
cálculo, é que o faz). Se os dados mudarem por outro caminho (um valor do diário, a fórmula), o
menu avisa «há dados novos: Recalcular».

**GarminDB.**
- **Configuração editável**: Definições → Ligações externas → **Configuração do GarminDB** (ou, na
  Sincronização, a linha **Limite de atividades**). Cada campo com a descrição: quantas
  atividades em «todo o histórico» (`download_all_activities`) e em «só o mais recente»
  (`download_latest_activities`), as datas de início de cada dado, que dados estão ligados,
  unidades, domínio, dias do checkup e a pasta do relógio. **Guardar** faz uma cópia `.bak` antes.
  A palavra-passe **nunca** aparece nem se grava; a pasta das bases é sempre a da Perennia.
- **O limite das 1000 atividades**: sem «só o mais recente», o GarminDB descarrega as últimas
  `download_all_activities` atividades — a Perennia cria a configuração com **1000** (como o
  exemplo do GarminDB). Com mais de 1000 no Garmin Connect, sobe o número (ex. 5000), faz uma
  sincronização de **Todo o histórico** e, se quiseres, volta a 1000 depois.
- **Diagnóstico do gráfico do dia**: no gráfico do dia, botão **Diagnóstico** — para cada série
  (sono, stress, FC, HRV): quantos pontos há na Perennia nesta janela e no total, o que a última
  importação fez (base lida, linhas lidas e guardadas, e **o motivo** quando nada entrou: dado
  não escolhido na sincronização, base ou tabela inexistente, tabela vazia…) e o que há nas bases
  do GarminDB. **Guardar o relatório** escreve `data/out/sincronizacoes/diagnostico_dia_<dia>.txt`.
- As séries do dia procuram-se também nas bases do **GarminDB 3** (o sono e a HRV na `garmin.db`).

**Agentes de IA online (ChatGPT, Gemini, Claude) — por onde começar.** Por omissão a Perennia é
offline (as regras do Treinador). Para preparar um agente:
1. **Definições → Avançado → Treinador**: «Treinador: aconselhamento» (`advisor_coach_mode`) e/ou
   «Assistente de saúde» (`advisor_health_mode`) = **Agente online**; «Agente online: fornecedor»
   (`advisor_online_provider`: Claude, ChatGPT, Gemini ou outro compatível com OpenAI) e, se
   quiseres, o modelo (`advisor_online_model`).
2. A chave da API **só** numa variável de ambiente, antes de abrir a Perennia:
   `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` ou `PERENNIA_AI_API_KEY` (nunca se
   escreve na Perennia, na base de dados ou nos backups).
3. O que o agente pode ver escolhe-se nas opções de partilha do agente (treino, saúde…).
Nesta versão o agente online fica **preparado**: mostra o pedido e os tokens, sem enviar nada.
(Desde a ronda 51 o **Claude** já envia: ver «Ronda 51».)

**Base de dados (automático, ao abrir):**

| Onde | O quê |
|---|---|
| `athlete.birth_date` (coluna nova, TEXT) | a data de nascimento; `birth_year` acompanha-a |
| `route_manual` (tabela nova) | os percursos «GPX - MANUAL CONVERTED»: desporto, rota de origem, parâmetros e troços (início, comprimento, declive, posição) |
| `routes.kind` | passa a aceitar `manual` |
| `event_dates` (tabela nova) | a data (opcional) dos Iron Challenges e dos Perennia Games |
| `coach_events.kind` | passa a aceitar `single` (sem mudar o esquema) |
| definições `home_tile_order`, `longevity_snapshot`, `intraday_import_log` | a ordem dos cartões; o índice guardado e o registo da última importação das séries (estes dois são caches: não vão nos backups) |

*Backups:* `route_manual` vai nas **Rotas**, `event_dates` nos **Desafios**; os módulos novos
estão na lista de preparação do backup.
*Rebuild:* sem pacotes novos (módulos novos: `manual_routes`, `event_days`, `index_hooks`,
`garmin_config`, `home_settings`, `garmin_config_screens`).

### Ronda 49: os treinos virtuais do Garmin Connect com potência, FC, altitude e cadência

**Porque faltavam.** A potência, a FC, a altitude e a cadência ao segundo de uma atividade
importada vêm do seu **.fit**, que o GarminDB descarrega para `FitFiles/Activities`. A Perennia
ligava o .fit à atividade **só pelo nome** (tem de começar pelo número da atividade, como
`123456_ACTIVITY.fit`, o que os aparelhos Garmin gravam). Nos **treinos virtuais** carregados no
Garmin Connect por outra plataforma (Zwift, MyWhoosh, Rouvy, TrainerRoad…), o Garmin devolve o
ficheiro **com o nome original** (por exemplo `2026-12-01-18-30-12.fit`): a Perennia não o
encontrava e a atividade ficava só com o resumo — sem gráfico, sem NP, sem zonas.

**Agora:**
- um .fit cujo nome não é o de uma atividade liga-se **pela hora de início**: a do
  `activity_<número>.json` que o GarminDB guarda ao lado (`startTimeGMT`) ou, sem ele, a hora da
  atividade; com uma folga de ±120 s (opção **«Garmin: ligar o .fit à atividade pela hora»**,
  `fit_match_tolerance_s`, em Avançado → Ligações externas). A hora de cada ficheiro lido fica
  guardada, para não reler os .fit em cada sincronização;
- o leitor de .fit aceita ficheiros com o **tamanho errado no cabeçalho** (há plataformas que o
  escrevem a 0) ou **cortados no fim** — lê o que lá está; antes recusava-os e a atividade ficava
  marcada como «estragada» para sempre. As que estavam assim são lidas outra vez (uma vez);
- os **registos de tempo comprimido** do .fit passam a ter hora (antes ficavam sem ela);
- a **cadência** entra no gráfico das atividades importadas (com a potência, a FC e a altitude);
- a ficha de uma atividade do Garmin sem .fit diz **«Ficheiro .fit: não encontrado»** (ou «não se
  lê») e o que fazer.

**Para as que já importaste:** basta sincronizar outra vez (ou **Só importar**): as que estão
sem .fit são procuradas de novo. Se mesmo assim ficar «não encontrado», o GarminDB não
descarregou o ficheiro dessa atividade: sincroniza com **Descarregar** e **Voltar a descarregar o
que já existe** ligados, ou carrega o .fit (exportado do Zwift ou do Garmin Connect → «Exportar
original») no **Upload manual**.

*Base de dados:* nada muda (a hora dos .fit lidos guarda-se nas definições, `garmin_fit_starts`).
*Rebuild:* sem módulos nem pacotes novos.

### Ronda 48: o gráfico do dia (sono, stress, FC, HRV) e o sono do GarminDB 4

**O sono e a HRV voltam a entrar.** O GarminDB 4 (o que funciona desde 16/11/2026) guarda o sono
numa base à parte, `sleep.db`, e a HRV noutra, `hrv.db` (tabela `hrv_status_summary`, com outros
nomes de colunas). A Perennia só lia a `garmin.db`: com o GarminDB 4 o sono (total, profundo,
leve, REM, acordado, pontuação) e a HRV (noite, semanal, estado) **não entravam, sem aviso**.
Agora lê-os onde estiverem (o formato antigo continua a servir). Para recuperar o que faltou:
Sincronização → GarminDB → **Um intervalo de datas** desde 16/11/2026 (ou desde quando quiseres)
e **Só importar** — as bases do GarminDB já os têm.

**Gráfico do dia.** No dia do calendário (linha **«Sono, stress e FC do dia»**) e no **Diário
de saúde** (linha **«Gráfico do dia»**). Em 24 h:
- em cima, as **fases do sono** — acordado, REM, leve, profundo — em quatro alturas, como no
  Garmin Connect;
- por baixo, o **stress** em barras de 5 min, pela cor do nível (descanso azul, baixo amarelo,
  médio laranja, alto vermelho), a **FC** numa linha vermelha (escala à direita) e a **HRV** da
  noite em pontos verdes;
- as horas no eixo de baixo e a legenda por baixo do gráfico;
- por baixo: **Body Battery** (máxima, mínima, carregada), **Sono** (o total da noite, as fases
  que cabem no gráfico, a pontuação), **Stress** (a média e quanto tempo em cada nível), **FC**
  (mínima–máxima e a de repouso) e **HRV**.
- **←/→** (ou **Dia anterior** / **Dia seguinte**, em baixo à direita) mudam de dia; não passa de
  hoje.

A **Body Battery ao longo do dia não existe no GarminDB** (nem nas bases dele): só os três
valores do dia, que aparecem por baixo do gráfico. O stress é o que a descarrega, por isso as
barras mostram quase o mesmo.

**Opções novas** (Definições → Avançado → «Gráfico do dia (sono, stress, FC)»):
`garmin_intraday` (trazer as séries ao sincronizar, ligado), `garmin_intraday_days` (guardar os
últimos 365 dias; 0 = todos), `day_chart_start_h` (o gráfico começa às 0 h = o dia de calendário;
das 12 h em diante começa na véspera — 18 mostra das 18 h da véspera às 18 h, com a noite
inteira), e os limites dos níveis do stress `day_stress_low` (26), `day_stress_mid` (51) e
`day_stress_high` (76), os do Garmin.

*Base de dados:* uma tabela nova, **`intraday`** (série, hora, valor, fase, duração, origem), criada
sozinha ao abrir; entra no backup da componente **Saúde**. *Rebuild:* módulos novos —
`perennia/core/intraday.py` e `perennia/ui/day_chart.py`; sem pacotes novos.

### Ronda 47: um só menu Rotas (os .gpx e os segmentos), .gpx do computador na sessão

**Rotas e Segmentos juntaram-se num só cartão: Rotas.** O ecrã inicial passa a ter doze cartões.
O menu Rotas tem os separadores **Rotas (.gpx)**, **Segmentos**, **Perennia**, **Strava** e
**Biblioteca** (Tab/Shift+Tab mudam). Tudo o que era do separador GPX do ciclismo e da corrida
(ronda 46) mudou-se para aqui e **deixou de estar ligado a um desporto**:
- **Enter numa rota** abre as ações, agora com **▶ Começar no ciclismo** e **▶ Começar na
  corrida** (desligados se a rota estiver desativada), **Mudar o nome**, **Objetivo** (escolhes o
  desporto na janela: há um objetivo por desporto), **Associar a um evento** (os eventos em
  configuração dos dois desportos, com o desporto entre parênteses, e «Novo Iron Challenge de
  ciclismo/corrida com esta rota»), **Criar um segmento**, **Converter para modo manual**
  (pergunta ciclismo ou corrida), **Abrir a rota**, **Desativar/Ativar** e **Apagar**.
- Ao lado da lista: o perfil, o traçado no mapa, quantas vezes foi completada e a última, o
  melhor tempo de cada desporto, os objetivos, os eventos e a distância/subida/inclinação máxima.
- Os menus do ciclismo e da corrida ficam só com Treinar, Lista de treinos, Histórico, Eventos,
  Perfil e Estatísticas.

**Ao preparar uma sessão com rota** (ciclismo ou corrida) há duas linhas: **Rota (.gpx)** — uma
das rotas que já estão na Perennia — e **Carregar .gpx do computador** — o .gpx que puseste em
`data/in/gpx` (ou arrasta o ficheiro para a janela). A Perennia **junta logo essa rota à lista do
menu Rotas** e escolhe-a para a sessão. Nas etapas dos eventos (rota fixa) a segunda linha não
aparece e um .gpx arrastado não troca a rota.

**Arrastar um .gpx para a janela** funciona em qualquer ecrã (exceto durante uma sessão): a rota
entra na lista; se estiveres no menu Rotas, ele salta para o separador das rotas com a nova
escolhida; se estiveres a preparar uma sessão, fica a rota da sessão.

**Opções:** o grupo «Separador GPX» chama-se agora **«Menu Rotas (.gpx)»** (as mesmas opções:
`gpx_map_points`, `gpx_list_pct`, `gpx_goal_step_min`, `gpx_goal_max_h`).

**Correções:** havia duas definições da ficha de um segmento da biblioteca no código e valia a
mais antiga — atualizar um segmento da biblioteca a partir do Strava volta a correr em segundo
plano (como na ronda 35), sem prender a janela. A ajuda dizia que se podia arrastar um .gpx para a
janela mas a Perennia só tratava os ficheiros de treino: agora trata os .gpx. Textos cortados nas
ações da rota e na janela da sessão encurtados.

*Base de dados:* nada muda (as mesmas tabelas da ronda 46). *Rebuild:* sem pacotes nem módulos
novos (`perennia/ui/gpx_screens.py` passa a ter o menu Rotas; `route_screens.RoutesScreen` continua
a funcionar como nome antigo).

### Ronda 46: separador Eventos (com «Pronto»), rota fixa nas etapas, separador GPX

**Separador «Eventos» (todos os desportos).** Os **Perennia Games** e os **Iron Challenges**
saíram do Challenge: agora estão no separador **Eventos** do menu de cada desporto (entre
Histórico e Perfil), e é lá que se gerem. Por baixo há dois separadores: **Perennia Games** e
**Iron Challenges** (este só no ciclismo e na corrida). **Tab** passa de um para o outro e, no
último, segue para o separador seguinte do menu (Shift+Tab volta).

**Cada evento tem um estado.** Nasce **em configuração**: juntas e tiras desafios, traças as
etapas, mudas o nome — mas ainda não se faz (Enter numa etapa só avisa; «▶ Começar» está
desligado). Quando está pronto a ser feito, carregas em **Pronto** (pergunta antes). **Pronto é o
estado final**: já não se junta, tira nem retraça nada, e as etapas/desafios fazem-se quantas
vezes quiseres. Enquanto nenhuma etapa/desafio tiver sessões ainda aparece **Voltar a
configurar**; depois da primeira sessão, fica Pronto para sempre (só **Apagar**). Para ficar
Pronto, um Iron Challenge precisa das etapas traçadas e um evento dos Perennia Games de pelo
menos um desafio, todos com treino.

**A rota fica fixa.** Ao começar uma etapa de um Iron Challenge ou um desafio .gpx dos Perennia
Games, a preparação da sessão mostra a rota como **fixa** («fixa: é a rota desta etapa»): não se
escolhe outro .gpx. Revi as outras entradas: o Crit Indoor (o circuito do jogo) também fica fixo;
os treinos dos desafios já vinham fixos (a preparação não deixa trocar o treino).

**Separador «GPX» (ciclismo e corrida).** A gestão dos teus .gpx:
- **+ Carregar .gpx** (em cima, à direita) — os .gpx de `data/in/gpx`.
- A lista mostra todos os .gpx, também os **desativados**; ao lado do escolhido: o **perfil
  altimétrico**, o **traçado no mapa** (início a verde, fim a vermelho), **quantas vezes foi
  completado** e a **última vez**, o melhor tempo de cada desporto, o **objetivo** e os
  **eventos** onde está.
- **+ Segmento** cria um segmento no .gpx escolhido.
- **Enter** num .gpx abre as ações: **▶ Começar** (sessão livre), **Mudar o nome**, **Objetivo**
  (completar **até à data X** — o calendário — e/ou **em X tempo** — lista pendente; um por
  desporto; mostra «em curso», «✓ cumprido» ou «✗ falhado»), **Associar a um evento** (um Iron
  Challenge ou um evento dos Perennia Games **ainda em configuração**, ou um **Novo Iron Challenge
  com este .gpx**), **Criar um segmento**, **Converter para modo manual**, **Abrir a rota**
  (subidas, segmentos, sessões), **Desativar/Ativar** e **Apagar**.
- **Converter para modo manual** abre o construtor de um treino **manual** com o conversor já
  neste .gpx: na corrida a inclinação vai até à **inclinação máxima da passadeira**, no ciclismo
  usa os **níveis do rolo** (os dois nas Definições → Desportos). Guardas o treino como outro
  qualquer.
- Um .gpx **desativado** deixa de aparecer para escolher (sessões, eventos, conversor), mas
  continua no separador GPX (marcado). As **etapas dos eventos** (rotas cortadas de um .gpx) já não
  aparecem nas listas de .gpx nem no menu Rotas — vivem só no evento.
- «Completado» = uma sessão que foi até ao fim do .gpx (ou ≥ 95 % da distância, a opção
  `stage_done_pct`). Vem das sessões: nada se regista à parte.

**Opções novas** (Definições → Avançado → «Separador GPX», que na ronda 47 passou a «Menu Rotas (.gpx)»): `gpx_map_points` (pontos do traçado
no mapa, 300), `gpx_list_pct` (largura da lista, 48 %), `gpx_goal_step_min` (os tempos do
objetivo de 5 em 5 min) e `gpx_goal_max_h` (até 48 h).

**Mais rápido:** as contas por rota (completado, eventos, tempos) e o mapa leem só o que precisam:
o traçado escolhe os pontos na base (sem ler os milhares de pontos de um .gpx enorme), há índices
novos nas sessões de corrida/natação (por rota e por treino) e as preparações das tabelas dos
eventos, da corrida/natação e dos objetivos correm uma vez por base aberta (antes, sempre que se
abria uma lista).

**Correções:** a última distância por baixo do perfil já não sai do gráfico; nos separadores do
menu que abrem um ecrã (Eventos, GPX), Tab/Shift+Tab mudam para o separador vizinho.

*Rebuild:* módulos novos — `perennia/core/route_goals.py`, `perennia/ui/events_screens.py` e
`perennia/ui/gpx_screens.py` — mas **nenhum pacote novo**. A correr do projeto (`Perennia.bat`,
`./perennia.sh`, `python main.py`) basta o `git pull`; com o executável, refá-lo com `build.sh` /
`build_windows.bat` e voltar a correr `criar_atalho_windows.bat`.

**Base de dados:** nada a fazer à mão — tudo se junta sozinho ao abrir:
- `routes` ganha `active` (1 = aparece para escolher) e `kind` (`gpx` ou `stage`); as rotas das
  etapas dos eventos que já existiam são marcadas `stage` sozinhas.
- `iron_challenges` e `pg_events` ganham `status` (`config`/`ready`). **Os eventos que já tinhas
  ficam em configuração**: abre-os e carrega em «Pronto» para os voltares a fazer.
- Tabela nova `route_goals` (os objetivos de cada .gpx). Índices novos `ix_endurance_route` e
  `ix_endurance_workout` em `endurance_sessions`.
- Os backups levam tudo: `route_goals` vai com as «Rotas»; o estado dos eventos com os
  «Desafios». Repor um backup antigo volta a marcar as etapas como etapas.

### Ronda 45: ERG Adaptativo no remo, Iron Challenges, Perennia Games

**Remo: ERG Adaptativo (para o Domyos 500B e outros remos só com níveis).** O remo não sabe
travar até uma potência, mas a Perennia sabe mudar-lhe o nível. Dizes que queres remar a X watts e
ela sobe ou desce a resistência até lá chegares — **sem estar sempre a mexer**:
- decide pela **média dos últimos 10 s** (uma remada fraca não muda nada);
- há uma **tolerância** de ± 10 % à volta do alvo: dentro dela o nível não muda;
- fora dela, só muda se lá ficar **8 s seguidos**, e muda **um nível de cada vez** (abaixo do
  alvo → mais resistência; acima → menos);
- depois de mudar, **espera 20 s** antes de decidir outra vez (a potência leva tempo a
  acompanhar o nível novo); sem remar, não decide nada;
- **aprende**: guarda o nível que serviu para cada alvo e a sessão seguinte com o mesmo alvo
  começa nesse nível.

Exemplo: alvo 100 W, tolerância 10 % (90–110 W). Remas a 70 W → passados 8 s sobe para o nível 2;
se continuares abaixo, 20 s depois sobe para o 3. Ao 95 W fica quieto.

Onde está:
- **Remo → Sessão de treino → ERG Adaptativo** — escolhes a **potência alvo** e a
  **tolerância** (listas pendentes: Enter abre, escreve-se para filtrar) e começas.
- **Treinos do remo → + Novo treino** → o tipo agora tem 3 escolhas: ERG, Manual e **ERG
  Adaptativo**. Num treino ERG Adaptativo o alvo é o meio da faixa de watts de cada bloco (e,
  se o bloco tiver um nível, começa nele). A tolerância escolhe-se na preparação da sessão.
- Na sessão, a linha do plano mostra «ERG Adaptativo · alvo 100 W ± 10 % · média 94 W · nível 3
  ✓» (↑ abaixo, ↓ acima, ✓ dentro), e cada mudança de nível dá um aviso. Se mudares o nível à
  mão, ele segue o teu.

**Iron Challenges (ciclismo e corrida).** Um .gpx enorme — a **N2**, de Chaves a Faro, por
exemplo — feito por etapas, quando quiseres. Em **Challenge → Eventos → Iron Challenges → +
Novo**: dás-lhe um **nome**, escolhes a **rota** (das tuas Rotas ou um .gpx novo) e traças as
**etapas**: **N etapas iguais**, **de X em X km** ou **nos km que escreveres** (ex.: `110, 230,
405` — onde acaba cada etapa); a linha «Fica assim» mostra logo quantas ficam e de que tamanho.
Cada etapa fica como uma rota própria («N2 · Etapa 3», nas Rotas). No desafio, **Enter numa
etapa** abre a preparação da sessão já com essa rota (a janela de sempre: aparelhos, modo,
treino, auto lap). Uma etapa fica **feita** (✓ e o teu melhor tempo) quando uma sessão nela vai
até ao fim da rota, ou a ≥ 95 % da distância. Podes repeti-las: fica a melhor. Quando todas
estão feitas, o desafio está **completo** e mostra o tempo total. **Editar** muda o nome e volta a
traçar as etapas (as que ficam iguais guardam o que já fizeste); **Apagar** tira o desafio e as
rotas das etapas (o .gpx original e as sessões ficam).

**Perennia Games — o grande evento (todos os desportos).** Em **Challenge → Eventos → Perennia
Games → + Novo evento** dás o **nome** ao evento; depois **+ Desafio** junta os desafios desse
desporto:
- **Ginásio:** **Construir no Conditioning** (o construtor de treinos de Conditioning — blocos
  de vários desportos) ou **Copiar um treino de Conditioning**. O resultado é o tempo da sessão.
- **Ciclismo, corrida, remo e natação:** **Construir um treino** (o construtor de blocos) ou
  **Copiar um dos teus treinos**.
- **Ciclismo e corrida, também com .gpx:** **Uma etapa: um .gpx** (o .gpx inteiro é um desafio;
  repete para juntar vários — um Tour) ou **Etapas: um .gpx partido** (como uma Volta a França: N
  etapas, de X em X km ou nos km que escreveres; cada etapa é um desafio).

Cada desafio faz-se **quantas vezes quiseres** (Enter → **▶ Começar**): conta o melhor resultado
e a janela do desafio mostra as tentativas (★ a melhor). O evento mostra «3/5 desafios» e,
quando estão todos feitos, **✓ completo** com o **tempo total** (a soma dos melhores — a
classificação geral). Os treinos e planos dos desafios ficam **só no evento** (não aparecem nas
listas de treinos); **Editar o treino** abre-os no construtor. **Tirar do evento** e **Apagar** o
evento não tocam nas sessões feitas.

Os resultados (Iron e Games) não se registam à parte: vêm das **sessões** que fizeste (por isso
apagar uma sessão tira-a também dos resultados).

**Opções novas** (Definições → Avançado):
- **Remo · ERG Adaptativo:** `row_adaptive_target_w` (potência alvo por omissão, 100 W),
  `row_adaptive_tolerance_pct` (tolerância, 10 %), `row_adaptive_window_s` (média da potência:
  últimos 10 s), `row_adaptive_hold_s` (fora da tolerância durante 8 s), `row_adaptive_settle_s`
  (depois de mudar, esperar 20 s), `row_adaptive_step` (níveis por mudança, 1) e
  `row_adaptive_learn` (aprender o nível de cada alvo, ligado).
- **Iron Challenges e Perennia Games:** `iron_default_stages` (etapas iguais por omissão, 10),
  `iron_default_stage_km` (de X em X km por omissão, 100 km), `stage_done_pct` (uma etapa conta
  como feita com 95 %), `stage_min_km` (etapa mais curta, 1 km) e `stage_max` (máximo de etapas,
  60).

*Rebuild:* módulos novos — `perennia/core/adaptive_erg.py`, `stages.py`, `iron.py`,
`pgames.py`, `perennia/ui/iron_screens.py` e `pgames_screens.py` — mas **nenhum pacote novo**. A
correr do projeto (`Perennia.bat`, `./perennia.sh`, `python main.py`) basta o `git pull`; com o
executável, refá-lo com `build.sh` / `build_windows.bat` (o `.spec` já apanha todos os módulos da
`perennia`) e voltar a correr `criar_atalho_windows.bat`.

**Base de dados:** nada a fazer à mão. As tabelas novas `iron_challenges`, `iron_stages`,
`pg_events` e `pg_challenges` criam-se sozinhas da primeira vez que abres os ecrãs (ou ao fazer
um backup), e a coluna nova `strength_sessions.plan_id` (de que plano de Conditioning veio a
sessão) junta-se sozinha ao abrir o ginásio. As opções e a memória do ERG Adaptativo
(`row_adaptive_levels`) vão para `settings`. Os backups levam tudo: as tabelas novas na
componente «Desafios», as opções nas «Definições». As sessões de Conditioning de antes ficam com
`plan_id` vazio (não contam para nenhum evento — nenhuma o podia ter).

### Ronda 44: Volta na sessão livre, declive, Conditioning como nas Definições, rampas no .fit

**Corrida e remo: a sessão começa sem aviso.** Já não aparece «A contar!» (corrida) nem «A
remar!» (remo) quando a sessão começa. O rodapé deixa de dizer «Espaço começa» depois de
começares, e o passo da inclinação que lá aparece é o das Definições (já não um «0,5» fixo).

**Botão Volta na sessão livre.** Numa sessão **livre** de corrida, natação ou remo **sem volta
automática**, há um botão **Volta** (com a bandeira) em cima à direita, ao lado de Pausa e
Terminar — faz o mesmo que a tecla **L**. Com a volta automática ligada (por tempo ou distância)
o botão não aparece; num treino, cada bloco continua a ser uma volta.

**Corrida manual: o Declive aparece.** A métrica **Declive** (inclinação da passadeira) mostrava
sempre «—»: agora mostra o valor que escolheste com os − / + (ou ↑ / ↓), tal como a Velocidade.

**Conditioning: corrida e remo tal e qual estão nas Definições.** Num bloco de passadeira ou de
remo, o corpo do ecrã segue a **disposição** desse desporto (Definições → Sessões → Ecrã da
sessão → Disposição): os **quadrados de métricas**, o **estado e plano** (o passo, a barra do
tempo e a caixa do aparelho), o painel das **voltas**, o **gráfico ao vivo** e o **tempo em cada
zona de FC** — no sítio e no tamanho que lhes deste. O gráfico ao vivo usa as métricas escolhidas
para esse desporto e continua de um bloco para o outro do mesmo desporto (cada volta deixa um
traço). No remo, os quadrados vão até 12 por página e **V** muda de página, como na sessão de
remo; as médias (potência, voga, melhor ritmo, kcal, metros por remada…) contam-se no bloco.
Ciclismo, ginásio e descanso ficam como estavam.

**Gráficos: as legendas do tempo já não se encavalitam.** Num gráfico estreito (ex.: o gráfico
ao vivo num painel pequeno) o eixo de baixo mostra só as legendas que cabem lado a lado.

**Janela estreita.** Na corrida e no remo, se os botões não cabem em cima, a **Volta**, a
**Pausa** e o **Terminar** ficam só com o ícone (como na Conditioning) em vez de descerem para
cima do rodapé; os cartões de **Velocidade** e **Inclinação** encolhem para caber (o número
também) e os valores dos quadrados são medidos com a letra a sério (já não saem do quadrado).

**Ciclismo: treinos para o Edge / ELEMNT (o post do Reddit).** O que a Perennia já fazia, e o
que muda:
- **Importar** — já lia **.zwo** (Zwift / WhatsOnZwift), **.erg** e **.mrc** (TrainingPeaks,
  intervals.icu, Golden Cheetah) e **.fit** de treino (Garmin Connect, TrainingPeaks,
  intervals.icu): Ciclismo → Treinos → Importar (ficheiros em `data/in/treinos`). **Novo:** as
  rampas que vêm num .fit em degraus curtos (é assim que esses programas as exportam) voltam a
  ser **rampas**.
- **Exportar** — já gravava .zwo, .erg, .mrc e .fit. **Novo:** no .fit as **rampas vão em
  degraus curtos e planos** (15 s por omissão, no máximo um por 1 % da FTP, porque o .fit guarda %
  inteiras), para subirem suaves no Edge e no ELEMNT — antes eram degraus de 1 minuto. Se o
  treino passasse do máximo de passos que os aparelhos aceitam, os degraus alongam-se.
- **O aparelho comanda o rolo** — um treino .fit em % da FTP, no Edge, comanda o rolo em ERG
  sem telemóvel nem computador. **Novo:** em Definições → Treinos e importação → **Pasta de
  treinos do aparelho** escreves a pasta do Edge ligado por USB (ex.: `E:\Garmin\NewFiles`);
  em Exportar aparece **Enviar para o aparelho (.fit)**, que grava lá o .fit. Desliga o Edge e
  liga-o: o treino aparece nos Treinos. (O ELEMNT e os Edge mais recentes que ligam por MTP não
  aparecem como pasta: copia o .fit de `data/out/treinos` com a app do aparelho.)
- **Sincronizar com o Garmin Connect ou a Wahoo «num clique»** — isso é pela internet (as APIs
  deles): fica para quando ligarmos as componentes online. Por agora, sem nuvem.

**Opções novas** (Definições → **Treinos e importação**): `fit_ramp_step_s` (Exportar .fit:
degrau das rampas, 15 s), `fit_max_steps` (Exportar .fit: máximo de passos, 100) e
`device_workouts_dir` (Pasta de treinos do aparelho, vazio).

**Outras correções:** o ecrã da Conditioning lê a FTP do remo uma vez (não a cada desenho); a
sessão de corrida lê os limites dos aparelhos ao entrar (e de novo ao voltar das Definições), em
vez de a cada desenho; a disposição da Conditioning só se refaz quando muda o tamanho do corpo.

*Rebuild:* **não há módulos nem pacotes novos**. A correr do projeto (`Perennia.bat`,
`./perennia.sh`, `python main.py`) basta o `git pull`; com o executável, refá-lo com `build.sh` /
`build_windows.bat` e voltar a correr `criar_atalho_windows.bat`.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas: as três opções novas vão para
`settings` (os backups levam-nas com as «Definições»).

### Ronda 43: suplementação, Pista e Crits, notas do bloco, velocidades dos blocos

**Saúde: a suplementação.** No Diário há duas perguntas novas (grupo da alimentação):
- **«Tomei suplementação?»** (sim/não);
- **«Suplementos tomados»** — só aparece quando respondes **sim**. Enter abre a lista com
  caixas ☐ (Creatina, Proteína, Vitamina D, Ómega 3, Magnésio, Eletrólitos, Cafeína,
  Multivitamínico, Ferro, Colagénio) e marcas os do dia. **+ Novo suplemento** junta um à lista
  (fica para os dias seguintes) e vem já marcado. A lista é a das opções da pergunta: em Saúde →
  Métricas também a podes editar.
- É um tipo de pergunta novo, **escolha múltipla**, que podes usar nas tuas perguntas. No .csv
  (exportar/importar) as escolhas vão separadas por `|` (ex.: `Creatina|Magnésio`).

**Ciclismo: a Pista.** Em **Sessão de treino** há uma modalidade nova, **Pista** (velódromo de
250 m), entre o Challenge e os Testes:
- **Rolar no velódromo** — sessão livre numa pista plana de 250 m (rota gerada pela Perennia).
- **Treinos de pista** — Sprints lançados, Perseguição 4 × 1 km, Omnium (resistência e
  acelerações) e Quilómetro. São treinos normais da lista do ciclismo com a etiqueta `Track`:
  qualquer treino teu com essa etiqueta também aparece aqui.
- **Jogos de pista** — contra os bots, com aspiração (rodar na roda gasta menos) e sem rota:
  - contra o tempo: **Sprint · 200 m lançados** (2,5 voltas de lançamento), **Quilómetro** e
    **Perseguição 4 km** (partida parada; ganha o melhor tempo — na tabela, o menor é o melhor);
  - em pelotão: **Scratch** (20 voltas), **Tempo race** (a partir da 5.ª volta, 1 ponto ao
    primeiro de cada volta), **Corrida por pontos** (32 voltas, sprint a cada 8 com 5-3-2-1; o
    último vale o dobro), **Eliminação de pista** (a cada duas voltas sai o último) e o
    **Omnium** (Scratch, Tempo race, Eliminação e Corrida por pontos seguidas; cada prova dá
    pontos pelo lugar, a corrida por pontos soma os seus).
- **Crits** — **Crit**: circuito de 1 km com 4 curvas (trava-se para 32 km/h e sai-se a
  sprintar; as mudanças de velocidade fazem a prova). **Crit Indoor**: um circuito de 1,2 km com
  **rampas curtas e abruptas** (5–8 %): a mudança de velocidade vem da inclinação, e o rolo
  sente-as (a rota é gerada e fica nas tuas Rotas).
- Os jogos de Pista e os Crits também estão no **Challenge** do ciclismo, debaixo dos títulos
  «Pista» e «Crits» (a Eliminação clássica continua no topo). Nas provas em pelotão e nos
  Crits começam 5 bots.

**Ginásio: as notas do bloco na sessão.** As notas que escreves para um bloco no construtor
(⋮ → Notas) aparecem na sessão de treino enquanto fazes os exercícios desse bloco — «Notas do
bloco: …», por cima do objetivo e do exercício seguinte. O mesmo nos blocos de ginásio da
Conditioning (por baixo da linha da série).

**Corrida: a velocidade e a inclinação vêm dos blocos.**
- Num **treino** de corrida já não se pergunta a «Velocidade inicial da passadeira» (só na
  sessão livre). A sessão começa com a velocidade do 1.º bloco e muda sozinha em cada bloco: a
  que escreveste no construtor ou, sem ela, a do **ritmo alvo do bloco** (a meio do intervalo).
- Num bloco de **passadeira da Conditioning** é igual: cada passo põe a velocidade e a
  inclinação do passo quando começa. Podes sempre corrigir com os seletores − / + do topo.

**Sessão de Conditioning.**
- A linha por baixo do exercício — **SÉRIE 1/3 · 10 repetições · 0:16** — tem tudo o mesmo
  tamanho, menor do que o nome do exercício. Com 1 é «1 repetição»; num complexo são **rondas**
  («3 rondas»).
- **Tempo total**, **Bloco** e **Próximo bloco**: os três com o mesmo tamanho e na cor do texto
  (branco no tema escuro).
- **Os quadrados de cada bloco são os do layout desse desporto** (Definições → Ecrã da sessão):
  corrida, remo e ginásio mostram as métricas que escolheste, pela mesma ordem (até 8). Na
  Conditioning, as métricas «da volta» são as do bloco (Tempo do bloco, Ritmo do bloco…).
- A caixa do aparelho (ex.: «PASSADEIRA · 8,2 km/h · 0 % · → a seguir …») já não sobrepõe o
  título ao valor. Numa janela estreita os botões ficam na linha de cima (a Pausa e o Terminar
  só com o ícone) e o corpo nunca lhes passa por baixo; os valores dos seletores nunca ficam com
  «…».

**Opções novas** (Definições → Avançado → **Pista e Crits**), que antes eram valores fixos:
`track_scratch_laps` (Scratch: voltas, 20), `track_tempo_laps` (Tempo race: voltas, 20),
`track_points_laps` (Corrida por pontos: voltas, 32, de 8 em 8), `track_crit_laps` (Crit: voltas,
20), `track_crit_corner_kmh` (Crit: velocidade nas curvas, 32 km/h) e `track_crit_indoor_laps`
(Crit Indoor: voltas, 8). O Omnium mantém as distâncias das suas provas.

**Outras correções:** os botões de uma barra que não cabe nunca saem pela esquerda do ecrã e os
indicadores (valores dos seletores) não encolhem; o ecrã da Conditioning lê o layout uma vez (e
de novo ao voltar das Definições), em vez de a cada desenho; os treinos de pista e as rotas
geradas não se duplicam depois de um restauro.

*Rebuild:* há **um módulo novo** (`perennia/core/track_games.py`), sem pacotes novos. A correr do
projeto (`Perennia.bat`, `./perennia.sh`, `python main.py`) basta o `git pull`; com o executável,
refá-lo com `build.sh` / `build_windows.bat` e voltar a correr `criar_atalho_windows.bat`.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas. As duas perguntas da
suplementação entram em `metric_defs` sozinhas da primeira vez que abres a Perennia (a lista de
suplementos fica na coluna `choices`, em JSON, e os do dia em `daily_values.txt`); os treinos de
pista entram em `workouts` (com a etiqueta em `workout_tags`) quando abres a Pista; as rotas do
velódromo e do Crit Indoor em `routes` quando as usas. Marcas novas em `settings`:
`health_supplements_seeded` (vai com a Saúde nos backups), `track_workouts_seeded` e
`generated_routes`; as seis opções da Pista e dos Crits também ficam em `settings` (vão com as
Definições nos backups).

### Ronda 42: sessão de Conditioning como as outras, seletores manuais, «Começar já»

**Treino de Conditioning — a ficha e a edição.**
- Na Lista de treinos do ginásio, a ficha de um treino de Conditioning tem o título
  **«Ginásio»**, como os outros treinos.
- A **editar** um treino de Conditioning (Editar, na ficha) já não há **Começar** nem **Apagar**
  (estão na ficha). Só o treino montado na hora («Montar um treino e começar») tem «Começar».
- **Configurar sessão de treino** abre o **popup**, como nas outras modalidades: **Aparelhos**
  (Enter abre o emparelhamento) e **Auto lap** bloqueado («a cada bloco»); **Começar** abre a
  sessão.

**Sessão de Conditioning.**
- **Pausa** e **Terminar** em cima, à direita (o Terminar a vermelho), como nas sessões dos outros
  desportos, na linha por baixo do subtítulo; a faixa dos blocos fica logo a seguir.
- **Saltar bloco** — passa à **parte seguinte** do bloco em curso: o exercício seguinte num bloco
  de ginásio (ex.: 6 exercícios, estás no 2.º → passa ao 3.º) ou o passo seguinte num bloco por
  tempo (corrida, ciclismo, remo). Só está ligado quando o bloco está dividido e ainda há uma
  parte a seguir. Tecla **S**.
- **Saltar bloco completo** — passa ao **bloco seguinte do treino** de Conditioning (no último,
  o treino fica cumprido). Tecla **N**.
- Num bloco por tempo, a **barra do tempo** do passo (ou do bloco) **vai encolhendo** até ao fim,
  com as cores de aviso (amarelo, vermelho, preto) e o tempo que falta ao lado — como nas sessões
  de corrida e ciclismo.
- Saiu o texto «Velocidade (km/h) … Enter · Tab muda de campo». No lugar, **seletores** em cima, à
  direita: **− velocidade +** e **− inclinação +** na passadeira, **− nível +** no remo e no
  ciclismo manual (ERG não tem: é a Perennia que manda). Os mesmos com ←/→ e [ ]. No ginásio há
  o botão **Lap** (acaba a série / o descanso, como o Espaço).

**Sessões manuais: os seletores no topo.**
- **Corrida** (livre ou com treino, quando a passadeira não é comandada pela Perennia): em cima, à
  direita, **− velocidade +** e **− inclinação +**, ao lado de Pausa e Terminar — para dizer à
  Perennia o que mudaste na passadeira. Com a passadeira comandada (ERG) não aparecem.
- **Ciclismo manual** (um treino «Manual», ou um rolo que não aceita comandos): o − + do topo passa
  a ser **«Resistência: nível N»** — diz à Perennia o nível que puseste no rolo (de 1 ao número de
  níveis de Definições → «Rolo sem ERG»). Num treino, cada mudança fica registada ao lado do plano
  do bloco (como a resistência do remo). Em ERG continua a ser a intensidade; num passeio com rolo
  inteligente, a sensação do declive.

**Saltar os 15 s antes da sessão.** A janela da contagem tem **Começar já** (ou Espaço / Enter) e
**Cancelar** (ou Esc), em todos os desportos. O tempo da contagem continua a ser a opção
`session_countdown_s` (0 = começa logo).

**Outras correções:** a mensagem do topo, numa sessão, fica numa linha (não desce para cima dos
botões); os botões que não cabem encolhem sem nunca alargar os pequenos (− +); o texto das
Definições sobre o tamanho da letra diz onde se muda agora («Aa» no topo, Ctrl +/−).

**Base de dados:** nada a fazer. Não há tabelas, colunas nem opções novas: as mudanças de nível do
rolo ficam no registo de alterações dos blocos que já existia, e as séries do ginásio da
Conditioning nas voltas (`strength_laps`).

### Ronda 41: Backspace carregado, letra na sessão, Conditioning por desporto, atalhos Shift

**Escrever: Backspace carregado apaga seguido.** Em qualquer campo de texto (nomes, notas,
objetivos, pesquisa…), manter o Backspace carregado apaga carácter a carácter, como num editor
(começa ao fim de 450 ms e apaga um a cada 35 ms — opções `key_repeat_delay_ms` e
`key_repeat_rate_ms`). Fora de um campo de texto, o Backspace continua a ser um toque só (lá
apaga linhas, e não pode apagar várias sem querer).

**Configurar a sessão: sem tamanho de letra.** A linha «Tamanho da letra» saiu da configuração
da sessão de todos os desportos — e a zona no canto de baixo à esquerda com potência, FC… era a
pré-visualização dela: saiu também.

**O tamanho da letra, na sessão.** O botão **Aa 100 %** no topo (ao lado do relógio) abre a
lista dos tamanhos, em qualquer ecrã — também a meio de uma sessão (a sessão continua por baixo).
No teclado: **Ctrl +** / **Ctrl −** (5 % de cada vez) e **Ctrl 0** (100 %). Muda **já**, no
ecrã que está aberto, e fica gravado (é a mesma opção de Definições → Aspeto, `ui_font_pct`).

**Calendário do ecrã inicial: a legenda.** Por baixo do mês, ■ Ciclismo ■ Corrida ■ Natação
■ Remo ■ Ginásio ■ Outros, com as cores das opções. (E o botão «Escolher data» já não tem o
ícone por cima do texto.)

**Lista de treinos: Duplicar e Apagar logo na lista.** Em todos os desportos, com um treino
escolhido: **Duplicar** (ou **D**) cria «<nome> (cópia)» com tudo — blocos, objetivo, notas do
treinador, tipo e tags — e escolhe-a; **Apagar** (ou **Del**) pergunta antes; **Apagar em bulk**
para vários. A ficha de cada treino também tem **Duplicar** e **Apagar**.

**Ginásio → Treinar → Sessão de treino.** Ao escolher uma modalidade (Força, HIIT,
Calisténicos…) ficam só **Treino livre**, **Treino surpresa** e **Carregar treino**. **Treino
livre por blocos** (pergunta a modalidade), **Do computador**, **Challenge** e **Testes** estão
no menu de iniciar a sessão (o de cima, com as modalidades).

**Treino de Conditioning: a ficha.** Escolher um treino de Conditioning (na Lista de treinos,
na modalidade ou na sessão de treino) abre a **ficha**, como os outros treinos: o objetivo, o
gráfico dos blocos com a **cor de cada desporto**, cada bloco, e **Editar · Duplicar · Apagar ·
Planear · Exportar (.json / .txt) · Configurar sessão de treino**. Planeado no calendário, abre
a mesma ficha.

**Construtor de Conditioning: os botões dos blocos.** **Adicionar bloco · Editar bloco N ·
Duplicar bloco · Eliminar bloco** estão em baixo, à esquerda, por cima do «Voltar», com o mesmo
estilo dele e um ligeiro fundo azul (desligados quando não há bloco escolhido). As cores da
faixa são as do calendário.

**A sessão de Conditioning é a do desporto do bloco.** Com um treino (imagens conditioning_1
e conditioning_2):
- em cima, a **faixa dos blocos**: o bloco em curso **destacado** (cor cheia, contorno e a
  barra do que já passou), os outros **desvanecidos**, os feitos com «✓»;
- **Tempo total de treino**, **Bloco N / M · <desporto>** e **Próximo bloco**;
- **passadeira, ciclismo, remo**: tempo do bloco, o que falta, FC e zona, velocidade e
  inclinação / potência e alvo / distância, ritmo e voga; o **PASSO** em curso com o alvo; e a
  caixa do aparelho «8,2 km/h · 0 % → a seguir <passo seguinte>» ou, no último passo, o nome do
  bloco seguinte. Os campos escrevem-se: o número + **Enter** (Tab muda de campo: velocidade,
  inclinação, total no visor…); ←/→ e [ ] ajustam;
- **ginásio**: como a sessão de ginásio — o **nome do exercício** por cima, **SÉRIE 1/3**, as
  **repetições** e o tempo, os números e a lista dos exercícios do bloco. **Espaço** acaba a
  série (começa o descanso), outra vez começa a série seguinte; depois da última, o bloco
  seguinte. Cada série fica registada (exercício, repetições, carga) — conta para a evolução de
  cada exercício. O bloco de ginásio acaba quando acabam as séries (não pelo tempo estimado).

**Sessão de ginásio: «SÉRIE 1/4».** Em cima: o **nome do exercício** e, na linha de baixo,
**SÉRIE 1/4** (a série e o total do exercício), as **repetições** (e a carga) e o tempo — como
na imagem «sessao_treino_gym». No descanso: «DESCANSO · a seguir: série 2/4» e a contagem.

**Sem «Voltar» nas sessões.** Em nenhuma sessão de treino (ciclismo, remo, corrida, natação,
ginásio, voltas e Conditioning) há o botão «Voltar»: sai-se com **Terminar** (F10, pergunta) ou
**Pausa** (Esc).

**Atalhos dos construtores: Shift + tecla** (blocos, ginásio e Conditioning; os de cada um no
rodapé e todos com **Shift+H**): **A** adicionar bloco · **E** editar bloco (Conditioning) /
juntar exercício (ginásio) · **D** duplicar · **X** eliminar · **G** guardar · **N** notas do
treinador · **O** objetivo · **T** tags · **P** planear · **C** começar · **W** Treinador ·
**1…6** bloco Z1…Z6 · **R** descanso. Num campo de texto, Shift+letra escreve a maiúscula.

**Listas e paginação.** A mudança de página (◀ Página X de Y ▶) também fica no sítio certo nos
ecrãs que se desenham à sua maneira (a sessão de ginásio): à direita do «Voltar», ou no canto
quando ele não existe.

**Base de dados:** nada a fazer. Não há tabelas nem colunas novas: as séries do ginásio da
Conditioning gravam-se como voltas de força (`strength_laps`, que já existia), as duas opções
novas na tabela `settings` (os backups levam-nas com as «Definições»).

### Ronda 40: Conditioning editável, duração só do que é tempo, tempo de cada série, complexos

**Conditioning: abrir um treino para o editar.** Escolher um treino de Conditioning guardado (na
Lista de treinos do Ginásio, na modalidade Conditioning ou em **Sessão de treino → Conditioning**)
já não começa logo: abre o treino, onde se vê, se muda e se começa com **▶ Começar**.

**Conditioning: editar um bloco.** No construtor, com um bloco escolhido, há a linha
**Editar o bloco N (E)** — ou a tecla **E**, ou um segundo clique no bloco da faixa. Abre o
construtor desse bloco (séries, alvos, tempos) e **Atualizar bloco** grava-o no treino. Os
descansos continuam a mudar com ←/→ na linha deles.

**Ginásio: a duração só aparece quando há tempo.** Um treino (ou bloco) de exercícios medidos em
repetições **não mostra duração** — deixou de se inventar ~3 s por repetição. Se tiver exercícios
medidos em tempo (prancha 45 s…), mostra só esse tempo (com os descansos a seguir). Vale para as
listas, a ficha do treino, o construtor, o treino surpresa e o calendário. A intensidade e a
carga do treino continuam a ser estimadas como antes (por dentro).

**Ginásio: o tempo de cada série, para ver a evolução.** Num treino planeado, cada série já
guardava quando começou e acabou; agora esse tempo **conta como métrica**:
- em **Estatísticas por exercício** há **Tempo por série**, **Série mais rápida** e **Segundos
  por repetição** (no gráfico, «Melhor» é o mais baixo) — «10 flexões em 20 s, agora em 7 s»;
- em **Editar séries** (depois da sessão) cada série tem **Tempo da série**: escreve os segundos
  para corrigir (por exemplo, se te esqueceste de terminar a série a tempo). Vazio volta ao do
  relógio.

**Complexos de kettlebell: repetições de cada exercício.** Num complexo com 3 exercícios, o
construtor mostra **Rondas** e uma coluna por exercício (Swing, Clean, Press…), já com as
repetições da definição do complexo; mudam-se série a série. Na sessão, o painel mostra o que se
pede («Swing 5 → Clean 3 → Press 4») e fica registado o que se fez em cada exercício
(rondas × repetições). Os treinos de antes ganham as colunas ao abrir no construtor.

**Base de dados:** duas colunas novas em `strength_sets`, criadas sozinhas ao abrir (nada a fazer):
`set_s` (o tempo da série corrigido à mão) e `part_reps` (as repetições de cada exercício do
complexo, por ronda). Os backups levam-nas com as Sessões. A descrição está no DB.md.

### Definições → Avançado (as opções afináveis)

Tudo o que antes estava «escrito no código» e faz sentido mudares está agora em **Definições →
Avançado**. Os números mudam com ←/→ (Shift: 10 passos) ou escrevendo o valor (só conta se estiver
dentro dos limites); as escolhas abrem uma lista (Enter ou clique); o texto escreve-se. Como o resto
das Definições, **só fica gravado com Guardar** (Ctrl+S). Cada linha diz quando o valor já não é o
de omissão. Não estão disponíveis durante uma sessão.

| Opção | Limites | Por omissão | Para quê |
|---|---|---|---|
| **Sessões e aparelhos** | | | |
| Contagem antes de começar (`session_countdown_s`) | 0 a 60 s | 15 s | segundos de contagem antes de qualquer sessão (0 = começa logo) |
| Parar sozinho ao concluir o treino ou challenge (`session_auto_finish`) | ligado/desligado | ligado | quando acaba o último bloco, o challenge, o teste ou o plano de voltas o tempo pára e abre-se o ecrã de guardar (a sessão livre nunca pára sozinha) |
| Conditioning: um descanso novo dura (`cond_rest_default_s`) | 10 a 900 s | 120 s | o tempo de um bloco de descanso acabado de juntar ao treino de Conditioning (ronda 26) |
| Conditioning: bloco de ginásio sem exercícios (`cond_gym_block_default_s`) | 60 a 3600 s | 900 s | quanto conta um bloco de ginásio em que só marcas os exercícios na sessão (ronda 26) |
| Pausa automática ao fim de (`auto_pause_after_s`) | 1 a 30 s | 3 s | segundos sem pedalar até a sessão pausar (se a pausa automática estiver ligada) |
| Aparelho sem dados ao fim de (`device_stale_after_s`) | 2 a 30 s | 5 s | segundos sem receber um valor até um sensor contar como perdido |
| Procura Bluetooth: duração (`ble_scan_s`) | 3 a 30 s | 8 s | quanto tempo a procura de aparelhos Bluetooth escuta (mais tempo encontra mais) |
| Procura ANT+: duração (`ant_scan_s`) | 3 a 60 s | 12 s | quanto tempo a procura de aparelhos ANT+ escuta (mais tempo encontra mais) |
| Duração dos avisos (`message_seconds`) | 2 a 20 s | 6 s | quanto tempo fica no topo a mensagem («Guardado», «Exportado»…) |
| Passadeira: velocidade máxima à partida (`treadmill_start_speed_max_kmh`) | 8 a 40 km/h | 25 km/h | o máximo que a lista de velocidades da passadeira oferece ao começar |
| Força: passo da carga (`strength_load_step_kg`) | 0.25 a 20 kg | 2.5 kg | quanto muda a carga de uma série com cada toque nas setas |
| Força: passo do RPE (`strength_rpe_step`) | 0.1 a 1 | 0.5 | quanto muda o RPE de uma série com cada toque nas setas |
| **Treinos e importação** | | | |
| Tolerância do alvo de potência (`workout_tolerance_pct`) | 1 a 25 % | 5 % | ± % do alvo que conta como «no alvo» durante um treino |
| Tolerância na revisão da sessão (`review_tolerance_pct`) | 1 a 25 % | 6 % | ± % do limiar, na revisão, quando o bloco não define outra |
| Exportar: potência do bloco «livre» (`export_freeride_pct`) | 20 a 100 % FTP | 50 % FTP | os formatos .erg/.mrc não têm blocos livres: pedala-se a esta % do FTP |
| Rotas GPX: distância entre pontos (`gpx_resample_step_m`) | 1 a 50 m | 5 m | as rotas importadas são reamostradas a esta distância (vale para as novas) |
| **Ligações externas** | | | |
| Strava: porta do retorno local (`strava_redirect_port`) | 1024 a 65535 | 8723 | a porta onde a Perennia espera o regresso do Strava (só nesta máquina) |
| Strava: tolerância ao ligar um segmento à rota (`strava_match_radius_m`) | 10 a 150 m | 45 m | o início e o fim do segmento têm de estar a esta distância da rota |
| Strava: tolerância ao traçado do segmento (`strava_path_radius_m`) | 10 a 150 m | 40 m | a rota tem de seguir o traçado do segmento com este desvio no máximo |
| Strava: parte do traçado que tem de coincidir (`strava_path_fraction`) | 50 a 100 % | 85 % | evita ligar um segmento que só começa e acaba perto da rota |
| Strava: tamanho de cada janela de pesquisa (`strava_tile_m`) | 500 a 10000 m | 3000 m | a pesquisa por rota divide-a em janelas deste comprimento |
| Strava: janelas de pesquisa por rota, máximo (`strava_max_tiles`) | 3 a 100 | 30 | cada janela é um pedido ao Strava (limite ~100 a cada 15 min) |
| Strava: segmentos com PR por pesquisa, máximo (`strava_max_details`) | 5 a 90 | 40 | cada um é mais um pedido (o teu PR e o traçado) |
| Strava: ligar a biblioteca ao importar uma rota (`strava_auto_link`) | sim / não | sim | ao importar um .gpx, os segmentos da biblioteca que a rota percorre ligam-se sozinhos (sem internet) |
| Strava: guardar na biblioteca o que a pesquisa achar (`strava_library_autosave`) | sim / não | sim | o que «Atualizar do Strava» (por rota) encontra fica na biblioteca |
| Strava: segmentos por importação, máximo (`strava_import_batch`) | 5 a 80 | 30 | o resto fica para a importação seguinte |
| Strava: importar os meus esforços (`strava_import_efforts`) | sim / não | sim | precisa de subscrição Strava; sem ela só entra o PR |
| Strava: esforços por segmento, máximo (`strava_efforts_max`) | 20 a 1000 | 200 | cada 200 é um pedido ao Strava |
| Garmin: tempo máximo de uma sincronização (`garmin_sync_timeout_s`) | 0 a 172800 s | 0 (sem limite) | 0 = sem limite (o «Todo o histórico» pode levar horas); senão, a sincronização é interrompida se demorar mais do que isto |
| Strava: guardar o Client Secret na base de dados (`strava_secret_in_db`) | sim / não | não | desligado: o segredo fica só em memória até fechares, ou vem de PERENNIA_STRAVA_CLIENT_SECRET (ronda 37) |
| Forma: constante da CTL (`pmc_ctl_days`) | 7 a 90 d | 42 d | CTL hoje = CTL ontem + (TSS − CTL ontem) / 42, como o TrainingPeaks |
| Forma: constante da ATL (`pmc_atl_days`) | 2 a 28 d | 7 d | o mesmo para a fadiga |
| Notas do treinador: tamanho máximo (`workout_notes_max`) | 200 a 20000 car. | 2000 | quantos caracteres cabem nas notas do treinador de cada treino |
| Ginásio importado: descanso entre voltas (`strength_import_round_rest_s`) | 0 a 600 s | 90 s | num .txt com «5 voltas» (circuito), o descanso no fim de cada volta quando o ficheiro não diz (ronda 53) |
| Histórico: vista ao abrir (`history_default_view`) | Calendário / Lista | Calendário | o Histórico de cada desporto abre no calendário (só desse desporto) ou na lista (ronda 39) |
| Importadas: a mesma atividade se a duração difere até (`import_same_activity_pct`) | 5 a 60 % | 25 % | não contar duas vezes uma sessão da Perennia e a mesma importada |
| Histórico: atividades importadas a mostrar (`history_imported_max`) | 20 a 5000 | 200 | no fim do Histórico de cada desporto |
| Análise das importadas: impacto nas mais recentes (`analysis_impact_recent`) | 0 a 1000 | 30 | com muitas de uma vez, o impacto na longevidade só se escreve nas N mais recentes |
| Sincronização concluída: tempo no topo (`sync_chip_keep_s`) | 5 a 3600 s | 120 s | quanto tempo fica «✓ <fonte>» ao lado de «Perennia» |
| Garmin: linhas do relato (`garmin_log_lines`) | 4 a 60 | 14 | quantas linhas do que o GarminDB vai dizendo se mostram no ecrã da sincronização |
| Garmin: tamanho de cada linha do relato (`garmin_log_line_chars`) | 60 a 1000 car. | 300 | as linhas do GarminDB mais compridas são cortadas no ecrã |
| Saúde: respeitar a Fonte dos indicadores (`health_respect_source`) | ligado / desligado | ligado | uma importação não substitui um valor que já lá está de outra origem quando a Fonte do indicador não é a dela; desligado, a última a gravar ganha |
| **Análise AdHoc** | | | |
| CSV: separador de valores (`adhoc_csv_sep`) | ;, ,, Tab, | | ; (ponto e vírgula) | o que se propõe ao exportar (escolhe-se de novo em cada exportação) |
| CSV: separador decimal (`adhoc_csv_decimal`) | «.» ponto, «,» vírgula | «.» ponto | igual ao separador de valores não pode ser: usa-se o ponto |
| CSV: UTF-8 com BOM (`adhoc_csv_bom`) | ligado / desligado | ligado | o Excel abre bem os acentos |
| Gráfico: categorias no eixo X (`adhoc_max_categories`) | 2 a 120 | 15 | as categorias a mais ficam agrupadas em «Outros» |
| Gráfico: séries na legenda (`adhoc_max_series`) | 1 a 7 | 6 | as séries a mais ficam agrupadas em «Outros» |
| Gráfico: pontos na dispersão (`adhoc_max_points`) | 10 a 2000 | 400 | acima disto desenha-se uma amostra |
| Gráfico: classes do histograma (`adhoc_bins`) | 2 a 40 | 10 | quando o eixo X é um número, agrupa-se em classes |
| Dataset: linhas da pré-visualização (`adhoc_preview_rows`) | 1 a 16 | 12 | (o .csv leva sempre todas as linhas) |
| Filtros por vista (`adhoc_max_filters`) | 1 a 10 | 6 |  |
| **Agente de IA e tokens** | | | |
| Caracteres por token (estimativa) (`agent_chars_per_token`) | 1.5 a 8 | 3.5 | serve só para estimar os tokens antes de enviar; em português e com JSON costuma ser ~3,5 |
| Máximo de tokens da resposta (`agent_max_output_tokens`) | 64 a 8192 | 1024 | o limite que se pede ao fornecedor para a resposta |
| Avisar acima de (tokens) (`agent_warn_tokens`) | 500 a 200000 | 8000 | um pedido maior do que isto mostra um aviso antes de enviar |
| Preço por milhão de tokens enviados (`agent_price_in_per_mtok`) | 0 a 1000 | 0 | 0 = não mostra o custo; vê o preço no site do fornecedor |
| Preço por milhão de tokens da resposta (`agent_price_out_per_mtok`) | 0 a 1000 | 0 |  |
| Moeda do custo (`agent_currency`) | texto | US$ |  |
| **Saúde e pressão arterial** | | | |
| Pressão arterial: média diária (`bp_daily_mode`) | média das médias dos períodos, média de todas as medições | média das médias dos períodos | «períodos»: manhã e noite pesam o mesmo, mesmo com números de medições diferentes |
| Pressão arterial: ignorar a 1.ª medição (`bp_discard_first`) | ligado / desligado | desligado | em cada período com 3 ou mais medições, a primeira não conta para a média (costuma sair mais alta) |
| Pressão alta: máxima a partir de (`bp_high_sys`) | 110 a 180 mmHg | 135 mmHg | limiar para medições em casa (135/85 é o valor habitual das recomendações) |
| Pressão alta: mínima a partir de (`bp_high_dia`) | 60 a 120 mmHg | 85 mmHg |  |
| Pressão baixa: máxima abaixo de (`bp_low_sys`) | 70 a 110 mmHg | 90 mmHg |  |
| Pressão baixa: mínima abaixo de (`bp_low_dia`) | 40 a 80 mmHg | 60 mmHg |  |
| Pressão muito alta: máxima a partir de (`bp_crisis_sys`) | 150 a 220 mmHg | 180 mmHg | acima disto a Perennia diz para repetires a medição e contactares um médico |
| Pressão muito alta: mínima a partir de (`bp_crisis_dia`) | 95 a 140 mmHg | 110 mmHg |  |
| Período «manhã» até às (`bp_morning_until_h`) | 6 a 14 h | 12 h | a hora da medição sugere o período (podes sempre escolher outro) |
| Período «tarde» até às (`bp_afternoon_until_h`) | 14 a 22 h | 19 h |  |
| Altura (`athlete_height_cm`) | 0 a 230 cm | 0 (por definir) | entra na fórmula da Marinha, no IMC, no FFMI e na cintura/altura; muda-se no «O teu perfil» das Medições corporais |
| Medições corporais: pregas a medir por omissão (`body_protocol`) | JP 3, JP 7, DW 4, todas, só fita | JP 7 | as pregas que aparecem numa medição nova (cada medição pode mudar) |
| Medições corporais: leituras de cada prega (`body_reading_mode`) | Mediana, Média | Mediana | como 2–3 leituras do mesmo local passam a um valor |
| Medições corporais: diferença que pede outra leitura (`body_spread_mm`) | 0.5 a 10 mm | 2 mm | se as leituras de uma prega se afastam mais do que isto, a Perennia pede mais uma |
| Medições corporais: fórmula principal (`body_fat_method`) | Automática, JP 7, JP 3, DW 4, Marinha | Automática | a que dá a % de massa gorda, a massa gorda/magra e a categoria; automática = a melhor que as medidas permitem |
| Medições corporais: densidade → % (`body_density_eq`) | Siri, Brožek | Siri |  |
| Medições corporais: categorias de homem (`body_cat_male`) | 4 números «a/b/c/d» | 6/14/18/25 | limites (%) entre essencial, atleta, em forma, média e elevada (ACE) |
| Medições corporais: categorias de mulher (`body_cat_female`) | 4 números «a/b/c/d» | 14/21/25/32 |  |
| Medições corporais: cintura/altura que merece aviso (`body_whtr_warn`) | 0.35 a 0.7 | 0.5 | o Assistente de saúde avisa a partir daqui |
| Medições corporais: peso do diário até (`body_weight_days`) | 0 a 60 d | 7 d | o peso de uma medição nova vem do diário se houver um registo nestes dias (0 = só o do atleta) |
| Medições corporais: passar ao diário (`body_sync_diary`) | sim / não | sim | a % de massa gorda, a cintura e o peso vão para o diário (nunca por cima do que escreveste) |
| Pirâmide: período ao abrir (`food_window_days`) | 7, 14, 30, 90 dias, 1 ano | 30 dias | os dias que a comparação junta (muda-se também no separador) |
| Pirâmide: dias com registo para comparar (`food_min_days`) | 1 a 60 d | 5 d | com menos, mostra as contas mas não diz abaixo/dentro/acima |
| Pirâmide: proteína por dia (`food_target_protein`) | texto «a-b» | 3-4 | porções (vezes) por dia; 2026: 3–4 (1,2–1,6 g/kg) |
| Pirâmide: laticínios por dia (`food_target_dairy`) | texto | 3 | gordos, sem açúcar adicionado |
| Pirâmide: legumes por dia (`food_target_vegetables`) | texto | 3 |  |
| Pirâmide: fruta por dia (`food_target_fruit`) | texto | 2 | fruta inteira |
| Pirâmide: cereais integrais por dia (`food_target_grains`) | texto | 2-4 | antes 4–6 |
| Carne vermelha: máximo por semana (`food_red_meat_week_max`) | 0 a 21 | 0 (sem máximo) | a pirâmide de 2026 não dá um; o Fundo Mundial de Pesquisa do Cancro sugere até ~3 |
| Açúcar adicionado e doces: máximo por semana (`food_limit_sugar_week`) | 0 a 50 | 0 («o menos possível») |  |
| Ultraprocessados: máximo por semana (`food_limit_ultra_week`) | 0 a 50 | 0 |  |
| Cereais refinados: máximo por semana (`food_limit_refined_week`) | 0 a 50 | 0 |  |
| Álcool (pirâmide): máximo por semana (`food_limit_alcohol_week`) | 0 a 50 | 0 («menos é melhor») | o Assistente de saúde usa o seu próprio máximo (`health_alcohol_week_max`) |
| Avisar quando há valores novos (`thr_notify`) | sim/não | sim | ao voltar ao ecrã inicial ou ao menu de um desporto |
| Testes: dos últimos (`thr_test_days`) | 7 a 365 d | 60 d | só os testes deste período sugerem (o mais recente conta) |
| Atividades: dos últimos (`thr_activity_days`) | 7 a 180 d | 30 d | o «último mês»: sessões da Perennia e importadas |
| Atividades: duração mínima (`thr_activity_min_min`) | 10 a 120 min | 20 min | as mais curtas não contam |
| Mudança mínima (potência e ritmo) (`thr_min_change_pct`) | 0,5 a 20 % | 2 % | abaixo disto não se sugere nada |
| Mudança mínima (FC) (`thr_min_change_bpm`) | 1 a 20 bpm | 2 bpm |  |
| FTP: % dos melhores 20 min (`thr_ftp_20min_pct`) | 80 a 100 % | 95 % | com 60 min ou mais, 100 % |
| LTHR: % da FC dos melhores 20 min (`thr_lthr_20min_pct`) | 80 a 100 % | 95 % | Joe Friel |
| LTHR: atividades de (`thr_lthr_sports`) | ciclismo · todos os desportos | ciclismo | na corrida a FC é 5–10 bpm mais alta |
| FC máxima: ignorar acima de (`thr_maxhr_cap`) | 150 a 240 bpm | 220 bpm | picos do sensor |
| Remo: FTP = % da potência dos 2000 m (`thr_row_2000_pct`) | 70 a 100 % | 85 % | antes era fixo no código |
| Remo: FTP = % da potência dos 30 min (`thr_row_30min_pct`) | 80 a 105 % | 95 % |  |
| Remo: o teste de 2000 m muda logo a FTP (`thr_row_test_auto`) | sim/não | não | desligado: fica uma sugestão, como nos outros testes |
| Corrida: expoente de Riegel (`thr_riegel_exp`) | 1,01 a 1,15 | 1,06 | leva um tempo ao ritmo de 1 hora |
| Botão «Claude» na faixa do topo (`claude_req_topbar`) | sim/não | sim | o F6 funciona sempre |
| Para onde vai o pedido (`claude_req_dest`) | automático · Claude Code (aqui) · só guardar a pasta | automático | automático: o Claude Code quando há o `claude` e o código |
| O que o Claude Code pode fazer (`claude_req_mode`) | alterar o código · só propor | alterar o código | |
| Juntar a imagem do ecrã (`claude_req_screenshot`) | sim/não | sim | nunca num ecrã com dados do Strava |
| Juntar o texto do ecrã (`claude_req_context`) | sim/não | sim | sem o Strava |
| Deixar correr os testes (`claude_req_allow_tests`) | sim/não | não | só `python -m unittest` e o `--self-test` |
| Modelo (`claude_req_model`) | texto | vazio (o do Claude Code) | o que o `claude --model` aceita |
| Esforço (`claude_req_effort`) | o do Claude Code · baixo … máximo | o do Claude Code | |
| Passos no máximo (`claude_req_max_turns`) | 0 a 500 | 0 (sem limite) | |
| Tempo máximo de cada pedido (`claude_req_timeout_min`) | 2 a 240 min | 30 min | depois disso pára |
| Imagens anexadas no máximo (`claude_req_max_images`) | 0 a 20 | 5 | além da imagem do ecrã |
| Tamanho máximo de cada imagem (`claude_req_max_image_mb`) | 1 a 50 MB | 10 MB | |
| Caminho do comando «claude» (`claude_req_cli_path`) | texto | vazio (procura no PATH) | |
| Pasta do projeto (`claude_req_repo_dir`) | texto | vazio (a da aplicação) | a pasta com o `main.py` e `perennia/` |
| Conversas guardadas na lista (`claude_req_history`) | 10 a 1000 | 100 | |
| Passo das contas (`segview_step_m`) | 2 a 100 m | 10 m | ver segmento: uma rota enorme usa um passo maior |
| Suavizar a altitude em (`segview_smooth_m`) | 0 a 500 m | 40 m | média móvel da altitude |
| Faixas de inclinação (`segview_bands`) | texto | `-4,0,3,6,9,12` | as cores e a distribuição das inclinações |
| Inclinação máxima em (`segview_windows`) | texto | `100,500,1000` | até 4 janelas |
| 3D: exagero da altitude (`segview_exag`) | automático · 1× … 20× | automático | |
| 3D: rotação inicial (`segview_yaw`) | 0 a 345° | 30° | |
| 3D: inclinação da câmara (`segview_pitch`) | 10 a 80° | 35° | |
| Painel de cima (`segview_top`) | mapa e 3D · só o mapa · só o 3D | mapa e 3D | |
| Um segmento mostra (`segview_frame`) | o segmento · a rota inteira | o segmento | |
| Listas de início e fim: de quanto em quanto (`segview_pick_m`) | 10 a 5000 m | 100 m | |
| Perfil: espaço de cada etiqueta de inclinação (`segview_label_px`) | 24 a 160 px | 46 px | |
| Largura da lista (`segview_list_pct`) | 24 a 60 % | 34 % | |
| Mapa: marcas de km (`segview_map_marks`) | automático · sem · 1 · 5 · 10 km | automático | |
| Assistente de saúde: período recente (`health_window_days`) | 3 a 60 d | 14 d | os dias mais recentes, que se comparam com o período de base |
| Assistente de saúde: período de base (`health_baseline_days`) | 14 a 365 d | 90 d |  |
| Sono: mínimo desejável (`health_sleep_min_h`) | 4 a 10 h | 7 h |  |
| FC em repouso: subida que merece aviso (`health_rhr_rise_bpm`) | 1 a 20 bpm | 5 bpm | média recente acima da de base por este valor |
| HRV: descida que merece aviso (`health_hrv_drop_pct`) | 3 a 50 % | 15 % |  |
| Bebidas alcoólicas: máximo por semana (`health_alcohol_week_max`) | 0 a 30 | 7 |  |
| Peso: variação que merece aviso (`health_weight_change_pct`) | 0.5 a 10 % | 2 % | diferença entre a média recente e a de base |
| Assistente de saúde: dias mínimos de registo (`health_min_days`) | 1 a 14 d | 3 d | com menos dias do que isto no período, não tira conclusões sobre a métrica |
| Dias seguidos de treino que pedem descanso (`health_streak_rest_days`) | 3 a 30 d | 10 d |  |
| Diário: feedback do treino de ontem (`health_day_feedback`) | sim / não | sim | no topo do diário, o resumo (e a análise offline) das sessões dos dias anteriores |
| Diário: dias de treino a resumir (`health_feedback_days`) | 1 a 7 d | 1 d | 1 = só o dia anterior ao do diário |
| Saúde: acrescentar as métricas do catálogo (`health_catalog_seed`) | sim / não | sim | na primeira abertura cria as perguntas de alimentação, digestão, sono e rotina (uma só vez) |
| **Treinador e Assistente de saúde** | | | |
| Treinador: aconselhamento (`advisor_coach_mode`) | Regras da Perennia, LLM local, Agente online | Regras da Perennia (offline, já funciona) | as regras funcionam sem rede; o agente online envia ao Claude depois de confirmares; o LLM local mostra o pedido e os tokens, ainda sem enviar |
| Assistente de saúde: aconselhamento (`advisor_health_mode`) | Regras da Perennia, LLM local, Agente online | Regras da Perennia (offline, já funciona) |  |
| Agente online: fornecedor (`advisor_online_provider`) | Claude, ChatGPT, Gemini, Outro | Claude (Anthropic) | a chave vem SEMPRE de uma variável de ambiente (ver RUN.md); nunca se escreve aqui |
| Agente online: modelo (`advisor_online_model`) | texto | (vazio) | o nome do modelo no fornecedor (vazio: o de omissão; no Claude, `claude-opus-5-5`; mais barato: `claude-sonnet-5-5` ou `claude-haiku-5-5`) |
| Agente online: máximo da resposta (`advisor_online_max_tokens`) | 1024 a 16000 tokens | 8000 tokens | inclui o raciocínio do modelo: abaixo de ~4000 a resposta pode ficar cortada |
| Agente online: esforço (`advisor_online_effort`) | Baixo, Médio, Alto | Médio | quanto o Claude pensa antes de responder |
| Agente online: modelo de recurso (`advisor_online_fallback`) | ligado / desligado | ligado | se o modelo recusar o pedido por segurança, a Anthropic tenta outro modelo na mesma chamada |
| Agente online: tempo máximo de espera (`advisor_online_timeout_s`) | 30 a 900 s | 300 s | quanto tempo espera pela resposta antes de desistir |
| LLM local: endereço (`advisor_local_url`) | texto | http://127.0.0.1:11434 | onde o teu LLM local (Ollama, LM Studio, llama.cpp) escuta — só no teu computador |
| LLM local: modelo (`advisor_local_model`) | texto | (vazio) | por exemplo «qwen2.5:7b» ou «llama3.1:8b» |
| LLM local: janela de contexto (`advisor_local_context_tokens`) | 1024 a 262144 tokens | 8192 tokens | um pedido maior do que isto não cabe no modelo local: a Perennia avisa |
| Construtor: feedback do Treinador ao vivo (`coach_live_feedback`) | ligado / desligado | ligado | depois de pedires feedback uma vez, o veredicto atualiza-se enquanto editas |
| Subida máxima da forma (CTL) por semana (`coach_ramp_max_per_week`) | 1 a 12 | 5 | acima disto o Treinador diz que a semana é carga a mais |
| Forma (TSB) abaixo da qual se alivia (`coach_tired_tsb`) | -50 a 0 | -20 |  |
| Forma (TSB) abaixo da qual se descansa (`coach_overload_tsb`) | -70 a -5 | -30 |  |
| Forma (TSB) acima da qual se está fresco (`coach_fresh_tsb`) | -5 a 30 | 5 |  |
| Treino pesado: vezes a carga habitual (`coach_heavy_factor`) | 1.1 a 4 | 1.5 | a carga de um treino a dividir pela carga típica das tuas sessões recentes |
| Treino pesado demais: vezes a carga habitual (`coach_very_heavy_factor`) | 1.2 a 6 | 2.2 |  |
| Treinador: dias de histórico que conta (`coach_history_days`) | 14 a 180 d | 42 d |  |
| Evento: dias de afinação antes (`coach_taper_days`) | 2 a 21 d | 7 d |  |
| Evento: semanas que vão para o calendário (`coach_plan_weeks_max`) | 1 a 52 | 16 | o plano mais comprido do que isto só agenda as primeiras semanas |
| Disponibilidade por omissão: dia de semana (`coach_weekday_minutes`) | 0 a 300 min | 60 min |  |
| Disponibilidade por omissão: dia de fim de semana (`coach_weekend_minutes`) | 0 a 600 min | 180 min |  |
| Evento: hidratos por hora (`coach_carbs_g_per_h`) | 20 a 120 g | 60 g | para esforços até à duração «evento longo» |
| Evento longo: hidratos por hora (`coach_carbs_long_g_per_h`) | 30 a 120 g | 80 g |  |
| Evento longo a partir de (`coach_long_event_h`) | 1 a 8 h | 2.5 h |  |
| Evento: líquidos por hora (`coach_fluid_ml_per_h`) | 200 a 1200 ml | 600 ml |  |
| Longevidade: eixo fraco abaixo de (`coach_weak_axis_score`) | 10 a 90 | 50 | os eixos do índice de longevidade abaixo desta nota entram no caminho proposto |
| Longevidade: duração de cada fase (`coach_path_weeks`) | 2 a 12 | 4 |  |
| Evento: treino longo necessário (`coach_long_share_pct`) | 40 a 100 % | 75 % | a parte da duração do evento a que o teu treino mais longo deve chegar antes |
| Evento: partida «cedo» antes das (`coach_early_start_h`) | 5 a 11 h | 9 h | antes desta hora, a refeição que conta é o jantar da véspera |
| Treino: máximo em Z5 ou acima (`coach_z5_max_min`) | 5 a 90 min | 30 min | acima disto o Treinador avisa |
| Treino: máximo em Z4 (`coach_z4_max_min`) | 10 a 180 min | 60 min |  |
| Força: progressão exigente (repetições) (`coach_reps_week_soft_pct`) | 1 a 20 % | 6 % | subida por semana acima da qual o objetivo passa de «realista» a «exigente» |
| Força: progressão muito ambiciosa (repetições) (`coach_reps_week_hard_pct`) | 2 a 40 % | 12 % |  |
| Força: progressão exigente (kg) (`coach_load_week_soft_pct`) | 0.5 a 10 % | 2.5 % |  |
| Força: progressão muito ambiciosa (kg) (`coach_load_week_hard_pct`) | 1 a 20 % | 5 % |  |
| Força: ritmo muito denso (`coach_reps_per_min_dense`) | 10 a 80 rep/min | 30 rep/min | repetições por minuto (num evento com limite de tempo) que já pedem aviso |
| Força: ritmo acima do possível (`coach_reps_per_min_max`) | 15 a 120 rep/min | 45 rep/min |  |
| **Dados e backups** | | | |
| Backup: tamanho máximo ao repor (`backup_restore_max_mb`) | 64 a 1.04858e+06 MB | 4096 MB | um backup que, descomprimido, passe disto é recusado (defesa contra ficheiros feitos para encher o disco) |
| **Planos de treino (ginásio)** | | | |
| Carga inicial por omissão (`plan_default_start_kg`) | 0 a 200 kg | 20 kg | a carga sugerida ao começar um plano quando ainda não há histórico do exercício (20 kg = a barra vazia) |
| Arredondar as cargas a (`plan_round_kg`) | 0.5 a 10 kg | 2.5 kg | o salto mais pequeno que os teus discos permitem |
| Descanso por omissão (`plan_default_rest_s`) | 15 a 600 s | 120 s | quando o plano não diz o descanso de um exercício |
| «Adiar o que falta»: dias (`plan_shift_days`) | 1 a 28 d | 7 d |  |
| «Baixar tudo»: percentagem (`plan_deload_pct`) | 2.5 a 50 % | 10 % | quanto o botão de Recalcular cargas tira a todas as progressões |
| Importar plano: tamanho máximo (`plan_import_max_kb`) | 16 a 8192 kB | 512 kB | um ficheiro de plano maior do que isto é recusado |
| **Blocos e pastas (ronda 19)** | | | |
| Alterar o bloco durante a sessão (`block_edit_enabled`) | sim/não | sim | desligada, a velocidade da passadeira fica presa à do bloco |
| Âmbito da alteração (`block_change_scope`) | bloco / sessão | bloco | a alteração vale só para o bloco em curso ou até ao fim da sessão |
| **Histórico de outras apps (ronda 19)** | | | |
| Aplicar regras ao importar (`etl_auto_apply`) | sim/não | sim | normaliza as atividades novas depois de importar |
| Regras de arranque (`etl_use_defaults`) | sim/não | sim | sem ficheiro de regras, usam-se as de arranque |
| Tamanho máximo das regras (`etl_rules_max_kb`) | 16 a 8192 kB | 512 kB | um ficheiro de regras maior é recusado |
| **Sincronização Wi-Fi e base de dados (ronda 19)** | | | |
| Porta (`sync_port`) | 1024 a 65535 | 8765 | a porta TCP do destino |
| Dígitos do PIN (`sync_pin_digits`) | 6 a 12 | 8 | o PIN do destino é aleatório e de uso único |
| Validade do PIN (`sync_pin_ttl_s`) | 30 a 3600 s | 300 s | o destino fecha sozinho |
| Tentativas de PIN (`sync_max_attempts`) | 1 a 10 | 3 | depois de tantos PIN errados o destino fecha |
| Tempo limite (`sync_timeout_s`) | 5 a 600 s | 30 s | quanto se espera por uma resposta |
| Tamanho máximo (`sync_max_mb`) | 16 a 16384 MB | 1024 MB | um pacote maior não se envia nem se recebe |
| Só rede local (`sync_lan_only`) | sim/não | sim | recusa endereços fora da rede local |
| Custo do PIN (`sync_kdf_iterations`) | 10000 a 2000000 | 200000 | iterações do PBKDF2 (igual nos dois lados) |
| Modo (`sync_mode`) | juntar / substituir | juntar | como o destino repõe o que recebe |
| Componentes (`sync_components`) | texto | (vazio) | vazio = todos os dados (sem definições, ecrã, atalhos, aparelhos, ficheiros nem credenciais) |
| Gravações rápidas (`db_fast_writes`) | sim/não | sim | `synchronous=NORMAL` com WAL |
| Cache da base de dados (`db_cache_mb`) | 2 a 512 MB | 16 MB | memória do SQLite para páginas lidas |
| **Perfil por desporto** | | | |
| Janela dos melhores valores (`profile_days`) | 30 a 730 d | 180 d | os melhores esforços (potência, 1RM, tempos) contam-se neste período |
| Janela do treino recente (`profile_recent_weeks`) | 2 a 26 | 8 | as séries por semana de cada capacidade contam-se nestas semanas |
| Tabela de referência (`profile_reference`) | homens, mulheres | homens | a tabela de potência por duração com que o ciclismo te compara |
| Perfil «completo»: diferença máxima (`profile_flat_spread`) | 2 a 30 | 8 | se a melhor e a pior duração diferirem menos do que isto (em 100), és um ciclista completo |
| Trepador: peso até (`profile_climber_max_kg`) | 45 a 90 kg | 68 kg | com o limiar como ponto forte: abaixo deste peso és trepador, acima és rolador / contrarrelogista |
| Capacidade fraca abaixo de (`profile_weak_score`) | 10 a 90 | 50 |  |
| Agachamento: bom nível (`profile_squat_bw`) | 0.5 a 3.5 × peso | 1.5 × peso | a 1RM estimada a dividir pelo teu peso que vale 100 pontos |
| Peso morto: bom nível (`profile_deadlift_bw`) | 0.5 a 4 × peso | 2 × peso |  |
| Supino: bom nível (`profile_bench_bw`) | 0.3 a 3 × peso | 1.25 × peso |  |
| Press militar: bom nível (`profile_press_bw`) | 0.2 a 2 × peso | 0.75 × peso |  |
| Remada: bom nível (`profile_row_bw`) | 0.3 a 2.5 × peso | 1 × peso |  |
| Elevações: bom nível (`profile_pullups`) | 1 a 50 rep. | 12 rep. |  |
| Flexões: bom nível (`profile_pushups`) | 5 a 150 rep. | 40 rep. |  |
| Fundos: bom nível (`profile_dips`) | 1 a 60 rep. | 15 rep. |  |
| Suspensão na barra: bom nível (`profile_hang_s`) | 15 a 300 s | 90 s |  |
| Farmer's carry: bom nível (`profile_carry_bw`) | 0.2 a 2.5 × peso | 1 × peso | a carga total nas duas mãos a dividir pelo teu peso |
| Prancha: bom nível (`profile_plank_s`) | 20 a 600 s | 120 s |  |
| Mãos: séries por semana (`profile_grip_sets`) | 1 a 40 | 6 | as séries semanais que valem 100 pontos de treino desta capacidade |
| Tendões: séries por semana (`profile_tendon_sets`) | 1 a 40 | 8 |  |
| Explosividade: séries por semana (`profile_power_sets`) | 1 a 40 | 8 |  |
| Mobilidade: minutos por semana (`profile_mobility_min`) | 5 a 300 min | 40 min |  |
| Tronco: séries por semana (`profile_core_sets`) | 1 a 40 | 8 |  |
| Força: séries pesadas por semana (`profile_strength_sets`) | 2 a 80 | 20 | séries de exercícios de força com carga, por semana |
| Condicionamento: minutos por semana (`profile_conditioning_min`) | 5 a 300 min | 30 min |  |
| Peso do que mediste na nota (`profile_measured_weight_pct`) | 0 a 100 % | 60 % | numa capacidade com medição: esta parte vem do que mediste, o resto do que treinas |
| Desequilíbrio entre padrões abaixo de (`profile_balance_pct`) | 20 a 95 % | 60 % | avisa quando as séries de puxar (ou de empurrar) ficam abaixo desta parte das do padrão oposto |
| Perfil de resistência a partir de (`profile_endurance_keep_pct`) | 70 a 100 % | 92 % | remo, corrida e natação: a velocidade da melhor sessão longa em % da curta |
| Perfil de velocidade até (`profile_speed_keep_pct`) | 50 a 95 % | 82 % |  |

| **Aspeto, barra de bloco e gráfico ao vivo** | | | |
| Calendário: cor de ciclismo (`calendar_color_cycling`) | 12 cores | preto | o traço dos treinos de ciclismo no calendário e na legenda (ronda 39) |
| Calendário: cor de corrida (`calendar_color_running`) | 12 cores | vermelho | idem, corrida |
| Calendário: cor de natação (`calendar_color_swimming`) | 12 cores | azul | idem, natação |
| Calendário: cor de remo (`calendar_color_rowing`) | 12 cores | verde | idem, remo |
| Calendário: cor de ginásio (`calendar_color_gym`) | 12 cores | roxo | idem, ginásio |
| Calendário: cor de outros desportos (`calendar_color_other`) | 12 cores | cinzento | idem, os restantes |
| Tamanho da letra (`ui_font_pct`) | 80 a 150 % | 100 % | o tamanho de todo o texto (100 % = o de origem); vê-se logo em Definições → Aspeto e nas sessões |
| Barra do bloco: avisar com cores (`block_bar_colors`) | ligado / desligado | ligado | a barra do bloco passa a amarelo, vermelho e preto quando o bloco está a acabar |
| Barra do bloco: amarelo quando falta (`block_bar_yellow_pct`) | 2 a 90 % | 25 % | percentagem do bloco que falta para a barra ficar amarela |
| Barra do bloco: vermelho quando falta (`block_bar_red_pct`) | 1 a 60 % | 10 % | tem de ser menor do que o do amarelo |
| Barra do bloco: preto quando falta (`block_bar_black_pct`) | 0 a 30 % | 3 % | os últimos momentos (0 = nunca fica preta); tem de ser menor do que o do vermelho |
| Gráfico ao vivo: máximo de métricas (`live_chart_max_series`) | 1 a 5 | 3 | quantas linhas o gráfico ao vivo mostra ao mesmo tempo |
| Gráfico ao vivo: pontos (`live_chart_points`) | 30 a 240 | 90 | em quantos pontos se resume a sessão no gráfico (mais = mais pormenor) |
| **Notas, glossário e rato** | | | |
| Teclado: Backspace carregado começa a repetir ao fim de (`key_repeat_delay_ms`) | 150 a 1500 ms | 450 ms | ao escrever, manter o Backspace carregado apaga seguido (ronda 41) |
| Teclado: Backspace carregado apaga um carácter a cada (`key_repeat_rate_ms`) | 10 a 200 ms | 35 ms | a velocidade com que se apaga (ronda 41) |
| Notas: tamanho máximo (`note_max_chars`) | 200 a 20000 car. | 4000 | das notas dos exercícios, dos artigos e dos conceitos do glossário |
| Glossário: tamanho máximo do termo (`glossary_term_chars`) | 20 a 200 car. | 80 | o nome de um termo do glossário não passa disto |
| Botões laterais do rato voltam atrás (`mouse_back_button`) | ligado / desligado | ligado | o botão de «recuar» do rato faz o mesmo que Esc |
| Botão «avançar» do rato também volta (`mouse_forward_button`) | ligado / desligado | desligado | liga se o teu rato tem o par trocado |
| **Segment Pace e Segment KOM (ronda 22)** | | | |
| Segment Pace: ERG ligado (`seg_pace_erg`) | ligado / desligado | **ligado** | ligado: o rolo põe os watts da secção; desligado: segues o sinal da guia (vale ao abrir a preparação; mudas em cada sessão) |
| Entrada antes do segmento (`seg_lead_in_m`) | 0 a 5000 m | **500 m** | a sessão começa tantos metros antes do segmento (0 = parte do início, parado) |
| Segment Pace: variação dos watts (`seg_pace_variation_pct`) | 0 a 50 % | **± 20 %** | quanto os watts de cada secção se afastam da média; 0 = potência igual |
| Segment Pace: mínimo (descidas) (`seg_pace_floor_pct`) | 10 a 100 % da média | **50 %** | nenhuma secção pede menos do que isto |
| Segment Pace: recalcular se te atrasas (`seg_pace_replan`) | ligado / desligado | ligado | ao entrar numa secção nova, recalcula os watts das que faltam |
| Segment Pace: tolerância do alvo (`seg_pace_tol_pct`) | 0,1 a 10 % | 1 % | chegar até esta % acima do tempo alvo conta como cumprido |
| Secções: comprimento mínimo (`seg_section_min_m`) | 100 a 2000 m | 250 m | o segmento parte-se em secções de inclinação parecida |
| Secções: comprimento máximo (`seg_section_max_m`) | 250 a 10000 m | 1000 m | uma secção mais comprida parte-se |
| Secções: mudança de inclinação (`seg_section_grade_tol_pct`) | 0,5 a 6 % | 1,5 % | uma mudança desta ordem abre uma secção nova |
| Variação: diferença de inclinação de referência (`seg_grade_ref_pct`) | 1 a 12 % | 4 % | uma secção tão afastada da inclinação média leva a variação toda |
| Viabilidade: «no limite» a partir de (`seg_hard_pct`) | 70 a 100 % da capacidade | 95 % | acima disto o alvo avisa que é no limite |
| Segmentos sem rota: estrada depois do fim (`seg_virtual_tail_m`) | 100 a 5000 m | 500 m | um segmento da biblioteca sem rota joga-se num percurso só com ele; isto é a estrada acrescentada depois do fim |

Estas opções ficam na tabela `settings` da base local e vão nos backups com as **Definições**.
Nenhuma guarda segredos.

### Treinos que vêm com a aplicação

Em **Treinos** já estão 18 treinos estruturados, em % da FTP, por isso
servem a qualquer atleta. Todos têm aquecimento, retorno à calma e dicas de
texto no ecrã: recuperação ativa, resistência Z2 (60 e 90 min), tempo
3×15, sweet spot 3×12 e 2×20, limiar 2×20, escada de limiar 5-10-15,
over-unders 3×9, VO2máx 5×4, 30/30 e 40/20, pirâmide, anaeróbico 8×1,
sprints 8×15 s, força a baixa cadência, cadência e ativação pré-prova. A
descrição diz para que serve cada um. Um treino de origem que apagues não
volta.

Em **Definições → Passos seguintes no treino** escolhes quantos blocos
seguintes aparecem no plano (0 a 4; vem com 2).

### Estatísticas

Em cima há quatro linhas que se mudam com ←/→ (ou Enter):

- **Gráfico:** curva de potência, evolução, tempo em zona, tempo em zona por
  período, fitness/fadiga/forma, FTP estimada, perfil de potência, cadência,
  balanço E/D e **Decoupling**.
- **Métrica** (na evolução): distância, tempo, subida, carga (TSS),
  sessões, potência média, FC média e trabalho (kJ).
- **Agrupar por:** dia, semana, mês, trimestre, semestre ou ano.
- **Intervalo:** os últimos 4, 6, 8, 12, 16, 24, 36, 52 ou 104 desses
  grupos. Por exemplo, os últimos 12 meses, os últimos 4 anos ou os últimos
  16 dias.

Por baixo aparecem os totais do período e o **percentil** do período atual
em relação a todo o teu histórico. Por exemplo: "Esta semana: 145 km —
percentil 88 das tuas semanas · melhor 212 km". Os grupos sem sessões também
contam, porque treinar sempre um pouco pesa mais do que um pico isolado.

O **Decoupling** (ciclismo; Pa:HR) compara a **eficiência** — potência ÷ FC — da 1.ª metade de
cada sessão com a da 2.ª: `(EF₁ − EF₂) / EF₁ × 100`. Positivo = a FC subiu para a mesma potência
(deriva cardíaca). Só entram sessões **com FC e com pelo menos 40 minutos** (o cálculo precisa
de 20 min). Lê-se assim: **menos de 5 %** base aeróbia forte · **5–10 %** ainda a construir ·
**mais de 10 %** deriva a mais (fadiga, calor, desidratação ou base fraca). O gráfico mostra a
evolução ao longo do tempo.

A **curva de potência** é sempre do histórico todo. Tem os watts no eixo
vertical e, ao clicares num ponto (ou com ←/→ na linha "Ponto"), mostra a
duração, os watts, os W/kg e a **data** em que fizeste esse recorde. Nos
gráficos de barras, clicar numa barra mostra o valor.

O **perfil de potência** compara os teus melhores 5 s, 1 min, 5 min e o
limiar (95 % dos melhores 20 min) com a escala de Coggan em W/kg, para homens
ou mulheres (linha "Tabela"). Para cada duração dá a posição de 0 a 100 e o
nível, de "não treinado" a "classe mundial". Esta escala é uma referência de
treino, não um percentil de uma população medida.

### Fitness, fadiga e forma

São três números que as plataformas de treino usam (no TrainingPeaks chamam-se
CTL, ATL e TSB). **Calculam-se com a fórmula publicada pelo TrainingPeaks (ronda 37):**

- **Fitness (CTL):** média exponencial da carga diária com constante de 42
  dias: CTL hoje = CTL ontem + (TSS de hoje − CTL ontem) ÷ 42 (opção «pmc_ctl_days»).
  Sobe devagar com o treino consistente.
- **Fadiga (ATL):** o mesmo, com constante de 7 dias («pmc_atl_days»). Sobe e desce depressa.
- **Forma (TSB):** o fitness **de ontem** menos a fadiga **de ontem** — a
  forma com que entras no dia, antes do treino de hoje (como o
  TrainingPeaks).

Um treino de 100 TSS a partir do zero dá CTL 2,4 e ATL 13,3, e no dia
seguinte TSB −11 — os mesmos números do TrainingPeaks. As
**atividades importadas** (GarminDB, TrainingPeaks) contam com a TSS do
TrainingPeaks quando a têm, ou pela FC; uma atividade do mesmo dia e do
mesmo desporto que uma sessão da Perennia, com duração parecida (± 25 %), é
a mesma e não conta duas vezes.

A frase por baixo diz em que zona estás: acima de +25 "muito fresco: a perder
forma"; +5 a +25 "fresco: bom para competir ou testar"; −10 a +5 "zona
neutra"; −30 a −10 "a construir forma"; abaixo de −30 "carga muito alta".

A **carga** do ciclismo é a TSS (potência normalizada). A da **corrida** é
a **rTSS** (velocidade normalizada, com o declive, face ao teu ritmo de
limiar) e a da **natação** a **sTSS** (velocidade face à CSS, ao cubo),
como no TrainingPeaks. Na primeira vez que abres esta versão, as cargas das
corridas e natações já gravadas são recalculadas assim. A da força calcula-se pela frequência
cardíaca na mesma escala (uma hora no teu limiar = 100). Sem FC suficiente,
usa o RPE (RPE 10 durante uma hora = 100). Nas estatísticas do ciclismo o
gráfico conta só o ciclismo; nas da força, só a força; nas **Estatísticas
gerais**, os dois juntos.

### FTP estimada

Em **Estatísticas → FTP estimada** a aplicação estima a tua FTP com as
sessões dos últimos 90 dias, sem precisares de fazer um teste:

1. a melhor hora, se tiveres um esforço de 60 min (é a definição de FTP);
2. senão, 95 % dos melhores 20 min;
3. senão, o modelo de **potência crítica** (CP), com pelo menos três esforços
   entre 2 e 20 min. O CP fica quase sempre um pouco acima da FTP, por isso
   usa-se 97 %. Também mostra o W′ (a "bateria" acima do CP, em kJ).

O gráfico mostra a FTP estimada no fim de cada semana ou mês. Na linha
**Aplicar a FTP estimada** carregas em Enter e a FTP do teu perfil passa a
ser essa (fica no histórico de testes como "estimate").

### Tempo em zona por período

Em **Estatísticas → Tempo em zona por período** cada barra é uma semana (ou
mês, etc.), partida pelas zonas de potência ou de FC (troca na linha
"Métrica"). Mostra se o treino da semana foi sobretudo Z2 ou se foi tudo
intensidade.

### Construtor de treinos e exportação (ciclismo)

No menu do Ciclismo, **Construtor de treinos** lista todos os treinos (os
que vêm com a aplicação, os importados e os teus). Enter abre um para editar;
**+ Novo treino** começa um com aquecimento, um bloco e retorno à calma.

No editor:

- **+ Passo constante**, **+ Rampa** e **+ Passo livre** (sem alvo) juntam um
  passo e abrem-no.
- **+ Bloco de repetições**: por exemplo 5 × (3 min a 110 % + 2 min a 55 %).
  Os passos entram antes do retorno à calma.
- Num passo: tipo, duração (←/→ de 15 s, Shift de 1 min, ou escreve os
  minutos: "2,5" = 2:30), alvo em **% da FTP** ou em **watts**, alvo no
  início e no fim (rampas), cadência e texto que aparece no ecrã.
- ←/→ num passo da lista muda-o de lugar; Del apaga-o.
- Em cima vês a duração, a TSS e o IF estimados com a tua FTP.

**Exportar** grava para a pasta `data/out/treinos` (o caminho aparece no ecrã), num
destes formatos ou em todos:

| Formato | Para quê |
|---|---|
| `.zwo` | Zwift, TrainerRoad, MyWhoosh, TrainingPeaks Virtual |
| `.erg` | programas que querem watts (calculados com a tua FTP de agora) |
| `.mrc` | programas que querem % da FTP (aplicam a FTP deles) |
| `.fit` | treino estruturado para Garmin Edge, relógios Garmin e Wahoo |

No `.fit`, as rampas partem-se em degraus de 1 minuto (o formato não tem
rampas), e cada passo leva um intervalo de ±2,5 % à volta do alvo. Para o pôr
num Garmin Edge, copia-o para a pasta `Garmin/NewFiles` do aparelho ligado
por USB.

Na lista, **E** exporta o treino selecionado sem o abrir.

### Força

O cartão **Força** tem o seu menu:

- **Treinar:** escolhes um plano, **lês o plano inteiro** (exercícios, séries,
  repetições, carga, RPE alvo, descanso e o que fizeste da última vez) e só
  depois **▶ Começar o treino**. Sem plano não se treina.
- **Construtor de treinos:** cria e edita planos. Vêm três feitos: Força A e
  Força B (corpo inteiro) e Longevidade (força e equilíbrio). Há 47
  exercícios na lista, por grupo, e podes criar os teus.
- **Histórico:** as sessões, e dentro de cada uma as séries.
- **Estatísticas:** evolução por semana/mês (volume, treinos, séries,
  repetições, horas, carga, RPE médio, FC média), **progressão por
  exercício** (1RM estimada, carga máxima, volume), tempo em zona de FC e
  fitness/fadiga/forma só da força.
- **Dispositivos:** para ligar a FC.

**Durante o treino**, à esquerda há as ações e à direita o painel: a série ou
o descanso a contar, a FC grande com a zona, o tempo, o volume, e as séries
já feitas daquele exercício.

1. **Espaço** (ou Enter na primeira linha) começa a série.
2. **Espaço** outra vez termina-a. Fica registada com o que está nos campos
   (repetições e carga, que começam com o que o plano pede) e com a FC
   média dessa série. Começa o descanso, em contagem decrescente; fica
   vermelho quando passa do tempo.
3. **Durante o descanso, a linha do exercício corrige a série que acabou**: se saíram 5
   em vez de 6, ←/→ (Shift para passos maiores) ou
   escreve o número; a carga muda com **[** e **]**. A carga que puseres passa para a série seguinte.
4. **Espaço** começa a série seguinte. Quando um exercício acaba, passa ao
   seguinte; o painel diz qual vem.

Também podes: **+ Série extra**, **Saltar** (o exercício, mesmo a meio de uma série; **N** salta o
bloco), **Pausa** (P, que abre o aviso **PAUSA**). **Terminar o treino** (F10, ou a seta Voltar)
pergunta primeiro; Esc só pausa. No fim tens o resumo por exercício, com
a 1RM estimada, e o `.fit` fica na pasta `strength/`.

A **1RM estimada** usa a fórmula de Epley. Como a sessão já não pede o RPE, uma série conta como
feita até ao limite (6 repetições contam como 6); se uma série tem RPE registado (treinos antigos,
séries editadas depois, ou importadas), conta as repetições em reserva: 6 repetições a RPE 8 contam
como 8. Só vale até umas 12–15
repetições no total; acima disso não se calcula. O **volume** é carga ×
repetições; nos exercícios com o peso do corpo (elevações, flexões…) entra a
parte do teu peso que o exercício move.

**Frequência cardíaca na força.** Serve qualquer banda cardíaca (ANT+ ou
Bluetooth) ou um relógio que transmita a FC. O **Garmin Swim 2 transmite por
ANT+** (não por Bluetooth), por isso precisas da antena ANT+ USB:

1. No relógio, no widget da frequência cardíaca, mantém **UP** carregado.
2. **Opções de FC → Transmitir FC** (ou "Transmitir durante a atividade",
   que começa sozinho quando inicias uma atividade no relógio).
3. Na aplicação, **Dispositivos → Procurar ANT+**. O relógio aparece como
   monitor de frequência cardíaca; liga-o.

A transmissão gasta mais bateria do relógio. Com o widget a transmitir, o
relógio fica só nesse ecrã.

**O `.fit` da força** é uma atividade de "treino de força", com a FC a cada
segundo e uma série por exercício (repetições, carga e duração) e os
descansos, como os relógios Garmin gravam. O Garmin Connect deve mostrar a
família de cada exercício (supino, agachamento, remada…), não o nome exato
que lhe deste.

### Treino livre e Conditioning (força)

No menu da Força há dois modos sem plano, feitos de **voltas**:

- **Treino livre:** abres uma volta de **Força** (escolhes o exercício e
  registas repetições, carga e RPE), de **Descanso**, de **Passadeira** ou de
  **Cardio**. Abrir a volta seguinte fecha a anterior.
- **Conditioning:** o mesmo, com a passadeira à cabeça. Para a tua passadeira
  sem ligação: no fim de cada intervalo escreves o **total que o visor mostra**
  (km), a velocidade e a inclinação, e a aplicação calcula a distância dessa
  volta (total agora − total no fim da volta de passadeira anterior).

**Espaço** alterna entre trabalho e descanso: do trabalho abre um descanso;
do descanso volta ao último trabalho, com o mesmo exercício (ou a mesma
velocidade e inclinação na passadeira) já preenchido. Os campos corrigem a
volta aberta ou, se nenhuma estiver aberta, a última.

A FC vem do relógio a transmitir (Swim 2 por ANT+) ou da banda. Cada volta
guarda a FC média e máxima. As séries de força contam para as estatísticas
e para a 1RM estimada, como num treino com plano. O `.fit` leva uma volta por
volta (com a distância nas da passadeira), as séries e os descansos.

### Challenge (ciclismo)

No menu do ciclismo, **Challenge** junta:

- **Fuga** (a de sempre, ver abaixo).
- **Desafio adaptativo.** A aplicação gera blocos à medida das tuas
  capacidades, a partir da tua FTP e da tua curva de potência dos últimos 90
  dias: "Aguenta 10 s a 180 % da FTP (450 W)", "Descansa agora 20 s",
  "Aguenta 2 min a 117 %"… Começa com 4 min de aquecimento e acaba com 3 de
  retorno à calma. Cada esforço conta como cumprido se a média ficar a 95 %
  do alvo ou mais. Cumpres, o nível sobe 0,015; falhas, desce 0,03 (e o
  descanso seguinte alonga). **O nível fica guardado** e a sessão seguinte
  começa daí. O rolo põe os watts (ERG) e o desafio é aguentar a cadência.
  Cada jogo abre numa janela com o nome e **como se joga** em cima, e depois
  a duração, os bots, a rota `.gpx` (com os segmentos do Strava) e o auto
  lap.
- **Jogos**, contra bots gerados à volta das tuas capacidades, por isso um
  atleta de 150 W e um de 350 W têm o mesmo desafio:
  - **Zone Hero:** as zonas vão passando; manter a zona dá pontos, a
    sequência dá combos (até ×4), e os **anéis de sprint** (10 s a 150 %)
    dão +200.
  - **Power Ladder:** o alvo sobe 5 % da FTP a cada 30 s; sais quando a
    média de 10 s fica abaixo de 95 % do alvo. Ganha quem aguentar mais.
  - **Aquecimento:** progressivo; ganha o mais preciso.
  - **Eliminação:** corrida em pista de 250 m com **aspiração** (atrás de
    outro, a menos de 6 m, gastas menos); a cada duas voltas sai o último.
    Os bots atacam quando estão em risco e têm uma reserva acima da FTP que
    se gasta e recupera.
  - **Cabo de guerra:** contra um bot que puxa por ondas; a corda anda com a
    diferença entre a tua % da FTP e a dele.
  - **Segment Pace** e **Segment KOM** (ronda 22): sobre um segmento da Perennia, com os watts
    por secção e o ERG (Pace) ou o máximo contra o teu KOM e o do segmento (KOM). Ver a «Ronda 22».

**Nenhum alvo dura menos de 10 segundos**, para o rolo fazer a transição sem
solavancos. Escolhes a duração, o número de bots e a rota (a estrada é só
paisagem). Durante o jogo o painel do centro mostra a instrução, o estado e
uma barra; à direita fica a classificação ao vivo (ou, no desafio adaptativo,
os próximos blocos). Os resultados ficam guardados com recorde por jogo. Dos
34 jogos que me mostraste, estes são os que fazem sentido para um só atleta e
ficaram feitos agora; os de equipa precisam de outras pessoas.

### Testes de aptidão

Cada modalidade tem os seus **Testes** (na janela **Sessão de treino** →
**Testes**, ou — na natação — no separador Treinar; no ginásio, os de
longevidade; e na Saúde). Ao abrir um teste
vês os **blocos** dele num gráfico, como no construtor de treinos (o
aquecimento, o esforço — «livre», no máximo — e o retorno à calma), com o
alvo de cada bloco; um teste sem duração (repetições, medidas) mostra as
instruções:

| Modalidade | Testes que vêm com a aplicação |
|---|---|
| Ciclismo | FTP (20 min, rampa, 2 × 8), sprint de 5 s, 1 min máximo, 5 min máximo (dá o VO2máx estimado) |
| Remo | 2000 m, 500 m, distância em 30 min, distância em 1 min |
| Corrida | 5 km, Cooper 12 min (dá o VO2máx estimado), 1 km, 3 km |
| Longevidade | força de preensão (cada mão), flexões em 1 min e máximas, elevações máximas e em 1 min, suspensão na barra, sentar e levantar em 30 s, agachamentos em 1 min, equilíbrio numa perna de olhos fechados, sentar e levantar do chão (0–10), prancha, salto vertical, caminhada de 6 min |

Os de ciclismo correm no rolo como o teste de FTP, e os de remo na máquina
de remo; o resultado fica guardado sozinho no fim (o de 2000 m também
atualiza a FTP do remo). Os outros têm **cronómetro**: contagem decrescente
nos que têm duração (flexões em 1 min), cronómetro nos que medem tempo
(suspensão, prancha, equilíbrio), e depois escreves o resultado e as notas.
Também podes só **registar um resultado** de um teste feito fora da
aplicação — na **natação** é só isto (a prova faz-se na piscina; não há
«Fazer o teste»). Cada teste mostra o último, o melhor e a tendência.

**A página de um teste** tem em cima os blocos e, por baixo, as ações e a
**lista dos resultados** (data, valor e notas). **Enter num resultado abre
uma janela** onde o corriges (valor, data com o seletor, notas) ou o
**apagas** (com confirmação); **Registar um resultado** também abre essa
janela. **+ Novo
teste** cria os teus (nome, unidade, se é melhor mais alto ou mais baixo,
duração e instruções); os que vêm com a aplicação também se editam ou
desativam.

### Configurações sonoras (bips)

Em **Definições → Configurações sonoras** (também durante uma sessão, onde se aplicam já ao voltar)
escolhes os **bips** que avisam do fim (ou do princípio)
de um **bloco**, de uma **série** ou de um **descanso** — para perceberes que o tempo está a
acabar sem olhar para o ecrã. O bip é um tom gerado pela própria Perennia (sem ficheiros nem
dependências); se o computador não tiver som, toca o «beep» do terminal (o sino, que em muitos PC
é o altifalante da motherboard).

- **Bips** liga e desliga todos os avisos; **Bip longo no fim** é um bip mais comprido quando o
  tempo chega a zero.
- **Regras** — cada uma diz **quando**: os *primeiros* ou os *últimos* **N segundos**; **quantos
  bips por segundo** (0 = um só bip, no início da janela; 1 a 4 em cada segundo); e **onde**: em
  tudo, só nos blocos e nas séries, ou só nos descansos. Exemplos: *primeiros 10 s, um só bip*;
  *últimos 10 s, 1 bip por segundo*; *últimos 5 s, 2 bips por segundo*. Várias regras somam-se (se
  duas calharem no mesmo instante, toca um bip só). **+ Nova regra**, Enter edita, Del apaga,
  **Repor as de origem**, **Testar os bips** (toca um bloco de 15 s e um descanso de 12 s com as
  regras que estão no ecrã). As alterações gravam-se com **Guardar**.
- **De origem**: os **últimos 5 segundos, um bip por segundo**, mais o bip longo no fim.
- **Visível**: os últimos 5 segundos **vêem-se sempre**, mesmo com o som desligado: a caixa do tempo
  (em cima, ao centro) **pisca a vermelho** e mostra **5 · 4 · 3 · 2 · 1** (no ciclismo, o número
  aparece grande ao centro, no topo). **No ginásio** não há relógio no topo: a contagem vai para a
  métrica **Série / descanso**, que pisca; sem essa métrica no ecrã, o aviso ao centro mostra o número.
- Onde conta: nos **descansos** e nas **séries com tempo** do ginásio, e nos **blocos de tempo** dos
  treinos de ciclismo, corrida e remo (blocos por distância não têm contagem). A regra «só nos
  descansos» não se aplica ao ciclismo (os blocos de ciclismo não têm descanso à parte). As
  regras que mudares valem a partir da sessão seguinte.

### Terminar uma sessão (todos os desportos)

O **ciclismo é a base** e a corrida e o remo fazem agora **exatamente o mesmo**:

- **P** pausa e retoma. **Esc não termina**: pausa e abre o aviso **PAUSA** (com **Retomar
  sessão** e **Terminar treino**; P ou Esc retomam, F10 termina). **F10** (ou o botão de voltar)
  abre o diálogo **«Terminar a
  sessão?»** — o mesmo do ciclismo, com **Sim, terminar** · **Não, continuar** ·
  **Terminar sem guardar (D)**. Enquanto o diálogo está aberto a sessão fica parada. Se a
  sessão estava no PAUSA, «Não» volta a ele.
- No diálogo: **Enter, S ou Y** terminam · **Esc ou N** voltam (e retomam, se foi o
  diálogo que parou a sessão) · **D** termina sem guardar (nada de .fit nem estatísticas).
- **Sim, terminar** abre a **janela das etiquetas** (ver abaixo); **Enter, Enter** termina
  com as etiquetas sugeridas. A página de **resumo** é igual nos três desportos
  (título «Sessão concluída», onde ficou o .fit, o feedback, o **radar do que treinou** e o
  efeito no índice de longevidade).
- A sessão de ciclismo já não mostra a **distância** (em cima, à esquerda) nem o **tempo
  de sessão** (em cima, ao centro) no cabeçalho — estão nas métricas, se as quiseres.

**Simuladores** (Dispositivos): cada um dá **só os dados do seu aparelho**.
**SEM HARDWARE - Trainer** dá potência, cadência e velocidade, **sem FC**;
**SEM HARDWARE - Remo**, a remada; **SEM HARDWARE - Passadeira** (novo), a velocidade
e a distância da corrida (a inclinação que o treino ou a rota pedem fica registada na
passadeira); a FC vem **só** da **SEM HARDWARE - Banda cardíaca**.

### Etiquetas e tipo de sessão

Cada sessão (e o seu `.fit`) leva três géneros de etiquetas:

- **Tipo de sessão** — automático: `Perennia` (**sempre**) + onde foi, **pelo desporto**
  (`Indoor Cycling`, `Indoor Rowing`, `Indoor Running`, `Pool Swimming`, `Indoor Strength` no
  ginásio — vão sempre, mesmo que a janela não as mostre). Uma sessão **que segue um .gpx** também leva
  `Virtual Cycling` / `Virtual Running` e o `.fit` vai com o subtipo **virtual** (como o
  Zwift e o MyWhoosh). **Correr na passadeira não é virtual**, a não ser que sigas um
  .gpx; uma sessão sem rota é «indoor» à secura.
- **Tipo de treino** — o esforço: recuperação, resistência aeróbia, tempo, limiar,
  VO2máx, anaeróbio / sprint, trabalho, aquecimento de prova, prova, teste, técnica,
  força, mobilidade. Um treino traz o seu (escolhido no construtor); **numa sessão livre
  sugere-se pelo esforço** (IF ≈ potência normalizada / FTP, ou √(carga / 100 h) quando
  não há potência: < 0,55 recuperação · < 0,76 resistência · < 0,88 tempo · < 1,0
  limiar · < 1,15 VO2máx · mais, anaeróbio; muito variável e forte = trabalho / VO2máx).
  Os tipos servem também a análises e à IA, mais tarde.
- **Etiquetas livres** — as que escreveres.

Ao terminar, a **janela «Etiquetas da sessão»** mostra o tipo de treino (Enter muda, com
pesquisa), o tipo de sessão, as tuas etiquetas e a linha **No .fit** com tudo como vai ficar.
**+ Adicionar etiqueta** abre uma janela onde, **ao escreveres, aparecem as etiquetas que já
existem** (sem contar maiúsculas nem acentos — «pre» acha «Pré-prova»); escolhe uma ou
**Criar «…»** (também há o botão **+ Criar etiqueta nova**), e fica no catálogo para as
próximas. **Guardar e terminar** grava; **Voltar à sessão** (ou Esc) volta atrás.
No `.fit` as etiquetas vão no **nome do perfil desportivo** (mensagem `sport`, campo
`name`: `Limiar · Perennia · Indoor Cycling · Pré-prova`), onde o Garmin Connect, o Strava e
o TrainingPeaks as mostram. Ficam também na base (`session_tags`) e na análise da sessão
(linha **Etiquetas**).

### Longevidade (menu do ecrã inicial)

O cartão **Longevidade** tem o **índice de longevidade** e os **Testes de longevidade** (que
saíram da Saúde). O índice (0–100) existe para **1 dia, 1 semana, 1 mês, 3, 6 e 9 meses, 1,
2, 3, 5, 10, 15 e 20 anos**; cada linha diz se o período curto está acima ou abaixo do
seguinte (↑ ↓ =: a tendência) e, à direita, o **radar** mostra **onde o corpo tem estado mais
ou menos concentrado** no período escolhido.

A fórmula (`perennia/core/longevity.py`): nove **eixos** — aeróbio, limiar, VO2máx, anaeróbio,
força, potência, mobilidade, estabilidade (isométricos, tendões) e recuperação. Cada sessão
dá **minutos a cada eixo**: ciclismo pelo tempo em cada zona de potência, corrida, remo e
natação pelo tempo em cada zona de FC (Z1 recuperação · Z2–Z3 aeróbio · Z4 limiar · Z5 VO2máx
· Z6–Z7 anaeróbio), ginásio pelas séries de cada exercício e as suas modalidades. Para cada
eixo e período de `D` dias:

    R = minutos do eixo / (D / 7)                  (minutos por semana)
    S = 100 · (1 − e^(−R / T))                      (satura: o último minuto vale menos)
    S' = 0,75 · S + 0,25 · teste                    (se fizeste um teste desse eixo no período)
    índice = Σ peso · S' / Σ peso

`T` é a dose semanal que dá 63 % da nota (aeróbio 240 min, limiar 30, VO2máx 15, anaeróbio 6,
força 90, potência 20, mobilidade 60, estabilidade 40, recuperação 300) e os **pesos** são
maiores no VO2máx, na força e no aeróbio (1,5). **Tudo conta**: cada **treino**, os
**hábitos** (30 min de recuperação por dia com 7 h ou mais de sono e 15 por dia com HRV
registada) e os **resultados dos testes** (o último face ao teu melhor; com um só resultado
vale 60). Até haver `D` dias de histórico divide-se pelos dias que há (no mínimo 7).

- **Em cada sessão**: o resumo e a página da sessão (separador Geral) mostram o **radar do
  que treinou** (Z2 → 100 % aeróbio; VO2máx + Z2 → aeróbio e VO2máx; corrida + força →
  aeróbio e força) e a linha **Longevidade** com o que a sessão acrescentou ao índice
  (1 semana · 1 mês · 3 meses) e os eixos onde mais mexeu.
- **No construtor**: o subtítulo mostra, ao mexeres nos blocos, o que o treino
  acrescentaria ao índice se o fizesses hoje.

**A fórmula (separador «Fórmula»)**: mostra a fórmula escrita com os números em vigor e **deixa
editá-la** — o índice recalcula-se logo. **Enter num eixo** muda o **peso** e a **dose de
referência T** (minutos por semana); também se mudam a **mistura com os testes** (0,25 por
omissão) e os **hábitos** (os minutos de recuperação por dia com 7 h+ de sono e por dia com HRV).
**+ Novo parâmetro** acrescenta um eixo teu, de dois tipos: uma **métrica da Saúde** (a média no
período face ao alvo; «melhor mais alto» ou «mais baixo») ou **os minutos de um desporto** (por
semana, face a uma dose de referência), cada um com o seu **peso**; entra no índice e no radar
(até 16 eixos). **Repor a fórmula original** volta à de origem. A fórmula fica na base, na
definição `longevity_formula`, e viaja no backup («Definições»).

### GPX Conversor (construtor de treinos manuais: ciclismo e corrida)

Nos treinos **Manual** de ciclismo e de corrida, o construtor ganha o separador **GPX
Conversor**, que abre uma janela: escolhes um **percurso** (uma rota que já tens, ou
carregas um .gpx novo), a **fórmula** e a precisão, e os **blocos** do treino são gerados
a partir do perfil (nível do rolo, ou inclinação e velocidade da passadeira). O que fazem:

1. **Média móvel da altitude** (20 · 50 · 100 · 200 m): alisa o «tremor» do GPS (com 50 m a
   altitude é a média dos 50 m à volta de cada ponto) para não haver subidas falsas.
2. **Troço mínimo** (100 · 200 · 500 · 1000 m): o percurso parte-se em troços e cada um fica
   com a sua inclinação média. **Troços mais curtos seguem o terreno com mais fidelidade e
   mandam-te mexer no aparelho mais vezes** (mais oscilações manuais); troços seguidos com
   a mesma regulação juntam-se num só.
3. **Fórmula** — passadeira: **Inclinação direta** (inclinação = a do troço; descidas a 0 %) ·
   **Com calibração de 1 %** (menos 1 %, a compensação habitual da falta de ar) ·
   **Esforço constante** (a inclinação e uma velocidade que mantém o esforço, pelo custo
   energético de Minetti: abranda a subir). Rolo: **Linear** (nível = % da FTP plana + ganho
   por 1 % de inclinação) · **Física** (a força para manter a mesma velocidade, elevada a
   0,4 para o nível não saturar).
4. **Velocidade (corrida)** — a minha sugestão é **«Esforço constante»**: a passadeira
   ajusta a velocidade a cada subida e descida e tu só tens de aguentar o mesmo esforço;
   com **«Constante»** corres sempre à mesma velocidade, e com **«Livre»** decides tu (os
   blocos passam a ser por distância e acabam quando a fizeres). A velocidade nunca passa
   do **máximo da passadeira** (Definições → Desportos).

A inclinação respeita o **máximo** da passadeira e o novo **Passo da inclinação** (0,1 · 0,5
· 1 %: de quanto em quanto a tua passadeira sobe), que está em **Definições → Desportos**
(corrida) ao lado da **velocidade máxima** e da **inclinação máxima**; o construtor
arredonda a esse passo (←/→ e valores escritos).

### Exercícios: grupos musculares, disciplinas e listas

A lista de **Exercícios** (ecrã inicial) tem agora:

- Uma tab por modalidade, com **novas**: **Mobilidade**, **Tendões** e **Isométrico**.
  A tab **Longevidade** saiu (a Longevidade é um menu).
- A tab **Grupos Musculares**: os **grupos** (pernas, anca, peito, costas, ombros, braços,
  core, corpo inteiro, mobilidade) e os seus **subgrupos** (quadríceps, isquiotibiais,
  dorsais…). **+ Novo grupo**; Enter abre um grupo, onde mudas o nome, juntas **+ Novo
  subgrupo**, mudas o nome (Enter) ou apagas um subgrupo (Del) e podes apagar o grupo (os
  exercícios passam a «corpo inteiro»).
- Em cada exercício (Enter), **Grupo muscular** e **Subgrupo muscular** são **listas**
  (Enter abre a lista com pesquisa; o subgrupo é um dos do grupo), e **Modalidades** e
  **Material** abrem listas com pesquisa onde marcas o que quiseres (já não são setas).
- **+ Nova disciplina** (botão em baixo, em todas as tabs): dás-lhe um nome e ela **ganha
  logo o seu separador** (e passa a estar entre as modalidades do ginásio). Numa
  disciplina tua, **Apagar esta disciplina** tira o separador (os exercícios só dela e os
  treinos passam para a Força).

### Saúde

O cartão **Saúde** tem:

- **Diário** (de hoje, de ontem, ou qualquer dia com ←/→ na linha "Dia"):
  sono, energia, humor, stress, dores, como te sentiste no treino, peso,
  cintura, tensão, FC em repouso, HRV, passos, o que almoçaste e jantaste,
  a confeção, "comi doces ao almoço?", "comi doces ao jantar?", "comi fora?",
  proteína, álcool, cafés, água e hora de deitar. Cada métrica tem uma
  **nota** (tecla **N**) e o dia tem uma nota livre.
- **Gráfico do dia** (no Diário, a linha «Gráfico do dia»; ou no dia do calendário, «Sono, stress
  e FC do dia»): 24 h com as **fases do sono** em cima, o **stress** em barras pela cor do nível,
  a **FC** numa linha e a **HRV** da noite em pontos; por baixo a Body Battery do dia (máxima,
  mínima, carregada — o Garmin não dá a Body Battery hora a hora), o sono, o stress, a FC e a
  HRV. ←/→ mudam de dia. Precisa das séries do Garmin (Sincronização → GarminDB com
  Monitorização, Sono e HRV). Opções em **Avançado → Gráfico do dia** (ver «Ronda 48»).
- **Métricas do diário** (ver «Ronda 20» acima: descontinuar, apagar, perguntas «se sim, onde?»,
  catálogo e CSV): cria as tuas com **+ Nova métrica** (em baixo, à direita, como os
  outros botões de adicionar; sim/não, número, escala 1–5, texto, escolha ou hora), liga e
  desliga (**A**) e ordena (←/→). Dá para chegares às
  tuas ~50 e passar delas.
- **Fonte dos indicadores.** Cada indicador tem o campo **Fonte** (em **Métricas → Enter**, numa
  lista): *Qualquer (automática)*, *Manual*, *GarminDB (Garmin)*, *HRV4Training*, *Ficheiro CSV*,
  *Balança / aparelho*, *Análises clínicas* ou *Outra*. Mostra-se na lista de métricas e, no
  **Diário**, por baixo de cada valor («Fonte: GarminDB (Garmin)»; num valor já gravado vale a
  **origem com que foi gravado**, num dia vazio a Fonte do indicador). Os indicadores de origem
  vêm com a sua fonte (os passos são do Garmin, a prontidão do HRV4Training, o resto «Manual»
  ou «Qualquer» quando mais do que uma fonte os dá); os que as importações criam herdam a da
  origem. **Impacto nas sincronizações:** quando a Fonte do indicador é uma e a importação vem de
  outra, a importação **não substitui um valor que já lá esteja** de outra origem (preenche só os
  dias vazios) e o relatório diz quantos ficaram («N mantidos»); com a Fonte *Qualquer*, ou
  quando a importação é da própria Fonte, grava e substitui como antes. Desliga-se em
  **Avançado → Ligações externas → Saúde: respeitar a Fonte** (`health_respect_source`). A coluna
  `fonte` do .csv da Saúde fixa a origem de cada linha. Na base de dados é a coluna
  `metric_defs.source` (criada sozinha nas bases anteriores) e, por valor, `daily_values.source`.
- **Tendências:** o gráfico de qualquer métrica nos últimos 14 a 365 dias.
- **A Saúde está em separadores**: **Análises**, **Diários**, **Tendências**,
  **Métricas**, **Pressão arterial**, **Assistente de saúde** e **os que criares** (ver abaixo).
  (Os **Testes de longevidade** passaram para o menu **Longevidade**.)
- **Análises:** a lista das **colheitas** (uma por data, com o laboratório e o número de
  resultados; **+ Nova análise** em baixo, à direita). **Enter numa colheita** abre-a: todos
  os resultados, por área, cada um com o **valor atual, a tendência e os 3 valores
  anteriores**, e o **comentário do médico** dessa análise (Enter numa linha escreve-o);
  **Comentário geral do médico** é um botão **em baixo**, dentro da colheita (já não está no
  topo da lista). Botões: Catálogo e Editar esta colheita; **Colheitas** volta à lista.
- **Análises clínicas:** uma por data, com laboratório, notas e a caixa do
  **comentário do médico**; os resultados aparecem agrupados por área e exame
  (Hematologia · Hemograma, Bioquímica · Ferro…), com ▲/▼ quando estão fora.
  **Importar do Excel** lê o teu ficheiro (folhas `readings` e
  `ref_parameter`): cria o **catálogo de parâmetros** com a unidade e o
  intervalo de referência tirado do texto do laboratório para um homem da tua
  idade (ex.: Ferritina 50–300 de ">15 anos (homem)"). Valores como
  `4,1 [55,2]` (absoluto e %) e `< 1,1` são entendidos. Voltar a importar
  atualiza os resultados e mantém as notas e o comentário do médico. No
  catálogo podes corrigir à mão um intervalo (fica marcado ✎ e não volta a
  ser mudado pelas importações) — útil para os que o texto não deixa
  calcular, como a HbA1c NGSP e a eTFG. **Evolução de um marcador** mostra o
  mesmo marcador ao longo das análises.
- **Importar dados:** CSV do HRV4Training, JSON do export do Garmin, o
  Excel das análises, o **GarminDB**, ou qualquer CSV com uma coluna de data.
  Do HRV4Training entram a FC e a rMSSD da manhã, os pontos de recuperação,
  AVNN/SDNN/pNN50/LF/HF, as horas de sono, de deitar e de acordar, as tuas
  respostas (qualidade do sono, energia, dores, fadiga, motivação, viagem,
  doença, álcool), o treino (tipo, RPE, duração), o peso e as etiquetas
  personalizadas, e a temperatura das notas (`BodyTemperature:35.6;`). As
  datas do export vêm em ano-dia-mês e às vezes com o ano cortado (`026-…`):
  a Perennia percebe as duas coisas. As colunas reconhecidas (data, rMSSD,
  FC, pontos de recuperação, passos, sono, stress…) vão para as métricas
  certas e ficam marcadas com a origem; as outras ignoram-se, ou criam
  métricas novas se ligares essa opção. Põe os ficheiros em `data/in/hrv4training`
  (o HRV4Training), `data/in/analises` (as análises) ou `data/in/csv`.

### Pressão arterial (várias medições por dia, por período)

Separador **Pressão arterial** da Saúde. Cada medição é um registo: **dia, período, hora, máxima,
mínima, pulsação e nota**. Fazes as que quiseres por dia.

- **+ Medição** abre a janela. O período vem sugerido pela hora (manhã / tarde / noite) e
  escolhe-se numa lista. **«Guardar e mais uma»** grava e deixa a janela pronta para a seguinte
  do mesmo período — é assim que fazes **3 medições de manhã** de seguida. **«Guardar e sair»**
  fecha.
- **Cada período tem a sua média** (3 medições de manhã → um valor da manhã; 3 à noite → um
  valor da noite) e **o dia tem a média diária**. A lista mostra, por dia, a média diária e as
  dos períodos com o número de medições: `126/82 · Manhã 130/84 (3) · Noite 122/80 (3)`.
- **Enter num dia** abre as medições desse dia, por período; Enter numa medição edita-a ou
  apaga-a. **Outro dia…** abre o calendário.
- **Períodos** (botão): muda os nomes ou cria os teus (até 6), por exemplo «Antes do treino».
  Se tirares um período, as medições dele não se perdem: ficam «Sem período».
- **Média diária:** por omissão é a **média das médias dos períodos** (manhã e noite pesam o
  mesmo); podes mudar para a média de todas as medições. Também podes mandar **ignorar a 1.ª
  medição** de cada período com 3 ou mais. Ambas em Definições → Avançado → Saúde e pressão
  arterial (ao guardar, as médias são refeitas).
- **Classificação** (baixa / normal / alta / muito alta) pelos limiares das opções (135/85 por
  omissão, o valor habitual para medições em casa). Não é um diagnóstico.
- No **Diário**, as duas linhas antigas da tensão passaram a **uma linha «Pressão arterial»**
  que mostra a média do dia e abre as medições. A média diária continua a alimentar as
  **Tendências** (métricas «Tensão arterial (máxima)» e «(mínima)»), a longevidade e a AdHoc.
- Os valores que já tinhas no diário passaram, sozinhos, a medições «Sem período».
- **Exportar:** AdHoc Analysis → fonte **Pressão arterial** (uma medição por linha, com a média
  do período e a do dia ao lado), ou `python main.py --adhoc-exportar bp`.

### Separadores da Saúde criados por ti

Como as disciplinas do ginásio: o botão **+ Separador** (em cima, à direita, em quase todos os
separadores da Saúde) pede um nome e cria um separador novo (Fisioterapia, Dentista,
Suplementos…). **Todo o separador tem a componente Notas**: **+ Nota** (data, título e texto);
Enter numa nota edita-a ou apaga-a. **Mudar o nome** e **Apagar separador** (apaga também as
notas, com confirmação) estão em baixo. O módulo próprio de cada separador fica para depois; a
base (separador, notas, backup, e o que o Assistente de saúde lê) já existe.

### O Assistente de saúde

Separador **Assistente de saúde** da Saúde. Conhece as **análises**, a **pressão arterial**, o
**diário** (sono, FC em repouso, HRV, peso, cintura, hábitos), **as notas dos teus separadores**
e **sinais do treino** (carga, forma, FC das sessões). Mostra uma linha por componente, com o
que acha; **Enter abre** cada uma:

| Componente | O que olha |
|---|---|
| **Avaliação geral** | uma linha por componente e o que merece atenção primeiro |
| **Análises clínicas** | o que está fora do intervalo (e se já estava nas anteriores), o que se mexeu muito dentro do intervalo, o que o médico disse |
| **Pressão arterial** | a média recente, por período, a tendência face à base; uma medição isolada muito alta é sempre assinalada |
| **Recuperação e sono** | sono, FC em repouso e HRV recentes face à tua base; dores, stress, energia |
| **Corpo** | peso e cintura face à base |
| **Hábitos diários** | álcool por semana, doces, refeições fora, água, passos, cafés |
| **Sinais do treino** | carga crónica, fadiga, forma, dias seguidos, FC máxima vista |
| **Os teus separadores** | as notas mais recentes de cada separador teu |

Compara o **período recente** (14 dias) com o **de base** (90 dias); as janelas e todos os
limiares estão em Definições → Avançado → Saúde e pressão arterial. Numa colheita, o botão
**Assistente de saúde** abre a leitura dessa colheita. **O que existia para o médico fica como
estava** (comentários por resultado e comentário geral): o assistente é mais uma leitura, não a
substitui. **Não faz diagnósticos**; diz quando é caso para falar com um médico.

### O Treinador

Cartão **Treinador** no ecrã inicial. Tem cinco separadores:

- **Hoje** — o que fazer hoje (descanso, fácil, qualidade…) a partir da tua forma, da carga de
  ontem, da recuperação (sono, FC em repouso, HRV, dores), do que está no calendário e do teu
  eixo mais fraco da longevidade; e os **comportamentos** a cuidar. **«Abrir este treino no
  construtor»** programa-o.
- **Eventos** — planear um evento numa data. **+ Evento de resistência** ou **+ Evento de
  força** abrem as perguntas do Treinador:
  - *Resistência* (ciclismo, corrida, remo, natação): nome, data, prioridade, **a rota (.gpx)**
    — escolhida numa lista das rotas importadas, preenche a distância e a subida —, a
    **velocidade média pretendida**, a **hora de partida**, a **disponibilidade** (minutos por
    dia de semana e por dia de fim de semana), **férias de/até** (um período em que podes
    treinar mais; sem férias fica limitado ao dia a dia e ao fim de semana) e notas.
  - *Força*: nome, data, prioridade, **limite de tempo** (ex.: 5 min), sessões por semana e os
    **objetivos** — cada um com o exercício (lista dos teus exercícios, ou escrito), a unidade
    (repetições, kg, segundos, metros), o objetivo e **o que fazes hoje**. Serve para «200
    flexões e 50 elevações em 5 min» e para «flexões, elevações, peso morto, agachamento e
    saco de areia».
  - **Enter num evento** abre o plano: quanto falta, **se é realista** (na bicicleta: a potência
    média que a velocidade pede face à tua FTP e ao que se aguenta nessa duração; o teu treino
    mais longo face ao evento; na força: a progressão por semana de cada objetivo e o ritmo em
    repetições por minuto), a disponibilidade, as **fases** (base → construção → específica →
    afinação, com datas), a **alimentação e hidratação** (hidratos e líquidos por hora, totais,
    e as refeições acertadas pela hora de partida) e as **perguntas** sobre o que ficou por
    dizer. **«Pôr no calendário»** agenda as sessões propostas (dentro dos minutos de cada dia;
    nas férias há mais dias); voltar a pôr substitui as anteriores; **«Tirar do calendário»**
    desfaz. Apagar o evento tira também as sessões dele.
- **Desafios** — todos os teus desafios com o que o Treinador acha. **Enter** (ou o botão
  **Treinador** no detalhe de um desafio) abre o feedback: onde estás, **longe ou perto**, o
  que falta por semana, e a pergunta **«Quão importante é este desafio para ti?»** (lista:
  baixa / média / alta). Com a resposta, **ajusta os treinos**: propõe as sessões por semana e
  **«Pôr no calendário»** agenda-as (prioridade alta: 4 semanas; média: 2; baixa: não mexe).
- **Longevidade** — o **caminho para a longevidade**: o índice, os teus pontos fortes, as
  **fraquezas** (eixos abaixo de 50) e as **fases** propostas (4 semanas cada, duas fraquezas de
  cada vez: mais aeróbio, força, VO2máx…), com o que fazer em cada uma; a primeira fase pode ir
  para o calendário. O mesmo abre-se no menu Longevidade (**Treinador: caminho para a
  longevidade**).
- **Programar treino** — escolhes o **desporto** (ciclismo, corrida, remo), o **foco**
  (recuperação, Z2, tempo, sweet spot, limiar, VO2máx, anaeróbio) e a **duração**; o Treinador
  mostra o treino que faria e o feedback dele, e **«Abrir no construtor»** abre-o no construtor
  de treinos, por guardar, para ajustares. Se estiveres cansado, encurta o bloco principal.

**Feedback a um treino construído.** No construtor de treinos, o botão **Treinador** dá o
feedback ao treino que lá está, **tendo em conta a tua forma atual**: a carga face à carga típica
das tuas sessões, como ficas no dia seguinte (TSB), a duração face ao teu treino mais longo, a
recuperação, os minutos em Z4 e Z5, a falta de aquecimento, blocos fortes seguidos. Um treino
pesado demais para a forma que tens é apanhado, com uma sugestão concreta e o botão **«Aplicar a
versão mais leve»** (tira repetições até a carga descer; fica por guardar). **Só aparece depois
de pedires**; a partir daí o veredicto fica **ao vivo** na linha por baixo do título e
atualiza-se a cada alteração (desliga-se em Definições → Avançado → «Construtor: feedback do
Treinador ao vivo»). O Treinador programa treinos de ciclismo, corrida e remo; para a força,
planeia as sessões no calendário (ainda não preenche o construtor de força).

### Aconselhamento: regras, LLM local ou agente online

O Treinador e o Assistente de saúde têm, no topo, a linha **Aconselhamento** (lista):

| Modo | O que é | Estado |
|---|---|---|
| **Regras da Perennia (offline)** | as regras descritas acima, com os limiares das opções; sem rede e sem IA | **funciona já** |
| **LLM local (offline)** | um modelo a correr no teu computador (Ollama, LM Studio, llama.cpp); nada sai da máquina | preparado, **por ligar** |
| **Agente online** | Claude, ChatGPT, Gemini ou outro compatível; **os dados do pedido são partilhados com o fornecedor** | **Claude ligado** (ronda 51); os outros preparados, por ligar |

Nos dois modos com LLM, **antes de qualquer envio** vês: os **tokens do pedido** (≈), se **cabe
na janela do modelo local** ou o **custo máximo** no online, os **dados partilhados** (as
categorias autorizadas; **nada do Strava**), e **«Ver o que seria enviado»** mostra o pedido
inteiro, os tokens por partes e deixa desligar categorias. Podes juntar **a tua pergunta**.
Com o **Claude**, **Enviar** pede confirmação e envia (ver «Ronda 51»); nos outros (LLM local,
ChatGPT, Gemini) as chamadas ainda não estão ativas e o botão fica desligado. A leitura das
regras aparece sempre por baixo. A escolha guarda-se por figura.

- **Chave do fornecedor: só por variável de ambiente** — `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
  `GEMINI_API_KEY` ou `PERENNIA_AI_API_KEY` (outro); no Claude também serve o `ant auth login`.
  Nunca se escreve na aplicação nem fica na base; o ecrã só diz «definida» ou «em falta».
- **LLM local:** o endereço (por omissão `http://127.0.0.1:11434`; ou a variável
  `PERENNIA_LLM_URL`) e o nome do modelo estão em Definições → Avançado. Se o endereço não for
  deste computador, o ecrã avisa que isso já não seria offline.

### Sincronização (GarminDB)

Em **Backups e Sincronização → Sincronização** (o botão da barra do topo; a Sincronização já
não está nas Definições) trazes os teus dados de uma fonte para a
base da Perennia. As opções gravam-se logo. Cada fonte tem o seu separador:

- **Saúde (.csv)** — o diário de saúde **por data**: uma linha por dia, a coluna `data`, uma
  coluna por métrica do diário **com o nome que ela tem na Perennia** (número, sim/não, escala,
  hora, escolha ou texto) e a `nota` do dia. **Descarregar o modelo (.csv)** dá o cabeçalho e
  uma linha de exemplo; **Exportar o diário (.csv)** dá o que já tens, no mesmo formato.
  Colunas desconhecidas ignoram-se e os valores inválidos contam-se (não param a importação).
  Há duas colunas extra: `nota` e **`fonte`** (de onde vêm os valores dessa linha: `manual`,
  `garmin`, `hrv4training`, `csv`, `device`, `lab`, `other`; vazia = `csv`). Ver «Fonte dos
  indicadores» na Saúde.
  Também por `--csv-modelo saude`, `--csv-exportar saude` e `--importar saude ficheiro.csv`.
- **HRV4Training (.csv)** — o export da app (Definições → Exportar
  medições). Entra no diário da Saúde.
- **Análises (.csv)** — uma linha por resultado: data, análise, valor (e,
  se quiseres, unidade, mínimo, máximo, laboratório), separador «,» ou «;»,
  datas AAAA-MM-DD ou DD/MM/AAAA. Também serve o Excel das análises.
- **CSV** — **artigos, exercícios (com a coluna `notas`), grupos e subgrupos musculares, disciplinas,
  testes de aptidão, o glossário** (`separador;termo;definicao`) e os **tipos de material**: para cada conjunto, **Descarregar o modelo
  (.csv)** (o cabeçalho e uma linha de exemplo), **Exportar o que tenho (.csv)** e
  **importar** um .csv preenchido (a Perennia descobre o conjunto pelo cabeçalho; cria o que
  falta e atualiza o que já existe, pelo nome, sem duplicar). Os ficheiros são UTF-8
  (com BOM, o Excel abre-os bem) com `;` a separar colunas (na importação aceita-se também
  `,` e tab) e `|` a separar listas dentro de uma célula (`Isométrico|Força`). Os grupos,
  subgrupos, modalidades (disciplinas) e material que não existirem **são criados**.
  Os modelos e as exportações gravam-se em `data/out/csv`; o .csv a importar põe-se em
  `data/in/csv`. Os tipos de material são só de consulta.
- **Upload manual** — **uma atividade** de cada vez, vinda do teu
  computador: um **.fit** (relógios Garmin, Wahoo, Zwift…) ou um **.tcx**.
  Escolhe-o na lista (a Perennia procura só em `data/in/atividades`) ou
  **arrasta-o para a janela** (de qualquer sítio). A Perennia lê-o e mostra, numa
  janela, o **nome**, o **desporto** (que podes mudar com ←/→), a data, o
  tempo total e em movimento, a distância, a subida, a FC, a potência, as
  calorias e o n.º de voltas; **Fazer upload** guarda a atividade no
  Histórico desse desporto (e conta para a forma e a fadiga), **Cancelar**
  descarta. Carregar o mesmo ficheiro outra vez não duplica. Um ficheiro
  estragado ou incompleto dá uma mensagem de erro e não guarda nada.
- **TrainingPeaks (.csv de atividades)** — no TrainingPeaks web:
  Calendário → Exportar → Workouts. As atividades entram no Histórico com a
  **TSS do TrainingPeaks** e contam para a forma e a fadiga. Os treinos só
  planeados (sem tempo feito) ignoram-se; importar outra vez não duplica.

Cada separador mostra **só** os ficheiros da sua pasta em `data/in`: `data/in/hrv4training`,
`data/in/analises`, `data/in/trainingpeaks`, `data/in/historico`, `data/in/csv` (o CSV e a Saúde) e
`data/in/atividades` (o Upload manual). Ou arrasta o ficheiro para a janela, de qualquer sítio.
Enter importa.

E o [GarminDB](https://github.com/tcgoetz/GarminDB), que descarrega os dados do
Garmin Connect para bases locais. A Perennia **lê essas bases** e, se o GarminDB estiver
instalado, corre-o por ti. **Tudo fica dentro de `data/garmin`**:

| Pasta | O quê |
|---|---|
| `data/garmin/config/GarminConnectConfig.json` | a configuração do GarminDB: o **utilizador** (o e-mail), as datas, os dados ligados — **sem palavra-passe** |
| `data/garmin/config/garmin_tokens.json` | o **token** da sessão, que o próprio GarminDB guarda depois do login (não é a palavra-passe; é o que o deixa entrar sem pedir o código MFA de cada vez) |
| `data/garmin/bases/DBs/` | as bases que o GarminDB cria (`garmin.db`, `garmin_activities.db`, …) |
| `data/garmin/bases/Backups/` | as cópias de segurança das bases |

A Perennia corre sempre o GarminDB com `-f data/garmin/config`, e a configuração aponta para
`data/garmin/bases` (`directories.base_dir`, absoluto). Nada vai para `~/.GarminDb` nem para
`~/HealthData` (quem já os tinha: na primeira vez são **copiados** para `data/garmin`, sem a
palavra-passe — ver a secção 8).

**A palavra-passe do Garmin é pedida a cada sincronização e não fica guardada em lado
nenhum** — nem na base de dados, nem na configuração, nem nas cópias `.bak`, nem na linha de
comandos, nem numa variável de ambiente, nem na memória da aplicação depois de acabar. Ao
carregar em **Sincronizar agora** (com «descarregar» ligado) abre-se uma janela para a escreveres
(aparece como `•••`). Enquanto o GarminDB corre, ela fica num ficheiro temporário privado (só o
teu utilizador o lê) dentro de `data/garmin/config`, apontado por `credentials.password_file`; no
fim (mesmo que falhe) é escrito por cima e apagado. **Só importar** (ler o que já está nas bases)
não pede palavra-passe. Uma palavra-passe que estivesse escrita na configuração (à mão, ou das
versões anteriores) é **retirada** antes de correr, e não é usada.

**Versões que funcionam (desde 16/11/2026): Python 3.12+ e GarminDB 4.** Nesse dia saiu o
`fitfile` 2.0, que tirou o `fitfile.field_enums`; o GarminDB 3.x (o último que o pip instala num
Python 3.11) usa-o e falha logo ao arrancar com **`AttributeError: module 'fitfile' has no
attribute 'field_enums'`**. E o GarminDB 3.x entra no Garmin pelo `garth`, que deixou de conseguir
fazer logins novos (a Garmin mudou a autenticação). O GarminDB 4 resolve as duas coisas, mas precisa
do Python 3.12 ou mais recente. A Perennia verifica isto: nos **Requisitos** aparece a linha
«Versões: Python … · GarminDB … · fitfile …» (✓) ou o problema (✗) com o que fazer, e:

- **com Python 3.12+** — carrega em **Atualizar o GarminDB** (no separador GarminDB; corre
  `pip install --upgrade "garmindb>=4"` no Python da Perennia) ou corre o `perennia_setup` outra vez
  (pergunta se queres atualizar). À mão: `.venv\Scripts\python -m pip install --upgrade
  "garmindb>=4"` (Windows) ou `.venv/bin/python -m pip install --upgrade "garmindb>=4"`;
- **com Python 3.11** — instala o Python 3.12 ou mais recente (python.org; no Windows marca «Add
  python.exe to PATH») e corre o `perennia_setup` outra vez: ele usa o Python novo, guarda o `.venv`
  antigo em `.venv-antigo` e cria um novo (os teus dados em `data/` não mudam). Com o 3.11 a
  Perennia já não instala o GarminDB (ficaria avariado).

Instala sempre o GarminDB **no Python da Perennia** (o `.venv`), não no Python do sistema: é com ele
que a Perennia o corre (e procura primeiro o `garmindb_cli.py` do `.venv`).

1. Instala e configura o GarminDB: o **`perennia_setup`** faz tudo (responde «s» ao GarminDB:
   instala-o, guarda o e-mail e faz o primeiro login com o código MFA, se a conta o tiver). Sem
   o setup: `python -m pip install garmindb` no `.venv`, o e-mail em **Definições → Ligações
   externas → Garmin** e, para o primeiro login (o código MFA), `python main.py --garmin-login`
   numa linha de comandos.
2. Escolhe as opções (ficam guardadas):
   - **Período**:
     - *Só o mais recente* — `--latest`: o GarminDB traz só o que falta desde
       o último dia que já tem; a Perennia importa a partir da última
       sincronização.
     - *Todo o histórico* — sem `--latest`: desde as datas de início da
       configuração do GarminDB (`data.<dado>_start_date`; nas atividades,
       as últimas `download_all_activities`).
     - *Um intervalo de datas* — **Desde** e **Até** (Enter abre o
       **seletor de datas**; ←/→ também muda um dia, Shift um mês). Com **Escrever as datas na configuração** ligado, as datas vão
       para `data.<dado>_start_date` e `data.<dado>_end_date` (formato
       MM/DD/AAAA) do GarminDB, com uma cópia `GarminConnectConfig.json.bak`
       antes; a Perennia importa só esse intervalo. As atividades, no
       GarminDB, contam-se por número e não por data: a Perennia filtra-as
       pelas datas ao importar.
   - **Dados**: Atividades (`--activities`), Monitorização diária
     (`--monitoring`: passos, stress, Body Battery…), FC em repouso
     (`--rhr`), HRV (`--hrv`), Sono (`--sleep`), Peso (`--weight`). Todos
     juntos dá `--all`.
   - **Passos do GarminDB**: descarregar do Garmin Connect (`--download`),
     copiar de um relógio ligado por USB (`--copy`), importar para as bases
     do GarminDB (`--import`), analisar (`--analyze`) e voltar a descarregar
     o que já existe (`--overwrite`).
   - **Pastas do GarminDB**: fixas, `data/garmin/config` (vai como `-f`) e `data/garmin/bases`.
   - A linha **Comando** mostra o comando exato que vai correr.
   - **Requisitos** (✓/✗, com o que fazer em cada ✗): GarminDB instalado, configuração
     (`data/garmin/config/GarminConnectConfig.json`), utilizador, pelo menos um tipo de dados e um
     passo (a palavra-passe não é um requisito guardado: é pedida ao sincronizar). **Sincronizar agora** só corre se estiver tudo o que é preciso e, se faltar algo, diz
     o quê (e fica no relato) em vez de dar um erro do GarminDB.
   - **O que está a acontecer.** Ao sincronizar, o ecrã mostra os **passos** (✓ feito · ▶ a decorrer
     · ✗ falhou · – saltado): *verificar os requisitos → escrever o intervalo na configuração (se
     for o caso) → correr o GarminDB (descarregar → importar → analisar) → importar para a
     Perennia → concluído*, cada um com o seu pormenor (por exemplo «saúde: 1 240 valores em 31
     dias · atividades: 12 (3 novas)»), e por baixo as **últimas linhas que o GarminDB vai
     escrevendo**, ao vivo, como na linha de comandos (quantas: `garmin_log_lines`). Fica visível
     depois, como «Última sincronização». Quando falha, a Perennia traduz as causas típicas em
     português: verificação em dois passos (MFA), palavra-passe recusada, demasiados pedidos
     (esperar ~30 min), configuração em falta, sem rede, sem permissão numa pasta. O GarminDB não
     fica à espera de que escrevas nada: se pedir um código, falha logo e diz o que fazer
     (`python main.py --garmin-login` numa linha de comandos, ou o `perennia_setup` outra vez).
   - **Primeira vez? Passo a passo** abre a lista do que fazer num computador novo.

   **Dar a Perennia a um colega — ele consegue sincronizar?** Sim, mas cada pessoa usa **a sua conta
   Garmin**; nada da tua conta viaja com a aplicação (a pasta `data/` não vai para o git e a
   palavra-passe nunca é gravada). O colega corre o **`perennia_setup`**, responde «s» ao GarminDB
   (instala-o, escreve o e-mail dele e faz o primeiro login com o código MFA) e depois, na
   Perennia, escolhe o período e os dados e carrega em **Sincronizar agora** — escrevendo a
   palavra-passe quando a janela a pede. Ver «Dar a Perennia a um amigo» (secção 7).
3. **Sincronizar agora** (o botão principal, ou Ctrl+S) corre o GarminDB e
   importa; **Só importar** lê o que já está nas bases, sem correr o
   GarminDB. Sem o GarminDB instalado, Sincronizar agora também só importa.
4. Manutenção: **Cópia de segurança das bases** (`--backup`, um `.zip` em
   `data/garmin/bases/Backups`) e **Reconstruir as bases** (`--rebuild_db`, quando o
   GarminDB o pedir numa mudança de versão). As duas perguntam antes.

Entram na **Saúde**: passos, FC em repouso, FC mínima e máxima do dia, stress
médio, Body Battery (máxima, mínima, carregada), SpO2, respiração, calorias
ativas, distância, andares, minutos moderados e vigorosos, sono (total,
profundo, leve, REM, acordado, pontuação, stress no sono), HRV da noite e
semanal com o estado, e o peso. Ficam marcados com a origem "garmin";
voltar a importar atualiza o mesmo dia em vez de duplicar. O GarminDB 4 guarda o sono em
`sleep.db` e a HRV em `hrv.db` (o 3 guardava tudo na `garmin.db`): a Perennia lê onde estiverem.

E entram as **séries do dia** (desde a ronda 48; opção «Garmin: trazer as séries do dia»): as
**fases do sono** (`sleep.db` → `sleep_events`), o **stress** a cada poucos minutos
(`garmin.db` → `stress`), a **FC** ao longo do dia (`garmin_monitoring.db` → `monitoring_hr`) e
a **HRV** da noite (`hrv.db` → `hrv_value`). Vêm com os dados escolhidos (Sono → fases;
Monitorização → stress e FC; HRV → HRV) e desenham o **gráfico do dia** (ver «Gráfico do dia», na
Saúde). A **Body Battery não tem série**: o GarminDB só guarda a máxima, a mínima e a carregada
de cada dia. Guardam-se os últimos 365 dias (opção `garmin_intraday_days`; 0 = todos).

Entram também as **atividades** (`garmin_activities.db`): aparecem no fim
do separador **Histórico** de cada desporto, marcadas «Garmin», com tempo,
distância, FC, subida e carga. As distâncias são convertidas para km e m
quando o GarminDB está em milhas e pés (`settings.metric = false`).
Importar outra vez não as duplica.

**O .fit de cada atividade** (em `data/garmin/bases/FitFiles/Activities`) dá a potência, a FC,
a altitude e a cadência ao segundo (o gráfico da análise), a NP, a TSS e as zonas. Liga-se à
atividade pelo nome (`<número>_ACTIVITY.fit`) ou, nos **treinos virtuais** (Zwift, MyWhoosh,
Rouvy…), cujo .fit o Garmin Connect devolve com o nome original (`2026-12-01-18-30-12.fit`),
**pela hora de início** (±120 s, opção `fit_match_tolerance_s`; vale a hora do
`activity_<número>.json` do GarminDB). Sem .fit, a ficha da atividade diz «Ficheiro .fit: não
encontrado» — volta a sincronizar com «descarregar», ou carrega o .fit no Upload manual.

A Saúde (**Importar dados → Sincronização (GarminDB)**) abre o mesmo ecrã.

#### Trazer o «delta»: de uma data até hoje, substituindo o que já existe

Já sincronizaste uma vez e queres trazer tudo **a partir de uma data de referência (incluída)
até hoje**, por cima do que já está? No separador GarminDB:

1. **Período** → **Um intervalo de datas**: **Desde** = a data de referência (Enter abre o
   calendário; esse dia conta), **Até** = hoje. Deixa ligado **Escrever as datas na
   configuração** (a Perennia escreve-as na configuração do GarminDB, com uma cópia `.bak` antes).
2. **Dados**: os que queres (todos = `--all`).
3. **Passos**: **Descarregar**, **Importar**, **Analisar** e também **Voltar a descarregar o que
   já existe** (`--overwrite`) — sem ele o GarminDB não volta a buscar os dias que já tem.
4. A linha **Comando** deve mostrar algo como
   `garmindb_cli.py -f data/garmin/config --all --download --import --analyze --overwrite`
   (sem `--latest`).
5. **Sincronizar agora** e escreve a palavra-passe quando a pedir (não fica guardada).

O que é substituído na Perennia:
- **Atividades**: cada uma é **atualizada** pelo número da atividade do Garmin (nome, desporto,
  tempos, distância, FC, calorias, carga), sem duplicar.
- **Saúde**: os valores do Garmin **substituem** os que lá estão, **exceto** quando o indicador
  tem uma **Fonte** diferente de Garmin e o dia já tem um valor de outra origem (por exemplo,
  escrito à mão) — esses ficam e o relato diz «N mantidos (outra Fonte)». Para o Garmin ganhar
  sempre: desliga **Definições → Avançado → Ligações externas → «Saúde: respeitar a Fonte dos
  indicadores»** antes de sincronizar (e volta a ligar depois), ou muda a Fonte só desses
  indicadores (Métricas → Enter → Fonte).

Atenção:
- **As atividades contam-se por número, não por data**: o GarminDB descarrega as últimas N
  (`download_all_activities` em `data/garmin/config/GarminConnectConfig.json`; a configuração
  criada pela Perennia usa 1000) e a Perennia filtra-as pelas datas ao importar. Se desde a data
  de referência houver mais atividades do que isso, aumenta esse número antes.
- **Nas vezes seguintes** volta a **Só o mais recente** (`--latest`) e desliga «Voltar a
  descarregar»: traz só o que falta desde a última sincronização. O `--latest` sozinho não serve
  para o delta com substituição (começa no dia antes da última sincronização e não volta a buscar
  o que o GarminDB já tem). Se depois do intervalo o `--latest` não trouxer dias novos, repete o
  intervalo com «Até» = hoje.

#### O que faz o «Só importar»

**Não liga ao Garmin Connect.** Lê o que o GarminDB **já descarregou** para as bases
(`data/garmin/bases/DBs/`) e passa isso para a Perennia:
- **Não** corre o GarminDB, **não** descarrega nada novo, **não** pede a palavra-passe e **não**
  escreve as datas na configuração do GarminDB.
- **Importa** o mesmo que a sincronização (atividades, com o pormenor dos .fit, e a saúde) e corre
  a análise automática das atividades novas — em segundo plano, com o mesmo relato.
- Respeita o **Período**: com **Um intervalo de datas**, importa só de «Desde» a «Até» (os dois
  incluídos); com **Só o mais recente**, a partir do dia antes da última sincronização; com
  **Todo o histórico**, tudo o que está nas bases.
- **Substitui da mesma maneira**: as atividades atualizam-se pelo número, os valores de saúde
  respeitam a Fonte dos indicadores (ver acima). Conta como a última sincronização.

Quando é útil:
- correste o GarminDB por fora (numa linha de comandos) e queres trazer o resultado;
- mudaste algo do lado da Perennia (desligaste «respeitar a Fonte», alargaste o intervalo) e queres
  voltar a importar sem descarregar outra vez;
- a sincronização descarregou bem mas a importação para a Perennia falhou ou foi cancelada.

Sem bases do GarminDB ainda, avisa que não há nada para importar e diz para usares primeiro
**Sincronizar agora**. Para o delta: se o GarminDB já tiver os dias até hoje, basta o intervalo
com «Desde» na data de referência e **Só importar**; se não tiver (ou queres os dados acabados de
vir do Garmin), **Sincronizar agora** com «Voltar a descarregar».

### Backups e Sincronização (botão na barra do topo)

Tudo o que a Perennia guarda — **mesmo tudo** — sai num só ficheiro `.zip`,
e volta a entrar com um clique. Abre-se no botão **Backups e Sincronização** da barra do
topo (ao lado de Dispositivos e Definições), em qualquer ecrã fora de uma
sessão. Tem três separadores — **Exportar**, **Repor** e **Sincronização** (esta última é a
secção acima):

**Exportar** — marca **Tudo (exportação completa)** ou só as componentes que
quiseres (Enter ou ←/→ marca e desmarca) e carrega em **Exportar** (ou
Ctrl+S). O ficheiro fica na pasta `backups` dos teus dados, com a data no
nome: `perennia-backup_2026-11-04_16-30-12_completo.zip` (ou `_parcial`).
Copia-o para uma pen ou para a nuvem.

| Componente | O que leva |
|---|---|
| Perfil do atleta | nome, peso, FTP e limiares |
| Definições | unidades, tema, zonas, Geral (os passos seguintes do treino), **Avançado** (as opções afináveis: pausa automática, tolerâncias, tokens do agente, Análise AdHoc…), as **vistas guardadas** da AdHoc Analysis, os **períodos da pressão arterial**, o modo de **aconselhamento** do Treinador e do Assistente de saúde e a **importância dos desafios**, a contagem antes de começar, os bips, limites Não ERG dos aparelhos, a fórmula da Longevidade, preferências… |
| Atalhos de teclado | as teclas que mudaste (volta, pausa, terminar, começar sem contagem e saltar bloco são as mesmas em todos os desportos). Um backup antigo, com um atalho por desporto, **volta já unificado** |
| Ecrã da sessão | disposição do ecrã e métricas de sessão disponíveis em cada desporto |
| Aparelhos | dispositivos emparelhados e calibrações |
| Rotas | os .gpx: pontos, perfil, subidas, ativos/desativados e os **objetivos** de cada .gpx (menu Rotas) |
| Segmentos | os da Perennia e os do Strava (e a biblioteca), nos separadores do menu Rotas |
| Treinos | as listas de treinos de todos os desportos (com definição, objetivos, planos de voltas e as cópias das sessões) |
| Ginásio e exercícios | exercícios, treinos de força e as suas estruturas, **os planos de X semanas que importaste e os planos em curso** (as sessões no calendário vão com o Calendário) |
| Inventário de artigos | bicicletas, sapatilhas, peças, com data e preço de compra |
| Histórico de sessões | todas as sessões, com amostras, voltas, tempos em subidas e segmentos, jogos, importadas (Garmin, TrainingPeaks, com a TSS) — e os `.fit` |
| Análises e feedback | o feedback e a análise de cada sessão, picos e curvas de potência |
| Desafios | desafios e tentativas, os **Iron Challenges** (as etapas) e os eventos dos **Perennia Games** (os desafios), com o estado (em configuração / Pronto) |
| Testes de aptidão | testes, resultados, testes de FTP |
| Saúde | valores diários (HRV4Training incluído), métricas, análises clínicas com os comentários do médico, **as medições da pressão arterial**, **os separadores que criaste, com as notas** e **as séries do dia do Garmin** (fases do sono, stress, FC, HRV) |
| Calendário | treinos planeados, notas do dia e **os eventos do Treinador** (com as respostas) |
| Ficheiros | o que está em `data/in` (treinos, planos, rotas, .csv… a importar) e o que exportaste para `data/out` (treinos, planos, .csv, relatórios); os backups, o Power BI e o GarminDB não entram |
| Ligações externas (credenciais) | Strava (chaves e sessão) e GarminDB (pastas) — **só se pedires** |

As credenciais ficam fora por omissão: quem tiver o ficheiro teria as tuas
chaves do Strava. Liga «Ligações externas» se o backup for só para ti.

**Dentro do .zip, tudo segmentado:** uma pasta por componente
(`01-perfil/`, `06-rotas/`, `11-sessoes/`…), um ficheiro `.jsonl` por tabela
(um registo por linha, em JSON — dá para abrir em qualquer editor), os `.fit`
em `11-sessoes/ficheiros/`, um `manifest.json` com o que lá está (data,
versão, quantos registos de cada tabela) e um `LEIA-ME.txt`.

**Onde ficam.** Como as outras pastas: o que **exportas** vai para **`data/out/backups`** (e as
cópias automáticas antes de repor também); o que queres **repor** põe-se em **`data/in/backups`**.

**Repor** — a lista mostra **só** os backups que estão em `data/in/backups` (para repor um que
fizeste, copia-o de `data/out/backups` para `data/in/backups`). Para **trazer um backup** de outro
sítio (o «upload»): **arrasta o .zip para a janela da Perennia**, em qualquer ecrã, ou põe-no em
`data/in/backups`. Um backup das versões anteriores (com os `.fit` em `rides/`, `rowing/`…) repõe-se
na organização nova (`data/out/sessoes/ciclismo/`, …), com os caminhos corrigidos.
Enter abre a janela da reposição:

- marca as componentes a repor (por omissão, todas as que o ficheiro tem);
- **Como repor**: **Substituir** (os dados dessas componentes passam a ser
  os do backup — o normal para mudar de computador ou voltar atrás) ou
  **Juntar** (acrescenta o que falta e deixa o resto: juntar duas vezes o
  mesmo backup não duplica nada);
- **Repor** → confirma.

O resto é automático: **antes de mexer, a Perennia guarda um backup do que
tens agora** (`perennia-antes-de-repor_….zip`, também na lista), repõe tudo
numa só transação (se algo falhar, nada fica a meio), põe os `.fit` na pasta
de dados e corrige os caminhos, arruma as referências que ficaram sem
destino (uma sessão de uma rota que não veio fica sem rota), e volta ao ecrã
inicial já com as definições repostas (língua, unidades, tema, atalhos). Del
apaga um ficheiro de backup da lista (com confirmação). Durante uma sessão
não se repõe nada.

**Pela linha de comandos** (sem abrir a janela, útil para backups
automáticos):

```bash
python main.py --backup
```

```bash
python main.py --backup /media/pen --componentes rotas,segmentos,sessoes
```

```bash
python main.py --restore perennia-backup_2026-11-04_16-30-12_completo.zip
```

```bash
python main.py --restore backup.zip --modo juntar --componentes treinos
```

`--credenciais` inclui as ligações externas no backup; `--data-dir` escolhe a
pasta de dados, como de costume. Os nomes das componentes são: perfil,
definicoes, atalhos, ecra, aparelhos, rotas, segmentos, treinos, ginasio,
inventario, sessoes, analises, desafios, testes, saude, calendario,
ficheiros, ligacoes.

**Importar pela linha de comandos** (as mesmas importações da
Sincronização, sem abrir a janela):

```bash
python main.py --importar trainingpeaks data/in/trainingpeaks/workouts.csv
```

```bash
python main.py --importar hrv4training data/in/hrv4training/MyMeasurements.csv
```

```bash
python main.py --importar analises data/in/analises/analises.csv
```

```bash
python main.py --importar atividade data/in/atividades/corrida.fit
```

```bash
python main.py --importar csv data/in/csv/perennia_exercicios.csv
```

(`atividade` lê um `.fit` ou `.tcx` e guarda-o no desporto respetivo, como o
Upload manual. `csv` importa um .csv de artigos, exercícios, grupos musculares,
disciplinas ou testes — descobre o conjunto pelo cabeçalho.)

**Modelos e exportações em CSV** (os mesmos da Sincronização → CSV; gravam em
`data/out/csv`, ou na pasta de `--destino`):

```bash
python main.py --csv-modelo exercicios
```

```bash
python main.py --csv-exportar grupos
```

O diário de saúde tem o seu conjunto, `saude` (o `--importar saude` lê o .csv por data):

```bash
python main.py --csv-modelo saude
```

```bash
python main.py --importar saude data/in/csv/perennia_saude.csv
```

Os conjuntos são `artigos`, `exercicios`, `grupos`, `disciplinas`, `testes` e `material`.

**A Análise AdHoc, em .csv** (as fontes `sessions`, `sets`, `daily`, `labs`, `tests`, `bp`; usa o separador
e o decimal das Definições, se não os deres; grava na pasta `exports`, ou em `--destino`):

```bash
python main.py --adhoc-exportar sessions --nome minhas-sessoes --separador ";"
python main.py --adhoc-exportar daily --vista "Peso por mês"
```

**Planos de X semanas** (o ficheiro modelo, importar, exportar; ver «Planos de treino de X
semanas»):

```bash
python main.py --plano-modelo
python main.py --plano-importar o-meu.perennia-plan.json
python main.py --plano-exportar stronglifts_5x5          # em data/out/planos
```

### Rotas (menu do ecrã inicial)

**Tudo o que é rota está aqui** (desde a ronda 47): os .gpx e os segmentos, em separadores —
**Rotas (.gpx)**, **Segmentos**, **Perennia**, **Strava** e **Biblioteca**. Não há distinção de
modalidade: a mesma rota serve o ciclismo e a corrida. Um .gpx entra na lista de três maneiras:
**+ Carregar .gpx** (aqui, de `data/in/gpx`), **Carregar .gpx do computador** na janela da sessão,
ou arrastando o ficheiro para a janela da Perennia.

- **A lista** — todas as rotas (também as desativadas, marcadas) com a subida, quantas vezes foi
  **completada** e o estado dos **objetivos**; à direita, o **perfil de altimetria** da rota
  escolhida (cores pela inclinação), o **traçado no mapa** (início a verde, fim a vermelho), as
  vezes completada e a última, o melhor tempo de cada desporto, os objetivos e os **eventos** onde
  está. **+ Carregar .gpx** e **+ Segmento** em baixo, à direita. F favorita, Del apaga (com
  confirmação; as sessões ficam no histórico).
- **Enter numa rota** abre as **ações**: **▶ Começar no ciclismo**, **▶ Começar na corrida**,
  **Mudar o nome**, **Objetivo** (um por desporto: até à data X e/ou em X tempo), **Associar a um
  evento** (Iron Challenges e Perennia Games, de ciclismo ou de corrida, ainda em configuração, ou
  um novo Iron Challenge com esta rota), **Criar um segmento**, **Converter para modo manual**
  (escolhes ciclismo ou corrida), **Abrir a rota**, **Desativar/Ativar** e **Apagar**.
- **A rota** (Ações → Abrir a rota) — o perfil em cima; por baixo a distância, a subida e
  a descida, as altitudes, as vezes feita, o melhor tempo, as subidas
  detetadas (com a classificação), os **segmentos** (Perennia e Strava, com
  o melhor tempo), as últimas sessões feitas nela (Enter abre a análise) e
  os botões **Começar no ciclismo** · **Começar na corrida**.

### Segmentos (menu Rotas, separadores Segmentos · Perennia · Strava · Biblioteca)

Continuas a ter os segmentos do Strava, e passas a poder **definir os teus**:

1. Carrega a rota no menu **Rotas**.
2. Em **Rotas → Segmentos → + Novo segmento** (ou na ficha da rota): escolhe a rota
   (←/→), o nome, o **km de início** e o **km de fim** — ou, em «Fim por»,
   a **distância a percorrer**. A janela mostra o perfil com o segmento
   marcado, a inclinação média e a subida.
3. Os segmentos de uma rota **entram sozinhos nas sessões** feitas nela
   (ciclismo e corrida): ao passar o km de início começa a contar, no km de
   fim aparece o tempo e a comparação com o teu melhor, e o tempo fica
   guardado.

O menu tem três separadores — **Visão geral**, **Perennia**, **Strava** —
com os segmentos agrupados por rota, o melhor tempo e quantas vezes os
fizeste; à direita, o perfil da rota com o segmento escolhido. Enter abre o
segmento: todos os tempos (o melhor primeiro, com o desporto e a sessão) e,
nos da Perennia, Editar e Apagar.

### Exportar um treino (todos os desportos)

Na ficha de qualquer treino (a que se abre ao escolhê-lo na Lista de
treinos) há, em baixo à direita, **Exportar**. Abre uma janela onde dás o
**nome do ficheiro** e escolhes o **formato**; **OK** grava-o em
**`data/out/treinos`** e a mensagem do topo diz onde ficou;
**Cancelar** (ou Esc) volta à ficha do treino. Um ficheiro que já exista
não é substituído: o novo leva «_2», «_3»…

| Desporto | Formatos |
|---|---|
| Ciclismo | `.zwo` (Zwift, TrainerRoad, MyWhoosh), `.erg` (watts, com a tua FTP), `.mrc` (% da FTP), `.fit` (Garmin/Wahoo), `.json`, `.txt` |
| Remo | `.fit` (treino estruturado), `.json`, `.txt` |
| Corrida, natação, ginásio | `.json` (o treino da Perennia, com blocos e objetivos) e `.txt` (para ler ou imprimir) |

A ficha do treino ocupa agora a largura toda: já não há a secção «Sobre
este treino»; o que lá estava (objetivo, blocos e alvos) tem o espaço todo.
Na **natação** a ficha não tem «Configurar sessão de treino» (só Editar
objetivos, Abrir no construtor e Exportar).

### Treinos do computador (todos os desportos menos o Ginásio)

Na **Sessão de treino** há agora **Do computador**, e nas listas de treinos
**+ Carregar do computador**. Lê `.zwo`, `.fit` (treinos Garmin/Wahoo e os
que a Perennia exporta) e, no ciclismo, `.mrc`/`.erg`, da pasta
`data/in/treinos` (só essa).

Ao escolher um ficheiro, a Perennia pergunta **«Guardar na lista de
treinos?»** — para a lista não ir enchendo com treinos que só se fazem uma
vez:

- **Guardar na lista** — fica na lista de treinos, como os outros;
- **Só para esta sessão** — não aparece na lista.

Se o mesmo treino (nome e passos) já estiver na lista, usa-se esse, sem
duplicar. A natação não tem sessão na Perennia: o treino vai para a lista.

**Cada sessão guarda a sua cópia do treino.** Quando uma sessão começa com
um treino, a Perennia guarda uma cópia (passos, ERG/manual, tolerâncias,
velocidades, objetivos) só para essa sessão. A análise e o feedback usam a
cópia — veem o treino como foi feito, mesmo que o original seja editado ou
apagado — e dizem o estado do treino: **Na lista de treinos**, **Apagado da
lista · a cópia ficou com a sessão** ou **Carregado do computador · não
guardado na lista**. Apagar um treino da lista (Del, com confirmação) já não
apaga os passos: o treino fica marcado como apagado.

### Treinos: voltas e distância

- **Voltas só no modo Livre.** Numa sessão com um treino (carregado da
  lista ou do computador, em qualquer desporto), **cada bloco é uma volta**
  e o **L** não cria voltas (aparece um aviso).
- **Corrida na passadeira (treino manual)**: com a velocidade de cada bloco,
  a **distância é calculada sozinha** (velocidade × tempo) e não se mexe; o
  bloco passa a ser por tempo, e a distância de cada bloco e a do treino
  ajustam-se quando mudas a velocidade. Na sessão, a velocidade de cada
  bloco põe-se sozinha e fica presa (T e +/− avisam).

### FC simulada: SEM HARDWARE - Banda cardíaca

Em **Dispositivos** há **SEM HARDWARE - Banda cardíaca**: uma banda de peito
simulada que manda só a FC. A FC **segue o esforço** da sessão em curso —
a potência no ciclismo e no remo, a velocidade na corrida — com o atraso
de um coração verdadeiro (sobe mais depressa do que desce). Ganha à FC do
trainer simulado. Serve todos os desportos, para testar sem cinta.

### Strava: segmentos das tuas rotas e os teus PR

1. Em <https://www.strava.com/settings/api> cria uma aplicação: nome
   "Perennia", site `http://localhost`, **Authorization Callback Domain:
   `localhost`**.
2. Em **Definições → Strava** escreve o **Client ID** e o **Client Secret**
   (ficam só neste computador) e escolhe **Autorizar no browser**. Aceita na
   página do Strava; a janela diz "Strava ligado" e podes fechá-la.
3. (Ver também a «Ronda 21»: a **biblioteca** de segmentos, por ID ou favoritos, que funciona sem
   internet.) Na janela da sessão (linha **Segmentos do Strava**, Enter) ou na rota
   (**Rotas → a rota → Segmentos do Strava → Atualizar do Strava**): a Perennia procura os segmentos ao longo da rota, fica com os
   que a rota percorre no mesmo sentido, e vai buscar o teu **PR** e o número
   de esforços de cada um.

Durante o passeio, ao entrares num segmento aparece a placa com a distância,
a inclinação e o teu PR, e o quadro da direita compara-te com o PR no mesmo
ponto (como se o PR fosse a ritmo constante) e projeta o tempo final. No fim
vês o tempo e a diferença; o melhor tempo **na Perennia** fica guardado para
a próxima vez.

Limites que vêm do Strava, não da Perennia: a classificação completa (o
top 15) **deixou de existir na API em 2020** — só se vê o teu PR e o KOM; o
Strava aceita ~100 pedidos a cada 15 minutos (uma rota longa usa umas
dezenas); e um passeio no rolo não conta para o Strava. Pelo acordo da API,
**nada do Strava vai para o agente de IA**: os ecrãs do Strava não têm F1/F2
e as linhas do Strava são retiradas de qualquer resumo.

### Remo

O cartão **Remo** do ecrã inicial tem, em Treinar: **Sessão de treino**
(livre — com voltas na tecla L — ou carregar um treino, sempre pela janela
da sessão, onde também se emparelha a máquina), **Challenge**, **Desafios** e
**Testes** (os campos do ecrã estão em Definições → Ecrã da sessão); e os outros separadores (treinos — sete que vêm com a
aplicação —, construtor, histórico, estatísticas). A **FTP do remo** está em
**Definições → Atleta**.

**A máquina.** A Domyos Rowing 500B liga-se por Bluetooth (não tem ANT+), em
**Dispositivos → Procurar Bluetooth**: aparece marcada REMO, pelo nome
(DOMYOS-ROW…) ou pelo serviço, e Enter liga-a ali mesmo; uma máquina FTMS
(como o Concept2 PM5) também é reconhecida. **Dispositivos → Máquina de remo
simulada** serve para experimentares sem a ligar.

**Estatísticas do remo.** Cada recorde (melhor ritmo aos 500 m, melhor ritmo
médio, maior distância, sessão mais longa, potência média e máxima, voga)
diz em que sessão foi feito; Enter abre essa sessão. Na corrida e na
natação é igual. A FC vem da banda
ou do relógio (o Swim 2 por ANT+), ou da própria máquina se não houver outra.

**A sessão** mostra oito quadrados configuráveis (ritmo /500 m, voga,
potência, distância, tempo, FC, resistência, ritmo médio; também potência
média, remadas, zona de FC, kcal, W/kg, metros por remada, volta atual e
projeção aos 2 km). **+ / −** mudam o nível de resistência (1–15), **L**
marca volta, **P** pausa (e pausa sozinha quando paras de remar), **Esc**
termina e grava um `.fit` de remo indoor.

**As voltas, sempre no mesmo sítio.** Como no ciclismo, à direita da
sessão (remo, corrida e natação) há um painel só para as voltas: em cima a
volta em curso (tempo, distância, ritmo, potência ou FC média, voga ou
piscinas), por baixo as voltas já feitas, da mais recente para a mais
antiga. O painel pisca quando marcas uma volta.

**Treinos.** Passos por **tempo** (mínimo 10 s) ou por **distância** (mínimo
50 m), com alvo de **ritmo /500 m**, **potência** (% da FTP do remo, também
mostrada em ritmo) ou **voga**, e o **nível de resistência** que a aplicação
põe sozinha no início de cada passo. "Repetir os 2 últimos passos × N" faz
os blocos de intervalos. Exporta para `.fit` de treino (desporto remo).

**A potência.** A Domyos não mede watts: a Perennia calcula-os do ritmo pela
fórmula da Concept2 (P = 2,80 / (s/m)³), que é a que todos os remos indoor
usam. A **FTP do remo** começa em 80 % da do ciclismo; ajusta-a com ←/→ ou faz
o teste de 2000 m (fica 85 % da potência média).

**Challenge.** Os jogos do ciclismo com a tua FTP do remo (desafio adaptativo
com nível próprio, Zone Hero, Power Ladder, Aquecimento, Cabo de guerra) e a
**Regata**: 500 m, 1, 2 ou 5 km contra bots ao teu nível; o quadro mostra a
que distância estás de cada um.

**No Conditioning** há uma volta de **Remo**: com a máquina ligada, a
distância, o ritmo, a voga e a resistência enchem-se sozinhos; sem ela,
escreves a distância que o visor mostra e o ritmo calcula-se.

O remo conta para a sequência de dias, para a carga (fitness, fadiga e
forma: pela potência ou, sem ela, pela FC), para o tempo em zona e para as
estatísticas gerais.

### O agente de IA (preparado, por ligar)

(O **Treinador** e o **Assistente de saúde** usam o mesmo mecanismo de pedido e de tokens: ver
«Aconselhamento: regras, LLM local ou agente online».)

Em quase todos os ecrãs (não durante as sessões), **F1** pede o **resumo
desta página** e **F2** o **resumo contextualizado**. O primeiro leva o que
está no ecrã (linhas, valores, classificações, dados do gráfico). O segundo
junta um retrato teu: carga e forma, FTP estimada, progressão da força,
médias do diário dos últimos 28 dias (com as notas), análises fora do
intervalo com o comentário do médico, e os testes.

O agente ainda não está ligado: o ecrã mostra **exatamente o que lhe seria
enviado**, para veres a privacidade antes de o ligar. Ficam já estas regras:
só saem as categorias autorizadas; **nada do Strava** (o acordo da API do
Strava proíbe usar esses dados em IA); e o agente sugere, não diagnostica.

**Quantos tokens vai gastar — antes de enviar.** O ecrã do agente mostra, por cima do pedido, uma
**estimativa dos tokens**: o total, o peso de cada parte (instruções, a página, cada categoria do
contexto), o máximo que a resposta pode ter e, se puseres os preços, **o custo** (do pedido e o pior
caso com a resposta no limite). Acima do limite que definires aparece um **aviso** — e podes tirar
categorias do contexto para o pedido encolher. A conta faz-se **no teu computador, sem rede e sem
custo**: caracteres ÷ caracteres por token (3,5 por omissão, que em português e com JSON é uma boa
aproximação). É uma **estimativa** (diz «≈»); o número exato só o fornecedor dá — a Anthropic tem um
pedido gratuito, `count_tokens`, que fica para quando o agente estiver ligado. As opções (caracteres
por token, máximo da resposta, limite do aviso, preços por milhão de tokens e a moeda) estão em
Definições → Avançado → Agente de IA e tokens.

### Se a aplicação fechar a meio de uma sessão

A sessão vai sendo gravada enquanto treinas: no ciclismo as amostras e um
ponto de recuperação a cada 5 segundos (e a cada volta), na força cada série
logo que termina e a FC a cada 5 segundos.

Se a aplicação fechar por um erro, se o computador se desligar ou se faltar
a luz, ao abrir de novo aparece **Sessão interrompida**, com o desporto, a
hora, o tempo e a distância (ou as séries). Escolhes:

- **Retomar a sessão:** volta ao ponto onde estava — mesmo tempo, distância,
  posição na rota, volta, passo do treino e intensidade, médias, zonas e
  traço de potência e FC. Fica em pausa e continua quando voltares a pedalar
  (na força, quando tirares a pausa). Perdem-se no máximo os últimos 5
  segundos.
- **Guardar como está:** termina com o que ficou gravado, escreve o `.fit` e
  conta para as estatísticas.
- **Descartar.**

Duas notas: uma subida que estivesse a meio já não conta para a classificação
dessa subida; e uma fuga retomada continua, mas fica fora da classificação
(como numa pausa). Fechar a janela normalmente continua a terminar e a
gravar a sessão, como até aqui.

### Balanço esquerda/direita

Aparece no ecrã da sessão como **Balanço E/D**, em percentagem de cada perna,
por exemplo `49 / 51`, com média de 3 segundos para não saltar a cada
pedalada. Há também a métrica **Balanço E/D médio** (da sessão), que podes
pôr no ecrã em Definições → Desportos → Disposição do ecrã de sessão. O balanço fica:

- no resumo da sessão, e em cada subida (ao lado da potência, do pulso e da
  cadência);
- em cada volta e em cada subida, na base de dados;
- no `.fit`, segundo a norma (segundo a segundo, por volta e na sessão), para
  o Garmin Connect, o Strava ou o Golden Cheetah o lerem;
- nas Estatísticas, com o gráfico da evolução sessão a sessão.

**Precisa de um medidor que o meça.** Só os medidores de dois lados (pedais
Assioma Duo, Favero, Garmin Rally, ou pedaleiros de duplo lado) medem cada
perna. Os de um só lado (Stages, 4iiii só esquerdo, Assioma Uno) estimam o
total a partir de uma perna e não dão balanço. A maioria dos rolos não o
mede: o protocolo de controlo do rolo (FTMS) nem tem esse campo. A
aplicação lê o balanço pelo perfil de potência, tanto por Bluetooth como por
ANT+. Liga o medidor de potência em Dispositivos, além do rolo: o medidor
tem prioridade para potência, cadência e balanço, e o rolo continua a fazer
a resistência. Sem medidor de dois lados, a métrica mostra `—`.

### Eficácia do binário e suavidade da pedalada

Com pedais de duplo lado por ANT+ (Assioma Duo, Favero, Garmin Rally) a
aplicação mostra mais duas métricas, por perna:

- **Eficácia binário E/D**, por exemplo `78 / 80 %`: quanto da força
  aplicada empurra o pedal para a frente. O resto vai contra a pedalada da
  outra perna.
- **Suavidade E/D**, por exemplo `22 / 24 %`: quão regular é a força ao
  longo da volta. Alguns medidores só dão um valor combinado, e aparece
  esse.

Ficam no ecrã por omissão, com as médias da sessão disponíveis em
Definições → Desportos → Disposição do ecrã de sessão. Também ficam no resumo, em cada volta, na
base de dados e no `.fit`, nos campos próprios da norma, que o Garmin
Connect e o Golden Cheetah mostram. Só chegam por **ANT+**: o perfil de
potência do Bluetooth não os transporta.

### O ficheiro .fit: nome e "Virtual"

Cada sessão grava `perennia_<data>_<ficheiro .gpx>.fit`, por exemplo
`perennia_2026-10-26_serra-da-estrela.fit`. Os espaços passam a `-` e saem
os caracteres que o Windows não aceita em nomes de ficheiro. Uma segunda
sessão no mesmo dia e na mesma rota fica com `_2`, depois `_3`, e assim por
diante. Sem rota, o nome usa o treino, `fuga`, `teste-ftp` ou `livre`.

O nome vai também para o resumo da sessão; no `.fit`, o nome do perfil desportivo leva
as **etiquetas** da sessão (ver «Etiquetas e tipo de sessão»). A atividade vai marcada
como **virtual** (subtipo "virtual activity", o mesmo de uma sessão do Zwift ou do
MyWhoosh) **quando segue uma rota .gpx** (ciclismo e corrida); sem rota é «indoor»
(rolo, passadeira, máquina de remo). O Strava mostra a virtual como *Virtual Ride* e o
Garmin Connect como ciclismo virtual.

Nota: o Strava e o Garmin Connect dão às atividades um título deles
("Treino da manhã"…) e não leem o título de dentro do `.fit`. O nome do
ficheiro e o perfil levam o teu nome; o título no site, se o quiseres
igual, muda-se lá.

### Classificações sempre à vista

Em todos os menus há um painel à direita com a classificação do que está
selecionado: os teus recordes no menu inicial, a classificação de cada rota
na biblioteca, a de cada subida no detalhe da rota, a de cada treino, os
melhores FTP, os desafios e as fugas. Durante a sessão o painel fica no canto
direito e mostra-te a ti ("Tu") na posição em que ficarias se acabasses agora
ao ritmo atual. Mostra a subida enquanto estás numa, senão a fuga, o treino,
o teste de FTP, a rota, ou o progresso dos desafios se pedalares sem rota.

### Desafios com objetivo à tua escolha

Todos os desportos têm Desafios (separador Treinar). **Desafios → Novo
desafio**:

1. **Tipo**: Enter alterna entre os que fazem sentido no desporto —
   distância, subida (ciclismo), tempo de treino ou número de sessões.
2. **Objetivo**: escreve o número com o teclado. Aceita decimais com ponto
   ou vírgula: `5000.34`, `5000,34` ou `5,000.34` dão todos 5000,34. A linha
   mostra logo como o número foi lido.
3. **Unidade**: km ou m (mi ou ft em imperial), para os dois tipos. Assim
   "subir 23,5 km" escreve-se `23.5` em km.
4. **Nome**: opcional. Se o deixares vazio, fica "Pedalar 5000.34 km" ou
   "Subir 23.5 km".
5. **Data limite** (opcional): ←/→ mudam um dia, Shift+←/→ uma semana, Del
   tira-a. Com data limite, o desafio mostra quanto tempo falta («faltam 12
   dias e 4 h», «termina hoje · faltam 3 h 20 min», «terminou a 31/10/2026»),
   e o que se fizer depois dessa data já não conta.
6. **Criar desafio** (o botão em baixo, à direita).

No ciclismo o progresso soma-se durante a sessão; nos outros desportos
conta-se a partir do histórico (as sessões concluídas desde que o desafio
começou e até à data limite).

### Fuga

**Challenge → Fuga** no menu do ciclismo: o pelotão parte 150 m atrás de ti e acelera a cada
minuto. Tens de pedalar para não ser apanhado.

- **Níveis**: Fácil começa a 50 % da tua FTP e sobe 3 % por minuto; Normal
  60 % e +4 %; Difícil 70 % e +5 %. Na lista vês em que minuto o pelotão
  chega à tua FTP.
- O pelotão tem o teu peso e a tua aerodinâmica e anda na mesma estrada, por
  isso só a potência decide. Com a mesma potência que ele, a vantagem não
  muda. Escolhe uma rota ou "Sem rota" (plano).
- No ecrã vês a vantagem em metros e segundos, uma barra que muda de cor ao
  aproximarem-se, a potência atual do pelotão e quanto falta para acelerar.
  Há avisos aos 100, 50 e 20 m.
- Quando te apanham, o tempo fica gravado e a sessão continua até carregares
  em parar. Se parares antes, conta o tempo até aí.
- Na fuga não há pausa automática, porque parar de pedalar é deixar o
  pelotão chegar. Uma pausa manual tira essa tentativa da classificação.
- A classificação é por nível e por rota: a subir, a vantagem fecha mais
  devagar, por isso tempos de estradas diferentes não se comparam.

### Segurança e segredos

- **A palavra-passe do Garmin é escrita a cada sincronização e não fica guardada em lado
  nenhum** (desde a ronda 29): nem na base de dados, nem na configuração do GarminDB, nem nas cópias
  `.bak`, nem na linha de comandos, nem numa variável de ambiente, nem na memória depois de acabar.
  Ao sincronizar, a Perennia entrega-a ao GarminDB num ficheiro temporário privado (só o teu
  utilizador o lê, dentro de `data/garmin/config`) que escreve por cima e apaga no fim, mesmo que a
  sincronização falhe. Uma palavra-passe que esteja escrita na configuração (à mão, ou de uma versão
  antiga) é **retirada do ficheiro e da cópia `.bak`** antes de correr, e não é usada. O GarminDB
  guarda, ele próprio, o *token* da sessão (`data/garmin/config/garmin_tokens.json`) — não a
  palavra-passe — e os backups da Perennia nunca o levam.
- **Strava:** o *Client ID* e o *Client Secret* podem vir das variáveis de ambiente
  **`PERENNIA_STRAVA_CLIENT_ID`** e **`PERENNIA_STRAVA_CLIENT_SECRET`** (nesse caso o segredo nem
  chega à base de dados). A autorização usa um `state` aleatório (o retorno local só aceita o pedido
  que a Perennia fez, e só em `127.0.0.1`).
- **Ficheiros de fora** (`.gpx`, `.zwo`, `.tcx`) são lidos sem DTD nem entidades (recusam-se os que
  as tragam) e com limite de tamanho. Um **backup** não pode escrever fora da pasta de dados (`..`,
  caminhos absolutos e letras de unidade são recusados).
- **A base de dados** fica com permissões só do dono (0600, em Linux/macOS). Os backups só levam as
  *Ligações externas* (Strava) se o pedires.
- **`.gitignore`:** a pasta **`data/`** inteira (os teus dados: base, sessões, backups, GarminDB),
  `.claude/`, `.env*`, `*.db`, os `.fit`, `GarminConnectConfig.json*`, `garmin_tokens.json`, chaves e
  certificados nunca vão para o git. Os modelos que a Perennia copia para `data/in` vêm de
  `modelos/` (esses sim, no git).
- Lembra-te: **nunca coles chaves ou palavras-passe numa conversa** com um assistente; põe-nas
  sempre em variáveis de ambiente.

- **Sincronização Wi-Fi (ronda 19):** TLS + PIN de uso único (aleatório, caduca, 3 tentativas)
  ligado à impressão digital do certificado; só rede local; nunca envia credenciais; o PIN vem de
  `PERENNIA_SYNC_PIN` ou é pedido — **nunca como argumento** (ficaria no histórico da shell);
  a chave privada do certificado (`<dados>/sync/key.pem`) só o teu utilizador a lê (0600). O destino
  abre uma porta enquanto espera: fecha sozinho ao fim de 5 minutos. Se a tua rede não for de
  confiança, não uses a sincronização nela.
- **Planos CSV e regras do histórico:** são dados (nunca código), com limite de tamanho, validados
  campo a campo; as expressões regulares das regras são verificadas antes de usar.

- **Importar um plano de X semanas:** só JSON (dados, nunca código), com limite de tamanho, e
  validado campo a campo antes de entrar; o material e a modalidade que o ficheiro não conheça
  são ignorados; os nomes que traz só entram na base por consultas com parâmetros.
- **Treinador e Assistente de saúde:** a chave de um agente online vem **só** de uma variável de
  ambiente (`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `PERENNIA_AI_API_KEY`);
  nenhuma chamada a LLM está ativa nesta versão; o pedido que seria enviado vê-se inteiro antes.
- **Repor um backup** recusa um ficheiro que, descomprimido, passe do máximo (4 GB por omissão;
  Definições → Avançado → Dados e backups): um .zip pequeno pode ser feito para encher o disco.

Limites conhecidos: os *tokens* de acesso do Strava ficam **em texto** na base local (protegida pelas
permissões do ficheiro; o Windows ignora o 0600 e vale a pasta do teu utilizador); as ações do
workflow do GitHub estão por etiqueta de versão e não por hash; e o `criar_atalho_windows.bat` usa
`-ExecutionPolicy Bypass` só para o script do atalho.

---

## 5. Bluetooth: o que cada sistema precisa

**Windows 10/11** — funciona sem mais nada. Se o trainer já estiver
emparelhado nas Definições do Windows, desemparelha-o: o FTMS funciona
melhor com o dispositivo livre, e dois programas não podem usar o mesmo
trainer ao mesmo tempo (fecha o Zwift, o MyWhoosh, a app do fabricante).

**Linux** — precisas do BlueZ, que já vem instalado na maioria das
distribuições (`bluetoothctl --version` confirma). Se a procura não
encontrar nada:

```bash
sudo systemctl start bluetooth
sudo usermod -aG bluetooth $USER     # e volta a iniciar sessão
```

**macOS** — na primeira procura, o sistema pede autorização de Bluetooth.
Aceita. Se recusaste por engano: Definições do Sistema → Privacidade e
Segurança → Bluetooth.

> **Acorda o trainer antes de procurar.** A maior parte só anuncia o serviço
> FTMS depois de dar duas ou três pedaladas. Se não aparecer na lista, pedala
> um pouco e procura outra vez.

---

## 6. ANT+ (antena USB)

Usa ANT+ para os pedais de potência (Assioma, Favero, Garmin Rally…), para
um rolo FE-C ou para a cinta de cardio. Podes misturar: por exemplo, rolo
por Bluetooth e Assioma por ANT+.

### Instalar (uma vez)

Com o ambiente virtual ativo:

```powershell
pip install -r requirements.txt
```

Isto instala o `pyusb` e, no Windows e no macOS, o `libusb-package`, que
traz a libusb de que o `pyusb` precisa. No Linux e no Raspberry Pi
instala-a pelo sistema: `sudo apt install libusb-1.0-0`.

**Windows: o driver da antena.** A antena vem com o driver da Garmin, que o
`pyusb` não consegue usar. Tens de o trocar por WinUSB com o
[Zadig](https://zadig.akeo.ie/):

1. Liga a antena e fecha o Zwift, o Garmin Express e qualquer outra
   aplicação que a use.
2. Abre o Zadig → menu *Options* → *List All Devices*.
3. Escolhe a antena na lista ("ANT USB-m Stick", "ANT USBStick2" ou
   parecido; o USB ID começa por `0FCF`).
4. Do lado direito escolhe **WinUSB** e carrega em *Replace Driver*.

Depois disto, outras aplicações que usem o driver da Garmin podem deixar de
ver a antena. Para voltar atrás: Gestor de Dispositivos → a antena → Driver →
Reverter (ou desinstalar o dispositivo e voltar a ligá-lo).

**Linux / Raspberry Pi: permissão.** Cria `/etc/udev/rules.d/99-ant.rules`
com

```
SUBSYSTEM=="usb", ATTRS{idVendor}=="0fcf", MODE="0666"
```

e corre `sudo udevadm control --reload-rules && sudo udevadm trigger`.
Desliga e volta a ligar a antena.

### Emparelhar

1. Pedala umas voltas para acordar os pedais (a Assioma adormece parada).
2. **Dispositivos → Procurar ANT+**. Demora até 12 segundos.
3. Aparecem os dispositivos com o número ANT+, por exemplo
   "ANT+ Potência #4321". Escolhe-os para ligar.

Se tiveres um rolo FE-C e pedais ao mesmo tempo, a aplicação trata disso:
o rolo também emite como medidor de potência, por isso a procura exclui-o e
volta a procurar até encontrar os pedais. A potência do rolo não aparece na
lista, porque já vem pelo FE-C.

Os pedais ficam com prioridade sobre o rolo na potência, na cadência e no
balanço; o rolo continua a fazer a resistência. Se os pedais deixarem de
emitir (bateria, adormeceram), a potência passa para o rolo ao fim de 5
segundos, e volta aos pedais quando eles voltarem.

Se a antena não for encontrada, a linha de estado do ecrã diz porquê (falta
de biblioteca, driver ou permissão).

### Se aparece «[Errno 13] Access denied» (Windows)

No Windows, com o WinUSB, **só um programa de cada vez** pode ter a antena aberta. «Access
denied» quer dizer que **outro programa já a tem** — não é o driver (com o driver errado o erro é
«not supported», e aí sim, Zadig). Quem costuma ser:

- **outra Perennia aberta** — também escondida: o `Perennia.bat` abre com o `pythonw.exe`, sem
  janela de consola. Para testar com `python main.py --testar-hr-ant 10`, fecha antes a aplicação;
- o Zwift, o Garmin Express (fica no tabuleiro do relógio), o TrainerRoad, o MyWhoosh…

Para ver e fechar o que sobrou da Perennia, no PowerShell:

```powershell
Get-Process python, pythonw -ErrorAction SilentlyContinue | Format-Table Id, ProcessName, StartTime, Path
Stop-Process -Name pythonw -Force
```

Se ainda assim não abrir, **desliga e volta a ligar a antena** (o Windows esquece quem a tinha).
A própria Perennia, desde esta correção, **liberta a antena** sempre que a fecha (antes, voltar a
«Procurar ANT+» depois da ligação automática podia dar este erro no Windows), e a mensagem do ecrã
**Dispositivos** e do `--testar-hr-ant` diz qual é o caso, com o erro original entre `[ ]`.

### Se a FC (cinta ou relógio) não aparece por ANT+

Testa **só a FC**, fora da aplicação — abre um único canal (sem procurar rolo nem potência ao mesmo
tempo, que se atropelam) e escreve o que chega, ao segundo:

```bash
python main.py --testar-hr-ant 30
```

Com o relógio ou a cinta já a transmitir (no Garmin Swim 2: UP no widget da FC → **Transmitir FC**,
ou «durante a atividade» e inicias uma atividade) e a 1–2 m da antena. Diz-te se **a antena abre**,
se **o aparelho é encontrado** (`ANT+ Cardio #nnnn`), quantos **pacotes por segundo** chegam (o
normal são ~4) e a **FC**. Leitura: *nada chega* → o aparelho não transmite ou está longe; *FC 0* →
o sensor ainda não mediu; *poucos pacotes por segundo* → interferência (afasta a antena do PC com uma
extensão USB, evita as portas USB 3 ao lado, aproxima o relógio). Eventos como «colisão com outro
canal» aparecem quando há várias procuras em simultâneo — é normal durante **Procurar ANT+**.

No ecrã **Dispositivos**, cada aparelho ligado mostra **ao vivo** o que está a mandar
(`ANT+ · 59 bpm`, ou `ANT+ · sem dados` se ligou mas calou-se), e o subtítulo atualiza-se ao segundo.
Assim vês logo se uma cinta ou um relógio ligado está mesmo a dar dados.

Se o **computador fica pesado ao procurar** (ventoinhas, CPU ou memória a subir): abre o
Gestor de Tarefas → **Detalhes** e vê se é o `python.exe` e quanto gasta de CPU e de memória; depois
experimenta **só Procurar ANT+** e **só Procurar Bluetooth** (e com a antena desligada) para ver
qual dos dois é. A leitura da antena desiste sozinha (≈ 10 s) se a antena deixar de responder, em
vez de ficar a tentar sem parar, e diz-te «a antena deixou de responder».

### ANT+ primeiro, Bluetooth de reserva

Basta emparelhar cada aparelho **uma vez**, por ANT+ e/ou por Bluetooth. A
partir daí a aplicação lembra-se dele e, **ao abrir, liga tudo sozinha**:

1. Procura por **ANT+** os aparelhos que conhece.
2. O que não aparecer por ANT+ procura-se por **Bluetooth**.
3. Os pedais e a cinta que também conheça por Bluetooth ficam ligados nos
   dois, **como reserva**. O ANT+ manda sempre; se o sinal ANT+ cair a meio
   da sessão, a potência e o balanço continuam a chegar por Bluetooth e
   voltam ao ANT+ quando ele regressar, sem fazeres nada.
4. O **rolo** liga-se só por um caminho (o ANT+, se responder), porque dois
   canais a mandar resistência ao mesmo rolo dariam ordens contraditórias.

Só se ligam aparelhos que já emparelhaste. Os pedais de quem treina ao lado
não entram.

Para voltar a ligar a meio (por exemplo se ligaste os pedais depois de
abrir a aplicação): **Dispositivos → Ligar os meus dispositivos**. Em
**Definições** escolhes a ordem (*ANT+ primeiro*, que é o normal,
*Bluetooth primeiro*, *Só ANT+*, *Só Bluetooth*) e se liga sozinho ao abrir.

Para a Assioma ficar como reserva, emparelha-a uma vez por Bluetooth também.
A Assioma Duo deixa ANT+ e uma ligação Bluetooth em simultâneo.

---

## 7. Partilhar com colegas

### Dar a Perennia a um amigo (com o `perennia_setup`)

A forma mais simples: dás-lhe **a pasta do projeto** e ele corre um script.

1. **Tu**: dá-lhe o projeto **sem os teus dados** — ou o repositório do GitHub (a pasta `data/`
   nunca vai para o git), ou um `.zip` da pasta do projeto **sem** a pasta `data/` (e sem `.venv`,
   que é do teu computador). Atenção: a pasta `data/` tem a tua base de dados, as tuas sessões e
   a configuração do teu GarminDB — não a envies.
2. **O amigo** instala o **Python 3.11+** (no Windows, com a opção «Add python.exe to PATH»).
3. **O amigo**, na pasta do projeto, corre **`perennia_setup.bat`** (Windows, duplo clique) ou
   **`./perennia_setup.sh`** (macOS, Linux). O script cria o `.venv`, instala tudo, cria a pasta
   `data/` com a **base de dados já com o conteúdo de base** (os treinos que vêm com a aplicação,
   os exercícios e as modalidades do ginásio, os testes, as métricas da Saúde, os glossários) e os
   **ficheiros modelo** em `data/in` (um `.gpx`, um treino `.zwo`, o plano modelo, um `LEIA-ME` em
   cada pasta), e faz o autoteste.
4. **GarminDB (opcional)**: o script pergunta. Se ele responder «s», instala o GarminDB, pede o
   **e-mail da conta Garmin dele** e faz o **primeiro login** — escreve a palavra-passe (não fica
   guardada) e, se a conta tiver verificação em dois passos, o código MFA. Daí para a frente, na
   Perennia, cada **Sincronizar agora** pede a palavra-passe outra vez. Cada pessoa usa a sua
   conta: nada da tua viaja.
5. **Atalho (opcional)**: o script pergunta se cria o atalho «Perennia» no Ambiente de trabalho.
6. No fim mostra o resumo (onde ficaram os dados, como abrir). Para abrir: o atalho,
   `Perennia.bat` ou `./perennia.sh`.

O script pode correr-se **outra vez** (para configurar o GarminDB mais tarde, ou depois de um
`git pull`): o que já existe fica como está. Para o amigo **atualizar** a Perennia: `git pull`
(ou substituir os ficheiros do projeto **mantendo a pasta `data/`**) e voltar a correr o
`perennia_setup`.

### Sem Python (a versão empacotada)

Os teus colegas não precisam de Python, venv nem PyCharm. Tu crias uma vez a
versão empacotada, com o Python e as bibliotecas lá dentro, e envias-lhes um
`.zip`. A pasta `data/` nasce ao lado do executável na primeira vez que o abrem.

### No teu PC Windows

1. Faz **duplo clique em `build_windows.bat`**, na pasta do projeto.
   Demora alguns minutos da primeira vez. O script cria um ambiente só para
   o build, que não mexe no teu venv do PyCharm, corre o autoteste e
   empacota.
2. Experimenta `dist\Perennia\Perennia.exe`.
3. Envia `dist\Perennia-windows.zip` (por exemplo pelo OneDrive, Google
   Drive ou WeTransfer; costuma ter 40 a 70 MB).

Os colegas descompactam e abrem `Perennia.exe`. Dentro do zip vai um
`LEIA-ME.txt` com o essencial: abrir pela primeira vez, onde ficam os dados
e o driver da antena ANT+.

**O aviso do Windows.** Da primeira vez aparece "O Windows protegeu o PC",
porque a aplicação não tem assinatura digital, que custa dinheiro todos os
anos. Carrega em *Mais informações* → *Executar mesmo assim*. Só acontece
uma vez.

**Atualizar.** Quando houver versão nova, voltas a correr o
`build_windows.bat` e envias o zip novo. Os colegas substituem a aplicação mas
**guardam a pasta `data/`** (os dados deles estão lá, ao lado do `.exe`): copiam-na
para a pasta nova (ou fazem um backup antes e repõem-no).

**O que refazer depois de um `git pull`** (a ronda 15 renomeou o pacote `velo/` para `perennia/`; as rondas 16 a 19 só juntam ficheiros novos dentro de `perennia/`, por isso a tabela é a mesma; a ronda 19 acrescenta `cryptography` ao `requirements.txt`, ver abaixo):

| Como abres a Perennia | O que fazer |
|---|---|
| `Perennia.bat` / `./perennia.sh` / `python main.py` | **nada**: já abrem o código novo |
| um atalho que criaste com o `criar_atalho_windows.bat` (versão do projeto) | **nada**; se o atalho já não abrir, apaga-o e volta a correr `criar_atalho_windows.bat` |
| a app construída (`dist\Perennia\Perennia.exe`) | **refazer**: apaga a pasta `build` e `dist` e corre `build_windows.bat` outra vez (o `packaging/perennia.spec` já aponta para `perennia`); depois `criar_atalho_windows.bat` para o atalho apontar para o novo `.exe` |
| Mac / Linux | `./build.sh` |

Os dados **ficam**: a pasta e a base são migradas sozinhas na primeira abertura (ver o topo deste
guia). **Ronda 19:** corre `python -m pip install -r requirements.txt` uma vez (entra a biblioteca
`cryptography`, que cria o certificado da sincronização Wi-Fi; sem ela a Perennia usa o programa
`openssl`, se existir). Quem usa a app construída tem de a **refazer** (`build.sh` /
`build_windows.bat`) para levar o módulo novo, e depois `criar_atalho_windows.bat`. **Ronda 20:** sem pacotes novos; quem usa a app construída
refaz do mesmo modo para levar os módulos novos (`health_catalog`, `day_feedback`); a versão do
projeto (`Perennia.bat`, `./perennia.sh`, `python main.py`) já abre o código novo. **Ronda 21:** sem pacotes novos; quem usa a app
construída refaz do mesmo modo (módulo novo `strava_library`). **Autoriza o Strava outra vez uma
vez** (Definições → Strava → «Autorizar no browser») para a Perennia ter a permissão `read_all`. **Ronda 22:** sem pacotes novos; quem usa a app
construída refaz do mesmo modo (módulo novo `segment_pace` e o ecrã `pace_screens`), e depois
`criar_atalho_windows.bat`; a versão do projeto já abre o código novo e o atalho continua a servir. **Ronda 23:** sem pacotes novos nem módulos novos; quem usa a app
construída refaz do mesmo modo (`build.sh` / `build_windows.bat`) para levar o código alterado, e depois
`criar_atalho_windows.bat`; a versão do projeto já abre o código novo e o atalho continua a servir.

### Mac, Linux, Raspberry Pi

O empacotamento é sempre feito no sistema de destino: um `.exe` só se faz
no Windows, uma app de Mac só num Mac, e uma versão de Raspberry Pi só num
Raspberry Pi. Nesse computador, com Python instalado, corre `./build.sh`.
Sai `dist/Perennia-mac.zip` ou `dist/Perennia-linux-<arquitetura>.tar.gz`.
No Mac, a primeira abertura faz-se com botão direito → *Abrir*.

### Alternativa: o GitHub faz tudo

Se puseres o projeto num repositório do GitHub (pode ser privado), o ficheiro
`.github/workflows/build.yml` já está pronto. Em *Actions* → *Build* → *Run
workflow*, o GitHub gera as versões de Windows, macOS e Linux nas máquinas
dele, sem precisares de ter um Mac. Os ficheiros aparecem em *Artifacts*, no
fundo da página da execução. Se criares uma etiqueta `v1.0.1`, ficam também
publicados numa *Release*, com um link para os colegas descarregarem.

### Se a versão empacotada fechar com um erro

Não há janela de consola. O erro fica em `perennia-erro.log`, na pasta dos
dados, e o Windows mostra uma caixa a dizer onde. É esse ficheiro que te
devem enviar.

---

## 8. Onde ficam os teus dados, e como os mudas de computador

**Tudo numa só pasta: `data/`, dentro da pasta do projeto** (ao lado do `main.py`; na versão
empacotada, ao lado do executável). Nada fica espalhado pelo computador:

```
data/
  perennia.db                a base de dados (o estado da aplicação)
  in/                        o que a Perennia LÊ — põe aqui os ficheiros a importar
    gpx/                     rotas (.gpx)
    treinos/                 treinos (.zwo .erg .mrc .fit; ginásio: .csv .json .txt)
    planos/                  planos de treino (.perennia-plan.csv / .json)
    csv/                     conjuntos .csv (artigos, exercícios, saúde, glossário…)
    atividades/              upload manual de uma atividade (.fit .tcx)
    analises/                análises clínicas (.xlsx .csv)
    hrv4training/            o export da app HRV4Training (.csv)
    trainingpeaks/           o .csv de atividades do TrainingPeaks
    historico/               históricos de atividades (e regras-historico.json)
    backups/                 backups a repor (.zip)
  out/                       o que a Perennia GRAVA
    sessoes/ciclismo/ …      o .fit de cada sessão: ciclismo, remo, corrida, natacao, ginasio
    treinos/                 treinos exportados
    planos/                  planos exportados e o ficheiro modelo
    csv/                     modelos e exportações em .csv
    powerbi/                 o modelo para o Power BI
    backups/                 os backups que fazes (e as cópias antes de repor)
    relatorios/              as exportações da Análise AdHoc
  garmin/
    config/                  a configuração do GarminDB (sem palavra-passe) e o token de sessão
    bases/                   o que o GarminDB descarrega (DBs/garmin.db, …)
```

- **As listas de importação só procuram na pasta `data/in` certa** — nada de Transferências,
  Documentos ou Ambiente de trabalho. **Arrastar um ficheiro para a janela** continua a funcionar
  com um ficheiro de qualquer sítio.
- **As pastas não se configuram** (o separador **Definições → Pastas** só mostra onde fica cada
  coisa). Para usar outra pasta de dados inteira: `python main.py --data-dir /outra/pasta` (ou a
  variável `PERENNIA_DATA_DIR`); lá dentro a organização é a mesma.
- Na primeira vez, a Perennia cria a estrutura e copia para `data/in` os **ficheiros modelo** que
  vêm em `modelos/` (um `LEIA-ME.txt` em cada pasta, um `.gpx`, um treino `.zwo`, o plano modelo).
  Um ficheiro que já lá esteja nunca é substituído.
- **A pasta `data/` nunca vai para o git** (está no `.gitignore`): os teus dados ficam só no teu
  computador.

**Vens de uma versão anterior? Não tens de fazer nada.** As versões anteriores guardavam os dados
na pasta do sistema (Windows `%APPDATA%\Perennia`, macOS `~/Library/Application Support/Perennia`,
Linux `~/.local/share/perennia`) e o GarminDB em `~/.GarminDb` e `~/HealthData`. Na **primeira vez**
que abres esta versão (ou corres o `perennia_setup`), se `data/` ainda não tem base de dados e essa
pasta antiga tem, **tudo é copiado** para `data/`:

| De | Para |
|---|---|
| `perennia.db` | `data/perennia.db` (pela cópia do SQLite, com o que estiver no `-wal`) |
| `rides/`, `rowing/`, `strength/`, `endurance/` | `data/out/sessoes/ciclismo`, `…/remo`, `…/ginasio`, `…/corrida` ou `…/natacao` |
| `exports/`, `backups/` | `data/out/treinos`, `data/out/backups` |
| `workouts/`, `gpx/`, `imports/` | `data/in/treinos`, `data/in/gpx`, e cada ficheiro de `imports/` para a pasta `data/in` do seu tipo |
| os caminhos dos `.fit` gravados na base | passam a apontar para as cópias |
| `~/HealthData` (as bases do GarminDB) | `data/garmin/bases` |
| `~/.GarminDb/GarminConnectConfig.json` | `data/garmin/config` — **sem a palavra-passe** (se lá estivesse escrita, não é copiada), já a apontar para `data/garmin/bases` |
| `~/.GarminDb/garmin_tokens.json` | `data/garmin/config` (o token da sessão, para não pedir o código MFA outra vez) |

**Os originais ficam onde estavam** (nada é apagado): quando confirmares que está tudo em `data/`,
apaga-os tu. Fica uma nota em `data/MIGRADO.txt` com a data e o que foi copiado, e a aplicação
diz-te na primeira vez. As caches (que se refazem sozinhas) não se copiam.

**A base de dados atualiza-se sozinha.** Ao abrir uma versão nova, a
Perennia acrescenta o que faltar (tabelas e colunas novas) sem tocar no que
já lá está — não tens de fazer nada. Antes de atualizar, por cautela, copia
o `perennia.db`. O que a ronda 6 acrescentou:

| Tabela / coluna | Para quê |
|---|---|
| `workouts.status`, `row_workouts.status`, `endurance_workouts.status` | `active` (na lista) · `deleted` (apagado, os passos ficam) · `session` (só de uma sessão) |
| `session_workouts` | a cópia do treino de cada sessão e o original (`workout_id`, vazio quando veio do computador e não ficou na lista) |
| `perennia_segments` | os teus segmentos: rota, nome, km de início e de fim |
| `segment_efforts` | os tempos nos segmentos (Perennia, e Strava na corrida), por sessão e desporto |
| `endurance_sessions.route_id` | a rota de uma corrida (para as vezes feitas e os segmentos) |

A ronda 7 (Backups e reposição) **não muda o esquema**: lê e escreve as
tabelas que já existem.

O que a ronda 8 acrescentou (tudo automático ao abrir):

| Tabela / coluna / definição | Para quê |
|---|---|
| `equipment_items.purchase_date`, `equipment_items.purchase_price` | data e preço de compra de cada artigo |
| `lab_results.doctor_comment` | o comentário do médico a cada análise |
| `synced_activities.tss`, `.if_value`, `.avg_power_w`, `.np_w` | a TSS, o IF e a potência das atividades importadas (TrainingPeaks) |
| definição `pmc_synced` | se as atividades importadas contam para a forma |
| definições `rower_levels`, `treadmill_max_kmh`, `treadmill_max_incline` | os limites Não ERG do remo e da passadeira (os níveis do rolo já existiam) |
| definições `metrics_disabled_<desporto>` | as métricas de sessão desligadas de cada desporto |

Na primeira vez que abres a ronda 8, a carga das corridas (rTSS) e das
natações (sTSS) já gravadas é **recalculada uma vez** com as fórmulas do
TrainingPeaks, e o feedback no fim das sessões passa a estar sempre ligado.

**A ronda 32 NÃO mexe na base de dados** (**não tens de fazer nada** na base): muda só o ambiente
Python — o GarminDB 4 no `.venv` (Python 3.12+). Os teus dados em `data/` e a configuração do
GarminDB em `data/garmin` ficam como estão.

**A ronda 31 NÃO cria tabelas nem colunas e não grava nada novo** (**não tens de fazer nada**): o
painel da ficha do treino calcula-se na hora a partir dos passos do treino. Muda só o texto da ficha
(a TSS e a intensidade passam a ser as da NP do perfil, como no construtor) e o eixo da longevidade de
um bloco exatamente no limite de uma zona.

**A ronda 30 NÃO cria tabelas nem colunas e não grava nada novo** (**não tens de fazer nada**): o
impacto de um treino e a comparação plano/feito calculam-se na hora (`perennia/core/workout_impact.py`)
a partir do que já está na base — os passos do treino (e a cópia que a sessão guardou, em
`session_workouts`), as amostras de potência (`ride_samples`, `row_samples`, e a cache `ride_zone_cache`)
e o perfil. Muda só **a estimativa** de um treino no construtor e no Treinador: o IF e a TSS passam a
ser os da NP do perfil, e os blocos livres de sprint contam como esforço máximo (as sessões já feitas
não mudam).

**A ronda 29 NÃO cria tabelas nem colunas** (**não tens de fazer nada**: na primeira vez, os dados
da pasta antiga são **copiados** para `data/` — ver acima — e a base copiada fica com os caminhos dos
`.fit` corrigidos; os originais ficam). O que muda na base:

| Onde | O quê |
|---|---|
| `rides.fit_path`, `row_sessions.fit_path`, `endurance_sessions.fit_path`, `strength_sessions.fit_path`, … (e `cache_path`) | na cópia, apontam para `data/out/sessoes/<desporto>/…` (as sessões novas já gravam aí) |
| definições `path_exports`, `path_imports`, `path_backups`, `path_workouts`, `path_gpx`, `etl_rules_file`, `adhoc_export_dir` | deixaram de existir (as pastas são fixas); se estiverem na base, são ignoradas |
| definições `garmindb_dir`, `garmindb_config_dir` | deixaram de ser usadas: o GarminDB vive sempre em `data/garmin` |
| a palavra-passe do Garmin | nunca esteve na base e continua a não estar; deixou de haver a variável `PERENNIA_GARMIN_PASSWORD` e a palavra-passe «em memória»: é pedida a cada sincronização |

Os **backups**: exportar grava em `data/out/backups`; repor lista só `data/in/backups`. Um backup
**antigo** repõe-se na mesma — os ficheiros (`rides/…`, `exports/…`) vão para os sítios novos e os
caminhos na base acompanham. A componente «Ficheiros» passou a levar o que está em `data/in` e o que
exportaste para `data/out` (sem os backups, o Power BI e o GarminDB); o GarminDB (`data/garmin`)
nunca entra num backup — volta a descarregar-se.

**A ronda 28 NÃO cria tabelas nem colunas** (**não tens de fazer nada**). Há só duas definições novas
(tabela `settings`, componente «Definições» do backup): `treadmill_speed_step` (o passo da velocidade,
0,1 km/h por omissão) e `treadmill_guide_lead_s` (o aviso antes de cada mudança, 10 s por omissão).

**A ronda 27 cria 1 tabela — sozinha, na primeira vez que é precisa** (**não tens de fazer nada** na
base local; antes de abrires a versão nova podes fazer um backup: *Backups e Sincronização → Exportar
→ Tudo*, ou `python main.py --backup`). Nada é apagado nem alterado:

| Tabela / definição | Para quê |
|---|---|
| `lab_glossary` (`builtin_key`, `category`, `name`, `aliases`, `summary`, `what`, `up`, `down`, `good`, `bad`, `act`, `deleted`) | **só as tuas alterações** ao Glossário das análises: uma linha com `builtin_key` é a edição (ou, com `deleted`=1, a remoção) de um componente de origem; sem `builtin_key` é um componente teu. Os 67 de origem vivem no código. Vai no backup, componente «Glossário» |
| definição `ride_map_on` | se o mapa da rota aparece na sessão de ciclismo (tecla M) |
| definição `screen_layout_cycling` | passa a poder ter os painéis `map` e `segment` (sem eles ficam no sítio de origem) |

O **Power BI** não escreve na base: lê-a e grava ficheiros na pasta `data/out/powerbi` (desde a ronda 29).

**A ronda 19 cria 3 tabelas e 4 colunas — sozinha, na primeira vez que são precisas** (**não tens de
fazer nada** na base local; antes de abrires a versão nova podes fazer um backup). Nada é apagado:

| O quê | Como fica |
|---|---|
| tabela `block_events` | blocos alterados e saltados, com o original e o feito (por sessão, bloco e campo) |
| tabela `exercise_complex_parts` | os exercícios de cada complexo, por ordem, com as repetições por ronda |
| tabela `strength_set_parts` | o que se fez em cada exercício do complexo, por série |
| colunas `strength_sets.logged_reps`, `logged_load_kg`, `edited_at` | o que registaste na hora, quando depois corriges a série (`planned_*` já existia) |
| coluna `exercises.complex` | 1 nos complexos |
| índices `ix_perf_*` | só aceleram leituras (`indexes.py`); criam-se no arranque |
| definições novas (`gym_catalog_workouts`, `complex_seed_version`, `sync_last_host` e as opções novas) | só se criam quando são precisas |
| exercícios e treinos de origem novos | entram uma vez, sem mexer nos teus |
| `synced_activities` / `session_tags` | o histórico importado e normalizado usa as tabelas que já existiam |

Os **backups** levam tudo (`block_events` e `strength_set_parts` em **Histórico de sessões**,
`exercise_complex_parts` em **Ginásio e exercícios**); um backup feito antes da ronda 19 repõe-se
na mesma. A pasta `<dados>/sync/` (certificado e pacotes temporários) **não** entra nos backups.

**A ronda 17 cria 3 tabelas novas — sozinha** (**não tens de fazer nada** na base local; podes
fazer um backup antes). Nenhuma tabela antiga muda de colunas:

| O quê | Como fica |
|---|---|
| tabela `programs` | os planos de X semanas que importaste (o plano inteiro, em JSON) |
| tabela `program_runs` | os planos em curso e terminados (início, dias da semana, cargas, e uma cópia do plano) |
| tabela `program_days` | cada sessão de um plano em curso: a data, o treino e a entrada do calendário |
| `strength_workouts.hidden = 2` | marca os treinos que pertencem a um plano em curso (não aparecem na Lista de treinos; a coluna já existia) |
| `exercises`, `exercise_equipment`, `exercise_modalities` | ganham os exercícios que um plano pede, quando o começas |
| `training_plan` | ganha uma linha por sessão do plano |
| as opções novas de Definições → Avançado | uma definição por opção, só criada quando a mudas |

O **perfil por desporto não guarda nada**: calcula-se na hora a partir das sessões. As tabelas
criam-se com `CREATE TABLE IF NOT EXISTS` em `programs.ensure`. Os backups levam-nas com
**Ginásio e exercícios**.

**A ronda 52 cria 2 tabelas novas — sozinha, ao abrir** (nada a fazer; backups na **Saúde**):

| O quê | Como fica |
|---|---|
| tabela `body_sessions` | as medições corporais (dia, hora, peso, pregas escolhidas, adipómetro, fita, nota, origem) |
| tabela `body_values` | uma linha por prega ou perímetro de cada medição: as leituras (JSON) e o valor que conta |
| definições `body_calipers`, `body_tapes`, `body_metric_seeded`, `athlete_height_cm` | os teus instrumentos, a métrica «Massa gorda» já criada no diário, a altura |

**A ronda 16 cria 4 tabelas novas — sozinha, na primeira vez que são precisas** (**não tens de
fazer nada** na base local; antes de abrires a versão nova podes fazer um backup). Nenhuma tabela
antiga muda de colunas:

| O quê | Como fica |
|---|---|
| tabela `bp_readings` | as medições da pressão arterial (dia, período, hora, máxima, mínima, pulsação, nota, origem) |
| tabela `health_tabs` | os separadores que criares na Saúde |
| tabela `health_tab_notes` | as notas de cada separador |
| tabela `coach_events` | os eventos do Treinador (com as respostas e as sessões que pôs no calendário) |
| `daily_values` (tensão máxima e mínima) | passam a guardar a **média diária** das medições (origem `bp`); os valores que lá tinhas viram uma medição «Sem período» (automático e idempotente) |
| definição `bp_periods` | os teus períodos, se os mudares |
| definições `coach_challenge_priority`, `coach_plans` | a importância de cada desafio e as sessões que o Treinador pôs no calendário |
| as opções novas de Definições → Avançado | uma definição por opção, só criada quando a mudas |

As tabelas criam-se com `CREATE TABLE IF NOT EXISTS` em `bp.ensure`, `health_tabs.ensure` e
`coach.ensure`. Os backups levam-nas: as três primeiras com a **Saúde**, `coach_events` com o
**Calendário**, e as definições com as **Definições**.

**A ronda 15 NÃO cria tabelas nem colunas — e é tudo automático** (**não tens de fazer nada** na
base local; antes de abrires a versão nova podes fazer um backup). O que muda:

| O quê | Como fica |
|---|---|
| a pasta de dados `VeloLocal`/`velolocal` | passa a `Perennia`/`perennia` (renomeada de uma vez, na primeira abertura) |
| `velolocal.db` | passa a `perennia.db` |
| `rides.fit_path` e outros caminhos; `source_format = 'velolocal'` | atualizados (idempotente: correr duas vezes não muda nada) |
| definição `adhoc_state` | a última vista da AdHoc Analysis (JSON) |
| definição `adhoc_views` | as vistas guardadas (lista de nome + vista, JSON) |
| as opções de Definições → Avançado (tabela acima) | uma definição por opção, **só criada quando a mudas**; sem ela, vale o valor por omissão |

Tudo isto são linhas da tabela `settings`: não há `ALTER TABLE`. Os backups levam-nas com as
**Definições** (o conjunto «Definições» foi alargado: as opções do Avançado e as vistas da AdHoc já
vão lá, mesmo as que se chamam `agent_…` ou `strava_…`, que não guardam segredos). A migração do
nome antigo está toda em `perennia/legacy.py` e `Database._migrate`.

**A ronda 14 NÃO cria tabelas nem colunas — e continua a ser tudo automático** (**não tens de fazer
nada** para que fique guardado na base local: o que muda são só **definições**, na tabela `settings`,
e a Perennia arruma-as sozinha ao abrir; antes de abrires a versão nova podes fazer um backup:
*Backups e Sincronização → Exportar → Tudo*, ou `python main.py --backup`). O que muda:

| Onde | O quê |
|---|---|
| definição `keymap` (tabela `settings`) | os atalhos de **volta, pausa, terminar e começar** eram um por desporto (`ride_lap`, `row_lap`, `run_lap`, `ride_pause`, `row_pause`, `run_pause`, `gym_pause`, `ride_finish`, `row_finish`, `run_finish`, `gym_finish`, `run_start`); agora são **um só para todos** (`lap`, `pause`, `finish`, `start_now`) e há ids novos: `skip_block` (saltar bloco), `ride_res_up`/`ride_res_down` e `row_res_up`/`row_res_down` (resistência), `row_fields`, `speed_up`/`speed_down` e `incline_up`/`incline_down` (corrida) e `run_total`. **Ao abrir**, a Perennia reescreve **uma vez** o que já tinhas mudado para os ids novos (fica a primeira tecla que encontra, pela ordem ciclismo, remo, corrida, ginásio) e apaga os ids antigos; se não tinhas mudado nada, nada acontece. Vai no backup, componente «Atalhos de teclado»; um **backup antigo** repõe-se na mesma e fica já unificado |
| definição `gym_auto_end_timed` (opcional) | as séries **por tempo** do ginásio (a prancha de 40 s) terminam sozinhas quando a contagem chega a zero. Não existe na base: vale **ligado**. (Não há opção para isto nas Definições; quem quiser desligar escreve `false` nesta chave.) Vai no backup, componente «Definições» |
| `strength_sets.rpe` | a sessão de ginásio já **não pede o RPE**: nas séries novas a coluna fica vazia; as antigas mantêm o que tinham. A 1RM estimada só conta as repetições em reserva quando há RPE |
| `session_countdown_s`, `sound_rules`, `workout_lookahead` | continuam como estavam; agora podem mudar-se durante uma sessão (Definições → Geral e Configurações sonoras) |

Os **backups** continuam a levar tudo e nenhuma tabela ficou por tratar; **nada** do que aqui está
precisa de um script de migração à mão.

**A ronda 13 acrescenta UMA coluna — e continua a ser tudo automático** (**não tens de fazer nada**
para que fique guardado na base local: ao abrir a versão nova a Perennia acrescenta a coluna sozinha,
sem tocar nos dados que já lá estão; antes de abrires a versão nova podes fazer um backup: *Backups e
Sincronização → Exportar → Tudo*, ou `python main.py --backup`). O que muda:

| Onde | O quê |
|---|---|
| `endurance_samples.incline_pct` (coluna nova, `REAL`) | a **inclinação da passadeira**, ao segundo, nas sessões de corrida (o que escolheste nos cartões Velocidade/Inclinação, ou a do bloco do treino). As sessões antigas ficam com a coluna **vazia** (a análise só mostra a linha «Inclinação (%)» quando há valores). A velocidade já se gravava (`speed_mps`) e continua |
| definição `screen_layout_gym` (tabela `settings`) | a **disposição dos painéis do ecrã do ginásio** (estado, métricas, séries, lista). Sem nada guardado vale a de origem. Vai no backup, na componente «Ecrã da sessão» |
| definições `layout_<desporto>` | deixa de haver o «Número de métricas no ecrã»: o número é o das métricas que escolheres no editor (a lista guardada é a mesma de antes) |

Os **backups** levam a coluna nova (e um backup feito **antes** da ronda 13 repõe-se na mesma: a
inclinação fica por preencher) e nenhuma tabela ficou por tratar.

**A ronda 12 NÃO cria tabelas — e continua a ser tudo automático** (**não tens de fazer nada** para
que fique guardado na base local; antes de abrires a versão nova podes fazer um backup:
*Backups e Sincronização → Exportar → Tudo*, ou `python main.py --backup`). O que muda:

| Onde | O quê |
|---|---|
| definições `sound_rules`, `sound_on`, `sound_end` (tabela `settings`) | as **configurações sonoras**: a lista de regras de bips, os bips ligados/desligados e o bip longo no fim. Sem nada guardado valem as de origem (últimos 5 s, 1 bip/s). Vão no backup, componente «Definições» |
| `strength_sessions.mode` | passa a ter o valor **`freeplan`** nas sessões de **treino livre** do ginásio (a coluna já existia; se faltar, a Perennia acrescenta-a sozinha). É o que marca as sessões que se podem editar depois. As sessões antigas ficam como estavam (`plan`, `free`, `conditioning`) |
| `strength_workouts` / `strength_workout_items` | um treino livre cria um treino **escondido** com os exercícios (1 volta, 0 repetições, sem RPE nem descanso); se escolheres «Guardar como treino da modalidade» fica visível com 3 × 10 e 90 s. Os rascunhos que nunca foram usados limpam-se sozinhos |
| `strength_sets.reps` | nos treinos livres começa em **0** («por marcar») e o que escreves na janela das repetições (ou depois, em *Editar séries*) fica aqui; os totais da sessão (`total_reps`, `volume_kg`) acertam-se quando corriges |
| `training_plan` | já não aceita dias passados (só hoje e dias futuros) |

**A ronda 11 NÃO cria tabelas nem colunas — e continua a ser tudo automático**: **não tens de
fazer nada** (nem correr scripts) para que as alterações fiquem guardadas na base local; ao
abrir a versão nova a Perennia faz sozinha o que precisa. O que muda no que já lá está:

| Onde | O quê |
|---|---|
| definição `longevity_formula` (tabela `settings`) | a **fórmula da Longevidade** que editaste (pesos e doses de referência dos eixos, mistura com os testes, minutos dos hábitos e os **parâmetros próprios**). Vazia = a fórmula de origem. Desde a ronda 50 o índice fica guardado e recalcula-se depois de cada atividade, no fim de cada sincronização ou à mão (ver «Ronda 50»). Vai no backup, na componente «Definições» |
| `strength_workouts.modality`, `strength_sessions.modality`, `exercise_modalities` | a modalidade **Longevidade** deixou de existir: **uma vez** (ao abrir), os treinos e as sessões que lhe pertenciam passam para a **Força**, o treino de origem passa de «Longevidade · força e equilíbrio» para «Força e equilíbrio» e os exercícios que só estavam na Longevidade ficam na Força. Nada se apaga (as tuas sessões e o histórico mantêm-se) |
| `session_tags` / `tag_catalog` | as sessões de **ginásio** passam a ter etiquetas (`sport = 'strength'`: `Perennia`, `Indoor Strength` e as que escolhas) e o `.fit` leva-as; as sessões antigas não têm etiquetas (não se alteram) |
| `daily_values`, `day_notes` | o **.csv da Saúde** escreve aqui, com `source = 'csv'` (para as apagares: `DELETE FROM daily_values WHERE source = 'csv'`) |
| `strength_workouts` | os treinos de ginásio importados **do computador** (.csv, .json, .txt, .fit) entram aqui (e os exercícios que ainda não existiam em `exercises`); os que escolheres «só para esta sessão» ficam escondidos da lista |
| `training_plan` | o botão **Planear** e a janela do dia escrevem aqui (um treino por dia e por desporto, sem duplicar) |

A **Sincronização mudou de sítio** (de Definições para Backups e Sincronização), mas as suas
opções continuam nas mesmas definições (`sync_*`, `garmindb_*`) — **não perdes nada**. *(Desde a
ronda 29, a palavra-passe do Garmin já não fica em lado nenhum — nem na configuração do GarminDB: é
pedida a cada sincronização; ver «Sincronização (GarminDB)».)* Os backups continuam a deixar de fora
as credenciais por omissão. Se quiseres uma rede de segurança antes de abrires
a versão nova: **Backups e Sincronização → Exportar → Tudo**, ou `python main.py --backup`.

**A ronda 10 acrescenta tabelas e colunas — e continua a ser tudo automático**: ao abrir a
versão nova a Perennia cria o que falta (`CREATE TABLE IF NOT EXISTS` e `ALTER TABLE ADD
COLUMN` só quando a coluna não existe), **não tens de fazer nada** nem de correr nenhum
script — as tuas sessões, treinos, rotas e definições ficam como estão. (Se quiseres uma rede
de segurança, faz um backup antes: Backups, ou `python main.py --backup`.)

| Tabela / coluna / definição | Para quê |
|---|---|
| `workout_types` (`sport`, `workout_id`, `wtype`) | o **tipo de treino** de cada treino (o do construtor); vazio = «Automático» |
| `session_tags` (`sport`, `session_id`, `tag`, `kind`) | as **etiquetas** de cada sessão: `workout_type`, `activity` (Free Session, Challenge…, ronda 24), `sport` (Cycling, Running…, Conditioning: um por desporto, ronda 25), `session` (Perennia, Indoor…) ou `custom` |
| `workout_tags` (`sport`, `workout_id`, `tag`) | as **tags de cada treino** (ronda 24); as sessões desse treino herdam-nas |
| `conditioning_parts` (`session_id`, `sport`, …) | as **partes por desporto** de uma sessão de Conditioning (ronda 25): tempo, blocos, distância, FC, carga e o .fit desse desporto |
| `tag_catalog` (`tag`) | as etiquetas livres já usadas (para sugerir ao escreveres) |
| `muscle_groups` (`key`, `name_pt`, `name_en`) e `muscle_subgroups` | os **grupos e subgrupos musculares**; os de origem são criados uma vez (só se a tabela estiver vazia) |
| `exercises.subgroup_id` | o subgrupo muscular de cada exercício (`exercises.category` continua a guardar a chave do grupo) |
| `gym_disciplines` (`key`, `name_pt`, `name_en`, `icon`) | as **disciplinas** que juntas: cada uma é uma modalidade com o seu separador |
| definição `treadmill_incline_step` | o **passo da inclinação** da passadeira (0,1 · 0,5 · 1 %) |

Mais: três modalidades novas (**mobility**, **tendons**, **isometric**) com os seus exercícios
entram na lista (o catálogo de origem é acrescentado, sem mexer nos teus exercícios). O
**índice de longevidade não guarda nada**: calcula-se sempre de novo a partir das sessões, dos
diários e dos testes (por isso corrige-se sozinho se apagares ou editares uma sessão). Os
`.fit` **já gravados** não mudam (as etiquetas só entram nos novos); as sessões antigas não
têm etiquetas, e a análise delas simplesmente não mostra a linha «Etiquetas».

Os **backups** levam as tabelas novas: `workout_types` em «Treinos»; `session_tags` e
`tag_catalog` em «Histórico de sessões»; `muscle_groups`, `muscle_subgroups` e
`gym_disciplines` em «Ginásio e exercícios». A definição `treadmill_incline_step` vai em
«Definições». O que **não** entra num backup por omissão continua a ser só as credenciais.

**A ronda 9 não muda o esquema da base de dados** — não há tabelas nem
colunas novas, **não tens de fazer nada** para que as alterações fiquem
guardadas. O que muda no que já lá está:

| Onde | O quê |
|---|---|
| `synced_activities` | as atividades do **Upload manual** entram aqui com `source = 'upload'` e o id `up:<impressão do ficheiro>` (por isso o mesmo ficheiro não se duplica). Podes apagá-las com SQL: `DELETE FROM synced_activities WHERE source = 'upload'` |
| definições `layout_<desporto>` e `row_fields` | passam a ter o **tamanho que escolheres** (o número de métricas do ecrã), em vez de um tamanho fixo (8 na corrida, 24 no remo, 4 no ginásio); as listas que já tinhas continuam a valer |
| definições `pmc_ctl0`, `pmc_atl0` | deixaram de existir nas Definições e de ser usadas (a forma parte de zero); se estiverem na base, são ignoradas |
| definições de **Natação** (`layout_swimming`, `metrics_disabled_swimming`) | deixaram de ter ecrã; ficam na base, sem efeito |

Os **backups** continuam a levar tudo (as listas de métricas vão na componente
«Ecrã da sessão» e os uploads em «Histórico de sessões»).

**Para mudar de computador:** copia a pasta **`data/`** inteira para a pasta do projeto no
computador novo (depois de correres lá o `perennia_setup`, ou antes — o setup não mexe no que já
existe). Ou faz um backup completo (Backups e Sincronização → Exportar → Tudo, ou
`python main.py --backup`): o `.zip` fica em `data/out/backups`; leva-o, põe-no em `data/in/backups`
no computador novo (ou arrasta-o para a janela) e escolhe Substituir. O GarminDB não vai no backup:
no computador novo faz-se o login outra vez (`perennia_setup` ou `python main.py --garmin-login`).

**Para enviar uma sessão para o Strava, o Garmin Connect ou o Intervals.icu:**
abre o sítio no navegador e arrasta para lá o `.fit` de `data/out/sessoes/<desporto>/`. O
caminho exato aparece no ecrã de resumo no fim de cada sessão.

---

## 9. Raspberry Pi

**Ainda por confirmar.** O Raspberry Pi 3 não serve: a placa gráfica só chega
ao OpenGL ES 2.0 e a pyglet 2 precisa de OpenGL 3.3 ou ES 3.1. O Pi 4 e o Pi 5
têm OpenGL ES 3.1, mas o desenho da estrada ainda está escrito para o OpenGL
de computador; falta acrescentar o modo OpenGL ES e testá-lo num Pi. O resto
(sensores, ANT+, Bluetooth, `.fit`) não depende disso.

Quando estiver pronto, num Pi 4 ou 5 com Raspberry Pi OS de 64 bits instala-se
como em Linux, e depois:

```bash
python main.py --fullscreen
```

Nas **Definições**, põe a qualidade do render em **Baixa**. É o preset
desenhado para o Pi: desenha 600 m à frente em vez de 3000 m, com menos
vegetação. Se a imagem ficar a tremer, reduz a resolução da janela
(`--width 1280 --height 720`).

No Pi, confirma que a aceleração gráfica está ligada: `raspi-config` →
*Advanced Options* → *GL Driver* → **GL (Full KMS)**.

---

## 10. Se algo não correr bem

### A base de dados: como lhe aceder

A Perennia guarda tudo numa base **SQLite**: um só ficheiro, `data/perennia.db` (ao lado,
`perennia.db-wal` e `perennia.db-shm`, do modo WAL). Para a abrir:

- **DB Browser for SQLite** (gratuito, sqlitebrowser.org): *Abrir base de dados* →
  `data/perennia.db`. O mais simples para ver e filtrar tabelas.
- **Linha de comandos:** `sqlite3 data/perennia.db` e depois `.tables`, `.schema
  synced_activities`, `SELECT * FROM synced_activities ORDER BY started_at DESC LIMIT 10;`.
- **Python:** `import sqlite3; con = sqlite3.connect("data/perennia.db")`.
- **PyCharm Professional / DataGrip:** *Database → + → Data Source → SQLite* → o ficheiro.
- **Power BI:** já existe a exportação própria (Sincronização/Exportar → Power BI).

Recomendado: **fecha a Perennia antes de alterar** a base (ou trabalha numa cópia). Ler com ela
aberta é seguro. A descrição de cada tabela e coluna está em **[DB.md](DB.md)** (gerado com `python
tools/db_doc.py`; com `python tools/db_doc.py data/perennia.db` também conta as linhas).

### Segurança (revisão da ronda 37, revista na 39, 40, 41, 42, 43, 44, 45, 46, 47, 48 e 49)

Ronda 49: o leitor de .fit continua a ler só dentro do ficheiro (para na primeira mensagem
incompleta, sem ler fora dos limites); os `activity_<número>.json` do GarminDB leem-se como
dados (só o campo `startTimeGMT`, com o formato verificado); só se procuram ficheiros dentro de
`data/garmin/bases`. Nada sai da máquina.

Ronda 48: as bases do GarminDB (`sleep.db`, `hrv.db`, `garmin_monitoring.db`) abrem-se **só
para leitura** (`mode=ro`); os nomes das tabelas e colunas lidas estão fixos no código (nada vem
dos ficheiros para dentro de uma consulta); os valores gravam-se com consultas com parâmetros. As
séries do dia não saem da máquina e guardam-se só os dias da opção. Não há rede nem palavras-passe
no código novo; a palavra-passe do Garmin continua a não ser guardada em lado nenhum.

Ronda 47: o arrastar de ficheiros para a janela só aceita `.gpx` (e os ficheiros de treino de
sempre), lê-os com o mesmo leitor XML limitado da importação (sem entidades externas) e recusa-os
durante uma sessão; o nome da rota continua limpo e limitado a 80 caracteres. Não há rede, nem
comandos externos, nem palavras-passe no código novo. Do ficheiro arrastado guarda-se só o nome
(como na importação), nunca a pasta onde estava. As preparações de sessão com rota fixa ignoram um .gpx arrastado.

Ronda 46: revisto o código novo (os separadores Eventos e GPX, o estado «Pronto», os objetivos
dos .gpx). Tudo se grava com consultas com parâmetros; o nome de um .gpx é limpo e limitado a 80
caracteres; as datas dos objetivos só aceitam AAAA-MM-DD (outra coisa é recusada); as colunas
novas entram com `ALTER TABLE` de nomes fixos no código. O estado «Pronto» é verificado no núcleo
(não só nos ecrãs): um evento Pronto não aceita desafios nem etapas novas, mesmo chamado de outro
sítio. Apagar e trocar o .gpx de um Iron Challenge pedem confirmação. Nenhuma leitura de
ficheiros nova além do seletor de .gpx de sempre (analisador XML seguro), nada de rede,
palavras-passe ou comandos externos novos; `.claude/`, `data/` e `.env*` continuam no
`.gitignore`. Onde podem estar falhas (sem mudança nesta ronda): a base `data/perennia.db` não é
cifrada e os backups `.zip` com credenciais também não — ver «O que deves saber», abaixo.

Ronda 45: revisto o código novo (o ERG Adaptativo, os Iron Challenges, os Perennia Games). O ERG
Adaptativo só manda ao remo o comando de resistência que já existia (nível 1…máximo da máquina,
limitado). As etapas são rotas cortadas de um .gpx que já está na base (os .gpx novos continuam a
ser lidos pelo analisador XML seguro); os nomes e os km escritos à mão são limitados (60 e 400
caracteres; só algarismos e separadores nos km) e tudo se grava com consultas com parâmetros. Os
apagamentos (desafio, evento, desafio de um evento) pedem confirmação, só apagam as rotas das
etapas que eles próprios criaram (nunca o .gpx original) e não tocam nas sessões. Nada de
palavras-passe, rede, ficheiros ou comandos externos novos; `.claude/`, `data/` e `.env*`
continuam no `.gitignore`. Onde podem estar falhas (sem mudança nesta ronda): a base
`data/perennia.db` não é cifrada (tokens do Strava, se os guardares) e os backups `.zip` com
credenciais também não — ver «O que deves saber», abaixo.

Ronda 44: revisto o código novo (o botão Volta, a disposição na Conditioning, as rampas no .fit,
o «Enviar para o aparelho»). A única escrita nova em disco é o .fit na pasta que escreves nas
Definições, e só quando carregas em «Enviar para o aparelho»: a pasta tem de existir (não se cria
nada fora dela) e o nome do ficheiro é limpo (`naming.clean`) e nunca substitui um que já lá
esteja. Nada de palavras-passe, rede ou comandos externos novos; `.claude/`, `data/` e `.env*`
continuam no `.gitignore`.

Ronda 43: revisto o código novo (a suplementação, a Pista e os Crits, as rotas geradas, as notas do
bloco, as velocidades dos blocos). Os nomes novos de suplementos são limpos (espaços) e limitados a
60 caracteres, e gravam-se com consultas com parâmetros; o .csv lê-os como texto. As rotas geradas
são calculadas no código (sem ficheiros nem rede). Nada de palavras-passe, ficheiros ou comandos
externos novos; `.claude/`, `data/` e `.env*` continuam no `.gitignore`.

Ronda 42: revisto o código novo (o popup da Conditioning, os saltos de bloco, os seletores, o nível
do rolo, a contagem). Nada de palavras-passe, ficheiros ou comandos externos novos; as escritas na
base usam parâmetros. `.claude/`, `data/` e `.env*` continuam no `.gitignore`.

Ronda 41: revisto o código novo (duplicar e apagar treinos, a sessão de Conditioning, os atalhos,
a letra). As cópias e os apagamentos usam consultas com parâmetros; os nomes das tabelas vêm de
uma lista fixa no código (nunca do que se escreve). Nada de palavras-passe nem de comandos
externos novos; `.claude/`, `data/` e `.env*` continuam no `.gitignore`.

Ronda 40: revisto o código novo (tempo das séries, complexos, Conditioning). As escritas na base
usam consultas com parâmetros; os valores escritos à mão são limitados (segundos > 0, repetições
0–500). Nada de palavras-passe nem de comandos externos novos.

Ronda 39: revisto o código novo (calendário, apagar treinos, etiquetas, leitura do .fit dos
importados). Os apagamentos usam consultas com parâmetros (`?`), pedem sempre confirmação e não
tocam nas sessões feitas. O .fit de uma importada só se lê se o caminho guardado existir (o
GarminDB escreve-o dentro de `data/garmin`). Nenhuma palavra-passe nova; `.claude/` e `data/`
continuam no `.gitignore`; as variáveis de ambiente continuam as mesmas. Nada a mudar do teu lado.

O que está bem:
- **Palavras-passe:** a do Garmin Connect é pedida a cada sincronização e nunca é guardada. Vai
  para um ficheiro temporário privado (0600) só durante a corrida, apagado no fim, e nunca na
  linha de comandos. Ao abrir, a Perennia apaga restos de uma corrida interrompida. Os relatórios
  .txt tapam qualquer «password».
- **Comandos:** todos os programas externos correm com a lista de argumentos (sem `shell=True`) e
  nenhum leva uma palavra-passe.
- **Segredos por variável de ambiente:** `PERENNIA_STRAVA_CLIENT_ID`,
  `PERENNIA_STRAVA_CLIENT_SECRET`, `ANTHROPIC_API_KEY` (o agente online com o Claude; ou `ant auth login`). **Não há
  palavras-passe nem chaves escritas no código** (verificado).
- **Strava Client Secret:** agora fica **só em memória** se o escreveres nas Definições (antes ia
  para a base de dados). Para o guardar, usa a variável de ambiente; ou liga
  `strava_secret_in_db`, se aceitares o risco.
- **git:** `.claude/`, `.env*`, `data/`, `*.db`, `*.fit`, a configuração do GarminDB e os tokens
  estão no `.gitignore`.
- **Rede:** o retorno do Strava só escuta em 127.0.0.1. O Wi-Fi entre Perennias é cifrado (TLS
  com certificado próprio) e protegido por PIN de uso único, que caduca, com limite de tentativas.
- **Ficheiros:** os .gpx/.tcx são lidos com um analisador XML seguro, e a reposição de backups
  recusa caminhos com `..`.

O que deves saber (riscos que ficam):
1. **Tokens do Strava** (de acesso e de renovação) ficam na base, em `data/perennia.db`, sem
   cifra — é o que permite não autorizar sempre. Quem tiver uma cópia da pasta `data/` pode usar
   a tua conta Strava até revogares em strava.com → Definições → Aplicações. Os backups só os
   levam se escolheres «Ligações externas (credenciais)».
2. **Sessão do Garmin:** o GarminDB guarda os seus tokens de sessão na pasta dele
   (`data/garmin/…`). O mesmo cuidado: não partilhes a pasta `data/`.
3. **Wi-Fi a receber:** enquanto «Receber» está à espera, a porta (`sync_port`) está aberta para a
   rede local. Usa-o só em redes de confiança (em casa) e fecha-o quando acabares.
4. **No Windows** as permissões 0600 não se aplicam; a proteção é a da tua conta de utilizador.
   Se o computador for partilhado, usa contas separadas.
5. **Backups com credenciais** (`.zip`) não são cifrados: guarda-os num sítio só teu.

### Refazer a aplicação (atalho / ícone)

- **Com o `Perennia.bat` / `perennia.sh` ou o atalho que aponta para eles:** não há nada a
  refazer. Fazes `git pull` e a versão nova já é a que abre (o atalho usa o `.venv` do projeto).
- **Se mudaste de Python ou o `.venv` foi recriado:** corre outra vez o `perennia_setup`, que
  refaz o `.venv` e as dependências. O atalho continua a funcionar.
- **Se usas o `Perennia.exe` (build):** volta a fazer o build depois do `git pull`. No Windows,
  `build_windows.bat`; no Linux/macOS, `./build.sh`. Depois corre `criar_atalho_windows.bat`
  outra vez, para o atalho apontar para o novo `.exe`.
- Ícone sem imagem: `python tools/make_app_icon.py` e depois o `criar_atalho_windows.bat`.


**"No module named pyglet"** — o ambiente virtual não está ativado. Corre
outra vez `source .venv/bin/activate` (ou `.\.venv\Scripts\Activate.ps1`).

**A janela abre negra ou fecha logo** — é quase sempre o driver gráfico. O
`--self-test` passa mesmo assim, o que te diz que o problema é só o render.
Em Linux, instala `sudo apt install libgl1 libglib2.0-0`. Em máquinas
virtuais, a aceleração 3D costuma faltar.

**O trainer aparece mas a resistência não muda** — fecha qualquer outra
aplicação que esteja ligada a ele. Só um programa de cada vez pode controlar
um trainer. Confirma também, no ecrã de Dispositivos, que aparece "declive"
e "ERG" na linha do trainer: é o que o próprio trainer declara saber fazer.

**A frequência cardíaca não aparece** — a cinta é um dispositivo separado.
Liga-a também no ecrã de Dispositivos; podes ter os dois ligados ao mesmo
tempo, e a cinta tem prioridade sobre o sensor do trainer.

**Não encontro o meu .gpx** — põe-no em `data/in/gpx` (dentro da pasta do projeto). A lista só
procura aí; arrastar o `.gpx` para a janela funciona de qualquer sítio.

**Não encontro um ficheiro para importar** — cada lista só procura na sua pasta em `data/in`
(Definições → Pastas mostra todas). Arrastar o ficheiro para a janela funciona de qualquer sítio.

---

## 11. Estado honesto do que está feito

**Verificado com testes automáticos nesta versão** (2006 testes a passar).

*Novidades da ronda 42 (6 testes novos em `tests/test_round42.py`):* a ficha da Conditioning com o
título «Ginásio», a edição sem Começar/Apagar, o popup de configurar a sessão, os botões em cima,
Saltar bloco e Saltar bloco completo (passos e exercícios), a barra do tempo, os seletores da
corrida manual e o nível do rolo, e o «Começar já» da contagem (clique e Enter).

*Novidades da ronda 41 (13 testes novos em `tests/test_round41.py`):* o Backspace carregado, a
letra fora da configuração e dentro da sessão, a legenda do ecrã inicial, duplicar (com os
extras) e apagar na lista e na ficha, o menu de iniciar a sessão do ginásio, a ficha e os botões
da Conditioning, a sessão de Conditioning (faixa, bloco N/M, séries do ginásio), o «SÉRIE 1/N»
da sessão de ginásio sem «Voltar» e os atalhos Shift dos construtores.

*Novidades da ronda 40 (9 testes novos em `tests/test_round40.py`):* a duração do ginásio só com
o que é tempo, as repetições de cada exercício de um complexo (no construtor, na sessão e no
registo), o tempo de cada série (a evolução e a correção à mão), a Conditioning que abre para
editar (o treino e cada bloco) e as listas do ginásio com uma consulta só.

*Novidades da ronda 39 (14 testes novos em `tests/test_round39.py`):* a mudança de página
(◀ ▶, Ctrl+↓/↑, sempre no mesmo sítio, o rodapé desvia-se), o «Só importar» que diz porquê, as
cores do calendário vindas das opções e a legenda, a coluna da semana (forma, CTL, ATL, tempo por
desporto) e o filtro, as etiquetas da origem nos importados e a mesma vista de análise, o
Histórico em Calendário/Lista, o ginásio por modalidade e o apagar um a um e em bulk.

*Novidades da ronda 32 (16 testes novos em `tests/test_round32.py`):* as versões do GarminDB (o erro
relatado com o Python 3.11, o Python 3.12 com o GarminDB 3 a reparar, o login antigo, as versões
certas, o GarminDB noutro Python), os requisitos a bloquear a sincronização, as explicações dos
erros, «Atualizar o GarminDB» (o comando, o Python antigo recusado, o botão e o relato), o
`garmindb_cli.py` do próprio `.venv` primeiro, o `perennia_setup` (não instala com o Python antigo,
oferece a atualização, os scripts escolhem o 3.12+ e trocam o `.venv` antigo). Verificado também à
mão: o erro reproduz-se num Python 3.11 (GarminDB 3.7.0 + fitfile 2.0.0), e num Python 3.12 com o
GarminDB 3.9.0 avariado o «Atualizar» deixa o GarminDB 4.0.1 a funcionar.

*Novidades da ronda 31 (7 testes novos em `tests/test_round31.py`):* o painel do impacto na ficha do
treino de ciclismo (o mesmo IF e os mesmos sistemas do construtor, a TSS da ficha igual à do painel, o
texto à esquerda e o gráfico por baixo do painel), de remo, de corrida e de natação, nenhum painel no
ginásio nem numa janela estreita, a ficha a acompanhar a edição do treino, e o componente do painel
sozinho.

*Novidades da ronda 30 (16 testes novos em `tests/test_round30.py`):* o efeito por sistema (satura,
vai para o sistema certo, os níveis), os sprints livres a contar como esforço máximo, o IF pela NP do
perfil (igual a 1,0 numa hora a 100 %, acima da média por blocos nos intervalos), o treino de VO2máx
(IF, TSS, foco, longevidade), o veredicto do IF (no alvo, acima, abaixo) e a comparação, o ponto
fraco do perfil; uma sessão inteira com um treino (plano contra feito, as amostras, a longevidade
medida contra a mesma base), as sessões sem comparação (livre, corrida) e o remo pelas amostras de
potência; o painel do construtor (aparece logo, acompanha os blocos, sai numa janela estreita), o
cabeçalho em 2 × 2 sem sobreposição; e o fim da sessão (a linha do IF, o painel no lugar da
classificação, o radar com o plano sobreposto, a análise e o resumo de uma sessão livre sem nada
disto).

*Novidades da ronda 29 (26 testes novos em `tests/test_round29.py`, e os antigos atualizados à
organização nova):* a pasta `data/` (a estrutura, os modelos copiados uma vez sem escrever por cima,
os caminhos mostrados como `data/in/gpx`, a passagem dos caminhos antigos para os novos, nenhuma
pasta configurável, nenhuma procura em Transferências/Documentos/Ambiente de trabalho); a cópia dos
dados antigos (uma vez só, os originais ficam, os `.fit` repostos nos desportos certos, os caminhos
na base corrigidos, as caches de fora, o GarminDB com as bases e o token mas sem a palavra-passe); a
palavra-passe do Garmin (pedida numa janela com `•••`, só para descarregar, num ficheiro temporário
dentro de `data/garmin/config` que desaparece mesmo quando o GarminDB falha, nunca na configuração,
nos `.bak`, na linha de comandos, no ambiente do processo nem nas definições; uma antiga é retirada e
não usada; Cancelar não corre nada; o login com MFA ligado ao terminal); as listas só de `data/in`
(rotas, treinos, planos, análises, HRV4Training), os backups (exportar → `data/out/backups`, repor
← `data/in/backups`, um backup antigo reposto nos sítios novos, o GarminDB e o Power BI fora); as
exportações em `data/out` (treinos, Power BI, sessões por desporto); e o `perennia_setup`
(`main.py --setup` sem perguntas duas vezes seguidas, o passo do GarminDB a instalar, a guardar o
e-mail e a fazer o login sem guardar a palavra-passe, os dois scripts). Os testes correm sempre numa
pasta de dados temporária (`PERENNIA_DATA_DIR`): nunca tocam na tua pasta `data/`.

*Novidades da ronda 28 (7 testes novos em `tests/test_round28.py`):* o guia da passadeira manual —
os toques com o sinal certo e o passo da passadeira, as fases (início, aviso, agora, sem nada a fazer
entre blocos iguais, fim), o bip uma vez por bloco, a dica de manter o botão, as velocidades tiradas
do ritmo e arredondadas, a distância contada pela velocidade do guia, nada com uma passadeira
comandada nem na corrida livre, e as duas opções novas das Definições.

*Novidades da ronda 27 (23 testes novos em `tests/test_round27.py`, e os antigos atualizados):* o
glossário das análises (67 componentes completos nos dois idiomas, os nomes dos boletins a ligarem-se
ao componente certo, editar/repor/apagar/juntar, o último valor de cada um, o separador, a ficha com
todas as secções, o editor e a tecla G); o texto do rato por cima (aparece com o rato parado, some ao
mexer, fica dentro da janela); o Power BI (os ficheiros, o `.pbids`, as folhas do Excel, as tabelas e
o componente das análises, o calendário, a pasta fixa, a linha de comandos e o botão); o segmento ao
vivo (as três posições, as diferenças com o sinal certo, os W/kg do melhor tirados das amostras, a
física do KOM, a passagem tirada das amostras, o painel que aparece e desaparece) e o mapa (o ponto no
sítio certo, os segmentos a vermelho, a tecla M lembrada); e o backup do glossário das análises.
**Os textos do glossário das análises foram escritos por mim e não foram revistos por um médico; o
`.pbids` e o Excel foram verificados por estrutura, não abertos num Power BI Desktop real.**

*Novidades da ronda 17 (testes novos em `tests/test_round17.py`):* os **planos de treino de X
semanas** — o formato (validação com o sítio do erro, valores por semana, séries diferentes,
progressão linear com rampas, superséries e circuitos), os 31 planos de origem, o
ficheiro modelo e a sua cópia em `packaging/planos/`, importar/exportar (interface e linha de
comandos), começar (datas nos dias escolhidos, exercícios e material criados, cargas), o plano em
curso (feito/próxima, recalcular cargas, adiar, terminar, concluir) e o backup; e o **perfil por
desporto** — tipo de ciclista (sprinter, puncheur, trepador, rolador, completo), perfil de força
(as oito capacidades, deficiências, desequilíbrios, ligação aos planos) e velocidade contra
resistência no remo, corrida e natação; o separador **Perfil** em todos os desportos; e as
opções do Avançado, que são agora 120. **Os planos são versões gerais dos métodos, escritas a
partir do que está publicado e não conferidas com as fontes originais nesta sessão; as escalas
do perfil (a tabela de potência e os «bons níveis» de força) são aproximações minhas, não
validadas por um treinador.** A progressão linear não se adapta sozinha a uma sessão falhada:
usa «Recalcular cargas». Sem hardware real, sem Windows/macOS.

*Novidades da ronda 16 (testes novos em `tests/test_round16.py`):* a **pressão arterial** com
várias medições por dia e por período (média de cada período, média diária nas duas formas,
ignorar a 1.ª, validação, períodos teus, migração dos valores antigos do diário, AdHoc e backup);
os **separadores da Saúde criados por ti**, com Notas; o **Assistente de saúde** (avaliação geral
e por componente, com os limiares nas opções); o **Treinador** (avaliação da sessão, eventos de
resistência e de força com perguntas, viabilidade, fases, alimentação e calendário, feedback aos
desafios com a importância, caminho para a longevidade, sugestão do dia, treino programado para o
construtor e feedback a um treino construído, com versão mais leve e veredicto ao vivo); o
**aconselhamento** em três modos (regras; LLM local e agente online preparados, com tokens, janela
e custo à vista, chave só por variável de ambiente e nada do Strava); o **limite de tamanho ao
repor um backup**; a piscina passou a escolher-se numa lista; e as opções do Avançado são agora
86. **O LLM local e o agente online não foram ligados nem testados contra um modelo real**
(continuamos offline): só o pedido, os tokens e os ecrãs. As regras do Treinador e do Assistente
são heurísticas de treino e de leitura de registos, testadas na lógica, **não validadas por um
treinador ou por um médico**. Sem hardware real, sem Windows/macOS.

*Novidades da ronda 15 (testes novos em `tests/test_round15.py`, e os antigos atualizados):* o
**nome Perennia em todo o lado** (o pacote `velo/` passa a `perennia/`; a pasta de dados, a base e
os ficheiros antigos migram sozinhos e de forma idempotente; o nome antigo só existe em
`perennia/legacy.py`); a **segurança** (a palavra-passe do Garmin só em memória ou na variável
`PERENNIA_GARMIN_PASSWORD` e entregue ao GarminDB por um ficheiro temporário privado; o Strava por
variáveis de ambiente e com `state`; XML de fora sem DTD; backups que não escrevem fora da pasta de
dados; a base com permissões do dono; `.claude/`, `.env*`, `*.fit`, `exports/` no `.gitignore`;
permissões mínimas no workflow do GitHub); as **listas pendentes** (Enter abre uma lista com pesquisa
onde antes só havia ←/→ — exercícios, rotas, etc.; ←/→ continuam a passar ao seguinte); a
**estimativa de tokens** (e de custo) no ecrã do agente antes de enviar; a **AdHoc Analysis** (as
cinco fontes, filtros, os cinco tipos de gráfico, o .csv com nome, separador e decimal, a proteção
contra fórmulas, as vistas guardadas e o `--adhoc-exportar`); **Definições → Avançado** com
31 opções afináveis (a tabela está em «Definições → Avançado», mais atrás) e os backups a
levá-las com as Definições. **Não foi testado com hardware real, com Windows/macOS nem com um
GarminDB verdadeiro** (a entrega da palavra-passe por `password_file` está testada contra um
substituto, não contra o programa real).

*Novidades da ronda 14 (testes novos em `tests/test_round14.py`, `tests/test_ui_walk.py` e nos de
backup, e os antigos atualizados):* o aviso **PAUSA** nos cinco desportos (P, Esc, os botões
Retomar e Terminar, F10/D, o «Não» que volta ao PAUSA, nada antes de a sessão começar); Dispositivos
e Definições a **pôr a sessão em pausa** e o PAUSA à espera ao voltar; as Definições durante a
sessão (os cinco separadores, só o desporto da sessão, só os passos seguintes e o tema, as unidades e
o idioma, perguntar antes de sair com alterações); os **atalhos únicos** (a mesma tecla em todos os
desportos, a migração dos antigos, os novos: saltar bloco, velocidade, declive, resistência); o
**ginásio** (sem cronómetro nem RPE, a contagem decrescente na métrica Série / descanso ou no aviso ao
centro, a série por tempo a contar para trás, o descanso com o tempo na coluna das repetições, o
Saltar a meio de uma série); o **robô** que percorre todos os menus e carrega em teclas ao acaso em
cada sessão (`SEEDS=30 python -m unittest tests.test_ui_walk`); e os backups (os atalhos antigos
voltam unificados, a base unifica-os ao abrir).

*Novidades da ronda 13 (13 testes novos em `tests/test_round13.py`, e os antigos atualizados):* a
janela de **Dispositivos** por ligação (os blocos Bluetooth, ANT+ e SEM HARDWARE pela ordem
certa, cada um com o seu «Procurar»; os encontrados recuados por baixo; o ✓ nos ligados; Enter
liga e desliga; a passadeira e o remo simulados nos ligados; a lista informativa do fim, sem
ações; a janela que cresce para caber tudo e passa a duas colunas se a janela for pequena); a
**corrida livre** (as teclas e os cliques nos cartões, os passos de 0,1 km/h e 0,5 %, o limite da
inclinação, o tempo total e o da volta como métricas, o subtítulo vazio, a inclinação gravada ao
segundo, a linha da análise e o campo *grade* do `.fit`); a coluna `incline_pct` numa base antiga e
nos backups (também num backup sem a coluna); a disposição dos painéis do ginásio a abrir o ecrã do
ginásio; as Definições sem «Número de métricas no ecrã»; e o treino de ciclismo sem o mundo 3D.

*Novidades da ronda 12 (testes novos em `tests/test_round11.py`, e os antigos atualizados):* o
calendário (um dia passado só carrega treino, hoje e o futuro planeiam; o seletor de datas do
Planear só de hoje para a frente; `plan_it` recusa o passado); o fim do treino por blocos (o diálogo
de terminar abre-se sozinho e o tempo pára, em ciclismo, corrida, remo e ginásio); os avisos
sonoros (as regras primeiros/últimos N segundos, bips por segundo, o âmbito, o bip longo, os que já
passaram não tocam, o som desligado mas os últimos segundos à vista, o tom WAV, o separador das
Definições: adicionar, editar, apagar, repor, testar, guardar); a sessão de ginásio (começa sozinha
depois dos 15 s, o botão Lap, as colunas de repetições e carga, os descansos na lista, o fim
automático); o treino livre (só exercícios, Lap abre as repetições, o descanso continua, não
termina sozinho, editar séries depois — só nas sessões livres); o botão «Começar treino»; e o
backup a levar as configurações sonoras e a marca de sessão livre.

*Novidades da ronda 11 (35 testes novos em `tests/test_round11.py`, e os antigos atualizados):*
o .csv da Saúde (modelo, exportação, ida e volta por data, colunas desconhecidas e valores
inválidos) e o separador na Sincronização; o menu **Backups e Sincronização** com os três
separadores e a Sincronização fora das Definições; o decoupling (Pa:HR, os limiares de leitura,
o histórico lido das sessões com FC e a vista nas estatísticas do ciclismo); os ícones dos botões
(o mesmo para a mesma ação, o «+» desenhado pelo ícone, todos os ficheiros existem); as etiquetas
(`Perennia` e `Indoor …` sempre, criar uma etiqueta nova, o `.fit` e a base nas sessões de
ginásio); o calendário (seletor de datas, a janela do dia com nota, diário e planear, o planear
de um dia futuro e de um dia passado); a fórmula da Longevidade (editar, recalcular, parâmetros
próprios, o separador); o ginásio sem Longevidade (modalidades, importar de .txt/.csv/.json/.fit,
a janela da sessão por níveis, a configuração com o auto lap bloqueado); a sessão de força em
lista (Enter começa a série, botões em baixo, Esc pausa, F10 pergunta, etiquetas) e o ecrã das
voltas com o mesmo fluxo; o botão **Planear** na ficha de todos os desportos; o subtítulo
*atleta · FTP · LTHR*; e a fórmula e o .csv a viajarem no backup. **Não foi testado com
hardware real** nem com Windows/macOS.

*Novidades da ronda 10 (46 testes novos em `tests/test_round10.py`, e os antigos atualizados):*
o diálogo de terminar (Esc pausa, F10 pergunta, Enter/S/Y, Esc/N, D) igual no ciclismo, na
corrida e no remo, e a janela das etiquetas a seguir; os simuladores (cada um só com os seus
dados, a passadeira); as etiquetas (a sugestão do tipo de treino pelo esforço, o tipo de sessão
e o «virtual» só com rota, a deteção das etiquetas existentes, as etiquetas dentro do `.fit` e
na base, o tipo de treino no construtor); o índice de longevidade (13 períodos, a saturação,
Z2 → 100 % aeróbio, VO2máx + Z2, o impacto de cada sessão, os testes e os hábitos, o
construtor), o menu Longevidade e o radar nas páginas das sessões; o GPX Conversor (as três
fórmulas da passadeira e as duas do rolo, a média móvel, os troços, o passo e o máximo da
passadeira, o separador do construtor); os grupos musculares, as novas modalidades, as listas
no editor de exercícios, as disciplinas novas com o seu separador; os CSV (modelos, exportação,
importação sem duplicar, deteção pelo cabeçalho, ida e volta) e o `--importar csv`; as
tabelas novas nas componentes do backup. **Não foi testado com hardware real** (a passadeira
simulada, o rolo e o remo são simuladores) nem com um Windows/macOS.

*Novidades da ronda 9 (27 testes novos, e os antigos atualizados):* o número
de métricas do ecrã da sessão (1 até ao máximo de cada desporto) e a sessão de
corrida, de remo (com páginas repartidas por igual) e de ginásio a desenhá-las;
a pesquisa na barra do topo e as mensagens; o leitor de `.fit` (escrito de
raiz, testado com um `.fit` escrito pelo próprio codificador, e com ficheiros
cortados e estranhos), o `.tcx` e o fluxo do Upload manual (desporto à
escolha, sem duplicar, arrastar para a janela); o `--importar atividade`; os
resultados dos testes em janelas (editar, apagar, registar) e a natação sem
«Fazer o teste»; a exportação de treinos (os quatro formatos do ciclismo,
`.fit` do remo, `.json` e `.txt`, sem escrever por cima); a ficha do treino
sem «Sobre este treino» e a natação sem sessão; os objetivos numa janela e o
nome e o objetivo alinhados; e a janela única da «Sessão de treino» (todos os
modos, Esc a voltar atrás) em todos os desportos.

*Novidades desta versão (24 testes novos, e os antigos atualizados):* o
fitness, a fadiga e a forma com as constantes e a forma do dia anterior do
TrainingPeaks (100 TSS a partir do zero dá CTL 2,353, ATL 13,312 e TSB
−10,96 no dia seguinte); rTSS (1 h ao limiar =
100) e sTSS (a intensidade ao cubo); EF, desacoplamento e durabilidade;
os avisos de progressão (corrida longa e volume semanal); Riegel, Tanda e o
VDOT de Daniels (5 km em 20:00 ≈ 49,8) com as três tabelas de zonas; a
prontidão (pronto, atenção, descansa); a importação do TrainingPeaks (sem
duplicar, a contar para a carga) e das análises em .csv com o comentário do
médico; a data e o preço de compra; os limites dos aparelhos; a pesquisa
nas listas; o seletor de datas e a lista com pesquisa; o calendário no
ecrã inicial; o ecrã das métricas de evolução; as definições novas nas
componentes certas do backup; e o `--importar` da linha de comandos.

*Novidades desta versão (13 testes):*

- o modelo dos blocos: juntar, desligar, mover e converter blocos;
  parâmetros, RPE↔RIR e % da 1RM; a prescrição e o resumo; a ordem das
  séries nos supersets e nos circuitos, e os descansos;
- gravar o treino, e o editor simples a desfazer a estrutura;
- a sessão a seguir os blocos, com o alvo de cada série;
- o construtor no ecrã: menus, escrever nas células, arrastar para juntar
  e para reordenar, o texto, a hora de início, o planear e o aviso ao
  sair;
- a análise pós-treino (cumprimento, 1RM contra a sessão anterior, séries
  prescritas e feitas) e o histórico e a evolução por exercício.

*Novidades desta versão (29 testes):* nome novo, com a pasta e a base de
dados antigas aproveitadas; os quatro temas, sem preto, com as cores
trocadas em todos os ecrãs; objetivos escritos e sugeridos, nomes e alvos
dos blocos, repetições agrupadas e o resumo antes de começar; o objetivo do
bloco no HUD; o feedback no fim da sessão, a análise que o cruza com o
objetivo (execução, duração, RPE previsto, dores) e o registo para o
agente; o editor do ecrã de cada desporto, também a arrastar com o rato; o
calendário, com planos, dias e resumos das semanas; e a carga e prontidão.

*Novidades desta versão (31 testes):* volta automática por tempo e por
distância, conversão das intensidades (% do limiar para W, FC, RPE e ritmo),
modalidades do ginásio, treino surpresa só com o equipamento que tens,
inventário de artigos, planos de Conditioning (o tempo só arranca na
primeira volta), sessões de corrida e natação com `.fit` e recuperação
depois de uma falha, as métricas novas do remo, terminar sem guardar, o
construtor de blocos (incluindo arrastar com o rato), o aviso de aparelho
desligado a meio da sessão, e o menu de cada desporto por separadores.

*Novidades desta versão (40 testes):* importação do Excel das análises (com
o intervalo de referência certo para a tua idade e sexo, valores com % e com
"<", reimportação sem perder o comentário do médico, correção manual que
fica), HRV4Training no formato real do export, GarminDB (com uma
`garmin.db` construída com as mesmas tabelas e colunas), Strava (autorização,
renovação das chaves, segmentos que a rota percorre no mesmo sentido, PR, o
segmento ao vivo no passeio, e a garantia de que nada vai para o agente — com
o Strava a fingir, sem rede), e o remo: os pacotes da Domyos e do FTMS
montados à mão e lidos, os comandos de resistência byte a byte, o motor
(distância, ritmo, pausas, voltas, treinos por tempo e distância com a
resistência posta sozinha, testes, Regata e jogos com a FTP do remo,
recuperação depois de uma falha), o `.fit` de remo indoor, a volta de remo
no Conditioning e os ecrãs.

*Novidades desta versão (32 testes):* os seis jogos do modo Challenge (alvos
nunca abaixo de 10 s, escala pela FTP, nível adaptativo que sobe e desce,
combos e anéis, eliminação em que a tática conta, recuperação do estado),
o jogo dentro do passeio (alvo, ERG, classificação ao vivo, resumo e
recorde), testes de aptidão das quatro modalidades (cronómetro, resultados,
tendência, testes teus, VO2máx do teste de 5 min), diário de saúde (todos os
tipos de métrica, notas, dias), análises com comentário do médico,
importação do HRV4Training e do Garmin, treino livre e Conditioning (voltas,
distância da passadeira, `.fit`, recuperação) e o pedido do agente.

*Novidades desta versão (35 testes):* sessões de força do princípio ao fim
(séries, correções no descanso, carga pela FC e pelo RPE, 1RM estimada,
volume, `.fit` com as séries), construtor de planos e de exercícios,
recuperação depois de uma falha (ciclismo e força: retomar, guardar ou
descartar, com o estado reconstruído e as amostras sem buracos nem
repetidas), exportação `.zwo`/`.mrc`/`.erg` lida de volta pela própria
aplicação, `.fit` de treino estruturado, fitness/fadiga/forma, FTP estimada
(20 min, 60 min e potência crítica) e tempo em zona por período.

*Núcleo (145 testes):* importação de GPX e reamostragem, deteção de subidas,
física do ciclista, escala da sensação de declive e resistência extra,
declives médios a 500 m / 1 / 3 / 5 / 10 km, registo extensível de métricas,
base de dados e portabilidade, classificações de rota e de subida, voltas
manuais, desafios com progresso e reinício, modo de comparação com
fantasmas, treinos estruturados e ERG, protocolos de teste de FTP,
codificador `.fit` (estrutura e CRC validados), fusão de vários sensores com
prioridades, e a descodificação byte a byte dos protocolos FTMS, Cycling
Power, Heart Rate, CSC e ANT+ FE-C contra pacotes construídos à mão.

*Interface (51 testes):* como esta máquina não tem placa gráfica, foi
construída uma pyglet falsa — janelas, etiquetas e formas que registam o que
lhes é pedido em vez de desenhar. Os testes abrem todos os ecrãs, movem a
seleção, importam um `.gpx`, ajustam as definições, trocam o idioma,
constroem o mundo 3D dos três presets (com validação da coerência dos
vértices e dos índices), correm uma sessão, carregam na tecla L, apanham a
placa da subida, terminam e chegam ao resumo com o `.fit` verificado. Isto
apanhou dois defeitos reais: escolher "Sem rota" num treino ou num teste de
FTP abortava a aplicação, e o evento da subida não transportava a posição,
pelo que a distância ao topo aparecia errada.

**Precisa do teu hardware e da tua placa gráfica para confirmar**: a camada
que fala com o rádio, e o desenho em si. Os descodificadores e a lógica da
interface estão testados, mas a pyglet verdadeira nunca correu aqui, e se o
teu trainer tem alguma particularidade é no primeiro emparelhamento que se
vê. O ecrã de Dispositivos mostra o que o trainer declara suportar — é por
aí que começas.

**Por confirmar com aparelhos verdadeiros**: como o Garmin Connect mostra as
séries do `.fit` da força, e o `.fit` de treino estruturado num Edge ou num
relógio. Os ficheiros seguem a especificação FIT e são validados (estrutura e
CRC), mas não foram abertos num aparelho Garmin.

**Remo, por confirmar na tua Domyos 500B**: o protocolo foi reimplementado a
partir do que o projeto qdomyos-zwift documenta (sem copiar código, que é
GPLv3). Os pacotes estão testados como o protocolo os descreve, mas nunca
falaram com a máquina. O que pode precisar de afinação: o nível de
resistência que a máquina aceita pelo comando, e se a tua expõe o protocolo
próprio ou o FTMS (as duas coisas estão feitas). O ecrã **Máquina de remo**
mostra ao vivo voga, ritmo e nível — é aí que se vê.

**GarminDB e Strava, por confirmar com as tuas contas**: daqui não há rede
para o Garmin nem para o Strava. A leitura da `garmin.db` está testada com
uma base com as mesmas tabelas; a conversa com o Strava está testada com
respostas no formato da API.

**Limites desta versão**:

- O construtor de força segue a página de ajuda do TrainingPeaks. Essa
  página não tem imagens nem descreve como se registam as séries no
  telemóvel, nem os gráficos da análise; nessas partes, o desenho é meu,
  com o mesmo espírito.
- Não há vídeos dos exercícios: sem rede, a pré-visualização mostra as
  instruções escritas, o grupo muscular e o material.
- A % da 1RM precisa de histórico desse exercício. Sem histórico, a carga
  fica por preencher e escreve-se à mão na sessão.

- O calendário segue o formato mensal habitual do intervals.icu. A imagem
  de referência não chegou; se a mandares, acerto-o por ela.
- A análise do feedback é feita por regras no computador, não pela IA. O
  agente treinador vai ler o mesmo registo quando for ligado.
- No ginásio e no Conditioning, o gráfico «Prescrito e realizado» mostra só
  a FC: os exercícios não têm um alvo de potência.
- A prontidão vem dos pontos de recuperação do HRV4Training. Sem check-ins,
  esse gráfico fica vazio.

- A corrida e a natação ainda não leem sensores; a velocidade e os
  comprimentos entram à mão.
- A Longevidade junta os outros desportos como blocos de tempo dentro do
  treino, não como sessões de bicicleta ou de remo ligadas ao aparelho.
- A volta automática existe no ciclismo, no remo, na corrida, na natação e
  no Conditioning. Nas sessões de séries do ginásio não, porque aí as
  voltas são as próprias séries.
- Com 14 modalidades, a lista de modalidades da janela do Ginásio desloca-se um pouco num
  ecrã de 1024×640.

**Não está incluído**: envio automático para o Strava, Garmin ou
Intervals.icu (o `.fit` fica gravado e envias à mão), o top 15 dos segmentos
(o Strava retirou-o da API), e a versão web (fica para quando criares as
contas).
