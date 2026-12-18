r"""The tiers' term list, its LaTeX copy, and the labels written out by hand.

WHY THIS EXISTS. A tier label (the name of the tier a reported key rate
carries, ``foundations/def:tiers``) is read in the report, the MCP output, the
contracts and the documentation. Renaming the labels needed an inventory of
about five thousand occurrences, because every label was written
out by hand and one of them shared its word with the certification method, so
that each occurrence had to be read to tell the tier from the method. Now the
labels live in one term list (``tiers`` in
``src/certiqs_key/runs/report/glossary.yaml``), code reads them through
``certiqs_key.runs.report.glossary.tier_label``, and claim bodies write the
macros of ``spec/macros.tex`` (``\tierfloat``, ...): a rename is one edit of
the list and of the macros' expansions. This test keeps it so. It checks

(a) the term list: the identifiers, in order, each entry's fields, the length
    of its text, distinct labels, and no deprecated label equal to a current
    one;
(b) ``spec/macros.tex``: the twelve tier macros exist and expand to the label,
    capitalised, with its article, and capitalised with its article, as the
    term list gives them;
(c) every leftover deprecated label in TIER SENSE in the tracked files
    (:func:`deprecated_tier_hits`; the forms are listed at
    :func:`deprecated_forms`), outside history, frozen oracle data and
    generated views (:data:`EXCLUDED_PREFIXES`, :data:`EXCLUDED_GLOBS`). The
    bare word ``certified`` and the quoted ``"certified"`` are not looked for:
    the certification method keeps the word, as the status value of its
    evaluation and as a record key; nor is "first-order bound", the name the
    linearisation bound of ``meat-core/frank-wolfe/thm:firstorder`` keeps;
(d) a current label written out by hand in Python under ``src/``, ``runs/``
    or ``instances/`` (code reads the term list) or in a claim body under
    ``spec/modules/`` (it writes the macros). A claim header's plain-text
    fields cannot hold a macro and are not read; Markdown documentation may
    write a label in words.

THE SWEEP. Run this file as a script to print every hit of (c) as
``path:line: [form] line`` and a count per top-level directory::

    .venv/Scripts/python.exe tests/unit/test_tier_terms.py [--summary]

or ``pytest tests/unit/test_tier_terms.py -k deprecated`` to see the first
hits in the assertion message.
"""

from __future__ import annotations

import fnmatch
import io
import re
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
import yaml

from certiqs_key.runs.report.glossary import (
    TIER_FIELDS,
    tier,
    tier_from_deprecated,
    tier_label,
    tier_short,
    tiers,
)

ROOT = Path(__file__).resolve().parents[2]
TERM_LIST = "src/certiqs_key/runs/report/glossary.yaml"
MACROS = "spec/macros.tex"
THIS = "tests/unit/test_tier_terms.py"

#: The identifiers, weakest first (foundations/def:tiers orders the tiers).
TIER_IDS = ("estimate", "float_bound", "enclosed_bound")
#: The glossary's rule for a text (glossary.yaml's header).
TEXT_CHARACTERS = 400

#: Deprecated labels whose quoted value (a literal or a backticked word) is
#: not a tier use: the certification method's evaluation has the status value
#: "certified" and the run record a key "certified", both of which stay.
METHOD_KEEPS = frozenset({"certified"})

#: Paths never read by (c). History and working notes (reports/, old/,
#: context/, state/: an open item records the rename itself), registered
#: sources (refs/), frozen oracle data, and HUMAN_SCRATCHPAD.md, which agents
#: never read.
EXCLUDED_PREFIXES = (
    "reports/", "old/", "context/", "refs/", "state/",
    "tests/oracles/data/", "tests/data/b6-last-python-run/",
)
#: Frozen registries, changelogs, and generated views that follow their
#: sources (rebuilt by ``harness.assemble_contract --all``,
#: ``harness.generate_claim_closure`` and the paraphrase-pin refresh), plus
#: binary files.
EXCLUDED_GLOBS = (
    "tests/oracles/registry*.py", "CHANGELOG*",
    "spec/modules/*/contract.tex", "spec/modules/*/digest.tex",
    "spec/modules/*/graphs/*", "spec/module-graph.*",
    "spec/overview/chain.tex", "spec/overview/overview.tex",
    "*.pdf", "*.gz", "*.png", "*.jpg", "*.svg", "*.ico", "*.woff*",
)
EXCLUDED_FILES = frozenset({
    TERM_LIST, THIS, "harness/PITFALLS.md", "HUMAN_SCRATCHPAD.md",
    "src/certiqs_key/domain/claim_closure.json",
    "tests/unit/data/report_paraphrase_pins.json",
})

