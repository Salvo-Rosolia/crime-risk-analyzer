"""Bounded zone-context cache (#197), reused by /analyze/poi."""

from __future__ import annotations

from typing import Any, cast

import pytest

from crime_risk_analyzer import zone_context_cache as cache
from crime_risk_analyzer.sources.context import bind_session
from crime_risk_analyzer.zone_context_cache import MAX_ZONES, TTL_SECONDS, ZoneContext


def _ctx(zone: str) -> ZoneContext:
    """Minimal ZoneContext: the cache does not inspect the content."""
    return ZoneContext(
        retrieval=cast(Any, {"citta": "Roma", "zona": zone, "pois": []}),
        grounded=cast(Any, {"zona": zone, "validated_risks": []}),
    )


SID = "session-cache-0000000000"


def setup_function() -> None:
    cache.clear()


def test_without_session_put_is_a_noop_and_get_misses() -> None:
    """#541: no header means no private slot; sharing one would let two clients
    overwrite each other (spurious 409 in phase 2), so nothing is stored."""
    with bind_session(""):
        cache.put("Roma", "Colosseo", _ctx("Colosseo"), now=0.0)
        assert cache.get("Roma", "Colosseo", now=0.0) is None
    with bind_session(SID):
        assert cache.get("Roma", "Colosseo", now=0.0) is None
    assert cache._STORE == {}  # pyright: ignore[reportPrivateUsage]


def test_without_session_get_ignores_a_preexisting_anonymous_slot() -> None:
    """#541: ``get`` must miss on its own, not only because ``put`` stored nothing.

    A slot seeded under the empty session id (as the old shared-slot behaviour
    would have written) must never be served to an anonymous request.
    """
    try:
        with bind_session(""):
            key = cache._key("Roma", "Colosseo")  # pyright: ignore[reportPrivateUsage]
            cache._STORE[key] = (0.0, _ctx("Colosseo"))  # pyright: ignore[reportPrivateUsage]
            assert cache.get("Roma", "Colosseo", now=0.0) is None
    finally:
        # Do not leave the seeded anonymous slot behind for other tests.
        cache.clear()


@pytest.fixture(autouse=True)
def _session():  # pyright: ignore[reportUnusedFunction]
    with bind_session(SID):
        yield


def test_get_returns_what_put_stored() -> None:
    cache.put("Roma", "Colosseo", _ctx("Colosseo"), now=0.0)
    got = cache.get("Roma", "Colosseo", now=1.0)
    assert got is not None
    assert got["grounded"]["zona"] == "Colosseo"


def test_get_is_case_and_whitespace_insensitive() -> None:
    """The client sends the zone back as it received it: the key is not fragile."""
    cache.put("Roma", "Colosseo", _ctx("Colosseo"), now=0.0)
    assert cache.get("  roma ", "COLOSSEO", now=1.0) is not None


def test_get_misses_on_unknown_zone() -> None:
    assert cache.get("Roma", "Trastevere", now=0.0) is None


def test_entry_expires_after_ttl() -> None:
    """OSM is a live source: a stale context would produce a narrative
    anchored to POIs that may no longer exist."""
    cache.put("Roma", "Colosseo", _ctx("Colosseo"), now=0.0)
    assert cache.get("Roma", "Colosseo", now=TTL_SECONDS - 1) is not None
    assert cache.get("Roma", "Colosseo", now=TTL_SECONDS + 1) is None


def test_evicts_oldest_beyond_max_zones() -> None:
    for i in range(MAX_ZONES + 1):
        cache.put("Roma", f"zona-{i}", _ctx(f"zona-{i}"), now=float(i))
    assert cache.get("Roma", "zona-0", now=1.0) is None
    assert cache.get("Roma", f"zona-{MAX_ZONES}", now=1.0) is not None


def test_clear_empties_the_cache() -> None:
    cache.put("Roma", "Colosseo", _ctx("Colosseo"), now=0.0)
    cache.clear()
    assert cache.get("Roma", "Colosseo", now=0.0) is None
