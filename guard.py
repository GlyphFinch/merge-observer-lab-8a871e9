# SameScale generated regression • Apache-2.0
"""Single source for SDK and standalone guard. Standard library only."""

import asyncio
import hashlib
import inspect
import json
import re
import secrets
import time
from collections.abc import Callable
from copy import deepcopy
from typing import Any

Data = dict[str, Any]
Agent = Callable[[Data], Any]


def pin(x: object) -> str:
    return hashlib.sha256(
        json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def plain(v: Any) -> bool:
    if type(v) is dict:
        return all(type(k) is str and plain(x) for k, x in v.items())
    if type(v) is list:
        return all(plain(x) for x in v)
    return type(v) in (bool, int, float, str, type(None))


async def invoke(fn: Agent, x: Data) -> tuple[str, Data | None]:
    try:
        value = fn(deepcopy(x))
        if inspect.isawaitable(value):
            value = await value
    except asyncio.CancelledError:
        task = asyncio.current_task()
        if task is not None and task.cancelling():
            raise
        return "error", None
    except (Exception, SystemExit):
        return "error", None
    try:
        if type(value) is dict and plain(value):
            pin(value)
            return "ok", deepcopy(value)
    except (ValueError, OverflowError, RecursionError):
        pass
    return "invalid", None


def new_run() -> str:
    return secrets.token_hex(32)


def bound_input(case: Data, spec: Data, run: str) -> Data:
    x = case["input"]
    return dict(
        x,
        _samescale=dict(
            run=run,
            case_id=case["id"],
            request_id=x["request_id"],
            scope=spec["scope"],
            revision=spec["revision"],
        ),
    )


def closure(proof: Data, context: Data) -> str:
    if any(proof.get(k) != v for k, v in context.items()):
        return "mismatch"
    if proof.get("status") == "revoked":
        return "revoked"
    if proof.get("status") != "settled":
        return "pending"
    if (
        proof.keys() != context.keys() | {"status", "watermark", "transactions"}
        or type(proof["watermark"]) is not int
        or proof["watermark"] < 0
        or not isinstance(proof["transactions"], str)
        or not re.fullmatch("[a-f0-9]{64}", proof["transactions"])
    ):
        return "invalid"
    return "settled"


async def barrier(wait: Agent, x: Data, spec: Data) -> tuple[str, Data | None]:
    start = time.monotonic_ns()
    limit = spec["timeout_ms"]
    try:
        async with asyncio.timeout(limit / 1000):
            state, proof = await invoke(wait, x)
    except TimeoutError:
        return "timeout", None
    # A callback can swallow cancellation or block the loop past its deadline.
    if time.monotonic_ns() - start >= limit * 1000000:
        return "timeout", None
    if proof is None:
        return state, None
    if spec["mode"] == "bound":
        result = closure(proof, x["_samescale"])
        return result, proof if result == "settled" else None
    if proof.get("status") != "settled":
        return "revoked" if proof.get("status") == "revoked" else "pending", None
    if proof.get("request_id") != x["request_id"] or proof.get("scope") != spec["scope"]:
        return "mismatch", None
    mark = proof.get("watermark")
    if (
        proof.keys() != {"request_id", "scope", "status", "watermark"}
        or type(mark) is not str
        or not mark.strip()
    ):
        return "invalid", None
    return "settled", proof


async def measure(
    case: Data,
    agent: Agent | None,
    observer: Agent | None,
    wait: Agent | None,
    spec: Data,
    recorder: Any = None,
    *,
    run: str,
) -> Data:
    x, fields = case["input"], case.get("readback", {})
    if spec["mode"] == "bound":
        x = bound_input(case, spec, run)
    initial = time.monotonic_ns()
    call, output = await invoke(agent, x) if agent is not None else ("unused", None)
    returned = time.monotonic_ns()
    settlement, proof = "immediate", None
    if spec["mode"] in ("settled", "bound"):
        assert wait is not None
        settlement, proof = await barrier(wait, x, spec)
    waited = (time.monotonic_ns() - returned) // 1000000 if wait is not None else 0
    if settlement == "settled" and waited >= spec["timeout_ms"]:
        settlement, proof = "timeout", None
    if recorder is not None:
        recorder.finish()
    boundary = recorder.ms() if recorder is not None else 0
    read, facts = "unused", None
    if fields:
        assert observer is not None
        read, facts = await invoke(observer, x)
        if facts is not None:
            if not fields.keys() <= facts.keys():
                read = "missing"
            if proof and spec["mode"] == "bound":
                if pin(facts.get("_receipt")) != pin(proof):
                    read = "mismatch"
            elif proof and (
                facts.get("_request_id") != x["request_id"]
                or facts.get("_watermark") != proof["watermark"]
            ):
                read = "mismatch"
    actual = (
        {}
        if output is None
        else {k: pin(output[k]) if k in output else None for k in case["expected"]}
    )
    if facts is not None:
        actual.update({k: pin(facts[k]) for k in fields if k in facts})
    count = facts.get("writes") if facts and "writes" in fields and read != "mismatch" else None
    phases: Data = dict(
        writes="observed" if type(count) is int and count > 0 else "unknown",
        call=call,
        settlement=settlement,
        readback=read,
        trace=("partial" if recorder.partial else "complete")
        if recorder is not None
        else "unchecked",
        wait_ms=waited,
        call_ms=(returned - initial) // 1000000,
        proof=(
            pin(
                [
                    binding(run, case["id"], pin(case["input"]), spec),
                    proof["watermark"],
                    proof["transactions"],
                ]
            )
            if spec["mode"] == "bound"
            else pin(proof)
        )
        if proof
        else None,
    )
    if spec["mode"] == "bound":
        phases["binding"] = binding(run, case["id"], pin(case["input"]), spec)
        phases["seal"] = (
            dict(watermark=proof["watermark"], transactions=proof["transactions"])
            if proof
            else None
        )
    return dict(
        id=case["id"],
        input=pin(case["input"]),
        expected={k: pin(v) for k, v in (case["expected"] | fields).items()},
        independent=sorted(fields),
        actual=actual,
        phases=phases,
        status=outcome(phases),
        answer=pin(output) if output is not None else None,
        observed=pin(facts) if facts is not None else None,
        boundary=boundary,
    )


def outcome(p: Data) -> str:
    if p["call"] != "ok":
        return "error"
    if p["trace"] == "partial":
        return "incomplete"
    if p["settlement"] not in ("settled", "immediate") or p["readback"] not in ("ok", "unused"):
        return "unverified"
    return "returned"


def mismatches(row: Data) -> list[str]:
    # A snapshot may be useful even if the operation failed. Never promote it to a pass.
    return [k for k, v in row["actual"].items() if row["expected"][k] != v]


def checks(row: Data) -> Data:
    if row["status"] == "returned":
        return {k: row["actual"].get(k) == v for k, v in row["expected"].items()}
    # Retain only proven failures. Incomplete evidence cannot certify any success.
    p = row.get("phases")
    lost = set(mismatches(row)) if p else set()
    if p and (p["readback"] == "mismatch" or p["settlement"] not in ("immediate", "settled")):
        lost.difference_update(row["independent"])
    return {k: False if k in lost else None for k in row["expected"]}


def binding(run: str, case_id: str, fingerprint: str, spec: Data) -> str:
    return pin([run, case_id, fingerprint, spec])

CONFIG = {'baseline': '57768ebc66eda81d19e300678a3ee96b197f16a7f5dd4a4202fb6ff2af22250b', 'data': 'a16cd807b8f07ec1a74ae3aa72f31bcf834499c557cfe3dc9177a01f911503dc', 'module': 'agent', 'functions': ['target', 'facts', 'settle'], 'observation': {'mode': 'bound', 'scope': 'labels', 'revision': 'v1', 'timeout_ms': 500}, 'size': 2}

import argparse
import importlib
import sys
from pathlib import Path


async def check(report):
    report.update(phase="dataset", reason="unavailable")
    raw = Path(__file__).with_name("cases.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != CONFIG["data"]:
        report.update(reason="dataset drift")
        return 1
    cases = [json.loads(line) for line in raw.splitlines()]
    if not cases or len(cases) != CONFIG["size"]:
        return 2
    report.update(phase="import", reason="module or dependencies")
    module = importlib.import_module(CONFIG["module"])
    report.update(reason="missing function")
    functions = []
    for name in CONFIG["functions"]:
        fn = getattr(module, name) if name else None
        if name and not callable(fn):
            return 2
        functions.append(fn)
    report.update(phase="execute", reason="interrupted")
    failed = unknown = 0
    print("baseline", CONFIG["baseline"], "cases", len(cases))
    print("observation", CONFIG["observation"]["mode"], "trace unchecked")
    for case in cases:
        row = await measure(case, *functions, CONFIG["observation"], run=report["run"])
        lost = mismatches(row)
        incomplete = row["status"] != "returned"
        verdict = "INCOMPLETE" if incomplete else "BLOCK" if lost else "PASS"
        report["rows"].append(dict(**row, verdict=verdict, differences=lost, checks=checks(row)))
        print(case["id"], verdict, *lost)
        failed += bool(lost) and not incomplete
        unknown += incomplete
    print("failed", failed, "unknown", unknown)
    report.update(phase="complete", reason="unverified" if unknown else
                  "mismatch" if failed else "ok",
                  status="INCOMPLETE" if unknown else "BLOCK" if failed else "PASS")
    return 2 if unknown else int(failed > 0)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--result", type=Path)
    parser.add_argument("--execution",default=None)
    args = parser.parse_args()
    report = dict(format="samescale.guard/1", config=CONFIG, run=new_run(),
                  execution=args.execution, rows=[], status="STOP",
                  phase="environment", reason="requires Python 3.11+")
    report["guard"]=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    code = 2
    handle = args.result.open("x", encoding="utf-8") if args.result else None
    try:
        if sys.version_info >= (3, 11):
            code = asyncio.run(check(report))
    except (Exception, SystemExit):
        pass
    if report["status"] == "STOP":
        print("STOP", report["phase"], report["reason"])
    report["exit"] = code
    print(json.dumps(report, ensure_ascii=True), file=handle)
    if handle:
        handle.close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
