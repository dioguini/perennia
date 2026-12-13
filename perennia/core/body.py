"""Medições corporais (ronda 52): pregas (adipómetro) e perímetros (fita), e a composição.

Cada **medição** (`body_sessions`) é um momento: o dia, a hora, o peso, as pregas que se mediram
(o «protocolo»), o adipómetro e a fita usados, e uma nota. Cada **local** (`body_values`) guarda
as leituras que fizeste (2–3 por prega é o habitual) e o valor que conta (a mediana ou a média,
opção `body_reading_mode`).

Daqui sai a **% de massa gorda** por várias fórmulas, lado a lado:

* **Jackson-Pollock 7 pregas** (peitoral, axilar média, tricipital, subescapular, abdominal,
  suprailíaca, coxa) e **3 pregas** (homem: peitoral, abdominal, coxa; mulher: tricipital,
  suprailíaca, coxa) — dão a densidade corporal, com a idade e o sexo;
* **Durnin-Womersley 4 pregas** (bicipital, tricipital, subescapular, suprailíaca) — densidade
  pelo logaritmo da soma, com coeficientes por idade e sexo;
* a densidade passa a % pela equação de **Siri** ou de **Brožek** (opção `body_density_eq`);
* **Marinha dos EUA** (Hodgdon e Beckett), só com a fita: pescoço, abdómen (homem) ou cintura e
  anca (mulher), e a altura.

A principal (opção `body_fat_method`; por omissão a melhor que as medidas permitem) dá a
**massa gorda** e a **massa magra** em kg, o **FFMI** e a **categoria** (limiares das opções).
Também se calculam o **IMC**, a **cintura/altura** e a **cintura/anca**.

Uma fórmula de pregas é uma **estimativa** (±3–4 % face a métodos de referência). O que mais
vale é a **tendência**: medir sempre nos mesmos pontos, com o mesmo adipómetro, à mesma hora.
Por isso cada medição guarda o instrumento e a comparação com a anterior avisa quando mudou.

Com a opção `body_sync_diary`, a % de massa gorda, a cintura e o peso de cada medição passam ao
diário (origem «body»), para as Tendências, a Análise AdHoc e a Longevidade os verem — sem
substituir um valor que tenhas escrito à mão nesse dia.
"""
from __future__ import annotations

import json
import math
import re
import statistics
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from . import health, options
from .db import Database, now_iso
from .i18n import tr

SOURCE = "body"                      # a origem dos valores que esta parte grava no diário
SKINFOLD, GIRTH = "skinfold", "girth"
MAX_READINGS = 5                     # leituras guardadas por local
NOTE_MAX = 400
INSTRUMENT_MAX = 40                  # carateres do nome de um adipómetro ou de uma fita
MAX_INSTRUMENTS = 10
INSTRUMENT_KEYS = {"caliper": "body_calipers", "tape": "body_tapes"}


@dataclass(frozen=True)
class Site:
    key: str
    kind: str                         # SKINFOLD (mm) ou GIRTH (cm)
    pt: str
    en: str
    how_pt: str
    how_en: str
    lo: float                         # limites de plausibilidade (um erro de escrita)
    hi: float

    def name(self) -> str:
        return tr(self.pt, self.en)

    def how(self) -> str:
        return tr(self.how_pt, self.how_en)

    @property
    def unit(self) -> str:
        return "mm" if self.kind == SKINFOLD else "cm"


