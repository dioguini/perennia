"""Ronda 42: a ficha da Conditioning com o título «Ginásio», a edição sem Começar/Apagar, o
popup «Configurar sessão de treino» da Conditioning, o ecrã da sessão de Conditioning (botões em
cima à direita, Saltar bloco / Saltar bloco completo, a barra do tempo a encolher, sem o texto do
campo), os seletores das sessões manuais (corrida: velocidade e inclinação; ciclismo: o nível do
rolo) e o «Começar já» da contagem."""
from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tests import pyglet_stub  # noqa: E402

pyglet_stub.install()

from pyglet.window import key  # noqa: E402

from perennia.core import conditioning as cnd  # noqa: E402
from perennia.core import laps_session as ls  # noqa: E402
from perennia.core.blocks import Block  # noqa: E402

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
t41 = sys.modules.get("test_round41") or importlib.import_module("tests.test_round41")


def treadmill_block(steps=((300.0, 60.0, 70.0), (600.0, 80.0, 90.0))) -> dict:
    b = cnd.new_block("running")
    b.update(cnd.endurance_payload([Block("active", "time", d, lo, hi) for d, lo, hi in steps],
                                   "pace"))
    return b


def two_exercises(db) -> dict:
    return t41.gym_block(db, ("Flex", "Agach"), reps=8)


class TestConditioningBriefAndEdit(tg.GuiCase):
    def plan(self):
        db = self.app.db
        blocks = [treadmill_block(), cnd.new_block("rest"), two_exercises(db)]
        return ls.save_plan(db, None, "Cond R42", "conditioning", cnd.to_items(db, blocks))

    def test_title_gym_editing_without_start_and_setup_popup(self):
        from perennia.ui.brief import ConditioningBrief
        from perennia.ui.conditioning_builder import ConditioningBuilder
        from perennia.ui.conditioning_session import ConditioningSessionScreen
        from perennia.ui.gym_screens import ConditioningSessionSetup, open_conditioning
        self.app.db.set("session_countdown_s", 0)
        pid = self.plan()
        open_conditioning(self.app, pid)
        br = self.screen()
        self.assertIsInstance(br, ConditioningBrief)
        self.assertEqual(br.chrome.title.text, "Ginásio")               # como os outros
        self.pick("Editar")
        ed = self.screen()
        self.assertIsInstance(ed, ConditioningBuilder)
        labels = [i.label for i in ed.list.items if i.button]
        self.assertNotIn("▶ Começar", labels)
        self.assertNotIn("Apagar", labels)
        self.press(key.ESCAPE)
        self.assertIs(self.screen(), br)
        self.pick("Configurar sessão de treino")
        pop = self.screen()
        self.assertIsInstance(pop, ConditioningSessionSetup)            # um popup, como as outras
        rows = {i.label: i for i in pop.list.items}
        self.assertIn("Aparelhos", rows)
        self.assertFalse(rows["Auto lap"].enabled)
        self.assertEqual(rows["Auto lap"].value, "a cada bloco")
        self.pick("Começar")
        self.assertIsInstance(self.screen(), ConditioningSessionScreen)


