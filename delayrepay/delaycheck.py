"""Verify whether a train was actually delayed, from real running data.

A Delay Repay claim must state the real delay to the *arrival* at your
destination. Rather than trust a hand-typed number, this module looks the
service up in historical train-running data and reports the delay (or that the
train was cancelled).

Provider model
--------------
``DelayProvider`` is the interface. The bundled :class:`RealtimeTrainsProvider`
uses the free Realtime Trains API (https://api.rtt.io) — set ``RTT_USERNAME``
and ``RTT_PASSWORD`` in the environment (register at
https://api.rtt.io/). Without credentials the app degrades gracefully: it
reports the delay as *unverified* and falls back to a manually-entered figure.

The network call is isolated behind an injectable ``fetch_json`` callable so
the parsing logic is unit-tested offline against recorded API responses.
"""

from __future__ import annotations

import base64
import json
import os
import urllib.request
from dataclasses import asdict, dataclass
from datetime import date
from typing import Callable, List, Optional

RTT_BASE = "https://api.rtt.io/api/v1/json"


@dataclass
class DelayResult:
    checked: bool  # did we manage to look it up?
    delay_minutes: Optional[int]  # arrival delay at destination (None if unknown)
    cancelled: bool = False
    scheduled_arrival: Optional[str] = None  # "HH:MM"
    actual_arrival: Optional[str] = None  # "HH:MM"
    service_id: Optional[str] = None
    source: str = "unverified"
    detail: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _minutes_between(booked: str, actual: str) -> int:
    """Delay in minutes between two HHMM strings, handling midnight rollover."""
    b = int(booked[:2]) * 60 + int(booked[2:])
    a = int(actual[:2]) * 60 + int(actual[2:])
    diff = a - b
    if diff < -720:  # actual after midnight, booked before
        diff += 1440
    elif diff > 720:  # booked after midnight, actual before
        diff -= 1440
    return diff


class RealtimeTrainsProvider:
    """Look up a service's arrival delay via the Realtime Trains API."""

    def __init__(
        self,
        username: Optional[str] = None,
        password: Optional[str] = None,
        fetch_json: Optional[Callable[[str], dict]] = None,
    ):
        self.username = username or os.environ.get("RTT_USERNAME")
        self.password = password or os.environ.get("RTT_PASSWORD")
        self._custom_fetch = fetch_json is not None
        self._fetch = fetch_json or self._http_fetch

    @property
    def available(self) -> bool:
        # A custom fetch (tests) counts as available even without credentials.
        return bool(self.username and self.password) or self._custom_fetch

    def _http_fetch(self, url: str) -> dict:
        req = urllib.request.Request(url)
        token = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode())

    def check(
        self,
        origin_crs: str,
        destination_crs: str,
        travel_date: date,
        depart_time: Optional[str],
    ) -> DelayResult:
        if not self.available:
            return DelayResult(
                False, None, source="unverified",
                detail="Realtime Trains credentials not configured "
                       "(set RTT_USERNAME / RTT_PASSWORD).",
            )
        if not depart_time:
            return DelayResult(
                False, None, source="realtimetrains",
                detail="No scheduled departure time on the ticket to match a service.",
            )
        y, m, d = travel_date.year, travel_date.month, travel_date.day
        hhmm = depart_time.replace(":", "")
        try:
            search = self._fetch(
                f"{RTT_BASE}/search/{origin_crs}/{y:04d}/{m:02d}/{d:02d}/{hhmm}"
            )
        except Exception as exc:  # network / auth error
            return DelayResult(False, None, source="realtimetrains",
                               detail=f"Lookup failed: {exc}")

        uid = _match_service(search, destination_crs, hhmm)
        if not uid:
            return DelayResult(
                False, None, source="realtimetrains",
                detail=f"No {origin_crs}→{destination_crs} service found around "
                       f"{depart_time} on {travel_date.isoformat()}.",
            )
        try:
            svc = self._fetch(f"{RTT_BASE}/service/{uid}/{y:04d}/{m:02d}/{d:02d}")
        except Exception as exc:
            return DelayResult(False, None, service_id=uid,
                               source="realtimetrains", detail=f"Lookup failed: {exc}")
        return _arrival_delay(svc, destination_crs, uid)


def _match_service(search: dict, destination_crs: str, hhmm: str) -> Optional[str]:
    """Pick the service departing at hhmm (best-effort by booked departure)."""
    best = None
    for svc in (search or {}).get("services") or []:
        ld = svc.get("locationDetail") or {}
        booked = ld.get("gbttBookedDeparture")
        if booked == hhmm:
            return svc.get("serviceUid")
        if booked and best is None and abs(_minutes_between(booked, hhmm)) <= 3:
            best = svc.get("serviceUid")
    return best


def _arrival_delay(svc: dict, destination_crs: str, uid: str) -> DelayResult:
    for loc in (svc or {}).get("locations") or []:
        if (loc.get("crs") or "").upper() != destination_crs.upper():
            continue
        display = (loc.get("displayAs") or "").upper()
        if "CANCEL" in display:
            return DelayResult(True, None, cancelled=True, service_id=uid,
                               source="realtimetrains",
                               detail="Train was cancelled — full compensation "
                                      "usually applies; confirm on the portal.")
        booked = loc.get("gbttBookedArrival")
        actual = loc.get("realtimeArrival") or loc.get("realtimeArrivalActual")
        if booked and actual:
            delay = max(_minutes_between(booked, actual), 0)
            return DelayResult(
                True, delay, service_id=uid, source="realtimetrains",
                scheduled_arrival=f"{booked[:2]}:{booked[2:]}",
                actual_arrival=f"{actual[:2]}:{actual[2:]}",
                detail=f"Arrived {delay} min late (booked {booked[:2]}:{booked[2:]}, "
                       f"actual {actual[:2]}:{actual[2:]}).",
            )
    return DelayResult(False, None, service_id=uid, source="realtimetrains",
                       detail=f"Service found but no arrival record at {destination_crs}.")


def get_default_provider(
    fetch_json: Optional[Callable[[str], dict]] = None
) -> Optional[RealtimeTrainsProvider]:
    """Return a configured provider, or None if no credentials are present."""
    provider = RealtimeTrainsProvider(fetch_json=fetch_json)
    return provider if provider.available else None


def check_legs(ticket, provider: Optional[RealtimeTrainsProvider] = None) -> List[DelayResult]:
    """Check each leg of a ticket; returns one DelayResult per leg."""
    provider = provider or get_default_provider()
    results: List[DelayResult] = []
    for leg in ticket.legs:
        when = leg.travel_date or ticket.travel_date
        if provider is None:
            results.append(DelayResult(
                False, None, source="unverified",
                detail="No delay-data provider configured; enter the delay manually."))
        elif not when:
            results.append(DelayResult(
                False, None, detail="No travel date to look the service up."))
        else:
            results.append(provider.check(
                leg.origin_crs, leg.destination_crs, when, leg.depart_time))
    return results
