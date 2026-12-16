"""Run the local-first workbench or replay its audits from the command line."""

import argparse
import csv
import json
import secrets
import sys
import threading
import webbrowser
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import combinations
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from audit import (
    ENGINE,
    METRICS,
    ROOT,
    TITLES,
    compare,
    display,
    load_catalog,
    packet,
    verify,
)
from mass_balance import witness
from workspace import Workspace

STATIC = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/curation.js": ("curation.js", "text/javascript"),
    "/triloom.png": ("triloom.png", "image/png"),
}
CASES = [
    ["Two meanings of loading", "LI01", "LI02", "Bulk RNA versus particle counts"],
    ["One sample, opposite gates", "LI02", "LI03", "Complementary observations"],
    ["One nominal endpoint, two assays", "LI01", "LI04", "Method dependence"],
    ["Two models, one mean", "MI03", "MI04", "Population uncertainty"],
    ["What a figure leaves open", "SY01", "NO02", "Pending extraction"],
    ["A mean and a mode", "LI05", "LI06", "Different summaries"],
    ["An upper and a lower bound", "MU02", "SA01", "Strict inequalities"],
    ["Before and after sampling", "NO05", "NO01", "A changing RNA denominator"],
]


def handler(seed, workspace, token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, data, mime="application/json"):
            if mime == "application/json":
                data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header(
                "Content-Type",
                mime + ("; charset=utf-8" if not mime.startswith("image") else ""),
            )
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            )
            self.end_headers()
            self.wfile.write(data)

        def trusted(self):
            return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

        def do_GET(self):
            if not self.trusted():
                return self.send(403, {"error": "Use the local loopback address."})
            url = urlsplit(self.path)
            study = workspace.path.parent / "pilot-01"
            if url.path == "/api/validation":
                return self.send(
                    200,
                    {
                        "ready": all(
                            (study / f"reviewer-{slot}.html").is_file()
                            for slot in ("A", "B")
                        )
                    },
                )
            if url.path in ("/packets/A", "/packets/B"):
                path = study / f"reviewer-{url.path[-1]}.html"
                if path.is_file():
                    return self.send(200, path.read_bytes(), "application/octet-stream")
                return self.send(
                    404, {"error": "Prepare the local study packets first."}
                )
            if url.path in STATIC:
                name, mime = STATIC[url.path]
                return self.send(200, (ROOT / "web" / name).read_bytes(), mime)
            catalog = workspace.catalog(seed)
            try:
                if url.path == "/api/witness":
                    occupied = int(parse_qs(url.query).get("occupied", ["23"])[0])
                    return self.send(200, witness(occupied=occupied))
                if url.path == "/api/catalog":
                    ids = {c["id"] for c in catalog["claims"]}
                    cases = [
                        case for case in CASES if case[1] in ids and case[2] in ids
                    ]
                    return self.send(
                        200,
                        {
                            **catalog,
                            "claims": [
                                {**c, "display": display(c)} for c in catalog["claims"]
                            ],
                            "metrics": {k: asdict(v) for k, v in METRICS.items()},
                            "titles": TITLES,
                            "engine": ENGINE,
                            "token": token,
                            "cases": cases,
                        },
                    )
                if url.path == "/api/audit":
                    q = parse_qs(url.query)
                    return self.send(
                        200, packet(catalog, q.get("a", [""])[0], q.get("b", [""])[0])
                    )
                if url.path == "/api/pairs":
                    if len(catalog["claims"]) > 250:
                        raise ValueError(
                            "Interactive matrix supports up to 250 records. Use the streaming batch command for larger libraries."
                        )
                    return self.send(
                        200,
                        [
                            [a["id"], b["id"], compare(a, b)["verdict"]]
                            for a, b in combinations(catalog["claims"], 2)
                        ],
                    )
                if url.path == "/api/review-packet":
                    return self.send(
                        200,
                        workspace.review_packet(
                            int(parse_qs(url.query).get("id", ["0"])[0])
                        ),
                    )
                if url.path == "/api/reviews":
                    return self.send(200, workspace.reviews())
                return self.send(404, {"error": "Unknown route."})
            except (ValueError, KeyError) as exc:
                self.send(400, {"error": str(exc)})

        def do_POST(self):
            if (
                not self.trusted()
                or self.headers.get("X-Audit-Token") != token
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send(
                    403, {"error": "Use the local workbench to write records."}
                )
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 100000:
                    raise ValueError("Body must be 1–100000 bytes.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object.")
                if self.path == "/api/reviews":
                    audit = packet(workspace.catalog(seed), data["a"], data["b"])
                    workspace.record(
                        audit,
                        data["reviewer"],
                        data["decision"],
                        data["rationale"],
                        data["blinded"],
                        data.get("request_id"),
                    )
                elif self.path == "/api/claims":
                    if not all(
                        isinstance(data.get(k), dict) for k in ("paper", "claim")
                    ):
                        raise ValueError("Supply one paper and one claim object.")
                    workspace.add(seed, data["paper"], data["claim"])
                else:
                    return self.send(404, {"error": "Unknown route."})
                self.send(201, {"saved": True})
            except (KeyError, ValueError, TypeError) as exc:
                self.send(400, {"error": str(exc)})

    return Handler


def server(seed, workspace, port):
    return ThreadingHTTPServer(
        ("127.0.0.1", port), handler(seed, workspace, secrets.token_urlsafe(32))
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog", type=Path, help="Use another validated catalog file."
    )
    parser.add_argument(
        "--workspace", type=Path, help="Use another private SQLite database."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--open", action="store_true")
    s = sub.add_parser("compare")
    s.add_argument("a")
    s.add_argument("b")
    s.add_argument("--out", type=Path)
    s = sub.add_parser("verify")
    s.add_argument("file", type=Path)
    s = sub.add_parser("batch")
    s.add_argument("file", type=Path)
    sub.add_parser("validate")
    args = parser.parse_args()
    if args.command == "verify":
        verify(json.loads(args.file.read_text(encoding="utf-8-sig")))
        print("Checksum and rule replay verified.")
        return
    seed = load_catalog(args.catalog)
    workspace = Workspace(args.workspace)
    catalog = workspace.catalog(seed)
    if args.command == "validate":
        from audit import validate

        validate(catalog)
        print(
            f"{len(catalog['claims'])} measurements in {len(catalog['papers'])} sources."
        )
    elif args.command == "compare":
        data = json.dumps(packet(catalog, args.a, args.b), indent=2, ensure_ascii=False)
        if args.out:
            args.out.write_text(data, encoding="utf-8")
        else:
            print(json.dumps(json.loads(data), indent=2))
    elif args.command == "batch":
        with args.file.open("w", encoding="utf-8", newline="") as dest:
            out = csv.writer(dest)
            out.writerow(["left", "right", "verdict", "triggered_rules", "engine"])
            for a, b in combinations(catalog["claims"], 2):
                result = compare(a, b)
                codes = " ".join(
                    r["code"]
                    for r in result["trace"]
                    if r["state"] not in ("pass", "note")
                )
                out.writerow([a["id"], b["id"], result["verdict"], codes, ENGINE])
    else:
        if len(catalog["claims"]) < 2:
            raise ValueError("The interactive desk requires at least two records.")
        with server(seed, workspace, args.port) as http:
            address = f"http://127.0.0.1:{http.server_port}/"
            print(address, flush=True)
            if args.open:
                threading.Timer(0.3, lambda: webbrowser.open(address)).start()
            try:
                http.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError) as exc:
        sys.exit(str(exc))
