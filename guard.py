"""Generated from a reviewed SameScale baseline. Execute only in trusted checkouts."""

import asyncio
import hashlib
import inspect
import json
from copy import deepcopy
from pathlib import Path

BASELINE = '6ce794e6e679ac8de586c14b9dc4314157b4f6a4d9a63c857f75be3291a78951'
DATA = '9175f475e3a0deeaaa33e6a880331383aed700df917fb6bba5a58e3366050d87'


def fingerprint(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":"))


def plain(value):
    if type(value) is dict:
        return all(type(k) is str and plain(v) for k, v in value.items())
    if type(value) is list:
        return all(plain(v) for v in value)
    return type(value) in (str, int, float, bool, type(None))


async def invoke(fn, data):
    result = fn(deepcopy(data))
    if inspect.isawaitable(result):
        result = await result
    if type(result) is not dict or not plain(result):
        raise ValueError()
    fingerprint(result)
    return deepcopy(result)


async def check():
    raw = Path(__file__).with_name("cases.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != DATA:
        raise SystemExit("STOP dataset drift")
    from agent import serve as target
    from agent import facts as observer
    failed = unknown = 0
    cases = [json.loads(line) for line in raw.splitlines()]
    print("baseline", BASELINE, "cases", len(cases))
    for case in cases:
        try:
            output = await invoke(target, case["input"])
            facts = case.get("readback", {})
            lost = []
            for source, expected in [("output", case["expected"]), ("readback", facts)]:
                if not expected:
                    continue
                values = output if source == "output" else await invoke(observer, case["input"])
                for field, wanted in expected.items():
                    if field not in values:
                        if source == "readback":
                            raise ValueError()
                        lost.append(field)
                    elif fingerprint(values[field]) != fingerprint(wanted):
                        lost.append(field)
            print(case["id"], "BLOCK" if lost else "PASS", *lost)
            failed += bool(lost)
        except Exception:
            print(case["id"], "INCOMPLETE")
            unknown += 1
    print("failed", failed, "unknown", unknown)
    return 2 if unknown else int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(asyncio.run(check()))
