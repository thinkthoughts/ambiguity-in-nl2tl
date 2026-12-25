"""Strict JSON: duplicate object keys and non-finite numbers are errors."""
import json


class StrictJSONError(ValueError):
    pass


def _pairs(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise StrictJSONError(f"duplicate key {k!r}")
        out[k] = v
    return out


def _const(name):
    raise StrictJSONError(f"non-finite number {name}")


def loads(text):
    if isinstance(text, bytes):
        text = text.decode("utf-8", "strict")
    try:
        return json.loads(text, object_pairs_hook=_pairs, parse_constant=_const)
    except StrictJSONError:
        raise
    except ValueError as e:
        raise StrictJSONError(str(e)) from e


def load(path):
    with open(path, "rb") as f:
        return loads(f.read())
