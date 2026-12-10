"""Ronda 49: os treinos virtuais importados do Garmin Connect (Zwift, MyWhoosh…) — o .fit vem
com o nome original, sem o número da atividade, e liga-se pela hora de início; o leitor de .fit
aceita ficheiros com o tamanho do cabeçalho errado ou cortados; a cadência entra no gráfico."""
from __future__ import annotations

import importlib
import json
import shutil
import struct
import sys
import unittest
from datetime import timedelta
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import fit_decode
from perennia.core import garmin_sync as gs
from perennia.core import session_review as sr

tg = sys.modules.get("test_gui") or importlib.import_module("tests.test_gui")
t9 = sys.modules.get("test_round9") or importlib.import_module("tests.test_round9")
t36 = sys.modules.get("test_round36") or importlib.import_module("tests.test_round36")


class VirtualRide(tg.GuiCase):
    """Uma «Zwift ride» do Garmin Connect: o .fit chama-se «2026-12-01-18-30-12.fit»."""

    def setup_ride(self, with_json: bool = True, shift_s: float = 0.0, name: str =
                   "2026-12-01-18-30-12.fit") -> Path:
        db = self.app.db
        self.dbs = gs.db_dir(db)
        fit_dir = self.dbs.parent / "FitFiles" / "Activities"
        fit_dir.mkdir(parents=True, exist_ok=True)
        src = t9._write_fit(Path(self.tmp) / "zwift.fit", minutes=20)
        start = fit_decode.decode(src)["session"][0]["start_time"]      # UTC
        when = start + timedelta(seconds=shift_s)
        local = when.astimezone().replace(tzinfo=None)
        t36.garmin_activities(self.dbs, [("555555", "Zwift - Watopia", "cycling",
                                          "virtual_activity", local.isoformat(sep=" "),
                                          "00:20:00", "00:20:00", 8.4, 60, 150, 170, 300, 40)])
        dst = fit_dir / name
        shutil.copy(src, dst)
        if with_json:
            (fit_dir / "activity_555555.json").write_text(json.dumps(
                {"activityId": 555555, "startTimeGMT": when.strftime("%Y-%m-%d %H:%M:%S")}))
        return dst


class TestMatchByTime(VirtualRide):
    def test_odd_name_matched_by_the_json_start(self):
        dst = self.setup_ride()
        rep = gs.import_activities(self.app.db, self.dbs)
        self.assertEqual(rep["detailed"], 1)
        r = self.app.db.conn.execute("SELECT fit_file, avg_power_w FROM synced_activities"
                                     " WHERE id='garmin:555555'").fetchone()
        self.assertEqual(Path(r["fit_file"]), dst)
        self.assertGreater(r["avg_power_w"], 0)
        recs = sr.imported_records(self.app.db, "garmin:555555")
        self.assertTrue(any(recs["power"]) and any(recs["hr"]) and any(recs["cadence"]))

    def test_without_json_the_local_start_is_used(self):
        self.setup_ride(with_json=False, shift_s=30)
        self.assertEqual(gs.import_activities(self.app.db, self.dbs)["detailed"], 1)

    def test_too_far_is_not_matched_and_the_record_says_so(self):
        from perennia.ui.imported_screens import get, rows_for
        self.setup_ride(with_json=False, shift_s=3600)
        self.assertEqual(gs.import_activities(self.app.db, self.dbs)["detailed"], 0)
        rows = rows_for(self.app.db, get(self.app.db, "garmin:555555"), self.app)
        row = next(i for i in rows if i.label == "Ficheiro .fit")
        self.assertEqual(row.value, "não encontrado")
        self.assertIn("cadência", row.detail)
        # nem com a folga máxima (900 s): uma hora não é a mesma atividade
        self.app.db.set("fit_match_tolerance_s", 900)
        self.app.db.conn.execute("UPDATE synced_activities SET fit_file = NULL")
        self.assertEqual(gs.fit_details(self.app.db, self.dbs), 0)      # 1 h > 900 s

    def test_start_times_are_cached(self):
        self.setup_ride()
        calls = []
        real = gs._fit_start
        gs._fit_start = lambda p: calls.append(p) or real(p)
        try:
            gs.import_activities(self.app.db, self.dbs)
            self.app.db.conn.execute("UPDATE synced_activities SET fit_file = NULL")
            gs.fit_details(self.app.db, self.dbs)
        finally:
            gs._fit_start = real
        self.assertEqual(len(calls), 1)

    def test_files_marked_broken_are_read_again_once(self):
        self.setup_ride()
        gs.ensure(self.app.db)
        gs.import_activities(self.app.db, self.dbs)
        self.app.db.conn.execute("UPDATE synced_activities SET fit_file = '!x.fit'")
        self.app.db.set("garmin_fit_retry_r49", False)
        self.assertEqual(gs.fit_details(self.app.db, self.dbs), 1)
        self.app.db.conn.execute("UPDATE synced_activities SET fit_file = '!x.fit'")
        self.assertEqual(gs.fit_details(self.app.db, self.dbs), 0)      # só uma vez

    def test_the_chart_has_cadence(self):
        from perennia.core import feedback as fbm
        self.setup_ride()
        gs.import_activities(self.app.db, self.dbs)
        sess = fbm.load_session(self.app.db, "imported", "garmin:555555")
        names = [n for n, _v, _c in sr.series(self.app.db, sess)["lines"]]
        self.assertEqual(names, ["Potência (W)", "FC (bpm)", "Altitude (m)", "Cadência (rpm)"])