SITES: tuple[Site, ...] = (
    # ---- pregas (mm): sempre do lado direito, com o adipómetro 1 cm abaixo dos dedos
    Site("chest", SKINFOLD, "Peitoral", "Chest",
         "diagonal, a meio entre a axila e o mamilo (mulher: a 1/3 da axila)",
         "diagonal, halfway between armpit and nipple (women: 1/3 from the armpit)", 2, 70),
    Site("midaxillary", SKINFOLD, "Axilar média", "Midaxillary",
         "vertical, na linha a meio da axila, à altura da ponta do esterno",
         "vertical, on the mid-armpit line, level with the tip of the sternum", 2, 70),
    Site("triceps", SKINFOLD, "Tricipital", "Triceps",
         "vertical, atrás do braço, a meio entre o ombro e o cotovelo",
         "vertical, back of the arm, halfway between shoulder and elbow", 2, 70),
    Site("subscapular", SKINFOLD, "Subescapular", "Subscapular",
         "diagonal (45°), 1–2 cm abaixo da ponta da omoplata",
         "diagonal (45°), 1–2 cm below the tip of the shoulder blade", 2, 80),
    Site("abdominal", SKINFOLD, "Abdominal", "Abdominal",
         "vertical, 2 cm à direita do umbigo", "vertical, 2 cm right of the navel", 2, 80),
    Site("suprailiac", SKINFOLD, "Suprailíaca", "Suprailiac",
         "diagonal, logo acima do osso da anca, na linha da frente da axila",
         "diagonal, just above the hip bone, on the front armpit line", 2, 80),
    Site("thigh", SKINFOLD, "Coxa", "Thigh",
         "vertical, à frente, a meio entre a virilha e o topo da rótula",
         "vertical, front, halfway between groin and top of the kneecap", 2, 80),
    Site("biceps", SKINFOLD, "Bicipital", "Biceps",
         "vertical, à frente do braço, a meio do bíceps",
         "vertical, front of the arm, mid-biceps", 1, 50),
    Site("calf", SKINFOLD, "Geminal (perna)", "Calf",
         "vertical, no lado de dentro da perna, onde é mais grossa",
         "vertical, inner side of the leg, at its widest", 2, 60),
    # ---- perímetros (cm): fita justa, sem apertar, paralela ao chão
    Site("neck", GIRTH, "Pescoço", "Neck",
         "logo abaixo da maçã de Adão", "just below the Adam's apple", 20, 70),
    Site("shoulders", GIRTH, "Ombros", "Shoulders",
         "à volta da parte mais larga dos ombros", "around the widest part of the shoulders",
         60, 180),
    Site("chest_girth", GIRTH, "Peito", "Chest",
         "à altura dos mamilos, no fim de uma expiração normal",
         "at nipple level, at the end of a normal breath out", 50, 180),
    Site("waist", GIRTH, "Cintura", "Waist",
         "no ponto mais estreito, entre as costelas e a anca",
         "at the narrowest point, between ribs and hip", 40, 200),
    Site("abdomen", GIRTH, "Abdómen (umbigo)", "Abdomen (navel)",
         "à altura do umbigo, sem encolher a barriga", "at navel level, belly relaxed", 40, 200),
    Site("hips", GIRTH, "Anca", "Hips",
         "na parte mais saliente dos glúteos", "around the widest part of the buttocks", 50, 200),
    Site("arm", GIRTH, "Braço (relaxado)", "Arm (relaxed)",
         "a meio entre o ombro e o cotovelo, braço caído",
         "halfway between shoulder and elbow, arm hanging", 15, 70),
    Site("arm_flexed", GIRTH, "Braço (contraído)", "Arm (flexed)",
         "no ponto mais grosso do bíceps contraído", "at the thickest point of the flexed biceps",
         15, 75),
    Site("forearm", GIRTH, "Antebraço", "Forearm",
         "no ponto mais grosso, braço esticado", "at the thickest point, arm straight", 12, 55),
    Site("wrist", GIRTH, "Pulso", "Wrist",
         "logo acima do osso do pulso", "just above the wrist bone", 10, 30),
    Site("thigh_girth", GIRTH, "Coxa", "Thigh",
         "1 cm abaixo da prega do glúteo", "1 cm below the buttock crease", 30, 110),
    Site("calf_girth", GIRTH, "Perna (gémeo)", "Calf",
         "no ponto mais grosso da perna", "at the widest point of the calf", 20, 70),
)
SITE: dict[str, Site] = {s.key: s for s in SITES}
SKINFOLDS = tuple(s.key for s in SITES if s.kind == SKINFOLD)
GIRTHS = tuple(s.key for s in SITES if s.kind == GIRTH)

JP7 = ("chest", "midaxillary", "triceps", "subscapular", "abdominal", "suprailiac", "thigh")
JP3 = {"male": ("chest", "abdominal", "thigh"), "female": ("triceps", "suprailiac", "thigh")}
DW4 = ("biceps", "triceps", "subscapular", "suprailiac")

PROTOCOLS = ("jp3", "jp7", "dw4", "all", "tape")
METHODS = ("jp7", "jp3", "dw4", "navy")          # a ordem do «auto»
METHOD_NAMES = {"jp7": ("Jackson-Pollock 7 pregas", "Jackson-Pollock 7 sites"),
                "jp3": ("Jackson-Pollock 3 pregas", "Jackson-Pollock 3 sites"),
                "dw4": ("Durnin-Womersley 4 pregas", "Durnin-Womersley 4 sites"),
                "navy": ("Marinha dos EUA (fita)", "US Navy (tape)")}

