"""Ronda 56: pedir uma alteração ao Claude Code a partir do ecrã onde se está (F6 ou «Claude»):
o pedido com o ecrã, a imagem e os anexos, o `claude` local (pelo stdin, só com as ferramentas
de ficheiros) ou só a pasta do pedido, e a conversa guardada."""
from __future__ import annotations

import importlib
import json
import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import backup, options
from perennia.core import claude_requests as cr
from perennia.core.db import Database
from perennia.core.i18n import PT, set_language

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")

SID = "0f6a1c2e-1111-4222-8333-944455566677"
PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00"
       b"\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18"
       b"\xd8N\x00\x00\x00\x00IEND\xaeB`\x82")

# um «claude» falso: grava o que recebeu (argumentos e stdin) e responde em stream-json
FAKE = r'''#!{py}
import json, sys, os, time
args = sys.argv[1:]
prompt = sys.stdin.read()
log = os.path.join(os.getcwd(), "fake_calls.jsonl")
with open(log, "a", encoding="utf-8") as f:
    f.write(json.dumps({{"args": args, "prompt": prompt}}) + "\n")
mode = os.environ.get("FAKE_CLAUDE", "ok")
if mode == "sleep":
    time.sleep(30)
if mode == "fail":
    print("Error: something broke", flush=True)
    sys.exit(2)
sid = "{sid}"
def out(o):
    print(json.dumps(o), flush=True)
out({{"type": "system", "subtype": "init", "session_id": sid, "model": "x", "tools": []}})
out({{"type": "assistant", "message": {{"content": [
    {{"type": "text", "text": "Vou ver o ecrã."}},
    {{"type": "tool_use", "name": "Read", "input": {{"file_path": "perennia/ui/app.py"}}}}]}}}})
out({{"type": "assistant", "message": {{"content": [
    {{"type": "tool_use", "name": "Edit", "input": {{"file_path": "/x/perennia/ui/app.py"}}}}]}}}})
print("aviso solto que não é JSON", flush=True)
out({{"type": "result", "subtype": "success", "session_id": sid, "is_error": False,
     "result": "Mudei o botão para a esquerda.", "total_cost_usd": 0.0421}})
'''


