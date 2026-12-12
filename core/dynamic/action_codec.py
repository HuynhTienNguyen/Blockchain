"""Portable, lossless encoding for generated fuzzer actions.

Contract addresses are replaced by World names. Tuple and bytes tags preserve
the value specs used by Ctx, including state-derived views and callback calls.
"""
from __future__ import annotations

import hashlib
import json

from core.dynamic.fuzzer import Fn, View, fuzz_surface

SCHEMA_VERSION = 1


def _names(world):
    return dict(world.names)


def encode_actions(actions, world):
    names = _names(world)

    def enc(value):
        if isinstance(value, Fn):
            return {"$fn": {"contract": names[value.addr], "signature": value.sig}}
        if isinstance(value, bytes):
            return {"$bytes": value.hex()}
        if isinstance(value, tuple):
            # A view spec contains a deployed address at index 1.
            if value and value[0] == "view":
                return {"$view": [names[value[1]], enc(value[2]), enc(value[3])]}
            return {"$tuple": [enc(item) for item in value]}
        if isinstance(value, list):
            return [enc(item) for item in value]
        if isinstance(value, dict):
            return {key: enc(item) for key, item in value.items()}
        if isinstance(value, int) and not isinstance(value, bool):
            return {"$int": str(value)}
        if value is None or isinstance(value, (str, bool)):
            return value
        raise TypeError(f"unsupported action value: {type(value).__name__}")

    return [enc(action) for action in actions]


def decode_actions(encoded, world):
    if not isinstance(encoded, list):
        raise ValueError("actions must be a list")
    addresses = {name: addr for addr, name in _names(world).items()}
    functions = {
        (fn.to, fn.sig): fn
        for fn in fuzz_surface(
            world,
            include_tokens=world.enable_composed_actions,
            include_composed=world.enable_composed_actions,
        )[0]
    }

    def dec(value):
        if isinstance(value, list):
            return [dec(item) for item in value]
        if isinstance(value, dict):
            if "$fn" in value:
                ref = value["$fn"]
                return functions[(ref["contract"], ref["signature"])]
            if "$bytes" in value:
                return bytes.fromhex(value["$bytes"])
            if "$int" in value:
                return int(value["$int"])
            if "$tuple" in value:
                return tuple(dec(item) for item in value["$tuple"])
            if "$view" in value:
                name, selector, who = value["$view"]
                return ("view", addresses[name], dec(selector), dec(who))
            return {key: dec(item) for key, item in value.items()}
        return value

    return [dec(action) for action in encoded]


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(value):
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