#: Between two words of a phrase: blanks, a TeX tie, or a line break with the
#: comment leader of the next line (``%``, ``#``, ``//``, ``*``, ``>``).
SEP = r"(?:[ \t~]+|[ \t]*\r?\n[ \t]*(?:%+|#+|//|\*|>)?[ \t]*)"
#: The nouns a tier label is the adjective of.
TIER_NOUNS = (
    r"tiers?", r"rungs?", r"numbers?", r"labels?", r"runs?",
    rf"key{SEP}lengths?", r"requests?",
)


@dataclass(frozen=True)
class Hit:
    """One occurrence of a deprecated tier label: where, which form, the line."""

    path: str
    line: int
    form: str
    text: str

    def __str__(self) -> str:
        """Return the hit as ``path:line: [form] line``."""
        return f"{self.path}:{self.line}: [{self.form}] {self.text}"


def deprecated_forms() -> list[tuple[str, re.Pattern[str]]]:
    r"""Return the (form name, pattern) pairs of every deprecated tier label.

    Built from each entry's ``deprecated`` list: ``<old>`` followed by a noun
    of :data:`TIER_NOUNS`; ``reported (at the )?<old>``; ``\tref{<old>}``,
    ``\tref[<old>]``, ``\term[...]{<old>}``; and, unless the method keeps the
    word (:data:`METHOD_KEEPS`), the value quoted as `` `<old>` ``,
    ``"<old>"`` or ``'<old>'``. Case is ignored but for the literal.
    """
    forms: list[tuple[str, re.Pattern[str]]] = []
    for entry in tiers():
        for old in entry.deprecated:
            word = re.escape(old)
            start = r"(?<![A-Za-z0-9_-])"
            forms += [
                (f"{old} <noun>", re.compile(
                    start + word + SEP + "(?:" + "|".join(TIER_NOUNS)
                    + r")(?![A-Za-z])", re.I)),
                (f"reported {old}", re.compile(
                    rf"{start}reported{SEP}(?:at{SEP}the{SEP})?{word}(?![A-Za-z0-9_-])",
                    re.I)),
                (f"\\tref {old}", re.compile(
                    rf"\\tref(?:\{{{word}\}}|\[{word}\])", re.I)),
                (f"\\term {old}", re.compile(
                    rf"\\term(?:\[[^\[\]{{}}]*\])?\{{{word}\}}", re.I)),
            ]
            if old not in METHOD_KEEPS:
                forms += [
                    (f"`{old}`", re.compile(rf"`{word}`", re.I)),
                    (f'"{old}"', re.compile(rf"\"{word}\"|'{word}'")),
                ]
    return forms


#: Tests that hold a live value against a frozen registry, which records
#: contract 1.0.0's labels (tests/oracles/README.md: frozen files are never
#: edited), so they quote the old value as data: the quoted-value forms are
#: not read in them; every other form is.
FROZEN_COUPLED = {
    "tests/golden/test_first_order_against_registry.py":
        "asserts the frozen ASSURANCE_VALUES_1_0_0 tuple",
    "tests/golden/test_slice2_parity_columns.py":
        "reads frozen oracle data whose reported_tier column holds the old value",
    "tests/unit/test_foundations_implements.py":
        "lists near-miss and retired spellings a tier value must not take",
}


def tracked_files(root: Path = ROOT) -> list[str]:
    """Return the repository's tracked files (``git ls-files``), POSIX paths."""
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True,
    ).stdout.decode("utf-8")
    return [path for path in out.split("\0") if path]


def excluded(path: str) -> bool:
    """Return whether (c) leaves ``path`` unread (the exclusions above)."""
    return (path in EXCLUDED_FILES
            or path.startswith(EXCLUDED_PREFIXES)
            or any(fnmatch.fnmatchcase(path, glob) for glob in EXCLUDED_GLOBS))