class TestTolerantDecoder(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.tmp = Path(tempfile.mkdtemp())
        self.src = t9._write_fit(self.tmp / "a.fit", minutes=5)
        self.n = len(fit_decode.decode(self.src)["record"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _with_size(self, size: int) -> Path:
        data = bytearray(self.src.read_bytes())
        struct.pack_into("<I", data, 4, size)
        p = self.tmp / f"s{size}.fit"
        p.write_bytes(bytes(data))
        return p

    def test_wrong_header_size(self):
        self.assertEqual(len(fit_decode.decode(self._with_size(0))["record"]), self.n)
        self.assertEqual(len(fit_decode.decode(self._with_size(10 ** 8))["record"]), self.n)

    def test_cut_in_the_middle(self):
        data = self.src.read_bytes()
        p = self.tmp / "cut.fit"
        p.write_bytes(data[: len(data) // 2])
        recs = fit_decode.decode(p)["record"]
        self.assertTrue(0 < len(recs) < self.n)
        p.write_bytes(data[:20])
        with self.assertRaises(fit_decode.FitError):
            fit_decode.decode(p)

    def test_compressed_timestamps_get_a_time(self):
        # um registo com cabeçalho de tempo comprimido a seguir a um normal
        data = bytearray()
        body = bytearray()
        # definição local 0: record (20), campos 253 (uint32) e 3 (FC, uint8)
        body += bytes([0x40, 0, 0]) + struct.pack("<H", 20) + bytes([2, 253, 4, 0x86, 3, 1, 2])
        body += bytes([0x00]) + struct.pack("<I", 1_000_000_000) + bytes([140])
        # tempo comprimido, local 0, +3 s: só os campos (o 253 ainda vem, ignora-se)
        body += bytes([0x80 | ((1_000_000_000 + 3) & 0x1F)]) + struct.pack("<I", 0) + bytes([141])
        hdr = bytearray([14, 0x10]) + struct.pack("<H", 2100) + struct.pack("<I", len(body))
        hdr += b".FIT" + b"\x00\x00"
        data = hdr + body + b"\x00\x00"
        p = self.tmp / "c.fit"
        p.write_bytes(bytes(data))
        recs = fit_decode.decode(p)["record"]
        self.assertEqual(len(recs), 2)
        self.assertEqual((recs[1]["timestamp"] - recs[0]["timestamp"]).total_seconds(), 3)


if __name__ == "__main__":
    unittest.main()
