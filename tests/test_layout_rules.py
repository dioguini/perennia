"""Os requisitos de outubro: sincronização (GarminDB), atalhos, botões de ação
em baixo à direita, sem scroll, «Treinar» igual em todos os desportos,
Desafios com data limite, voltas no mesmo sítio, cores das zonas, testes com
blocos e nada de arquivar."""
from __future__ import annotations

import importlib
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import endurance as en  # noqa: E402
from perennia.core import fitness_tests as ft  # noqa: E402
from perennia.core import garmin_sync as gsync  # noqa: E402
from perennia.core import gym  # noqa: E402
from perennia.core import importers  # noqa: E402
from perennia.core import sport_challenges as sc  # noqa: E402
from perennia.core.db import Database  # noqa: E402
from perennia.io import rower as rio  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
from perennia.ui import app as app_mod  # noqa: E402
from perennia.ui import builder_screens as bs  # noqa: E402
from perennia.ui import challenge_screens as chs  # noqa: E402
from perennia.ui import health_screens as hs  # noqa: E402
from perennia.ui import rowing_screens as rs  # noqa: E402
from perennia.ui import session_setup  # noqa: E402
from perennia.ui import widgets as wd  # noqa: E402


# ================================================================== widgets


class TestListViewHasNoScroll(unittest.TestCase):
    def test_rows_flow_into_columns_and_buttons_go_bottom_right(self):
        view = wd.ListView(48, 600, 1184, visible_rows=10)
        view.bar_right = 1232
        items = [wd.Item(f"linha {i}") for i in range(25)]
        items += [wd.Item("Cancelar", button=True),
                  wd.Item("Guardar", button=True, primary=True, action=lambda: hits.append(1))]
        hits: list = []
        view.set_items(items)
        self.assertEqual(view.columns, 3)                   # 25 linhas em 3 colunas
        self.assertEqual(len(view._cells), 25)              # todas à vista, sem página
        self.assertEqual(view.page_label.text, "")
        xs = sorted({round(x) for _i, x, _y, _w in view._cells})
        self.assertEqual(len(xs), 3)
        # os botões não são linhas; ficam em baixo, à direita, o principal por último
        self.assertEqual([i for i, *_ in view._button_rects], [25, 26])
        last = view._button_rects[-1]
        self.assertAlmostEqual(last[1] + last[2], 1232, delta=1)
        self.assertEqual(last[3], wd.BUTTON_Y)
        self.assertTrue(view.press_button("primary"))
        self.assertEqual(hits, [1])

    def test_pages_only_when_even_columns_do_not_fit(self):
        view = wd.ListView(48, 600, 700, visible_rows=5)      # cabem 2 colunas de 5
        view.set_items([wd.Item(str(i)) for i in range(14)])
        self.assertEqual(view.columns, 2)
        # ronda 39: «◀ Página 1 de 2 ▶», sempre no mesmo sítio (à direita do Voltar)
        self.assertEqual(view.pg_text.text, "Página 1 de 2")
        view.index = 12
        view._sync()
        self.assertEqual(view.pg_text.text, "Página 2 de 2")


class TestTopBarClock(unittest.TestCase):
    def test_date_and_time_next_to_devices(self):
        import pyglet
        # (ronda 56) com o botão «Claude», a hora por extenso precisa de uma janela mais larga
        win = pyglet.window.Window(width=1440, height=760)
        bar = wd.TopBar(win)
        bar.set_texts("Dispositivos", "Definições", "Desligar")
        bar.now = datetime(2026, 10, 31, 9, 5)
        bar.update_clock()
        bar.layout()
        self.assertEqual(bar.clock.text, "sáb 31/10/2026 · 09:05")
        first_x = bar.buttons["font"][0].x                    # «Aa» (ronda 41): o mais à esquerda
        self.assertLess(bar.buttons["glossary"][0].x, bar.buttons["devices"][0].x)
        self.assertLess(bar.clock.x, first_x)                # à esquerda dos botões
        self.assertGreater(bar.clock.x, first_x - 30)