def make_fake(folder: Path) -> Path:
    p = folder / "claude"
    p.write_text(FAKE.format(py=sys.executable, sid=SID), encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return p


def make_repo(folder: Path) -> Path:
    (folder / "perennia").mkdir(parents=True, exist_ok=True)
    (folder / "main.py").write_text("# fake\n", encoding="utf-8")
    return folder


class _Lab:
    def __init__(self, text):
        self.text = text


class _Chrome:
    def __init__(self, t, s=""):
        self.title, self.subtitle = _Lab(t), _Lab(s)


class _It:
    def __init__(self, label, data=None):
        self.label, self.data, self.value, self.detail = label, data, "", ""


class _List:
    def __init__(self, items):
        self.items = items


class FakeScreen:
    def __init__(self, items=()):
        self.chrome = _Chrome("Ciclismo", "Treinos")
        self.list = _List(list(items))

    def agent_context(self):
        return {"ecra": "FakeScreen", "linhas": [{"rotulo": i.label} for i in self.list.items]}


@unittest.skipIf(os.name == "nt", "o «claude» falso é um script com #!")
class Core(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.db = Database(self.tmp / "perennia.db")
        self.addCleanup(self.db.close)
        self.repo = make_repo(self.tmp / "repo")
        self.cli = make_fake(self.tmp)
        self.db.set("claude_req_cli_path", str(self.cli))
        self.db.set("claude_req_repo_dir", str(self.repo))

    def test_parse_line(self):
        ev = cr.parse_line(json.dumps({"type": "system", "subtype": "init", "session_id": SID}))
        self.assertEqual(ev[0]["kind"], "init")
        ev = cr.parse_line(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "text", "text": "olá"},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "a/b.py"}}]}}))
        self.assertEqual([e["kind"] for e in ev], ["text", "tool"])
        self.assertEqual(ev[1]["file"], "a/b.py")
        self.assertIn("b.py", ev[1]["text"])
        ev = cr.parse_line(json.dumps({"type": "result", "result": "feito", "session_id": SID,
                                       "total_cost_usd": 0.5, "is_error": False}))
        self.assertEqual((ev[0]["text"], ev[0]["cost_usd"]), ("feito", 0.5))
        self.assertEqual(cr.parse_line("não é json")[0]["kind"], "log")
        self.assertEqual(cr.parse_line(""), [])
        self.assertEqual(cr.parse_line(json.dumps({"type": "stream_event"})), [])

    def test_command_only_file_tools_and_stdin(self):
        argv = cr.command(self.db, "claude", "edit")
        self.assertEqual(argv[:5], ["claude", "-p", "--output-format", "stream-json",
                                    "--verbose"])
        self.assertIn("dontAsk", argv)
        for t in ("Read", "Edit", "Write", "Glob", "Grep"):
            self.assertIn(t, argv)
        self.assertFalse(any(a.startswith("Bash") for a in argv))
        self.assertNotIn("--resume", argv)
        self.db.set("claude_req_allow_tests", True)
        argv = cr.command(self.db, "claude", "edit")
        self.assertIn("Bash(python -m unittest:*)", argv)
        self.assertFalse(any(a == "Bash" for a in argv))           # nunca o Bash todo
        plan = cr.command(self.db, "claude", "plan", SID)
        self.assertIn("plan", plan)
        self.assertNotIn("Edit", plan)
        self.assertEqual(plan[plan.index("--resume") + 1], SID)
        with self.assertRaises(ValueError):
            cr.command(self.db, "claude", "edit", "x; rm -rf /")
        self.db.set("claude_req_model", "opus & calc")             # nome estranho: não vai
        self.assertNotIn("--model", cr.command(self.db, "claude", "edit"))
        self.db.set("claude_req_model", "sonnet")
        self.db.set("claude_req_effort", "high")
        self.db.set("claude_req_max_turns", 25)
        argv = cr.command(self.db, "claude", "edit", extra_dirs=[Path("/ok/dir"),
                                                                 Path("/x/a&b")])
        self.assertEqual(argv[argv.index("--model") + 1], "sonnet")
        self.assertEqual(argv[argv.index("--effort") + 1], "high")
        self.assertEqual(argv[argv.index("--max-turns") + 1], "25")
        self.assertIn("/ok/dir", argv)
        self.assertNotIn("/x/a&b", argv)

    def test_request_folder(self):
        base = self.tmp / "out"
        scr = FakeScreen([_It("FTP")])
        info = cr.screen_info(scr, None, self.repo)
        self.assertEqual(info["classe"], "FakeScreen")
        self.assertEqual(info["titulo"], "Ciclismo")
        folder = cr.new_folder(base, "Mudar o botão!")
        self.assertTrue(folder.name.endswith("mudar-o-botao"))
        (folder / "ecra.png").write_bytes(PNG)
        md = cr.write_request(folder, "Quero o botão à esquerda", info, cr.screen_context(scr),
                              ["ecra.png"], cr.rules(self.db), self.repo)
        text = md.read_text(encoding="utf-8")
        self.assertIn("Quero o botão à esquerda", text)
        self.assertIn("`FakeScreen`", text)
        self.assertIn("ecra.png", text)
        self.assertIn("contexto.json", text)
        self.assertIn("Regras do projeto", text)
        self.assertTrue((folder / "contexto.json").is_file())
        md2 = cr.write_request(folder, "E também Y", info, None, [], cr.rules(self.db),
                               self.repo, followup=True)
        self.assertEqual(md2.name, "pedido-2.md")
        self.assertNotIn("Regras do projeto", md2.read_text(encoding="utf-8"))
        self.assertIn("E também Y", cr.prompt_for(md2, self.repo))

    def test_rules_editable_and_default(self):
        self.assertEqual(cr.rules(self.db), cr.DEFAULT_RULES)
        cr.set_rules(self.db, "Só isto.")
        self.assertEqual(cr.rules(self.db), "Só isto.")
        cr.set_rules(self.db, None)
        self.assertEqual(cr.rules(self.db), cr.DEFAULT_RULES)

    def test_strava_screens(self):
        self.assertFalse(cr.shows_strava(FakeScreen([_It("a")])))
        self.assertTrue(cr.shows_strava(FakeScreen([_It("seg", ("strava", 1))])))
        self.assertTrue(cr.shows_strava(FakeScreen([_It("seg", "strava")])))

        class StravaListScreen(FakeScreen):
            pass
        self.assertTrue(cr.shows_strava(StravaListScreen()))

    def test_attachments(self):
        folder = cr.new_folder(self.tmp / "out", "x")
        src = self.tmp / "src"
        src.mkdir()
        (src / "a.png").write_bytes(PNG)
        (src / "b.JPG").write_bytes(PNG)
        (src / "c.txt").write_text("x")
        (src / "big.png").write_bytes(b"0" * 3 * 1024 * 1024)
        added, refused = cr.add_attachments(folder, [src / "a.png", src / "c.txt",
                                                     src / "big.png", src / "b.JPG"],
                                            [], limit=5, max_mb=2)
        self.assertEqual(added, ["anexo-1.png", "anexo-2.jpg"])
        self.assertEqual(sorted(refused), ["big.png", "c.txt"])
        added, refused = cr.add_attachments(folder, [src / "a.png"], ["x", "y"], limit=2,
                                            max_mb=2)
        self.assertEqual((added, refused), ([], ["a.png"]))

    def test_destination(self):
        self.assertEqual(cr.destination(self.db), "claude_code")
        self.db.set("claude_req_dest", "folder")
        self.assertEqual(cr.destination(self.db), "folder")
        self.db.set("claude_req_dest", "claude_code")
        self.db.set("claude_req_cli_path", str(self.tmp / "nao-existe"))
        self.assertEqual(cr.destination(self.db), "folder")
        self.assertIn("claude", cr.why_not_cli(self.db))
        self.db.set("claude_req_cli_path", str(self.cli))
        self.db.set("claude_req_repo_dir", str(self.tmp))       # sem main.py nem perennia/
        self.assertEqual(cr.destination(self.db), "folder")

    def test_run_fake_cli(self):
        argv = cr.command(self.db, str(self.cli), "edit")
        run = cr.Run(argv, "o pedido secreto", self.repo, timeout_s=30)()
        self.assertEqual(run.error, "")
        self.assertEqual(run.session_id, SID)
        self.assertEqual(run.result, "Mudei o botão para a esquerda.")
        self.assertAlmostEqual(run.cost_usd, 0.0421)
        self.assertEqual(run.edited, ["/x/perennia/ui/app.py"])
        self.assertEqual(run.log, ["aviso solto que não é JSON"])
        call = json.loads((self.repo / "fake_calls.jsonl").read_text().splitlines()[0])
        self.assertEqual(call["prompt"], "o pedido secreto")      # pelo stdin…
        self.assertNotIn("o pedido secreto", " ".join(call["args"]))   # …nunca nos argumentos

    def test_run_fail_and_cancel(self):
        argv = cr.command(self.db, str(self.cli), "edit")
        os.environ["FAKE_CLAUDE"] = "fail"
        self.addCleanup(os.environ.pop, "FAKE_CLAUDE", None)
        run = cr.Run(argv, "x", self.repo, timeout_s=30)()
        self.assertFalse(run.result)
        self.assertIn("2", run.error)
        self.assertIn("something broke", run.error)
        os.environ["FAKE_CLAUDE"] = "sleep"
        run = cr.Run(argv, "x", self.repo, timeout_s=30)
        th = threading.Thread(target=run)
        th.start()
        time.sleep(0.5)
        run.cancel()
        th.join(10)
        self.assertFalse(th.is_alive())
        self.assertTrue(run.cancelled)
        self.assertTrue(run.error)
        run = cr.Run(argv, "x", self.repo, timeout_s=0.5)()
        self.assertIn("tempo", run.error)

    def test_missing_cli(self):
        run = cr.Run([str(self.tmp / "nao-existe")], "x", self.repo)()
        self.assertIn("Claude Code", run.error)

    def test_chats_table(self):
        cid = cr.new_chat(self.db, {"classe": "Home", "titulo": "Início"}, "out/pedidos/x",
                          "claude_code", "edit")
        cr.add_message(self.db, cid, "user", "olá", ["ecra.png"])
        cr.add_message(self.db, cid, "assistant", "feito")
        cr.update_chat(self.db, cid, session_id="não é uuid", status="done")
        c = cr.chat(self.db, cid)
        self.assertEqual((c["session_id"], c["status"]), ("", "done"))
        cr.update_chat(self.db, cid, session_id=SID)
        cr.add_cost(self.db, cid, 0.25)
        cr.add_cost(self.db, cid, 0.25)
        c = cr.chat(self.db, cid)
        self.assertEqual((c["session_id"], c["cost_usd"]), (SID, 0.5))
        self.assertEqual([m["files"] for m in cr.messages(self.db, cid)], [["ecra.png"], []])
        self.assertEqual(cr.chats(self.db)[0]["first_text"], "olá")
        cr.delete_chat(self.db, cid)
        self.assertEqual(cr.chats(self.db), [])