# Durnin e Womersley (1974): densidade = c − m · log10(soma das 4 pregas), por idade e sexo
DW_COEFFS = {
    "male": ((20, 1.1620, 0.0630), (30, 1.1631, 0.0632), (40, 1.1422, 0.0544),
             (50, 1.1620, 0.0700), (999, 1.1715, 0.0779)),
    "female": ((20, 1.1549, 0.0678), (30, 1.1599, 0.0717), (40, 1.1423, 0.0632),
               (50, 1.1333, 0.0612), (999, 1.1339, 0.0645)),
}
CATEGORIES = ("essential", "athlete", "fit", "average", "high")
CATEGORY_NAMES = {"essential": ("Essencial", "Essential"), "athlete": ("Atleta", "Athlete"),
                  "fit": ("Em forma", "Fit"), "average": ("Média", "Average"),
                  "high": ("Elevada", "High")}
CATEGORY_TONES = {"essential": "warn", "athlete": "good", "fit": "good", "average": "info",
                  "high": "warn"}


# ====================================================================== tabelas


def ensure(db: Database) -> None:
    db.conn.executescript("""
    CREATE TABLE IF NOT EXISTS body_sessions (
      id         INTEGER PRIMARY KEY,
      day        TEXT NOT NULL,
      at         TEXT,
      weight_kg  REAL,
      protocol   TEXT NOT NULL DEFAULT '',
      caliper    TEXT,
      tape       TEXT,
      notes      TEXT,
      source     TEXT NOT NULL DEFAULT 'manual',
      created_at TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS ix_body_day ON body_sessions(day);
    CREATE TABLE IF NOT EXISTS body_values (
      id         INTEGER PRIMARY KEY,
      session_id INTEGER NOT NULL REFERENCES body_sessions(id) ON DELETE CASCADE,
      site       TEXT NOT NULL,
      kind       TEXT NOT NULL,
      readings   TEXT NOT NULL,
      value      REAL NOT NULL,
      UNIQUE (session_id, site)
    );
    """)


# ====================================================================== leituras


_NUM = re.compile(r"\d+(?:[.,]\d+)?")


def parse_readings(text: str | None) -> list[float]:
    """«12 12,5 13» ou «12; 12.5; 13» → [12.0, 12.5, 13.0] (a vírgula é decimal)."""
    out = []
    for tok in _NUM.findall(str(text or "")):
        try:
            out.append(float(tok.replace(",", ".")))
        except ValueError:
            continue
    return out[:MAX_READINGS]


def readings_text(values: list[float]) -> str:
    return " ".join(fmt_num(v) for v in values)


def fmt_num(v: float | None, nd: int = 1) -> str:
    """12.0 → «12»; 12.5 → «12,5» (em português)."""
    if v is None:
        return "—"
    s = f"{v:.{nd}f}".rstrip("0").rstrip(".") if nd else f"{v:.0f}"
    return s.replace(".", ",") if tr("pt", "en") == "pt" else s


def site_value(readings: list[float], mode: str = "median") -> float | None:
    if not readings:
        return None
    if mode == "mean" or len(readings) < 3:
        return sum(readings) / len(readings)
    return float(statistics.median(readings))


def spread(readings: list[float]) -> float:
    return max(readings) - min(readings) if len(readings) > 1 else 0.0


def needs_another(db: Database, site: str, readings: list[float]) -> bool:
    """Uma prega com 2 leituras demasiado afastadas pede uma 3.ª."""
    s = SITE.get(site)
    return bool(s and s.kind == SKINFOLD and len(readings) == 2
                and spread(readings) > float(options.get(db, "body_spread_mm")))


def protocol_sites(protocol: str, sex: str) -> tuple[str, ...]:
    """As pregas que o protocolo pede (as do JP3 dependem do sexo)."""
    if protocol == "jp3":
        return JP3.get(sex, JP3["male"])
    if protocol == "jp7":
        return JP7
    if protocol == "dw4":
        return DW4
    if protocol == "tape":
        return ()
    return SKINFOLDS


def protocol_name(protocol: str) -> str:
    opt = options.BY_KEY["body_protocol"]
    return options.choice_label(opt, protocol) if protocol in PROTOCOLS else protocol


# ====================================================================== perfil


def sex(db: Database) -> str:
    s = db.get("power_profile_sex", "male")
    return s if s in ("male", "female") else "male"


def set_sex(db: Database, s: str) -> None:
    if s in ("male", "female"):
        db.set("power_profile_sex", s)


def height_cm(db: Database) -> float | None:
    h = float(options.get(db, "athlete_height_cm"))
    return h if h >= 100 else None


def set_height(db: Database, cm: float | None) -> None:
    if cm is None or cm == 0:
        db.set("athlete_height_cm", 0)
        return
    if not 100 <= float(cm) <= 230:
        raise ValueError(tr("A altura tem de estar entre 100 e 230 cm.",
                            "Height must be between 100 and 230 cm."))
    db.set("athlete_height_cm", int(round(float(cm))))


