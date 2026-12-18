"""The key-rate report's glossary, read from ``glossary.yaml`` (package data).

WHY THIS EXISTS. Terms a reader cannot look up stop a reader; the definitions live once,
as data beside this module, and the renderer prints those that occur on its page. The
same file carries the intros of the assumption groups and the term list of the tiers
of a reported key rate (``tiers``): a record and a report carry a tier's identifier
only, and every label a reader sees is read here (:func:`tier_label`,
:func:`tier_short`), so that renaming a label is one edit of the file.
The glossary entries of the three tiers are not written in ``terms``: :func:`terms`
makes them from the term list (the label and its capitalised form as aliases, the
tier's text and ``see``), so a label has one home there too. A text of ``terms``
that names a tier writes ``{tier:<id>}`` (the label) or ``{a tier:<id>}`` (the
label with its article), which :func:`terms` replaces from the term list.
This module only loads and indexes the file; ``glossary.yaml``'s header says
what a text may claim.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any, Final

import yaml

__all__ = [
    "GLOSSARY_NAME",
    "TIER_FIELDS",
    "Category",
    "Term",
    "Tier",
    "categories",
    "see_claims",
    "term_anchor",
    "terms",
    "tier",
    "tier_from_deprecated",
    "tier_ids",
    "tier_label",
    "tier_short",
    "tier_terms",
    "tiers",
]

#: The package-data file beside this module.
GLOSSARY_NAME: Final[str] = "glossary.yaml"

#: A ``see`` that is a claim id rather than a document anchor.
_CLAIM_ID: Final = re.compile(r"^[a-z0-9-]+(/[a-z0-9-]+)*/[a-z]+:[A-Za-z0-9._-]+$")

#: A tier named in a text of ``terms``: ``{tier:<id>}`` or ``{a tier:<id>}``.
_TIER_PLACE: Final = re.compile(r"\{(a )?tier:([a-z_]+)\}")


@dataclass(frozen=True)
class Term:
    """One glossary entry: its name, the labels that name it, its text, a pointer."""

    term: str
    aliases: tuple[str, ...]
    text: str
    see: str | None
    #: A term of optical receivers only (``optical: true``): left out of the
    #: glossary of a run whose stations are all declared finite POVMs, where
    #: it occurs only in a claim's title or a not-applicable check.
    optical: bool = False

    @property
    def anchor(self) -> str:
        """Return the entry's anchor in the page."""
        return term_anchor(self.term)

    @property
    def see_claim(self) -> str | None:
        """Return ``see`` where it is a claim id."""
        return self.see if self.see and _CLAIM_ID.match(self.see) else None


@dataclass(frozen=True)
class Category:
    """An assumption category's readable heading and its evidence intro."""

    heading: str
    intro: str


@dataclass(frozen=True)
class Tier:
    """One tier of a reported key rate (``foundations/def:tiers``), from the term list.

    ``id`` is the machine identifier a record and a report carry; ``label`` the
    display label, ``short`` its form before a noun, ``article`` the indefinite
    article of ``label``; ``deprecated`` the labels the tier carried before.
    """

    id: str
    label: str
    short: str
    article: str
    text: str
    see: str
    deprecated: tuple[str, ...]


#: The fields every entry of ``tiers`` carries (``glossary.yaml``'s header).
TIER_FIELDS: Final[tuple[str, ...]] = (
    "id", "label", "short", "article", "text", "see", "deprecated",
)


#: Greek and other symbols of a term, spelled out so that anchors stay ASCII
#: and distinct ("ε* (completeness)" is not "completeness").
_SPELLED: Final[Mapping[str, str]] = {
    "ε": "eps", "\u03b1": "alpha", "λ": "lambda",
    "\u2113": "ell", "τ": "tau", "*": "-star",
}


def term_anchor(term: str) -> str:
    """Return ``g-`` and the term reduced to ASCII letters, digits and dashes."""
    spelled = "".join(_SPELLED.get(char, char) for char in term.lower())
    slug = re.sub(r"[^a-z0-9]+", "-", spelled).strip("-")
    return "g-" + (slug or "term")


@cache
def _data() -> Mapping[str, Any]:
    text = (
        resources.files("certiqs_key.runs.report")
        .joinpath(GLOSSARY_NAME)
        .read_text(encoding="utf-8")
    )
    data = yaml.safe_load(text)
    if not isinstance(data, Mapping):
        raise ValueError(f"{GLOSSARY_NAME} holds no mapping")
    return data


