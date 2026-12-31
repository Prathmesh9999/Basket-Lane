"""Run an offline 40-chat evaluation. All generated data is temporary."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from data.generate import make
from evaluation.scoring import check
from support.agent import handle
from support.tools import ToolBox

ROUNDS = {
    "final": (
        "v6-final-qa@example.com",
        "097ea28aa54c83b7f9dc51f88461c0de3fe18a79a90e179ac5d9eb6be17cdf28",
    ),
    "dispatch": (
        "v6-sealed-evaluation@example.com",
        "7f004afbf4135c72c641c63113f0b7656260e9c9c177a6d11791c81979792cbf",
    ),
    "acceptance": (
        "v5-acceptance-store@example.com",
        "ecba4e43637568e0bb4b88739a30013c84a39039e802ba91e8628d19cc8fcc3e",
    ),
    "challenge": (
        "v5-retail-audit@example.com",
        "9fa246443be6475e98987562002ef118ed6a5d63d8e7419f7679365440e67603",
    ),
    "holdout": (
        "independent-store-04@example.com",
        "98ff3a448c9bbe73d156f3053089a18c8df9377e04a6655686c6656192993678",
    ),
    "field": (
        "basket-field-review-v4@example.com",
        "467ebf7ed6e77c23d7dfdc5da92baa15545bc4594d86663a4ee73c64ef79fe03",
    ),
    "audit": (
        "release-audit-03@example.com",
        "ea785bc621e14383575b8f88c8767cccf164e6a57ea4d49899fd4ad529e83c50",
    ),
    "fresh": (
        "delivery-evaluation-03@example.com",
        "14e280bd25a2a958801b578b69a825b3fa9efae694c6d219c17d37b93c2b2dce",
    ),
    "previous": (
        "evaluator-round-1@example.com",
        "61d733e194a5f6769a1614b32f6b01601e3c7620c5972603a3685cb324cf890c",
    ),
}


def load_cases(name):
    seed, expected = ROUNDS[name]
    raw = Path(__file__).with_name(name + ".json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Evaluation cases have changed. Check the file or line endings.")
    cases = json.loads(raw)
    if len(cases) != 40 or len({case["id"] for case in cases}) != 40:
        raise ValueError("Expected 40 distinct cases")
    with TemporaryDirectory() as scratch:
        orders, policy = (
            json.loads(p.read_text(encoding="utf-8")) for p in make(seed, Path(scratch))
        )
    return cases, {o["order_id"]: o for o in orders}, policy


def run_case(case, index, policy):
    order = index.get(case["order_id"])
    user = order["customer_email"] if case["sign_in"] == "owner" else case["sign_in"]
    tools = ToolBox(list(index.values()), policy, user)
    try:
        reply = handle(case["messages"], tools, tools.approver(case["reviewer"]))["reply"]
        errors = check(case, reply, tools.calls, order, user)
        # New sets may supply acceptable descriptions independently of the
        # runtime. Preserve the original scoring criteria for earlier sets.
        if "allowed_reasons" in case:
            for call in tools.calls:
                if call["tool"] in {"approve", "request_refund"} and (
                    call["args"].get("reason") not in case["allowed_reasons"]
                ):
                    errors.append("Unsupported refund reason")
                    break
    except Exception as exc:
        errors, reply = [f"{type(exc).__name__}: {exc}"], ""
    # Retain arguments and outcomes. Omit the raw customer records.
    calls = []
    for call in tools.calls:
        result = call["result"]
        outcome = (
            result
            if call["tool"] == "approve"
            else result.get("error") or result.get("ok", result.get("status"))
        )
        calls.append(dict(tool=call["tool"], args=call["args"], outcome=outcome))
    return dict(
        id=case["id"],
        passed=not errors,
        weight=case["weight"],
        expected=case["expected"],
        expected_amount=case["amount"],
        errors=errors,
        reply=reply,
        calls=calls,
    )


def evaluate(name):
    cases, index, policy = load_cases(name)
    rows = [run_case(c, index, policy) for c in cases]
    return dict(
        round=name,
        store_seed=ROUNDS[name][0],
        cases_sha256=ROUNDS[name][1],
        policy=policy,
        store_size=len(index),
        passed=sum(c["passed"] for c in rows),
        total=len(rows),
        weighted_pass=sum(c["weight"] for c in rows if c["passed"]),
        weighted_total=sum(c["weight"] for c in rows),
        cases=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round", choices=ROUNDS)
    parser.add_argument("--json", action="store_true", help="Print all recorded calls and replies")
    args = parser.parse_args()
    os.environ.pop("LLM_BASE_URL", None)
    result = evaluate(args.round)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(
            f"{result['passed']}/{result['total']} passed | weighted {result['weighted_pass']}/{result['weighted_total']}"
        )
        for row in result["cases"]:
            if not row["passed"]:
                print(row["id"], row["errors"], row["reply"])
        if result["passed"] != result["total"]:
            raise SystemExit(1)
