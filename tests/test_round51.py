"""Ronda 51: o agente online chama mesmo o Claude (Anthropic).

Nenhum teste fala com a Anthropic: o cliente do SDK é trocado por um falso que guarda o que
receberia e devolve uma resposta escrita aqui.
"""
from __future__ import annotations

import importlib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from tests import pyglet_stub  # noqa: F401

from perennia.core import advisor, coach
from perennia.core.db import Athlete, Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")

KEY = "sk-ant-teste-NAO-GUARDAR"


class FakeClient:
    """Faz de `anthropic.Anthropic`: guarda os argumentos e devolve `reply`."""

    def __init__(self, reply=None, error: Exception | None = None):
        self.calls: list[dict] = []
        self.reply = reply if reply is not None else message()
        self.error = error
        self.timeout = None
        self.messages = NS(create=lambda **kw: self._create("messages", kw))
        self.beta = NS(messages=NS(create=lambda **kw: self._create("beta", kw)))

    def _create(self, where: str, kw: dict):
        self.calls.append(dict(kw, _where=where))
        if self.error is not None:
            raise self.error
        return self.reply

    def factory(self, timeout: float):
        self.timeout = timeout
        return self


def message(text="Hoje: treino leve de 45 min em Z2.\n- Dorme 8 h", stop="end_turn",
            model="claude-opus-5-5", t_in=2000, t_out=500, fallback=False):
    content = [NS(type="thinking", thinking=""), NS(type="text", text=text)]
    iters = [NS(type="message")]
    if fallback:
        content.insert(0, NS(type="fallback"))
        iters.append(NS(type="fallback_message"))
    return NS(content=content, stop_reason=stop, model=model, _request_id="req_1",
              usage=NS(input_tokens=t_in, output_tokens=t_out, cache_read_input_tokens=0,
                       cache_creation_input_tokens=0, iterations=iters))


class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        self.db.save_athlete(Athlete(name="D", birth_year=1993, weight_kg=72.0, ftp_w=250,
                                     lthr=165))
        patch_env(self)

    def request(self, question=""):
        adv = coach.suggest_today(self.db)
        adv.data["strava_segments"] = [1, 2]
        return advisor.build_request(self.db, "coach", adv, question)


def patch_env(case, key: str | None = KEY, sdk: bool = True, profile: bool = False):
    saved = {k: os.environ.get(k) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN",
                                            "ANTHROPIC_PROFILE")}
    for k in saved:
        os.environ.pop(k, None)
    if key:
        os.environ["ANTHROPIC_API_KEY"] = key

    def restore():
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    case.addCleanup(restore)
    for name, val in (("ant_profile", lambda: profile),
                      ("sdk_available", lambda provider="anthropic": sdk)):
        orig = getattr(advisor, name)
        setattr(advisor, name, val)
        case.addCleanup(setattr, advisor, name, orig)
    orig_f = advisor.CLIENT_FACTORY
    case.addCleanup(setattr, advisor, "CLIENT_FACTORY", orig_f)
    advisor.LAST.clear()
    case.addCleanup(advisor.LAST.clear)


class TestStatus(Base):
    def test_claude_is_ready_with_the_package_and_a_credential(self):
        st = advisor.status(self.db, "online")
        self.assertTrue(st["live"] and st["sdk"] and st["has_key"] and st["ready"])
        self.assertEqual(st["model"], "claude-opus-5-5")
        self.assertNotIn(KEY, repr(st) + advisor.mode_detail(self.db, "online"))
        self.assertIn("seguem para a Anthropic", advisor.mode_detail(self.db, "online"))

    def test_ant_login_counts_as_a_credential(self):
        patch_env(self, key=None, profile=True)
        st = advisor.status(self.db, "online")
        self.assertTrue(st["ready"])
        self.assertIn("ant auth login", advisor.mode_detail(self.db, "online"))

    def test_without_package_or_credential_it_is_not_ready(self):
        patch_env(self, sdk=False)
        self.assertFalse(advisor.status(self.db, "online")["ready"])
        self.assertIn("pip install anthropic", advisor.mode_detail(self.db, "online"))
        patch_env(self, key=None)
        self.assertFalse(advisor.status(self.db, "online")["ready"])

    def test_other_providers_stay_in_preview(self):
        os.environ["GEMINI_API_KEY"] = "g"
        self.addCleanup(os.environ.pop, "GEMINI_API_KEY", None)
        self.db.set("advisor_online_provider", "gemini")
        st = advisor.status(self.db, "online")
        self.assertFalse(st["live"] or st["ready"])
        self.assertIn("ainda por ligar", advisor.mode_detail(self.db, "online"))
        with self.assertRaises(advisor.AdvisorError):
            advisor.call_params(self.db, self.request())

    def test_the_report_uses_the_online_limit(self):
        self.db.set("agent_price_in_per_mtok", 4.0)
        self.db.set("agent_price_out_per_mtok", 20.0)
        rep = advisor.report(self.db, self.request(), "online")
        self.assertEqual(rep["max_output"], 8000)
        self.assertAlmostEqual(rep["cost_out_max"], 8000 * 20 / 1e6)
        self.assertAlmostEqual(rep["max_cost"], rep["cost_in"] + rep["cost_out_max"])