class TestConditioningSessionR42(tg.GuiCase):
    def start(self, blocks):
        from perennia.ui import conditioning_session as cs
        self.app.db.set("session_countdown_s", 0)
        scr = cs.make(self.app, "conditioning", plan=cnd.to_items(self.app.db, blocks))
        self.app.push(scr)
        self.app._tick(0.5)
        return scr

    def buttons(self, scr) -> dict:
        return {i.data or i.label: i for i in scr.list.items if i.button}

    def test_buttons_on_top_and_skips(self):
        db = self.app.db
        scr = self.start([treadmill_block(), cnd.new_block("rest"), two_exercises(db)])
        s = scr.session
        b = self.buttons(scr)
        for want in ("skip_part", "skip_whole", "pause", "finish"):     # ronda 43: com data
            self.assertIn(want, b)
        self.assertEqual((b["pause"].label, b["finish"].label), ("Pausa", "Terminar"))
        self.assertGreater(scr.list.bar_y, 300)                          # em cima, à direita
        self.assertTrue(b["finish"].danger)
        # passadeira com 2 passos: «Saltar bloco» passa ao 2.º passo
        self.assertTrue(b["skip_part"].enabled)
        self.assertEqual(s.current_step()[0], 0)
        b["skip_part"].action()
        self.assertEqual(s.current_step()[0], 1)
        self.assertFalse(self.buttons(scr)["skip_part"].enabled)         # já é o último passo
        # os seletores: − velocidade + e − inclinação +
        vals = [i for i in scr.list.items if i.data == "value"]
        self.assertEqual(len(vals), 2)
        before = s.current.speed_kmh or 0.0
        self.assertGreater(before, 0)                    # ronda 43: a velocidade do passo
        plus = scr.list.items[scr.list.items.index(vals[0]) + 1]
        plus.action()
        self.assertAlmostEqual(s.current.speed_kmh or 0.0, before + 0.1)
        # a barra do tempo a encolher
        self.assertGreater(scr.tbar.fill.width, 0)
        # sem o texto do campo («Velocidade … Tab muda de campo»)
        self.assertFalse(hasattr(scr, "field_label"))
        # «Saltar bloco completo»: o descanso
        self.buttons(scr)["skip_whole"].action()
        self.assertEqual(scr.block_index(), 1)
        self.press(key.N)                                                # N: o mesmo
        self.assertEqual(scr.block_index(), 2)
        # ginásio com 2 exercícios: «Saltar bloco» passa ao exercício seguinte
        self.assertTrue(s.gym_q)
        first = s.gym_set["exercise_id"]
        self.press(key.S)
        self.assertNotEqual(s.gym_set["exercise_id"], first)
        self.assertEqual(s.gym_set["set"], 1)
        self.assertFalse(s.can_skip_part())                              # era o último

    def test_whole_block_on_the_last_finishes_the_plan(self):
        scr = self.start([cnd.new_block("rest")])
        self.assertTrue(scr.session.skip_whole_block())
        self.assertIsNone(scr.session._lap_plan)


class TestManualSelectors(tg.GuiCase):
    def test_running_manual_has_speed_and_incline_on_top(self):
        from perennia.ui.endurance_screens import EnduranceSession
        self.app.db.set("session_countdown_s", 0)
        scr = EnduranceSession(self.app, "running")
        self.app.push(scr)
        self.app._tick(0.5)
        vals = [i for i in scr.list.items if i.data == "value"]
        self.assertEqual([i.icon for i in vals], ["speed", "grade"])
        self.assertGreater(scr.list.bar_y, 300)                          # em cima
        before = scr.engine.incline_pct
        plus = scr.list.items[scr.list.items.index(vals[1]) + 1]
        plus.action()
        self.assertGreater(scr.engine.incline_pct, before)

    def test_cycling_manual_registers_the_trainer_level(self):
        from perennia.core.db import Athlete
        from perennia.core.ride import RideEngine
        db = self.app.db
        eng = RideEngine(db, Athlete(name="x", ftp_w=250, weight_kg=70), points=[],
                         climbs=[], sensors=None, trainer=None)
        eng.manual = True
        lv = eng.adjust_manual_level(1)
        self.assertEqual(eng.state.manual_level, lv)
        self.assertEqual(eng.adjust_manual_level(-1), lv - 1)


class TestSkipCountdown(tg.GuiCase):
    def test_start_now_button_and_keys(self):
        from perennia.ui.sport_screens import LapSessionScreen
        self.app.db.set("session_countdown_s", 15)
        scr = LapSessionScreen(self.app, "free")
        self.app.push(scr)
        self.assertTrue(scr.counting)
        self.app._on_draw()                                      # a janela da contagem
        kind, x, y, w, h = next(r for r in scr.start_cd._rects if r[0] == "skip")
        self.app._on_mouse_press(int(x + 5), int(y + 5), 1, 0)
        self.assertFalse(scr.counting)                           # começou já
        scr2 = LapSessionScreen(self.app, "free")
        self.app.push(scr2)
        self.assertTrue(scr2.counting)
        self.press(key.ENTER)
        self.assertFalse(scr2.counting)


if __name__ == "__main__":
    unittest.main()