class Settings(unittest.TestCase):
    def test_options_and_backup(self):
        keys = [o.key for o in options.OPTIONS if o.key.startswith("claude_req_")]
        self.assertIn("claude_req_dest", keys)
        self.assertIn("claude_req_timeout_min", keys)
        self.assertEqual(options.BY_KEY["claude_req_allow_tests"].default, False)
        comp = backup.BY_KEY["pedidos"]
        self.assertEqual(comp.tables, ("claude_chats", "claude_messages"))
        self.assertIn("claude_requests", backup.ENSURE_MODULES)
        self.assertNotIn("claude_req_rules", backup.SKIP_SETTINGS)
        from perennia.ui import keymap
        self.assertEqual(keymap.default("claude")[0], "F6")


@unittest.skipIf(os.name == "nt", "o «claude» falso é um script com #!")
class Gui(tg.GuiCase):
    def setUp(self):
        super().setUp()
        tmp = Path(self.tmp)
        self.repo = make_repo(tmp / "repo")
        self.cli = make_fake(tmp)
        db = self.app.db
        db.set("claude_req_cli_path", str(self.cli))
        db.set("claude_req_repo_dir", str(self.repo))

        def shot(path):
            Path(path).write_bytes(PNG)
            return True
        self.app.capture_screen = shot

    def chat(self):
        from perennia.ui import claude_screens as cs
        scr = self.app.current
        if not isinstance(scr, cs.ClaudeChatScreen):
            scr = self.app.stack[-2]
        self.assertIsInstance(scr, cs.ClaudeChatScreen)
        return scr

    def write(self, text: str) -> None:
        ed = self.app.current
        self.assertTrue(getattr(ed, "TEXT_EDITOR", False) or hasattr(ed, "on_text_saved"))
        ed.text = text
        ed.save()

    def row(self, scr, data):
        return next(it for it in scr.list.items if it.data == data)

    def test_f6_opens_editor_with_screen_and_saves_folder(self):
        from pyglet.window import key
        self.app.db.set("claude_req_dest", "folder")
        self.press(key.F6)
        scr = self.chat()
        self.assertEqual(scr.info["classe"], "MainMenu")
        self.assertTrue((scr.folder / "ecra.png").is_file())
        self.write("Neste ecrã quero o botão Treinos maior")
        scr = self.chat()
        self.assertIs(self.app.current, scr)
        self.assertTrue(self.row(scr, "send").enabled)
        self.assertEqual(scr.list.selected.data, "send")
        self.row(scr, "send").action()
        md = scr.folder / "pedido.md"
        self.assertTrue(md.is_file())
        text = md.read_text(encoding="utf-8")
        self.assertIn("Treinos maior", text)
        self.assertIn("MainMenu", text)
        c = cr.chats(self.app.db)[0]
        self.assertEqual(c["status"], "saved")
        self.assertFalse(Path(c["folder"]).is_absolute())        # relativa à pasta de dados
        roles = [m["role"] for m in cr.messages(self.app.db, c["id"])]
        self.assertEqual(roles, ["user", "note"])

    def test_send_to_fake_claude_and_continue(self):
        from pyglet.window import key
        self.press(key.F6)
        self.write("Mudar o botão")
        scr = self.chat()
        self.assertEqual(scr.dest, "claude_code")
        self.row(scr, "send").action()
        c = cr.chats(self.app.db)[0]
        self.assertEqual((c["status"], c["session_id"]), ("done", SID))
        msgs = cr.messages(self.app.db, c["id"])
        self.assertEqual([m["role"] for m in msgs], ["user", "steps", "assistant", "note"])
        self.assertIn("Mudei o botão", msgs[2]["text"])
        self.assertIn("app.py", msgs[3]["text"])
        labels = [it.label for it in self.chat().list.items]
        self.assertIn("Mudei o botão para a esquerda.", labels)
        # a mensagem seguinte continua a mesma sessão
        self.chat().draft = "E agora a cor"
        self.row(self.chat(), "send").action()
        calls = [json.loads(x) for x in
                 (self.repo / "fake_calls.jsonl").read_text().splitlines()]
        self.assertEqual(len(calls), 2)
        self.assertNotIn("--resume", calls[0]["args"])
        self.assertEqual(calls[1]["args"][calls[1]["args"].index("--resume") + 1], SID)
        self.assertIn("E agora a cor", calls[1]["prompt"])
        self.assertTrue((scr.folder / "pedido-2.md").is_file())

    def test_drop_image_and_leave_without_sending(self):
        from pyglet.window import key
        self.press(key.F6)
        self.write("x")
        scr = self.chat()
        img = Path(self.tmp) / "foto.png"
        img.write_bytes(PNG)
        self.app._on_file_drop(0, 0, [str(img)])
        self.assertEqual(scr.attachments, ["anexo-1.png"])
        self.assertTrue((scr.folder / "anexo-1.png").is_file())
        folder = scr.folder
        self.press(key.ESCAPE)
        self.assertNotIsInstance(self.app.current, type(scr))
        self.assertFalse(folder.exists())                 # sem enviar, a pasta não fica

    def test_saved_folder_must_be_inside_requests(self):
        from perennia.ui import claude_screens as cs
        inside = self.app.out_dir(cr.FOLDER_KEY) / "20261219-x"
        self.assertEqual(cs.load_folder(self.app, cs.store_folder(self.app, inside)), inside)
        self.assertIsNone(cs.load_folder(self.app, "../../fora"))
        self.assertIsNone(cs.load_folder(self.app, "/etc"))

    def test_strava_screen_sends_no_image(self):
        from perennia.ui import claude_screens as cs
        from perennia.ui.widgets import Item
        cur = self.app.current
        cur.list.items.append(Item("Segmento", data=("strava", 1)))
        self.app.push(cs.ClaudeChatScreen(self.app, source=cur))
        scr = self.chat()
        self.assertTrue(scr.strava)
        self.assertFalse(scr.with_shot or scr.with_context)
        self.assertFalse((scr.folder / "ecra.png").exists())

    def test_history_and_topbar_button(self):
        from perennia.ui import claude_screens as cs
        self.app.db.set("claude_req_dest", "folder")
        self.app.open_claude()
        self.write("pedido antigo")
        self.row(self.chat(), "send").action()
        self.row(self.chat(), "history").action()
        hist = self.app.current
        self.assertIsInstance(hist, cs.ClaudeHistoryScreen)
        self.assertIn("pedido antigo", hist.list.items[0].label)
        tb = self.app.topbar
        self.assertNotIn("claude", tb.hidden)
        self.app.db.set("claude_req_topbar", False)
        self.app.refresh_claude_button()
        self.assertIn("claude", tb.hidden)
        r = tb.buttons["claude"][0]
        self.assertNotEqual(tb.hit(r.x, self.app.window.height - 5), "claude")


if __name__ == "__main__":
    unittest.main()