# =============================================================== a aplicação


class TestActionButtonsAndUnsaved(tg.GuiCase):
    def open_builder(self):
        self.pick("Lista de treinos")
        self.pick("Novo treino")
        self.pick("ERG")                       # o tipo do treino
        b = self.screen()
        self.assertIsInstance(b, bs.BlockBuilder)
        return b

    def test_save_is_a_bottom_right_button(self):
        b = self.open_builder()
        buttons = [i for i in b.list.items if i.button]
        self.assertEqual(buttons[-1].label.split()[0], "Guardar")
        self.assertTrue(buttons[-1].primary)
        self.app._on_draw()
        left = b.list.buttons_left
        self.assertIsNotNone(left)
        self.assertGreater(left, b.back_button.bg.x + b.back_button.bg.width)
        # o rodapé não passa por baixo dos botões
        self.assertLess(b.chrome.footer.x + len(b.chrome.footer.text) * 6.4, left)

    def test_back_with_changes_asks_and_cancel_stays(self):
        b = self.open_builder()
        b.add_block("Z2")
        self.press(key.ESCAPE)
        pop = self.screen()
        self.assertIsInstance(pop, app_mod.ConfirmScreen)
        self.assertEqual([i.label for i in pop.list.items],
                         ["Sair sem guardar", "Cancelar", "Sair e guardar"])
        self.pick("Cancelar")
        self.assertIs(self.screen(), b)
        self.assertTrue(b.dirty)

    def test_leave_without_saving(self):
        n = len(self.app.db.workouts())
        b = self.open_builder()
        b.add_block("Z3")
        self.press(key.ESCAPE)
        self.pick("Sair sem guardar")
        self.assertIsInstance(self.screen(), app_mod.MainMenu)
        self.assertEqual(len(self.app.db.workouts()), n)

    def test_save_from_the_popup_saves_and_leaves(self):
        n = len(self.app.db.workouts())
        b = self.open_builder()
        b.add_block("Z4")
        self.press(key.ESCAPE)
        self.pick("Sair e guardar")
        self.assertIsInstance(self.screen(), app_mod.MainMenu)
        self.assertEqual(len(self.app.db.workouts()), n + 1)

    def test_ctrl_s_saves_any_editor(self):
        self.pick("Definições")
        self.app._on_key_press(key.S, key.MOD_CTRL)          # nada para guardar aqui
        self.assertIn("nada para guardar", self.app._message.lower())
        self.press(key.ESCAPE)
        b = self.open_builder()
        b.add_block("Z2")
        self.app._on_key_press(key.S, key.MOD_CTRL)
        self.assertFalse(b.dirty)
        self.assertEqual(self.screen().title_text, "Treino guardado")   # o aviso
        self.press(key.ENTER)                                # OK
        self.assertIs(self.screen(), b)
        self.press(key.ESCAPE)                               # já está guardado: sai logo
        self.assertIsInstance(self.screen(), app_mod.MainMenu)

    def test_no_changes_no_question(self):
        self.open_builder()
        self.press(key.ESCAPE)
        self.assertIsInstance(self.screen(), app_mod.MainMenu)


