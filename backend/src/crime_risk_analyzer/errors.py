"""Central mapping domain error -> HTTP (#21).

Domain exceptions are born in their respective modules (cohesion):
``GeocodingError``/``ZoneNotFoundError`` in :mod:`~crime_risk_analyzer.geocoding`,
``OverpassError`` in :mod:`~crime_risk_analyzer.overpass_client`, ``LLMError`` in
:mod:`~crime_risk_analyzer.llm.client`. Here the **error -> HTTP response map**
is registered in a single place, via ``@app.exception_handler`` (orchestrator.md
§"Gestione errori"): no scattered ``try/except`` in the routers.

Map (orchestrator.md):
  * :class:`ZoneNotFoundError`  -> ``422`` (zone not geocodable)
  * :class:`AreaTooLargeError`  -> ``422`` (area above the cap, #497)
  * :class:`GeocodingError`     -> ``503`` (geocoding service unreachable)
  * :class:`OverpassError`      -> ``503`` (Overpass unreachable, or a 200
    response with an interruption remark, after retry: #372; at most ~90 s on
    the interactive path, #509)
  * :class:`PoiNotFoundError`   -> ``404`` (POI outside the current analysis, #197)
  * :class:`ContextMismatchError` -> ``409`` (zone context out of sync, #242)
  * :class:`UnknownPoiTypeError` -> ``422`` (``poi_type`` outside the catalogue, #143)
  * :class:`SourceValidationError` -> ``422`` (invalid source files, #416)
  * :class:`SourcesExpiredError` -> ``410`` (session sources expired, #416)
  * unknown request-body field -> ``422`` ``unknown_field`` (#572); other
    validation errors keep the default list shape, serialisation-safe

No city allowlist (#191): a non-existent Italian city is not rejected upstream,
but fails at geocoding as :class:`ZoneNotFoundError` (422).

**``LLMError`` is deliberately not mapped here.** On Anthropic 429/5xx the spec
does not foresee a uniform HTTP code but a *decision*: outside the demo the
response is returned without narrative. **No automatic failover to Groq** (the
switch stays manual via ``LLM_PROVIDER`` — _project.md §Stack, spec-root §C1).
That logic lives in the functions that call the model — today
:func:`~crime_risk_analyzer.analyze_narrative.run_zone_narrative` and
:func:`~crime_risk_analyzer.poi_narrative.run_poi_narrative` for the routes, plus
the evaluation paths in :mod:`~crime_risk_analyzer.orchestrator` — which catch
the error and answer ``200`` with ``fallback=True``; an ``LLMError`` that escaped
those branches remains a 500.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping
from typing import Any, cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from crime_risk_analyzer.geocoding import (
    AreaTooLargeError,
    GeocodingError,
    ZoneNotFoundError,
)
from crime_risk_analyzer.overpass_client import OverpassError
from crime_risk_analyzer.poi_narrative import ContextMismatchError, PoiNotFoundError
from crime_risk_analyzer.poi_types import UnknownPoiTypeError
from crime_risk_analyzer.sources.report import SourceValidationError
from crime_risk_analyzer.sources.session import SourcesExpiredError

logger = logging.getLogger(__name__)

#: User-facing texts of the Overpass 503 (#509): they say what happens, without
#: technical details (those go to the log). Only a transient failure invites to
#: retry: a 403/400 will not go away by waiting.
OVERPASS_TRANSIENT_MESSAGE = (
    "Il servizio che fornisce i dati della mappa (Overpass/OpenStreetMap) e' "
    "temporaneamente sovraccarico o non raggiungibile. Riprova tra qualche istante."
)
OVERPASS_PERMANENT_MESSAGE = (
    "Il servizio che fornisce i dati della mappa (Overpass/OpenStreetMap) non ha "
    "potuto elaborare la richiesta."
)


async def _handle_zone_not_found(
    _request: Request, exc: ZoneNotFoundError
) -> JSONResponse:
    """``ZoneNotFoundError`` -> ``422`` (zone not geocodable)."""
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "error_code": "zone_not_geocodable",
                "message": str(exc),
            }
        },
    )


async def _handle_area_too_large(
    _request: Request, exc: AreaTooLargeError
) -> JSONResponse:
    """``AreaTooLargeError`` -> ``422`` (city/zone area above the cap, #497)."""
    return JSONResponse(
        status_code=422,
        content={"detail": {"error_code": "area_too_large", "message": str(exc)}},
    )


async def _handle_geocoding_error(
    _request: Request, exc: GeocodingError
) -> JSONResponse:
    """``GeocodingError`` (non-zone) -> ``503`` service unreachable."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": {"error_code": "geocoding_unavailable", "message": str(exc)}
        },
    )


async def _handle_overpass_error(_request: Request, exc: OverpassError) -> JSONResponse:
    """``OverpassError`` -> ``503`` Overpass unreachable after retry.

    Even a 200 response carrying an interruption remark is retried like a
    timeout and, once the attempts are exhausted, ends up here (#372): in
    interactive mode it costs up to 4 attempts across the mirrors, ~2 minutes at
    worst (#509).

    The ``message`` is addressed to the user (the frontend shows it as is): the
    technical reason carried by the exception (status, last endpoint host) goes
    to the log, not to the screen. The invitation to retry shortly is only for
    transient failures (``exc.transient``, #509).
    """
    logger.warning("Overpass unavailable (transient=%s): %s", exc.transient, exc)
    return JSONResponse(
        status_code=503,
        content={
            "detail": {
                "error_code": "overpass_unavailable",
                "message": (
                    OVERPASS_TRANSIENT_MESSAGE
                    if exc.transient
                    else OVERPASS_PERMANENT_MESSAGE
                ),
            }
        },
    )


async def _handle_poi_not_found(
    _request: Request, exc: PoiNotFoundError
) -> JSONResponse:
    """``PoiNotFoundError`` -> ``404`` (POI outside the current analysis, #197).

    It is not a service error but a reference error: the client asked for the
    narrative of a POI that the current zone context does not contain (zone
    re-analysed, POI vanished from OSM). The message says what to do (re-run
    the analysis), so the UI can propose it again to the operator.
    """
    return JSONResponse(
        status_code=404,
        content={"detail": {"error_code": "poi_not_in_context", "message": str(exc)}},
    )


async def _handle_context_mismatch(
    _request: Request, exc: ContextMismatchError
) -> JSONResponse:
    """``ContextMismatchError`` -> ``409`` (context out of sync, #242).

    It is not a non-existent reference (404) but a state conflict: the context
    shown to the user and the one available to the server diverge, and the
    operation becomes possible again by repeating the zone analysis. The message
    says what to do, so the UI can propose it again to the operator.
    """
    return JSONResponse(
        status_code=409,
        content={"detail": {"error_code": "context_mismatch", "message": str(exc)}},
    )


async def _handle_unknown_poi_type(
    _request: Request, exc: UnknownPoiTypeError
) -> JSONResponse:
    """``UnknownPoiTypeError`` -> ``422`` (``poi_type`` outside the catalogue, #143).

    Before, an unrecognised type gave an empty list indistinguishable from "no
    POI of that type in the area". The valid catalogue is ``GET /poi-types``.
    """
    return JSONResponse(
        status_code=422,
        content={
            "detail": {"error_code": "poi_type_unrecognized", "message": str(exc)}
        },
    )


async def _handle_source_validation(
    _request: Request, exc: SourceValidationError
) -> JSONResponse:
    """``SourceValidationError`` -> ``422`` with the full report (#416).

    The report lists ALL the problems (errors and warnings), so whoever uploads
    fixes the files in one go; ``file`` ties each message to its field.
    """
    return JSONResponse(
        status_code=422,
        content={
            "detail": {
                "error_code": "invalid_sources",
                "message": "i file caricati non sono validi: correggi e riprova",
                "errors": [p.model_dump() for p in exc.report.errors],
                "warnings": [p.model_dump() for p in exc.report.warnings],
            }
        },
    )


async def _handle_sources_expired(
    _request: Request, exc: SourcesExpiredError
) -> JSONResponse:
    """``SourcesExpiredError`` -> ``410`` (#416).

    The sources uploaded by the session are gone: instead of silently analysing on
    the default, the user is asked to upload them again or return to the default.
    """
    return JSONResponse(
        status_code=410,
        content={"detail": {"error_code": "expired_sources", "message": str(exc)}},
    )


#: Max unknown-field names echoed in the ``unknown_field`` message (#572).
_MAX_NAMES_ECHOED = 10


def _safe_text(value: object) -> str:
    """``str(value)`` that is always UTF-8 encodable (lone surrogates -> ``?``)."""
    return str(value).encode("utf-8", errors="replace").decode("utf-8")


def _safe_loc(loc: object) -> list[str | int]:
    parts: list[object] = (
        list(cast("Iterable[object]", loc)) if isinstance(loc, (tuple, list)) else []
    )
    return [p if isinstance(p, int) else _safe_text(p) for p in parts]


def _error_entry(err: Mapping[str, Any]) -> dict[str, Any]:
    """Default-shaped entry (``type``, ``loc``, ``msg``) WITHOUT ``input``/``ctx``.

    The raw ``input`` may hold values JSON cannot carry (lone surrogates, NaN,
    inf): echoing it made FastAPI's default handler crash with a 500.
    """
    return {
        "type": _safe_text(err.get("type", "")),
        "loc": _safe_loc(err.get("loc", ())),
        "msg": _safe_text(err.get("msg", "")),
    }


def _unknown_field_message(names: list[str]) -> str:
    shown = ", ".join(repr(n) if n == "" else n for n in names[:_MAX_NAMES_ECHOED])
    extra = len(names) - _MAX_NAMES_ECHOED
    suffix = f" (+{extra} altri)" if extra > 0 else ""
    return f"campi non riconosciuti nella richiesta: {shown}{suffix}"


async def handle_request_validation(
    _request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Body validation errors -> ``422``, always safe to serialise (#572).

    * Unknown body fields (``extra_forbidden``, from ``StrictRequest``) -> the
      error envelope ``{"detail": {"error_code": "unknown_field", "message"}}``
      naming them (first 10, then "(+N altri)"). If OTHER validation errors
      coexist, they are kept in ``detail["errors"]`` in the default shape.
    * No unknown field -> FastAPI's default 422 shape (list ``detail`` of
      ``type``/``loc``/``msg``), built here without the raw ``input``: echoing
      it crashed on lone surrogates and NaN/inf values (500).
    """
    entries = [(err, _error_entry(err)) for err in exc.errors()]
    unknown = [
        ".".join(str(p) for p in e["loc"][1:])
        for err, e in entries
        if err.get("type") == "extra_forbidden"
    ]
    others = [e for err, e in entries if err.get("type") != "extra_forbidden"]
    if not unknown:
        return JSONResponse(status_code=422, content={"detail": others})
    detail: dict[str, Any] = {
        "error_code": "unknown_field",
        "message": _unknown_field_message(unknown),
    }
    if others:
        detail["errors"] = others
    return JSONResponse(status_code=422, content={"detail": detail})


def register_exception_handlers(app: FastAPI) -> None:
    """Registers on ``app`` the central domain error -> HTTP map.

    The most specific handlers are registered first: ``ZoneNotFoundError``
    (subclass of ``GeocodingError``) has a dedicated handler at 422, while the
    base ``GeocodingError`` falls on 503. Starlette resolves the handler by exact
    type, walking up the superclasses: having both registered guarantees that the
    zone goes to 422 and the other geocoding errors to 503.

    ``LLMError`` is deliberately not registered (see the module docstring).
    """
    app.add_exception_handler(AreaTooLargeError, _handle_area_too_large)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(ZoneNotFoundError, _handle_zone_not_found)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(GeocodingError, _handle_geocoding_error)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(OverpassError, _handle_overpass_error)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(PoiNotFoundError, _handle_poi_not_found)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(ContextMismatchError, _handle_context_mismatch)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(UnknownPoiTypeError, _handle_unknown_poi_type)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(SourceValidationError, _handle_source_validation)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(SourcesExpiredError, _handle_sources_expired)  # pyright: ignore[reportArgumentType]
    app.add_exception_handler(RequestValidationError, handle_request_validation)  # pyright: ignore[reportArgumentType]