def age_on(db: Database, day: date | str | None = None) -> int | None:
    """A idade no dia da medição (exata se houver data de nascimento)."""
    d = date.fromisoformat(str(day)[:10]) if day else date.today()
    ath = db.athlete()
    if ath.birth_date:
        try:
            b = date.fromisoformat(ath.birth_date[:10])
            return d.year - b.year - ((d.month, d.day) < (b.month, b.day))
        except ValueError:
            pass
    return d.year - ath.birth_year if ath.birth_year else None


def profile(db: Database, day: date | str | None = None) -> dict:
    return {"sex": sex(db), "age": age_on(db, day), "height_cm": height_cm(db)}


def diary_weight(db: Database, day: date | str | None = None) -> float | None:
    """O último peso do diário até ao dia (no máximo `body_weight_days` antes)."""
    health.ensure(db)
    m = health.metric_by_key(db, "weight")
    if not m:
        return None
    d = date.fromisoformat(str(day)[:10]) if day else date.today()
    since = d - timedelta(days=int(options.get(db, "body_weight_days")))
    r = db.conn.execute(
        "SELECT num FROM daily_values WHERE metric_id = ? AND num IS NOT NULL AND day <= ?"
        " AND day >= ? ORDER BY day DESC LIMIT 1",
        (m["id"], d.isoformat(), since.isoformat())).fetchone()
    return float(r["num"]) if r else None


def default_weight(db: Database, day: date | str | None = None) -> float:
    w = diary_weight(db, day)
    return w if w is not None else float(db.athlete().weight_kg)


# ====================================================================== instrumentos


def instruments(db: Database, kind: str) -> list[str]:
    raw = db.get(INSTRUMENT_KEYS[kind], [])
    return [str(x) for x in raw if str(x).strip()] if isinstance(raw, list) else []


def set_instruments(db: Database, kind: str, names: list[str]) -> list[str]:
    out: list[str] = []
    for n in names:
        n = " ".join(str(n).split())[:INSTRUMENT_MAX]
        if n and n.lower() not in {x.lower() for x in out}:
            out.append(n)
    if len(out) > MAX_INSTRUMENTS:
        raise ValueError(tr("No máximo {n} de cada tipo.", "At most {n} of each kind.",
                            n=MAX_INSTRUMENTS))
    db.set(INSTRUMENT_KEYS[kind], out)
    return out


# ====================================================================== guardar e ler


def _clean_values(values: dict[str, Any]) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for site, rd in (values or {}).items():
        s = SITE.get(site)
        if s is None:
            continue
        readings = parse_readings(rd) if isinstance(rd, str) else \
            [float(x) for x in (rd or []) if x is not None][:MAX_READINGS]
        if not readings:
            continue
        bad = [r for r in readings if not s.lo <= r <= s.hi]
        if bad:
            raise ValueError(tr("{s}: {v} {u} não parece certo (entre {lo} e {hi}).",
                                "{s}: {v} {u} does not look right (between {lo} and {hi}).",
                                s=s.name(), v=fmt_num(bad[0]), u=s.unit, lo=fmt_num(s.lo),
                                hi=fmt_num(s.hi)))
        out[site] = readings
    return out


