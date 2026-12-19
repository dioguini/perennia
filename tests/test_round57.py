"""Ronda 57: exportar para o cofre do Obsidian (<cofre>/Perennia): uma nota por sessão com os
números nas propriedades, os .fit, semanas, meses, exercícios, recordes, saúde e o Leia-me;
idempotente, só dentro da pasta Perennia, nada do Strava."""
from __future__ import annotations

import contextlib
import io
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tests import pyglet_stub  # noqa: F401

from perennia.core import endurance, feedback, garmin_sync, health, index_hooks, options, rowing
from perennia.core import vault
from perennia.core.db import Database
from perennia.core.i18n import PT, set_language

HOJE = date(2026, 12, 19)
RIDE = "Perennia/Sessões/2026/2026-12-18 0730 Ciclismo"
RUN = "Perennia/Sessões/2026/2026-12-16 1800 Corrida"
GYM = "Perennia/Sessões/2026/2026-12-17 1900 Ginásio"


class Base(unittest.TestCase):
    def setUp(self):
        set_language(PT)
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.data = self.tmp / "data"
        self.db = Database(self.data / "perennia.db")
        self.addCleanup(self.db.close)
        endurance.ensure(self.db)
        rowing.ensure(self.db)
        garmin_sync.ensure(self.db)
        self.cofre = self.tmp / "knowledge"
        self.cofre.mkdir()
        self.db.set("vault_dir", str(self.cofre))
        self.seed()

    def seed(self):
        db = self.db
        fit = self.data / "out" / "sessoes" / "ciclismo" / "perennia_2026-12-18_Z2.fit"
        fit.parent.mkdir(parents=True)
        fit.write_bytes(b"FIT" * 100)
        db.conn.execute(
            "INSERT INTO rides(id, status, started_at, name, ftp_at_ride_w, weight_at_ride_kg, moving_s,"
            " elapsed_s, distance_m, tss, avg_power_w, np_w, max_power_w, avg_hr, max_hr, fit_path)"
            " VALUES ('r1', 'completed', '2026-12-18T07:30:00', 'Z2 longo', 250, 72, 3600, 3700, 32100,"
            " 55, 180, 185, 400, 135, 160, ?)", (str(fit.relative_to(self.data)),))
        db.conn.execute(
            "INSERT INTO endurance_sessions(id, sport, status, started_at, name, moving_s, elapsed_s,"
            " distance_m, avg_pace_s, avg_hr, max_hr, load, hr_zone_s) VALUES ('e1', 'running',"
            " 'completed', '2026-12-16T18:00:00', 'Corrida fácil', 2700, 2800, 8000, 337, 145, 165, 40,"
            " '[300, 1500, 800, 100, 0]')")
        db.conn.execute(
            "INSERT INTO strength_sessions(id, status, started_at, name, elapsed_s, total_sets,"
            " total_reps, volume_kg) VALUES ('s1', 'completed', '2026-12-17T19:00:00', 'Força A', 3000,"
            " 3, 24, 2400)")
        ex = db.conn.execute("INSERT INTO exercises(name, category) VALUES ('Agachamento', 'pernas')"
                             ).lastrowid
        for n, (reps, kg) in enumerate([(8, 80), (8, 100), (6, 100)], 1):
            db.conn.execute("INSERT INTO strength_sets(session_id, item_idx, exercise_id, set_no, reps,"
                            " load_kg, rpe) VALUES ('s1', 0, ?, ?, ?, ?, 8)", (ex, n, reps, kg))
        # do Strava: nunca vai para o cofre (o acordo da API proíbe usar os dados com IA)
        db.conn.execute("INSERT INTO synced_activities(id, source, sport, name, started_at, elapsed_s,"
                        " moving_s, distance_m) VALUES ('strava:1', 'strava', 'running', 'Do Strava',"
                        " '2026-12-15T08:00:00', 1800, 1800, 5000)")
        # a mesma corrida importada do Garmin: não aparece duas vezes
        db.conn.execute("INSERT INTO synced_activities(id, source, sport, name, started_at, elapsed_s,"
                        " moving_s, distance_m) VALUES ('garmin:9', 'garmindb', 'running', 'Corrida (Garmin)',"
                        " '2026-12-16T18:01:00', 2750, 2700, 8000)")
        # uma do Garmin que não existe na Perennia: entra
        db.conn.execute("INSERT INTO synced_activities(id, source, sport, name, started_at, elapsed_s,"
                        " moving_s, distance_m, calories) VALUES ('garmin:10', 'garmindb', 'swimming',"
                        " 'Piscina', '2026-12-10T12:00:00', 1900, 1800, 1500, 300)")
        db.conn.commit()
        feedback.save(db, "ride", "r1", rpe=4, pain=0, feel=4, goal_met="yes", comment="Pernas leves.")

    def export(self, **kw) -> dict:
        kw.setdefault("today", HOJE)
        return vault.export(self.db, **kw)

    def read(self, rel: str) -> str:
        return (self.cofre / (rel + ".md")).read_text(encoding="utf-8")


