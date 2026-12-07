"""One-off migration of the on-disk formats from Italian to English keys (#569).

The code reads only the English names: this script rewrites records written in
the previous (Italian) format. It recognises each file by its CONTENT (not by its
path), rewrites only the keys and the enumerated values listed below, and leaves
the rest of the file as it was (JSON: byte for byte, i.e. indentation, key order,
line endings, BOM; CSV: re-serialised with the ``csv`` module, so redundant quoting
may be dropped). With ``--in-place`` each file is written atomically (temporary
file in the same folder, then ``os.replace``). It is idempotent: a file already
migrated is left unchanged, so running it twice is harmless.

Kinds handled:

- ``run``: ``results/runs/*.json`` (``RunRecord``);
- ``snapshot``: POI snapshots (envelope or bare list);
- ``outcome``: C1 city-agnostic snapshots (``CaptureOutcome``);
- ``experiment``: ``experiments/*.json``;
- ``offences`` / ``places``: the ISTAT data files (renamed to ``offences.json`` /
  ``places.json``);
- ``boundaries``: the GeoJSON of the uploaded boundaries;
- CSV: the user source tables (``osm_table``, ``data``, ``hazard_table``) and the
  gold annotation sheet (renamed to ``risks_to_annotate.csv``).

Derived reports (comparison, aggregate and C1 report files) are NOT migrated:
regenerate them from the migrated records.

Usage::

    uv run python -m scripts.migrate_disk_formats --input OLD_DIR --output NEW_DIR
    uv run python -m scripts.migrate_disk_formats --input DIR --in-place
    uv run python -m scripts.migrate_disk_formats --input DIR --in-place --dry-run

With ``--output`` the input is never touched (use it on a copy of the archive).
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import re
import shutil
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

__all__ = ["MigrationResult", "main", "migrate_bytes", "migrate_tree"]

Kind = Literal[
    "run",
    "snapshot",
    "outcome",
    "experiment",
    "offences",
    "places",
    "boundaries",
    "csv_osm",
    "csv_data",
    "csv_hazard",
    "csv_gold",
]

# --- key maps (old -> new) -------------------------------------------------------

_SNAPSHOT_KEYS = {
    "formato": "format",
    "provenienza": "provenance",
    "catturato_il": "captured_at",
    "citta": "city",
    "zona": "zone",
    "taglio_osm": "osm_cut",
    "configurazione_canonica": "canonical_config",
    "selettori_hash": "selectors_hash",
    "n_selettori": "n_selectors",
    "tipi_elemento": "element_types",
}

_ISTAT_METRICS_KEYS = {
    "versione": "version",
    "cifre_totali": "figures_total",
    "cifre_istat": "istat_figures",
    "frasi_scartabili": "discardable_sentences",
    "voci_fornite": "items_provided",
    "voci_citate": "items_cited",
    "frasi_istat": "istat_sentences",
    "frasi_istat_con_luogo": "istat_sentences_with_place",
    "frasi_istat_con_luogo_ereditato": "istat_sentences_with_inherited_place",
    "direzioni_totali": "directions_total",
    "direzioni_coerenti": "directions_consistent",
    "confronti_totali": "comparisons_total",
    "confronti_coerenti": "comparisons_consistent",
    "corrispondenze_non_dichiarate": "undeclared_matches",
    "numeri_in_lettere": "numbers_in_words",
    "codici_voce": "item_codes",
    "frasi_escluse_m1": "m1_excluded_sentences",
    "frasi_escluse_senza_voce": "m1_excluded_without_item",
}

_RUN_KEYS = {
    "citta": "city",
    "zona": "zone",
    "narrativa": "narrative",
    "narrativa_grezza": "raw_narrative",
    "poi_nel_prompt": "pois_in_prompt",
    "istat_frasi_scartate": "istat_discarded_sentences",
    "snapshot_catturato_il": "snapshot_captured_at",
    "snapshot_configurazione_canonica": "snapshot_canonical_config",
    "istat_versione_dati": "istat_data_version",
    "selettori_hash": "selectors_hash",
    "n_selettori": "n_selectors",
    "tipi_elemento": "element_types",
    **_ISTAT_METRICS_KEYS,
}

_EXPERIMENT_KEYS = {"citta": "city", "zona": "zone"}

_OFFENCES_KEYS = {
    "titolo": "title",
    "estratto_il": "extracted_on",
    "licenza": "license",
    "anno": "year",
    "anno_confronto": "comparison_year",
    "voci": "items",
    "valori": "values",
    "delitti": "offences",
    "tasso": "rate",
    "tasso_sotto_soglia": "rate_below_threshold",
}

_PLACES_KEYS = {
    "fonte": "source",
    "generato_il": "generated_on",
    "licenza": "license",
    "luoghi": "places",
    "codice": "code",
    "tipo": "type",
    "nome": "name",
    "nome_breve": "short_name",
    "provincia": "province",
    "punto_interno": "interior_point",
    "geometria": "geometry",
}

_BOUNDARIES_KEYS = {
    "codice": "code",
    "tipo": "type",
    "nome": "name",
    "nome_breve": "short_name",
    "provincia": "province",
}

_PLACE_TYPE_VALUES = {"comune": "municipality", "provincia": "province"}

#: JSON key -> {old value: new value}, applied BEFORE the key renaming.
_RUN_VALUES = {"context_format": {"per_classe": "per_class"}}
_PLACES_VALUES = {"tipo": _PLACE_TYPE_VALUES}
_BOUNDARIES_VALUES = {"tipo": _PLACE_TYPE_VALUES}

_YES_NO = {"si": "yes", "sì": "yes", "no": "no"}
_MATCHES = {"esatta": "exact", "piu_larga": "broader", "piu_stretta": "narrower"}

_CSV_COLUMNS: dict[str, dict[str, str]] = {
    "csv_osm": {"classe": "class"},
    "csv_data": {
        "luogo": "place",
        "voce": "item",
        "voce_etichetta": "item_label",
        "anno": "year",
        "delitti": "offences",
        "tasso": "rate",
        "tasso_sotto_soglia": "rate_below_threshold",
    },
    "csv_hazard": {
        "voce": "item",
        "corrispondenza": "match_kind",
        "serie_non_confrontabile": "non_comparable_series",
        "nota": "note",
    },
    "csv_gold": {
        "citta": "city",
        "zona": "zone",
        "fonte_verificata": "source_verified",
    },
}
#: CSV column (old name) -> {old value: new value}.
_CSV_VALUES: dict[str, dict[str, dict[str, str]]] = {
    "csv_data": {"tasso_sotto_soglia": _YES_NO},
    "csv_hazard": {"corrispondenza": _MATCHES, "serie_non_confrontabile": _YES_NO},
}

#: File renames applied when the migrated file is written.
_FILE_RENAMES = {
    "delitti.json": "offences.json",
    "luoghi.json": "places.json",
    "rischi_da_annotare.csv": "risks_to_annotate.csv",
}


@dataclass(frozen=True)
class MigrationResult:
    """Outcome for one file: what it was recognised as and whether it changed."""

    source: Path
    target: Path
    kind: str | None
    changed: bool


# --- recognition ----------------------------------------------------------------


def _json_kind(data: object) -> Kind | None:
    if isinstance(data, list):
        records = [
            cast("dict[str, object]", x)
            for x in cast("list[object]", data)
            if isinstance(x, dict)
        ]
        if records and all("ontology_class" in record for record in records):
            return "snapshot"
        return None
    if not isinstance(data, dict):
        return None
    keys = set(cast("dict[str, object]", data))
    if {"run_id", "metrics"} <= keys:
        return "run"
    if "poi" in keys and ({"provenienza", "provenance"} & keys or "formato" in keys):
        return "snapshot"
    if "status" in keys and ("capture" in keys or "error_type" in keys):
        return "outcome"
    if "cases" in keys and "mode" in keys:
        return "experiment"
    if {"valori", "voci"} <= keys or {"values", "items"} <= keys:
        return "offences"
    if keys & {"luoghi", "places"} and ("url" in keys):
        return "places"
    if "features" in keys:
        return "boundaries"
    return None


def _csv_kind(header: Sequence[str]) -> Kind | None:
    cols = set(header)
    if {"luogo", "voce", "voce_etichetta"} <= cols or {"place", "item_label"} <= cols:
        return "csv_data"
    if {"hazard", "voce", "corrispondenza"} <= cols or {"hazard", "match_kind"} <= cols:
        return "csv_hazard"
    if {"osm_tag", "classe"} <= cols or {"osm_tag", "class"} <= cols:
        return "csv_osm"
    if {"run_id", "poi", "hazard", "confidence"} <= cols and (
        {"citta", "zona"} <= cols or {"city", "zone"} <= cols
    ):
        return "csv_gold"
    return None


# --- JSON (text level, formatting preserved) -------------------------------------


def _key_pattern(keys: Iterable[str]) -> re.Pattern[str]:
    alternatives = "|".join(sorted(map(re.escape, keys), key=len, reverse=True))
    return re.compile(r'(?<!\\)"(' + alternatives + r')"(\s*:)')


def _rename_json_keys(text: str, keys: Mapping[str, str]) -> str:
    pattern = _key_pattern(keys)
    return pattern.sub(lambda m: f'"{keys[m.group(1)]}"{m.group(2)}', text)


def _rename_json_values(text: str, values: Mapping[str, Mapping[str, str]]) -> str:
    for key, mapping in values.items():
        for old, new in mapping.items():
            pattern = re.compile(
                r'((?<!\\)"' + re.escape(key) + r'"\s*:\s*)"' + re.escape(old) + '"'
            )
            text = pattern.sub(lambda m, new=new: f'{m.group(1)}"{new}"', text)
    return text


_JSON_RULES: dict[str, tuple[Mapping[str, str], Mapping[str, Mapping[str, str]]]] = {
    "run": (_RUN_KEYS, _RUN_VALUES),
    "snapshot": (_SNAPSHOT_KEYS, {}),
    "outcome": (_SNAPSHOT_KEYS, {}),
    "experiment": (_EXPERIMENT_KEYS, {"context_format": {"per_classe": "per_class"}}),
    "offences": (_OFFENCES_KEYS, {}),
    "places": (_PLACES_KEYS, _PLACES_VALUES),
    "boundaries": (_BOUNDARIES_KEYS, _BOUNDARIES_VALUES),
}


def _migrate_json(text: str, kind: str) -> str:
    keys, values = _JSON_RULES[kind]
    text = _rename_json_values(text, values)
    return _rename_json_keys(text, keys)


# --- CSV ------------------------------------------------------------------------


def _detect_delimiter(header_line: str) -> str:
    return ";" if header_line.count(";") > header_line.count(",") else ","


def _migrate_csv(text: str, kind: str) -> str:
    bom = "﻿" if text.startswith("﻿") else ""
    body = text[len(bom) :]
    newline = "\r\n" if "\r\n" in body else "\n"
    # An optional first line ``sep=;`` (Excel hint) is kept verbatim.
    hint = ""
    first, _, rest = body.partition(newline)
    if re.fullmatch(r"sep=.?", first, flags=re.IGNORECASE):
        hint, body = first + newline, rest
    header_line = body.partition(newline)[0]
    delimiter = _detect_delimiter(header_line)
    rows = list(csv.reader(io.StringIO(body, newline=""), delimiter=delimiter))
    if not rows:
        return text
    columns = _CSV_COLUMNS[kind]
    old_header = rows[0]
    rows[0] = [columns.get(name.strip(), name) for name in old_header]
    value_maps = _CSV_VALUES.get(kind, {})
    for index, name in enumerate(old_header):
        mapping = value_maps.get(name.strip())
        if mapping is None:
            continue
        for row in rows[1:]:
            if index < len(row):
                row[index] = mapping.get(row[index].strip().lower(), row[index])
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator=newline)
    writer.writerows(rows)
    out = buffer.getvalue()
    if not body.endswith(newline):
        out = out.removesuffix(newline)
    return bom + hint + out


# --- public API ---------------------------------------------------------------


def migrate_bytes(data: bytes, suffix: str) -> tuple[str | None, bytes]:
    """Return ``(kind, migrated bytes)``; ``kind`` is ``None`` if not recognised.

    The bytes are returned unchanged when the file is already migrated.
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None, data
    if suffix == ".json":
        try:
            parsed: object = json.loads(text.lstrip("﻿"))
        except ValueError:
            return None, data
        kind = _json_kind(parsed)
        if kind is None:
            return None, data
        migrated = _migrate_json(text, kind)
        json.loads(migrated.lstrip("﻿"))  # the rewrite must stay valid JSON
        return kind, migrated.encode("utf-8")
    if suffix == ".csv":
        sample = text.lstrip("﻿")
        if re.match(r"sep=.?\r?\n", sample, re.IGNORECASE):
            sample = sample.split("\n", 1)[1]
        header_line = sample.splitlines()[0] if sample.strip() else ""
        header: list[str] = next(
            csv.reader([header_line], delimiter=_detect_delimiter(header_line)),
            cast("list[str]", []),
        )
        kind = _csv_kind([name.strip() for name in header])
        if kind is None:
            return None, data
        return kind, _migrate_csv(text, kind).encode("utf-8")
    return None, data


