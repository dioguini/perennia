"""Os atalhos dos construtores de treinos (ronda 41): sempre **Shift + tecla**.

Os mesmos em todos os construtores onde a ação existe (blocos de ciclismo, remo, corrida e
natação; ginásio por blocos; Conditioning), para se aprenderem uma vez:

    Shift+A  adicionar bloco          Shift+D  duplicar bloco     Shift+X  eliminar bloco
    Shift+E  editar bloco / juntar exercício                     Shift+G  guardar
    Shift+N  notas do treinador       Shift+O  objetivo do treino Shift+T  tags
    Shift+C  começar                  Shift+P  planear            Shift+W  Treinador
    Shift+1…6  bloco Z1…Z6 (blocos)   Shift+R  bloco de descanso  Shift+H  ver os atalhos

Cada construtor mostra os seus no rodapé (os principais) e todos com Shift+H. Não roubam
letras a quem está a escrever: num campo de texto, Shift+letra escreve a maiúscula.
"""
from __future__ import annotations

from pyglet.window import key

from perennia.core.i18n import tr

# (tecla, PT, EN) por construtor — a ordem é a do rodapé e da janela dos atalhos
KEYS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "blocks": (("A", "adicionar bloco", "add block"),
               ("1–6", "bloco Z1…Z6", "Z1…Z6 block"),
               ("R", "bloco de descanso", "rest block"),
               ("D", "duplicar bloco", "duplicate block"),
               ("X", "eliminar bloco", "delete block"),
               ("O", "objetivo do treino", "workout goal"),
               ("N", "notas do treinador", "coach notes"),
               ("T", "tags", "tags"),
               ("W", "Treinador", "Coach"),
               ("G", "guardar", "save"),
               ("H", "ver os atalhos", "show the shortcuts")),
    "strength": (("A", "adicionar bloco", "add block"),
                 ("E", "juntar exercício ao bloco", "add exercise to the block"),
                 ("D", "duplicar bloco", "duplicate block"),
                 ("X", "eliminar bloco", "delete block"),
                 ("T", "tags", "tags"),
                 ("P", "planear", "plan"),
                 ("G", "guardar", "save"),
                 ("C", "começar", "start"),
                 ("H", "ver os atalhos", "show the shortcuts")),
    "conditioning": (("A", "adicionar bloco", "add block"),
                     ("E", "editar bloco", "edit block"),
                     ("D", "duplicar bloco", "duplicate block"),
                     ("X", "eliminar bloco", "delete block"),
                     ("N", "notas do treinador", "coach notes"),
                     ("T", "tags", "tags"),
                     ("G", "guardar", "save"),
                     ("C", "começar", "start"),
                     ("H", "ver os atalhos", "show the shortcuts")),
}
# no rodapé só cabem os principais; os outros vêem-se com Shift+H
FOOTER = {"blocks": ("A", "D", "X", "G", "H"), "strength": ("A", "E", "D", "X", "G", "H"),
          "conditioning": ("A", "E", "D", "X", "G", "H")}

LETTERS = {k: getattr(key, k) for k in "ACDEGHNOPRTWX"}
DIGITS = {getattr(key, f"_{n}", -100 - n): n for n in range(1, 7)}


def footer(kind: str) -> str:
    """«Shift+A adicionar · Shift+D duplicar · … · Shift+H atalhos»."""
    names = {k: tr(pt, en) for k, pt, en in KEYS[kind]}
    return " · ".join(f"Shift+{k} {names[k]}" for k in FOOTER[kind] if k in names)


def lines(kind: str) -> list[str]:
    return [f"Shift+{k} — {tr(pt, en)}" for k, pt, en in KEYS[kind]]


def show(app, kind: str) -> None:
    from perennia.ui.imported_screens import TextViewPopup
    title = {"blocks": tr("Atalhos do construtor de treinos", "Workout builder shortcuts"),
             "strength": tr("Atalhos do construtor de ginásio", "Gym builder shortcuts"),
             "conditioning": tr("Atalhos do construtor de Conditioning",
                                "Conditioning builder shortcuts")}[kind]
    app.push(TextViewPopup(app, title, "\n".join(lines(kind))))


def letter_of(symbol: int, modifiers: int) -> str | None:
    """A letra (ou o algarismo) de um Shift+tecla; None se não for um atalho."""
    if not modifiers & key.MOD_SHIFT or modifiers & (key.MOD_CTRL | key.MOD_ALT):
        return None
    for k, sym in LETTERS.items():
        if symbol == sym:
            return k
    if symbol in DIGITS:
        return str(DIGITS[symbol])
    return None


def handle(screen, kind: str, symbol: int, modifiers: int, actions: dict) -> bool:
    """Corre a ação do atalho (se o construtor a tem). `actions`: {letra: função}; os
    algarismos chegam a `actions["digit"](n)`."""
    k = letter_of(symbol, modifiers)
    if k is None:
        return False
    try:
        if screen.typing_now():
            return False                 # num campo de texto, Shift+letra escreve a maiúscula
    except Exception:
        pass
    if k == "H":
        show(screen.app, kind)
        return True
    if k.isdigit():
        fn = actions.get("digit")
        if fn is not None:
            fn(int(k))
            return True
        return False
    fn = actions.get(k)
    if fn is None:
        return False
    fn()
    return True