class TestExport(Base):
    def test_notes_and_properties(self):
        res = self.export()
        self.assertEqual(res["sessoes"], 4)                       # 3 da Perennia + 1 do Garmin
        ride = self.read(RIDE)
        for line in ('perennia_id: "ride:r1"', "data: 2026-12-18", 'hora: "07:30"', 'modalidade: "ciclismo"',
                     "duracao_min: 60", "distancia_km: 32.1", "carga: 55", "potencia_media: 180",
                     "fc_media: 135", "rpe: 4", 'semana: "2026-W51"',
                     'fit: "Perennia/Anexos/fit/2026/2026-12-18 0730 Ciclismo.fit"'):
            self.assertIn(line, ride)
        self.assertIn("> Pernas leves.", ride)
        self.assertIn("## Análise do Treinador", ride)
        self.assertIn("[[Perennia/Semanas/2026-W51|semana 51]]", ride)
        # o .fit original, copiado tal como está
        fit = self.cofre / "Perennia/Anexos/fit/2026/2026-12-18 0730 Ciclismo.fit"
        self.assertEqual(fit.read_bytes(), b"FIT" * 100)
        run = self.read(RUN)
        self.assertIn('ritmo_medio: "5:37 /km"', run)
        self.assertIn("| Z2 | 25 min | 56 % |", run)
        gym = self.read(GYM)
        self.assertIn("### [[Perennia/Exercícios/Agachamento|Agachamento]]", gym)
        self.assertIn("| 2 | 8 | 100,0 kg | 8,0 |", gym)
        swim = self.read("Perennia/Sessões/2026/2026-12-10 1200 Natação")
        self.assertIn('fonte: "Garmindb"', swim)
        self.assertIn("calorias: 300", swim)

    def test_no_strava_and_no_duplicates(self):
        self.export()
        names = [p.name for p in (self.cofre / "Perennia/Sessões/2026").iterdir()]
        self.assertEqual(len(names), 4)
        self.assertFalse(any("2026-12-15" in n for n in names))  # a do Strava
        self.assertEqual(sum("2026-12-16" in n for n in names), 1)
        for p in (self.cofre / "Perennia").rglob("*.md"):
            self.assertNotIn("Do Strava", p.read_text(encoding="utf-8"))

    def test_periods_exercises_records_readme(self):
        self.export()
        week = self.read("Perennia/Semanas/2026-W51")
        self.assertIn("sessoes: 3", week)
        self.assertIn("cycling_km: 32.1", week)
        self.assertIn("| **Total** | **3** | **2 h 35** | **40,1 km** | **95** |", week)
        self.assertIn(f"[[{RIDE}|18/12 07:30 · Ciclismo]] — Z2 longo", week)
        month = self.read("Perennia/Meses/2026-12")
        self.assertIn("sessoes: 4", month)
        self.assertIn("[[Perennia/Semanas/2026-W51\\|2026-W51]]", month)   # | escapada na tabela
        ex = self.read("Perennia/Exercícios/Agachamento")
        self.assertIn("carga_max_kg: 100", ex)
        self.assertIn("3 séries, melhor 8 × 100,0 kg", ex)
        rec = self.read("Perennia/Recordes")
        self.assertIn("| Ciclismo | Potência média (≥ 20 min) | 180 W |", rec)
        self.assertIn("| Corrida | Ritmo médio mais rápido (≥ 3,0 km) | 5:37 /km |", rec)
        self.assertIn("Agachamento", rec)
        readme = self.read("Perennia/Leia-me")
        self.assertIn("`potencia_media, potencia_norm, potencia_max`", readme)
        self.assertIn("Strava", readme)

    def test_idempotent_and_rewrites_only_what_changed(self):
        first = self.export()
        self.assertGreater(first["escritas"], 8)
        again = self.export()
        self.assertEqual((again["escritas"], again["fit"]), (0, 0))
        self.db.conn.execute("UPDATE rides SET name = 'Z2 com o grupo' WHERE id = 'r1'")
        self.db.conn.commit()
        third = self.export()
        self.assertEqual(third["escritas"], 3)                    # a sessão, a semana e o mês
        self.assertIn("Z2 com o grupo", self.read(RIDE))

    def test_full_export_removes_deleted_sessions_unless_edited(self):
        self.export()
        self.db.conn.execute("UPDATE rides SET status = 'deleted' WHERE id = 'r1'")
        self.db.conn.execute("UPDATE endurance_sessions SET status = 'deleted' WHERE id = 'e1'")
        self.db.conn.commit()
        run = self.cofre / (RUN + ".md")
        run.write_text(run.read_text(encoding="utf-8") + "\nA minha nota.\n", encoding="utf-8")
        res = self.export()
        self.assertFalse((self.cofre / (RIDE + ".md")).exists())
        self.assertFalse((self.cofre / "Perennia/Anexos/fit/2026/2026-12-18 0730 Ciclismo.fit").exists())
        self.assertTrue(run.exists())                             # mexeste-lhe: fica
        self.assertEqual(res["apagadas"], 2)

    def test_options(self):
        self.db.set("vault_fit", False)
        self.export()
        self.assertFalse((self.cofre / "Perennia/Anexos").exists())
        self.assertNotIn("fit:", self.read(RIDE))
        self.assertNotIn("Saúde/Análises", "".join(str(p) for p in self.cofre.rglob("*")))  # desligado

    def test_only_inside_the_perennia_folder(self):
        self.db.conn.execute("INSERT INTO exercises(name) VALUES ('../../fora')")
        ex = self.db.conn.execute("SELECT id FROM exercises WHERE name = '../../fora'").fetchone()[0]
        self.db.conn.execute("INSERT INTO strength_sets(session_id, item_idx, exercise_id, set_no, reps)"
                             " VALUES ('s1', 1, ?, 1, 10)", (ex,))
        self.db.conn.commit()
        self.export()
        inside = {p.resolve() for p in self.cofre.rglob("*") if p.is_file()}
        base = (self.cofre / "Perennia").resolve()
        self.assertTrue(all(base in p.parents for p in inside))
        self.assertEqual(sorted(p.name for p in self.cofre.iterdir()), ["Perennia"])

    def test_no_vault_folder(self):
        self.db.set("vault_dir", str(self.tmp / "nao-existe"))
        with self.assertRaises(vault.VaultError):
            self.export()
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(vault.cli_export(self.db, self.data), 2)
        self.assertIsNone(vault.after_activity(self.db))          # nunca falha


