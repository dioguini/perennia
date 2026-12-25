"""As opções afináveis da Perennia (Definições → Avançado).

Cada valor que antes estava «escrito no código» (quanto tempo até a pausa automática, a
tolerância de um bloco de treino, o passo da carga, os limites da Análise AdHoc, os preços dos
tokens do agente…) é aqui uma `Opt`: a chave nas definições, o valor por omissão, os limites, o
passo das setas e o texto que as Definições mostram. **É a única fonte** dos valores por omissão:
os módulos que os usam leem-nos daqui (`get`), ou recebem-nos no arranque e depois de
guardar (`apply`: as opções com `binds` põem o valor na constante do módulo, que o código lê
sempre no momento de usar).

Tudo fica na tabela `settings` da base de dados local (nada de ficheiros à parte): o backup
leva-as com as «Definições» (e as de `strava_`, `garmin_` e `agent_` com as «Ligações»).
Nenhuma opção guarda segredos.
"""
from __future__ import annotations

import importlib
from dataclasses import dataclass
from typing import Any

from .i18n import tr

INT, FLOAT, BOOL, CHOICE, TEXT = "int", "float", "bool", "choice", "text"


@dataclass(frozen=True)
class Opt:
    key: str
    group: str
    pt: str
    en: str
    kind: str
    default: Any
    lo: float | None = None
    hi: float | None = None
    step: float = 1
    choices: tuple = ()                  # (valor, pt, en) — só nas opções de escolha
    unit: str = ""
    hint_pt: str = ""
    hint_en: str = ""
    binds: tuple = ()                    # (módulo, constante) onde `apply` põe o valor

    @property
    def label(self) -> str:
        return tr(self.pt, self.en)

    @property
    def hint(self) -> str:
        return tr(self.hint_pt, self.hint_en)


# --------------------------------------------------------------------------- grupos

GROUPS: dict[str, tuple[str, str]] = {
    "sessions": ("Sessões e aparelhos", "Sessions and devices"),
    "workouts": ("Treinos e importação", "Workouts and import"),
    "links": ("Ligações externas", "External connections"),
    "adhoc": ("Análise AdHoc", "AdHoc analysis"),
    "agent": ("Agente de IA e tokens", "AI agent and tokens"),
    "health": ("Saúde e pressão arterial", "Health and blood pressure"),
    "food": ("Alimentação e pirâmide alimentar", "Food and food pyramid"),
    "thresholds": ("Sugestões de limiares (FTP, LTHR…)", "Threshold suggestions (FTP, LTHR…)"),
    "claude": ("Pedidos ao Claude Code (F6)", "Claude Code requests (F6)"),
    "vault": ("Cofre do Obsidian (agente de conhecimento)", "Obsidian vault (knowledge agent)"),
    "coach": ("Treinador e Assistente de saúde", "Coach and Health assistant"),
    "data": ("Dados e backups", "Data and backups"),
    "plans": ("Planos de treino (ginásio)", "Training plans (gym)"),
    "profile": ("Perfil por desporto", "Sport profile"),
    "display": ("Aspeto, barra de bloco e gráfico ao vivo", "Look, block bar and live chart"),
    "notes": ("Notas, glossário e rato", "Notes, glossary and mouse"),
    "pace": ("Segment Pace e Segment KOM", "Segment Pace and Segment KOM"),
    "track": ("Pista e Crits", "Track and Crits"),
    "rowadapt": ("Remo · ERG Adaptativo", "Rowing · Adaptive ERG"),
    "events": ("Iron Challenges e Perennia Games", "Iron Challenges and Perennia Games"),
    "gpx": ("Menu Rotas (.gpx)", "Routes menu (.gpx)"),
    "segview": ("Ver segmento (mapa, 3D, altimetria)", "Segment viewer (map, 3D, profile)"),
    "translator": ("Tradutor de treinos (texto → treino)", "Workout translator (text → workout)"),
    "translator_end": ("Tradutor de treinos · resistência", "Workout translator · endurance"),
    "daychart": ("Gráfico do dia (sono, stress, FC)", "Day chart (sleep, stress, HR)"),
}


def group_name(group: str) -> str:
    pt, en = GROUPS[group]
    return tr(pt, en)


def _o(key, group, pt, en, kind, default, **kw) -> Opt:
    return Opt(key, group, pt, en, kind, default, **kw)


# as cores com nome que o calendário oferece (ver calendar_view.PALETTE)
_COLOR_CHOICES = (("black", "preto", "black"), ("red", "vermelho", "red"),
                  ("blue", "azul", "blue"), ("cyan", "azul-claro", "light blue"),
                  ("green", "verde", "green"), ("teal", "verde-água", "teal"),
                  ("orange", "laranja", "orange"), ("yellow", "amarelo", "yellow"),
                  ("purple", "roxo", "purple"), ("pink", "rosa", "pink"),
                  ("brown", "castanho", "brown"), ("grey", "cinzento", "grey"))