def _read_text(path: Path) -> str | None:
    """Return a file's text, or None for a binary or non-UTF-8 file."""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _hits(path: str, text: str,
          forms: list[tuple[str, re.Pattern[str]]]) -> list[Hit]:
    lines = text.splitlines()
    found: dict[tuple[int, int], Hit] = {}
    for form, pattern in forms:
        for match in pattern.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            shown = lines[line - 1].strip() if line <= len(lines) else ""
            found.setdefault((line, match.start()),
                             Hit(path, line, form, shown[:200]))
    return [found[key] for key in sorted(found)]


def deprecated_tier_hits(root: Path = ROOT) -> list[Hit]:
    """Return every deprecated tier label in tier sense in the tracked tree (c)."""
    forms = deprecated_forms()
    hits: list[Hit] = []
    for path in tracked_files(root):
        if excluded(path):
            continue
        text = _read_text(root / path)
        if text is not None:
            hits += _hits(path, text, [
                (form, pattern) for form, pattern in forms
                if path not in FROZEN_COUPLED or form[0] not in "`\""])
    return hits


def claim_body(text: str) -> tuple[str, int]:
    """Return a claim file's body (after its ``% ---`` header) and its first line."""
    lines = text.splitlines(keepends=True)
    marks = [index for index, line in enumerate(lines) if line.rstrip() == "% ---"]
    start = marks[1] + 1 if len(marks) >= 2 else 0
    return "".join(lines[start:]), start + 1


def hard_coded_labels(root: Path = ROOT) -> list[Hit]:
    """Return every current label written out in code or a claim body (d)."""
    labels = [entry.label for entry in tiers() if entry.label != entry.id]
    pattern = re.compile(
        r"(?<![A-Za-z-])(?:"
        + "|".join(SEP.join(re.escape(word) for word in label.split())
                   for label in labels)
        + r")(?![A-Za-z])", re.I)
    hits: list[Hit] = []
    for path in tracked_files(root):
        code = path.endswith(".py") and path.startswith(("src/", "runs/", "instances/"))
        claim = (path.startswith("spec/modules/") and "/claims/" in path
                 and path.endswith(".tex"))
        if not (code or claim) or path in (TERM_LIST, MACROS):
            continue
        text = _read_text(root / path)
        if text is None:
            continue
        first = 1
        if claim:
            text, first = claim_body(text)
        for hit in _hits(path, text, [("label", pattern)]):
            hits.append(Hit(path, hit.line + first - 1, hit.form, hit.text))
    return hits


# --- (a) the term list ----------------------------------------------------------


def _raw_tiers() -> list[dict[str, Any]]:
    data = yaml.safe_load((ROOT / TERM_LIST).read_text(encoding="utf-8"))
    return list(data["tiers"])


def test_the_term_list_names_the_three_tiers_weakest_first() -> None:
    raw = _raw_tiers()
    assert tuple(item["id"] for item in raw) == TIER_IDS
    for item in raw:
        assert set(item) == set(TIER_FIELDS), item["id"]
        for name in ("id", "label", "short", "article", "text", "see"):
            value = item[name]
            assert isinstance(value, str) and value.strip(), (item["id"], name)
        assert isinstance(item["deprecated"], list), item["id"]
    assert tuple(entry.id for entry in tiers()) == TIER_IDS


def test_every_tier_text_is_plain_and_short() -> None:
    for entry in tiers():
        assert 0 < len(entry.text) <= TEXT_CHARACTERS, (entry.id, len(entry.text))
        assert "\n" not in entry.text
        assert entry.see == "foundations/def:tiers", entry.id
        assert (ROOT / "spec/modules/foundations/claims/def-tiers.tex").is_file()
        assert entry.article in ("a", "an"), entry.id
        assert entry.label.startswith(entry.short), entry.id


def test_labels_are_distinct_and_no_deprecated_label_is_current() -> None:
    labels = [entry.label.lower() for entry in tiers()]
    shorts = [entry.short.lower() for entry in tiers()]
    assert len(set(labels)) == len(labels)
    assert len(set(shorts)) == len(shorts)
    old = [label.lower() for entry in tiers() for label in entry.deprecated]
    assert len(set(old)) == len(old)
    assert not set(old) & (set(labels) | set(shorts) | set(TIER_IDS))


