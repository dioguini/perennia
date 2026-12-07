"""ERG Adaptativo (ronda 45): um remo que só tem níveis de resistência (ex.: o Domyos 500B) a
fazer de «ERG» — remas a X watts e a Perennia muda o nível até lá chegares.

Como decide (uma vez por segundo):

- a potência que conta é a **média dos últimos `WINDOW_S` segundos** (uma remada fraca não
  muda nada);
- há uma **tolerância** de ± `TOLERANCE_PCT` % à volta do alvo: dentro dela não se mexe;
- fora dela, só muda se lá ficar **`HOLD_S` segundos seguidos** — e muda **um nível** de cada
  vez (abaixo do alvo → mais resistência; acima → menos);
- depois de mudar, espera **`SETTLE_S` segundos** antes de voltar a decidir (a potência leva
  algum tempo a acompanhar o nível novo): não está sempre a mudar a resistência;
- sem remar (sem voga nem potência), não decide nada.

**Aprende:** no fim (ou a cada mudança) guarda o nível que serviu para cada alvo
(`row_adaptive_levels` nas definições); a sessão seguinte com o mesmo alvo começa nesse nível.
Todos os números são opções (Definições → Avançado → **Remo · ERG Adaptativo**).
"""
from __future__ import annotations

from collections import deque

TOLERANCE_PCT = 10.0     # ± % à volta do alvo em que não se mexe
WINDOW_S = 10            # a média da potência: últimos N segundos
HOLD_S = 8               # fora da tolerância durante N s seguidos → muda um nível
SETTLE_S = 20            # depois de mudar, espera N s antes de decidir de novo
LEARN = True             # lembra o nível que serviu para cada alvo
LEVEL_STEP = 1           # quantos níveis muda de cada vez
MEMORY_KEY = "row_adaptive_levels"
BAND_W = 10              # a memória arruma os alvos de 10 em 10 W


class AdaptiveErg:
    """Ver o módulo. `levels`: quantos níveis tem a máquina (1…levels)."""

    def __init__(self, target_w: float | None, level: int = 1, levels: int = 15, *,
                 tolerance_pct: float | None = None, window_s: int | None = None,
                 hold_s: float | None = None, settle_s: float | None = None,
                 step: int | None = None):
        self.target_w = float(target_w) if target_w else None
        self.levels = max(1, int(levels))
        self.level = max(1, min(self.levels, int(level or 1)))
        self.tolerance_pct = float(TOLERANCE_PCT if tolerance_pct is None else tolerance_pct)
        self.window_s = max(1, int(WINDOW_S if window_s is None else window_s))
        self.hold_s = float(HOLD_S if hold_s is None else hold_s)
        self.settle_s = float(SETTLE_S if settle_s is None else settle_s)
        self.step = max(1, int(LEVEL_STEP if step is None else step))
        self._w: deque[float] = deque(maxlen=self.window_s)
        self.low_s = 0.0
        self.high_s = 0.0
        self.since_change = self.settle_s          # pode decidir logo que a média encha
        self.changes = 0

    # ------------------------------------------------------------------ alvo

    def band(self) -> tuple[float, float] | None:
        if not self.target_w:
            return None
        k = self.tolerance_pct / 100.0
        return self.target_w * (1 - k), self.target_w * (1 + k)

    def set_target(self, target_w: float | None) -> None:
        """Um alvo novo (o bloco seguinte): recomeça a contar o tempo fora da tolerância."""
        new = float(target_w) if target_w else None
        if new != self.target_w:
            self.target_w = new
            self.low_s = self.high_s = 0.0

    @property
    def avg_w(self) -> float | None:
        return sum(self._w) / len(self._w) if self._w else None

    def state(self) -> str:
        """«low» (abaixo da tolerância), «ok», «high» ou «idle» (sem dados ou sem alvo)."""
        b, avg = self.band(), self.avg_w
        if b is None or avg is None:
            return "idle"
        return "low" if avg < b[0] else "high" if avg > b[1] else "ok"

    # ----------------------------------------------------------------- decidir

    def tick(self, dt: float, power_w: float | None, spm: float | None = None) -> int | None:
        """Mais `dt` segundos com esta potência. Devolve o nível novo, se mudou."""
        if not power_w or (spm is not None and not spm):
            self._w.clear()                        # parou de remar: recomeça a média
            self.low_s = self.high_s = 0.0
            return None
        self._w.append(float(power_w))
        self.since_change += dt
        b = self.band()
        if b is None or len(self._w) < self.window_s:
            return None
        avg = self.avg_w
        if avg < b[0]:
            self.low_s += dt
            self.high_s = 0.0
        elif avg > b[1]:
            self.high_s += dt
            self.low_s = 0.0
        else:
            self.low_s = self.high_s = 0.0
            return None
        if self.since_change < self.settle_s:
            return None
        if self.low_s >= self.hold_s and self.level < self.levels:
            return self._change(+self.step)
        if self.high_s >= self.hold_s and self.level > 1:
            return self._change(-self.step)
        return None

    def _change(self, d: int) -> int:
        self.level = max(1, min(self.levels, self.level + d))
        self.low_s = self.high_s = 0.0
        self.since_change = 0.0
        self._w.clear()                            # a média nova é a do nível novo
        self.changes += 1
        return self.level

    def snapshot(self) -> dict:
        return {"target_w": self.target_w, "level": self.level, "changes": self.changes,
                "tolerance_pct": self.tolerance_pct}


# ------------------------------------------------------------------- memória


def _band(target_w: float) -> str:
    return str(int(round(float(target_w) / BAND_W)) * BAND_W)


def learned_level(db, target_w: float | None, default: int = 1) -> int:
    """O nível que serviu da última vez para este alvo (ou o do alvo mais perto)."""
    if not LEARN or not target_w:
        return default
    mem = db.get(MEMORY_KEY, {}) or {}
    if not isinstance(mem, dict) or not mem:
        return default
    key = _band(target_w)
    if key in mem:
        return int(mem[key])
    try:
        near = min(mem, key=lambda k: abs(float(k) - float(target_w)))
    except ValueError:
        return default
    return int(mem[near]) if abs(float(near) - float(target_w)) <= 3 * BAND_W else default


def remember(db, target_w: float | None, level: int) -> None:
    """Guarda o nível que serviu para este alvo (só com a aprendizagem ligada)."""
    if not LEARN or not target_w or not level:
        return
    mem = db.get(MEMORY_KEY, {}) or {}
    if not isinstance(mem, dict):
        mem = {}
    mem[_band(target_w)] = int(level)
    db.set(MEMORY_KEY, mem)
