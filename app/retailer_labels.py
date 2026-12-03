"""Public display labels for Cinderhaven's retailers.

The data keeps the real names and every query runs on them. Anything sent to
the browser uses the label instead, so a real retailer name never sits beside
a dollar figure. Source: reference/retailer_display_labels.json, vendored from
cinderhaven-data-platform (the same labels Void Finder uses).

Names not in the map pass through unchanged.
"""

import json
from pathlib import Path

_PATH = Path(__file__).resolve().parent.parent / "reference" / "retailer_display_labels.json"


def _load():
    # Fail loudly: a missing map would otherwise show real names in public.
    raw = json.loads(_PATH.read_text(encoding="utf-8"))
    return {entry["name"]: entry["label"] for entry in raw["retailers"].values()}


_BY_NAME = _load()


def label(name):
    """Capitalized public label for a retailer ("Conventional grocer")."""
    text = _BY_NAME.get(name, name)
    return text[:1].upper() + text[1:] if isinstance(text, str) else text


_BY_LABEL = {label(name): name for name in _BY_NAME}


def real_name(text):
    """Dataset name for a label, for queries only. Never send this to the page."""
    return _BY_LABEL.get(text, text)
