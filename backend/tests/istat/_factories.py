"""Synthetic ISTAT rows for the tests (#345): no dependency on the real data."""

from __future__ import annotations

from crime_risk_analyzer.istat.data import PlaceType
from crime_risk_analyzer.istat.mapping import MatchKind
from crime_risk_analyzer.istat.rows import (
    REASON_BELOW_THRESHOLD,
    REASON_BREAK_2016,
    IstatPoi,
    IstatRow,
    Link,
)


def make_link(
    hazard: str = "Property_theft",
    label: str = "Furto di beni",
    match_kind: MatchKind = "broader",
) -> Link:
    return Link(hazard=hazard, hazard_label_it=label, match_kind=match_kind)


def make_row(
    item: str = "THEFT",
    *,
    label: str = "furti",
    place: str = "058091",
    name: str = "Comune di Roma",
    short: str = "Roma",
    kind: PlaceType = "municipality",
    offences: int | None = 134169,
    comparison: int | None = 148910,
    rate: float | None = 4876.4,
    below_threshold: bool = False,
    italy: float | None = 1788.7,
    variation: int | None = -10,
    reason: str | None = None,
    rottura_2016: bool = False,
    links: tuple[Link, ...] | None = None,
) -> IstatRow:
    return IstatRow(
        place_code=place,
        place_name=name,
        place_short=short,
        place_type=kind,
        item=item,
        item_label=label,
        year=2024,
        comparison_year=2014,
        offences=offences,
        comparison_offences=comparison,
        rate=rate,
        rate_below_threshold=below_threshold,
        italy_rate=italy,
        change_pct=variation,
        no_change_reason=reason,
        break_2016=rottura_2016,
        links=(make_link(),) if links is None else links,
    )


def make_frame(
    *,
    place: str = "058091",
    name: str = "Comune di Roma",
    short: str = "Roma",
    kind: PlaceType = "municipality",
) -> IstatRow:
    return make_row(
        "TOT",
        label="totale",
        place=place,
        name=name,
        short=short,
        kind=kind,
        offences=217536,
        comparison=216750,
        rate=7906.3,
        italy=4069.6,
        # The total includes facts decriminalised in 2016: no variation (#353).
        variation=None,
        reason=REASON_BREAK_2016,
        rottura_2016=True,
        links=(),
    )


def istat_poi(*rows: IstatRow) -> IstatPoi:
    first = rows[0]
    return IstatPoi(
        frame=make_frame(
            place=first.place_code,
            name=first.place_name,
            short=first.place_short,
            kind=first.place_type,
        ),
        rows=rows,
    )


BANKROB = make_row(
    "BANKROB",
    label="rapine in banca",
    offences=3,
    comparison=46,
    rate=0.1,
    italy=0.1,
    variation=None,
    reason=REASON_BELOW_THRESHOLD,
    links=(make_link("Bank_robbery", "Rapina in banca", "exact"),),
)

#: Same item above the threshold of 20 offences (#365 D2): it enters the block.
BANK_ROBBERIES = make_row(
    "BANKROB",
    label="rapine in banca",
    offences=46,
    comparison=120,
    rate=1.7,
    italy=0.5,
    variation=-62,
    links=(make_link("Bank_robbery", "Rapina in banca", "exact"),),
)
