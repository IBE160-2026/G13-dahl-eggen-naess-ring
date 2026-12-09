"""Safe YAML reading for content files (AD-6, AD-7).

`yaml.safe_load` with these refusals: a key written twice in one mapping, a float
anywhere, and YAML 1.1's other int forms (leading zero = octal, `1:30` = base 60,
`0x`, `0b`, `1_000`), which would load as a different amount than the one written.
A rate or weight is a quoted string, and an amount is a plain int, so a float is
always a mistake; each one is reported with its path in the file.
"""

import re
from pathlib import Path
from typing import Any

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, ScalarNode

_PLAIN_INT = re.compile(r"^[-+]?(0|[1-9][0-9]*)$")


# libyaml's C parser when PyYAML has it (much faster on a whole library), else Python's;
# the constructor below, where every refusal lives, is the same in both.
_SafeLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)


class _ContentLoader(_SafeLoader):  # type: ignore[valid-type,misc]
    """SafeLoader that refuses duplicate keys and every int form but plain decimal."""

    def construct_yaml_int(self, node: ScalarNode) -> int:
        value = str(self.construct_scalar(node))  # type: ignore[no-untyped-call]
        if not _PLAIN_INT.match(value):
            raise ConstructorError(
                None,
                None,
                f"{value!r} isn't a plain whole number (YAML would read it as "
                f"{super().construct_yaml_int(node)}); write it without a leading zero, "
                "colon or underscore, or quote it",
                node.start_mark,
            )
        return int(value)

    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)  # type: ignore[no-untyped-call]
            if key in seen:
                raise ConstructorError(
                    None, None, f"the key {key!r} is written twice", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


_ContentLoader.add_constructor(
    "tag:yaml.org,2002:int",
    _ContentLoader.construct_yaml_int,  # type: ignore[arg-type]
)


def _floats(data: Any, path: str) -> list[str]:
    if isinstance(data, float):
        return [
            f"{path or '(top)'}: {data!r} is a float; write an amount as a whole number "
            'and a rate as a quoted string, such as "0.40"'
        ]
    if isinstance(data, dict):
        return [e for k, v in data.items() for e in _floats(v, f"{path}.{k}" if path else str(k))]
    if isinstance(data, list):
        return [e for i, v in enumerate(data) for e in _floats(v, f"{path}[{i}]")]
    return []


def load_yaml(path: Path) -> tuple[Any, list[str]]:
    """The file's data and no errors, or None and every error found."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return None, [f"can't be read: {exc}"]
    try:
        data = yaml.load(text, Loader=_ContentLoader)  # a SafeLoader subclass
        errors = _floats(data, "")
    except yaml.YAMLError as exc:
        return None, [" ".join(str(exc).split())]
    except TypeError as exc:
        # A complex key such as `? [a, b]` can't be a mapping key.
        return None, [f"a key isn't a plain value: {exc}"]
    except RecursionError:
        return None, ["an alias refers to itself (recursive anchor)"]
    return (None, errors) if errors else (data, [])