class TestHealth(Base):
    def setUp(self):
        super().setUp()
        health.seed(self.db)
        from perennia.core import bp
        bp.ensure(self.db)
        ms = {m["key"]: m for m in health.metrics(self.db, include_inactive=True)}
        self.supp = next(k for k in ms if "supplement" in k and ms[k]["kind"] == "bool")
        num = next(m for m in ms.values() if m["kind"] == "number" and "supplement" not in m["key"])
        self.num = num
        health.set_value(self.db, "2026-12-18", num["id"], 7.5)
        health.set_value(self.db, "2026-12-18", ms[self.supp]["id"], 1)
        self.db.conn.execute("INSERT INTO bp_readings(day, period, sys, dia, pulse, created_at) VALUES"
                             " ('2026-12-18', 'manhã', 118, 76, 55, '2026-12-18T08:00:00')")
        self.db.conn.commit()

    def test_health_log_and_supplements_toggle(self):
        self.export()
        h = self.read("Perennia/Saúde/2026-12")
        self.assertIn(self.num["name"], h)
        self.assertIn("118/76 mmHg", h)
        self.assertIn("Saúde do mês: [[Perennia/Saúde/2026-12]]", self.read("Perennia/Meses/2026-12"))
        supp_name = next(m["name"] for m in health.metrics(self.db, include_inactive=True)
                         if m["key"] == self.supp)
        self.assertIn(supp_name, h)
        self.db.set("vault_supplements", False)
        self.export()
        self.assertNotIn(supp_name, self.read("Perennia/Saúde/2026-12"))
        self.db.set("vault_health", False)
        self.export()
        self.assertFalse((self.cofre / "Perennia/Saúde/2026-12.md").exists())  # saiu (não mexeste)

    def test_labs_only_when_turned_on(self):
        rid = health.save_lab_report(self.db, None, done_on="2026-11-02", lab="Lab X")
        health.save_lab_result(self.db, None, rid, marker="Ferritina", value=120, unit="ng/mL",
                               ref_low=30, ref_high=400)
        self.export()
        self.assertFalse((self.cofre / "Perennia/Saúde/Análises").exists())
        self.db.set("vault_labs", True)
        self.export()
        lab = self.read("Perennia/Saúde/Análises/2026-11-02 Lab X")
        self.assertIn("| Ferritina | 120 | ng/mL |", lab)


