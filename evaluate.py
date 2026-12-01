"""Smoke evaluation against a running local demo API."""
import argparse
import json
import time
from urllib.request import Request, urlopen


SCENARIOS = (
    ("CASE-101", "Harbor Cafe billed me twice. Why?", "pending_authorization", ["DEMO-HOLD-01"]),
    ("CASE-101", "Why do I see the same purchase and a temporary hold?", "pending_authorization", ["DEMO-HOLD-01"]),
    ("CASE-102", "Both charges cleared for the same coffee shop purchase.", "human_review", ["DEMO-DISPUTE-02"]),
    ("CASE-102", "There are two finalized debits for one purchase.", "human_review", ["DEMO-DISPUTE-02"]),
    ("CASE-999", "What happened to this charge?", "missing_evidence", []),
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()
    failures = 0
    for case_id, question, decision, sources in SCENARIOS:
        started = time.perf_counter()
        try:
            request = Request(
                args.url.rstrip("/") + "/investigations",
                data=json.dumps({"case_id": case_id, "question": question}).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urlopen(request, timeout=55) as response:
                result = json.load(response)
            passed = result["decision"] == decision and result["sources"] == sources
            if sources:
                passed = passed and bool(result.get("model_draft_for_review"))
            observed = {key: result.get(key) for key in ("decision", "sources", "model_draft_for_review")}
        except (OSError, ValueError, KeyError) as exc:
            passed = False
            observed = {"error": str(exc)}
        failures += not passed
        print(json.dumps({"case": case_id, "question": question, "passed": passed,
                          "elapsed_ms": round((time.perf_counter() - started) * 1000), **observed}))
    print(f"{len(SCENARIOS) - failures}/{len(SCENARIOS)} passed")
    return int(failures != 0)


if __name__ == "__main__":
    raise SystemExit(main())
