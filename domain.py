"""Synthetic ledger and deterministic decisions for the dispute demo."""

CASES = {
    "CASE-101": ("posted", "pending"),
    "CASE-102": ("posted", "posted"),
}
POLICIES = (
    ("DEMO-HOLD-01", "pending_authorization", "A pending debit-card authorization alongside a posted purchase can represent a temporary hold. Explain the status and avoid promising when the hold will clear."),
    ("DEMO-DISPUTE-02", "human_review", "Two posted debit-card charges for the same merchant and amount with distinct transaction IDs may warrant review. Prepare an evidence summary for a human reviewer. Do not issue a refund."),
    ("DEMO-CARD-03", "lost_card", "For a reported lost debit card, direct the member to the credit union's official card assistance channel."),
)


def inspect_case(case_id: str) -> dict:
    """Look up synthetic evidence and classify it without a model."""
    statuses = CASES.get(case_id)
    if statuses is None:
        return {"case_id": case_id, "decision": "missing_evidence", "transactions": []}
    decision = "pending_authorization" if "pending" in statuses else "human_review"
    transactions = [
        {"transaction_id": f"{case_id}-TX-{i}", "merchant": "Harbor Cafe",
         "amount_cents": 8450, "status": status}
        for i, status in enumerate(statuses, 1)
    ]
    return {"case_id": case_id, "decision": decision, "transactions": transactions}


def select_policy(evidence: dict, hits: list[dict]) -> dict | None:
    """Only cite a retrieved policy that applies to the ledger decision."""
    return next((hit for hit in hits if hit["category"] == evidence["decision"]), None)
