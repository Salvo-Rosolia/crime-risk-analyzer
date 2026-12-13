"""Unknown request fields are rejected with a 422 in the error envelope (#572).

After the English contract rename (#568), a client still sending an old name
(``tipo_poi``, ``domanda``, ``contesto_hash``) must fail fast and name the field
instead of silently getting a 200 with the field dropped. Every validation
failure must answer 422, never a 500 from serialising the echoed input.
"""

from __future__ import annotations

from typing import Any, cast

import httpx
import pytest
from fastapi.testclient import TestClient

from crime_risk_analyzer import area_search, geocoding
from crime_risk_analyzer.analyze_narrative import ZoneNarrativeRequest
from crime_risk_analyzer.main import create_app
from crime_risk_analyzer.orchestrator import AnalyzeRequest, BaselineRequest
from crime_risk_analyzer.poi_narrative import PoiNarrativeRequest
from crime_risk_analyzer.rag import retrieval

_HASH = "a" * 64
_CIRCLE: dict[str, Any] = {"center": {"lat": 41.89, "lon": 12.49}, "radius_m": 2000.0}

_BODIES: dict[str, dict[str, Any]] = {
    "/analyze": _CIRCLE,
    "/analyze/baseline": _CIRCLE,
    "/analyze/narrative": {"city": "Roma", "zone": "Trastevere", "context_hash": _HASH},
    "/analyze/poi": {
        "city": "Roma",
        "zone": "Trastevere",
        "poi_id": "n1",
        "context_hash": _HASH,
    },
}


@pytest.fixture(autouse=True)
def _no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tripwire: validation failures must never reach geocoding or Overpass."""

    def _forbidden(*_a: object, **_k: object) -> None:
        raise AssertionError("network I/O must not run on an invalid body")

    async def _forbidden_async(*_a: object, **_k: object) -> None:
        raise AssertionError("network I/O must not run on an invalid body")

    monkeypatch.setattr(geocoding, "geocode_zone", _forbidden_async)
    monkeypatch.setattr(retrieval, "geocode_zone", _forbidden_async)
    monkeypatch.setattr(retrieval, "fetch_pois", _forbidden_async)
    monkeypatch.setattr(area_search, "reverse_geocode_label", _forbidden)


def _post(path: str, body: dict[str, Any]) -> httpx.Response:
    client = TestClient(create_app(), raise_server_exceptions=False)
    return cast(httpx.Response, client.post(path, json=body))  # pyright: ignore[reportUnknownMemberType]


def _post_raw(path: str, raw: str) -> httpx.Response:
    client = TestClient(create_app(), raise_server_exceptions=False)
    return cast(
        httpx.Response,
        client.post(  # pyright: ignore[reportUnknownMemberType]
            path, content=raw, headers={"content-type": "application/json"}
        ),
    )


@pytest.mark.parametrize("path", sorted(_BODIES))
def test_unknown_field_is_422_envelope_naming_the_field(path: str) -> None:
    resp = _post(path, {**_BODIES[path], "tipo_poi": "Banca"})

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error_code"] == "unknown_field"
    assert "tipo_poi" in detail["message"]


@pytest.mark.parametrize(
    ("path", "old_name"),
    [
        ("/analyze/baseline", "tipo_poi"),
        ("/analyze/narrative", "domanda"),
        ("/analyze/poi", "contesto_hash"),
    ],
)
def test_old_italian_names_are_rejected(path: str, old_name: str) -> None:
    resp = _post(path, {**_BODIES[path], old_name: "x"})

    assert resp.status_code == 422
    assert old_name in resp.json()["detail"]["message"]


def test_all_unknown_fields_are_named() -> None:
    resp = _post("/analyze/baseline", {**_CIRCLE, "tipo_poi": "x", "domanda": "y"})

    message = resp.json()["detail"]["message"]
    assert "tipo_poi" in message
    assert "domanda" in message


def test_other_validation_errors_keep_the_default_list_shape() -> None:
    resp = _post("/analyze/baseline", {"radius_m": "not-a-number"})

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert isinstance(detail, list)
    assert {"type", "loc", "msg"} <= set(cast("dict[str, Any]", detail[0]))
    assert "input" not in detail[0]


def test_nested_center_unknown_field_is_named_with_its_path() -> None:
    body = {"center": {"lat": 41.89, "lng": 12.49}, "radius_m": 2000.0}
    resp = _post("/analyze/baseline", body)

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error_code"] == "unknown_field"
    assert "center.lng" in detail["message"]


def test_mixed_errors_keep_the_other_errors() -> None:
    resp = _post("/analyze/baseline", {**_CIRCLE, "tipo_poi": "x", "poi_type": 5})

    assert resp.status_code == 422
    detail = resp.json()["detail"]
    assert detail["error_code"] == "unknown_field"
    assert "tipo_poi" in detail["message"]
    assert [e["loc"] for e in detail["errors"]] == [["body", "poi_type"]]
    assert "input" not in detail["errors"][0]


def test_many_unknown_fields_are_capped_in_the_message() -> None:
    extra = {f"f{i:02d}": 1 for i in range(13)}
    resp = _post("/analyze/baseline", {**_CIRCLE, **extra})

    message = resp.json()["detail"]["message"]
    assert "f09" in message
    assert "f10" not in message
    assert "(+3 altri)" in message


def test_empty_string_key_is_represented() -> None:
    resp = _post("/analyze/baseline", {**_CIRCLE, "": 1})

    assert resp.status_code == 422
    assert "''" in resp.json()["detail"]["message"]


def test_lone_surrogate_key_is_a_422_not_a_500() -> None:
    raw = (
        r'{"center": {"lat": 41.89, "lon": 12.49}, "radius_m": 2000, '
        r'"bad\ud800key": 1}'
    )
    resp = _post_raw("/analyze/baseline", raw)

    assert resp.status_code == 422


def test_lone_surrogate_value_is_a_422_not_a_500() -> None:
    raw = r'{"city": "Ro\ud800ma", "zone": "Trastevere"}'
    resp = _post_raw("/analyze", raw)

    assert resp.status_code == 422


@pytest.mark.parametrize("radius", ["1e999", "NaN", "-Infinity"])
def test_non_finite_radius_is_a_422_not_a_500(radius: str) -> None:
    raw = '{"center": {"lat": 41.89, "lon": 12.49}, "radius_m": ' + radius + "}"
    resp = _post_raw("/analyze/baseline", raw)

    assert resp.status_code == 422
    assert isinstance(resp.json()["detail"], list)


def test_valid_bodies_still_validate() -> None:
    BaselineRequest.model_validate({**_CIRCLE, "poi_type": "Banca"})
    AnalyzeRequest.model_validate({"city": "Roma", "zone": "Trastevere"})
    narrative = {**_BODIES["/analyze/narrative"], "question": "q"}
    ZoneNarrativeRequest.model_validate(narrative)
    PoiNarrativeRequest.model_validate(_BODIES["/analyze/poi"])
