"""ISTAT metrics of the narrative (#345, spec 4.9), from the check outcome.

Version 2 (#365): ISTAT data are used in words in the [ONTOLOGIA] block, without
figures. The "ISTAT sentences" are those of any block that speak of the datum
(:attr:`~crime_risk_analyzer.istat.figures.CheckedSentence.parla_di_istat`); the
fields whose meaning changes are listed in
:class:`~crime_risk_analyzer.eval.schema.IstatMetrics`. Version 4 (#369): also
counts the ISTAT sentences excluded from M1; since #378 how many of these do not name an
item of the prompt rows (new field, ``None`` on earlier records: the
version does not change).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence

from crime_risk_analyzer.eval.schema import IstatMetrics
from crime_risk_analyzer.istat.data import TOTAL_ITEM
from crime_risk_analyzer.istat.figures import CheckOutcome, names_item_of_rows

__all__ = [
    "ISTAT_METRICS_VERSION",
    "compute_istat_metrics",
    "excluded_sentences_without_item",
    "sum_istat_metrics",
]

#: Version of the ISTAT metrics written by :func:`compute_istat_metrics`. 1 =
#: #345 (figures in the [ISTAT] block), 2 = #365 (data in words, no figures), 3 =
#: #368 (M1 does not measure ISTAT sentences: same counts, other text graded), 4 =
#: #369 (M1 excludes only ISTAT sentences with neither POI nor risk, counted in
#: ``m1_excluded_sentences``).
ISTAT_METRICS_VERSION = 4

#: Heuristic: the sentence says the item does not coincide with the risk.
_DECLARATION = re.compile(
    r"non coincid|ampia del rischio|pi(?:ù|u'?) ampi|pi(?:ù|u'?) ristrett"
    r"|solo (?:in )?parte|solo una parte|parzial|comprende anche"
)

_COUNTS = (
    "figures_total",
    "istat_figures",
    "discardable_sentences",
    "items_provided",
    "items_cited",
    "istat_sentences",
    "istat_sentences_with_place",
    "istat_sentences_with_inherited_place",
    "directions_total",
    "directions_consistent",
    "comparisons_total",
    "comparisons_consistent",
    "undeclared_matches",
    "numbers_in_words",
    "item_codes",
    "m1_excluded_sentences",
)


def excluded_sentences_without_item(
    excluded: Sequence[str], outcome: CheckOutcome
) -> list[str]:
    """Sentences excluded from M1 that name no item of the ISTAT rows of the
    prompt nor a linked risk (#378), in the order of the excluded ones.

    They are candidates to read by hand, not a verdict: a risk outside the
    knowledge base written with the words of the ISTAT datum ("according to the
    ISTAT data ... kidnappings") ends up here, but so does a sentence about the datum in
    general, with a synonym of the item, a list number or a sentence
    fragment. A sentence that names an item of the rows and also an invented risk
    is not there, nor is an invented variant that shares its root
    ("furti" covers "furti di identita' digitale"). The recognition is that of
    :func:`~crime_risk_analyzer.istat.figures.names_item_of_rows`: items and
    linked risks; the phrase "delitti denunciati" does not count, the label
    "totale dei delitti" does.
    """
    return [f for f in excluded if not names_item_of_rows(f, outcome.rows)]


def compute_istat_metrics(
    outcome: CheckOutcome,
    *,
    m1_excluded_sentences: int,
    m1_excluded_without_item: int | None = None,
) -> IstatMetrics:
    """Deterministic metrics on the raw text examined by the check.

    ``m1_excluded_sentences`` (#369) comes from outside: which ISTAT sentences M1
    excludes
    depends on the POIs and risks of the answer, which the check does not know
    (:func:`~crime_risk_analyzer.eval.metrics.m1_excluded_sentences`). So also
    ``m1_excluded_without_item`` (#378, :func:`excluded_sentences_without_item`).
    """
    sentences = outcome.sentences
    provided = {r.item for r in outcome.rows if r.item != TOTAL_ITEM}
    istat_sentences = [f for f in sentences if f.talks_about_istat]
    # An item is cited if an ISTAT sentence that the filter KEEPS names it.
    cited = {v for f in istat_sentences if f.reason is None for v in f.items} & provided
    inexact = {
        r.item for r in outcome.rows if any(c.match_kind != "exact" for c in r.links)
    }
    directions = [f for f in sentences if f.direction_consistent is not None]
    comparisons = [f for f in sentences if f.comparison_consistent is not None]
    return IstatMetrics(
        version=ISTAT_METRICS_VERSION,
        figures_total=sum(f.figures for f in sentences),
        istat_figures=sum(f.istat_figures for f in sentences),
        discardable_sentences=outcome.discarded_sentences,
        items_provided=len(provided),
        items_cited=len(cited),
        istat_sentences=len(istat_sentences),
        istat_sentences_with_place=sum(1 for f in istat_sentences if f.place),
        istat_sentences_with_inherited_place=sum(
            1 for f in istat_sentences if f.inherited_place
        ),
        directions_total=len(directions),
        directions_consistent=sum(1 for f in directions if f.direction_consistent),
        comparisons_total=len(comparisons),
        comparisons_consistent=sum(1 for f in comparisons if f.comparison_consistent),
        undeclared_matches=sum(
            1
            for f in istat_sentences
            if set(f.items) & inexact and not _DECLARATION.search(f.text.lower())
        ),
        numbers_in_words=outcome.numbers_in_words,
        item_codes=outcome.item_codes,
        m1_excluded_sentences=m1_excluded_sentences,
        m1_excluded_without_item=m1_excluded_without_item,
    )


def sum_istat_metrics(metrics: Iterable[IstatMetrics | None]) -> IstatMetrics | None:
    """Sum of the counts across repetitions (all of the same version).

    ``m1_excluded_without_item`` (#378) is ``None`` if it is missing in one repetition.
    """
    present = [m for m in metrics if m is not None]
    if not present:
        return None
    versions = {m.version for m in present}
    if len(versions) != 1:
        raise ValueError(
            f"metriche ISTAT di versioni diverse {sorted(versions)}: non si sommano"
        )
    sums: dict[str, int] = {
        name: sum(int(getattr(m, name)) for m in present) for name in _COUNTS
    }
    without_item = [m.m1_excluded_without_item for m in present]
    return IstatMetrics(
        version=versions.pop(),
        m1_excluded_without_item=(
            None
            if any(n is None for n in without_item)
            else sum(n for n in without_item if n is not None)
        ),
        **sums,
    )