class TestCall(Base):
    def test_params_are_read_before_and_carry_no_key(self):
        p = advisor.call_params(self.db, self.request("posso treinar forte?"))
        self.assertEqual(p["model"], "claude-opus-5-5")
        self.assertEqual((p["max_tokens"], p["effort"]), (8000, "medium"))
        self.assertTrue(p["fallback"])
        self.assertIn("posso treinar forte?", p["user"])
        self.assertNotIn("strava", p["user"].lower())
        self.assertNotIn(KEY, repr(p))
        self.assertIn("sem Markdown", p["system"])
        self.db.set("advisor_online_model", "claude-haiku-5-5")
        self.db.set("advisor_online_effort", "low")
        p = advisor.call_params(self.db, self.request())
        self.assertEqual((p["model"], p["effort"]), ("claude-haiku-5-5", "low"))
        self.assertFalse(p["fallback"])                  # o Haiku não tem recurso no servidor

    def test_call_sends_the_request_and_reads_the_reply(self):
        self.db.set("agent_price_in_per_mtok", 4.0)
        self.db.set("agent_price_out_per_mtok", 20.0)
        fake = FakeClient()
        p = advisor.call_params(self.db, self.request())
        rep = advisor.call(p, fake.factory)
        kw = fake.calls[0]
        self.assertEqual(kw["_where"], "beta")
        self.assertEqual(kw["betas"], [advisor.FALLBACK_BETA])
        self.assertEqual(kw["fallbacks"], "default")
        self.assertEqual(kw["model"], "claude-opus-5-5")
        self.assertEqual(kw["output_config"], {"effort": "medium"})
        self.assertNotIn("thinking", kw)                 # no Opus 5.5 o raciocínio é sempre on
        self.assertEqual(kw["messages"][0]["role"], "user")
        self.assertEqual(fake.timeout, 300.0)
        self.assertEqual(rep.text, "Hoje: treino leve de 45 min em Z2.\n- Dorme 8 h")
        self.assertEqual((rep.input_tokens, rep.output_tokens), (2000, 500))
        self.assertAlmostEqual(rep.cost, (2000 * 4 + 500 * 20) / 1e6)
        self.assertFalse(rep.fallback or rep.cut or rep.refused)
        self.assertEqual(rep.title, p["title"])

    def test_without_fallback_it_uses_the_plain_endpoint(self):
        self.db.set("advisor_online_fallback", False)
        fake = FakeClient()
        advisor.call(advisor.call_params(self.db, self.request()), fake.factory)
        self.assertEqual(fake.calls[0]["_where"], "messages")
        self.assertNotIn("fallbacks", fake.calls[0])

    def test_fallback_cut_and_refusal(self):
        p = advisor.call_params(self.db, self.request())
        rep = advisor.call(p, FakeClient(message(fallback=True, model="claude-opus-5")).factory)
        self.assertTrue(rep.fallback)
        self.assertEqual(rep.model, "claude-opus-5")
        self.assertTrue(advisor.call(p, FakeClient(message(stop="max_tokens")).factory).cut)
        rep = advisor.call(p, FakeClient(message(text="", stop="refusal")).factory)
        self.assertTrue(rep.refused)
        self.assertIn("recusa", rep.text)

    def test_errors_become_text_without_the_key(self):
        p = advisor.call_params(self.db, self.request())
        err = TypeError("Could not resolve authentication method. Expected one of api_key")
        with self.assertRaises(advisor.AdvisorError) as c:
            advisor.call(p, FakeClient(error=err).factory)
        self.assertIn("ANTHROPIC_API_KEY", str(c.exception))
        self.assertIn("ant auth login", str(c.exception))
        with self.assertRaises(advisor.AdvisorError) as c:
            advisor.call(p, FakeClient(error=RuntimeError("boom " + "x" * 400)).factory)
        self.assertTrue(str(c.exception).startswith("A chamada falhou"))
        self.assertLess(len(str(c.exception)), 300)

    def test_missing_package_says_how_to_install(self):
        with mock.patch.dict(sys.modules, {"anthropic": None}):
            with self.assertRaises(advisor.AdvisorError) as c:
                advisor._anthropic_client(10)
        self.assertIn("pip install anthropic", str(c.exception))

    @unittest.skipUnless(importlib.util.find_spec("anthropic"), "sem o pacote anthropic")
    def test_real_sdk_error_types_are_translated(self):
        import anthropic
        import httpx2 as httpx
        req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
        e = anthropic.APIConnectionError(request=req)
        self.assertIn("internet", advisor._error_text(e, "m"))
        resp = httpx.Response(404, request=req)
        e = anthropic.NotFoundError("nope", response=resp, body=None)
        self.assertIn("«m» não existe", advisor._error_text(e, "m"))
        resp = httpx.Response(401, request=req)
        e = anthropic.AuthenticationError("bad", response=resp, body=None)
        self.assertIn("credencial", advisor._error_text(e, "m"))

    def test_the_reply_stays_in_memory_only(self):
        p = advisor.call_params(self.db, self.request())
        rep = advisor.call(p, FakeClient(message(text="SEGREDO-DA-RESPOSTA")).factory)
        advisor.remember(rep)
        self.assertIs(advisor.last_reply("coach", p["title"]), rep)
        rows = self.db.conn.execute("SELECT value FROM settings").fetchall()
        self.assertFalse(any("SEGREDO-DA-RESPOSTA" in str(r[0]) or KEY in str(r[0])
                             for r in rows))


