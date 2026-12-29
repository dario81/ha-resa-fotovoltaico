"""Official API of the GME, with the personal credentials of the user.

Its terms allow private use only, and forbid sharing the data: the prices stay in this
Home Assistant. https://www.mercatoelettrico.org/en-us/Home/APIService
"""

from __future__ import annotations

import base64
import binascii
from datetime import UTC, date, datetime, time, timedelta
import io
import json
from typing import Any
import zipfile
from zoneinfo import ZoneInfo

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

URL = "https://api.mercatoelettrico.org/request/api/v1"
ITALY = ZoneInfo("Europe/Rome")
NATIONAL = "PUN"
_TIMEOUT = aiohttp.ClientTimeout(total=60)
_QUARTERS_FROM = date(2025, 10, 1)  # before this day the granularity cannot be chosen
_MAX_SIZE = 50_000_000

type HourPrices = dict[str, dict[int, float]]  # zone -> UTC timestamp -> €/kWh


class GmeError(Exception):
    """The prices could not be read."""


class GmeAuthError(GmeError):
    """The credentials are not valid, or the password expired."""


async def _post(
    hass: HomeAssistant, path: str, body: dict[str, Any], token: str | None = None
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with async_get_clientsession(hass).post(
            f"{URL}/{path}", json=body, headers=headers, timeout=_TIMEOUT
        ) as response:
            if response.status in (401, 403):
                raise GmeAuthError(f"{path}: HTTP {response.status}")
            response.raise_for_status()
            answer = await response.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise GmeError(f"{path}: {type(err).__name__}") from err
    if not isinstance(answer, dict):
        raise GmeError(f"{path}: unexpected answer")
    # The guide does not use the same capital letters everywhere
    return {str(key).lower(): value for key, value in answer.items()}


async def async_login(hass: HomeAssistant, username: str, password: str) -> str:
    """Return the token for the requests."""
    answer = await _post(hass, "Auth", {"Login": username, "Password": password})
    if not answer.get("success") or not answer.get("token"):
        raise GmeAuthError("Auth: refused")
    return answer["token"]


async def async_prices(
    hass: HomeAssistant, token: str, zone: str, first: date, last: date
) -> HourPrices:
    """Return the hourly prices of the day-ahead market, of a zone and the national one."""
    if first < _QUARTERS_FROM <= last:
        raise ValueError("Ask for the days before and after October 2025 separately")
    hourly = {"GranularityType": "PT60"} if first >= _QUARTERS_FROM else {}
    answer = await _post(
        hass,
        "RequestData",
        {
            "Platform": "PublicMarketResults",
            "Segment": "MGP",
            "DataName": "ME_ZonalPrices",
            "IntervalStart": f"{first:%Y%m%d}",
            "IntervalEnd": f"{last:%Y%m%d}",
            "Attributes": hourly,
        },
        token,
    )
    if not (content := answer.get("contentresponse")):
        raise GmeError(f"RequestData: {str(answer.get('resultrequest'))[:200]}")
    return await hass.async_add_executor_job(parse, content, zone)


def parse(content: str, zone: str) -> HourPrices:
    """Read the answer: a zip in base64, with a list of prices in €/MWh."""
    try:
        with zipfile.ZipFile(io.BytesIO(base64.b64decode(content))) as archive:
            info = next(i for i in archive.infolist() if i.filename.endswith(".json"))
            if info.file_size > _MAX_SIZE:
                raise GmeError("RequestData: answer too large")
            rows = json.loads(archive.read(info))
        sums: dict[str, dict[int, list[float]]] = {zone: {}, NATIONAL: {}}
        for row in rows:
            if row["Zone"] not in sums or row.get("Price") is None:
                continue
            day = datetime.strptime(str(row["FlowDate"]), "%Y%m%d").date()
            stamp = hour_start(day, int(row["Hour"]))
            sums[row["Zone"]].setdefault(stamp, []).append(float(row["Price"]) / 1000)
    except (
        binascii.Error,
        zipfile.BadZipFile,
        StopIteration,
        KeyError,
        TypeError,
        ValueError,
    ) as err:
        raise GmeError(f"RequestData: unreadable answer, {type(err).__name__}") from err
    return {
        name: {stamp: sum(prices) / len(prices) for stamp, prices in hours.items()}
        for name, hours in sums.items()
    }


def hour_start(day: date, hour: int) -> int:
    """Return when an hour of the market starts. The hours go from 1 to 23, 24 or 25."""
    midnight = datetime.combine(day, time(), ITALY).astimezone(UTC)
    return int((midnight + timedelta(hours=hour - 1)).timestamp())
