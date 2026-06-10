"""JSON persistence for the watchlist and theses (saved in the app directory)."""

from __future__ import annotations

import json
import os
import uuid

APP_DIR = os.path.dirname(os.path.abspath(__file__))
WATCHLIST_FILE = os.path.join(APP_DIR, "watchlist.json")

THESIS_STATUSES = ["Forming", "Active", "Validating", "Invalidated"]
POSITION_STATUSES = ["Watching", "Long", "Short", "Closed"]

_DEFAULT = {"positions": [], "theses": {}}


def load() -> dict:
    if not os.path.exists(WATCHLIST_FILE):
        return json.loads(json.dumps(_DEFAULT))
    try:
        with open(WATCHLIST_FILE) as f:
            data = json.load(f)
        data.setdefault("positions", [])
        data.setdefault("theses", {})
        return data
    except (json.JSONDecodeError, OSError):
        return json.loads(json.dumps(_DEFAULT))


def save(data: dict) -> None:
    tmp = WATCHLIST_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, WATCHLIST_FILE)


def add_position(data: dict, symbol: str, entry_price: float, shares: float,
                 thesis: str, status: str, notes: str) -> dict:
    data["positions"].append({
        "id": uuid.uuid4().hex[:8],
        "symbol": symbol.upper().strip(),
        "entry_price": entry_price,
        "shares": shares,
        "thesis": thesis.strip(),
        "status": status,
        "notes": notes.strip(),
    })
    thesis = thesis.strip()
    if thesis and thesis not in data["theses"]:
        data["theses"][thesis] = {"status": "Forming", "kill_switches": [], "notes": ""}
    save(data)
    return data


def remove_position(data: dict, position_id: str) -> dict:
    data["positions"] = [p for p in data["positions"] if p["id"] != position_id]
    save(data)
    return data


def update_thesis(data: dict, name: str, status: str, kill_switches: list[str],
                  notes: str) -> dict:
    data["theses"][name] = {
        "status": status,
        "kill_switches": kill_switches,
        "notes": notes,
    }
    save(data)
    return data
