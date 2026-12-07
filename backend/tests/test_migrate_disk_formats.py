"""One-off migration of the on-disk formats from Italian to English keys (#569)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from scripts.migrate_disk_formats import main, migrate_bytes, migrate_tree

from crime_risk_analyzer.eval.city_agnostic import load_outcome
from crime_risk_analyzer.eval.schema import ExperimentConfig, RunRecord
from crime_risk_analyzer.eval.snapshots import load_snapshot, snapshot_provenance
from crime_risk_analyzer.istat.data import load_data
from crime_risk_analyzer.sources.parsing import UploadedFiles, check_sources

POI = {
    "id": "node/1",
    "name": "Banca",
    "lat": 41.9,
    "lon": 12.5,
    "osm_tags": "amenity=bank",
    "ontology_class": "Bank",
    "citta": "Roma",
}
CONFIG = {
    "selettori_hash": "h",
    "n_selettori": 3,
    "max_pois": 20,
    "per_selector_cap": 3,
    "per_class_cap": 3,
    "tipi_elemento": ["node", "way"],
}
OLD_RUN: dict[str, Any] = {
    "run_id": "exp__roma__colosseo__analyze__groq",
    "experiment": "exp",
    "citta": "Roma",
    "zona": "Colosseo",
    "mode": "analyze",
    "model_id": "groq",
    "status": "ok",
    "metrics": {
        "grounding": 0.8,
        "hallucination": 0.1,
        "quality_vacuous": False,
        "versione": 3,
        "latency_ms": 10,
        "cost_usd": 0.001,
    },
    "narrativa": "[ONTOLOGIA]\nTesto citta zona",
    "n_poi": 1,
    "risk_models": [],
    "narrativa_grezza": "grezzo",
    "poi_nel_prompt": ["node/1"],
    "istat_frasi_scartate": 1,
    "istat_metrics": {
        "versione": 4,
        "cifre_totali": 3,
        "cifre_istat": 0,
        "frasi_scartabili": 1,
        "voci_fornite": 3,
        "voci_citate": 2,
        "frasi_istat": 2,
        "frasi_istat_con_luogo": 2,
        "direzioni_totali": 1,
        "direzioni_coerenti": 1,
        "corrispondenze_non_dichiarate": 0,
        "numeri_in_lettere": 1,
        "codici_voce": 0,
        "frasi_escluse_m1": 2,
        "frasi_escluse_senza_voce": 1,
    },
    "frasi_escluse_m1": ["Roma ha dati."],
    "frasi_escluse_senza_voce": ["Altro dato."],
    "provenance": {
        "code_commit": "abc",
        "ontology_hash": "oh",
        "snapshot_id": "roma__colosseo",
        "model_id": "groq",
        "prompt_hash": "ph",
        "temperature": 0.0,
        "seed": 0,
        "experiment": "exp",
        "context_format": "per_classe",
        "snapshot_catturato_il": "2026-07-26T10:00:00+00:00",
        "snapshot_configurazione_canonica": CONFIG,
        "istat": True,
        "istat_versione_dati": "2026-10-06",
    },
}
OLD_SNAPSHOT: dict[str, Any] = {
    "formato": 2,
    "provenienza": {
        "catturato_il": "2026-07-26T10:00:00+00:00",
        "bbox": [1.0, 2.0, 3.0, 4.0],
        "citta": "Roma",
        "zona": "Colosseo",
        "taglio_osm": {"timestamp_osm_base": None, "overpass_url": "u"},
        "configurazione_canonica": CONFIG,
    },
    "poi": [POI],
}
OLD_OUTCOME: dict[str, Any] = {
    "status": "ok",
    "citta": "Roma",
    "zona": "Colosseo",
    "capture": {
        "citta": "Roma",
        "zona": "Colosseo",
        "lat": 41.9,
        "lon": 12.5,
        "bbox": [1.0, 2.0, 3.0, 4.0],
        "switch_ms": 100,
        "pois": [POI],
        "boundary": {
            "polygons": [[[[12.0, 41.0], [13.0, 41.0], [13.0, 42.0], [12.0, 41.0]]]]
        },
    },
    "error_type": None,
    "error": None,
    "provenienza": {
        "catturato_il": "2026-10-01T10:00:00+00:00",
        "configurazione_canonica": CONFIG,
    },
}
OLD_EXPERIMENT = (
    '{\n  "name": "e",\n  "mode": "analyze",\n  "model": "groq",\n'
    '  "context_format": "per_classe",\n'
    '  "cases": [\n    { "citta": "Roma", "zona": "Colosseo" }\n  ]\n}\n'
)
YEAR_VALUE = {"delitti": 1, "tasso": 0.5, "tasso_sotto_soglia": False}
OLD_OFFENCES: dict[str, Any] = {
    "anno": 2024,
    "anno_confronto": 2014,
    "dataset": "73_67",
    "estratto_il": "2026-10-06",
    "licenza": "CC BY 4.0",
    "titolo": "Delitti",
    "url": "u",
    "valori": {
        "IT": {"TOT": {"2024": YEAR_VALUE, "2014": YEAR_VALUE}},
        "001": {"TOT": {"2024": YEAR_VALUE, "2014": YEAR_VALUE}},
    },
    "voci": {"TOT": "totale"},
}
OLD_PLACES: dict[str, Any] = {
    "fonte": "ISTAT",
    "url": ["u"],
    "licenza": "CC BY 4.0",
    "generato_il": "2026-10-06",
    "luoghi": [
        {
            "codice": "001",
            "tipo": "comune",
            "nome": "Comune di Esempio",
            "nome_breve": "Esempio",
            "provincia": "P01",
            "bbox": [12.0, 41.0, 13.0, 42.0],
            "punto_interno": [12.5, 41.5],
            "geometria": {
                "type": "MultiPolygon",
                "coordinates": [
                    [[[12.0, 41.0], [13.0, 41.0], [13.0, 42.0], [12.0, 41.0]]]
                ],
            },
        },
        {
            "codice": "P01",
            "tipo": "provincia",
            "nome": "Provincia di Esempio",
            "nome_breve": "Esempio",
            "bbox": [12.0, 41.0, 13.0, 42.0],
            "punto_interno": [12.5, 41.5],
            "geometria": {
                "type": "MultiPolygon",
                "coordinates": [
                    [[[12.0, 41.0], [13.0, 41.0], [13.0, 42.0], [12.0, 41.0]]]
                ],
            },
        },
    ],
}
OLD_BOUNDARIES: dict[str, Any] = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {
                "codice": "001",
                "tipo": "comune",
                "nome": "Comune di Esempio",
                "nome_breve": "Esempio",
                "provincia": "058",
            },
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [[12.0, 41.0], [13.0, 41.0], [13.0, 42.0], [12.0, 41.0]]
                ],
            },
        }
    ],
}
OLD_OSM_CSV = "osm_tag,classe\namenity=bank,Banca\n"
OLD_DATA_CSV = (
    "luogo,voce,voce_etichetta,anno,delitti,tasso,tasso_sotto_soglia\n"
    "IT,TOT,totale,2024,100,50.0,no\n"
    "IT,TOT,totale,2014,110,55.0,no\n"
    "001,TOT,totale,2024,5,,si\n"
    "001,TOT,totale,2014,6,0.2,no\n"
    "IT,ROB,rapine,2024,50,5.0,no\n"
    "IT,ROB,rapine,2014,60,6.0,no\n"
    "001,ROB,rapine,2024,2,0.5,no\n"
    "001,ROB,rapine,2014,3,0.6,no\n"
)
OLD_HAZARD_CSV = (
    "hazard,voce,corrispondenza,serie_non_confrontabile,nota\n"
    "Rapina,TOT,piu_larga,si,Serie interrotta\n"
    "Furto,ROB,esatta,no,\n"
    "Vandalismo,,,no,Nessuna voce\n"
)
OLD_GOLD_CSV = (
    "run_id,citta,zona,poi,hazard,tag,confidence,source,fonte_verificata,note\n"
    "r1,Roma,Colosseo,Banca,Bank_robbery,ONTOLOGIA,verificato,s,vero,ok\n"
)


def _dumps(obj: object) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=2) + "\n"


def _migrate_json(obj: object, suffix: str = ".json") -> tuple[str | None, str]:
    kind, data = migrate_bytes(_dumps(obj).encode("utf-8"), suffix)
    return kind, data.decode("utf-8")


def test_run_record_is_migrated_and_validates() -> None:
    kind, migrated = _migrate_json(OLD_RUN)
    assert kind == "run"
    record = RunRecord.model_validate_json(migrated)
    assert (record.city, record.zone) == ("Roma", "Colosseo")
    assert record.narrative.startswith("[ONTOLOGIA]")
    assert record.raw_narrative == "grezzo"
    assert record.pois_in_prompt == ["node/1"]
    assert record.istat_discarded_sentences == 1
    assert record.metrics.version == 3
    assert record.istat_metrics is not None
    assert record.istat_metrics.version == 4
    assert record.istat_metrics.items_provided == 3
    assert record.istat_metrics.m1_excluded_without_item == 1
    assert record.m1_excluded_sentences == ["Roma ha dati."]
    assert record.m1_excluded_without_item == ["Altro dato."]
    assert record.provenance.context_format == "per_class"
    assert record.provenance.snapshot_captured_at == "2026-07-26T10:00:00+00:00"
    assert record.provenance.snapshot_canonical_config == {
        "selectors_hash": "h",
        "n_selectors": 3,
        "max_pois": 20,
        "per_selector_cap": 3,
        "per_class_cap": 3,
        "element_types": ["node", "way"],
    }
    assert record.provenance.istat_data_version == "2026-10-06"


def test_prose_values_are_not_touched() -> None:
    """Only keys (and the listed enumerated values) change, never free text."""
    _, migrated = _migrate_json(OLD_RUN)
    assert "Testo citta zona" in migrated
    assert json.loads(migrated)["narrative"] == OLD_RUN["narrativa"]


def test_snapshot_envelope_and_bare_list(tmp_path: Path) -> None:
    kind, migrated = _migrate_json(OLD_SNAPSHOT)
    assert kind == "snapshot"
    envelope = tmp_path / "a.json"
    envelope.write_text(migrated, encoding="utf-8")
    expected = {k: v for k, v in POI.items() if k != "citta"} | {"city": "Roma"}
    assert load_snapshot(envelope) == [expected]
    provenance = snapshot_provenance(envelope)
    assert provenance is not None
    assert provenance["city"] == "Roma"
    assert provenance["zone"] == "Colosseo"
    assert provenance["captured_at"] == "2026-07-26T10:00:00+00:00"
    assert provenance.get("osm_cut") == {
        "timestamp_osm_base": None,
        "overpass_url": "u",
    }
    assert provenance["canonical_config"]["element_types"] == ["node", "way"]
    assert json.loads(migrated)["format"] == 2

    bare_kind, bare = _migrate_json([POI])
    assert bare_kind == "snapshot"
    assert json.loads(bare)[0]["city"] == "Roma"


def test_city_agnostic_outcome(tmp_path: Path) -> None:
    kind, migrated = _migrate_json(OLD_OUTCOME)
    assert kind == "outcome"
    path = tmp_path / "roma.json"
    path.write_text(migrated, encoding="utf-8")
    outcome = load_outcome(path)
    assert (outcome.city, outcome.zone) == ("Roma", "Colosseo")
    assert outcome.capture is not None
    assert outcome.capture.pois[0]["city"] == "Roma"
    assert outcome.provenance is not None
    assert outcome.provenance.captured_at == "2026-10-01T10:00:00+00:00"
    assert outcome.provenance.canonical_config["selectors_hash"] == "h"


def test_failed_old_outcome_without_capture_is_recognised() -> None:
    old: dict[str, Any] = {
        "status": "error",
        "citta": "Roma",
        "zona": "Colosseo",
        "error_type": "GeocodeError",
        "error": "boom",
    }
    kind, migrated = _migrate_json(old)
    assert kind == "outcome"
    assert json.loads(migrated)["city"] == "Roma"


def test_experiment_config_keeps_its_formatting() -> None:
    kind, data = migrate_bytes(OLD_EXPERIMENT.encode("utf-8"), ".json")
    assert kind == "experiment"
    text = data.decode("utf-8")
    assert '{ "city": "Roma", "zone": "Colosseo" }' in text
    config = ExperimentConfig.model_validate_json(text)
    assert config.cases[0].city == "Roma"
    assert config.context_format == "per_class"
    # byte for byte the same apart from the renamed keys and value
    assert (
        text.replace('"city"', '"citta"')
        .replace('"zone"', '"zona"')
        .replace("per_class", "per_classe")
        == OLD_EXPERIMENT
    )


def test_istat_data_files_load_with_the_new_reader(tmp_path: Path) -> None:
    for name, obj in (("offences.json", OLD_OFFENCES), ("places.json", OLD_PLACES)):
        kind, migrated = _migrate_json(obj)
        assert kind in ("offences", "places")
        (tmp_path / name).write_text(migrated, encoding="utf-8")
    data = load_data(tmp_path)
    assert data.offences.year == 2024
    assert data.offences.items == {"TOT": "totale"}
    value = data.offences.value("001", "TOT", 2024)
    assert value is not None and value.offences == 1
    assert [(p.code, p.type) for p in data.places] == [
        ("001", "municipality"),
        ("P01", "province"),
    ]
    assert data.places[0].province == "P01"
    assert data.version == "2026-10-06"


def test_old_italian_istat_files_are_refused(tmp_path: Path) -> None:
    """No double reading: the loader does not understand the old keys."""
    from crime_risk_analyzer.istat.data import IstatDataError

    (tmp_path / "offences.json").write_text(_dumps(OLD_OFFENCES), encoding="utf-8")
    (tmp_path / "places.json").write_text(_dumps(OLD_PLACES), encoding="utf-8")
    with pytest.raises(IstatDataError):
        load_data(tmp_path)


def _sources(**csvs: str) -> UploadedFiles:
    ontology = (
        "@prefix m: <http://example.org/mini#> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        "m:Banca a owl:Class ;\n"
        "  rdfs:subClassOf [ a owl:Restriction ; owl:onProperty m:hasRisk ;\n"
        "                    owl:someValuesFrom m:Rapina ] .\n"
        "m:Rapina a owl:Class .\nm:Furto a owl:Class .\nm:Vandalismo a owl:Class .\n"
    )
    return UploadedFiles(
        ontology=ontology.encode("utf-8"),
        ontology_name="o.ttl",
        osm_table=csvs["osm"].encode("utf-8"),
        data=csvs["data"].encode("utf-8"),
        hazard_table=csvs["hazard"].encode("utf-8"),
        boundaries=_migrated_boundaries().encode("utf-8"),
    )


def _migrated_boundaries() -> str:
    return _migrate_json(OLD_BOUNDARIES)[1]


def _migrated_csv(text: str) -> str:
    kind, data = migrate_bytes(text.encode("utf-8"), ".csv")
    assert kind is not None
    return data.decode("utf-8")


def test_source_csvs_are_migrated_and_accepted() -> None:
    from crime_risk_analyzer.sources.vocabulary import OntologyVocabulary

    vocabulary = OntologyVocabulary(
        namespace="http://example.org/mini#",
        hazard="hasRisk",
        critical_event="hasEvent",
        performer="hasActor",
        vulnerability=("isFragileTo", "hasWeakness"),
    )
    old = _sources(osm=OLD_OSM_CSV, data=OLD_DATA_CSV, hazard=OLD_HAZARD_CSV)
    _, old_report = check_sources(old, vocabulary)
    assert not old_report.ok  # the old headers are rejected: no alias

    new = _sources(
        osm=_migrated_csv(OLD_OSM_CSV),
        data=_migrated_csv(OLD_DATA_CSV),
        hazard=_migrated_csv(OLD_HAZARD_CSV),
    )
    parsed, report = check_sources(new, vocabulary)
    assert report.ok, report.errors
    assert parsed is not None
    value = parsed.istat.offences.value("001", "TOT", 2024)
    assert value is not None and value.rate_below_threshold is True
    mapping = parsed.hazard_mapping["Rapina"]
    assert (mapping.match_kind, mapping.break_2016) == ("broader", True)


def test_csv_columns_and_values_are_renamed() -> None:
    assert _migrated_csv(OLD_OSM_CSV).splitlines()[0] == "osm_tag,class"
    data = _migrated_csv(OLD_DATA_CSV).splitlines()
    assert data[0] == "place,item,item_label,year,offences,rate,rate_below_threshold"
    assert data[3].endswith(",,yes")
    assert data[4].endswith(",no")
    hazard = _migrated_csv(OLD_HAZARD_CSV).splitlines()
    assert hazard[0] == "hazard,item,match_kind,non_comparable_series,note"
    assert hazard[1] == "Rapina,TOT,broader,yes,Serie interrotta"
    assert hazard[2] == "Furto,ROB,exact,no,"
    assert hazard[3] == "Vandalismo,,,no,Nessuna voce"


def test_csv_semicolon_bom_and_crlf_are_preserved() -> None:
    old = "﻿" + OLD_HAZARD_CSV.replace(",", ";").replace("\n", "\r\n")
    migrated = _migrated_csv(old)
    assert migrated.startswith("﻿hazard;item;match_kind;")
    assert "\r\n" in migrated and "\n" not in migrated.replace("\r\n", "")
    assert "Rapina;TOT;broader;yes;Serie interrotta" in migrated


def test_gold_worksheet_is_migrated_keeping_the_annotations() -> None:
    kind, data = migrate_bytes(OLD_GOLD_CSV.encode("utf-8"), ".csv")
    assert kind == "csv_gold"
    lines = data.decode("utf-8").splitlines()
    assert lines[0] == (
        "run_id,city,zone,poi,hazard,tag,confidence,source,source_verified,note"
    )
    assert (
        lines[1] == "r1,Roma,Colosseo,Banca,Bank_robbery,ONTOLOGIA,verificato,s,vero,ok"
    )


def test_boundaries_geojson_properties_and_type_values() -> None:
    kind, migrated = _migrate_json(OLD_BOUNDARIES)
    assert kind == "boundaries"
    properties = json.loads(migrated)["features"][0]["properties"]
    assert properties == {
        "code": "001",
        "type": "municipality",
        "name": "Comune di Esempio",
        "short_name": "Esempio",
        "province": "058",
    }


def test_migration_is_idempotent() -> None:
    for obj in (
        OLD_RUN,
        OLD_SNAPSHOT,
        OLD_OUTCOME,
        OLD_OFFENCES,
        OLD_PLACES,
        OLD_BOUNDARIES,
        [POI],
    ):
        _, once = _migrate_json(obj)
        kind, twice = migrate_bytes(once.encode("utf-8"), ".json")
        assert kind is not None
        assert twice.decode("utf-8") == once
    for text in (OLD_OSM_CSV, OLD_DATA_CSV, OLD_HAZARD_CSV, OLD_GOLD_CSV):
        once_csv = _migrated_csv(text)
        assert _migrated_csv(once_csv) == once_csv


def test_unrecognised_files_are_left_alone() -> None:
    assert migrate_bytes(b'{"a": 1}', ".json") == (None, b'{"a": 1}')
    assert migrate_bytes(b"x,y\n1,2\n", ".csv") == (None, b"x,y\n1,2\n")
    assert migrate_bytes(b"not json", ".json") == (None, b"not json")
    assert migrate_bytes(b"\xff\xfe", ".json") == (None, b"\xff\xfe")


def _write_tree(root: Path) -> None:
    (root / "runs").mkdir(parents=True)
    (root / "runs" / "r.json").write_text(_dumps(OLD_RUN), encoding="utf-8")
    (root / "snapshots").mkdir()
    (root / "snapshots" / "s.json").write_text(_dumps(OLD_SNAPSHOT), encoding="utf-8")
    (root / "gold").mkdir()
    (root / "gold" / "rischi_da_annotare.csv").write_text(
        OLD_GOLD_CSV, encoding="utf-8", newline=""
    )
    (root / "istat").mkdir()
    (root / "istat" / "delitti.json").write_text(_dumps(OLD_OFFENCES), encoding="utf-8")
    (root / "istat" / "luoghi.json").write_text(_dumps(OLD_PLACES), encoding="utf-8")
    (root / "notes.txt").write_text("keep me", encoding="utf-8")


def test_output_folder_leaves_the_input_untouched(tmp_path: Path) -> None:
    source, target = tmp_path / "old", tmp_path / "new"
    _write_tree(source)
    before = {p: p.read_bytes() for p in source.rglob("*") if p.is_file()}
    results = migrate_tree(source, target)
    assert {p: p.read_bytes() for p in source.rglob("*") if p.is_file()} == before
    assert sum(1 for r in results if r.kind is not None) == 5
    record = RunRecord.model_validate_json(
        (target / "runs" / "r.json").read_text(encoding="utf-8")
    )
    assert record.city == "Roma"
    assert (target / "gold" / "risks_to_annotate.csv").is_file()
    assert not (target / "gold" / "rischi_da_annotare.csv").exists()
    assert (target / "istat" / "offences.json").is_file()
    assert (target / "istat" / "places.json").is_file()
    assert (target / "notes.txt").read_text(encoding="utf-8") == "keep me"
    assert load_data(target / "istat").places[0].code == "001"


def test_in_place_renames_files_and_second_run_changes_nothing(tmp_path: Path) -> None:
    _write_tree(tmp_path)
    first = migrate_tree(tmp_path)
    assert all(r.changed for r in first if r.kind is not None)
    assert (tmp_path / "istat" / "offences.json").is_file()
    assert not (tmp_path / "istat" / "delitti.json").exists()
    assert (tmp_path / "gold" / "risks_to_annotate.csv").is_file()
    snapshot = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    second = migrate_tree(tmp_path)
    assert not any(r.changed for r in second)
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == snapshot


def test_in_place_write_failure_leaves_the_original_intact(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "roma.json"
    original = _dumps(OLD_OUTCOME).encode("utf-8")
    path.write_bytes(original)

    def boom(src: object, dst: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("scripts.migrate_disk_formats.os.replace", boom)
    with pytest.raises(OSError, match="disk full"):
        migrate_tree(tmp_path)
    assert path.read_bytes() == original
    assert [p.name for p in tmp_path.iterdir()] == ["roma.json"]


def test_dry_run_writes_nothing(tmp_path: Path) -> None:
    source, target = tmp_path / "old", tmp_path / "new"
    _write_tree(source)
    before = {p: p.read_bytes() for p in source.rglob("*") if p.is_file()}
    results = migrate_tree(source, target, dry_run=True)
    assert any(r.changed for r in results)
    assert not target.exists()
    migrate_tree(source, dry_run=True)
    assert {p: p.read_bytes() for p in source.rglob("*") if p.is_file()} == before


def test_cli_requires_a_distinct_output_and_reports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    source = tmp_path / "old"
    _write_tree(source)
    assert main(["--input", str(source), "--output", str(source)]) == 2
    assert main(["--input", str(tmp_path / "missing"), "--in-place"]) == 2
    capsys.readouterr()
    assert main(["--input", str(source), "--output", str(tmp_path / "new")]) == 0
    out = capsys.readouterr().out
    assert "migrated 5 of 5 recognised files" in out
    assert main(["--input", str(source), "--in-place", "--dry-run"]) == 0
    assert "would migrate 5 of 5" in capsys.readouterr().out
