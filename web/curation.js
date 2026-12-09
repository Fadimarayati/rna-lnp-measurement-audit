"use strict";
window.buildCurationForm = (cat, defaultPaper) => {
  const el = (tag, props = {}) =>
    Object.assign(document.createElement(tag), props);
  const form = el("form", { id: "curation", className: "review-form" });
  const addField = (parent, key, title, opts = {}) => {
    const wrap = el("div", {
      className: "control" + (opts.wide ? " wide" : ""),
    });
    const id = "field-" + key;
    const choice = opts.choices;
    const control = el(
      choice ? "select" : opts.multiline ? "textarea" : "input",
      { id, name: key, required: !!opts.required },
    );
    if (choice)
      for (const [value, text] of choice)
        control.append(new Option(text, value));
    if (opts.placeholder) control.placeholder = opts.placeholder;
    if (opts.type) {
      control.type = opts.type;
      if (opts.type === "number") control.step = "any";
    }
    if (opts.value !== undefined) control.value = opts.value;
    wrap.append(el("label", { htmlFor: id, textContent: title }), control);
    parent.append(wrap);
    return control;
  };
  const block = (title) => {
    const set = el("fieldset", { className: "formgrid" });
    set.append(el("legend", { textContent: title }));
    form.append(set);
    return set;
  };
  const source = block("Publication");
  const psel = addField(source, "source", "Source", {
    wide: true,
    choices: [
      ...cat.papers.map((p) => [p.id, `${p.author} (${p.year}) · ${p.title}`]),
      ["new", "Add a publication…"],
    ],
    value: defaultPaper,
  });
  const newPaper = block("New publication");
  newPaper.hidden = true;
  const pfields = [
    ["id", "Source ID"],
    ["author", "Citation authors"],
    ["year", "Publication year"],
    ["journal", "Journal or preprint server"],
    ["title", "Paper title"],
    ["url", "Original HTTPS link"],
    ["doi", "DOI (optional)"],
  ];
  pfields.forEach(([key, title]) =>
    addField(newPaper, "p-" + key, title, {
      wide: ["url", "title"].includes(key),
      type: key === "year" ? "number" : undefined,
    }),
  );
  psel.onchange = () => {
    newPaper.hidden = psel.value !== "new";
    newPaper.disabled = newPaper.hidden;
  };
  const record = block("Reported measurement");
  addField(record, "id", "Unique record ID", {
    required: true,
    placeholder: "e.g. LAB01",
  });
  addField(record, "label", "Measurement label", {
    required: true,
    placeholder: "e.g. RNA-positive particle fraction",
  });
  addField(record, "metric", "Quantity and denominator", {
    required: true,
    wide: true,
    choices: Object.entries(cat.metrics).map(([k, m]) => [
      k,
      `${m.numerator} / ${m.denominator}`,
    ]),
  });
  addField(record, "stat", "Summary statistic", {
    choices: ["estimate", "mean", "mode", "across-sample bound"].map((x) => [
      x,
      x,
    ]),
  });
  const kinds = {
    point: "Point estimate",
    approx: "Approximate value",
    upper_open: "Strict upper bound (<)",
    lower_open: "Strict lower bound (>)",
    model_range: "Bounds from models",
    unextracted: "Figure only / pending",
  };
  const kind = addField(record, "kind", "Form of value", {
    choices: Object.entries(kinds),
  });
  const val = addField(record, "value", "Reported value", {
    type: "number",
    required: true,
  });
  const high = addField(record, "upper", "Second endpoint (model bounds)", {
    type: "number",
  });
  high.disabled = true;
  kind.onchange = () => {
    val.disabled = kind.value === "unextracted";
    val.required = !val.disabled;
    high.disabled = kind.value !== "model_range";
    high.required = !high.disabled;
  };
  addField(record, "spread", "Reported ± value (optional)", { type: "number" });
  addField(record, "spread_type", "Type of ± term", {
    placeholder: "e.g. SD across three batches",
  });
  const context = block("Measurement context");
  for (const [k, title, ph] of [
    ["sample", "Sample or study arm", "Required"],
    [
      "group",
      "Shared observation group",
      "Same ID only for the same source population",
    ],
    ["stage", "Handling stage", "Before / after a named step"],
    ["cargo", "RNA analyte", "e.g. mRNA"],
    ["assay", "Assay", "Method used for this result"],
    [
      "selection",
      "Detection / selection",
      "Which events or material entered the estimate?",
    ],
  ]) {
    addField(context, k, title, { required: k === "sample", placeholder: ph });
  }
  const binary = el("input", {
    type: "checkbox",
    name: "binary",
    id: "field-binary",
  });
  const check = el("label", {
    className: "check wide hint",
    htmlFor: binary.id,
  });
  check.append(binary, " Source confirms two exhaustive particle classes");
  context.append(check);
  const provenance = block("Source trace");
  addField(provenance, "locator", "Table, figure, row or paragraph", {
    required: true,
    wide: true,
  });
  addField(provenance, "note", "What does the source support?", {
    required: true,
    multiline: true,
    wide: true,
  });
  const error = el("p", { className: "error" });
  error.setAttribute("role", "alert");
  form.append(
    error,
    el("button", {
      className: "button primary",
      textContent: "Validate and save locally",
    }),
  );
  return form;
};
window.readCurationForm = (form, cat) => {
  const values = new FormData(form),
    get = (k) => String(values.get(k) || "").trim();
  const p =
    get("source") === "new"
      ? Object.fromEntries(
          ["id", "author", "year", "journal", "title", "url", "doi"].map(
            (k) => [k, k === "year" ? Number(get("p-year")) : get("p-" + k)],
          ),
        )
      : cat.papers.find((p) => p.id === get("source"));
  const keys = [
    "id",
    "label",
    "metric",
    "stat",
    "kind",
    "sample",
    "group",
    "stage",
    "cargo",
    "assay",
    "selection",
    "locator",
    "note",
    "spread_type",
  ];
  const c = Object.fromEntries(keys.map((k) => [k, get(k)]));
  c.paper = p.id;
  c.binary = values.has("binary");
  c.spread = get("spread") === "" ? null : Number(get("spread"));
  c.values =
    c.kind === "unextracted"
      ? []
      : c.kind === "model_range"
        ? [Number(get("value")), Number(get("upper"))]
        : [Number(get("value"))];
  return { paper: p, claim: c };
};
