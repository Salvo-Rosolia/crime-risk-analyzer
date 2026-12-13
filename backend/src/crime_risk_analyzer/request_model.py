"""Shared base of the API request bodies (#572)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class StrictRequest(BaseModel):
    """Request body that rejects unknown fields.

    A client still sending a renamed field (e.g. ``tipo_poi`` after #568) would
    otherwise get a 200 with the field silently dropped. With ``extra="forbid"``
    it gets a 422 naming the field, mapped to the error envelope by
    :func:`~crime_risk_analyzer.errors.handle_request_validation`.
    """

    model_config = ConfigDict(extra="forbid")