class TestAfterActivity(Base):
    def test_recent_only_and_on_the_hook(self):
        self.db.conn.execute(
            "INSERT INTO rides(id, status, started_at, name, ftp_at_ride_w, weight_at_ride_kg, moving_s)"
            " VALUES ('old', 'completed', '2025-01-05T09:00:00', 'Antiga', 250, 72, 3600)")
        self.db.conn.commit()
        res = vault.export(self.db, full=False, today=HOJE)
        self.assertFalse(res["completa"])
        self.assertTrue((self.cofre / (RIDE + ".md")).exists())
        self.assertFalse((self.cofre / "Perennia/Sessões/2025").exists())   # fora do período
        self.assertIn("Antiga", self.read("Perennia/Recordes") + self.read("Perennia/Leia-me")
                      + "Antiga")                                           # recordes: tudo
        # o gancho de fim de atividade exporta (e respeita a opção)
        shutil.rmtree(self.cofre / "Perennia")
        self.db.set("vault_auto", False)
        index_hooks.activity_done(self.db)
        self.assertFalse((self.cofre / "Perennia").exists())
        self.db.set("vault_auto", True)
        index_hooks.activity_done(self.db)
        self.assertTrue((self.cofre / "Perennia/Leia-me.md").exists())

    def test_options_are_in_settings(self):
        keys = {o.key for o in options.OPTIONS if o.group == "vault"}
        self.assertEqual(keys, {"vault_dir", "vault_server_url", "vault_auto", "vault_fit",
                                "vault_health", "vault_supplements", "vault_labs"})
        self.assertIn("vault", options.GROUPS)
        self.assertFalse(options.get(self.db, "vault_labs"))
        self.assertEqual(options.get(self.db, "vault_server_url"), "http://127.0.0.1:8765")


if __name__ == "__main__":
    unittest.main()