@cache
def terms() -> tuple[Term, ...]:
    """Return every glossary entry: the file's in file order, then the tiers'.

    A tier's entry is made from the term list (:func:`tier_terms`). Raises
    ``ValueError`` where the file writes an entry of the same name, since the
    term list is the label's one home.
    """
    written = tuple(
        Term(
            term=str(item["term"]),
            aliases=tuple(str(alias) for alias in item.get("aliases") or ()),
            text=_name_tiers(" ".join(str(item["text"]).split())),
            see=None if item.get("see") is None else str(item["see"]),
            optical=bool(item.get("optical", False)),
        )
        for item in _data().get("terms") or ()
    )
    made = tier_terms()
    twice = {term.term for term in written} & {term.term for term in made}
    if twice:
        raise ValueError(f"{GLOSSARY_NAME}: terms writes the tier entries "
                         f"{sorted(twice)}, which are made from the term list")
    return written + made


def _name_tiers(text: str) -> str:
    """Return ``text`` with each ``{tier:<id>}`` and ``{a tier:<id>}`` replaced.

    The label comes from the term list (:func:`tier_label`); an unknown
    identifier raises ``KeyError``.
    """
    return _TIER_PLACE.sub(
        lambda match: tier_label(match.group(2), article=bool(match.group(1))),
        text,
    )


def tier_terms() -> tuple[Term, ...]:
    """Return the glossary entries of the tiers, made from the term list.

    One per tier, named by its label, with the label and its capitalised form
    as aliases and the tier's ``text`` and ``see``.
    """
    return tuple(
        Term(
            term=entry.label,
            aliases=tuple(dict.fromkeys((entry.label, _capitalised(entry.label)))),
            text=entry.text,
            see=entry.see,
        )
        for entry in tiers()
    )


@cache
def categories() -> Mapping[str, Category]:
    """Return the heading and intro of every assumption category."""
    return {
        str(name): Category(
            str(item["heading"]),
            " ".join(str(item["intro"]).split()),
        )
        for name, item in (_data().get("categories") or {}).items()
    }


def see_claims() -> list[str]:
    """Return every claim id a glossary entry points at, once."""
    return list(dict.fromkeys(
        term.see_claim for term in terms() if term.see_claim is not None
    ))


@cache
def tiers() -> tuple[Tier, ...]:
    """Return the tiers of the term list, weakest first.

    Raises ``ValueError`` when an entry lacks a field of :data:`TIER_FIELDS`.
    """
    found = []
    for item in _data().get("tiers") or ():
        missing = [name for name in TIER_FIELDS if name not in item]
        if missing:
            raise ValueError(f"{GLOSSARY_NAME}: tier {item.get('id')!r} lacks "
                             + ", ".join(missing))
        found.append(Tier(
            id=str(item["id"]),
            label=str(item["label"]),
            short=str(item["short"]),
            article=str(item["article"]),
            text=" ".join(str(item["text"]).split()),
            see=str(item["see"]),
            deprecated=tuple(str(old) for old in item["deprecated"] or ()),
        ))
    return tuple(found)


def tier_ids() -> tuple[str, ...]:
    """Return the tier identifiers, weakest first."""
    return tuple(entry.id for entry in tiers())


def tier(tier_id: str) -> Tier:
    """Return the tier whose identifier is ``tier_id``.

    Raises ``KeyError`` naming the known identifiers when there is none: a
    label or a deprecated value passed where an identifier belongs is refused,
    not guessed.
    """
    for entry in tiers():
        if entry.id == tier_id:
            return entry
    raise KeyError(f"no tier has the identifier {tier_id!r}; the tiers are "
                   + ", ".join(tier_ids()))


def _capitalised(text: str) -> str:
    return text[:1].upper() + text[1:]


def tier_label(tier_id: str, *, article: bool = False, capital: bool = False) -> str:
    """Return a tier's display label, as the term list gives it.

    ``article`` puts the indefinite article before it, ``capital`` capitalises
    the first letter (of the article where there is one). An unknown
    identifier raises ``KeyError`` (:func:`tier`).
    """
    entry = tier(tier_id)
    text = f"{entry.article} {entry.label}" if article else entry.label
    return _capitalised(text) if capital else text


def tier_short(tier_id: str, *, capital: bool = False) -> str:
    """Return a tier's ``short`` form, the one written before a noun.

    An unknown identifier raises ``KeyError`` (:func:`tier`).
    """
    text = tier(tier_id).short
    return _capitalised(text) if capital else text


def tier_from_deprecated(label: str) -> str:
    """Return the identifier of the tier that ``label`` named before a rename.

    Frozen oracle data keeps the labels it was written with; a test comparing
    a live tier with it translates through this. An identifier passed here is
    returned as it is; any other string raises ``KeyError``.
    """
    for entry in tiers():
        if label == entry.id or label in entry.deprecated:
            return entry.id
    raise KeyError(f"{label!r} is neither a tier identifier nor a deprecated "
                   "tier label")
