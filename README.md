# Triloom Bio · RNA–LNP Measurement Audit

A private Python workbench for deciding whether two published measurements of RNA loading have a common numerical interpretation. The opening case pairs the RiboGreen and particle-population rows in Li et al., Table 2. Both results describe the same preparation. Only one counts particles.

## Open the workbench

On Windows, double-click **Start Audit.cmd**. The launcher opens the workbench in your default browser. Close its console window to stop that instance. On macOS or Linux, or from an existing terminal, run the following command from this directory with Python 3.11 or later.

```sh
python app.py serve --open
```

The Python standard library is sufficient. The server chooses an available loopback port. All scripts, styles, figures and data load from the local machine. Opening an original paper follows its external link. The kit has no deployment configuration or account requirement.

## First audit

1. Compare **LI01** with **LI02**. Read each fraction from numerator to denominator, inspect the source records, then open **Explore the denominators**. The interactive accounting example shows how many different particle occupancies can satisfy a fixed bulk RNA measurement.
2. Switch to **One sample, opposite gates**. The 77% negative fraction becomes 23% positive. Both entries describe the same observations. Their agreement supplies no independent replication.
3. Try **Two models, one mean**. The CDMS model bounds and image-based estimate in Miller et al. involve different selected populations. The prototype preserves the model bounds and withholds a common numerical scale.
4. In **Pair atlas**, filter by judgment and open the comparison map. Each occupied cell links to the full rule trace. In **Evidence library**, **Add evidence** accepts a new source or another measurement from an existing paper.
5. Use **Hide engine judgment** and **Assess this pair** for local review. The ledger preserves successive assessments, their original evidence packets, reviewer attribution and whether the result was hidden at submission.

## Evidence coverage

The seed catalog contains **20 records from six primary research sources**, yielding **190 unordered comparisons**. Nineteen records have numeric values or bounds. One is a figure-level record awaiting numeric extraction. The catalog is deliberately selective. It includes a labeled preprint version. Each record contains a citation locator, the result as captured, the assay and an interpretation note.

| Source | Records | Audited evidence |
|---|---:|---|
| Li et al., 2022 | 6 | Final-product loading, particle classes, mean and modal payload in [Table 2](https://www.nature.com/articles/s41467-022-33157-4#Tab2) |
| Münter et al., 2024 | 2 | Batch summary and strict upper bound from [Figure 2a and Results](https://backend.orbit.dtu.dk/ws/portalfiles/portal/373437889/1-s2.0-S002197972401405X-main.pdf#page=5) |
| Nourafkan et al., 2025 | 6 | Pre- and post-filtration measurements from [Table 2, §3.3 and Conclusions](https://discovery.ucl.ac.uk/id/eprint/10210980/4/Nourafkan_1-s2.0-S0928098725001824-main.pdf#page=8) |
| Miller et al., 2025 | 4 | Particle-mass peaks and estimates of mean packaging from the [abstract and figure captions](https://pubmed.ncbi.nlm.nih.gov/40393530/) |
| Sanchez-Fernandez et al., 2026 | 1 | Strict particle-occupancy lower bound from the [audited bioRxiv version, Figure 3i](https://pmc.ncbi.nlm.nih.gov/articles/PMC12871148/) |
| Sych et al., 2024 issue | 1 | Graphically reported particle-positive fraction in [Figure 1g](https://www.nature.com/articles/s41587-023-01825-5#Fig1), retained as pending precise numerical extraction |

## How to interpret a judgment

The comparison concerns **descriptive numerical interpretation**. A direct judgment does not establish assay accuracy, equivalence of therapeutic products, superiority of a formulation or eligibility for statistical pooling.

- **Different quantities** means a known mismatch in endpoint or a mathematically different summary, such as mean versus mode.
- **Insufficient evidence** identifies an unresolved definition, population, gate, sample identity, assay annotation or numerical extraction.
- **Conditional comparison** names the assumption needed to interpret related measurements across methods, selection rules, populations, stages or forms of summary.
- **Directly comparable** requires the recorded dimensions to align. A verified positive/negative partition can be complemented. Only aligned point estimates receive a descriptive B-minus-A difference.

The engine reports all evaluated dimensions. A known incompatible quantity takes precedence over missing metadata. Missing critical evidence takes precedence over assumptions. Bounds, approximations and unknown types of reported spread retain their meaning. A spread is never silently interpreted as a confidence interval. The app computes no pooled estimate.

The initial cases are developer-curated. The automated reference expectations test the rule implementation. They do not measure agreement with independent scientists. For an external validation study, freeze a held-out set, assign pairs prospectively, collect independent labels before exposing engine output, and adjudicate disagreements about direct comparability.

## Reproduce an audit

```sh
python app.py validate
python app.py compare LI01 LI02 --out example.audit.json
python app.py verify example.audit.json
python app.py batch pairs.csv
python -m unittest discover -s tests -v
```

The JSON packet contains both frozen claims, their sources, rules version, individual rule results and a SHA-256 digest. Verification recomputes the digest and reruns the comparison from the embedded evidence. A checksum detects changes and does not attest authorship. The CSV command streams comparisons to disk. The interactive atlas is limited to 250 records, and the visual map displays filtered sets of up to 48 claim IDs.

For the optional browser acceptance check, use an environment with Python Playwright and a local Chrome installation and run `python tests/browser_check.py`. It uses a temporary browser context and a disposable database. It exercises desktop and mobile layouts, a private evidence addition, masked review, the denominator model and checksummed downloads.

## Data and local storage

- `data/evidence.json` contains the versioned source catalog. The bundled evidence is read-only in the interface.
- `audit.py` defines the measurement vocabulary, validates records, evaluates comparisons and verifies exported packets.
- `mass_balance.py` constructs integer counterexamples for the denominator model.
- `workspace.py` writes private additions and the review ledger to `.private/workspace.sqlite3`. Local notes are stored in ordinary SQLite. Back up this database with the app stopped to carry your work to another machine.
- `app.py` provides the loopback web server and CLI. `web/` contains the interface and Triloom Bio's RNA mark.
- A reviewer can append a corrected extraction under a fresh ID and identify the earlier record in its source note. Historical packets retain the evidence used in the original assessment.

Use `python app.py --workspace PATH serve --open` for a separate review workspace or `--catalog PATH` to load a different validated catalog. Private databases and exported replay packets are excluded from local Git tracking by default. Exported files contain the evidence selected for export.