def _target_for(source: Path, input_root: Path, output_root: Path) -> Path:
    relative = source.relative_to(input_root)
    new_name = _FILE_RENAMES.get(relative.name, relative.name)
    return output_root / relative.with_name(new_name)


def _write_atomic(target: Path, data: bytes) -> None:
    """Write ``data`` to a temporary file next to ``target``, then replace it."""
    temporary = target.with_name(f".{target.name}.tmp")
    try:
        temporary.write_bytes(data)
        os.replace(temporary, target)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def migrate_tree(
    input_path: Path,
    output_path: Path | None = None,
    *,
    dry_run: bool = False,
    copy_unrecognised: bool = True,
) -> list[MigrationResult]:
    """Migrate every recognised file under ``input_path``.

    ``output_path=None`` migrates in place (renaming the files whose NAME changed).
    With an output folder the input is untouched; unrecognised files are copied as
    they are unless ``copy_unrecognised`` is false.
    """
    in_place = output_path is None
    input_root = input_path if input_path.is_dir() else input_path.parent
    output_root = input_root if output_path is None else output_path
    files = [input_path] if input_path.is_file() else sorted(input_path.rglob("*"))
    results: list[MigrationResult] = []
    for source in files:
        if not source.is_file():
            continue
        data = source.read_bytes()
        kind, migrated = migrate_bytes(data, source.suffix.lower())
        target = _target_for(source, input_root, output_root)
        changed = migrated != data or target != source
        results.append(MigrationResult(source, target, kind, changed))
        if dry_run:
            continue
        if kind is None and (in_place or not copy_unrecognised):
            continue
        if not changed and in_place:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if kind is None:
            shutil.copy2(source, target)
            continue
        _write_atomic(target, migrated)
        if in_place and target != source:
            source.unlink()
    return results


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("--input", required=True, type=Path, help="folder or file")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--output", type=Path, help="folder for the migrated copy")
    target.add_argument("--in-place", action="store_true", help="rewrite the input")
    parser.add_argument("--dry-run", action="store_true", help="only report")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    input_path: Path = args.input
    if not input_path.exists():
        print(f"input not found: {input_path}", file=sys.stderr)
        return 2
    if args.output is not None and args.output.resolve() == input_path.resolve():
        print("--output must differ from --input (use --in-place)", file=sys.stderr)
        return 2
    results = migrate_tree(
        input_path, None if args.in_place else args.output, dry_run=args.dry_run
    )
    for result in results:
        if result.kind is None:
            continue
        status = "migrate" if result.changed else "ok"
        print(f"{status:8} {result.kind:11} {result.source}")
    migrated = sum(1 for r in results if r.kind is not None and r.changed)
    recognised = sum(1 for r in results if r.kind is not None)
    verb = "would migrate" if args.dry_run else "migrated"
    print(f"{verb} {migrated} of {recognised} recognised files ({len(results)} seen)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
