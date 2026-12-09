"""Deterministic, descriptive comparison of published RNA–LNP measurements."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ENGINE = "1.0.0"
STATISTICS = ("estimate", "mean", "mode", "across-sample bound")
ARITY = {
    "point": 1,
    "approx": 1,
    "upper_open": 1,
    "lower_open": 1,
    "model_range": 2,
    "unextracted": 0,
}


@dataclass(frozen=True)
class Metric:
    family: str
    label: str
    numerator: str
    denominator: str
    unit: str


METRICS = {
    "unspecified": Metric(
        "unknown",
        "Unresolved loading definition",
        "Numerator not established",
        "Denominator not established",
        "%",
    ),
    "rna_fraction": Metric(
        "rna",
        "Encapsulation efficiency",
        "Encapsulated RNA amount",
        "Total measured RNA amount",
        "%",
    ),
    "positive": Metric(
        "particles",
        "Particle occupancy",
        "Detected RNA-positive particles",
        "All detected particles",
        "%",
    ),
    "negative": Metric(
        "particles",
        "Particle occupancy",
        "Detected RNA-negative particles",
        "All detected particles",
        "%",
    ),
    "loaded_copies": Metric(
        "copies",
        "Conditional payload",
        "RNA copies",
        "RNA-positive particles",
        "copies/LNP",
    ),
    "model_copies": Metric(
        "copies",
        "Inferred payload",
        "Model-inferred RNA copies",
        "Model-isolated packaged particles",
        "copies/LNP",
    ),
    "image_copies": Metric(
        "copies",
        "Inferred payload",
        "Image-inferred RNA copies",
        "Image-selected particles",
        "copies/LNP",
    ),
    "mass_peak": Metric(
        "mass",
        "Particle mass",
        "Mass of an individual particle ion",
        "One detected particle ion",
        "MDa",
    ),
    "integrity": Metric(
        "integrity",
        "RNA integrity",
        "Signal assigned to intact RNA",
        "Total assayed RNA signal",
        "%",
    ),
}
TITLES = {
    "different": "Different quantities",
    "direct": "Directly comparable",
    "conditional": "Conditional comparison",
    "unresolved": "Insufficient evidence",
}
DESCRIPTIONS = {
    "different": "These records describe different quantities. A numerical difference would answer the wrong question.",
    "direct": "The recorded definitions support a descriptive comparison on the same scale.",
    "conditional": "The measurements target a related quantity. Interpret the numbers together only under the assumptions below.",
    "unresolved": "The available extraction cannot establish a common numerical basis for these claims.",
}
LEVEL = {"pass": 0, "note": 0, "conditional": 1, "unresolved": 2, "different": 3}


def digest(obj):
    data = json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(data.encode()).hexdigest()


def check_text(record, fields, allow_empty=()):
    for key in fields:
        val = record.get(key)
        if (
            not isinstance(val, str)
            or len(val) > 3000
            or (key not in allow_empty and not val.strip())
        ):
            raise ValueError(f"Invalid text field: {key}")


def validate(catalog):
    if not isinstance(catalog, dict):
        raise ValueError("Expected a catalog object.")
    check_text(catalog, ["version"])
    for field in ("papers", "claims"):
        items = catalog.get(field)
        if not isinstance(items, list) or not items or len(items) > 10000:
            raise ValueError(f"Expected a nonempty, bounded list of {field}.")
        if any(
            not isinstance(x, dict)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}", str(x.get("id", "")))
            or not isinstance(x.get("id"), str)
            for x in items
        ):
            raise ValueError(f"Invalid {field} identifier.")
        if len({x["id"] for x in items}) != len(items):
            raise ValueError(f"Duplicate identifier in {field}.")
    paper_ids = {p["id"] for p in catalog["papers"]}
    for p in catalog["papers"]:
        check_text(p, ["author", "title", "journal", "doi", "url"], ["doi"])
        if urlsplit(p["url"]).scheme != "https" or not urlsplit(p["url"]).hostname:
            raise ValueError("A source must link to an HTTPS publication.")
        if type(p.get("year")) is not int or not 1900 <= p["year"] <= 2100:
            raise ValueError("Invalid publication year.")
    for c in catalog["claims"]:
        check_text(
            c,
            [
                "paper",
                "label",
                "metric",
                "stat",
                "kind",
                "locator",
                "note",
                "sample",
                "stage",
                "assay",
                "selection",
                "group",
                "cargo",
                "spread_type",
            ],
            ["stage", "assay", "selection", "group", "cargo", "spread_type"],
        )
        if (
            c["paper"] not in paper_ids
            or c["metric"] not in METRICS
            or c["stat"] not in STATISTICS
        ):
            raise ValueError(f"Unknown source, metric or statistic in {c['id']}.")
        vals = c.get("values")
        if not isinstance(vals, list) or len(vals) != ARITY.get(c["kind"], -1):
            raise ValueError(f"Invalid numerical representation in {c['id']}.")
        if any(
            type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in vals
        ):
            raise ValueError("Values must be finite nonnegative numbers.")
        if vals != sorted(vals) or (
            METRICS[c["metric"]].unit == "%" and any(x > 100 for x in vals)
        ):
            raise ValueError("Unordered endpoints or out-of-range percentage.")
        spread = c.get("spread")
        if spread is not None and (
            type(spread) not in (float, int)
            or not math.isfinite(spread)
            or spread < 0
            or not c["spread_type"]
        ):
            raise ValueError(
                "A spread requires a finite nonnegative value and description."
            )
        if type(c.get("binary")) is not bool or (
            c["binary"] and METRICS[c["metric"]].family != "particles"
        ):
            raise ValueError(
                "Binary partition applies only to particle classifications."
            )
    return catalog


def load_catalog(path=None):
    return validate(
        json.loads(
            Path(path or ROOT / "data" / "evidence.json").read_text(
                encoding="utf-8-sig"
            )
        )
    )


def num(x):
    return format(Decimal(str(x)).normalize(), "f")


def display(c):
    unit = METRICS[c["metric"]].unit
    if c["kind"] == "unextracted":
        return "Figure only"
    s = "–".join(num(x) for x in c["values"])
    s = {"approx": "≈", "upper_open": "<", "lower_open": ">"}.get(c["kind"], "") + s
    if c["spread"] is not None:
        s += " ± " + num(c["spread"])
    return s + ("" if unit == "%" else " ") + unit


def normalized(c, complement):
    """Complement a verified binary partition. Strict bounds reverse direction."""
    if not complement:
        return dict(kind=c["kind"], values=c["values"], display=display(c))
    if not c["binary"] or c["metric"] != "negative":
        raise ValueError("Complement needs a verified negative binary fraction.")
    values = [float(100 - Decimal(str(v))) for v in reversed(c["values"])]
    kind = {"lower_open": "upper_open", "upper_open": "lower_open"}.get(
        c["kind"], c["kind"]
    )
    return dict(
        kind=kind, values=values, display=display({**c, "values": values, "kind": kind})
    )


def compare(a, b):
    if a["id"] == b["id"]:
        raise ValueError("Choose two different records.")
    m, n = (METRICS[c["metric"]] for c in (a, b))
    trace = []

    def rule(code, dimension, state, reason):
        trace.append(dict(code=code, dimension=dimension, state=state, reason=reason))

    family_match = m.family == n.family
    if "unknown" in {m.family, n.family}:
        rule(
            "Q01",
            "Quantity",
            "unresolved",
            "The source annotation does not establish what the reported percentage measures.",
        )
        rule(
            "D01",
            "Denominator",
            "unresolved",
            "Identify the reference population or RNA pool before comparing.",
        )
    else:
        rule(
            "Q01",
            "Quantity",
            "pass" if family_match else "different",
            "Both measurements address " + m.label.lower() + "."
            if family_match
            else f"{m.label} and {n.label.lower()} measure different properties.",
        )
        denom_match = m.denominator == n.denominator
        denom_state = (
            "pass" if denom_match else ("unresolved" if family_match else "different")
        )
        rule(
            "D01",
            "Denominator",
            denom_state,
            "Both use " + m.denominator.lower() + "."
            if denom_match
            else f"{m.denominator} versus {n.denominator.lower()}. A shared numerical basis has not been established.",
        )
    opposite = {a["metric"], b["metric"]} == {"positive", "negative"}
    transform = opposite and all(c["binary"] for c in (a, b))
    if opposite:
        rule(
            "P01",
            "Polarity",
            "note" if transform else "unresolved",
            "Both gates have two exhaustive classes. Convert the negative fraction to positive using 100% minus the reported value."
            if transform
            else "At least one record lacks an exhaustive binary gate. An unclassified population could break the complement.",
        )
    if a["stat"] != b["stat"]:
        state = (
            "different" if {a["stat"], b["stat"]} == {"mean", "mode"} else "conditional"
        )
        rule(
            "S01",
            "Summary statistic",
            state,
            f"{a['stat'].capitalize()} versus {b['stat']}. Preserve each statistic when interpreting the pair.",
        )
    else:
        rule(
            "S01", "Summary statistic", "pass", "Both report the same type of summary."
        )
    if "unextracted" in {a["kind"], b["kind"]}:
        rule(
            "N01",
            "Numerical evidence",
            "unresolved",
            "A figure has been identified, but an exact numeric extraction is pending.",
        )
    elif {a["kind"], b["kind"]} - {"point"}:
        rule(
            "N01",
            "Numerical evidence",
            "conditional",
            "Respect the reported bounds, approximations or model dependence. A point difference is withheld.",
        )
    else:
        rule(
            "N01", "Numerical evidence", "pass", "Both records contain point estimates."
        )
    for code, key, title, caveat in [
        (
            "A01",
            "assay",
            "Assay",
            "Assume the two methods estimate the same quantity without material method bias.",
        ),
        (
            "G01",
            "selection",
            "Detection and selection",
            "Establish whether the two detection or inclusion rules sample equivalent material.",
        ),
        (
            "H01",
            "stage",
            "Sample handling",
            "Account for the sampling stage before attributing any discrepancy to the measurement.",
        ),
        (
            "C01",
            "cargo",
            "Analyte",
            "Confirm that differences in the assayed RNA populations permit the intended comparison.",
        ),
    ]:
        x, y = a[key], b[key]
        state = (
            "unresolved" if not x or not y else ("pass" if x == y else "conditional")
        )
        reason = {
            "pass": f"Shared annotation: {x}.",
            "conditional": f"{x} / {y}. {caveat}",
            "unresolved": f"The {title.lower()} annotation is incomplete.",
        }[state]
        rule(code, title, state, reason)
    if not a["group"] or not b["group"]:
        rule(
            "I01",
            "Sample identity",
            "unresolved",
            "A source-defined sample group has not been established.",
        )
    same = bool(a["group"]) and a["paper"] == b["paper"] and a["group"] == b["group"]
    if same and a["sample"] != b["sample"]:
        rule(
            "I02",
            "Sample identity",
            "unresolved",
            "The shared group ID has different sample descriptions. Reconcile the source annotations.",
        )
    rule(
        "E01",
        "Evidence population",
        "pass" if same else "conditional",
        "Same source-defined sample group. The observations may be dependent."
        if same
        else "Distinct or unlinked sample groups. Comparability requires accepting these population differences.",
    )
    worst = max(LEVEL[row["state"]] for row in trace)
    verdict = ("direct", "conditional", "unresolved", "different")[worst]
    canonical = [normalized(c, transform and c["metric"] == "negative") for c in (a, b)]
    delta = None
    if verdict == "direct" and all(x["kind"] == "point" for x in canonical):
        delta = num(
            Decimal(str(canonical[1]["values"][0]))
            - Decimal(str(canonical[0]["values"][0]))
        )
    summary = DESCRIPTIONS[verdict]
    if verdict == "different" and not family_match and m.denominator != n.denominator:
        summary = (
            f"Claim A uses {m.denominator.lower()} as its reference. "
            f"Claim B uses {n.denominator.lower()}. The two results can coexist."
        )
    elif transform and verdict == "direct":
        summary = (
            "These are opposite readings of a binary particle classification. "
            "Express both as RNA-positive fractions to compare them."
        )
    elif verdict == "conditional":
        summary = next(row["reason"] for row in trace if row["state"] == "conditional")
    elif verdict == "unresolved":
        summary = next(row["reason"] for row in trace if row["state"] == "unresolved")
    return {
        "verdict": verdict,
        "title": TITLES[verdict],
        "summary": summary,
        "trace": trace,
        "normalized": canonical,
        "transformed": transform,
        "delta": delta,
        "delta_unit": "percentage points" if m.unit == "%" else m.unit,
        "shared_group": same,
        "engine": ENGINE,
    }


def packet(catalog, left, right):
    claims = {c["id"]: c for c in catalog["claims"]}
    if left not in claims or right not in claims:
        raise ValueError("Unknown measurement identifier.")
    a, b = claims[left], claims[right]
    result = compare(a, b)
    sources = [p for p in catalog["papers"] if p["id"] in {a["paper"], b["paper"]}]
    body = {
        "schema": "triloom.audit/1",
        "engine": ENGINE,
        "catalog_version": catalog["version"],
        "claims": [a, b],
        "sources": sources,
        "result": result,
    }
    return {**body, "sha256": digest(body)}


def verify(packet_data):
    if not isinstance(packet_data, dict):
        raise ValueError("Invalid packet.")
    body = {k: v for k, v in packet_data.items() if k != "sha256"}
    if body.get("schema") != "triloom.audit/1" or digest(body) != packet_data.get(
        "sha256"
    ):
        raise ValueError("Packet schema or checksum mismatch.")
    if body.get("engine") != ENGINE:
        raise ValueError("Use the engine version identified by the packet.")
    subset = validate(
        dict(
            version=body["catalog_version"],
            papers=body["sources"],
            claims=body["claims"],
        )
    )
    a, b = subset["claims"]
    if compare(a, b) != body["result"]:
        raise ValueError("The stored result differs from a fresh replay.")
    return True
