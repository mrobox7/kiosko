"""Scores how well the customer's words name each dish, in plain code, so that "mc aloo tikki" finds
"McAloo Tikki Burger" without a model. Spaces are ignored (spoken words split names differently
from the menu), and small spelling differences cost little."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Literal

from app.backend.models import Dish
from app.menu.names import dish_name, normalise

MIN_CHARS = 4  # a shorter text is not taken as part of a name
HIGH = 0.85  # sure enough to take the best dish without asking...
GAP = 0.10  # ...when the next best is at least this far behind
LOW = 0.6  # below this a dish is not worth suggesting
SHOWN = 3  # dishes put to the customer when unsure...
MORE = 3  # ...and this many more each time the customer asks again,
MOST = 9  # up to this many
COMBO_WORDS = {"meal", "combo"}  # combos count only when the customer said one of these


@dataclass(frozen=True)
class Match:
    score: float  # 0 to 1; 1 is the whole name
    dish: Dish


def _squash(text: str) -> str:
    return normalise(text).replace(" ", "")


def score(text: str, name: str) -> float:
    """How well `text` names `name`: 1 for the whole name, a little less for part of it, lower for
    a near spelling."""
    said, named = _squash(text), _squash(name)
    if not said or not named:
        return 0.0
    if said == named:
        return 1.0
    closeness = SequenceMatcher(None, said, named).ratio()
    if len(said) >= MIN_CHARS and said in named:  # part of the name: more of it, more sure
        return max(closeness, 0.75 + 0.25 * len(said) / len(named))
    return closeness


def _stem(word: str) -> str:
    """"burgers" and "burger" compare equal. Both sides are stemmed alike, so the result need not
    be a word ("fries" becomes "frie")."""
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _narrow(text: str, dishes: Sequence[Dish]) -> tuple[str, Sequence[Dish]]:
    """A word that names a menu section ("burger" for Burgers) says where to look, not what the
    dish is called: "chicken burger" is "chicken" among the burgers, and McChicken has no "burger"
    in its name. Left as it is when no section is named, when several are, or when only the section
    was said."""
    sections: dict[str, set[str]] = {}
    for d in dishes:
        for word in normalise(d.category).split():
            sections.setdefault(_stem(word), set()).add(d.category)
    said = normalise(text).split()
    named = {_stem(w) for w in said if _stem(w) in sections}
    slugs = set().union(*(sections[w] for w in named)) if named else set()
    rest = " ".join(w for w in said if _stem(w) not in named)
    if len(slugs) != 1 or not rest:
        return text, dishes
    return rest, [d for d in dishes if d.category in slugs]


def _scored(texts: Sequence[str], dishes: Sequence[Dish]) -> list[Match]:
    """Each dish with the best score of any of the texts, best first."""
    found = [Match(max(score(t, dish_name(d.name)) for t in texts), d) for d in dishes]
    return sorted((m for m in found if m.score > 0), key=lambda m: -m.score)


def rank(text: str, dishes: Sequence[Dish]) -> list[Match]:
    """Every dish that scores above zero, best first. A section the customer named narrows the
    search; if nothing there is a fair match, the rest of their words are searched on the whole
    menu (the section was only a guess at where the dish is)."""
    query, pool = _narrow(text, dishes)
    found = _scored([text, query], pool)  # "burger" may be in the name ("McAloo Tikki Burger")
    if pool is not dishes and not (found and found[0].score >= LOW):
        return _scored([query], dishes)
    return found


@dataclass(frozen=True)
class Verdict:
    """`match`: this dish. `ask`: the customer picks from `candidates`. `none`: nothing close."""

    kind: Literal["match", "ask", "none"]
    dish: Dish | None = None
    candidates: list[Dish] = field(default_factory=list)
    more: int = 0  # fair matches left out of `candidates`, to be put when the customer asks again


def pick(text: str, dishes: Sequence[Dish], limit: int = SHOWN) -> Verdict:
    """The dish the customer's words name. A wrong dish on an order is worse than one more
    question, so a dish is taken only when it is the whole name or clearly ahead of the rest."""
    said = set(normalise(text).split())
    pool = dishes if said & COMBO_WORDS else [d for d in dishes if d.kind != "combo"]
    ranked = rank(text, pool)
    if not ranked:
        return Verdict("none")
    top, second = ranked[0].score, ranked[1].score if len(ranked) > 1 else 0.0
    if (top >= 1.0 and second < 1.0) or (top >= HIGH and top - second >= GAP):
        return Verdict("match", ranked[0].dish)
    near = [m.dish for m in ranked if m.score >= LOW]
    if not near:
        return Verdict("none")
    return Verdict("ask", candidates=near[:limit], more=max(len(near) - limit, 0))