class TestClaudeUI(tg.GuiCase):
    def setUp(self):
        super().setUp()
        patch_env(self)
        self.fake = FakeClient()
        advisor.CLIENT_FACTORY = self.fake.factory
        advisor.set_mode(self.app.db, "coach", "online")

    def open(self):
        from perennia.ui import advice_screens as ad
        self.app.push(ad.AdviceScreen(self.app, "coach",
                                      lambda: coach.suggest_today(self.app.db)))
        return self.screen()

    def test_send_after_confirming_and_see_the_reply(self):
        from perennia.ui import advice_screens as ad
        from perennia.ui.app import ConfirmScreen
        scr = self.open()
        self.assertIn("Agente online — Claude (Anthropic)",
                      [i.label for i in scr.list.items])
        self.pick("Ver o pedido e enviar ao Claude")
        req = self.screen()
        self.assertIsInstance(req, ad.AdvisorRequestScreen)
        send = next(i for i in req.list.items if i.label == "Enviar")
        self.assertTrue(send.enabled)
        req._send()
        conf = self.screen()
        self.assertIsInstance(conf, ConfirmScreen)
        self.assertEqual(self.fake.calls, [])                  # nada segue sem confirmar
        self.assertIn("Anthropic", conf.sub_text)
        dict(conf.options)["Enviar"]()
        self.assertEqual(len(self.fake.calls), 1)
        reply = self.screen()
        self.assertIsInstance(reply, ad.AdvisorReplyScreen)
        labels = [i.label for i in reply.list.items]
        self.assertIn("Hoje: treino leve de 45 min em Z2.", labels)
        self.assertIn("• Dorme 8 h", labels)
        reply.save()
        self.assertTrue(reply.saved_path.exists())
        self.assertIn("Z2", reply.saved_path.read_text(encoding="utf-8"))
        self.app.pop()
        self.assertIs(self.screen(), scr)
        labels = [i.label for i in scr.list.items]
        self.assertTrue(any(lb.startswith("Resposta do Claude") for lb in labels))
        self.assertIn("Abrir a resposta inteira", labels)

    def test_cancel_sends_nothing_and_errors_show_a_message(self):
        from perennia.ui import advice_screens as ad
        scr = self.open()
        self.pick("Ver o pedido e enviar ao Claude")
        req = self.screen()
        req._send()
        dict(self.screen().options)["Cancelar"]()
        self.assertIs(self.screen(), req)
        self.assertEqual(self.fake.calls, [])
        self.fake.error = TypeError("Could not resolve authentication method")
        req._send()
        dict(self.screen().options)["Enviar"]()
        self.assertIs(self.screen(), req)
        self.assertFalse(isinstance(self.screen(), ad.AdvisorReplyScreen))
        self.assertIsNone(advisor.last_reply("coach", scr.advice.title))

    def test_without_credential_send_is_off(self):
        patch_env(self, key=None)
        self.open()
        self.pick("Ver o pedido e enviar ao Claude")
        send = next(i for i in self.screen().list.items if i.label == "Enviar")
        self.assertFalse(send.enabled)


if __name__ == "__main__":
    unittest.main()
