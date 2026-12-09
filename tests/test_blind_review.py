import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

from audit import digest
from blind_review import decode, load_pilot, prepare, read, reconcile, write


class PilotTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.run = Path(self.temp.name) / "run"
        prepare(self.run)
        self.manifest = read(self.run / "coordinator.json")["body"]

    def packet(self, slot):
        html = (self.run / f"reviewer-{slot}.html").read_text(encoding="utf8")
        return json.loads(re.search(r'id="payload">(.*?)</script>', html, re.S)[1])

    def sheet(self, slot):
        packet = self.packet(slot)
        return {key: packet[key] for key in ("run", "slot", "packet")} | {
            "status": "final",
            "answers": {
                row["id"]: {
                    "decision": "direct",
                    "locator": "Fixture locator",
                    "rationale": "Fixture judgment.",
                }
                for row in packet["cases"]
            },
        }

    def test_study_freeze_and_masking(self):
        self.assertEqual(len(load_pilot()["papers"]), 6)
        self.assertEqual(len(self.manifest["predictions"]), 22)
        with self.assertRaises(ValueError):
            prepare(self.run)
        for slot in ("A", "B"):
            p = self.packet(slot)
            self.assertEqual(
                p["packet"], digest({k: v for k, v in p.items() if k != "packet"})
            )
            keys = self.manifest["assignments"][slot]["keys"]
            self.assertEqual(set(keys.values()), set(self.manifest["predictions"]))
            for case in p["cases"]:
                self.assertEqual(set(case), {"id", "records"})
                for record in case["records"]:
                    self.assertEqual(
                        set(record),
                        {
                            "paper",
                            "citation",
                            "source",
                            "locator",
                            "sample",
                            "claim",
                            "value",
                            "method",
                            "context",
                        },
                    )
            self.assertNotIn("predictions", p)
        self.assertTrue(
            set(self.manifest["assignments"]["A"]["keys"]).isdisjoint(
                self.manifest["assignments"]["B"]["keys"]
            )
        )

    def test_mismatched_and_incomplete_returns(self):
        original = self.sheet("A")
        for change in (
            {"run": "another"},
            {"status": "draft"},
            {"answers": {}},
            {"slot": "B"},
            {"packet": "other"},
        ):
            with self.assertRaises(ValueError):
                decode(original | change, self.manifest)
        invalid = copy.deepcopy(original)
        next(iter(invalid["answers"].values()))["locator"] = ""
        with self.assertRaises(ValueError):
            decode(invalid, self.manifest)

    def test_scoring_uses_canonical_pairs(self):
        paths = []
        for slot in ("A", "B"):
            sheet = self.sheet(slot)
            for key, case in self.manifest["assignments"][slot]["keys"].items():
                if case == "C1/C2" and slot == "A":
                    sheet["answers"][key]["decision"] = "conditional"
                if case == "T3/T5":
                    sheet["answers"][key]["decision"] = "different"
            path = self.run / f"fake-{slot}.json"
            write(path, sheet)
            paths.append(path)
        r = reconcile(self.run, paths[::-1])
        self.assertEqual(r["agreed"], 21)
        self.assertEqual(r["engine_direct_with_disagreement"], 1)
        self.assertEqual(r["false_direct_vs_consensus"], 1)
        self.assertAlmostEqual(r["agreement"], 21 / 22)
        with self.assertRaises(ValueError):
            reconcile(self.run, [paths[0], paths[0]])