def test_the_api_reads_the_term_list() -> None:
    float_bound = tier("float_bound")
    assert tier_label("float_bound") == float_bound.label
    assert tier_label("float_bound", article=True) == (
        f"{float_bound.article} {float_bound.label}")
    assert tier_label("estimate", article=True, capital=True)[0].isupper()
    assert tier_label("enclosed_bound", capital=True)[0].isupper()
    assert tier_short("enclosed_bound") == tier("enclosed_bound").short
    for entry in tiers():
        assert tier_from_deprecated(entry.id) == entry.id
        for old in entry.deprecated:
            assert tier_from_deprecated(old) == entry.id
    for wrong in ("first-order", "certified", float_bound.label, "rung"):
        with pytest.raises(KeyError):
            tier_label(wrong)
    with pytest.raises(KeyError):
        tier_from_deprecated("certificate")


# --- (b) the LaTeX copy -------------------------------------------------------


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def expected_macros() -> dict[str, str]:
    r"""Return the twelve tier macros and their expansions, from the term list.

    A macro is named by the first word of the identifier (``float_bound`` ->
    ``\tierfloat``), never by the label, so a renamed label edits only the
    expansions.
    """
    found: dict[str, str] = {}
    for entry in tiers():
        stem = entry.id.split("_")[0]
        found["tier" + stem] = tier_label(entry.id)
        found["Tier" + stem] = tier_label(entry.id, capital=True)
        found["atier" + stem] = tier_label(entry.id, article=True)
        found["Atier" + stem] = tier_label(entry.id, article=True, capital=True)
    return found


def test_the_macros_copy_the_term_list() -> None:
    text = (ROOT / MACROS).read_text(encoding="utf-8")
    defined = {
        match.group(1): match.group(2)
        for match in re.finditer(
            r"^\\newcommand\{\\([aA]?[tT]ier[a-z]+)\}\{([^{}]*)\}", text, re.M)
    }
    expected = expected_macros()
    assert len(expected) == 12
    assert defined == expected
    assert _capital(expected["atierestimate"]) == expected["Atierestimate"]


# --- (c) deprecated labels -------------------------------------------------------


def test_the_finder_sees_each_form_and_spares_the_method() -> None:
    forms = deprecated_forms()
    tier_uses = (
        "the first-order tier", "a Certified number", "reported at the certified",
        "the first-order\n% key length", "\\tref{certified}",
        "\\tref[first-order]{first-order numbers}",
        "\\term[a gloss]{first-order}", "is `first-order`", 'tier="first-order"',
        "certified run", "first-order runs",
    )
    for text in tier_uses:
        assert _hits("x", text, forms), text
    method = (
        "the first-order bound of thm:firstorder", "the certified evaluation",
        'status == "certified"', "status `certified`", "certified_on",
        "lem:certified-bracket",
        "uncertified tier", "a certified bracket", "first-order running",
    )
    for text in method:
        assert not _hits("x", text, forms), text


def test_no_deprecated_tier_label_is_left() -> None:
    hits = deprecated_tier_hits()
    assert not hits, (f"{len(hits)} deprecated tier label(s); run "
                      f"python {THIS} for all of them. First:\n"
                      + "\n".join(map(str, hits[:40])))


# --- (d) labels written out by hand ------------------------------------------------


def test_no_current_label_is_written_out_by_hand() -> None:
    hits = hard_coded_labels()
    assert not hits, (
        "a tier label written out in code (read it with "
        "certiqs_key.runs.report.glossary.tier_label) or in a claim body (write "
        "the macro of spec/macros.tex):\n" + "\n".join(map(str, hits)))


def _main(argv: list[str]) -> int:
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    hits = deprecated_tier_hits()
    if "--summary" not in argv:
        for hit in hits:
            print(hit)
    counts = Counter(hit.path.split("/", 1)[0] for hit in hits)
    for top, count in sorted(counts.items()):
        print(f"{count:6d}  {top}")
    print(f"{len(hits):6d}  total")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