def save_session(db: Database, session_id: int | None, *, day: date | str,
                 at: str | None = None, weight_kg: float | None = None, protocol: str = "",
                 caliper: str = "", tape: str = "", notes: str = "",
                 values: dict[str, Any] | None = None, source: str = "manual") -> int:
    """Cria ou atualiza uma medição. `values`: {local: [leituras] ou «12 12,5»}."""
    ensure(db)
    d = health.day_key(day)
    if date.fromisoformat(d) > date.today():
        raise ValueError(tr("Uma medição não pode ser no futuro.",
                            "A measurement cannot be in the future."))
    if weight_kg is not None and not 30 <= float(weight_kg) <= 250:
        raise ValueError(tr("O peso tem de estar entre 30 e 250 kg.",
                            "Weight must be between 30 and 250 kg."))
    clean = _clean_values(values or {})
    if not clean:
        raise ValueError(tr("Escreve pelo menos uma prega ou um perímetro.",
                            "Type at least one skinfold or girth."))
    mode = str(options.get(db, "body_reading_mode"))
    args = (d, at or None, weight_kg, protocol if protocol in PROTOCOLS else "",
            (caliper or "")[:INSTRUMENT_MAX] or None, (tape or "")[:INSTRUMENT_MAX] or None,
            (notes or "")[:NOTE_MAX] or None)
    old_day = None
    if session_id is not None:
        old = db.conn.execute("SELECT day FROM body_sessions WHERE id = ?",
                              (session_id,)).fetchone()
        if old is None:
            session_id = None
        else:
            old_day = old["day"]
    if session_id is None:
        cur = db.conn.execute(
            "INSERT INTO body_sessions (day, at, weight_kg, protocol, caliper, tape, notes,"
            " source, created_at) VALUES (?,?,?,?,?,?,?,?,?)", args + (source, now_iso()))
        session_id = int(cur.lastrowid)
    else:
        db.conn.execute(
            "UPDATE body_sessions SET day = ?, at = ?, weight_kg = ?, protocol = ?, caliper = ?,"
            " tape = ?, notes = ? WHERE id = ?", args + (session_id,))
        db.conn.execute("DELETE FROM body_values WHERE session_id = ?", (session_id,))
    for site, readings in clean.items():
        db.conn.execute(
            "INSERT INTO body_values (session_id, site, kind, readings, value) VALUES (?,?,?,?,?)",
            (session_id, site, SITE[site].kind, json.dumps(readings),
             round(site_value(readings, mode), 2)))
    db.conn.commit()
    sync_daily(db, d)
    if old_day and old_day != d:
        sync_daily(db, old_day)
    from . import index_hooks
    index_hooks.activity_done(db)                 # a longevidade pode usar a % de gordura
    return session_id


def delete_session(db: Database, session_id: int) -> None:
    ensure(db)
    r = db.conn.execute("SELECT day FROM body_sessions WHERE id = ?", (session_id,)).fetchone()
    db.conn.execute("DELETE FROM body_values WHERE session_id = ?", (session_id,))
    db.conn.execute("DELETE FROM body_sessions WHERE id = ?", (session_id,))
    db.conn.commit()
    if r is not None:
        sync_daily(db, r["day"])


def _value(v) -> dict:
    try:
        rd = [float(x) for x in json.loads(v["readings"] or "[]")]
    except (TypeError, ValueError):
        rd = []
    return {"readings": rd, "value": float(v["value"]), "kind": v["kind"]}


def _row(db: Database, r) -> dict:
    s = dict(r)
    s["values"] = {v["site"]: _value(v) for v in db.conn.execute(
        "SELECT site, kind, readings, value FROM body_values WHERE session_id = ?",
        (s["id"],)).fetchall()}
    return s


def session(db: Database, session_id: int) -> dict | None:
    ensure(db)
    r = db.conn.execute("SELECT * FROM body_sessions WHERE id = ?", (session_id,)).fetchone()
    return _row(db, r) if r else None


def sessions(db: Database, limit: int | None = None) -> list[dict]:
    """Da mais recente para a mais antiga."""
    ensure(db)
    sql = "SELECT * FROM body_sessions ORDER BY day DESC, COALESCE(at, '') DESC, id DESC"
    if limit is not None:
        sql += f" LIMIT {int(limit)}"
    out = [dict(r, values={}) for r in db.conn.execute(sql).fetchall()]
    if out:          # os valores de todas numa só consulta (não uma por medição)
        by = {s["id"]: s for s in out}
        for v in db.conn.execute("SELECT session_id, site, kind, readings, value FROM "
                                 "body_values").fetchall():
            s = by.get(v["session_id"])
            if s is not None:
                s["values"][v["site"]] = _value(v)
    return out


def previous(db: Database, s: dict) -> dict | None:
    """A medição anterior a esta."""
    r = db.conn.execute(
        "SELECT * FROM body_sessions WHERE (day < ?) OR (day = ? AND COALESCE(at,'') < ?)"
        " OR (day = ? AND COALESCE(at,'') = ? AND id < ?)"
        " ORDER BY day DESC, COALESCE(at,'') DESC, id DESC LIMIT 1",
        (s["day"], s["day"], s.get("at") or "", s["day"], s.get("at") or "", s["id"])
    ).fetchone()
    return _row(db, r) if r else None


def values_of(s: dict) -> dict[str, float]:
    return {k: v["value"] for k, v in s.get("values", {}).items()}


# ====================================================================== fórmulas


def siri(density: float) -> float:
    return 495.0 / density - 450.0


def brozek(density: float) -> float:
    return 457.0 / density - 414.2


def to_percent(density: float, eq: str = "siri") -> float:
    return brozek(density) if eq == "brozek" else siri(density)


def density_jp7(total: float, age: float, sex_: str) -> float:
    if sex_ == "female":
        return 1.097 - 0.00046971 * total + 0.00000056 * total ** 2 - 0.00012828 * age
    return 1.112 - 0.00043499 * total + 0.00000055 * total ** 2 - 0.00028826 * age


