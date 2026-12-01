import unittest

from domain import inspect_case, select_policy


class DisputeTests(unittest.TestCase):
    def test_pending_authorization(self):
        evidence = inspect_case("CASE-101")
        self.assertEqual(evidence["decision"], "pending_authorization")

    def test_two_posted_charges_require_human_review(self):
        evidence = inspect_case("CASE-102")
        self.assertEqual(evidence["decision"], "human_review")
        self.assertEqual(len({row["transaction_id"] for row in evidence["transactions"]}), 2)

    def test_unknown_case_has_no_evidence(self):
        self.assertEqual(inspect_case("CASE-999")["transactions"], [])

    def test_wrong_citation_is_excluded(self):
        evidence = inspect_case("CASE-101")
        unrelated = {"category": "lost_card", "source_id": "DEMO-CARD-03"}
        correct = {"category": "pending_authorization", "source_id": "DEMO-HOLD-01"}
        self.assertIsNone(select_policy(evidence, [unrelated]))
        self.assertEqual(select_policy(evidence, [unrelated, correct]), correct)
