"""A version's fingerprint over its non-text fields (AD-7, NFR-4).

SHA-256 over canonical JSON (sorted keys, no spaces, `Decimal` and dates as strings)
of the manifest without its `fingerprint`, and of every item's fields that aren't
`Text` or `SourceText`, in id order. A text-only correction keeps the fingerprint;
any other change, including an item's `version`, changes it.
"""

import hashlib
import json
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.shared.engine.content_model import text_marker


def canonical(value: Any) -> Any:
    """The value as plain JSON data, with every text field left out."""
    if isinstance(value, BaseModel):
        return {
            name: canonical(getattr(value, name))
            for name, info in type(value).model_fields.items()
            if text_marker(info) is None
        }
    if isinstance(value, dict):
        return {str(key): canonical(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [canonical(item) for item in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, bool | int | str):
        return value
    raise TypeError(f"no canonical form for {type(value).__name__}")


def fingerprint(manifest: BaseModel, items: Sequence[tuple[str, str, BaseModel]]) -> str:
    """`items` are (kind, id, item); they are hashed in (kind, id) order."""
    data = {
        "manifest": {k: v for k, v in canonical(manifest).items() if k != "fingerprint"},
        "items": [
            [kind, id, canonical(item)] for kind, id, item in sorted(items, key=lambda i: i[:2])
        ],
    }
    encoded = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()
