import copy
import itertools
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import server
from audit import compare, digest, load_catalog, normalized, packet, validate, verify
from mass_balance import witness
from workspace import Workspace

CAT = load_catalog()
BY_ID = {c["id"]: c for c in CAT["claims"]}


class AuditTests(unittest.TestCase):
    def test_reference_cases(self):
        expectations = [
            ("LI01", "LI02", "different", "Q01"),
            ("LI02", "LI03", "direct", "P01"),
            ("NO02", "NO03", "direct", "P01"),
            ("LI01", "LI04", "conditional", "A01"),
            ("LI05", "LI06", "different", "S01"),
            ("MI03", "MI04", "unresolved", "D01"),
            ("NO05", "NO01", "conditional", "H01"),
            ("SY01", "NO02", "unresolved", "N01"),
            ("MU02", "SA01", "unresolved", "P01"),
            ("MI01", "MI02", "conditional", "N01"),
            ("NO01", "NO04", "different", "Q01"),
            ("NO01", "NO02", "different", "D01"),
            ("NO06", "NO02", "conditional", "H01"),
            ("MU01", "MU02", "conditional", "S01"),
            ("LI02", "NO02", "conditional", "A01"),
            ("LI01", "NO01", "conditional", "E01"),
            ("MI01", "LI05", "different", "Q01"),
            ("LI05", "MI03", "unresolved", "D01"),
        ]
        for a, b, expected, rule in expectations:
            with self.subTest(a=a, b=b):
                result = compare(BY_ID[a], BY_ID[b])
                self.assertEqual(result["verdict"], expected)
                self.assertIn(
                    rule, [r["code"] for r in result["trace"] if r["state"] != "pass"]
                )

    def test_whole_library_symmetry_and_arithmetic_gate(self):
        for a, b in itertools.combinations(CAT["claims"], 2):
            with self.subTest(pair=(a["id"], b["id"])):
                ab, ba = compare(a, b), compare(b, a)
                self.assertEqual(ab["verdict"], ba["verdict"])
                self.assertEqual(ab["normalized"], ba["normalized"][::-1])
                if ab["verdict"] != "direct":
                    self.assertIsNone(ab["delta"])
                else:
                    self.assertEqual(float(ab["delta"]), -float(ba["delta"]))
                self.assertTrue(verify(packet(CAT, a["id"], b["id"])))

    def test_complement_preserves_spread_and_reverses_strict_bound(self):
        r = compare(BY_ID["LI02"], BY_ID["LI03"])
        self.assertEqual(r["delta"], "0")
        self.assertEqual(r["normalized"][1]["display"], "23 ± 8%")
        r = normalized(BY_ID["MU02"], True)
        self.assertEqual((r["kind"], r["display"]), ("lower_open", ">84.4%"))
        with self.assertRaises(ValueError):
            normalized({**BY_ID["MU02"], "binary": False}, True)

    def test_unreported_fields_fail_closed(self):
        for key in ["stage", "cargo", "assay", "selection", "group"]:
            with self.subTest(key=key):
                a = {**BY_ID["LI02"], key: ""}
                self.assertEqual(compare(a, BY_ID["LI03"])["verdict"], "unresolved")
        self.assertEqual(
            compare({**BY_ID["LI02"], "sample": "Another arm"}, BY_ID["LI03"])[
                "verdict"
            ],
            "unresolved",
        )
        self.assertEqual(
            compare({**BY_ID["LI01"], "metric": "unspecified"}, BY_ID["LI02"])[
                "verdict"
            ],
            "unresolved",
        )

    def test_packets_detect_corruption_and_recompute(self):
        p = packet(CAT, "LI01", "LI02")
        p["result"]["title"] = "Unexpected"
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(p)
        p["sha256"] = digest({k: v for k, v in p.items() if k != "sha256"})
        with self.assertRaisesRegex(ValueError, "replay"):
            verify(p)

    def test_same_record_and_unknown_record(self):
        for a, b in [("LI01", "LI01"), ("bad", "LI01")]:
            with self.assertRaises(ValueError):
                packet(CAT, a, b)

    def test_invalid_extents_and_provenance(self):
        for key, val in [
            ("values", [101]),
            ("values", [float("nan")]),
            ("values", [True]),
            ("paper", "absent"),
            ("locator", ""),
            ("metric", "invented"),
            ("binary", True),
        ]:
            with self.subTest(key=key):
                c = copy.deepcopy(CAT)
                c["claims"][0][key] = val
                with self.assertRaises(ValueError):
                    validate(c)
        c = copy.deepcopy(CAT)
        c["papers"][0]["url"] = "javascript:alert(1)"
        with self.assertRaises(ValueError):
            validate(c)
        c = copy.deepcopy(CAT)
        c["claims"].append(c["claims"][0])
        with self.assertRaises(ValueError):
            validate(c)

    def test_counterexample_conserves_counts_and_rna(self):
        for enclosed, particles in [(0, 10), (4, 10), (900, 100)]:
            for occupied in range(int(bool(enclosed)), min(enclosed, particles) + 1):
                r = witness(1000, enclosed, particles, occupied)
                self.assertEqual(sum(n for _, n in r["histogram"]), particles)
                self.assertEqual(sum(k * n for k, n in r["histogram"]), enclosed)
                self.assertEqual(sum(n for k, n in r["histogram"] if k), occupied)
        with self.assertRaises(ValueError):
            witness(100, 2, 100, 3)


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Workspace(Path(self.temp.name) / "workspace.sqlite")

    def tearDown(self):
        self.temp.cleanup()

    def test_atomic_concurrent_insert(self):
        original = BY_ID["LI01"]
        claim = {**original, "id": "LOCAL1"}

        def add(_):
            try:
                self.db.add(CAT, CAT["papers"][0], claim)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=4) as ex:
            self.assertEqual(sum(ex.map(add, range(4))), 1)
        self.assertEqual(len(self.db.catalog(CAT)["claims"]), len(CAT["claims"]) + 1)
        with self.assertRaises(ValueError):
            self.db.add(
                CAT,
                {**CAT["papers"][0], "title": "another paper"},
                {**claim, "id": "LOCAL2"},
            )

    def test_review_retry_is_idempotent(self):
        p = packet(CAT, "LI01", "LI02")

        def post(_):
            self.db.record(
                p, "R", "different", "Both sources checked.", True, "one-request"
            )

        with ThreadPoolExecutor(max_workers=4) as ex:
            list(ex.map(post, range(4)))
        self.assertEqual(len(self.db.reviews()), 1)
        with self.assertRaises(ValueError):
            self.db.record(
                p, "R", "conditional", "A different assessment.", True, "one-request"
            )

    def test_immutable_review_history(self):
        p = packet(CAT, "LI01", "LI02")
        for rationale in ("First inspection.", "Second inspection."):
            self.db.record(p, "Reviewer", "different", rationale, True)
        rows = self.db.reviews()
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["rationale"], "Second inspection.")
        self.assertTrue(verify(self.db.review_packet(rows[1]["review_id"])))
        reopened = Workspace(self.db.path)
        self.assertEqual(reopened.reviews(), rows)

    def test_local_http_boundary(self):
        with server(CAT, self.db, 0) as http:
            t = threading.Thread(target=http.serve_forever, daemon=True)
            t.start()
            url = f"http://127.0.0.1:{http.server_port}"
            try:
                with urlopen(url + "/api/catalog") as resp:
                    cat = json.load(resp)
                with urlopen(url + "/api/pairs") as resp:
                    pairs = json.load(resp)
                self.assertEqual(
                    len(pairs), len(CAT["claims"]) * (len(CAT["claims"]) - 1) // 2
                )
                with self.assertRaises(HTTPError) as exc:
                    urlopen(
                        Request(
                            url + "/api/catalog", headers={"Host": "unknown.example"}
                        )
                    )
                self.assertEqual(exc.exception.code, 403)
                body = json.dumps(
                    dict(
                        a="LI01",
                        b="LI02",
                        reviewer="test",
                        rationale="Checking both denominators.",
                        decision="different",
                        blinded=True,
                    )
                ).encode()
                headers = {"Content-Type": "application/json"}
                with self.assertRaises(HTTPError) as exc:
                    urlopen(Request(url + "/api/reviews", data=body, headers=headers))
                self.assertEqual(exc.exception.code, 403)
                headers["X-Audit-Token"] = cat["token"]
                with urlopen(
                    Request(url + "/api/reviews", data=body, headers=headers)
                ) as resp:
                    self.assertEqual(resp.status, 201)
            finally:
                http.shutdown()
                t.join()