def density_jp3(total: float, age: float, sex_: str) -> float:
    if sex_ == "female":
        return 1.0994921 - 0.0009929 * total + 0.0000023 * total ** 2 - 0.0001392 * age
    return 1.10938 - 0.0008267 * total + 0.0000016 * total ** 2 - 0.0002574 * age


def density_dw4(total: float, age: float, sex_: str) -> float:
    for top, c, m in DW_COEFFS.get(sex_, DW_COEFFS["male"]):
        if age < top:
            return c - m * math.log10(total)
    return 0.0                                           # pragma: no cover


def navy(values: dict[str, float], height: float | None, sex_: str) -> float | None:
    """Hodgdon e Beckett, em cm. Homem: abdómen (umbigo; senão a cintura) − pescoço. Mulher:
    cintura (senão o abdómen) + anca − pescoço."""
    neck = values.get("neck")
    if not height or not neck:
        return None
    if sex_ == "female":
        waist = values.get("waist") or values.get("abdomen")
        hips = values.get("hips")
        if not waist or not hips or waist + hips - neck <= 0:
            return None
        return 495.0 / (1.29579 - 0.35004 * math.log10(waist + hips - neck)
                        + 0.22100 * math.log10(height)) - 450.0
    waist = values.get("abdomen") or values.get("waist")
    if not waist or waist - neck <= 0:
        return None
    return 495.0 / (1.0324 - 0.19077 * math.log10(waist - neck)
                    + 0.15456 * math.log10(height)) - 450.0


def method_sites(method: str, sex_: str) -> tuple[str, ...]:
    return {"jp7": JP7, "jp3": JP3.get(sex_, JP3["male"]), "dw4": DW4,
            "navy": ("neck", "abdomen", "waist", "hips")}.get(method, ())


def estimates(values: dict[str, float], prof: dict, eq: str = "siri") -> list[dict]:
    """Todas as fórmulas que estas medidas permitem: [{method, name, bf, density, sum, sites}]."""
    sx, age, h = prof.get("sex", "male"), prof.get("age"), prof.get("height_cm")
    out = []
    for m in METHODS:
        if m == "navy":
            bf = navy(values, h, sx)
            if bf is not None:
                out.append({"method": m, "bf": bf, "density": None, "sum": None,
                            "sites": [k for k in method_sites(m, sx) if k in values]})
            continue
        need = method_sites(m, sx)
        if age is None or any(values.get(k) is None for k in need):
            continue
        total = sum(values[k] for k in need)
        dens = {"jp7": density_jp7, "jp3": density_jp3, "dw4": density_dw4}[m](total, age, sx)
        if dens <= 0:
            continue
        out.append({"method": m, "bf": to_percent(dens, eq), "density": dens, "sum": total,
                    "sites": list(need)})
    for e in out:
        e["name"] = tr(*METHOD_NAMES[e["method"]])
        e["bf"] = max(0.0, min(70.0, e["bf"]))
    return out


def missing_for(values: dict[str, float], prof: dict, method: str) -> list[str]:
    """O que falta para uma fórmula: nomes de locais, «altura» ou «idade»."""
    sx = prof.get("sex", "male")
    if method == "navy":
        miss = [] if prof.get("height_cm") else [tr("altura", "height")]
        if not values.get("neck"):
            miss.append(SITE["neck"].name())
        if sx == "female":
            if not (values.get("waist") or values.get("abdomen")):
                miss.append(SITE["waist"].name())
            if not values.get("hips"):
                miss.append(SITE["hips"].name())
        elif not (values.get("abdomen") or values.get("waist")):
            miss.append(SITE["abdomen"].name())
        return miss
    miss = [SITE[k].name() for k in method_sites(method, sx) if values.get(k) is None]
    if prof.get("age") is None:
        miss.append(tr("idade (data de nascimento)", "age (date of birth)"))
    return miss


def categories(db: Database, sex_: str) -> list[float]:
    """Os 4 limiares (%) onde começam Atleta / Em forma / Média / Elevada."""
    key = "body_cat_female" if sex_ == "female" else "body_cat_male"
    raw = str(options.get(db, key))
    try:
        vals = [float(x.replace(",", ".")) for x in re.split(r"[/;\s]+", raw.strip()) if x]
    except ValueError:
        vals = []
    if len(vals) != 4 or vals != sorted(vals):
        vals = [float(x) for x in str(options.BY_KEY[key].default).split("/")]
    return vals


def category(db: Database, bf: float | None, sex_: str) -> str | None:
    if bf is None:
        return None
    th = categories(db, sex_)
    for cat, limit in zip(CATEGORIES, th):
        if bf < limit:
            return cat
    return CATEGORIES[-1]


