r"""Tier macros inside ``\term`` and ``\tref``, on the `format` fixture.

Motivation: a tier label is written in claim bodies as a macro of
`spec/macros.tex` (`\tierfloat`, `\atierfloat`, ...), so that renaming the
label is one edit (`tests/unit/test_tier_terms.py`). The harness reads defined
phrases by regex on the source; without expanding the macros, `\term{\tierfloat}`
would define the phrase "\tierfloat", the label in words would be another
phrase, an inflected `\tref[\tierfloat]{\atierfloat}` would resolve only by
accident of spelling, and the index of defined terms would sort the entry under
symbols. Each test adds the real tier macros to a copy of the fixture and
reads one consequence: resolution, the duplicate-definition check, the
term-link rule, and the generated contract.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
FORMAT = Path(__file__).resolve().parent / "fixtures" / "format"
DEF = "spec/modules/core-a/claims/def-object.tex"
CROSS = "spec/modules/core-b/claims/prop-cross.tex"
GLOSS = "a lower bound evaluated in floating point"


def tier_macro_lines() -> str:
    """Return the tier macro definitions of the real spec/macros.tex."""
    text = (REPO_ROOT / "spec" / "macros.tex").read_text(encoding="utf-8")
    lines = re.findall(r"^\\newcommand\{\\[aA]?[tT]ier[a-z]+\}\{[^{}]*\}$", text, re.M)
    assert len(lines) == 12, lines
    return "\n".join(lines) + "\n"


def edit(repo: Path, relative: str, old: str, new: str) -> None:
    """Replace one exact fragment of a fixture file, which must be there."""
    path = repo / relative
    text = path.read_text("utf-8")
    assert old in text, (relative, old)
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")


def tiered(tmp_path: Path, use: str = "Its value is \\tref[\\tierfloat]{\\atierfloat}, "
           "and \\tref{\\Tierfloat} names it.") -> Path:
    r"""Return a fixture copy with the tier macros, one ``\term`` and ``use``."""
    repo = tmp_path / "repo"
    shutil.copytree(FORMAT, repo)
    macros = repo / "spec" / "macros.tex"
    macros.write_text(macros.read_text("utf-8") + tier_macro_lines(),
                      encoding="utf-8", newline="\n")
    edit(repo, DEF, "as in \\cite[Def. 1]{alpha2020work}.",
         "as in \\cite[Def. 1]{alpha2020work}. Its first coordinate is a\n"
         f"\\term[{GLOSS}]{{\\tierfloat}}.")
    edit(repo, CROSS, "by \\xref{core-a/thm:bound}.\n",
         f"by \\xref{{core-a/thm:bound}}.\n{use}\n")
    return repo


def check(repo: Path) -> subprocess.CompletedProcess[str]:
    """Run the checker on ``repo`` from the repository root."""
    return subprocess.run(
        [sys.executable, "-m", "harness.check_claims", "--repo", str(repo)],
        cwd=REPO_ROOT, capture_output=True, text=True, encoding="utf-8", check=False)


def assemble(repo: Path, core: str) -> str:
    """Assemble ``core`` without a PDF and return its contract.tex."""
    result = subprocess.run(
        [sys.executable, "-m", "harness.assemble_contract", core, "--repo", str(repo),
         "--no-pdf"], cwd=REPO_ROOT, capture_output=True, text=True,
        encoding="utf-8", check=False)
    assert result.returncode == 0, result.stdout + result.stderr
    return (repo / "spec" / "modules" / core / "contract.tex").read_text("utf-8")


@pytest.mark.parametrize("use", [
    "Its value is \\tref[\\tierfloat]{\\atierfloat}, and \\tref{\\Tierfloat} names it.",
    # the label in words is a use of the phrase the macro defines
    "Its value is \\tref[floating-point bound]{\\atierfloat}.",
])
def test_a_tier_macro_defines_and_links_its_label(tmp_path: Path, use: str):
    result = check(tiered(tmp_path, use=use))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "presentation[" not in result.stdout


def test_an_undefined_tier_phrase_does_not_resolve(tmp_path: Path):
    result = check(tiered(tmp_path, use="Its value is \\tref{\\tierenclosed}."))
    assert result.returncode == 1
    assert ("\\tref names '\\tierenclosed', which no \\term of any contract "
            "defines") in result.stdout, result.stdout


def test_the_macro_and_the_words_are_one_phrase(tmp_path: Path):
    repo = tiered(tmp_path)
    edit(repo, DEF, "Its first coordinate is a\n",
         "A \\term[the same]{floating-point bound} again. Its first coordinate is a\n")
    result = check(repo)
    assert result.returncode == 1
    assert ("\\term{\\tierfloat} is already defined by this claim in the contract "
            "of core-a") in result.stdout, result.stdout


def test_an_unlinked_tier_macro_is_an_unlinked_use(tmp_path: Path):
    repo = tiered(tmp_path, use="Its value is \\atierfloat{} of the cap.")
    result = check(repo)
    assert result.returncode == 1
    assert re.search(r"prop-cross\.tex:\d+: presentation\[term-link\]: the first use "
                     r"of 'floating-point bound' in the section 'The consumer' is not "
                     r"linked", result.stdout), result.stdout


def test_the_contract_writes_the_label_where_it_indexes_and_links(tmp_path: Path):
    repo = tiered(tmp_path)
    own = assemble(repo, "core-a")
    assert ("\\termdef{term-floating-point-bound}{floating-point bound}" in own)
    assert "\\index{\\tier" not in own and "{\\tierfloat}" not in own
    terms = own.split("\\section*{Terms}", 1)[1].split("\\end{xltabular}", 1)[0]
    assert (f"\\termref{{term-floating-point-bound}}{{floating-point bound}} & {GLOSS}"
            in terms)
    foreign = assemble(repo, "core-b")
    link = "\\exttermref{../core-a/contract.pdf}{term-floating-point-bound}"
    assert f"Its value is {link}{{a floating-point bound}}, and" in foreign
    assert f"and {link}{{Floating-point bound}} names it." in foreign
    # the claim file keeps its macros: only the generated view writes labels
    assert "\\tref[\\tierfloat]{\\atierfloat}" in (repo / CROSS).read_text("utf-8")
