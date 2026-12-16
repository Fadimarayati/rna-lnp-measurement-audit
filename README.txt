Triloom Bio · RNA–LNP Measurement Audit

A local-first Python workbench for deciding whether two published measurements of RNA loading have a common numerical interpretation. The opening case pairs the RiboGreen and particle-population rows in Li et al., Table 2. Both results describe the same preparation. Only one counts particles.

Independent validation pilot

The six papers in validation/pilot-01.json are outside the starter library. There are 22 prespecified pairs. Some share a source, sample, or extraction. The pilot is intentionally enriched for difficult cases and does not estimate accuracy across the literature.

To prepare a new study in a fresh clone, run:

python blind_review.py prepare

Open Validation study in the workbench to download each assigned packet. Or take the two HTML files from .private/pilot-01. Give one packet to each scientist. Keep coordinator.json with the study owner. The two readers see citations and source methods. Their packet omits the engine decisions, the other scientist's responses and the coordinator mapping. Each file supports draft export, draft import and a complete final JSON return. The form makes no network requests. Paper links open the cited publications.

Engine 1.0.0 is the frozen baseline. Its vocabulary has no input-normalized yield endpoint, so those records use its existing unspecified category. The source description still gives the actual normalization to the scientist. One figure-only bulk EE record retains a pending exact extraction. No clinical or calibration accuracy claim follows from this pilot.

After two scientists return their final files, run:

python blind_review.py score reviewer-A-final.json reviewer-B-final.json

The report in .private/pilot-01/report.json contains observed agreement, unweighted Cohen's kappa, and false-direct calls among engine-direct pairs on which both reviewers agree. It lists disagreements separately for adjudication and records their rationales. A zero denominator produces null. The report and assignments stay in the local run directory. Preserve that directory for future replay. Randomizations in different clones are distinct studies.

Open the workbench

On Windows, double-click Start Audit.cmd. The launcher opens the workbench in your default browser. Close its console window to stop that instance. On macOS or Linux, or from an existing terminal, run the following command from this directory with Python 3.11 or later.

python app.py serve --open

The Python standard library is sufficient. The server chooses an available loopback port. All scripts, styles, figures and data load from the local machine. Opening an original paper follows its external link. The kit has no deployment configuration or account requirement.

First audit

1. Compare LI01 with LI02. Read each fraction from numerator to denominator, inspect the source records, then open Explore the denominators. The interactive accounting example shows how many different particle occupancies can satisfy a fixed bulk RNA measurement.
2. Switch to One sample, opposite gates. The 77% negative fraction becomes 23% positive. Both entries describe the same observations. Their agreement supplies no independent replication.
3. Try Two models, one mean. The CDMS model bounds and image-based estimate in Miller et al. involve different selected populations. The prototype preserves the model bounds and withholds a common numerical scale.
4. In Pair atlas, filter by judgment and open the comparison map. Each occupied cell links to the full rule trace. In Evidence library, Add evidence accepts a new source or another measurement from an existing paper.
5. Use Hide engine judgment and Assess this pair for local review. The ledger preserves successive assessments, their original evidence packets, reviewer attribution and whether the result was hidden at submission.

Evidence coverage

The seed catalog contains 20 records from six primary research sources, yielding 190 unordered comparisons. Nineteen records have numeric values or bounds. One is a figure-level record awaiting numeric extraction. The catalog is deliberately selective. It includes a labeled preprint version. Each record contains a citation locator, the result as captured, the assay and an interpretation note.

Full citations, source URLs and figure locators are in data/evidence.json.

How to interpret a judgment

The comparison concerns descriptive numerical interpretation. A direct judgment does not establish assay accuracy, equivalence of therapeutic products, superiority of a formulation or eligibility for statistical pooling.

- Different quantities means a known mismatch in endpoint or a mathematically different summary, such as mean versus mode.
- Insufficient evidence identifies an unresolved definition, population, gate, sample identity, assay annotation or numerical extraction.
- Conditional comparison names the assumption needed to interpret related measurements across methods, selection rules, populations, stages or forms of summary.
- Directly comparable requires the recorded dimensions to align. A verified positive/negative partition can be complemented. Only aligned point estimates receive a descriptive B-minus-A difference.

The engine reports all evaluated dimensions. A known incompatible quantity takes precedence over missing metadata. Missing critical evidence takes precedence over assumptions. Bounds, approximations and unknown types of reported spread retain their meaning. A spread is never silently interpreted as a confidence interval. The app computes no pooled estimate.

The initial cases are developer-curated. The automated reference expectations test the rule implementation. They do not measure agreement with independent scientists. For an external validation study, freeze a held-out set, assign pairs prospectively, collect independent labels before exposing engine output, and adjudicate disagreements about direct comparability.

Reproduce an audit

python app.py validate
python app.py compare LI01 LI02 --out example.audit.json
python app.py verify example.audit.json
python app.py batch pairs.csv
python -m unittest discover -s tests -v

The JSON packet contains both frozen claims, their sources, rules version, individual rule results and a SHA-256 digest. Verification recomputes the digest and reruns the comparison from the embedded evidence. A checksum detects changes and does not attest authorship. The CSV command streams comparisons to disk. The interactive atlas is limited to 250 records, and the visual map displays filtered sets of up to 48 claim IDs.

For the optional browser acceptance check, use an environment with Python Playwright and a local Chrome installation and run python tests/browser_check.py. It uses a temporary browser context and a disposable database. It exercises desktop and mobile layouts, a private evidence addition, masked review, the denominator model and checksummed downloads.

Data and local storage

- data/evidence.json contains the versioned source catalog. The bundled evidence is read-only in the interface.
- audit.py defines the measurement vocabulary, validates records, evaluates comparisons and verifies exported packets.
- mass_balance.py constructs integer counterexamples for the denominator model.
- workspace.py writes private additions and the review ledger to .private/workspace.sqlite3. Local notes are stored in ordinary SQLite. Back up this database with the app stopped to carry your work to another machine.
- app.py provides the loopback web server and CLI. web/ contains the interface and Triloom Bio's RNA mark.
- A reviewer can append a corrected extraction under a fresh ID and identify the earlier record in its source note. Historical packets retain the evidence used in the original assessment.

Use python app.py --workspace PATH serve --open for a separate review workspace or --catalog PATH to load a different validated catalog. Private databases and exported replay packets are excluded from local Git tracking by default. Exported files contain the evidence selected for export.