def category_name(cat: str | None) -> str:
    return tr(*CATEGORY_NAMES[cat]) if cat in CATEGORY_NAMES else "—"


def result(db: Database, s: dict) -> dict:
    """Tudo o que uma medição dá: as estimativas, a principal, a composição e as razões."""
    vals = values_of(s)
    prof = profile(db, s["day"])
    eq = str(options.get(db, "body_density_eq"))
    est = estimates(vals, prof, eq)
    want = str(options.get(db, "body_fat_method"))
    by = {e["method"]: e for e in est}
    main = by.get(want) if want != "auto" else None
    if main is None:
        main = next((by[m] for m in METHODS if m in by), None)
    w = s.get("weight_kg")
    h = prof["height_cm"]
    out: dict[str, Any] = {"estimates": est, "main": main, "wanted": want,
                           "wanted_missing": missing_for(vals, prof, want)
                           if want != "auto" and want not in by else [],
                           "profile": prof, "weight_kg": w, "bf": None, "fat_kg": None,
                           "lean_kg": None, "category": None, "bmi": None, "ffmi": None,
                           "ffmi_norm": None, "whtr": None, "whr": None, "sum": None}
    if main is not None:
        out["bf"] = main["bf"]
        out["sum"] = main["sum"]
        out["category"] = category(db, main["bf"], prof["sex"])
        if w:
            out["fat_kg"] = w * main["bf"] / 100.0
            out["lean_kg"] = w - out["fat_kg"]
    if w and h:
        hm = h / 100.0
        out["bmi"] = w / hm ** 2
        if out["lean_kg"] is not None:
            out["ffmi"] = out["lean_kg"] / hm ** 2
            out["ffmi_norm"] = out["ffmi"] + 6.1 * (1.8 - hm)
    waist = vals.get("waist") or vals.get("abdomen")
    if waist and h:
        out["whtr"] = waist / h
    if waist and vals.get("hips"):
        out["whr"] = waist / vals["hips"]
    if est:
        bfs = [e["bf"] for e in est]
        out["range"] = (min(bfs), max(bfs))
    return out


def changes(db: Database, s: dict) -> dict:
    """A diferença para a medição anterior (e se o adipómetro mudou)."""
    p = previous(db, s)
    if p is None:
        return {}
    a, b = result(db, s), result(db, p)
    out: dict[str, Any] = {"previous": p, "days": (date.fromisoformat(s["day"])
                                                   - date.fromisoformat(p["day"])).days,
                           "caliper_changed": bool(s.get("caliper") and p.get("caliper")
                                                   and s["caliper"] != p["caliper"])}
    for k in ("bf", "fat_kg", "lean_kg", "weight_kg", "whtr"):
        if a.get(k) is not None and b.get(k) is not None:
            out[k] = a[k] - b[k]
    va, vb = values_of(s), values_of(p)
    out["sites"] = {k: va[k] - vb[k] for k in va if k in vb}
    return out


# ====================================================================== evolução


TREND_METRICS: tuple[tuple[str, str, str, str], ...] = (
    ("bf", "Massa gorda (%)", "Body fat (%)", "%"),
    ("fat_kg", "Massa gorda (kg)", "Fat mass (kg)", "kg"),
    ("lean_kg", "Massa magra (kg)", "Lean mass (kg)", "kg"),
    ("weight_kg", "Peso", "Weight", "kg"),
    ("sum", "Soma das pregas (fórmula principal)", "Skinfold sum (main formula)", "mm"),
    ("whtr", "Cintura/altura", "Waist/height", ""),
    ("ffmi", "FFMI", "FFMI", ""),
)


def trend_metrics() -> list[tuple[str, str, str]]:
    """[(chave, nome, unidade)]: os de composição e depois cada local."""
    out = [(k, tr(pt, en), u) for k, pt, en, u in TREND_METRICS]
    out += [("site:" + s.key, s.name() + (tr(" (prega)", " (skinfold)") if s.kind == SKINFOLD
                                          else tr(" (perímetro)", " (girth)")), s.unit)
            for s in SITES]
    return out


def series(db: Database, key: str, days: int | None = None) -> list[tuple[date, float]]:
    """A evolução de uma métrica, da mais antiga para a mais recente (uma por medição)."""
    since = (date.today() - timedelta(days=days)).isoformat() if days else None
    out = []
    for s in reversed(sessions(db)):
        if since and s["day"] < since:
            continue
        if key.startswith("site:"):
            v = s["values"].get(key[5:], {}).get("value")
        elif key == "weight_kg":
            v = s.get("weight_kg")
        else:
            v = result(db, s).get(key)
        if v is not None:
            out.append((date.fromisoformat(s["day"]), float(v)))
    return out


