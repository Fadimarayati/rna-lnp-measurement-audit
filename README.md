# Triloom Bio · RNA–LNP Measurement Audit

**Deterministic Rule Engine, Integer Mass-Balance Counterexamples, Cryptographically Checksummed Replay Packets, and Blinded Inter-Rater Validation Harness for Published RNA–LNP Loading Measurements**

*Developed by [Triloom Bio LLC](https://github.com/Fadimarayati)*

---

## The Analytical Problem

Across the mRNA–LNP CMC and formulation literature, radically different physical quantities are routinely reported as percentages and informally compared or pooled:

* **Bulk Encapsulation Efficiency (`rna_fraction`):** Fraction of *total measured RNA mass* shielded from dye (e.g., RiboGreen differential fluorescence: `94.2%`).
* **Single-Particle Occupancy (`positive` / `negative`):** Fraction of *detected LNP particles* carrying at least one RNA copy (e.g., CICS / nanoflow / cryo-EM / CDMS: `23%` RNA-positive, `77%` empty).

Even on the exact same dialyzed LNP lot (e.g., Li et al., *Nature Communications* 2022, Table 2: `LI01` vs. `LI02`), **94% bulk encapsulation and 23% particle occupancy are completely consistent** because they divide by different denominators (`total RNA` vs. `total particles`).

**RNA–LNP Measurement Audit** is a zero-dependency, Python standard-library workbench that formally audits whether two published RNA–LNP loading claims share a common numerical interpretation—and refuses silent pooling when denominators, assays, gates, summary statistics, or selection populations diverge.

---

## Core Engineering & Analytical Capabilities

* **Deterministic Comparability Engine (`audit.py`, Engine `1.0.0`):** Evaluates every pair across metric family, numerator/denominator semantics, assay modality, particle selection gate, statistical summary (`estimate`, `mean`, `mode`, `across-sample bound`), and numerical arity (`point`, `approx`, `model_range`, `unextracted`). Emits four fail-closed verdicts: `Different quantities`, `Insufficient evidence`, `Conditional comparison`, or `Directly comparable`.
* **Integer Mass-Balance Counterexample Witness (`mass_balance.py`):** Constructively demonstrates why bulk RNA encapsulation efficiency cannot identify single-particle occupancy without per-particle capacity assumptions—allocating exact integer RNA units across arbitrary occupied/empty particle partitions matching the same bulk percentage.
* **Tamper-Evident SHA-256 Replay Packets (`app.py`):** Exports frozen pairwise audits (`schema: triloom.audit/1`) embedding both source claims, full rule traces, engine version, and a SHA-256 digest; `app.py verify` recomputes both checksum and rule logic from scratch.
* **Blinded Two-Reviewer Inter-Rater Validation Study (`blind_review.py`):** Generates independently randomized, engine-masked offline HTML review packets for two domain scientists from a held-out 6-paper pilot (`validation/pilot-01.json`, 22 pairs) and computes observed agreement, **unweighted Cohen's $\kappa$**, and false-direct rates on adjudicated returns.
* **Local-First Web Workbench & SQLite Ledger (`workspace.py`, `web/`):** Runs purely on loopback (`127.0.0.1`) with zero external dependencies, strict host/CSRF token boundaries (`X-Audit-Token`), immutable reviewer-attributed SQLite history, interactive Pair Atlas, and denominator explorer.

---

## Curated Literature Coverage (Engine `1.0.0` Audit Summary)

| Dataset | Peer-Reviewed Sources | Measurements | Audited Pairs | Different | Conditional | Insufficient | Direct |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Starter Catalog** (`data/evidence.json`) | 6 papers (2022–2026) | 20 claims | 190 | 144 (75.8%) | 29 (15.3%) | 15 (7.9%) | 2 (1.1%) |
| **Held-Out Validation Pilot** (`validation/pilot-01.json`) | 6 disjoint papers (2023–2025) | 23 claims | 22 | 2 (9.1%) | 12 (54.5%) | 6 (27.3%) | 2 (9.1%) |

* **Starter Sources:** Li et al. (*Nat. Commun.* 2022), Münter et al. (*J. Colloid Interface Sci.* 2024), Nourafkan et al. (*Eur. J. Pharm. Sci.* 2025), Miller et al. (*J. Control. Release* 2025), Sanchez-Fernandez et al. (2026 preprint), and Sych et al. (*Nat. Biotechnol.* 2024).
* **Held-Out Pilot Sources:** Schober et al. (*Sci. Rep.* 2024), Guerrini et al. (*IJMS* 2025), Tsalmpouris et al. (*Anal. Chem.* 2025), Malburet et al. (*Gene Ther.* 2023), Maurer et al. (*Anal. Chem.* 2025), and Chen et al. (*J. Control. Release* 2025).

---

## Quickstart (Python 3.11+ Standard Library Only)

No third-party packages are required.

```bash
# 1. Launch the interactive local workbench in your browser
python3 app.py serve --open

# 2. Validate the bundled evidence catalog
python3 app.py validate

# 3. Run a deterministic pairwise audit and verify its SHA-256 replay packet
python3 app.py compare LI01 LI02 --out example.audit.json
python3 app.py verify example.audit.json

# 4. Prepare a blinded two-reviewer validation study on the held-out pilot
python3 blind_review.py prepare
# After two scientists submit final JSON returns:
python3 blind_review.py score reviewer-A-final.json reviewer-B-final.json

# 5. Run the unit test suite (15 tests covering rules, SQLite ledger, HTTP boundaries, and blind review)
python3 -m unittest discover -s tests -v
```

*(On Windows, you can also double-click `Start Audit.cmd`. For optional Playwright browser checks, run `python tests/browser_check.py` with Playwright and Chrome installed.)*

---

## Repository Structure

```text
rna-lnp-measurement-audit/
  audit.py                     Measurement vocabulary, validation, comparability rules & SHA-256 verifier
  mass_balance.py              Integer mass-balance counterexample witness for bulk vs. particle loading
  app.py                       CLI (validate, compare, verify, batch, serve) & hardened loopback HTTP server
  workspace.py                 SQLite local workspace for user additions & immutable blinded review ledger
  blind_review.py              Randomized blind-review HTML packet generator & Cohen's kappa scorer
  data/evidence.json           20 versioned measurements across 6 primary RNA-LNP studies (190 pairs)
  validation/pilot-01.json     22 held-out validation pairs across 6 disjoint RNA-LNP studies
  validation/review.html       Self-contained offline HTML form for blinded scientist review
  web/                         Zero-dependency local UI (index.html, app.js, curation.js, style.css, triloom.png)
  tests/                       Unit tests (test_audit.py, test_blind_review.py) & Playwright check (browser_check.py)
```

---

## License

MIT License — Copyright (c) 2026 Triloom Bio LLC / Bahjat Fadi Marayati, Ph.D.
