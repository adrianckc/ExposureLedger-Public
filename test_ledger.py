from copy import deepcopy
import json
from unittest import TestCase

from fastapi.testclient import TestClient
from app import app, examples
from test_runtime import HEAD
from engine import analyze


class Ledger(TestCase):
    def setUp(self):
        self.case, self.conflicts, self.local, self.partial = list(examples()["cases"].values())

    def row(self, id):
        return next(e for e in analyze(self.case)["ledger"] if e["id"] == id)

    def test_intervals_include_start_exclude_end(self):
        r = analyze(self.case)
        self.assertEqual(r["active"], 10)
        self.assertEqual(r["matched"], 7)
        self.assertEqual(
            r["counts"], dict(confirmed=2, potential=2, blocked=2, local=1, unknown=2, outside=3)
        )
        self.assertEqual(self.row("M02")["routes"][0]["revision"], "V1")
        self.assertEqual(self.row("M06")["routes"][0]["revision"], "V3")
        self.assertFalse(self.row("M12")["active"])
        self.assertEqual(sum(r["counts"].values()), 12)

    def test_rule_does_not_imply_delivery(self):
        self.case["traces"] = []
        self.assertEqual(analyze(self.case)["metrics"]["Confirmed"], 0)
        self.assertEqual(self.row("M02")["outcome"], "potential")
        self.assertEqual(self.row("M07")["outcome"], "unknown")
        self.assertEqual(self.row("M11")["routes"][0]["reason"], "condition_missing")

    def test_conflict_is_not_proof(self):
        r = analyze(self.conflicts)
        self.assertEqual(r["duplicates"], 2)
        self.assertEqual(r["metrics"]["Confirmed"], 1)
        self.assertEqual(r["ledger"][1]["outcome"], "unknown")
        self.assertEqual(r["unmatched"], ["T07"])
        self.assertEqual(len(r["ledger"]), 12)

    def test_action_recipient_revision_and_time_are_required(self):
        for update in [
            dict(destination="else@outside.invalid"),
            dict(action="redirect"),
            dict(rule="R9"),
            dict(revision="V3"),
            dict(time="2026-12-01T09:41:59Z"),
            dict(time="2026-12-01T10:12:00Z"),
        ]:
            copy = deepcopy(self.case)
            copy["traces"][0].update(update)
            with self.subTest(change=update):
                r = analyze(copy)
                self.assertIn("T01", r["unmatched"])
                self.assertEqual(r["ledger"][1]["outcome"], "unknown")

    def test_explicit_trace_beats_coverage_gap(self):
        r = analyze(self.partial)
        self.assertEqual(r["metrics"], {"Confirmed": 2, "Blocked": 0, "Potential": 0, "Unknown": 10})
        self.partial["history_complete"] = True
        self.assertEqual(analyze(self.partial)["metrics"]["Blocked"], 2)

    def test_internal_forward_and_delete(self):
        out = analyze(self.local)
        self.assertEqual(out["matched"], 0)
        self.assertEqual(
            [x["id"] for x in out["ledger"] if x["outcome"] == "local"],
            ["M05", "M06", "M07", "M08", "M09", "M10", "M11", "M12"],
        )
        self.assertEqual(out["counts"]["outside"], 4)
        self.assertEqual(out["counts"]["unknown"], 0)
        self.assertEqual(out["ledger"][10]["routes"][0]["reason"], "condition_missing")
        self.assertFalse(any(x["external"] for x in out["windows"]))

    def test_uncertain_move_does_not_override_external_block(self):
        self.case["changes"][1]["recipient"] = "finance@blue.example"
        self.case["messages"][9].pop("recipient")
        row = self.row("M10")
        self.assertEqual(row["outcome"], "blocked")
        self.assertEqual({x["outcome"] for x in row["routes"]}, {"blocked", "unknown"})

    def test_domain_suffix_is_not_internal(self):
        self.case["changes"][0]["destination"] = "security@otherblue.example"
        self.assertTrue(analyze(self.case)["windows"][0]["external"])

    def test_mixed_routes_count_once(self):
        r = self.row("M10")
        self.assertEqual({x["outcome"] for x in r["routes"]}, {"blocked", "local"})
        self.assertEqual(r["outcome"], "blocked")
        self.case["changes"].append(dict(self.case["changes"][0], rule="R3", id="V6"))
        self.assertEqual(self.row("M10")["outcome"], "potential")
        self.assertEqual(self.row("M02")["outcome"], "confirmed")
        self.assertEqual(sum(analyze(self.case)["counts"].values()), 12)

    def test_false_condition_dominates_missing(self):
        self.case["messages"][10]["sender"] = "user@unrelated.invalid"
        self.assertEqual(self.row("M11")["outcome"], "outside")
        self.case["changes"][2]["recipient"] = "finance@blue.example"
        self.case["messages"][5].pop("recipient")
        self.assertEqual(self.row("M06")["outcome"], "unknown")

    def test_adjacent_coverage_and_small_hole(self):
        self.case["trace_coverage"] = [
            {"start": "2026-12-01T12:15:00Z", "end": "2026-12-01T12:30:00Z"},
            {"start": "2026-12-01T12:30:00Z", "end": "2026-12-01T12:45:00Z"},
        ]
        self.assertEqual(self.row("M07")["outcome"], "potential")
        self.case["trace_coverage"][1]["start"] = "2026-12-01T12:30:00.001Z"
        self.assertEqual(self.row("M07")["outcome"], "unknown")

    def test_invalid_exports_rejected(self):
        for mutate in [
            lambda c: c["changes"].pop(0),
            lambda c: c["messages"][2].update(mailbox="user@blue.example"),
            lambda c: c["traces"].append(dict(c["traces"][0], result="blocked")),
            lambda c: c["changes"][1].update(destination="x@outside.invalid"),
            lambda c: c["changes"][2].update(op="enable"),
            lambda c: c["changes"][2].update(time=c["changes"][0]["time"]),
            lambda c: c["messages"][0].update(time="2026-12-01T09:01:00"),
            lambda c: c.update(delay_minutes=0),
            lambda c: c.update(history_complete="true"),
        ]:
            obj = deepcopy(self.case)
            mutate(obj)
            with self.assertRaises(ValueError):
                analyze(obj)

    def test_evidence_reordering(self):
        a = analyze(self.case)
        for k in ["changes", "messages", "traces", "trace_coverage"]:
            self.case[k].reverse()
        self.assertEqual(analyze(self.case), a)

    def test_change_and_trace_imports(self):
        with TestClient(app) as client:
            for target in ["changes", "traces"]:
                rows = [{**o, "_time": o["time"]} for o in self.case[target]]
                upload = dict(profile="splunk", target=target, data=json.dumps({"results": rows}))
                r = client.post(
                    "/import", headers=HEAD, json={"case": {**self.case, target: []}, "upload": upload}
                ).raise_for_status()
                self.assertEqual(r.json()["review"]["counts"], analyze(self.case)["counts"])

    def test_masked_report(self):
        with TestClient(app) as client:
            r = client.post(
                "/reports/html", headers=HEAD, json={"case": self.case, "options": {}}
            ).raise_for_status()
        for secret in ["finance@", "outside.invalid", "vendor.example", "Invoice 305", "付款通知", "T03"]:
            self.assertNotIn(secret, r.text)