OPTIONS: tuple[Opt, ...] = (
    # ------------------------------------------------------------ sessões e aparelhos
    _o("session_countdown_s", "sessions", "Contagem antes de começar", "Countdown before start",
       INT, 15, lo=0, hi=60, step=1, unit="s",
       hint_pt="segundos de contagem antes de qualquer sessão (0 = começa logo)",
       hint_en="seconds of countdown before any session (0 = starts at once)"),
    _o("cond_rest_default_s", "sessions", "Conditioning: um descanso novo dura",
       "Conditioning: a new rest lasts", INT, 120, lo=10, hi=900, step=15, unit="s",
       hint_pt="o tempo de um bloco de descanso acabado de juntar ao treino de Conditioning",
       hint_en="the length of a rest block just added to a Conditioning workout",
       binds=(("perennia.core.conditioning", "REST_DEFAULT_S"),)),
    _o("cond_gym_block_default_s", "sessions", "Conditioning: bloco de ginásio sem exercícios",
       "Conditioning: gym block with no exercises", INT, 900, lo=60, hi=3600, step=60,
       unit="s", hint_pt="quanto conta um bloco de ginásio em que só marcas os exercícios na "
       "sessão", hint_en="how long a gym block counts when you only mark the exercises in the "
       "session", binds=(("perennia.core.conditioning", "GYM_DEFAULT_S"),)),
    _o("session_auto_finish", "sessions", "Parar sozinho ao concluir o treino ou challenge",
       "Stop by itself when the workout or challenge is done", BOOL, True,
       hint_pt="ligado: quando acaba o último bloco, o challenge, o teste ou o plano de voltas, o "
               "tempo pára e abre-se o ecrã para guardar a sessão; desligado: continuas à vontade "
               "(a sessão livre nunca pára sozinha)",
       hint_en="on: when the last block, the challenge, the test or the lap plan ends, the clock "
               "stops and the save screen opens; off: you carry on freely (a free session never "
               "stops by itself)",
       binds=(("perennia.ui.session_flow", "AUTO_FINISH"),)),
    _o("auto_pause_after_s", "sessions", "Pausa automática ao fim de", "Auto-pause after",
       FLOAT, 3.0, lo=1.0, hi=30.0, step=0.5, unit="s",
       hint_pt="segundos sem pedalar até a sessão pausar (se a pausa automática estiver ligada)",
       hint_en="seconds without pedalling before the session pauses (if auto-pause is on)",
       binds=(("perennia.core.ride", "AUTO_PAUSE_AFTER_S"),)),
    _o("device_stale_after_s", "sessions", "Aparelho sem dados ao fim de",
       "Device silent after", FLOAT, 5.0, lo=2.0, hi=30.0, step=0.5, unit="s",
       hint_pt="segundos sem receber um valor até um sensor contar como perdido",
       hint_en="seconds without a reading before a sensor counts as lost",
       binds=(("perennia.io.hub", "STALE_AFTER_S"), ("perennia.io.rower", "STALE_AFTER_S"))),
    _o("ble_scan_s", "sessions", "Procura Bluetooth: duração", "Bluetooth scan: duration",
       FLOAT, 8.0, lo=3.0, hi=30.0, step=1.0, unit="s",
       hint_pt="quanto tempo a procura de aparelhos Bluetooth escuta (mais tempo encontra mais)",
       hint_en="how long the Bluetooth device scan listens (longer finds more)"),
    _o("ant_scan_s", "sessions", "Procura ANT+: duração", "ANT+ scan: duration",
       FLOAT, 12.0, lo=3.0, hi=60.0, step=1.0, unit="s",
       hint_pt="quanto tempo a procura de aparelhos ANT+ escuta (mais tempo encontra mais)",
       hint_en="how long the ANT+ device scan listens (longer finds more)"),
    _o("message_seconds", "sessions", "Duração dos avisos", "Notice duration", FLOAT, 6.0,
       lo=2.0, hi=20.0, step=0.5, unit="s",
       hint_pt="quanto tempo fica no topo a mensagem («Guardado», «Exportado»…)",
       hint_en="how long the message at the top stays («Saved», «Exported»…)"),
    _o("treadmill_start_speed_max_kmh", "sessions", "Passadeira: velocidade máxima à partida",
       "Treadmill: top start speed", FLOAT, 25.0, lo=8.0, hi=40.0, step=0.5, unit="km/h",
       hint_pt="o máximo que a lista de velocidades da passadeira oferece ao começar",
       hint_en="the highest speed the treadmill start list offers"),
    _o("strength_load_step_kg", "sessions", "Força: passo da carga", "Strength: load step",
       FLOAT, 2.5, lo=0.25, hi=20.0, step=0.25, unit="kg",
       hint_pt="quanto muda a carga de uma série com cada toque nas setas",
       hint_en="how much a set's load changes with each arrow press",
       binds=(("perennia.core.strength", "LOAD_STEP"),)),
    _o("strength_rpe_step", "sessions", "Força: passo do RPE", "Strength: RPE step", FLOAT, 0.5,
       lo=0.1, hi=1.0, step=0.1,
       hint_pt="quanto muda o RPE de uma série com cada toque nas setas",
       hint_en="how much a set's RPE changes with each arrow press",
       binds=(("perennia.core.strength", "RPE_STEP"),)),
    # ------------------------------------------------------------ treinos e importação
    _o("workout_notes_max", "workouts", "Notas do treinador: tamanho máximo",
       "Coach notes: maximum length", INT, 2000, lo=200, hi=20000, step=100, unit="car.",
       hint_pt="quantos caracteres cabem nas notas do treinador (pré-treino) de cada treino",
       hint_en="how many characters the coach notes (pre-workout) of each workout can hold",
       binds=(("perennia.core.objectives", "NOTES_LIMIT"),)),
    _o("calendar_color_cycling", "display", "Cor de ciclismo (calendários e gráficos)",
       "Cycling colour (calendars and charts)", CHOICE, "black", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de ciclismo nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of cycling workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_CYCLING"),)),
    _o("calendar_color_running", "display", "Cor de corrida (calendários e gráficos)",
       "Running colour (calendars and charts)", CHOICE, "red", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de corrida nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of running workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_RUNNING"),)),
    _o("calendar_color_swimming", "display", "Cor de natação (calendários e gráficos)",
       "Swimming colour (calendars and charts)", CHOICE, "blue", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de natação nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of swimming workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_SWIMMING"),)),
    _o("calendar_color_rowing", "display", "Cor de remo (calendários e gráficos)",
       "Rowing colour (calendars and charts)", CHOICE, "green", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de remo nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of rowing workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_ROWING"),)),
    _o("calendar_color_gym", "display", "Cor de ginásio (calendários e gráficos)",
       "Gym colour (calendars and charts)", CHOICE, "purple", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de ginásio nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of gym workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_GYM"),)),
    _o("calendar_color_other", "display", "Cor de outros desportos (calendários e gráficos)",
       "Other sports colour (calendars and charts)", CHOICE, "grey", choices=_COLOR_CHOICES,
       hint_pt="a cor dos treinos de outros desportos nos calendários, nos blocos e nos gráficos",
       hint_en="the colour of other sports workouts in the calendars, blocks and charts",
       binds=(("perennia.core.calendar_view", "COLOR_OTHER"),)),
    _o("strength_import_round_rest_s", "workouts", "Ginásio importado: descanso entre voltas",
       "Imported gym workout: rest between rounds", INT, 90, lo=0, hi=600, step=15, unit="s",
       hint_pt="num .txt com «5 voltas» (circuito), o descanso no fim de cada volta quando o "
               "ficheiro não diz («5 voltas · descanso 120»)",
       hint_en="in a .txt with “5 rounds” (circuit), the rest at the end of each round when the "
               "file does not say (“5 rounds · rest 120”)"),
    _o("history_default_view", "workouts", "Histórico: vista ao abrir",
       "History: view when opening", CHOICE, "calendar",
       choices=(("calendar", "Calendário", "Calendar"), ("list", "Lista", "List")),
       hint_pt="o Histórico de cada desporto abre no calendário (só desse desporto) ou na lista",
       hint_en="each sport's History opens in the calendar (that sport only) or in the list"),
    _o("import_same_activity_pct", "workouts", "Importadas: a mesma atividade se a duração "
       "difere até", "Imported: the same activity if the duration differs by up to", INT, 25,
       lo=5, hi=60, step=5, unit="%",
       hint_pt="uma importada do mesmo dia e desporto que uma sessão da Perennia, com a duração "
               "dentro disto, não conta duas vezes (calendário, forma, longevidade)",
       hint_en="an imported activity on the same day and sport as a Perennia session, within "
               "this duration, does not count twice (calendar, form, longevity)",
       binds=(("perennia.core.stats", "SAME_ACTIVITY_PCT"),)),
    _o("history_imported_max", "workouts", "Histórico: atividades importadas a mostrar",
       "History: imported activities shown", INT, 200, lo=20, hi=5000, step=20,
       hint_pt="quantas importadas aparecem no fim do Histórico de cada desporto",
       hint_en="how many imported activities appear at the end of each sport's History",
       binds=(("perennia.core.garmin_sync", "HISTORY_MAX"),)),
    _o("analysis_impact_recent", "workouts", "Análise das importadas: impacto nas mais recentes",
       "Imported analysis: impact on the most recent", INT, 30, lo=0, hi=1000, step=10,
       hint_pt="ao importar muitas de uma vez, o impacto no índice de longevidade só se escreve "
               "na análise das N mais recentes (o índice conta-as todas)",
       hint_en="when importing many at once, the longevity impact is only written in the "
               "analysis of the N most recent (the index counts them all)",
       binds=(("perennia.core.feedback", "IMPACT_RECENT"),)),
    _o("sync_chip_keep_s", "data", "Sincronização concluída: tempo no topo",
       "Finished sync: time shown at the top", INT, 120, lo=5, hi=3600, step=5, unit="s",
       hint_pt="quanto tempo fica «✓ <fonte>» ao lado de «Perennia» (um ✗ fica até ao OK)",
       hint_en="how long «✓ <source>» stays next to «Perennia» (a ✗ stays until OK)",
       binds=(("perennia.ui.background", "KEEP_OK_S"),)),
    _o("pmc_ctl_days", "workouts", "Forma: constante da forma física (CTL)",
       "Form: fitness (CTL) time constant", INT, 42, lo=7, hi=90, step=1, unit="d",
       hint_pt="como o TrainingPeaks: CTL de hoje = CTL de ontem + (TSS − CTL de ontem) / 42",
       hint_en="as in TrainingPeaks: today's CTL = yesterday's CTL + (TSS − yesterday's CTL) "
               "/ 42", binds=(("perennia.core.stats", "CTL_DAYS"),)),
    _o("pmc_atl_days", "workouts", "Forma: constante da fadiga (ATL)",
       "Form: fatigue (ATL) time constant", INT, 7, lo=2, hi=28, step=1, unit="d",
       hint_pt="como o TrainingPeaks: ATL de hoje = ATL de ontem + (TSS − ATL de ontem) / 7",
       hint_en="as in TrainingPeaks: today's ATL = yesterday's ATL + (TSS − yesterday's ATL) "
               "/ 7", binds=(("perennia.core.stats", "ATL_DAYS"),)),
    _o("workout_tolerance_pct", "workouts", "Tolerância do alvo de potência",
       "Power target tolerance", FLOAT, 5.0, lo=1.0, hi=25.0, step=0.5, unit="%",
       hint_pt="± % do alvo que conta como «no alvo» durante um treino",
       hint_en="± % of the target that counts as «on target» during a workout",
       binds=(("perennia.core.workouts", "TOLERANCE_PCT"),)),
    _o("review_tolerance_pct", "workouts", "Tolerância na revisão da sessão",
       "Tolerance in the session review", FLOAT, 6.0, lo=1.0, hi=25.0, step=0.5, unit="%",
       hint_pt="± % do limiar, na revisão, quando o bloco não define outra",
       hint_en="± % of the threshold, in the review, when the block sets none",
       binds=(("perennia.core.session_review", "DEFAULT_TOL"),)),
    _o("export_freeride_pct", "workouts", "Exportar: potência do bloco «livre»",
       "Export: «free» block power", FLOAT, 50.0, lo=20.0, hi=100.0, step=5.0, unit="% FTP",
       hint_pt="os formatos .erg/.mrc não têm blocos livres: pedala-se a esta % do FTP",
       hint_en=".erg/.mrc have no free blocks: you ride at this % of FTP",
       binds=(("perennia.core.workout_export", "FREERIDE_PCT"),)),
    # (ronda 44) as rampas no .fit (Garmin Edge, Wahoo ELEMNT): degraus curtos e planos
    _o("fit_ramp_step_s", "workouts", "Exportar .fit: degrau das rampas",
       "Export .fit: ramp step", INT, 15, lo=5, hi=120, step=5, unit="s",
       hint_pt="o .fit não tem rampas: cada rampa vai em degraus planos desta duração (sobem "
               "suaves no Edge e no ELEMNT)",
       hint_en=".fit has no ramps: each ramp goes as flat steps of this length (they climb "
               "smoothly on the Edge and the ELEMNT)",
       binds=(("perennia.core.workout_export", "FIT_RAMP_STEP_S"),)),
    _o("fit_max_steps", "workouts", "Exportar .fit: máximo de passos",
       "Export .fit: most steps", INT, 100, lo=20, hi=250, step=10, unit="",
       hint_pt="os aparelhos aceitam um número limitado de passos: se as rampas passarem "
               "disto, os degraus alongam-se",
       hint_en="devices accept a limited number of steps: if the ramps go over this, the "
               "steps get longer",
       binds=(("perennia.core.workout_export", "FIT_MAX_STEPS"),)),
    _o("device_workouts_dir", "workouts", "Pasta de treinos do aparelho",
       "Device workouts folder", TEXT, "",
       hint_pt="ex.: E:\\Garmin\\NewFiles (Edge ligado por USB) · vazio = sem «Enviar para o "
               "aparelho»",
       hint_en="e.g. E:\\Garmin\\NewFiles (Edge plugged in by USB) · empty = no «Send to "
               "the device»"),
    _o("gpx_resample_step_m", "workouts", "Rotas GPX: distância entre pontos",
       "GPX routes: spacing between points", FLOAT, 5.0, lo=1.0, hi=50.0, step=1.0, unit="m",
       hint_pt="as rotas importadas são reamostradas a esta distância (vale para as novas)",
       hint_en="imported routes are resampled at this spacing (applies to new ones)",
       binds=(("perennia.core.gpx", "RESAMPLE_STEP_M"),)),
    # ------------------------------------------------------------ ligações externas
    _o("strava_secret_in_db", "links", "Strava: guardar o Client Secret na base de dados",
       "Strava: keep the Client Secret in the database", BOOL, False,
       hint_pt="desligado (recomendado): o segredo fica só em memória até fechares, ou vem da "
               "variável PERENNIA_STRAVA_CLIENT_SECRET", hint_en="off (recommended): the "
               "secret stays in memory until you quit, or comes from "
               "PERENNIA_STRAVA_CLIENT_SECRET"),
    _o("strava_redirect_port", "links", "Strava: porta do retorno local", "Strava: local callback port",
       INT, 8723, lo=1024, hi=65535, step=1,
       hint_pt="a porta onde a Perennia espera o regresso do Strava (só nesta máquina)",
       hint_en="the port where Perennia waits for Strava to come back (this machine only)",
       binds=(("perennia.io.strava", "REDIRECT_PORT"),)),
    _o("strava_match_radius_m", "links", "Strava: tolerância ao ligar um segmento à rota",
       "Strava: tolerance when matching a segment to a route", FLOAT, 45.0, lo=10.0, hi=150.0,
       step=5.0, unit="m",
       hint_pt="o início e o fim do segmento têm de estar a esta distância da rota",
       hint_en="the segment's start and end must be within this distance of the route",
       binds=(("perennia.core.segments", "MATCH_RADIUS_M"),)),
    _o("strava_path_radius_m", "links", "Strava: tolerância ao traçado do segmento",
       "Strava: tolerance along the segment path", FLOAT, 40.0, lo=10.0, hi=150.0, step=5.0,
       unit="m", hint_pt="a rota tem de seguir o traçado do segmento com este desvio no máximo",
       hint_en="the route must follow the segment's path within this deviation",
       binds=(("perennia.core.segments", "PATH_RADIUS_M"),)),
    _o("strava_path_fraction", "links", "Strava: parte do traçado que tem de coincidir",
       "Strava: share of the path that must coincide", INT, 85, lo=50, hi=100, step=5, unit="%",
       hint_pt="evita ligar um segmento que só começa e acaba perto da rota (100 = tudo)",
       hint_en="avoids matching a segment that only starts and ends near the route (100 = all)",
       binds=(("perennia.core.segments", "PATH_FRACTION_PCT"),)),
    _o("strava_tile_m", "links", "Strava: tamanho de cada janela de pesquisa",
       "Strava: size of each search window", FLOAT, 3000.0, lo=500.0, hi=10000.0, step=500.0,
       unit="m", hint_pt="a pesquisa por rota divide-a em janelas deste comprimento",
       hint_en="the route search splits the route into windows of this length",
       binds=(("perennia.core.segments", "TILE_M"),)),
    _o("strava_max_tiles", "links", "Strava: janelas de pesquisa por rota (máximo)",
       "Strava: search windows per route (max)", INT, 30, lo=3, hi=100, step=1,
       hint_pt="cada janela é um pedido ao Strava (limite ~100 a cada 15 min)",
       hint_en="each window is one Strava request (limit ~100 per 15 min)",
       binds=(("perennia.core.segments", "MAX_TILES"),)),
    _o("strava_max_details", "links", "Strava: segmentos com PR por pesquisa (máximo)",
       "Strava: segments with PR per search (max)", INT, 40, lo=5, hi=90, step=5,
       hint_pt="cada um é mais um pedido (o teu PR e o traçado)",
       hint_en="each one is one more request (your PR and the path)",
       binds=(("perennia.core.segments", "MAX_DETAILS"),)),
    _o("strava_auto_link", "links", "Strava: ligar a biblioteca ao importar uma rota",
       "Strava: link the library when importing a route", BOOL, True,
       hint_pt="ao importar um .gpx, os segmentos da biblioteca que a rota percorre ligam-se "
               "sozinhos (sem internet)",
       hint_en="when importing a .gpx, the library segments the route follows are linked "
               "automatically (offline)"),
    _o("strava_library_autosave", "links", "Strava: guardar na biblioteca o que a pesquisa achar",
       "Strava: save route-search finds to the library", BOOL, True,
       hint_pt="os segmentos que «Atualizar do Strava» (por rota) encontra ficam na biblioteca, "
               "para uma próxima rota sem internet",
       hint_en="segments found by the route search stay in the library for a later offline route"),
    _o("strava_import_batch", "links", "Strava: segmentos por importação (máximo)",
       "Strava: segments per import (max)", INT, 30, lo=5, hi=80, step=5,
       hint_pt="o resto fica para a importação seguinte (limite do Strava: ~100 pedidos a cada 15 min)",
       hint_en="the rest waits for the next import (Strava limit: ~100 requests per 15 min)"),
    _o("strava_import_efforts", "links", "Strava: importar os meus esforços (todos os tempos)",
       "Strava: import my efforts (all times)", BOOL, True,
       hint_pt="precisa de subscrição Strava; sem ela só entra o PR",
       hint_en="needs a Strava subscription; without it only the PR comes in"),
    _o("strava_efforts_max", "links", "Strava: esforços por segmento (máximo)",
       "Strava: efforts per segment (max)", INT, 200, lo=20, hi=1000, step=20,
       hint_pt="cada 200 é um pedido ao Strava",
       hint_en="each 200 is one Strava request"),
    _o("garmin_sync_timeout_s", "links", "Garmin: tempo máximo de uma sincronização",
       "Garmin: sync time limit", INT, 0, lo=0, hi=172800, step=600, unit="s",
       hint_pt="0 = sem limite (o «Todo o histórico» pode levar horas); a sincronização é "
               "interrompida se demorar mais do que isto",
       hint_en="0 = no limit (the full history can take hours); the sync is stopped if it "
               "takes longer than this",
       binds=(("perennia.core.garmin_sync", "SYNC_TIMEOUT_S"),)),
    # ------------------------------------------------------------ análise adhoc
    _o("adhoc_csv_sep", "adhoc", "CSV: separador de valores", "CSV: value separator", CHOICE, ";",
       choices=((";", "; (ponto e vírgula)", "; (semicolon)"), (",", ", (vírgula)", ", (comma)"),
                ("\t", "Tab", "Tab"), ("|", "| (barra)", "| (pipe)")),
       hint_pt="o que se propõe ao exportar (escolhe-se de novo em cada exportação)",
       hint_en="what is proposed when exporting (you can change it on each export)"),
    _o("adhoc_csv_decimal", "adhoc", "CSV: separador decimal", "CSV: decimal separator", CHOICE,
       ".", choices=((".", "«.» ponto", "«.» dot"), (",", "«,» vírgula", "«,» comma")),
       hint_pt="igual ao separador de valores não pode ser: usa-se o ponto",
       hint_en="it cannot equal the value separator: the dot is used then"),
    _o("adhoc_csv_bom", "adhoc", "CSV: UTF-8 com BOM", "CSV: UTF-8 with BOM", BOOL, True,
       hint_pt="o Excel abre bem os acentos", hint_en="Excel opens accents correctly"),
    _o("adhoc_max_categories", "adhoc", "Gráfico: categorias no eixo X", "Chart: X axis categories",
       INT, 15, lo=2, hi=120, step=1,
       hint_pt="as categorias a mais ficam agrupadas em «Outros»",
       hint_en="extra categories are grouped as «Other»"),
    _o("adhoc_max_series", "adhoc", "Gráfico: séries na legenda", "Chart: legend series", INT, 6,
       lo=1, hi=7, step=1,
       hint_pt="as séries a mais ficam agrupadas em «Outros»",
       hint_en="extra series are grouped as «Other»"),
    _o("adhoc_max_points", "adhoc", "Gráfico: pontos na dispersão", "Chart: scatter points", INT,
       400, lo=10, hi=2000, step=50,
       hint_pt="acima disto desenha-se uma amostra", hint_en="above this a sample is drawn"),
    _o("adhoc_bins", "adhoc", "Gráfico: classes do histograma", "Chart: histogram bins", INT, 10,
       lo=2, hi=40, step=1,
       hint_pt="quando o eixo X é um número, agrupa-se em classes",
       hint_en="when the X axis is a number, values are grouped in bins"),
    _o("adhoc_preview_rows", "adhoc", "Dataset: linhas da pré-visualização",
       "Dataset: preview rows", INT, 12, lo=1, hi=16, step=1,
       hint_pt="(o .csv leva sempre todas as linhas)", hint_en="(the .csv always has every row)"),
    _o("adhoc_max_filters", "adhoc", "Filtros por vista", "Filters per view", INT, 6, lo=1,
       hi=10, step=1),
    # ------------------------------------------------------------ agente de IA
    _o("agent_chars_per_token", "agent", "Caracteres por token (estimativa)",
       "Characters per token (estimate)", FLOAT, 3.5, lo=1.5, hi=8.0, step=0.1,
       hint_pt="serve só para estimar os tokens antes de enviar; em português e com JSON "
               "costuma ser ~3,5",
       hint_en="only used to estimate tokens before sending; for Portuguese and JSON it is "
               "usually ~3.5"),
    _o("agent_max_output_tokens", "agent", "Máximo de tokens da resposta",
       "Max response tokens", INT, 1024, lo=64, hi=8192, step=64,
       hint_pt="o limite que se pede ao fornecedor para a resposta",
       hint_en="the limit asked of the provider for the answer"),
    _o("agent_warn_tokens", "agent", "Avisar acima de (tokens)", "Warn above (tokens)", INT,
       8000, lo=500, hi=200000, step=500,
       hint_pt="um pedido maior do que isto mostra um aviso antes de enviar",
       hint_en="a request larger than this shows a warning before sending"),
    _o("agent_price_in_per_mtok", "agent", "Preço por milhão de tokens enviados",
       "Price per million input tokens", FLOAT, 0.0, lo=0.0, hi=1000.0, step=0.25,
       hint_pt="0 = não mostra o custo; vê o preço no site do fornecedor",
       hint_en="0 = no cost shown; see the price on the provider's site"),
    _o("agent_price_out_per_mtok", "agent", "Preço por milhão de tokens da resposta",
       "Price per million output tokens", FLOAT, 0.0, lo=0.0, hi=1000.0, step=0.25),
    _o("agent_currency", "agent", "Moeda do custo", "Cost currency", TEXT, "US$"),
    # (ronda 60) o que vem da API do Strava nunca vai para a IA (sem opção); o ficheiro de
    # exportação do Strava («Transferir os teus dados») não vem da API, mas fica de fora por
    # prudência, a menos que se ligue isto
    _o("agent_strava_export", "agent", "IA: incluir as atividades do ficheiro de exportação "
       "do Strava", "AI: include activities from the Strava export file", BOOL, False,
       hint_pt="o .csv de «Transferir os teus dados» não vem da API, mas é do Strava: "
               "desligado, essas atividades (e os totais que as contam) ficam fora da IA. "
               "Os dados da API do Strava ficam sempre de fora",
       hint_en="the 'Download your data' .csv does not come from the API, but it is Strava's: "
               "off, those activities (and the totals that count them) stay out of the AI. "
               "Strava API data always stays out"),
    # ------------------------------------------------------------ saúde e pressão arterial
    _o("bp_daily_mode", "health", "Pressão arterial: média diária", "Blood pressure: daily mean",
       CHOICE, "periods",
       choices=(("periods", "média das médias dos períodos", "mean of the period means"),
                ("readings", "média de todas as medições", "mean of every reading")),
       hint_pt="«períodos»: manhã e noite pesam o mesmo, mesmo com números de medições diferentes",
       hint_en="'periods': morning and night weigh the same even with different reading counts"),
    _o("bp_discard_first", "health", "Pressão arterial: ignorar a 1.ª medição",
       "Blood pressure: skip the 1st reading", BOOL, False,
       hint_pt="em cada período com 3 ou mais medições, a primeira não conta para a média "
               "(costuma sair mais alta)",
       hint_en="in each period with 3 or more readings, the first is left out of the mean "
               "(it tends to be higher)"),
    _o("bp_high_sys", "health", "Pressão alta: máxima a partir de", "High pressure: systolic from",
       INT, 135, lo=110, hi=180, step=1, unit="mmHg",
       hint_pt="limiar para medições em casa (135/85 é o valor habitual das recomendações)",
       hint_en="threshold for home readings (135/85 is the usual guideline value)"),
    _o("bp_high_dia", "health", "Pressão alta: mínima a partir de",
       "High pressure: diastolic from", INT, 85, lo=60, hi=120, step=1, unit="mmHg"),
    _o("bp_low_sys", "health", "Pressão baixa: máxima abaixo de", "Low pressure: systolic below",
       INT, 90, lo=70, hi=110, step=1, unit="mmHg"),
    _o("bp_low_dia", "health", "Pressão baixa: mínima abaixo de", "Low pressure: diastolic below",
       INT, 60, lo=40, hi=80, step=1, unit="mmHg"),
    _o("bp_crisis_sys", "health", "Pressão muito alta: máxima a partir de",
       "Very high pressure: systolic from", INT, 180, lo=150, hi=220, step=1, unit="mmHg",
       hint_pt="acima disto a Perennia diz para repetires a medição e contactares um médico",
       hint_en="above this Perennia tells you to repeat the reading and contact a doctor"),
    _o("bp_crisis_dia", "health", "Pressão muito alta: mínima a partir de",
       "Very high pressure: diastolic from", INT, 110, lo=95, hi=140, step=1, unit="mmHg"),
    _o("bp_morning_until_h", "health", "Período «manhã» até às", "'Morning' period until",
       INT, 12, lo=6, hi=14, step=1, unit="h",
       hint_pt="a hora da medição sugere o período (podes sempre escolher outro)",
       hint_en="the reading time suggests the period (you can always pick another)"),
    _o("bp_afternoon_until_h", "health", "Período «tarde» até às", "'Afternoon' period until",
       INT, 19, lo=14, hi=22, step=1, unit="h"),
    # ------------------------------------------------------------ medições corporais (ronda 52)
    _o("athlete_height_cm", "health", "Altura", "Height", INT, 0, lo=0, hi=230, step=1,
       unit="cm", hint_pt="para o IMC, a cintura/altura, o FFMI e a fórmula da Marinha (0 = "
       "ainda por dizer)", hint_en="for BMI, waist/height, FFMI and the Navy formula (0 = not "
       "set yet)"),
    _o("body_protocol", "health", "Medições: pregas a medir", "Measurements: skinfolds to take",
       CHOICE, "jp7",
       choices=(("jp3", "Jackson-Pollock 3 pregas", "Jackson-Pollock 3 sites"),
                ("jp7", "Jackson-Pollock 7 pregas", "Jackson-Pollock 7 sites"),
                ("dw4", "Durnin-Womersley 4 pregas", "Durnin-Womersley 4 sites"),
                ("all", "Todas as 9 pregas", "All 9 skinfolds"),
                ("tape", "Só perímetros (fita)", "Girths only (tape)")),
       hint_pt="as pregas que uma medição nova mostra (podes mudar em cada medição)",
       hint_en="the skinfolds a new measurement shows (you can change it each time)"),
    _o("body_reading_mode", "health", "Medições: valor de cada local",
       "Measurements: value of each site", CHOICE, "median",
       choices=(("median", "Mediana das leituras", "Median of the readings"),
                ("mean", "Média das leituras", "Mean of the readings")),
       hint_pt="com 2–3 leituras no mesmo local (com 2, a mediana é a média)",
       hint_en="with 2–3 readings at the same site (with 2, the median is the mean)"),
    _o("body_spread_mm", "health", "Medições: avisar se as leituras diferem mais de",
       "Measurements: warn if readings differ by more than", FLOAT, 2.0, lo=0.5, hi=10.0,
       step=0.5, unit="mm", hint_pt="numa prega, leituras mais afastadas pedem uma 3.ª",
       hint_en="on a skinfold, readings further apart call for a 3rd"),
    _o("body_fat_method", "health", "Medições: fórmula principal da massa gorda",
       "Measurements: main body-fat formula", CHOICE, "auto",
       choices=(("auto", "A melhor disponível (7 → 3 → 4 pregas → Marinha)",
                 "The best available (7 → 3 → 4 sites → Navy)"),
                ("jp7", "Jackson-Pollock 7 pregas", "Jackson-Pollock 7 sites"),
                ("jp3", "Jackson-Pollock 3 pregas", "Jackson-Pollock 3 sites"),
                ("dw4", "Durnin-Womersley 4 pregas", "Durnin-Womersley 4 sites"),
                ("navy", "Marinha dos EUA (perímetros)", "US Navy (girths)")),
       hint_pt="as outras aparecem ao lado, para comparar",
       hint_en="the others show alongside, to compare"),
    _o("body_density_eq", "health", "Medições: da densidade à % de gordura",
       "Measurements: density to body fat %", CHOICE, "siri",
       choices=(("siri", "Siri (1961)", "Siri (1961)"), ("brozek", "Brožek (1963)",
                                                         "Brožek (1963)")),
       hint_pt="as fórmulas das pregas dão a densidade corporal; esta passa-a a %",
       hint_en="the skinfold formulas give body density; this turns it into %"),
    _o("body_cat_male", "health", "Medições: categorias (homem)", "Measurements: categories (man)",
       TEXT, "6/14/18/25", hint_pt="% onde começam Atleta / Em forma / Média / Elevada (abaixo da "
       "1.ª: Essencial). Por omissão, as do ACE", hint_en="% where Athlete / Fit / Average / High "
       "start (below the 1st: Essential). Default: ACE"),
    _o("body_cat_female", "health", "Medições: categorias (mulher)",
       "Measurements: categories (woman)", TEXT, "14/21/25/32",
       hint_pt="% onde começam Atleta / Em forma / Média / Elevada", hint_en="% where Athlete / "
       "Fit / Average / High start"),
    _o("body_whtr_warn", "health", "Medições: cintura/altura a partir de",
       "Measurements: waist/height from", FLOAT, 0.5, lo=0.35, hi=0.7, step=0.01,
       hint_pt="acima disto o Assistente de saúde avisa (a referência habitual é 0,50)",
       hint_en="above this the Health assistant warns (the usual reference is 0.50)"),
    _o("body_weight_days", "health", "Medições: usar o peso do diário até",
       "Measurements: use the log weight up to", INT, 7, lo=0, hi=60, step=1, unit="d",
       hint_pt="uma medição nova traz o último peso do diário com esta idade, no máximo",
       hint_en="a new measurement takes the last log weight at most this old"),
    _o("body_sync_diary", "health", "Medições: passar ao diário", "Measurements: copy to the log",
       BOOL, True, hint_pt="a % de massa gorda, a cintura e o peso de cada medição vão para o "
       "diário (sem apagar o que lá puseste à mão)", hint_en="each measurement's body fat %, "
       "waist and weight go to the log (without replacing what you typed there)"),
    # (ronda 54) alimentação vs a pirâmide de 2026 (Dietary Guidelines for Americans 2025–2030)
    _o("food_window_days", "food", "Pirâmide: período ao abrir", "Pyramid: period when opening",
       CHOICE, "30", choices=(("7", "7 dias", "7 days"), ("14", "14 dias", "14 days"),
                              ("30", "30 dias", "30 days"), ("90", "90 dias", "90 days"),
                              ("365", "1 ano", "1 year")),
       hint_pt="os dias que a comparação com a pirâmide junta (muda-se também no separador)",
       hint_en="the days the pyramid comparison adds up (also changes on the tab)"),
    _o("food_min_days", "food", "Pirâmide: dias com registo para comparar",
       "Pyramid: logged days needed to compare", INT, 5, lo=1, hi=60, step=1, unit="d",
       hint_pt="com menos dias com registo de alimentação no período, mostra as contas mas não "
               "diz abaixo/dentro/acima", hint_en="with fewer food-logged days in the period it "
               "shows the counts but not below/within/above"),
    _o("food_target_protein", "food", "Pirâmide: proteína por dia", "Pyramid: protein a day",
       TEXT, "3-4", hint_pt="porções (vezes) por dia, «3-4» ou «3»; 2026: 3–4 (1,2–1,6 g/kg)",
       hint_en="servings (times) a day, “3-4” or “3”; 2026: 3–4 (1.2–1.6 g/kg)"),
    _o("food_target_dairy", "food", "Pirâmide: laticínios por dia", "Pyramid: dairy a day",
       TEXT, "3", hint_pt="2026: 3 porções (gordos, sem açúcar adicionado)",
       hint_en="2026: 3 servings (full-fat, no added sugar)"),
    _o("food_target_vegetables", "food", "Pirâmide: legumes por dia",
       "Pyramid: vegetables a day", TEXT, "3", hint_pt="2026: 3 porções",
       hint_en="2026: 3 servings"),
    _o("food_target_fruit", "food", "Pirâmide: fruta por dia", "Pyramid: fruit a day", TEXT,
       "2", hint_pt="2026: 2 porções (fruta inteira)", hint_en="2026: 2 servings (whole fruit)"),
    _o("food_target_grains", "food", "Pirâmide: cereais integrais por dia",
       "Pyramid: whole grains a day", TEXT, "2-4", hint_pt="2026: 2–4 porções (antes 4–6)",
       hint_en="2026: 2–4 servings (was 4–6)"),
    _o("food_red_meat_week_max", "food", "Carne vermelha: máximo por semana",
       "Red meat: weekly maximum", INT, 0, lo=0, hi=21, step=1, unit="x",
       hint_pt="0 = sem máximo (a pirâmide de 2026 não dá um); o Fundo Mundial de Pesquisa do "
               "Cancro sugere até ~3 vezes por semana", hint_en="0 = no maximum (the 2026 "
               "pyramid gives none); the World Cancer Research Fund suggests up to ~3 a week"),
    _o("food_limit_sugar_week", "food", "Açúcar adicionado e doces: máximo por semana",
       "Added sugar and sweets: weekly maximum", INT, 0, lo=0, hi=50, step=1, unit="x",
       hint_pt="0 = «o menos possível» (a pirâmide de 2026 não recomenda nenhuma quantidade)",
       hint_en="0 = “as little as possible” (the 2026 pyramid recommends no amount)"),
    _o("food_limit_ultra_week", "food", "Ultraprocessados: máximo por semana",
       "Ultra-processed: weekly maximum", INT, 0, lo=0, hi=50, step=1, unit="x",
       hint_pt="0 = «o menos possível»", hint_en="0 = “as little as possible”"),
    _o("food_limit_refined_week", "food", "Cereais refinados: máximo por semana",
       "Refined grains: weekly maximum", INT, 0, lo=0, hi=50, step=1, unit="x",
       hint_pt="0 = «o menos possível»", hint_en="0 = “as little as possible”"),
    _o("food_limit_alcohol_week", "food", "Álcool (pirâmide): máximo por semana",
       "Alcohol (pyramid): weekly maximum", INT, 0, lo=0, hi=50, step=1, unit="x",
       hint_pt="0 = «menos é melhor» (2026 deixou de dar 1–2 bebidas por dia); o Assistente "
               "de saúde usa o seu próprio máximo", hint_en="0 = “less is better” (2026 dropped "
               "the 1–2 drinks a day); the Health assistant uses its own maximum"),
    # (ronda 55) sugestões de limiares: dos testes e das atividades do último mês
    _o("thr_notify", "thresholds", "Avisar quando há valores novos",
       "Tell me when there are new values", BOOL, True,
       hint_pt="ao voltar ao ecrã inicial ou ao menu de um desporto, uma janela diz o que mudar "
               "(FTP, LTHR, FC máxima, FTP do remo, ritmo de limiar, CSS)",
       hint_en="back on the home screen or a sport menu, a window says what to change"),
    _o("thr_test_days", "thresholds", "Testes: dos últimos", "Tests: from the last",
       INT, 60, lo=7, hi=365, step=1, unit="d",
       hint_pt="só os testes de aptidão feitos neste período dão sugestões (o mais recente conta)",
       hint_en="only fitness tests done in this period give suggestions (the newest counts)"),
    _o("thr_activity_days", "thresholds", "Atividades: dos últimos", "Activities: from the last",
       INT, 30, lo=7, hi=180, step=1, unit="d",
       hint_pt="as sessões da Perennia e as importadas (Garmin, TrainingPeaks) deste período",
       hint_en="Perennia sessions and imported ones (Garmin, TrainingPeaks) in this period"),
    _o("thr_activity_min_min", "thresholds", "Atividades: duração mínima",
       "Activities: minimum length", INT, 20, lo=10, hi=120, step=5, unit="min",
       hint_pt="as sessões mais curtas não contam (um esforço curto não diz nada do limiar)",
       hint_en="shorter sessions don't count (a short effort says nothing about threshold)"),
    _o("thr_min_change_pct", "thresholds", "Mudança mínima (potência e ritmo)",
       "Minimum change (power and pace)", FLOAT, 2.0, lo=0.5, hi=20.0, step=0.5, unit="%",
       hint_pt="abaixo disto não se sugere nada (evita avisos por 1 W)",
       hint_en="below this nothing is suggested (no warnings for 1 W)"),
    _o("thr_min_change_bpm", "thresholds", "Mudança mínima (FC)", "Minimum change (HR)",
       INT, 2, lo=1, hi=20, step=1, unit="bpm"),
    _o("thr_ftp_20min_pct", "thresholds", "FTP: % dos melhores 20 min",
       "FTP: % of the best 20 min", FLOAT, 95.0, lo=80.0, hi=100.0, step=0.5, unit="%",
       hint_pt="a regra do teste de 20 min; com 60 min ou mais conta a média toda (100 %)",
       hint_en="the 20-minute test rule; 60 min or more counts the whole average (100 %)"),
    _o("thr_lthr_20min_pct", "thresholds", "LTHR: % da FC dos melhores 20 min",
       "LTHR: % of the best 20-min HR", FLOAT, 95.0, lo=80.0, hi=100.0, step=0.5, unit="%",
       hint_pt="Joe Friel: a FC média de 20 min no máximo × 95 %",
       hint_en="Joe Friel: average HR of a 20-minute all-out × 95 %"),
    _o("thr_lthr_sports", "thresholds", "LTHR: atividades de", "LTHR: activities from",
       CHOICE, "cycling", choices=(("cycling", "ciclismo", "cycling"),
                                   ("all", "todos os desportos", "all sports")),
       hint_pt="a LTHR é uma só; na corrida a FC costuma ser 5–10 bpm mais alta do que na "
               "bicicleta", hint_en="there is one LTHR; running HR is usually 5–10 bpm higher "
               "than cycling"),
    _o("thr_maxhr_cap", "thresholds", "FC máxima: ignorar acima de",
       "Max HR: ignore above", INT, 220, lo=150, hi=240, step=1, unit="bpm",
       hint_pt="picos do sensor (ótico ou cinta mal molhada) não viram FC máxima",
       hint_en="sensor spikes (optical or a dry strap) don't become max HR"),
    _o("thr_row_2000_pct", "thresholds", "Remo: FTP = % da potência dos 2000 m",
       "Rowing: FTP = % of the 2000 m power", FLOAT, 85.0, lo=70.0, hi=100.0, step=0.5,
       unit="%"),
    _o("thr_row_30min_pct", "thresholds", "Remo: FTP = % da potência dos 30 min",
       "Rowing: FTP = % of the 30-minute power", FLOAT, 95.0, lo=80.0, hi=105.0, step=0.5,
       unit="%"),
    _o("thr_row_test_auto", "thresholds", "Remo: o teste de 2000 m muda logo a FTP",
       "Rowing: the 2000 m test sets the FTP at once", BOOL, False,
       hint_pt="desligado: fica uma sugestão para aceitares (como os outros testes)",
       hint_en="off: it becomes a suggestion for you to accept (like the other tests)"),
    _o("thr_riegel_exp", "thresholds", "Corrida: expoente de Riegel", "Running: Riegel exponent",
       FLOAT, 1.06, lo=1.01, hi=1.15, step=0.01,
       hint_pt="leva o tempo de um teste (1 km, 5 km, Cooper…) ou de uma corrida ao ritmo de "
               "1 hora, o ritmo de limiar", hint_en="turns a test time (1 km, 5 km, Cooper…) or "
               "a run into the 1-hour pace, the threshold pace"),
    _o("claude_req_topbar", "claude", "Botão «Claude» na faixa do topo",
       "«Claude» button on the top bar", BOOL, True,
       hint_pt="o atalho (F6) funciona sempre", hint_en="the shortcut (F6) always works"),
    _o("claude_req_dest", "claude", "Para onde vai o pedido", "Where the request goes",
       CHOICE, "auto", choices=(("auto", "automático", "automatic"),
                                ("claude_code", "Claude Code (aqui)", "Claude Code (here)"),
                                ("folder", "só guardar a pasta", "only save the folder")),
       hint_pt="automático: o Claude Code quando há o comando «claude» e o código do projeto; "
               "senão fica só a pasta em data/out/pedidos",
       hint_en="automatic: Claude Code when the «claude» command and the project code are "
               "here; otherwise only the folder in data/out/pedidos"),
    _o("claude_req_mode", "claude", "O que o Claude Code pode fazer", "What Claude Code may do",
       CHOICE, "edit", choices=(("edit", "alterar o código", "change the code"),
                                ("plan", "só propor (sem alterar)", "only propose (no changes)")),
       hint_pt="alterar: lê e escreve ficheiros do projeto (sem comandos); só propor: lê e "
               "diz o que faria", hint_en="change: reads and writes project files (no "
               "commands); propose: reads and says what it would do"),
    _o("claude_req_screenshot", "claude", "Juntar a imagem do ecrã",
       "Attach the screen image", BOOL, True,
       hint_pt="ecra.png, tirada quando abres o pedido; nunca num ecrã com dados do Strava",
       hint_en="ecra.png, taken when you open the request; never on a screen with Strava data"),
    _o("claude_req_context", "claude", "Juntar o texto do ecrã", "Attach the screen text",
       BOOL, True, hint_pt="as linhas e os valores do ecrã (contexto.json); sem o Strava",
       hint_en="the screen rows and values (contexto.json); without Strava"),
    _o("claude_req_allow_tests", "claude", "Deixar correr os testes",
       "Allow running the tests", BOOL, False,
       hint_pt="só «python -m unittest …» e «python main.py --self-test»; nenhum outro comando",
       hint_en="only «python -m unittest …» and «python main.py --self-test»; no other "
               "command"),
    _o("claude_req_model", "claude", "Modelo (vazio = o do Claude Code)",
       "Model (empty = Claude Code's)", TEXT, "",
       hint_pt="o nome que o «claude --model» aceita (opus, sonnet…)",
       hint_en="the name «claude --model» accepts (opus, sonnet…)"),
    _o("claude_req_effort", "claude", "Esforço", "Effort", CHOICE, "default",
       choices=(("default", "o do Claude Code", "Claude Code's"), ("low", "baixo", "low"),
                ("medium", "médio", "medium"), ("high", "alto", "high"),
                ("xhigh", "muito alto", "extra high"), ("max", "máximo", "max"))),
    _o("claude_req_max_turns", "claude", "Passos no máximo (0 = sem limite)",
       "Maximum steps (0 = no limit)", INT, 0, lo=0, hi=500, step=5,
       hint_pt="cada leitura, procura ou alteração é um passo",
       hint_en="each read, search or edit is a step"),
    _o("claude_req_timeout_min", "claude", "Tempo máximo de cada pedido",
       "Maximum time per request", INT, 30, lo=2, hi=240, step=5, unit="min"),
    _o("claude_req_max_images", "claude", "Imagens anexadas no máximo",
       "Maximum attached images", INT, 5, lo=0, hi=20, step=1,
       hint_pt="as que arrastas para a janela, além da imagem do ecrã",
       hint_en="the ones you drag into the window, besides the screen image"),
    _o("claude_req_max_image_mb", "claude", "Tamanho máximo de cada imagem",
       "Maximum size of each image", FLOAT, 10.0, lo=1.0, hi=50.0, step=1.0, unit="MB"),
    _o("claude_req_cli_path", "claude", "Caminho do comando «claude» (vazio = procura)",
       "Path of the «claude» command (empty = look it up)", TEXT, "",
       hint_pt="vazio: o «claude» que estiver no PATH", hint_en="empty: the «claude» on PATH"),
    _o("claude_req_repo_dir", "claude", "Pasta do projeto (vazio = a da aplicação)",
       "Project folder (empty = the app's)", TEXT, "",
       hint_pt="a pasta com o main.py e perennia/; no executável indica-a para usar o Claude Code",
       hint_en="the folder with main.py and perennia/; set it in the packaged app to use "
               "Claude Code"),
    _o("claude_req_history", "claude", "Conversas guardadas na lista", "Conversations listed",
       INT, 100, lo=10, hi=1000, step=10),
    # ------------------------------------------------------------ (ronda 57) cofre do Obsidian
    _o("vault_dir", "vault", "Pasta do cofre", "Vault folder", TEXT, "",
       hint_pt="a pasta do cofre do Obsidian (ex.: C:\\Users\\eu\\knowledge) · a Perennia escreve só "
               "em <cofre>/Perennia · vazio = não exporta",
       hint_en="the Obsidian vault folder (e.g. C:\\Users\\me\\knowledge) · Perennia only writes in "
               "<vault>/Perennia · empty = no export"),
    _o("vault_server_url", "vault", "Servidor do cofre", "Vault server", TEXT,
       "http://127.0.0.1:8765",
       hint_pt="onde o agente de conhecimento responde (para perguntar ao cofre) — só no teu "
               "computador", hint_en="where the knowledge agent answers (to ask the vault) — your "
               "computer only"),
    _o("vault_auto", "vault", "Exportar depois de cada sessão", "Export after each session",
       BOOL, True, hint_pt="o mês atual e o anterior; «Exportar tudo» (Backups) refaz tudo",
       hint_en="this month and the previous one; «Export everything» (Backups) redoes it all"),
    _o("vault_fit", "vault", "Copiar os .fit", "Copy the .fit files", BOOL, True,
       hint_pt="o .fit original de cada sessão em Perennia/Anexos/fit (o agente deixa-os só no PC)",
       hint_en="each session's original .fit in Perennia/Anexos/fit (the agent keeps them on the "
               "PC only)"),
    _o("vault_health", "vault", "Exportar o diário de saúde", "Export the health log", BOOL, True,
       hint_pt="as métricas de cada dia, a tensão arterial e o peso, por mês, em Perennia/Saúde",
       hint_en="each day's metrics, blood pressure and weight, by month, in Perennia/Saúde"),
    _o("vault_supplements", "vault", "Exportar a suplementação", "Export supplements", BOOL, True,
       hint_pt="dentro do diário de saúde", hint_en="inside the health log"),
    _o("vault_labs", "vault", "Exportar as análises clínicas", "Export lab tests", BOOL, False,
       hint_pt="uma nota por colheita em Perennia/Saúde/Análises · desligado por omissão",
       hint_en="one note per test in Perennia/Saúde/Análises · off by default"),
    _o("health_window_days", "health", "Assistente de saúde: período recente",
       "Health assistant: recent window", INT, 14, lo=3, hi=60, step=1, unit="d",
       hint_pt="os dias mais recentes, que se comparam com o período de base",
       hint_en="the most recent days, compared with the baseline window"),
    _o("health_baseline_days", "health", "Assistente de saúde: período de base",
       "Health assistant: baseline window", INT, 90, lo=14, hi=365, step=1, unit="d"),
    _o("health_sleep_min_h", "health", "Sono: mínimo desejável", "Sleep: desirable minimum",
       FLOAT, 7.0, lo=4.0, hi=10.0, step=0.25, unit="h"),
    _o("health_rhr_rise_bpm", "health", "FC em repouso: subida que merece aviso",
       "Resting HR: rise worth a warning", FLOAT, 5.0, lo=1.0, hi=20.0, step=0.5, unit="bpm",
       hint_pt="média recente acima da de base por este valor",
       hint_en="recent mean above the baseline by this much"),
    _o("health_hrv_drop_pct", "health", "HRV: descida que merece aviso",
       "HRV: drop worth a warning", FLOAT, 15.0, lo=3.0, hi=50.0, step=1.0, unit="%"),
    _o("health_alcohol_week_max", "health", "Bebidas alcoólicas: máximo por semana",
       "Alcoholic drinks: weekly maximum", FLOAT, 7.0, lo=0.0, hi=30.0, step=1.0),
    _o("health_weight_change_pct", "health", "Peso: variação que merece aviso",
       "Weight: change worth a warning", FLOAT, 2.0, lo=0.5, hi=10.0, step=0.5, unit="%",
       hint_pt="diferença entre a média recente e a de base",
       hint_en="difference between the recent and the baseline mean"),
    _o("health_min_days", "health", "Assistente de saúde: dias mínimos de registo",
       "Health assistant: minimum logged days", INT, 3, lo=1, hi=14, step=1, unit="d",
       hint_pt="com menos dias do que isto no período, não tira conclusões sobre a métrica",
       hint_en="with fewer days than this in the window, it draws no conclusion on the metric"),
    _o("health_streak_rest_days", "health", "Dias seguidos de treino que pedem descanso",
       "Training days in a row that call for rest", INT, 10, lo=3, hi=30, step=1, unit="d"),
    _o("health_day_feedback", "health", "Diário: feedback do treino de ontem",
       "Log: feedback on yesterday's training", BOOL, True,
       hint_pt="no topo do diário, um resumo (e a análise offline) das sessões dos dias "
               "anteriores", hint_en="at the top of the log, a summary (and the offline "
               "analysis) of the previous days' sessions"),
    _o("health_feedback_days", "health", "Diário: dias de treino a resumir",
       "Log: days of training to summarise", INT, 1, lo=1, hi=7, step=1, unit="d",
       hint_pt="1 = só o dia anterior ao do diário", hint_en="1 = only the day before the log's"),
    _o("health_catalog_seed", "health", "Saúde: acrescentar as métricas do catálogo",
       "Health: add the catalogue metrics", BOOL, True,
       hint_pt="na primeira abertura cria as perguntas de alimentação, digestão, sono e rotina "
               "(uma só vez; as apagadas ou descontinuadas não voltam)",
       hint_en="on first open creates the food, digestion, sleep and routine questions (once; "
               "deleted or discontinued ones do not come back)"),
    # ------------------------------------------------------------ treinador e assistente
    _o("advisor_coach_mode", "coach", "Treinador: aconselhamento", "Coach: advice from",
       CHOICE, "rules", choices=(("rules", "Regras da Perennia (offline, já funciona)", "Perennia rules (offline, works now)"), ("local", "LLM local (offline, por ligar)", "Local LLM (offline, not connected yet)"), ("online", "Agente online (Claude ligado)", "Online agent (Claude connected)")),
       hint_pt="as regras funcionam sem rede; o agente online envia ao Claude (Anthropic) depois "
               "de confirmares; o LLM local mostra o pedido e os tokens, ainda sem enviar",
       hint_en="the rules work offline; the online agent sends to Claude (Anthropic) after you "
               "confirm; the local LLM shows the request and the tokens, not sending yet"),
    _o("advisor_health_mode", "coach", "Assistente de saúde: aconselhamento",
       "Health assistant: advice from", CHOICE, "rules", choices=(("rules", "Regras da Perennia (offline, já funciona)", "Perennia rules (offline, works now)"), ("local", "LLM local (offline, por ligar)", "Local LLM (offline, not connected yet)"), ("online", "Agente online (Claude ligado)", "Online agent (Claude connected)"))),
    _o("advisor_online_provider", "coach", "Agente online: fornecedor", "Online agent: provider",
       CHOICE, "anthropic",
       choices=(("anthropic", "Claude (Anthropic)", "Claude (Anthropic)"),
                ("openai", "ChatGPT (OpenAI)", "ChatGPT (OpenAI)"),
                ("gemini", "Gemini (Google)", "Gemini (Google)"),
                ("other", "Outro (compatível com OpenAI)", "Other (OpenAI-compatible)")),
       hint_pt="a chave vem SEMPRE de uma variável de ambiente (ver RUN.md); nunca se escreve aqui",
       hint_en="the key ALWAYS comes from an environment variable (see RUN.md); never typed here"),
    _o("advisor_online_model", "coach", "Agente online: modelo", "Online agent: model", TEXT, "",
       hint_pt="o nome do modelo no fornecedor (vazio: o de omissão; no Claude, "
               "claude-opus-5-5; mais barato: claude-sonnet-5-5 ou claude-haiku-5-5)",
       hint_en="the model name at the provider (empty: the default; for Claude, "
               "claude-opus-5-5; cheaper: claude-sonnet-5-5 or claude-haiku-5-5)"),
    _o("advisor_online_max_tokens", "coach", "Agente online: máximo da resposta",
       "Online agent: max response", INT, 8000, lo=1024, hi=16000, step=512, unit="tokens",
       hint_pt="inclui o raciocínio do modelo (o Claude pensa antes de responder): abaixo de "
               "~4000 a resposta pode ficar cortada",
       hint_en="includes the model's reasoning (Claude thinks before answering): below ~4000 "
               "the answer may be cut short"),
    _o("advisor_online_effort", "coach", "Agente online: esforço", "Online agent: effort",
       CHOICE, "medium",
       choices=(("low", "Baixo (mais rápido e barato)", "Low (faster, cheaper)"),
                ("medium", "Médio", "Medium"),
                ("high", "Alto (mais cuidadoso, mais tokens)", "High (more careful, more "
                 "tokens)")),
       hint_pt="quanto o Claude pensa antes de responder (só no Claude)",
       hint_en="how much Claude thinks before answering (Claude only)"),
    _o("advisor_online_fallback", "coach", "Agente online: modelo de recurso",
       "Online agent: fallback model", BOOL, True,
       hint_pt="se o modelo recusar o pedido por segurança, a Anthropic tenta outro modelo na "
               "mesma chamada (só nos modelos que o permitem)",
       hint_en="if the model declines the request for safety, Anthropic tries another model "
               "in the same call (only on models that allow it)"),
    _o("advisor_online_timeout_s", "coach", "Agente online: tempo máximo de espera",
       "Online agent: timeout", INT, 300, lo=30, hi=900, step=30, unit="s",
       hint_pt="quanto tempo espera pela resposta antes de desistir",
       hint_en="how long to wait for the reply before giving up"),
    _o("advisor_local_url", "coach", "LLM local: endereço", "Local LLM: address", TEXT,
       "http://127.0.0.1:11434",
       hint_pt="onde o teu LLM local (Ollama, LM Studio, llama.cpp) escuta — só no teu computador",
       hint_en="where your local LLM (Ollama, LM Studio, llama.cpp) listens — your computer only"),
    _o("advisor_local_model", "coach", "LLM local: modelo", "Local LLM: model", TEXT, "",
       hint_pt="por exemplo «qwen2.5:7b» ou «llama3.1:8b»", hint_en="e.g. 'qwen2.5:7b' or 'llama3.1:8b'"),
    _o("advisor_local_context_tokens", "coach", "LLM local: janela de contexto",
       "Local LLM: context window", INT, 8192, lo=1024, hi=262144, step=1024, unit="tokens",
       hint_pt="um pedido maior do que isto não cabe no modelo local: a Perennia avisa",
       hint_en="a request larger than this does not fit the local model: Perennia warns"),
    _o("coach_live_feedback", "coach", "Construtor: feedback do Treinador ao vivo",
       "Builder: live coach feedback", BOOL, True,
       hint_pt="depois de pedires feedback uma vez, o veredicto atualiza-se enquanto editas",
       hint_en="after you ask for feedback once, the verdict updates while you edit"),
    _o("coach_ramp_max_per_week", "coach", "Subida máxima da forma (CTL) por semana",
       "Maximum fitness (CTL) rise per week", FLOAT, 5.0, lo=1.0, hi=12.0, step=0.5,
       hint_pt="acima disto o Treinador diz que a semana é carga a mais",
       hint_en="above this the coach says the week is too much load"),
    _o("coach_tired_tsb", "coach", "Forma (TSB) abaixo da qual se alivia",
       "Form (TSB) below which to ease off", FLOAT, -20.0, lo=-50.0, hi=0.0, step=1.0),
    _o("coach_overload_tsb", "coach", "Forma (TSB) abaixo da qual se descansa",
       "Form (TSB) below which to rest", FLOAT, -30.0, lo=-70.0, hi=-5.0, step=1.0),
    _o("coach_fresh_tsb", "coach", "Forma (TSB) acima da qual se está fresco",
       "Form (TSB) above which you are fresh", FLOAT, 5.0, lo=-5.0, hi=30.0, step=1.0),
    _o("coach_heavy_factor", "coach", "Treino pesado: vezes a carga habitual",
       "Heavy workout: times the usual load", FLOAT, 1.5, lo=1.1, hi=4.0, step=0.1,
       hint_pt="a carga de um treino a dividir pela carga típica das tuas sessões recentes",
       hint_en="a workout's load divided by the typical load of your recent sessions"),
    _o("coach_very_heavy_factor", "coach", "Treino pesado demais: vezes a carga habitual",
       "Too heavy a workout: times the usual load", FLOAT, 2.2, lo=1.2, hi=6.0, step=0.1),
    _o("coach_history_days", "coach", "Treinador: dias de histórico que conta",
       "Coach: days of history it weighs", INT, 42, lo=14, hi=180, step=1, unit="d"),
    _o("coach_events_days", "coach", "Treinador: eventos que tem em conta (dias à frente)",
       "Coach: events it takes into account (days ahead)", INT, 365, lo=30, hi=1095, step=30,
       unit="d", hint_pt="os eventos com data de todos os desportos (Únicos, resistência, força, "
       "Iron Challenges e Perennia Games com data) até quantos dias à frente",
       hint_en="dated events of every sport (Single, endurance, strength, Iron Challenges and "
       "Perennia Games with a date) up to how many days ahead"),
    _o("coach_taper_days", "coach", "Evento: dias de afinação antes", "Event: taper days before",
       INT, 7, lo=2, hi=21, step=1, unit="d"),
    _o("coach_plan_weeks_max", "coach", "Evento: semanas que vão para o calendário",
       "Event: weeks put on the calendar", INT, 16, lo=1, hi=52, step=1,
       hint_pt="o plano mais comprido do que isto só agenda as primeiras semanas",
       hint_en="a longer plan only schedules the first weeks"),
    _o("coach_weekday_minutes", "coach", "Disponibilidade por omissão: dia de semana",
       "Default availability: weekday", INT, 60, lo=0, hi=300, step=5, unit="min"),
    _o("coach_weekend_minutes", "coach", "Disponibilidade por omissão: dia de fim de semana",
       "Default availability: weekend day", INT, 180, lo=0, hi=600, step=10, unit="min"),
    _o("coach_carbs_g_per_h", "coach", "Evento: hidratos por hora", "Event: carbs per hour",
       INT, 60, lo=20, hi=120, step=5, unit="g",
       hint_pt="para esforços até à duração «evento longo»", hint_en="for efforts up to 'long event'"),
    _o("coach_carbs_long_g_per_h", "coach", "Evento longo: hidratos por hora",
       "Long event: carbs per hour", INT, 80, lo=30, hi=120, step=5, unit="g"),
    _o("coach_long_event_h", "coach", "Evento longo a partir de", "Long event from",
       FLOAT, 2.5, lo=1.0, hi=8.0, step=0.25, unit="h"),
    _o("coach_fluid_ml_per_h", "coach", "Evento: líquidos por hora", "Event: fluids per hour",
       INT, 600, lo=200, hi=1200, step=50, unit="ml"),
    _o("coach_weak_axis_score", "coach", "Longevidade: eixo fraco abaixo de",
       "Longevity: weak axis below", FLOAT, 50.0, lo=10.0, hi=90.0, step=5.0,
       hint_pt="os eixos do índice de longevidade abaixo desta nota entram no caminho proposto",
       hint_en="longevity index axes below this score enter the proposed path"),
    _o("coach_path_weeks", "coach", "Longevidade: duração de cada fase",
       "Longevity: length of each phase", INT, 4, lo=2, hi=12, step=1),
    _o("coach_long_share_pct", "coach", "Evento: treino longo necessário",
       "Event: long session needed", INT, 75, lo=40, hi=100, step=5, unit="%",
       hint_pt="a parte da duração do evento a que o teu treino mais longo deve chegar antes",
       hint_en="the share of the event duration your longest session should reach before"),
    _o("coach_early_start_h", "coach", "Evento: partida «cedo» antes das",
       "Event: 'early' start before", INT, 9, lo=5, hi=11, step=1, unit="h",
       hint_pt="antes desta hora, a refeição que conta é o jantar da véspera",
       hint_en="before this time, the meal that counts is the dinner the day before"),
    _o("coach_z5_max_min", "coach", "Treino: máximo em Z5 ou acima",
       "Workout: maximum in Z5 or above", INT, 30, lo=5, hi=90, step=5, unit="min",
       hint_pt="acima disto o Treinador avisa", hint_en="above this the coach warns"),
    _o("coach_z4_max_min", "coach", "Treino: máximo em Z4", "Workout: maximum in Z4",
       INT, 60, lo=10, hi=180, step=5, unit="min"),
    _o("coach_reps_week_soft_pct", "coach", "Força: progressão exigente (repetições)",
       "Strength: demanding progression (reps)", FLOAT, 6.0, lo=1.0, hi=20.0, step=0.5,
       unit="%",
       hint_pt="subida por semana acima da qual o objetivo passa de «realista» a «exigente»",
       hint_en="weekly rise above which the goal goes from 'realistic' to 'demanding'"),
    _o("coach_reps_week_hard_pct", "coach", "Força: progressão muito ambiciosa (repetições)",
       "Strength: very ambitious progression (reps)", FLOAT, 12.0, lo=2.0, hi=40.0, step=0.5,
       unit="%"),
    _o("coach_load_week_soft_pct", "coach", "Força: progressão exigente (kg)",
       "Strength: demanding progression (kg)", FLOAT, 2.5, lo=0.5, hi=10.0, step=0.5,
       unit="%"),
    _o("coach_load_week_hard_pct", "coach", "Força: progressão muito ambiciosa (kg)",
       "Strength: very ambitious progression (kg)", FLOAT, 5.0, lo=1.0, hi=20.0, step=0.5,
       unit="%"),
    _o("coach_reps_per_min_dense", "coach", "Força: ritmo muito denso",
       "Strength: very dense pace", INT, 30, lo=10, hi=80, step=1, unit="rep/min",
       hint_pt="repetições por minuto (num evento com limite de tempo) que já pedem aviso",
       hint_en="reps per minute (in a time-limited event) that already call for a warning"),
    _o("coach_reps_per_min_max", "coach", "Força: ritmo acima do possível",
       "Strength: pace beyond possible", INT, 45, lo=15, hi=120, step=1, unit="rep/min"),
    # ------------------------------------------------------------ dados e backups
    _o("backup_restore_max_mb", "data", "Backup: tamanho máximo ao repor",
       "Backup: maximum size on restore", INT, 4096, lo=64, hi=1048576, step=256, unit="MB",
       hint_pt="um backup que, descomprimido, passe disto é recusado (defesa contra ficheiros "
               "feitos para encher o disco)",
       hint_en="a backup that, uncompressed, exceeds this is refused (defence against files "
               "built to fill the disk)"),
    # ------------------------------------------------------------ planos de treino
    _o("plan_default_start_kg", "plans", "Carga inicial por omissão",
       "Default starting load", FLOAT, 20.0, lo=0.0, hi=200.0, step=2.5, unit="kg",
       hint_pt="a carga sugerida ao começar um plano quando ainda não há histórico do "
               "exercício (20 kg = a barra vazia)",
       hint_en="the load suggested when starting a plan with no history for the exercise "
               "(20 kg = the empty bar)"),
    _o("plan_round_kg", "plans", "Arredondar as cargas a", "Round loads to", FLOAT, 2.5,
       lo=0.5, hi=10.0, step=0.5, unit="kg",
       hint_pt="o salto mais pequeno que os teus discos permitem",
       hint_en="the smallest jump your plates allow"),
    _o("plan_default_rest_s", "plans", "Descanso por omissão", "Default rest", INT, 120,
       lo=15, hi=600, step=15, unit="s",
       hint_pt="quando o plano não diz o descanso de um exercício",
       hint_en="when the plan does not give an exercise's rest"),
    _o("plan_shift_days", "plans", "«Adiar o que falta»: dias", "'Postpone the rest': days",
       INT, 7, lo=1, hi=28, step=1, unit="d"),
    _o("plan_deload_pct", "plans", "«Baixar tudo»: percentagem", "'Lower everything': percent",
       FLOAT, 10.0, lo=2.5, hi=50.0, step=2.5, unit="%",
       hint_pt="quanto o botão de Recalcular cargas tira a todas as progressões",
       hint_en="how much the Recalculate loads button takes off every progression"),
    _o("plan_import_max_kb", "plans", "Importar plano: tamanho máximo",
       "Import plan: maximum size", INT, 512, lo=16, hi=8192, step=16, unit="kB",
       hint_pt="um ficheiro de plano maior do que isto é recusado",
       hint_en="a plan file larger than this is refused"),
    # ------------------------------------------------------------ desempenho da base de dados
    _o("db_fast_writes", "data", "Base de dados: gravações rápidas", "Database: fast writes",
       BOOL, True,
       hint_pt="«synchronous=NORMAL» (com WAL é seguro contra falhas da aplicação; só uma "
               "quebra de energia pode perder os últimos segundos). Desligado = FULL",
       hint_en="'synchronous=NORMAL' (safe against app crashes with WAL; only a power cut can "
               "lose the last seconds). Off = FULL"),
    _o("db_cache_mb", "data", "Base de dados: cache", "Database: cache", INT, 16, lo=2, hi=512,
       step=2, unit="MB",
       hint_pt="memória que o SQLite usa para páginas lidas (mais = menos leituras do disco)",
       hint_en="memory SQLite uses for pages read (more = fewer disk reads)"),
    # ------------------------------------------------------------ histórico de outras apps
    _o("etl_auto_apply", "workouts", "Histórico: aplicar regras ao importar",
       "History: apply rules on import", BOOL, True,
       hint_pt="depois de importar o histórico (TrainingPeaks, Strava, Garmin Connect) aplicam-se "
               "as regras de normalização às atividades novas",
       hint_en="after importing history (TrainingPeaks, Strava, Garmin Connect) the "
               "normalisation rules are applied to the new activities"),
    _o("etl_use_defaults", "workouts", "Histórico: regras de arranque",
       "History: starter rules", BOOL, True,
       hint_pt="sem ficheiro de regras, usam-se as de arranque (strengthening → Ginásio · Força, "
               "etc.)",
       hint_en="with no rules file, the starter rules are used (strengthening → Gym · Strength, "
               "etc.)"),
    _o("etl_rules_max_kb", "workouts", "Histórico: tamanho máximo das regras",
       "History: maximum rules size", INT, 512, lo=16, hi=8192, step=16, unit="kB",
       hint_pt="um ficheiro de regras maior do que isto é recusado",
       hint_en="a rules file larger than this is refused"),
    # ------------------------------------------------------------ sincronizar por Wi-Fi
    _o("sync_port", "data", "Sincronização Wi-Fi: porta", "Wi-Fi sync: port", INT, 8765,
       lo=1024, hi=65535, step=1,
       hint_pt="a porta TCP em que o destino escuta (a mesma nos dois lados)",
       hint_en="the TCP port the receiver listens on (the same on both sides)"),
    _o("sync_pin_digits", "data", "Sincronização Wi-Fi: dígitos do PIN",
       "Wi-Fi sync: PIN digits", INT, 8, lo=6, hi=12, step=1,
       hint_pt="o PIN do destino é aleatório, de uso único; mais dígitos = mais seguro",
       hint_en="the receiver's PIN is random and single-use; more digits = safer"),
    _o("sync_pin_ttl_s", "data", "Sincronização Wi-Fi: validade do PIN",
       "Wi-Fi sync: PIN validity", INT, 300, lo=30, hi=3600, step=30, unit="s",
       hint_pt="o destino fecha sozinho passado este tempo",
       hint_en="the receiver closes by itself after this time"),
    _o("sync_max_attempts", "data", "Sincronização Wi-Fi: tentativas de PIN",
       "Wi-Fi sync: PIN attempts", INT, 3, lo=1, hi=10, step=1,
       hint_pt="depois de tantos PIN errados o destino fecha",
       hint_en="after this many wrong PINs the receiver closes"),
    _o("sync_timeout_s", "data", "Sincronização Wi-Fi: tempo limite",
       "Wi-Fi sync: timeout", INT, 30, lo=5, hi=600, step=5, unit="s",
       hint_pt="quanto se espera por uma resposta antes de desistir",
       hint_en="how long to wait for a reply before giving up"),
    _o("sync_max_mb", "data", "Sincronização Wi-Fi: tamanho máximo",
       "Wi-Fi sync: maximum size", INT, 1024, lo=16, hi=16384, step=16, unit="MB",
       hint_pt="o pacote maior do que isto não se envia nem se recebe",
       hint_en="a package larger than this is neither sent nor received"),
    _o("sync_lan_only", "data", "Sincronização Wi-Fi: só rede local",
       "Wi-Fi sync: local network only", BOOL, True,
       hint_pt="recusa endereços que não sejam da rede local (192.168…, 10…, 172.16…)",
       hint_en="refuses addresses that are not on the local network (192.168…, 10…, 172.16…)"),
    _o("sync_kdf_iterations", "data", "Sincronização Wi-Fi: custo do PIN",
       "Wi-Fi sync: PIN cost", INT, 200000, lo=10000, hi=2000000, step=10000,
       hint_pt="iterações do PBKDF2 que tornam lento adivinhar o PIN (igual nos dois lados)",
       hint_en="PBKDF2 iterations that make guessing the PIN slow (the same on both sides)"),
    _o("sync_mode", "data", "Sincronização Wi-Fi: modo", "Wi-Fi sync: mode", CHOICE, "merge",
       choices=(("merge", "Juntar (acrescenta o que é novo)", "Merge (adds what is new)"),
                ("replace", "Substituir (o destino fica igual à fonte)",
                 "Replace (the receiver becomes a copy of the source)")),
       hint_pt="como o destino repõe o que recebe",
       hint_en="how the receiver restores what it gets"),
    _o("sync_components", "data", "Sincronização Wi-Fi: componentes",
       "Wi-Fi sync: components", TEXT, "",
       hint_pt="chaves das componentes separadas por vírgulas (ex.: sessoes,saude) · vazio = "
               "todos os dados (sem definições, atalhos, ecrã, aparelhos, ficheiros nem "
               "credenciais)",
       hint_en="component keys separated by commas (e.g. sessoes,saude) · empty = all data "
               "(no settings, shortcuts, screen, devices, files or credentials)"),
    # ------------------------------------------------------------ perfil por desporto
    _o("profile_days", "profile", "Janela dos melhores valores", "Window for best values",
       INT, 180, lo=30, hi=730, step=10, unit="d",
       hint_pt="os melhores esforços (potência, 1RM, tempos) contam-se neste período",
       hint_en="best efforts (power, 1RM, times) are taken from this period"),
    _o("profile_recent_weeks", "profile", "Janela do treino recente", "Recent training window",
       INT, 8, lo=2, hi=26, step=1,
       hint_pt="as séries por semana de cada capacidade contam-se nestas semanas",
       hint_en="weekly sets for each capacity are counted over these weeks"),
    _o("profile_reference", "profile", "Tabela de referência", "Reference table", CHOICE,
       "male", choices=(("male", "homens", "men"), ("female", "mulheres", "women")),
       hint_pt="a tabela de potência por duração com que o ciclismo te compara",
       hint_en="the power-by-duration table cycling compares you against"),
    _o("profile_flat_spread", "profile", "Perfil «completo»: diferença máxima",
       "'All-rounder' profile: maximum gap", FLOAT, 8.0, lo=2.0, hi=30.0, step=1.0,
       hint_pt="se a melhor e a pior duração diferirem menos do que isto (em 100), és um "
               "ciclista completo",
       hint_en="if the best and worst durations differ by less than this (out of 100), you "
               "are an all-rounder"),
    _o("profile_climber_max_kg", "profile", "Trepador: peso até", "Climber: weight up to",
       FLOAT, 68.0, lo=45.0, hi=90.0, step=1.0, unit="kg",
       hint_pt="com o limiar como ponto forte: abaixo deste peso és trepador, acima és "
               "rolador / contrarrelogista",
       hint_en="with threshold as the strong point: below this weight a climber, above it a "
               "rouleur / time trialist"),
    _o("profile_weak_score", "profile", "Capacidade fraca abaixo de", "Weak capacity below",
       FLOAT, 50.0, lo=10.0, hi=90.0, step=5.0),
    _o("profile_squat_bw", "profile", "Agachamento: bom nível", "Squat: good level", FLOAT,
       1.5, lo=0.5, hi=3.5, step=0.05, unit="× peso",
       hint_pt="a 1RM estimada a dividir pelo teu peso que vale 100 pontos",
       hint_en="estimated 1RM divided by your weight that scores 100"),
    _o("profile_deadlift_bw", "profile", "Peso morto: bom nível", "Deadlift: good level",
       FLOAT, 2.0, lo=0.5, hi=4.0, step=0.05, unit="× peso"),
    _o("profile_bench_bw", "profile", "Supino: bom nível", "Bench press: good level", FLOAT,
       1.25, lo=0.3, hi=3.0, step=0.05, unit="× peso"),
    _o("profile_press_bw", "profile", "Press militar: bom nível", "Overhead press: good level",
       FLOAT, 0.75, lo=0.2, hi=2.0, step=0.05, unit="× peso"),
    _o("profile_row_bw", "profile", "Remada: bom nível", "Row: good level", FLOAT, 1.0,
       lo=0.3, hi=2.5, step=0.05, unit="× peso"),
    _o("profile_pullups", "profile", "Elevações: bom nível", "Pull-ups: good level", INT, 12,
       lo=1, hi=50, step=1, unit="rep."),
    _o("profile_pushups", "profile", "Flexões: bom nível", "Push-ups: good level", INT, 40,
       lo=5, hi=150, step=1, unit="rep."),
    _o("profile_dips", "profile", "Fundos: bom nível", "Dips: good level", INT, 15, lo=1,
       hi=60, step=1, unit="rep."),
    _o("profile_hang_s", "profile", "Suspensão na barra: bom nível", "Dead hang: good level",
       INT, 90, lo=15, hi=300, step=5, unit="s"),
    _o("profile_carry_bw", "profile", "Farmer's carry: bom nível", "Farmer's carry: good level",
       FLOAT, 1.0, lo=0.2, hi=2.5, step=0.05, unit="× peso",
       hint_pt="a carga total nas duas mãos a dividir pelo teu peso",
       hint_en="the total load in both hands divided by your weight"),
    _o("profile_plank_s", "profile", "Prancha: bom nível", "Plank: good level", INT, 120,
       lo=20, hi=600, step=10, unit="s"),
    _o("profile_grip_sets", "profile", "Mãos: séries por semana", "Grip: sets per week", INT,
       6, lo=1, hi=40, step=1,
       hint_pt="as séries semanais que valem 100 pontos de treino desta capacidade",
       hint_en="weekly sets that score 100 for training this capacity"),
    _o("profile_tendon_sets", "profile", "Tendões: séries por semana", "Tendons: sets per week",
       INT, 8, lo=1, hi=40, step=1),
    _o("profile_power_sets", "profile", "Explosividade: séries por semana",
       "Explosiveness: sets per week", INT, 8, lo=1, hi=40, step=1),
    _o("profile_mobility_min", "profile", "Mobilidade: minutos por semana",
       "Mobility: minutes per week", INT, 40, lo=5, hi=300, step=5, unit="min"),
    _o("profile_core_sets", "profile", "Tronco: séries por semana", "Core: sets per week", INT,
       8, lo=1, hi=40, step=1),
    _o("profile_strength_sets", "profile", "Força: séries pesadas por semana",
       "Strength: heavy sets per week", INT, 20, lo=2, hi=80, step=1,
       hint_pt="séries de exercícios de força com carga, por semana",
       hint_en="loaded strength-exercise sets per week"),
    _o("profile_conditioning_min", "profile", "Condicionamento: minutos por semana",
       "Conditioning: minutes per week", INT, 30, lo=5, hi=300, step=5, unit="min"),
    _o("profile_measured_weight_pct", "profile", "Peso do que mediste na nota",
       "Weight of what you measured in the score", INT, 60, lo=0, hi=100, step=5, unit="%",
       hint_pt="numa capacidade com medição: esta parte vem do que mediste, o resto do que "
               "treinas", hint_en="in a capacity with a measurement: this share comes from "
               "what you measured, the rest from what you train"),
    _o("profile_balance_pct", "profile", "Desequilíbrio entre padrões abaixo de",
       "Pattern imbalance below", INT, 60, lo=20, hi=95, step=5, unit="%",
       hint_pt="avisa quando as séries de puxar (ou de empurrar) ficam abaixo desta parte das "
               "do padrão oposto", hint_en="warns when pull (or push) sets fall below this "
               "share of the opposite pattern"),
    _o("profile_endurance_keep_pct", "profile", "Perfil de resistência a partir de",
       "Endurance profile from", INT, 92, lo=70, hi=100, step=1, unit="%",
       hint_pt="remo, corrida e natação: a velocidade da melhor sessão longa em % da curta",
       hint_en="rowing, running and swimming: best long session speed as % of the short one"),
    _o("profile_speed_keep_pct", "profile", "Perfil de velocidade até", "Speed profile up to",
       INT, 82, lo=50, hi=95, step=1, unit="%"),
    # ------------------------------------------------------------ aspeto e sessões (ronda 18)
    _o("ui_font_pct", "display", "Tamanho da letra", "Font size", INT, 100, lo=80, hi=150,
       step=5, unit="%",
       hint_pt="tamanho de todo o texto da aplicação (100 % = o de origem); vê-se logo em "
               "Definições → Aspeto e nas sessões",
       hint_en="size of all the application's text (100 % = default); shown at once in "
               "Settings → Look and in the session setup",
       binds=(("perennia.gfx.compat", "FONT_PCT"),)),
    _o("home_tiles_per_row", "display", "Ecrã inicial: cartões por fila",
       "Home screen: tiles per row", INT, 6, lo=4, hi=12, step=1,
       hint_pt="quantos cartões cabem em cada fila do ecrã inicial (a ordem escolhe-se em "
               "Ecrã e idioma → Ordem do menu principal)",
       hint_en="how many tiles fit in each row of the home screen (the order is picked in "
               "Display & language → Main menu order)"),
    _o("block_bar_colors", "display", "Barra do bloco: avisar com cores",
       "Block bar: warn with colours", BOOL, True,
       hint_pt="a barra do bloco passa a amarelo, vermelho e preto quando o bloco está a acabar",
       hint_en="the block bar turns yellow, red and black as the block runs out"),
    _o("block_bar_yellow_pct", "display", "Barra do bloco: amarelo quando falta",
       "Block bar: yellow when left", INT, 25, lo=2, hi=90, step=1, unit="%",
       hint_pt="percentagem do bloco que falta para a barra ficar amarela",
       hint_en="share of the block left when the bar turns yellow"),
    _o("block_bar_red_pct", "display", "Barra do bloco: vermelho quando falta",
       "Block bar: red when left", INT, 10, lo=1, hi=60, step=1, unit="%",
       hint_pt="tem de ser menor do que o do amarelo", hint_en="must be lower than the yellow one"),
    _o("block_bar_black_pct", "display", "Barra do bloco: preto quando falta",
       "Block bar: black when left", INT, 3, lo=0, hi=30, step=1, unit="%",
       hint_pt="os últimos momentos (0 = nunca fica preta); tem de ser menor do que o do vermelho",
       hint_en="the last moments (0 = never black); must be lower than the red one"),
    _o("live_chart_max_series", "display", "Gráfico ao vivo: máximo de métricas",
       "Live chart: most metrics", INT, 3, lo=1, hi=5, step=1,
       hint_pt="quantas linhas o gráfico ao vivo mostra ao mesmo tempo",
       hint_en="how many lines the live chart shows at once"),
    _o("live_chart_points", "display", "Gráfico ao vivo: pontos", "Live chart: points", INT, 90,
       lo=30, hi=240, step=10,
       hint_pt="em quantos pontos se resume a sessão no gráfico (mais = mais pormenor)",
       hint_en="how many points the session is reduced to in the chart (more = more detail)"),
    _o("block_edit_enabled", "sessions", "Alterar o bloco durante a sessão",
       "Change the block during the session", BOOL, True,
       hint_pt="deixa mudar a potência (ERG), a resistência (remo) ou a velocidade e inclinação "
               "(passadeira) a meio de um bloco; o plano fica guardado para comparar",
       hint_en="lets you change power (ERG), resistance (rowing) or speed and incline "
               "(treadmill) mid-block; the plan is kept to compare"),
    _o("block_change_scope", "sessions", "Alteração do bloco vale para", "A block change lasts for",
       CHOICE, "block",
       choices=(("block", "só esse bloco (volta ao plano no seguinte)",
                 "that block only (back to the plan in the next one)"),
                ("session", "até ao fim da sessão", "until the end of the session")),
       hint_pt="a alteração não salta o bloco: só acaba quando termina ou carregas em Saltar",
       hint_en="a change does not skip the block: it ends when it finishes or you press Skip"),
    _o("note_max_chars", "notes", "Notas: tamanho máximo", "Notes: maximum length", INT, 4000,
       lo=200, hi=20000, step=200, unit="car.",
       hint_pt="das notas dos exercícios, dos artigos e dos conceitos do glossário",
       hint_en="of the notes on exercises, items and glossary terms"),
    _o("glossary_term_chars", "notes", "Glossário: tamanho máximo do termo",
       "Glossary: maximum term length", INT, 80, lo=20, hi=200, step=10, unit="car.",
       hint_pt="o nome de um termo do glossário não passa disto",
       hint_en="a glossary term's name is cut at this length"),
    # (ronda 43) a Pista e os Crits do ciclismo
    _o("track_scratch_laps", "track", "Scratch: voltas", "Scratch: laps", INT, 20, lo=5, hi=60,
       step=1, unit="voltas", hint_pt="voltas de 250 m no Scratch (o Omnium tem as suas)",
       hint_en="250 m laps in the Scratch (the Omnium has its own)",
       binds=(("perennia.core.track_games", "SCRATCH_LAPS"),)),
    _o("track_tempo_laps", "track", "Tempo race: voltas", "Tempo race: laps", INT, 20, lo=6,
       hi=60, step=1, unit="voltas", hint_pt="a partir da 5.ª volta, cada volta dá 1 ponto",
       hint_en="from lap 5, each lap gives 1 point",
       binds=(("perennia.core.track_games", "TEMPO_LAPS"),)),
    _o("track_points_laps", "track", "Corrida por pontos: voltas", "Points race: laps", INT, 32,
       lo=8, hi=80, step=8, unit="voltas", hint_pt="um sprint a cada 8 voltas (o último vale o "
       "dobro)", hint_en="a sprint every 8 laps (the last one counts double)",
       binds=(("perennia.core.track_games", "POINTS_LAPS"),)),
    _o("track_crit_laps", "track", "Crit: voltas", "Crit: laps", INT, 20, lo=3, hi=60, step=1,
       unit="voltas", hint_pt="voltas de 1 km com 4 curvas", hint_en="1 km laps with 4 corners",
       binds=(("perennia.core.track_games", "CRIT_LAPS"),)),
    _o("track_crit_corner_kmh", "track", "Crit: velocidade nas curvas",
       "Crit: cornering speed", FLOAT, 32.0, lo=20.0, hi=45.0, step=1.0, unit="km/h",
       hint_pt="nas curvas trava-se até aqui (e sai-se a sprintar)",
       hint_en="you brake down to this in the corners (and sprint out)",
       binds=(("perennia.core.track_games", "CRIT_CORNER_KMH"),)),
    _o("track_crit_indoor_laps", "track", "Crit Indoor: voltas", "Indoor Crit: laps", INT, 8,
       lo=2, hi=30, step=1, unit="voltas", hint_pt="voltas de 1,2 km com 3 rampas curtas",
       hint_en="1.2 km laps with 3 short kickers",
       binds=(("perennia.core.track_games", "CRIT_INDOOR_LAPS"),)),
    # (ronda 45) remo · ERG Adaptativo (ver core/adaptive_erg.py)
    _o("row_adaptive_target_w", "rowadapt", "Potência alvo por omissão",
       "Default target power", INT, 100, lo=30, hi=600, step=5, unit="W",
       hint_pt="a potência que aparece ao preparar uma sessão de ERG Adaptativo",
       hint_en="the power shown when preparing an Adaptive ERG session"),
    _o("row_adaptive_tolerance_pct", "rowadapt", "Tolerância", "Tolerance", FLOAT, 10.0,
       lo=2.0, hi=30.0, step=1.0, unit="%",
       hint_pt="± à volta do alvo em que o nível não muda (também na preparação da sessão)",
       hint_en="± around the target where the level stays (also when preparing the session)",
       binds=(("perennia.core.adaptive_erg", "TOLERANCE_PCT"),)),
    _o("row_adaptive_window_s", "rowadapt", "Média da potência: últimos",
       "Power average: last", INT, 10, lo=3, hi=30, step=1, unit="s",
       hint_pt="decide pela média destes segundos (uma remada fraca não muda nada)",
       hint_en="it decides on the average of these seconds (one weak stroke changes nothing)",
       binds=(("perennia.core.adaptive_erg", "WINDOW_S"),)),
    _o("row_adaptive_hold_s", "rowadapt", "Fora da tolerância durante",
       "Outside the tolerance for", INT, 8, lo=2, hi=60, step=1, unit="s",
       hint_pt="só muda o nível se a média ficar fora da tolerância este tempo seguido",
       hint_en="it only changes the level if the average stays outside for this long",
       binds=(("perennia.core.adaptive_erg", "HOLD_S"),)),
    _o("row_adaptive_settle_s", "rowadapt", "Depois de mudar, esperar",
       "After a change, wait", INT, 20, lo=5, hi=120, step=5, unit="s",
       hint_pt="tempo para a potência acompanhar o nível novo antes de decidir outra vez",
       hint_en="time for the power to follow the new level before deciding again",
       binds=(("perennia.core.adaptive_erg", "SETTLE_S"),)),
    _o("row_adaptive_step", "rowadapt", "Níveis por mudança", "Levels per change", INT, 1,
       lo=1, hi=3, step=1, unit="",
       hint_pt="quantos níveis sobe ou desce de cada vez",
       hint_en="how many levels it goes up or down each time",
       binds=(("perennia.core.adaptive_erg", "LEVEL_STEP"),)),
    _o("row_adaptive_learn", "rowadapt", "Aprender o nível de cada alvo",
       "Learn the level for each target", BOOL, True,
       hint_pt="a sessão seguinte com o mesmo alvo começa no nível que serviu da última vez",
       hint_en="the next session with the same target starts at the level that worked last "
               "time",
       binds=(("perennia.core.adaptive_erg", "LEARN"),)),
    # (ronda 45) Iron Challenges e Perennia Games (ver core/stages.py, iron.py, pgames.py)
    _o("iron_default_stages", "events", "Etapas por omissão (N iguais)",
       "Default stages (N equal)", INT, 10, lo=1, hi=60, step=1, unit="",
       hint_pt="quantas etapas iguais aparecem ao criar um Iron Challenge",
       hint_en="how many equal stages are offered when creating an Iron Challenge"),
    _o("iron_default_stage_km", "events", "Etapa de X em X km: por omissão",
       "Every X km: default", INT, 100, lo=1, hi=300, step=1, unit="km",
       hint_pt="o comprimento proposto quando se parte a rota de X em X km",
       hint_en="the length offered when cutting the route every X km"),
    _o("stage_done_pct", "events", "Uma etapa conta como feita com", "A stage counts as done at",
       FLOAT, 95.0, lo=50.0, hi=100.0, step=1.0, unit="%",
       hint_pt="da distância da etapa (ou a rota até ao fim)",
       hint_en="of the stage distance (or the route to the end)",
       binds=(("perennia.core.stages", "DONE_PCT"),)),
    _o("stage_min_km", "events", "Etapa mais curta", "Shortest stage", FLOAT, 1.0,
       lo=0.2, hi=50.0, step=0.1, unit="km",
       hint_pt="nenhuma etapa fica com menos do que isto",
       hint_en="no stage is shorter than this",
       binds=(("perennia.core.stages", "MIN_STAGE_KM"),)),
    _o("stage_max", "events", "Máximo de etapas", "Most stages", INT, 60, lo=2, hi=200, step=1,
       unit="", hint_pt="por Iron Challenge ou por .gpx de um evento",
       hint_en="per Iron Challenge or per event .gpx",
       binds=(("perennia.core.stages", "MAX_STAGES"),)),
    # (ronda 46) o separador GPX do ciclismo e da corrida (ver ui/gpx_screens.py)
    _o("gpx_map_points", "gpx", "Mapa: pontos do traçado", "Map: trace points", INT, 300,
       lo=50, hi=2000, step=50, unit="",
       hint_pt="quantos pontos do .gpx desenham o mapa ao lado da lista (mais = mais fino, "
       "mais lento num .gpx enorme)", hint_en="how many .gpx points draw the map next to the "
       "list (more = finer, slower on a huge .gpx)"),
    _o("gpx_list_pct", "gpx", "Largura da lista", "List width", INT, 48, lo=30, hi=70, step=2,
       unit="%", hint_pt="o resto é o painel com o perfil, o mapa e as contas do .gpx",
       hint_en="the rest is the panel with the profile, the map and the .gpx numbers"),
    _o("gpx_goal_step_min", "gpx", "Objetivo de tempo: de quanto em quanto",
       "Time goal: in steps of", INT, 5, lo=1, hi=60, step=1, unit="min",
       hint_pt="os tempos que a lista do objetivo propõe (completar em X tempo)",
       hint_en="the times the goal list offers (finish within X time)"),
    _o("gpx_goal_max_h", "gpx", "Objetivo de tempo: até", "Time goal: up to", INT, 48,
       lo=2, hi=200, step=1, unit="h",
       hint_pt="o tempo mais longo que a lista do objetivo propõe",
       hint_en="the longest time the goal list offers"),
    # (ronda 58) ver um segmento ou uma rota como no VeloViewer (ui/segment_view_screens.py)
    _o("segview_step_m", "segview", "Passo das contas", "Calculation step", INT, 10,
       lo=2, hi=100, step=1, unit="m",
       hint_pt="o percurso é medido em pontos a esta distância (menos = mais fino; uma rota "
       "enorme usa um passo maior sozinha)", hint_en="the course is measured at points this "
       "far apart (less = finer; a huge route uses a bigger step on its own)"),
    _o("segview_smooth_m", "segview", "Suavizar a altitude em", "Smooth the altitude over",
       INT, 40, lo=0, hi=500, step=10, unit="m",
       hint_pt="média móvel da altitude do .gpx (0 = sem suavizar); tira os picos falsos das "
       "inclinações máximas", hint_en="moving average of the .gpx altitude (0 = none); removes "
       "false spikes from the maximum gradients"),
    _o("segview_bands", "segview", "Faixas de inclinação (%)", "Gradient bands (%)", TEXT,
       "-4,0,3,6,9,12", hint_pt="os limites separados por vírgulas: as cores do perfil, do mapa "
       "e do 3D e a distribuição das inclinações", hint_en="the limits separated by commas: the "
       "colours of the profile, map and 3D and the gradient distribution"),
    _o("segview_windows", "segview", "Inclinação máxima em (m)", "Maximum gradient over (m)",
       TEXT, "100,500,1000", hint_pt="até 4 janelas, separadas por vírgulas",
       hint_en="up to 4 windows, separated by commas"),
    _o("segview_exag", "segview", "3D: exagero da altitude", "3D: altitude exaggeration",
       CHOICE, "auto", choices=(("auto", "automático", "automatic"), ("1", "1× (real)", "1× (real)"),
                                ("2", "2×", "2×"), ("3", "3×", "3×"), ("5", "5×", "5×"),
                                ("10", "10×", "10×"), ("20", "20×", "20×")),
       hint_pt="automático: o relevo ocupa cerca de um terço da altura do painel",
       hint_en="automatic: the relief fills about a third of the panel height"),
    _o("segview_yaw", "segview", "3D: rotação inicial", "3D: initial rotation", INT, 30,
       lo=0, hi=345, step=15, unit="°",
       hint_pt="muda-se no ecrã (lista ou arrastando o 3D)",
       hint_en="change it on the screen (list or by dragging the 3D)"),
    _o("segview_pitch", "segview", "3D: inclinação da câmara", "3D: camera tilt", INT, 35,
       lo=10, hi=80, step=5, unit="°"),
    _o("segview_top", "segview", "Painel de cima", "Top panel", CHOICE, "both",
       choices=(("both", "mapa e 3D", "map and 3D"), ("map", "só o mapa", "map only"),
                ("3d", "só o 3D", "3D only"))),
    _o("segview_frame", "segview", "Um segmento mostra", "A segment shows", CHOICE, "segment",
       choices=(("segment", "o segmento", "the segment"),
                ("route", "a rota inteira (com o segmento marcado)",
                 "the whole route (segment highlighted)"))),
    _o("segview_pick_m", "segview", "Listas de início e fim: de quanto em quanto",
       "Start and end lists: in steps of", INT, 100, lo=10, hi=5000, step=10, unit="m",
       hint_pt="o corte também se faz arrastando o rato no perfil",
       hint_en="you can also cut by dragging the mouse on the profile"),
    _o("segview_label_px", "segview", "Perfil: espaço de cada etiqueta de inclinação",
       "Profile: room for each gradient label", INT, 46, lo=24, hi=160, step=2, unit="px",
       hint_pt="menos = mais etiquetas (de 100 m, 250 m, 500 m, 1 km… conforme cabem)",
       hint_en="less = more labels (every 100 m, 250 m, 500 m, 1 km… as they fit)"),
    _o("segview_list_pct", "segview", "Largura da lista", "List width", INT, 34, lo=24, hi=60,
       step=2, unit="%", hint_pt="o resto é o mapa, o 3D e a altimetria",
       hint_en="the rest is the map, the 3D and the profile"),
    _o("segview_map_marks", "segview", "Mapa: marcas de km", "Map: km marks", CHOICE, "auto",
       choices=(("auto", "automático", "automatic"), ("off", "sem marcas", "none"),
                ("1", "cada km", "every km"), ("5", "cada 5 km", "every 5 km"),
                ("10", "cada 10 km", "every 10 km"))),
    # (ronda 59) o tradutor de treinos: texto corrido ou por pontos → treino do ginásio
    # (core/workout_translator.py, ui/workout_translator_screens.py)
    _o("translator_sets", "translator", "Séries quando o texto não diz",
       "Sets when the text doesn't say", INT, 3, lo=1, hi=20, step=1,
       hint_pt="«Supino 10 reps» fica com estas séries",
       hint_en="“Bench press 10 reps” gets this many sets"),
    _o("translator_reps", "translator", "Repetições quando o texto não diz",
       "Reps when the text doesn't say", INT, 10, lo=1, hi=100, step=1,
       hint_pt="«Supino 3 séries» fica com estas repetições",
       hint_en="“Bench press 3 sets” gets this many reps"),
    _o("translator_rest_s", "translator", "Descanso entre séries quando o texto não diz",
       "Rest between sets when the text doesn't say", INT, 90, lo=0, hi=600, step=15,
       unit="s"),
    _o("translator_superset_rest_s", "translator", "Superset: descanso no fim de cada volta",
       "Superset: rest after each round", INT, 90, lo=0, hi=600, step=15, unit="s",
       hint_pt="entre os exercícios do superset não há descanso (salvo se o texto disser)",
       hint_en="no rest between the superset's exercises (unless the text says)"),
    _o("translator_round_rest_s", "translator", "Circuito: descanso no fim de cada volta",
       "Circuit: rest after each round", INT, 90, lo=0, hi=900, step=15, unit="s"),
    _o("translator_range", "translator", "Repetições num intervalo («8-10»)",
       "Reps in a range (“8-10”)", CHOICE, "low",
       choices=(("low", "o mínimo (8)", "the lowest (8)"), ("mid", "o meio (9)", "the middle (9)"),
                ("high", "o máximo (10)", "the highest (10)")),
       hint_pt="o intervalo fica escrito nas notas do exercício",
       hint_en="the range is kept in the exercise notes"),
    _o("translator_create_missing", "translator", "Criar os exercícios que não existem",
       "Create the exercises that don't exist", BOOL, True,
       hint_pt="na modalidade do treino, com o material que o nome refere; desligado, esses "
       "exercícios ficam nas linhas por perceber", hint_en="in the workout's modality, with the "
       "equipment the name mentions; off, those exercises go to the lines not understood"),
    _o("translator_unknown_to_notes", "translator", "Linhas por perceber vão para as instruções",
       "Lines not understood go to the instructions", BOOL, True,
       hint_pt="nada do texto se perde (na resistência, vão para a descrição do treino)",
       hint_en="nothing in the text is lost (in endurance, they go to the workout description)"),
    _o("translator_split_days", "translator", "«Dia 1», «Treino A»… são treinos à parte",
       "“Day 1”, “Workout A”… are separate workouts", BOOL, True,
       hint_pt="desligado, fica tudo num treino só", hint_en="off, it all becomes one workout"),
    _o("translator_max_chars", "translator", "Tamanho máximo do texto", "Maximum text length",
       INT, 8000, lo=500, hi=40000, step=500, unit="car.",
       hint_pt="o resto do texto é ignorado (com aviso)",
       hint_en="the rest of the text is ignored (with a warning)"),
    _o("translator_aliases", "translator", "Sinónimos de exercícios", "Exercise synonyms", TEXT,
       "", hint_pt="«nome=exercício; nome=exercício» (ex.: «bulgaro=Agachamento búlgaro»); "
       "juntam-se aos que já vêm (inglês e do Brasil)", hint_en="“name=exercise; name=exercise” "
       "(e.g. “db press=Supino com halteres”); added to the built-in ones (English and "
       "Brazilian Portuguese)"),
    # (ronda 61) o tradutor de treinos de resistência: texto → blocos do construtor
    # (core/endurance_translator.py, ui/endurance_translator_screens.py); o tamanho máximo,
    # os «Dia 1» e as linhas por perceber são as opções de cima
    _o("translator_end_warmup_pct", "translator_end", "Aquecimento sem alvo",
       "Warm-up without a target", INT, 60, lo=30, hi=90, step=5, unit="%",
       hint_pt="% do limiar (FTP, ritmo de limiar, CSS) quando o texto só diz «10 min de "
       "aquecimento»", hint_en="% of threshold (FTP, threshold pace, CSS) when the text only "
       "says “10 min warm-up”"),
    _o("translator_end_cooldown_pct", "translator_end", "Retorno à calma sem alvo",
       "Cool-down without a target", INT, 55, lo=30, hi=90, step=5, unit="%"),
    _o("translator_end_rest_pct", "translator_end", "Recuperação sem alvo",
       "Recovery without a target", INT, 50, lo=20, hi=80, step=5, unit="%",
       hint_pt="«rec 3 min», «/ 90 s», «parado»", hint_en="“rec 3 min”, “/ 90 s”, “easy”"),
    _o("translator_end_work_pct", "translator_end", "Trabalho sem alvo",
       "Work without a target", INT, 75, lo=30, hi=130, step=5, unit="%",
       hint_pt="um bloco com duração mas sem alvo nem palavra («fartlek 30 min»)",
       hint_en="a block with a duration but no target or word (“fartlek 30 min”)"),
    _o("translator_end_zone_point", "translator_end", "Uma zona («Z3») fica",
       "A zone (“Z3”) becomes", CHOICE, "mid",
       choices=(("mid", "o meio da zona", "the middle of the zone"),
                ("low", "o início da zona", "the start of the zone"),
                ("high", "o fim da zona", "the end of the zone"))),
    _o("translator_end_range", "translator_end", "Um intervalo («90-95 %») fica",
       "A range (“90-95 %”) becomes", CHOICE, "mid",
       choices=(("mid", "o meio, com a tolerância", "the middle, with the tolerance"),
                ("low", "o mínimo", "the lowest"), ("high", "o máximo", "the highest")),
       hint_pt="«de 55 % a 75 %», «55→75 %» e «rampa» são sempre rampas",
       hint_en="“from 55 % to 75 %”, “55→75 %” and “ramp” are always ramps"),
    _o("translator_end_warm_ramp", "translator_end",
       "No aquecimento e no retorno, um intervalo é uma rampa",
       "In the warm-up and cool-down, a range is a ramp", BOOL, True,
       hint_pt="«Aquecimento 10 min 50-75 %» sobe dos 50 aos 75 %",
       hint_en="“Warm-up 10 min 50-75 %” climbs from 50 to 75 %"),
    _o("translator_end_last_rest", "translator_end",
       "Recuperação também depois da última repetição",
       "Recovery after the last repeat too", BOOL, False,
       hint_pt="«5x4 min rec 3 min»: desligado são 4 recuperações; ligado são 5",
       hint_en="“5x4 min rec 3 min”: off gives 4 recoveries; on gives 5"),
    _o("translator_end_guess_sport", "translator_end", "Adivinhar o desporto pelo texto",
       "Guess the sport from the text", BOOL, True,
       hint_pt="«FTP» e «rpm» → ciclismo, «/km» → corrida, «/100 m» → natação, «/500 m» e "
       "«spm» → remo (só se oferece: o desporto escolhe-se na lista)",
       hint_en="“FTP” and “rpm” → cycling, “/km” → running, “/100 m” → swimming, “/500 m” and "
       "“spm” → rowing (only offered: the sport is picked in the list)"),
    _o("translator_end_max_blocks", "translator_end", "Máximo de blocos por treino",
       "Maximum blocks per workout", INT, 300, lo=20, hi=2000, step=20,
       hint_pt="depois de desdobrar as repetições; o resto fica de fora (com aviso)",
       hint_en="after unfolding the repeats; the rest is left out (with a warning)"),
    _o("translator_end_words", "translator_end", "Palavras de intensidade",
       "Intensity words", TEXT, "",
       hint_pt="«palavra=%; palavra=%-%; palavra=livre» (ex.: «fartlek=85; progressivo=60-90; "
       "passeio=livre»); juntam-se às que já vêm («fácil», «limiar», «VO2», «sprint»…)",
       hint_en="“word=%; word=%-%; word=free” (e.g. “fartlek=85; progressive=60-90; "
       "spin=free”); added to the built-in ones (“easy”, “threshold”, “VO2”, “sprint”…)"),
    _o("fit_match_tolerance_s", "links", "Garmin: ligar o .fit à atividade pela hora (±)",
       "Garmin: match the .fit to the activity by time (±)", INT, 120, lo=10, hi=900, step=10,
       unit="s",
       hint_pt="os .fit dos treinos virtuais (Zwift, MyWhoosh…) vêm com o nome original, sem o "
               "número da atividade: ligam-se pela hora de início, com esta folga",
       hint_en="virtual rides' .fit files (Zwift, MyWhoosh…) keep their original name, without "
               "the activity number: they are matched by start time, with this margin"),
    _o("garmin_intraday", "daychart", "Garmin: trazer as séries do dia",
       "Garmin: bring the day series", BOOL, True,
       hint_pt="ao sincronizar: as fases do sono, o stress, a FC e a HRV com hora, para o "
               "gráfico do dia (a Body Battery só tem os valores do dia)",
       hint_en="when syncing: sleep stages, stress, HR and HRV with their time, for the day "
               "chart (Body Battery only has the day's values)"),
    _o("garmin_intraday_days", "daychart", "Séries do dia: guardar os últimos",
       "Day series: keep the last", INT, 365, lo=0, hi=3650, step=30, unit="dias",
       hint_pt="0 = todos (a FC ao minuto ocupa ~1 MB por mês)",
       hint_en="0 = all (minute HR takes ~1 MB a month)"),
    _o("day_chart_start_h", "daychart", "O gráfico do dia começa às",
       "The day chart starts at", INT, 0, lo=0, hi=23, step=1, unit="h",
       hint_pt="0 = o dia de calendário; das 12 h em diante começa na véspera (18 = das 18 h da "
               "véspera às 18 h, com a noite inteira)",
       hint_en="0 = the calendar day; from 12 h on it starts the day before (18 = from 18:00 the "
               "day before to 18:00, with the whole night)"),
    _o("day_stress_low", "daychart", "Stress: baixo a partir de", "Stress: low from", INT, 26,
       lo=1, hi=99, step=1, unit="",
       hint_pt="abaixo disto é descanso (azul); a escala do Garmin: 0–25 descanso",
       hint_en="below this is rest (blue); Garmin's scale: 0–25 rest"),
    _o("day_stress_mid", "daychart", "Stress: médio a partir de", "Stress: medium from", INT, 51,
       lo=2, hi=99, step=1, unit="", hint_pt="Garmin: 26–50 baixo", hint_en="Garmin: 26–50 low"),
    _o("day_stress_high", "daychart", "Stress: alto a partir de", "Stress: high from", INT, 76,
       lo=3, hi=100, step=1, unit="", hint_pt="Garmin: 51–75 médio, 76–100 alto",
       hint_en="Garmin: 51–75 medium, 76–100 high"),
    _o("key_repeat_delay_ms", "notes", "Teclado: Backspace carregado começa a repetir ao fim de",
       "Keyboard: held Backspace starts repeating after", INT, 450, lo=150, hi=1500, step=50,
       unit="ms", hint_pt="ao escrever, manter o Backspace carregado apaga seguido (como num "
       "editor de texto) depois deste tempo", hint_en="while typing, holding Backspace keeps "
       "deleting (as in a text editor) after this time",
       binds=(("perennia.ui.app", "KEY_REPEAT_DELAY_MS"),)),
    _o("key_repeat_rate_ms", "notes", "Teclado: Backspace carregado apaga um carácter a cada",
       "Keyboard: held Backspace deletes one character every", INT, 35, lo=10, hi=200, step=5,
       unit="ms", hint_pt="a velocidade com que se apaga com o Backspace carregado",
       hint_en="how fast a held Backspace deletes",
       binds=(("perennia.ui.app", "KEY_REPEAT_RATE_MS"),)),
    _o("mouse_back_button", "notes", "Botões laterais do rato voltam atrás",
       "Mouse side buttons go back", BOOL, True,
       hint_pt="o botão de «recuar» do rato faz o mesmo que Esc (e o de «avançar» também, se "
               "estiver ligado em baixo)",
       hint_en="the mouse «back» button does what Esc does"),
    _o("mouse_forward_button", "notes", "Botão «avançar» do rato também volta",
       "Mouse «forward» button also goes back", BOOL, False,
       hint_pt="por omissão só o «recuar» volta; liga isto se o teu rato tem o par trocado",
       hint_en="by default only «back» goes back; turn this on if your mouse has them swapped"),
    _o("health_respect_source", "links", "Saúde: respeitar a Fonte dos indicadores",
       "Health: respect the indicators' source", BOOL, True,
       hint_pt="uma importação não substitui um valor que já lá está de outra origem quando a "
               "Fonte do indicador não é a dela; desligado, a última a gravar ganha",
       hint_en="an import does not replace a value already there from another origin when the "
               "indicator's source is not its own; off, the last write wins"),
    _o("garmin_log_line_chars", "links", "Sincronização: tamanho de cada linha do relato",
       "Sync: length of each report line", INT, 300, lo=60, hi=1000, step=20, unit="car.",
       hint_pt="as linhas do GarminDB mais compridas do que isto são cortadas no ecrã",
       hint_en="GarminDB lines longer than this are cut on screen"),
    _o("garmin_log_lines", "links", "Sincronização: linhas do relato", "Sync: report lines",
       INT, 14, lo=4, hi=60, step=2,
       hint_pt="quantas linhas do que o GarminDB vai dizendo se mostram no ecrã",
       hint_en="how many lines of what GarminDB says are shown on screen"),
    # ------------------------------------------------------------ segment pace e kom
    _o("seg_pace_erg", "pace", "Segment Pace: ERG ligado", "Segment Pace: ERG on", BOOL, True,
       hint_pt="ligado: o rolo põe os watts da secção; desligado: segues o sinal da guia "
               "(vale ao abrir a preparação; podes mudar em cada sessão)",
       hint_en="on: the trainer sets the section's watts; off: you follow the guide's sign "
               "(applies when the setup opens; you can change it per session)"),
    _o("seg_lead_in_m", "pace", "Entrada antes do segmento", "Lead-in before the segment",
       INT, 500, lo=0, hi=5000, step=100, unit="m",
       hint_pt="a sessão começa tantos metros antes do início do segmento (0 = parte do "
               "início, parado)",
       hint_en="the session starts this many metres before the segment start (0 = start "
               "from the line, standing)",
       binds=(("perennia.core.segment_pace", "LEAD_IN_M"),)),
    _o("seg_pace_variation_pct", "pace", "Segment Pace: variação dos watts",
       "Segment Pace: watts variation", FLOAT, 20.0, lo=0.0, hi=50.0, step=1.0, unit="± %",
       hint_pt="quanto os watts de cada secção se afastam da média (mais nas partes duras, "
               "menos nas fáceis); 0 = potência igual",
       hint_en="how far each section's watts move from the average (more on hard parts, "
               "less on easy ones); 0 = even power",
       binds=(("perennia.core.segment_pace", "VARIATION_PCT"),)),
    _o("seg_pace_floor_pct", "pace", "Segment Pace: mínimo (descidas)",
       "Segment Pace: floor (descents)", FLOAT, 50.0, lo=10.0, hi=100.0, step=5.0,
       unit="% da média",
       hint_pt="nenhuma secção pede menos do que isto (nas descidas recuperas, sem parar)",
       hint_en="no section asks for less than this (you recover on descents, without "
               "stopping)",
       binds=(("perennia.core.segment_pace", "FLOOR_PCT"),)),
    _o("seg_pace_replan", "pace", "Segment Pace: recalcular se te atrasas",
       "Segment Pace: replan when behind", BOOL, True,
       hint_pt="ao entrar numa secção nova, os watts das que faltam são recalculados para "
               "ainda chegares ao alvo",
       hint_en="on entering a new section, the watts of the remaining ones are recalculated "
               "so you can still hit the target",
       binds=(("perennia.core.segment_pace", "REPLAN"),)),
    _o("seg_virtual_tail_m", "pace", "Segmentos sem rota: estrada depois do fim",
       "Segments without a route: road after the end", INT, 500, lo=100, hi=5000, step=100,
       unit="m",
       hint_pt="um segmento da biblioteca sem rota ligada joga-se num percurso feito só com ele "
               "(o traçado, com a inclinação média); isto é a estrada que se acrescenta depois do fim",
       hint_en="a library segment with no linked route is ridden on a course made of just that "
               "segment (its path at its average gradient); this is the road added after the end",
       binds=(("perennia.core.segment_pace", "VIRTUAL_TAIL_M"),)),
    _o("seg_pace_tol_pct", "pace", "Segment Pace: tolerância do alvo",
       "Segment Pace: target tolerance", FLOAT, 1.0, lo=0.1, hi=10.0, step=0.1, unit="%",
       hint_pt="chegar até esta % acima do tempo alvo conta como cumprido",
       hint_en="finishing up to this % over the target time counts as met",
       binds=(("perennia.core.segment_pace", "TOL_PCT"),)),
    _o("seg_section_min_m", "pace", "Secções: comprimento mínimo", "Sections: minimum length",
       INT, 250, lo=100, hi=2000, step=50, unit="m",
       hint_pt="o segmento parte-se em secções de inclinação parecida, nunca mais curtas "
               "que isto",
       hint_en="the segment is split into sections of similar gradient, never shorter than "
               "this",
       binds=(("perennia.core.segment_pace", "SECTION_MIN_M"),)),
    _o("seg_section_max_m", "pace", "Secções: comprimento máximo", "Sections: maximum length",
       INT, 1000, lo=250, hi=10000, step=250, unit="m",
       hint_pt="uma secção mais comprida parte-se (para os watts não ficarem iguais "
               "durante quilómetros)",
       hint_en="a longer section is split (so the watts do not stay the same for "
               "kilometres)",
       binds=(("perennia.core.segment_pace", "SECTION_MAX_M"),)),
    _o("seg_section_grade_tol_pct", "pace", "Secções: mudança de inclinação",
       "Sections: gradient change", FLOAT, 1.5, lo=0.5, hi=6.0, step=0.5, unit="%",
       hint_pt="uma mudança de inclinação desta ordem abre uma secção nova",
       hint_en="a gradient change of this size opens a new section",
       binds=(("perennia.core.segment_pace", "GRADE_TOL_PCT"),)),
    _o("seg_grade_ref_pct", "pace", "Variação: diferença de inclinação de referência",
       "Variation: reference gradient difference", FLOAT, 4.0, lo=1.0, hi=12.0, step=0.5,
       unit="%",
       hint_pt="uma secção que se afasta tanto da inclinação média leva a variação toda",
       hint_en="a section this far from the average gradient gets the full variation",
       binds=(("perennia.core.segment_pace", "GRADE_REF_PCT"),)),
    _o("seg_hard_pct", "pace", "Viabilidade: «no limite» a partir de",
       "Feasibility: “at your limit” from", FLOAT, 95.0, lo=70.0, hi=100.0, step=1.0,
       unit="% da capacidade",
       hint_pt="a partir desta % do teu máximo estimado para a duração, o alvo avisa que é "
               "no limite",
       hint_en="from this % of your estimated maximum for the duration, the target warns it "
               "is at your limit",
       binds=(("perennia.core.segment_pace", "HARD_PCT"),)),
)

BY_KEY: dict[str, Opt] = {o.key: o for o in OPTIONS}


# --------------------------------------------------------------------------- valores


def coerce(opt: Opt, value: Any) -> Any:
    """O valor dentro do tipo e dos limites da opção (um valor estragado volta ao de omissão)."""
    try:
        if opt.kind == BOOL:
            return bool(value)
        if opt.kind == CHOICE:
            ok = [c[0] for c in opt.choices]
            return value if value in ok else opt.default
        if opt.kind == TEXT:
            return str(value if value is not None else opt.default)[:200]
        v = float(value)
        if v != v:                                            # NaN
            return opt.default
        v = max(opt.lo, min(opt.hi, v)) if opt.lo is not None and opt.hi is not None else v
        return int(round(v)) if opt.kind == INT else float(v)
    except (TypeError, ValueError):
        return opt.default


def get(db, key: str) -> Any:
    """O valor atual de uma opção (por omissão, se nunca foi mexida)."""
    opt = BY_KEY[key]
    raw = db.get(key, opt.default) if db is not None else opt.default
    return coerce(opt, raw)


def defaults(prefix: str = "") -> dict[str, Any]:
    return {o.key: o.default for o in OPTIONS if o.key.startswith(prefix)}


def limits(prefix: str = "") -> dict[str, tuple[int, int]]:
    return {o.key: (int(o.lo), int(o.hi)) for o in OPTIONS
            if o.key.startswith(prefix) and o.lo is not None and o.hi is not None}


def stepped(opt: Opt, value: Any, steps: int) -> Any:
    """O valor depois de `steps` passos das setas (dentro dos limites; as escolhas dão a volta)."""
    if opt.kind == BOOL:
        return not bool(value)
    if opt.kind == CHOICE:
        ok = [c[0] for c in opt.choices]
        i = ok.index(value) if value in ok else 0
        return ok[(i + (1 if steps > 0 else -1)) % len(ok)]
    if opt.kind == TEXT:
        return value
    new = float(value) + opt.step * steps
    new = round(new / opt.step) * opt.step if opt.step else new      # sem restos de vírgula
    return coerce(opt, round(new, 6))


def choice_label(opt: Opt, value: Any) -> str:
    for v, pt, en in opt.choices:
        if v == value:
            return tr(pt, en)
    return str(value)


def shown(opt: Opt, value: Any) -> str:
    """O valor como as Definições o mostram."""
    if opt.kind == BOOL:
        return tr("ligado", "on") if value else tr("desligado", "off")
    if opt.kind == CHOICE:
        return choice_label(opt, value)
    if opt.kind == TEXT:
        return str(value) if str(value) else tr("(por omissão)", "(default)")
    text = f"{value:g}"
    return f"{text} {opt.unit}".strip()


def apply(db) -> None:
    """Põe os valores nas constantes dos módulos (arranque e depois de guardar as Definições)."""
    try:                                   # a base de dados: gravações mais rápidas, cache maior
        conn = db.conn
        conn.execute("PRAGMA synchronous=" + ("NORMAL" if get(db, "db_fast_writes") else "FULL"))
        conn.execute(f"PRAGMA cache_size=-{int(get(db, 'db_cache_mb')) * 1024}")
        conn.execute("PRAGMA temp_store=MEMORY")
    except Exception:
        pass
    for opt in OPTIONS:
        if not opt.binds:
            continue
        value = get(db, opt.key)
        for module, name in opt.binds:
            try:
                setattr(importlib.import_module(module), name, value)
            except ImportError:
                pass
