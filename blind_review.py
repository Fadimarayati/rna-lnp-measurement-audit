"""Prepare offline, independently randomized reviews and reconcile two completed returns."""

import argparse
import json
import random
import secrets
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from audit import ENGINE, ROOT, TITLES, compare, digest, display, load_catalog

PILOT = ROOT / "validation" / "pilot-01.json"
DEFAULT_RUN = ROOT / ".private" / "pilot-01"
SLOTS = ("A", "B")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def load_pilot():
    lib = load_catalog(PILOT)
    starter = {p["doi"].casefold() for p in load_catalog()["papers"]}
    if any(p["doi"].casefold() in starter for p in lib["papers"]):
        raise ValueError("Pilot overlaps a starter paper.")
    ids = {c["id"] for c in lib["claims"]}
    seen = set()
    for a, b in lib["pairs"]:
        pair = tuple(sorted((a, b)))
        if a == b or a not in ids or b not in ids or pair in seen:
            raise ValueError("Invalid or duplicated validation pair.")
        seen.add(pair)
    return lib


def public_record(c, p):
    return {
        "paper": p["title"],
        "citation": f"{p['author']} ({p['year']})",
        "source": p["url"],
        "locator": c["locator"],
        "sample": c["sample"],
        "claim": c["label"],
        "value": display(c),
        "method": c["assay"],
        "context": c["note"],
    }


def prepare(target):
    lib = load_pilot()
    if target.exists():
        raise ValueError(
            "This run already exists. Reuse its packets to preserve assignments."
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    claims = {c["id"]: c for c in lib["claims"]}
    papers = {p["id"]: p for p in lib["papers"]}
    template = (ROOT / "validation" / "review.html").read_text(encoding="utf-8")
    rng = random.SystemRandom()
    run = secrets.token_hex(12)
    coordinator = {
        "run": run,
        "pilot": lib["version"],
        "catalog_hash": digest(lib),
        "engine": ENGINE,
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "predictions": {},
        "assignments": {},
    }
    for a, b in lib["pairs"]:
        coordinator["predictions"][f"{a}/{b}"] = compare(claims[a], claims[b])[
            "verdict"
        ]
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staging = Path(tmp) / "run"
        staging.mkdir()
        for slot in SLOTS:
            pairs = list(lib["pairs"])
            rng.shuffle(pairs)
            public = {"slot": slot, "run": run, "cases": []}
            mapping = {}
            for a, b in pairs:
                key = secrets.token_hex(6)
                mapping[key] = f"{a}/{b}"
                left, right = (b, a) if rng.getrandbits(1) else (a, b)
                records = [
                    public_record(claims[i], papers[claims[i]["paper"]])
                    for i in (left, right)
                ]
                public["cases"].append({"id": key, "records": records})
            public["packet"] = digest(public)
            coordinator["assignments"][slot] = {
                "packet": public["packet"],
                "keys": mapping,
            }
            payload = json.dumps(public, ensure_ascii=True).replace("<", "\\u003c")
            (staging / f"reviewer-{slot}.html").write_text(
                template.replace("__PACKET_DATA__", payload), encoding="utf-8"
            )
        write(
            staging / "coordinator.json",
            {"body": coordinator, "checksum": digest(coordinator)},
        )
        staging.rename(target)
    return len(lib["pairs"])


def decode(sheet, manifest):
    if (
        not isinstance(sheet, dict)
        or sheet.get("slot") not in SLOTS
        or sheet.get("run") != manifest["run"]
    ):
        raise ValueError("Return does not belong to this run.")
    plan = manifest["assignments"][sheet["slot"]]
    if sheet.get("packet") != plan["packet"] or sheet.get("status") != "final":
        raise ValueError("A final return from the assigned packet is required.")
    answers = sheet.get("answers")
    if not isinstance(answers, dict) or answers.keys() != plan["keys"].keys():
        raise ValueError("The return must cover every assigned case exactly once.")
    result = {}
    for key, row in answers.items():
        if not isinstance(row, dict) or row.get("decision") not in TITLES:
            raise ValueError("Unrecognized review decision.")
        for field in ("rationale", "locator"):
            value = row.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 4000:
                raise ValueError("Each decision needs a rationale and source location.")
        result[plan["keys"][key]] = row
    return result


def reconcile(run_dir, files):
    saved = read(run_dir / "coordinator.json")
    m = saved["body"]
    if digest(m) != saved["checksum"]:
        raise ValueError("Coordinator manifest checksum mismatch.")
    returns = {}
    for path in files:
        sheet = read(path)
        rows = decode(sheet, m)
        if sheet["slot"] in returns:
            raise ValueError("Two different assigned reviewers are required.")
        returns[sheet["slot"]] = rows
    if set(returns) != set(SLOTS):
        raise ValueError("Both complete returns are required.")
    rows = []
    agreed = 0
    votes = {s: Counter() for s in SLOTS}
    for case, engine in m["predictions"].items():
        a, b = (returns[s][case] for s in SLOTS)
        x, y = a["decision"], b["decision"]
        votes["A"][x] += 1
        votes["B"][y] += 1
        agreed += int(x == y)
        rows.append(
            {
                "pair": case,
                "A": a,
                "B": b,
                "engine": engine,
                "consensus": x if x == y else None,
                "needs_adjudication": x != y,
            }
        )
    n = len(rows)
    expected = sum(votes["A"][k] * votes["B"][k] for k in TITLES) / (n * n)
    direct = [r for r in rows if r["engine"] == "direct" and r["consensus"] is not None]
    false_direct = sum(r["consensus"] != "direct" for r in direct)
    return {
        "run": m["run"],
        "catalog_hash": m["catalog_hash"],
        "engine": m["engine"],
        "total": n,
        "agreed": agreed,
        "agreement": agreed / n,
        "cohen_kappa": (agreed / n - expected) / (1 - expected)
        if expected != 1
        else None,
        "unresolved_disagreements": n - agreed,
        "engine_direct_with_consensus": len(direct),
        "false_direct_vs_consensus": false_direct,
        "false_direct_fraction": false_direct / len(direct) if direct else None,
        "engine_direct_with_disagreement": sum(
            r["needs_adjudication"] and r["engine"] == "direct" for r in rows
        ),
        "cases": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmd = parser.add_subparsers(dest="cmd", required=True)
    prep = cmd.add_parser("prepare")
    prep.add_argument("--run", type=Path, default=DEFAULT_RUN)
    score = cmd.add_parser("score")
    score.add_argument("files", type=Path, nargs=2)
    score.add_argument("--run", type=Path, default=DEFAULT_RUN)
    args = parser.parse_args()
    try:
        if args.cmd == "prepare":
            n = prepare(args.run)
            print(f"Prepared two private packets of {n} cases in {args.run}")
        else:
            report = reconcile(args.run, args.files)
            path = args.run / "report.json"
            with path.open("x", encoding="utf-8") as out:
                json.dump(report, out, indent=2, ensure_ascii=False)
            print(f"Paired review report saved to {path}")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, str(exc) + "\n")


if __name__ == "__main__":
    main()