# ====================================================================== diário


def _put_daily(db: Database, day: str, key: str, value: float | None) -> None:
    m = health.metric_by_key(db, key)
    if not m:
        return
    cur = db.conn.execute("SELECT source FROM daily_values WHERE day = ? AND metric_id = ?",
                          (day, m["id"])).fetchone()
    if cur is not None and cur["source"] != SOURCE:
        return                                   # o que escreveste à mão (ou a balança) fica
    if value is None:
        if cur is not None:
            db.conn.execute("DELETE FROM daily_values WHERE day = ? AND metric_id = ?",
                            (day, m["id"]))
        return
    db.conn.execute(
        "INSERT INTO daily_values (day, metric_id, num, source, updated_at) VALUES (?,?,?,?,?)"
        " ON CONFLICT(day, metric_id) DO UPDATE SET num = excluded.num,"
        " source = excluded.source, updated_at = excluded.updated_at",
        (day, m["id"], round(float(value), 1), SOURCE, now_iso()))


def ensure_metric(db: Database) -> None:
    """A métrica do diário «Massa gorda» (%), criada uma só vez (se a apagares, não volta)."""
    health.seed(db)
    if db.get("body_metric_seeded", False):
        return
    if health.metric_by_key(db, "body_fat") is None:
        health.save_metric(db, None, name=tr("Massa gorda", "Body fat"), kind="number",
                           unit="%", group="body", key="body_fat", source="")
    db.set("body_metric_seeded", True)


def sync_daily(db: Database, day: date | str) -> None:
    """Passa ao diário a última medição do dia (ou tira o que lá pôs, se já não há)."""
    if not options.get(db, "body_sync_diary"):
        return
    ensure_metric(db)
    d = health.day_key(day)
    r = db.conn.execute("SELECT * FROM body_sessions WHERE day = ? ORDER BY COALESCE(at,'')"
                        " DESC, id DESC LIMIT 1", (d,)).fetchone()
    s = _row(db, r) if r else None
    res = result(db, s) if s else {}
    vals = values_of(s) if s else {}
    _put_daily(db, d, "body_fat", res.get("bf"))
    _put_daily(db, d, "waist", vals.get("waist"))
    _put_daily(db, d, "weight", s.get("weight_kg") if s else None)
    db.conn.commit()


def resync_all(db: Database) -> None:
    ensure(db)
    for (d,) in db.conn.execute("SELECT DISTINCT day FROM body_sessions").fetchall():
        sync_daily(db, d)


# ====================================================================== texto


def summary_text(db: Database, s: dict, res: dict | None = None) -> str:
    """«14,2 % (JP 7 pregas) · gorda 11,1 kg · magra 66,9 kg»."""
    res = res or result(db, s)
    bits = []
    if res["bf"] is not None:
        bits.append(f"{fmt_num(res['bf'])} %")
        if res["fat_kg"] is not None:
            bits.append(tr("gorda {f} kg · magra {l} kg", "fat {f} kg · lean {l} kg",
                           f=fmt_num(res["fat_kg"]), l=fmt_num(res["lean_kg"])))
    vals = values_of(s)
    if vals.get("waist"):
        bits.append(tr("cintura {c} cm", "waist {c} cm", c=fmt_num(vals["waist"])))
    return " · ".join(bits) if bits else tr("{n} medidas", "{n} measures", n=len(vals))


def as_context(db: Database) -> dict:
    """O que o Assistente de saúde e o agente leem: a última medição e a variação."""
    ss = sessions(db, limit=1)
    if not ss:
        return {}
    s = ss[0]
    res = result(db, s)
    out: dict[str, Any] = {"data": s["day"]}
    if res["bf"] is not None:
        out.update(massa_gorda_pct=round(res["bf"], 1), formula=res["main"]["method"],
                   categoria=res["category"])
    for k, name in (("fat_kg", "massa_gorda_kg"), ("lean_kg", "massa_magra_kg"),
                    ("whtr", "cintura_altura"), ("ffmi", "ffmi"), ("bmi", "imc")):
        if res.get(k) is not None:
            out[name] = round(res[k], 2 if k == "whtr" else 1)
    ch = changes(db, s)
    if ch.get("bf") is not None:
        out["variacao_pct_pontos"] = round(ch["bf"], 1)
        out["dias_desde_a_anterior"] = ch["days"]
    return out


def now_hhmm() -> str:
    return datetime.now().strftime("%H:%M")
