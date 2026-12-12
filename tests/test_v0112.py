"""v0.11.2: the calendar link tells calendar apps (Google) Home Assistant's time zone."""
from __future__ import annotations

import datetime as dt

from homeassistant.core import HomeAssistant

from custom_components.good_days.engine import EngineSettings, compute
from custom_components.good_days.ics import build_ics

from .conftest import make_entry, setup_entry

ISRAEL = EngineSettings(31.778, 35.235, 0, "Asia/Jerusalem", False, 40, 0)
NOW = "2026-10-07 07:00:00+00:00"


def test_build_ics_time_zone_header():
    shabbat = [e for e in compute(ISRAEL, dt.date(2026, 10, 5), dt.date(2026, 10, 11)) if e.category == "shabbat"]
    now = dt.datetime(2026, 10, 7, 7, tzinfo=dt.UTC)
    text = build_ics(shabbat, "en", now, time_zone="Asia/Jerusalem")
    header = text.split("BEGIN:VEVENT")[0]
    assert "X-WR-TIMEZONE:Asia/Jerusalem\r\n" in header
    # Event times stay UTC, so the header cannot shift them.
    assert "DTSTART:20261009T143400Z\r\nDTEND:20261010T154900Z" in text
    assert text.replace("X-WR-TIMEZONE:Asia/Jerusalem\r\n", "") == build_ics(shabbat, "en", now)
    assert "X-WR-TIMEZONE" not in build_ics(shabbat, "en", now)


async def test_feed_follows_home_assistant_time_zone(
    hass: HomeAssistant, israel, freezer, hass_ws_client, hass_client_no_auth
) -> None:
    ws = await hass_ws_client(hass)
    freezer.move_to(NOW)
    entry = make_entry(hass)
    await setup_entry(hass, entry)
    client = await hass_client_no_auth()

    await ws.send_json_auto_id({"type": "good_days/ics/set", "enabled": True, "holidays": True})
    path = (await ws.receive_json())["result"]["path"]
    body = await (await client.get(path)).text()
    assert "X-WR-TIMEZONE:Asia/Jerusalem\r\n" in body

    # A time zone change reaches the feed (cache keyed on it).
    await hass.config.async_update(time_zone="Asia/Tashkent")
    body = await (await client.get(path)).text()
    assert "X-WR-TIMEZONE:Asia/Tashkent\r\n" in body
    assert "X-WR-TIMEZONE:Asia/Jerusalem" not in body