class TestTrainTabEverywhere(tg.GuiCase):
    def test_same_order_in_every_sport(self):
        self.press(key.ESCAPE)
        for name in ("Ciclismo", "Remo", "Corrida", "Natação", "Ginásio"):
            self.pick(name)
            labels = [i.label for i in self.screen().list.items]
            # Challenge e Testes vivem dentro da janela «Sessão de treino»
            want = ["Sessão de treino", "Desafios"]
            if name == "Natação":                  # sem «sessão de treino» nem Challenge
                want = ["Desafios", "Testes"]
            self.assertEqual(labels[:len(want)], want, name)
            self.press(key.ESCAPE)

    def test_cycling_challenge_has_no_games_header(self):
        self.pick_mode("Challenge")
        labels = [i.label for i in self.screen().list.items]
        self.assertFalse(any("Jogos" in x for x in labels))

    def test_running_challenge_runs_a_time_trial(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick_mode("Challenge")
        menu = self.screen()
        self.assertIsInstance(menu, session_setup.SessionModePopup)
        self.assertEqual(menu.level, "challenge")
        self.assertIn("5 km contra o relógio", [i.label for i in menu.list.items])
        # os treinos das provas não se misturam com a lista de treinos
        names = [w["name"] for w in en.workouts(self.app.db, "running")]
        self.assertNotIn("5 km contra o relógio", names)
        self.pick("5 km contra o relógio")
        self.pick("Começar")
        ses = self.screen()
        self.assertEqual(ses.engine.workout.name, "5 km contra o relógio")

    def test_gym_challenge_and_session_picker(self):
        self.press(key.ESCAPE)
        self.pick("Ginásio")
        self.pick_mode("Challenge")
        labels = [i.label for i in self.screen().list.items]
        self.assertIn("EMOM 20 min", labels)
        self.assertTrue(any(x.startswith("Surpresa · Força") for x in labels))
        self.press(key.ESCAPE)                     # volta aos modos (na mesma janela)
        self.assertIsNone(self.screen().level)
        self.assertIn("Força", [i.label for i in self.screen().list.items])   # as modalidades


class TestChallengesWithDeadline(tg.GuiCase):
    def test_create_a_running_challenge_with_a_deadline(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick("Desafios")
        self.pick("Adicionar desafio")
        scr = self.screen()
        self.assertIsInstance(scr, chs.ChallengePopup)
        self.select("Objetivo")
        self.type("50")
        self.select("Data limite")
        self.press(key.RIGHT)                                 # amanhã
        for _ in range(4):
            self.app._on_key_press(key.RIGHT, key.MOD_SHIFT)  # + 4 semanas
        self.assertEqual(scr.deadline, date.today() + timedelta(days=29))
        self.pick("Guardar e sair")
        ch = self.app.db.challenges("running")[-1]
        self.assertEqual(ch["deadline"], (date.today() + timedelta(days=29)).isoformat())
        self.assertEqual(ch["target"], 50_000)
        self.assertNotIn(ch["id"], [c["id"] for c in self.app.db.challenges()])  # não é do ciclismo
        lst = self.screen()
        row = next(i for i in lst.list.items if i.data == ch["id"])
        self.assertIn("faltam 29 dias", row.detail)

    def test_progress_comes_from_the_history(self):
        db = self.app.db
        cid = db.create_challenge("Correr 10 km", "distance_m", 10_000, "km", sport="running")
        ch = next(c for c in db.challenges("running") if c["id"] == cid)
        en.ensure(db)
        later = (datetime.utcnow() + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        for i, dist in enumerate((6000, 5000)):
            db.conn.execute(
                "INSERT INTO endurance_sessions(id, sport, name, status, started_at, ended_at,"
                " moving_s, distance_m) VALUES (?,?,?,?,?,?,?,?)",
                (f"s{i}", "running", "Corrida", "completed", later, later, 1800, dist))
        db.conn.commit()
        att = sc.refresh(db, ch)
        self.assertGreaterEqual(att["progress"], 10_000)
        self.assertIsNotNone(att.get("completed_at"))
        self.assertEqual(len(db.challenge_leaderboard(cid)), 1)

    def test_remaining_text(self):
        now = datetime(2026, 10, 31, 20, 0)
        self.assertEqual(sc.remaining_text({"deadline": "2026-11-02"}, now),
                         "faltam 2 dias e 3 h")
        self.assertIn("termina hoje", sc.remaining_text({"deadline": "2026-10-31"}, now))
        self.assertIn("terminou", sc.remaining_text({"deadline": "2026-10-30"}, now))
        self.assertEqual(sc.remaining_text({"deadline": None}, now), "")
        self.assertTrue(sc.expired({"deadline": "2026-10-30"}, now))


class TestDevicesMenu(tg.GuiCase):
    def test_labels_and_rowing_machine(self):
        self.pick("Dispositivos")
        labels = [i.label for i in self.screen().list.items]
        self.assertIn("Procurar Bluetooth", labels)
        self.assertNotIn("Fechar", labels)                    # fica só o botão
        self.assertFalse(any(x.startswith("Máquina de remo…") for x in labels))
        self.pick("SEM HARDWARE - Remo")
        self.assertIsInstance(self.app.rower, rio.SimulatedRower)
        labels = [i.label for i in self.screen().list.items]
        self.assertIn(f"✓ {self.app.rower.name}", labels)
        self.assertIsNotNone(self.screen().back_button)

    def test_calibrate_needs_a_trainer(self):
        for src in list(self.app.hub.sources):
            self.app.hub.remove_source(getattr(src, "device_id", ""))
        self.pick("Dispositivos")
        cal = next(i for i in self.screen().list.items if "Calibrar" in i.label)
        self.assertFalse(cal.enabled)


class TestSettingsTabs(tg.GuiCase):
    def test_tabs_and_athlete_rowing_ftp(self):
        self.pick("Definições")
        scr = self.screen()
        self.assertEqual(scr.tab_labels(), ["Atleta", "Geral", "Desportos", "Ecrã e idioma",
                                            "Ligações Externas", "Atalhos de teclado",
                                            "Configurações sonoras", "Pastas", "Avançado"])
        self.assertIn("FTP do remo", [i.label for i in scr.list.items])
        ftp = next(i for i in scr.list.items if i.label.startswith("FTP"))
        self.assertIn("limiar", ftp.detail)                   # cada métrica explicada
        scr.tab_named("Geral")
        labels = [i.label for i in scr.list.items]
        self.assertFalse(any("Resistência extra" in x or "resistência" in x.lower()
                             for x in labels))
        for gone in ("Caixas do ecrã", "Feedback no fim de cada sessão",
                     "Rolo sem ERG: watts no nível 1", "Rolo sem ERG: watts no nível máximo"):
            self.assertNotIn(gone, labels)

    def test_shortcuts_are_listed_by_context(self):
        self.pick("Definições")
        scr = self.screen()
        scr.tab_named("Atalhos")
        self.app._on_draw()
        items = scr.list.items
        values = [i.value for i in items]
        labels = [i.label for i in items]
        for k in ("Ctrl+S", "L", "P", "F10"):
            self.assertIn(k, values)
        self.assertIn("Guardar", labels)
        self.assertIn("Marcar volta", labels)
        self.assertEqual(labels.count("Marcar volta"), 1)       # uma só para todos os desportos
        self.assertEqual(labels.count("Pausa / retomar"), 1)
        for lab in ("Terminar", "Começar sem contagem", "Saltar bloco",
                    "Corrida: aumentar velocidade (natação: + piscina)",
                    "Corrida: aumentar declive", "Aumentar resistência"):
            self.assertIn(lab, labels)
        self.assertTrue(any(i.header and i.label == "Sessão de ciclismo" for i in items))
        self.assertTrue(any(i.header and i.label.startswith("Sessões de treino") for i in items))

    def test_sports_tab_has_a_tab_per_sport_and_three_sections(self):
        self.pick("Definições")
        scr = self.screen()
        scr.tab_named("Desportos")
        self.assertEqual(scr.section_labels(), ["Métricas de sessão disponíveis",
                                                "Disposição do ecrã de sessão",
                                                "Sessões Não ERG"])
        self.assertEqual(scr.sport, "cycling")
        self.press(key.PAGEDOWN)                              # o remo
        self.assertEqual(scr.sport, "rowing")
        self.app._on_key_press(key.RIGHT, key.MOD_CTRL)
        self.app._on_key_press(key.RIGHT, key.MOD_CTRL)       # Sessões Não ERG
        self.assertIn("Níveis de resistência do remo", [i.label for i in scr.list.items])


# ================================================================ GarminDB


def make_activities(folder: Path, metric: bool) -> None:
    con = sqlite3.connect(folder / "garmin_activities.db")
    con.executescript("""
    CREATE TABLE activities (activity_id TEXT PRIMARY KEY, name TEXT, sport TEXT,
      sub_sport TEXT, start_time DATETIME, elapsed_time TIME, moving_time TIME,
      distance FLOAT, ascent FLOAT, avg_hr INT, max_hr INT, calories INT,
      training_load FLOAT);
    INSERT INTO activities VALUES ('101', 'Volta à serra', 'cycling', 'road',
      '2026-10-20 08:00:00', '02:00:00.000000', '01:50:00.000000', 31.0686, 2000, 140,
      170, 1500, 120);
    INSERT INTO activities VALUES ('102', 'Remo', 'fitness_equipment', 'indoor_rowing',
      '2026-10-25 18:00:00', '00:30:00.000000', '00:30:00.000000', 3.10686, 0, 150, 172,
      400, 60);
    INSERT INTO activities VALUES ('103', 'Força', 'training', 'strength_training',
      '2026-10-27 18:00:00', '00:45:00.000000', '00:40:00.000000', NULL, NULL, 110, 150,
      300, 30);
    """)
    con.commit()
    con.close()


class TestGarminSync(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.db = Database(self.tmp / "v.db")
        from perennia.core import folders                  # data/garmin/{config,bases}
        self._root = folders._ROOT
        folders.set_root(self.tmp / "data")
        self.folder = gsync.db_dir(self.db)
        from tests.test_connect import make_garmindb
        make_garmindb(self.folder)
        make_activities(self.folder, metric=False)
        self.cfg_dir = gsync.config_dir(self.db)
        (self.cfg_dir / "GarminConnectConfig.json").write_text(json.dumps({
            "credentials": {"user": "x", "password": "segredo"},
            "data": {"weight_start_date": "12/31/2019", "sleep_start_date": "12/31/2019",
                     "rhr_start_date": "12/31/2019", "hrv_start_date": "12/31/2019",
                     "monitoring_start_date": "12/31/2019"},
            "settings": {"metric": False}}))

    def tearDown(self):
        import shutil
        from perennia.core import folders
        folders._ROOT = self._root
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_command_follows_the_options(self):
        o = gsync.Options()
        cmd = gsync.build_command("garmindb_cli.py", o)
        self.assertEqual(cmd, ["garmindb_cli.py", "--all", "--download", "--import",
                               "--analyze", "--latest"])
        o = gsync.Options(period="all", stats=["sleep", "weight"], analyze=False,
                          overwrite=True, copy=True)
        cmd = gsync.build_command("garmindb_cli.py", o, self.cfg_dir)
        self.assertEqual(cmd, ["garmindb_cli.py", "-f", str(self.cfg_dir), "--sleep",
                               "--weight", "--copy", "--download", "--import", "--overwrite"])
        self.assertNotIn("--latest", cmd)

    def test_range_writes_the_config_dates_with_a_backup(self):
        o = gsync.Options(period="range", start="2026-01-15", end="2026-03-01",
                          stats=["sleep", "activities"])
        calls = []

        def runner(cmd, **kw):
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout="ok", stderr="")
        orig = importers.garmindb_cli
        importers.garmindb_cli = lambda: "/usr/bin/garmindb_cli.py"
        try:
            ok, msg, rep = gsync.sync(self.db, o, runner=runner, password="escrita-agora")
        finally:
            importers.garmindb_cli = orig
        self.assertTrue(ok, msg)
        cfg = json.loads((self.cfg_dir / "GarminConnectConfig.json").read_text())
        self.assertEqual(cfg["data"]["sleep_start_date"], "01/15/2026")
        self.assertEqual(cfg["data"]["sleep_end_date"], "03/01/2026")
        self.assertEqual(cfg["data"]["weight_start_date"], "12/31/2019")   # não escolhido
        # a palavra-passe já não fica no ficheiro (retirada na sincronização), nem na cópia .bak
        self.assertEqual(cfg["credentials"]["password"], "")
        self.assertNotIn("segredo", (self.cfg_dir / "GarminConnectConfig.json.bak").read_text())
        self.assertTrue((self.cfg_dir / "GarminConnectConfig.json.bak").exists())
        self.assertNotIn("--latest", calls[0])
        self.assertNotIn("segredo", " ".join(calls[0]))
        self.assertEqual(rep["since"], "2026-01-15")
        self.assertEqual(rep["activities"], 0)                # nenhuma no intervalo

    def test_import_activities_converts_miles(self):
        rep = gsync.import_activities(self.db, self.folder)
        self.assertEqual((rep["activities"], rep["new"]), (3, 3))
        acts = {a["id"]: a for a in gsync.activities(self.db)}
        ride = acts["garmin:101"]
        self.assertEqual(ride["sport"], "cycling")
        self.assertAlmostEqual(ride["distance_m"], 50_000, delta=5)        # 31,07 mi
        self.assertAlmostEqual(ride["ascent_m"], 609.6, delta=0.5)         # 2000 pés
        self.assertEqual(ride["moving_s"], 6600)
        self.assertEqual(acts["garmin:102"]["sport"], "rowing")
        self.assertEqual(acts["garmin:103"]["sport"], "gym")
        again = gsync.import_activities(self.db, self.folder)
        self.assertEqual(again["new"], 0)                     # não duplica

    def test_sync_without_running_the_source(self):
        ok, msg, rep = gsync.sync(self.db, gsync.Options(period="all"), run_source=False)
        self.assertTrue(ok, msg)
        self.assertEqual(rep["days"], 2)
        self.assertEqual(rep["activities"], 3)
        self.assertTrue(self.db.get("garmindb_last_sync"))
        # «só o mais recente» depois: importa só a partir de ontem
        since, until = gsync.import_range(self.db, gsync.Options(period="latest"))
        self.assertEqual(since, (date.today() - timedelta(days=1)).isoformat())

    def test_maintenance_commands(self):
        calls = []

        def runner(cmd, **kw):
            calls.append(cmd)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        orig = importers.garmindb_cli
        importers.garmindb_cli = lambda: "/usr/bin/garmindb_cli.py"
        try:
            gsync.maintenance(self.db, "backup", runner=runner)
            gsync.maintenance(self.db, "rebuild", runner=runner)
        finally:
            importers.garmindb_cli = orig
        self.assertEqual(calls[0][-1], "--backup")
        self.assertEqual(calls[1][-1], "--rebuild_db")


class TestSyncTabGui(tg.GuiCase):
    def test_tab_options_and_history(self):
        folder = gsync.db_dir(self.app.db)                    # data/garmin/bases/DBs
        from tests.test_connect import make_garmindb
        make_garmindb(folder)
        make_activities(folder, metric=False)
        scr = self.open_sync()
        self.select("Período")
        self.press(key.RIGHT, key.RIGHT)                      # mais recente → tudo → intervalo
        self.assertEqual(scr.sync.opts.period, "range")
        self.assertEqual(gsync.load_options(self.app.db).period, "range")    # grava logo
        self.assertIn("Desde", [i.label for i in scr.list.items])
        self.select("Desde")
        self.press(key.LEFT)
        self.select("HRV")
        self.press(key.RIGHT)                                 # tira a HRV (setas, não Enter)
        imp = next(i for i in scr.list.items if i.label == "Só importar")
        self.assertTrue(imp.enabled)                          # já está tudo gravado
        o = gsync.load_options(self.app.db)
        self.assertEqual(o.start, (date.today() - timedelta(days=91)).isoformat())
        self.assertNotIn("hrv", o.stats)
        cmd = next(i for i in scr.list.items if i.label == "Comando").detail
        self.assertIn("--sleep", cmd)
        self.assertNotIn("--hrv", cmd)
        self.select("Período")
        self.press(key.RIGHT)                                 # volta a «só o mais recente»
        self.pick("Só importar")
        self.assertEqual(scr.sync.last_report["activities"], 3)
        self.press(key.ESCAPE)
        self.pick("Histórico")
        self.screen().set_view("list")          # ronda 39: abre no calendário
        labels = [i.label for i in self.screen().list.items]
        self.assertTrue(any("Volta à serra" in x for x in labels))


# ================================================================ sessões


class TestLapsInOnePlace(tg.GuiCase):
    def test_rowing_laps_panel(self):
        self.app.set_rower(rio.SimulatedRower())
        ses = rs.RowingSessionScreen(self.app)
        self.app.push(ses)
        for _ in range(80):
            ses.update(0.5)
        self.press(key.L)
        for _ in range(20):
            ses.update(0.5)
        panel = ses.laps_panel
        self.assertEqual(panel.title.text, "Volta 2")
        self.assertTrue(panel.prev[0].text.startswith("1."))
        caps = [c.text for c, _v in panel.cells]
        self.assertIn("RITMO /500 M", caps)
        x, top, width, bottom = panel.geometry
        self.assertGreater(x, ses.cells[3][0].x + ses.cells[3][0].width)   # ao lado dos campos

    def test_running_laps_panel(self):
        self.press(key.ESCAPE)
        self.pick("Corrida")
        self.pick("Sessão de treino")
        self.pick("Livre")
        self.pick("Começar")
        ses = self.screen()
        self.press(key.SPACE)
        for _ in range(30):
            ses.update(1.0)
        self.press(key.L)
        ses.update(1.0)
        self.assertEqual(ses.laps_panel.title.text, "Volta 2")
        self.assertTrue(ses.laps_panel.prev[0].text.startswith("1."))


class TestZoneColours(tg.GuiCase):
    def test_hr_zone_bars_use_the_builder_colours(self):
        from perennia.gfx.hud import zone_color
        from perennia.core import intensity as it
        from perennia.ui import stats_screens as sts
        scr = sts.SportStatsScreen(self.app, "running")
        self.app.push(scr)
        scr.set_tab(4)                                        # Zonas de FC
        self.assertEqual([tuple(zone_color(i + 1, "hr")) for i in range(5)],
                         [tuple(c) for c in it.ZONE_COLORS[:5]])


class TestTestsShowBlocks(tg.GuiCase):
    def test_ftp_test_blocks(self):
        ft.seed(self.app.db)
        x = next(t_ for t_ in ft.tests(self.app.db, "cycling") if t_["protocol"] == "20min")
        scr = hs.TestDetail(self.app, x["id"])
        self.app.push(scr)
        self.assertIsNotNone(scr.brief)
        self.assertEqual(len(scr.brief.raw_blocks), 5)
        self.assertIsNone(scr.brief.raw_blocks[3].lo)         # 20 min no máximo: livre
        self.app._on_draw()
        self.assertFalse(any("Desativar" in i.label for i in scr.list.items))

    def test_timed_and_untimed_tests(self):
        ft.seed(self.app.db)
        timed = next((t_ for t_ in ft.tests(self.app.db, "running") if t_["duration_s"]
                      and not t_["protocol"]), None)
        if timed is not None:
            self.assertEqual(len(ft.test_blocks(self.app.db, timed)), 1)
        reps = {"protocol": None, "duration_s": 0, "name": "Flexões"}
        self.assertEqual(ft.test_blocks(self.app.db, reps), [])


class TestNoArchive(tg.GuiCase):
    def test_exercise_editor_has_no_archive_and_hidden_come_back(self):
        from perennia.ui import hub_screens as hub
        eid = gym.exercises(self.app.db, "strength")[0]["id"]
        scr = hub.ExerciseEditor(self.app, eid, "strength")
        self.app.push(scr)
        self.assertFalse(any("Arquivar" in i.label for i in scr.list.items))
        gym.archive_exercise(self.app.db, eid)
        self.app.db.set("migr_unarchive", False)
        self.app._unarchive_once()
        self.assertIn(eid, [e["id"] for e in gym.exercises(self.app.db, "strength")])


class TestRowingRecords(tg.GuiCase):
    def test_each_record_shows_its_session(self):
        self.app.set_rower(rio.SimulatedRower())
        ses = rs.RowingSessionScreen(self.app)
        self.app.push(ses)
        for _ in range(240):
            ses.update(0.5)
        ses._finish()
        self.app.reset_to_menu(rs.RowingMenu) if any(
            isinstance(s, rs.RowingMenu) for s in self.app.stack) else None
        menu = rs.RowingMenu(self.app)
        self.app.push(menu)
        menu.tab_named("Estatísticas")                       # abre as estatísticas do remo
        st = self.screen()
        self.assertIs(st.hub, menu)
        rec = next(i for i in st.list.items if i.label == "Maior distância")
        self.assertIn("em ", rec.detail)
        rec.action()
        from perennia.ui import session_analysis as sa_ui
        self.assertIsInstance(self.screen(), sa_ui.SessionAnalysis)
        self.assertEqual(self.screen().kind, "row")


if __name__ == "__main__":
    unittest.main()


class TestRideInfographics(tg.GuiCase):
    def _ride(self, seconds=900):
        from perennia.ui import app as am
        ride = am.RideScreen(self.app, route_id=self.route_id, workout_id=None, kind="route",
                             ghosts=[], erg=False)
        self.app.push(ride)
        ride.world.build_all()
        ride.preparing = False
        for _ in range(int(seconds / 0.5)):
            self.app.hub.tick(0.5)
            ride.update(0.5)
        self.press(key.F10, key.ENTER, key.ENTER)
        return ride.engine.ride_id

    def test_detail_peaks_and_infographics(self):
        from perennia.core import peaks as pk
        from perennia.ui import ride_report_screens as rr
        rid = self._ride()
        det = app_mod.RideDetailScreen(self.app, rid)        # a análise em separadores
        self.app.push(det)
        peaks_row = next(i for i in det.list.items if i.label == "Picos de potência")
        self.assertIn("5 s", peaks_row.value)
        det.tab_named("Infográficos")
        self.assertEqual(det.sub_labels(), ["Gráfico com os blocos", "Relatório",
                                            "Curva de potência", "Zonas", "Picos"])
        self.press(key.BRACKETRIGHT)                          # Relatório
        rep = {i.label: i.value for i in det.ride.inner.list.items}
        self.assertTrue(rep["Potência normalizada (NP)"].endswith(" W"))
        self.app._on_draw()
        # o ecrã completo dos infográficos continua a existir
        inf = rr.RideInfographics(self.app, rid)
        self.app.push(inf)
        self.assertEqual(inf.tab_labels(), ["Relatório", "Curva de potência", "Zonas",
                                            "Gráfico", "Picos"])
        rep = {i.label: i.value for i in inf.list.items}
        self.assertTrue(rep["Potência normalizada (NP)"].endswith(" W"))
        self.assertIn("Desacoplamento Pa:FC", rep)
        for _ in range(5):
            self.app._on_draw()
            self.press(key.TAB)
        inf.tab_named("Gráfico")
        self.assertEqual(len([s for s in inf.chart._series_lines]) + 1, 3)   # 3 séries
        self.select("FC")
        self.press(key.RIGHT)                                 # desliga a FC
        self.assertFalse(inf.show["hr_bpm"])
        inf.tab_named("Picos")
        self.app._on_draw()
        texts = [m.text for row in inf.table.cells for m, _n in row if m.text]
        self.assertIn("5 s", texts)
        self.assertGreater(pk.all_peaks(self.app.db)["power_w"][5]["value"], 0)

    def test_cycling_stats_peaks_tab(self):
        self._ride(400)
        self.press(key.ESCAPE)                   # «Voltar» do resumo (sem «Fechar»)
        self.pick("Estatísticas")
        scr = self.screen()
        scr.tab_named("Picos")
        self.assertEqual(scr.VIEWS[scr.view], "peaks")
        self.app._on_draw()
        first = [m.text for m, _n in scr.peak_table.cells[0] if m.text]
        self.assertEqual(first[0], "5 s")
        self.assertTrue(first[1].endswith(" W"))
        self.select("Período")
        self.press(key.RIGHT)
        self.assertEqual(scr.peak_range, 7)
