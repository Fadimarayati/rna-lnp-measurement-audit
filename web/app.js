(() => {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const root = $("#main"),
    dlg = $("#dialog"),
    modal = $("#modal");
  const escape = (x) =>
    String(x ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  const option = (v, t, selected) =>
    `<option value="${escape(v)}" ${v === selected ? "selected" : ""}>${escape(t)}</option>`;
  const state = {
    view: "audit",
    a: "LI01",
    b: "LI02",
    cat: null,
    claims: new Map(),
    papers: new Map(),
    pairs: null,
    masking: false,
    request: 0,
    filter: "",
    family: "",
    verdict: "",
    page: 0,
    ledger: [],
  };
  const getClaim = (id) => state.claims.get(id),
    paper = (c) => state.papers.get(c.paper),
    metric = (c) => state.cat.metrics[c.metric];
  const cite = (c) => `${paper(c).author} (${paper(c).year})`;
  const label = (c) => `${c.id} · ${c.label}`;
  const button = (action, text, cls = "") =>
    `<button type="button" class="button ${cls}" data-action="${action}">${escape(text)}</button>`;
  const status = (k) => escape(state.cat.titles[k]);
  const desc = {
    pass: "Aligned",
    note: "Conversion",
    conditional: "Assumption",
    different: "Mismatch",
    unresolved: "Open question",
  };
  function notify(msg) {
    $("#notice").textContent = msg;
    clearTimeout(notify.timer);
    notify.timer = setTimeout(() => ($("#notice").textContent = ""), 3800);
  }
  async function api(url, data, raw = false) {
    const init = data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Audit-Token": state.cat.token,
          },
          body: JSON.stringify(data),
        }
      : {};
    const res = await fetch(url, init);
    const body = await res.text();
    if (!res.ok) throw Error(JSON.parse(body).error || "Request failed.");
    return raw ? body : JSON.parse(body);
  }
  async function catalog() {
    state.cat = await api("/api/catalog");
    state.claims = new Map(state.cat.claims.map((c) => [c.id, c]));
    state.papers = new Map(state.cat.papers.map((p) => [p.id, p]));
    state.pairs = null;
  }
  function mast(title, sub, act = "") {
    return `<div class="mast"><div><div class="eyebrow">RNA–LNP / Measurement audit</div><h1>${escape(title)}</h1><p>${escape(sub)}</p></div>${act}</div>`;
  }
  function openDialog(html) {
    modal.innerHTML = html;
    if (!dlg.open) dlg.showModal();
  }
  $("#close").onclick = () => dlg.close();
  dlg.addEventListener("click", (e) => {
    if (e.target === dlg) dlg.close();
  });
  function facts(rows) {
    return `<dl class="facts">${rows.map(([k, v]) => `<dt>${escape(k)}</dt><dd>${escape(v || "Pending extraction")}</dd>`).join("")}</dl>`;
  }
  function sourceLink(c) {
    return `<a href="${escape(paper(c).url)}" target="_blank" rel="noopener noreferrer">Open original source ↗</a>`;
  }
  function details(c) {
    const p = paper(c),
      m = metric(c);
    openDialog(`<div class="eyebrow">Evidence record / ${escape(c.id)}</div><h2>${escape(c.label)}</h2>
 <p class="number">${escape(c.display)}</p>${facts([
   ["Numerator", m.numerator],
   ["Denominator", m.denominator],
   ["Statistic", c.stat],
   ["Value form", c.kind.replaceAll("_", " ")],
   [
     "Reported spread",
     c.spread === null ? "No ± term in this record" : c.spread_type,
   ],
   ["Assay", c.assay],
   ["Detection", c.selection],
   ["Sample", c.sample],
   ["Handling", c.stage],
   ["Analyte", c.cargo],
 ])}
 <div class="panel-label">Source annotation</div><p>${escape(c.note)}</p><b>${escape(p.title)}</b><p>${escape(cite(c))} · ${escape(p.journal)}<br>${escape(c.locator)}</p>${sourceLink(c)}
 <div class="button-row"><button class="button" data-pick="a" data-id="${escape(c.id)}">Use as claim A</button><button class="button" data-pick="b" data-id="${escape(c.id)}">Use as claim B</button></div>`);
  }
  function claimCard(c, side, other) {
    const m = metric(c);
    const opts = state.cat.papers
      .map(
        (p) =>
          `<optgroup label="${escape(p.author + " · " + p.year)}">${state.cat.claims
            .filter((x) => x.paper === p.id && x.id !== other)
            .map((x) => option(x.id, label(x), c.id))
            .join("")}</optgroup>`,
      )
      .join("");
    const plotted =
      m.family !== "unknown" && m.unit === "%" && c.kind === "point";
    return `<article class="claim"><div class="claim-head"><span class="side">${side.toUpperCase()}</span><select aria-label="Claim ${side.toUpperCase()}" data-side="${side}">${opts}</select></div>
 <div class="reading"><span class="number">${escape(c.display)}</span><span class="metric">${escape(m.label)}</span></div>
 ${plotted ? `<canvas data-meter="${escape(c.id)}" class="scale" aria-hidden="true"></canvas><div class="meter-caption">${m.family === "particles" ? "Particle count" : "RNA signal"} · percentage scale</div>` : ""}
 <div class="fraction" aria-label="Measurement numerator and denominator"><span>${escape(m.numerator)}</span><span>${escape(m.denominator)}</span></div>
 <div class="source-line"><span>${escape(cite(c))}</span><button class="textbtn" data-detail="${escape(c.id)}">Inspect ${escape(c.id)} ↗</button></div></article>`;
  }
  function meters() {
    document.querySelectorAll("canvas[data-meter]").forEach((el) => {
      const c = getClaim(el.dataset.meter),
        width = Math.max(1, el.clientWidth),
        h = 14,
        dpr = window.devicePixelRatio || 1;
      el.width = width * dpr;
      el.height = h * dpr;
      const ctx = el.getContext("2d");
      ctx.scale(dpr, dpr);
      const frac = c.values[0] / 100;
      const dots = metric(c).family === "particles";
      const shape = () => {
        if (dots) {
          for (let i = 0; i < 50; i++) {
            ctx.beginPath();
            ctx.arc(
              ((i + 0.5) * width) / 50,
              h / 2,
              Math.min(3, width / 145),
              0,
              Math.PI * 2,
            );
            ctx.fill();
          }
        } else {
          ctx.fillRect(0, 4, width, 6);
        }
      };
      ctx.fillStyle = "#dde4d8";
      shape();
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, width * frac, h);
      ctx.clip();
      ctx.fillStyle = dots ? "#947448" : "#416b56";
      shape();
      ctx.restore();
    });
  }
  window.addEventListener("resize", meters);
  function rules(rows) {
    return rows
      .map(
        (r) =>
          `<div class="rule"><span class="code">${r.code}</span><div><b>${escape(r.dimension)}</b><span class="status ${r.state}">${desc[r.state]}</span></div><p>${escape(r.reason)}</p></div>`,
      )
      .join("");
  }
  function notePanel(r) {
    const [x, y] = r.normalized;
    let lines = "";
    if (r.transformed)
      lines += `<p>On the RNA-positive scale, A is <b>${escape(x.display)}</b> and B is <b>${escape(y.display)}</b>.</p>`;
    if (r.delta !== null)
      lines += `<p>Descriptive difference (B − A) <b>${escape(r.delta)} ${escape(r.delta_unit)}</b>.</p>`;
    if (r.shared_group)
      lines +=
        "<p>Both records refer to the same source-defined group. Treat them as dependent evidence.</p>";
    return (
      lines ||
      "<p>Each record retains its published scale. The audit withholds a point difference for this pair.</p>"
    );
  }
  async function desk(req) {
    const raw = await api(
      `/api/audit?a=${encodeURIComponent(state.a)}&b=${encodeURIComponent(state.b)}`,
      null,
      true,
    );
    if (req !== state.request) return;
    const data = JSON.parse(raw);
    state.rawPacket = raw;
    state.packet = data;
    const a = getClaim(state.a),
      b = getClaim(state.b),
      r = data.result;
    const flagged = r.trace.filter((x) => x.state !== "pass"),
      aligned = r.trace.filter((x) => x.state === "pass");
    const current = state.cat.cases.findIndex(
      (x) => x[1] === a.id && x[2] === b.id,
    );
    const selector = state.masking
      ? `<span class="hint">Engine judgment hidden for this assessment</span>`
      : `<label for="case" class="field-label">Casebook</label><select id="case">${option("", "Custom pair", "")}${state.cat.cases.map((c, i) => option(String(i), c[0], String(current))).join("")}</select>`;
    root.innerHTML =
      mast(
        "Measurement audit",
        "Do two published numbers measure the same thing?",
        button("export", "Export audit ↓"),
      ) +
      `<section class="casebar">${selector}<div class="tail"><label class="check hint"><input type="checkbox" id="mask" ${state.masking ? "checked" : ""}> Hide engine judgment</label></div></section>
 <div class="pair">${claimCard(a, "a", b.id)}${claimCard(b, "b", a.id)}</div>` +
      (state.masking
        ? `<section class="verdict"><h2>Record your judgment</h2><p>Inspect both sources and record your assessment before revealing the engine result.</p>${button("review", "Assess this pair", "primary")}</section>`
        : `<section aria-label="Audit judgment" class="verdict ${r.verdict}"><div class="panel-label">Audit judgment</div><h2>${escape(r.title)}</h2><p>${escape(r.summary)}</p></section>
 <div class="split"><section class="tracebox"><div class="section-head"><h2>Decision trace</h2><span class="micro">Rules v${escape(r.engine)}</span></div>
 ${flagged.length ? rules(flagged) : "<p>All recorded dimensions align.</p>"}${aligned.length ? `<details><summary>${aligned.length} aligned checks</summary>${rules(aligned)}</details>` : ""}</section>
 <aside class="sidebox"><section class="panel"><div class="panel-label">Reading the numbers</div>${notePanel(r)}${new Set([metric(a).family, metric(b).family]).has("rna") && [a, b].some((c) => metric(c).family === "particles") ? button("witness", "Explore the denominators ↗") : ""}</section><section class="panel"><div class="panel-label">Researcher assessment</div><p>Record your interpretation and the evidence behind it.</p>${button("review", "Assess this pair")}</section></aside></div>`);
    meters();
  }
  function lib() {
    const q = state.filter.trim().toLowerCase();
    const matched = state.cat.claims.filter(
      (c) =>
        (!state.family || metric(c).family === state.family) &&
        [c.id, c.label, cite(c), paper(c).title, c.assay, c.locator, c.note]
          .join(" ")
          .toLowerCase()
          .includes(q),
    );
    const families = new Map(
      state.cat.claims.map((c) => [
        metric(c).family,
        {
          unknown: "Definition pending",
          rna: "RNA amount",
          particles: "Particle count",
          copies: "Copy number",
          mass: "Particle mass",
          integrity: "RNA integrity",
        }[metric(c).family],
      ]),
    );
    root.innerHTML =
      mast(
        "Evidence library",
        `${state.cat.claims.length} extracted records across ${state.cat.papers.length} sources. Inspect a measurement to see its denominator, assay and source location.`,
        button("curate", "Add evidence", "primary"),
      ) +
      `<div class="controls"><div class="control"><label for="search">Search evidence</label><input id="search" type="search" value="${escape(state.filter)}" placeholder="Author, assay, claim or figure"></div><div class="control"><label for="family">Measurement family</label><select id="family">${option("", "All families", state.family)}${[...families].map(([k, v]) => option(k, v, state.family)).join("")}</select></div></div>
 <p class="meta">${matched.length} matching record${matched.length === 1 ? "" : "s"}</p><div class="list">${matched.map((c) => `<div class="item"><span class="row-ref">${escape(c.id)}</span><div><strong>${escape(c.label)}</strong><small>${escape(cite(c))} · ${escape(c.locator)}</small></div><span class="reading-small">${escape(c.display)}</span><span class="family-col hint">${escape(metric(c).label)}</span><button class="mini" data-detail="${escape(c.id)}">Inspect</button></div>`).join("") || '<p class="review">No matching claims. Try another query or family.</p>'}</div>`;
  }
  function evidenceMap(rows) {
    const ids = [...new Set(rows.flatMap(([a, b]) => [a, b]))];
    ids.sort((a, b) => a.localeCompare(b));
    if (!ids.length || ids.length > 48) return "";
    const key = (a, b) => [a, b].sort().join("|");
    const cell = new Map(rows.map(([a, b, v]) => [key(a, b), v]));
    const glyph = {
      direct: "=",
      conditional: "~",
      different: "×",
      unresolved: "?",
    };
    const headings = ids
      .map((id) => `<th scope="col">${escape(id)}</th>`)
      .join("");
    const body = ids
      .map(
        (a, i) =>
          `<tr><th scope="row">${escape(a)}</th>${ids
            .map((b, j) => {
              const v = cell.get(key(a, b));
              if (j <= i || !v) return "<td></td>";
              const tip = `${a} × ${b} · ${state.cat.titles[v]}`;
              return `<td><button class="mapcell ${v}" data-pair="${a},${b}" title="${escape(tip)}" aria-label="${escape(tip)}">${glyph[v]}</button></td>`;
            })
            .join("")}</tr>`,
      )
      .join("");
    return `<details class="mapbox"><summary>Explore the comparison map</summary><p class="hint">Each cell opens a pair. = direct · ~ conditional · × different · ? unresolved</p><div class="mapscr"><table aria-label="Claim-by-claim comparability"><thead><tr><th></th>${headings}</tr></thead><tbody>${body}</tbody></table></div></details>`;
  }
  async function atlas(req) {
    const pairs = state.pairs || (await api("/api/pairs"));
    if (req !== state.request) return;
    state.pairs = pairs;
    const filters = state.verdict
      ? pairs.filter((p) => p[2] === state.verdict)
      : pairs;
    const q = state.filter.toLowerCase();
    const found = filters.filter(([a, b]) =>
      [a, b].some((id) => {
        const c = getClaim(id);
        return (label(c) + " " + cite(c)).toLowerCase().includes(q);
      }),
    );
    const max = Math.max(1, Math.ceil(found.length / 20));
    state.page = Math.min(state.page, max - 1);
    root.innerHTML =
      mast(
        "Pair atlas",
        `Browse all ${pairs.length} unique pairs. Select a judgment to inspect the evidence behind it.`,
      ) +
      `<div class="totals">${["", ...Object.keys(state.cat.titles)].map((v) => `<button data-verdict="${v}" aria-pressed="${state.verdict === v}">${v ? status(v) : "All pairs"} · ${v ? pairs.filter((p) => p[2] === v).length : pairs.length}</button>`).join("")}</div>
 <div class="control"><label for="search">Find pairs by record or author</label><input id="search" type="search" value="${escape(state.filter)}" placeholder="e.g. LI01 or Miller"></div>${evidenceMap(found)}<p class="meta">${found.length} matching pairs</p><div class="list">${
   found
     .slice(state.page * 20, (state.page + 1) * 20)
     .map(
       ([a, b, v]) =>
         `<div class="item matrix-row">${[a, b].map((id) => `<div><span class="row-ref">${id}</span> ${escape(getClaim(id).label)}<small>${escape(cite(getClaim(id)))}</small></div>`).join("")}<div><span class="badge ${v}">${status(v)}</span></div><button class="mini" data-pair="${a},${b}">Audit pair</button></div>`,
     )
     .join("") || '<p class="review">No matching pairs.</p>'
 }</div>
 <div class="pager"><button class="mini" data-page="-1" ${state.page === 0 ? "disabled" : ""}>Previous</button><span class="hint">Page ${state.page + 1} of ${max}</span><button class="mini" data-page="1" ${state.page >= max - 1 ? "disabled" : ""}>Next</button></div>`;
  }
  function reviewForm() {
    openDialog(
      `<div class="eyebrow">Private review / ${escape(state.a)} × ${escape(state.b)}</div><h2>Assess this pair</h2><form class="review-form" id="assess" data-request="${crypto.randomUUID()}"><div class="control"><label for="who">Reviewer name or initials</label><input required maxlength="80" id="who"></div><div class="control"><label for="judgment">Your judgment</label><select id="judgment" required><option value="">Choose a judgment</option>${Object.entries(
        state.cat.titles,
      )
        .map(([k, v]) => option(k, v, ""))
        .join(
          "",
        )}</select></div><div class="control"><label for="why">Rationale and source location</label><textarea id="why" required minlength="4" maxlength="2000" placeholder="Which measurement definition or paper detail decided the comparison?"></textarea></div><p class="hint">Saved to the local review ledger with the engine version’s judgment. The ledger records whether the result was hidden at submission.</p><p class="error" role="alert"></p><button class="button primary">Save assessment</button></form>`,
    );
  }
  async function ledger(req) {
    const rows = await api("/api/reviews");
    if (req !== state.request) return;
    state.ledger = rows;
    const latest = new Map();
    for (const r of rows) {
      const k = JSON.stringify([r.record_hash, r.reviewer]);
      if (!latest.has(k)) latest.set(k, r);
    }
    const masked = [...latest.values()].filter((r) => r.blinded);
    const disagree = masked.filter(
      (r) => r.engine_result === "direct" && r.decision !== "direct",
    ).length;
    root.innerHTML =
      mast(
        "Review ledger",
        "A chronological record of local scientific assessments. Each entry preserves its rationale and the engine judgment at the time of review.",
        rows.length ? button("reviews-export", "Export ledger ↓") : "",
      ) +
      `<div class="panel"><div class="panel-label">Review coverage</div><p>${rows.length} assessments · ${masked.length} latest masked assessments · ${disagree} masked objections to a direct comparison</p><p class="hint">Coverage counts the latest assessment per reviewer and record pair. Masking describes the screen at submission. Independent validation requires a separately assigned review set.</p></div><p class="meta">Most recent first</p><div class="list">${rows.map((r) => `<article class="review"><div class="section-head"><b>${escape(r.pair_key)} · ${escape(r.reviewer)}</b><span class="badge ${r.decision}">${status(r.decision)}</span></div><p>${escape(r.rationale)}</p><small>${escape(r.created)} · ${r.blinded ? "Result hidden" : "Result visible"} · Engine ${escape(r.engine_version)} · ${status(r.engine_result)}</small><button class="textbtn" data-historical="${r.review_id}">Download reviewed packet</button></article>`).join("") || '<p class="review">No assessments yet. Choose a pair at the audit desk to record the first one.</p>'}</div>`;
  }
  function download(name, content, type) {
    const blob = new Blob([content], { type });
    const u = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = u;
    a.download = name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 1000);
  }
  function exportAudit() {
    const p = state.packet;
    openDialog(
      `<div class="eyebrow">Local export</div><h2>Export this audit</h2><p>The replay packet contains both evidence records, source citations, every rule result and a SHA-256 checksum. The reading copy gives the same decision in plain text.</p><p class="hint code">${escape(state.a)} × ${escape(state.b)} · v${escape(p.engine)}</p><div class="button-row">${button("json", "Save replay packet", "primary")}${button("txt", "Save reading copy")}</div>`,
    );
  }
  function readingCopy(p) {
    const r = p.result;
    return [
      `RNA–LNP measurement audit`,
      `${r.title}. ${r.summary}`,
      `Engine ${p.engine} · Catalog ${p.catalog_version}`,
      ...p.claims.map((c, i) => {
        const m = metric(c);
        return `Claim ${i ? "B" : "A"} · ${c.id}\n\n${c.label} — ${getClaim(c.id).display}\n\n${m.numerator} / ${m.denominator}.\n\n${c.note}\n\n${cite(c)}. ${paper(c).title}. ${c.locator}. ${paper(c).url}`;
      }),
      "Decision trace",
      ...r.trace.map(
        (x) => `- ${x.code} · ${x.dimension} (${x.state}). ${x.reason}`,
      ),
      r.transformed
        ? "RNA-positive scale: " +
          r.normalized.map((x) => x.display).join(" and ")
        : "",
      r.delta === null
        ? "Point difference withheld."
        : `B minus A: ${r.delta} ${r.delta_unit}.`,
      r.shared_group
        ? "The same source-defined population underlies these measurements."
        : "",
      `Packet SHA-256: ${p.sha256}`,
    ]
      .filter(Boolean)
      .join("\n\n");
  }
  function curate() {
    openDialog(
      '<div class="eyebrow">Local curation</div><h2>Add a measurement</h2><p>Record what the source measured. Leave unknown method and sample-stage fields open for review.</p>',
    );
    modal.append(window.buildCurationForm(state.cat, getClaim(state.a).paper));
  }
  let witnessRequest = 0;
  async function renderWitness(count) {
    const seq = ++witnessRequest;
    const data = await api(
      "/api/witness?occupied=" + encodeURIComponent(count),
    );
    if (seq !== witnessRequest || !$("#bins")) return;
    $("#bound-value").textContent = count + "%";
    $("#bins").innerHTML = facts([
      [
        "Bulk RNA fraction",
        data.enclosed + " / " + data.total + " = " + data.bulk_percent + "%",
      ],
      [
        "Particle occupancy",
        data.occupied +
          " / " +
          data.particles +
          " = " +
          data.occupancy_percent +
          "%",
      ],
      [
        "One possible accounting",
        data.histogram
          .map(
            ([u, n]) =>
              n +
              " particle" +
              (n === 1 ? "" : "s") +
              " with " +
              u +
              " RNA units",
          )
          .join(" · "),
      ],
    ]);
  }
  function witnessDialog() {
    openDialog(
      '<div class="eyebrow">Denominator model</div><h2>What can bulk RNA tell you?</h2><p>Imagine 100 counted particles and 1,000 equal-mass RNA units. Exactly 900 units are enclosed. Change the number of occupied particles while keeping that bulk measurement fixed.</p><label class="field-label" for="occupancy">Occupied particles / 100</label><div class="slider"><input id="occupancy" type="range" min="1" max="100" value="23"><output id="bound-value" for="occupancy">23%</output></div><div id="bins" aria-live="polite"></div><p class="hint">This mathematical example assumes no limit on units per particle. Every occupancy from 1% to 100% fits the same 90% bulk measurement. The counts are illustrative and do not come from a paper.</p>',
    );
    renderWitness(23).catch(fail);
  }
  function setHash() {
    history.replaceState(
      null,
      "",
      "#" +
        (state.view === "audit" ? `audit/${state.a}/${state.b}` : state.view),
    );
  }
  async function show(view = state.view) {
    if (view !== state.view) {
      state.filter = "";
      state.page = 0;
    }
    state.view = view;
    setHash();
    const req = ++state.request;
    document.querySelectorAll("[data-view]").forEach((el) => {
      if (el.dataset.view === view) el.setAttribute("aria-current", "page");
      else el.removeAttribute("aria-current");
    });
    if (view === "library") lib();
    else if (view === "matrix") await atlas(req);
    else if (view === "reviews") await ledger(req);
    else await desk(req);
  }
  function searchRender() {
    const pos = $("#search").selectionStart;
    const p = show();
    p.then(() => {
      if ($("#search")) {
        $("#search").focus();
        $("#search").setSelectionRange(pos, pos);
      }
    }).catch(fail);
  }
  function fail(e) {
    notify(e.message || String(e));
  }
  document.addEventListener("input", (e) => {
    if (e.target.id === "occupancy") {
      renderWitness(Number(e.target.value)).catch(fail);
      return;
    }
    if (e.target.id === "search") {
      state.filter = e.target.value;
      state.page = 0;
      searchRender();
    }
  });
  document.addEventListener("change", (e) => {
    const el = e.target;
    if (el.dataset.side) state[el.dataset.side] = el.value;
    else if (el.id === "case" && el.value !== "") {
      [, state.a, state.b] = state.cat.cases[Number(el.value)];
    } else if (el.id === "mask") state.masking = el.checked;
    else if (el.id === "family") state.family = el.value;
    else return;
    show().catch(fail);
  });
  document.addEventListener("click", async (e) => {
    const el = e.target.closest("button");
    if (!el) return;
    const d = el.dataset;
    try {
      if (d.historical) {
        const p = await api(
          "/api/review-packet?id=" + encodeURIComponent(d.historical),
          null,
          true,
        );
        download(
          "review-" + d.historical + ".audit.json",
          p,
          "application/json",
        );
        return;
      }
      if (d.view) {
        await show(d.view);
        return;
      }
      if (d.detail) {
        details(getClaim(d.detail));
        return;
      }
      if (d.pick) {
        if (state[d.pick === "a" ? "b" : "a"] === d.id) {
          state[d.pick === "a" ? "b" : "a"] = state[d.pick];
        }
        state[d.pick] = d.id;
        dlg.close();
        await show("audit");
        return;
      }
      if (d.pair) {
        [state.a, state.b] = d.pair.split(",");
        await show("audit");
        window.scrollTo(0, 0);
        return;
      }
      if (d.verdict !== undefined) {
        state.verdict = d.verdict;
        state.page = 0;
        await show();
        return;
      }
      if (d.page) {
        state.page += Number(d.page);
        await show();
        return;
      }
      switch (d.action) {
        case "export":
          if (state.masking) {
            notify("Reveal the judgment to export an engine report.");
            return;
          }
          exportAudit();
          break;
        case "json":
          download(
            `${state.a}-${state.b}.audit.json`,
            state.rawPacket,
            "application/json",
          );
          dlg.close();
          break;
        case "txt":
          download(
            `${state.a}-${state.b}.txt`,
            readingCopy(state.packet),
            "text/plain",
          );
          dlg.close();
          break;
        case "validation": {
          const state = await api("/api/validation");
          const controls = state.ready
            ? '<p><a href="/packets/A" download="reviewer-A.html">Download reviewer A</a> / <a href="/packets/B" download="reviewer-B.html">Download reviewer B</a></p>'
            : '<p>Prepare the two packets from the repository folder with python blind_review.py prepare.</p>';
          openDialog('<h2>Independent validation study</h2><p>Each scientist receives the same 22 source-linked pairs in a separate offline file. The engine decisions are frozen before review. Send each scientist only their assigned file.</p>' + controls + '<p>Reviewers can save and resume drafts. After both final returns arrive, run python blind_review.py score reviewer-A-final.json reviewer-B-final.json. The private report lists agreement, direct-comparison errors and pairs requiring adjudication.</p>');
          break;
        }
        case "witness":
          witnessDialog();
          break;
        case "review":
          reviewForm();
          break;
        case "curate":
          curate();
          break;
        case "reviews-export":
          download(
            "triloom-review-ledger.json",
            JSON.stringify(state.ledger, null, 2),
            "application/json",
          );
          break;
      }
    } catch (err) {
      fail(err);
    }
  });
  document.addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const btn = form.querySelector("button");
    if (!btn) return;
    btn.disabled = true;
    try {
      if (form.id === "assess") {
        await api("/api/reviews", {
          a: state.a,
          b: state.b,
          reviewer: $("#who").value,
          rationale: $("#why").value,
          decision: $("#judgment").value,
          blinded: state.masking,
          request_id: form.dataset.request,
        });
        dlg.close();
        notify("Assessment saved to the local ledger.");
      }
      if (form.getAttribute("id") === "curation") {
        const record = window.readCurationForm(form, state.cat);
        await api("/api/claims", record);
        await catalog();
        state.filter = record.claim.id;
        state.family = "";
        dlg.close();
        await show("library");
        notify("Measurement saved locally.");
      }
    } catch (err) {
      form.querySelector(".error").textContent = err.message;
    } finally {
      btn.disabled = false;
    }
  });
  async function init() {
    await catalog();
    if (!getClaim(state.a) || !getClaim(state.b)) {
      [state.a, state.b] = state.cat.claims.slice(0, 2).map((c) => c.id);
    }
    const [view, a, b] = location.hash.slice(1).split("/");
    if (a !== b && state.claims.has(a) && state.claims.has(b)) {
      state.a = a;
      state.b = b;
    }
    await show(
      ["audit", "matrix", "library", "reviews"].includes(view) ? view : "audit",
    );
  }
  init().catch((e) => {
    root.textContent = "The local workspace could not open. " + e.message;
  });
})();
