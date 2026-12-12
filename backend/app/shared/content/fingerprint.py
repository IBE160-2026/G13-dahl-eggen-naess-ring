"""A version's fingerprint over its non-text fields (AD-7, AD-13, NFR-4).

SHA-256 over canonical JSON (sorted keys, no spaces, `Decimal` and dates as strings)
of the manifest without its `fingerprint`, and of every item, in id order. A text
field (`Text` or `SourceText`, also inside a list, such as a crisis event's `steps`)
gives only the sorted names of its placeholders (`{name}` and `{name:arg}` are `name`,
Story 10.3, #123): a template that gains or loses a placeholder changes the fingerprint,
while a wording edit keeps it. A text with no placeholder gives nothing, and a text
inside a list gives an empty list, so the list's length still counts. A model field
whose value equals its default is left out (#178), so adding a defaulted field to a
content model, an effect's params or a manifest keeps every frozen fingerprint. Any
other change, including an item's `version`, changes it.
"""

import hashlib
import json
import types
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Union, get_args, get_origin

from pydantic import BaseModel
from pydantic.fields import FieldInfo

from app.shared.content.check import PLACEHOLDER, placeholder_name
from app.shared.engine.content_model import TextMarker, text_marker


def placeholder_names(text: str) -> list[str]:
    """The sorted set of the text's placeholder names: `{month}`, `{month:+3}` → `month`."""
    return sorted({placeholder_name(token) for token in PLACEHOLDER.findall(text)})


def _is_text(annotation: Any) -> bool:
    """`Text`, `SourceText`, or a union holding one (`Text | None`)."""
    if get_origin(annotation) is Annotated:
        if any(isinstance(item, TextMarker) for item in annotation.__metadata__):
            return True
        return _is_text(get_args(annotation)[0])
    if get_origin(annotation) in (Union, types.UnionType):
        return any(_is_text(arg) for arg in get_args(annotation))
    return False


def _container_args(annotation: Any) -> tuple[Any, ...]:
    """The type arguments of a list, tuple or dict annotation, through `Annotated` and an
    optional union (`list[Text] | None`); empty when there are none."""
    if get_origin(annotation) is Annotated:
        return _container_args(get_args(annotation)[0])
    if get_origin(annotation) in (Union, types.UnionType):
        found = [arg for arg in get_args(annotation) if arg is not type(None)]
        return _container_args(found[0]) if len(found) == 1 else ()
    return get_args(annotation)


def _item_annotation(annotation: Any, index: int, length: int) -> Any:
    args = _container_args(annotation)
    if len(args) == 2 and args[1] is Ellipsis:  # tuple[X, ...]
        return args[0]
    if len(args) == 1:  # list[X]
        return args[0]
    if len(args) == length:  # tuple[A, B]
        return args[index]
    return None


def _is_default(info: FieldInfo, value: Any) -> bool:
    """The field has a default and the value equals it (#178)."""
    if info.is_required():
        return False
    default = info.get_default(call_default_factory=True)
    return type(value) is type(default) and value == default


def canonical(value: Any, annotation: Any = None) -> Any:
    """The value as plain JSON data: a text as its placeholder names, a model without its
    defaulted fields and without its texts that have no placeholder. `annotation` is the
    declared type of `value`, so a text inside a list is known as one."""
    if isinstance(value, str) and _is_text(annotation):
        return placeholder_names(value)
    if isinstance(value, BaseModel):
        data: dict[str, Any] = {}
        for name, info in type(value).model_fields.items():
            item = getattr(value, name)
            if _is_default(info, item):
                continue
            if text_marker(info) is not None:
                names = placeholder_names(item) if isinstance(item, str) else []
                if names:
                    data[name] = names
                continue
            data[name] = canonical(item, info.annotation)
        return data
    if isinstance(value, dict):
        args = _container_args(annotation)
        inner = args[1] if len(args) == 2 else None
        return {str(key): canonical(item, inner) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [
            canonical(item, _item_annotation(annotation, index, len(value)))
            for index, item in enumerate(value)
        ]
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
