/**
 * Every number the deck puts on a slide, read from results/*.csv.
 *
 * Nothing here is typed. The report has the same rule for the same reason: a
 * hand-typed figure goes stale silently, and it already did once -- a slide
 * said "49 decisions" the moment a fiftieth was logged. If a notebook changes a
 * result, rebuilding the deck moves the slide with it.
 *
 * Replaces the narrower decisions.js, which only counted the log.
 */

const fs = require("fs");
const path = require("path");

const RESULTS = path.join(__dirname, "..", "results");

// ---------------------------------------------------------------------------
// CSV
// ---------------------------------------------------------------------------
// A real parser rather than split(","): these files have quoted fields that
// contain commas *and* newlines -- phase4_concept_drift.csv has a header
// spanning two lines, and the decision log's reason column holds prose.
function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = "";
  let inQuotes = false;

  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (inQuotes) {
      if (ch === '"') {
        if (text[i + 1] === '"') { field += '"'; i++; }   // escaped quote
        else inQuotes = false;
      } else field += ch;
      continue;
    }
    if (ch === '"') inQuotes = true;
    else if (ch === ",") { row.push(field); field = ""; }
    else if (ch === "\n") { row.push(field); rows.push(row); row = []; field = ""; }
    else if (ch !== "\r") field += ch;
  }
  if (field.length || row.length) { row.push(field); rows.push(row); }
  return rows.filter((r) => r.length > 1 || (r[0] || "").trim() !== "");
}

/** Read a results CSV as an array of objects keyed by header. */
function table(name) {
  const file = path.join(RESULTS, name);
  if (!fs.existsSync(file)) throw new Error(`facts: missing ${name}`);
  const rows = parseCsv(fs.readFileSync(file, "utf8"));
  const head = rows[0].map((h) => h.trim().replace(/\s+/g, " "));
  return rows.slice(1).map((r) =>
    Object.fromEntries(head.map((h, i) => [h, (r[i] ?? "").trim()])));
}

const num = (v) => (v === "" || v === undefined ? NaN : Number(v));
const pretty = (b) => b.replace(/_/g, " ");

function extremum(rows, column, pick) {
  const valid = rows.filter((r) => Number.isFinite(num(r[column])));
  return valid.reduce((a, b) =>
    (pick === "max" ? num(b[column]) > num(a[column]) : num(b[column]) < num(a[column]))
      ? b : a);
}

// ---------------------------------------------------------------------------
// The facts
// ---------------------------------------------------------------------------
const headline = table("phase5_headline.csv");
const quality = table("phase1_data_quality.csv");
const published = table("phase5_published_comparison.csv");
const contribution = table("phase4_occupancy_contribution.csv");
const pooled = table("phase6_pooled_answer.csv");
const decomposition = table("phase8_waste_decomposition.csv");
const drift = table("phase4_concept_drift.csv");
const baseLoad = table("phase5_base_load.csv");
const modelScores = table("phase4_model_scores.csv");
const coverage9 = table("phase9_coverage.csv");
const scores9 = [...table("phase9_forecast_scores.csv"), ...table("phase9_baselines.csv")];

const RATIO = "intensity ratio";
const ratioRows = headline.filter((r) => Number.isFinite(num(r[RATIO])));
const worst = extremum(ratioRows, RATIO, "max");
const best = extremum(ratioRows, RATIO, "min");
const lecture = quality.find((r) => r.building === "Lecture");
const byBuilding = (rows, b) => rows.find((r) => r.building === b);
const pooledRow = (fragment) => pooled.find((r) => r.comparison.includes(fragment));

const identifiable = decomposition.filter((r) => r.identifiable === "True");
const notIdentifiable = decomposition
  .filter((r) => r.identifiable !== "True")
  .map((r) => pretty(r.building));

const growth = drift
  .filter((r) => r.building !== "Lecture")
  .map((r) => num(r["growth 2014-2017 %"]))
  .filter(Number.isFinite);

// Phase 9: the zero-inflation range across the buildings that can be scored.
const scorable9 = coverage9.filter(
  (r) => Number.isFinite(num(r.zero_waste_day_pct)) && num(r.zero_waste_day_pct) < 100);
const zeroShares = scorable9.map((r) => num(r.zero_waste_day_pct));
const selected9 = [...new Set(coverage9.map((r) => r.selected_model).filter(Boolean))];
const degenerate9 = coverage9
  .filter((r) => num(r.zero_waste_day_pct) === 100)
  .map((r) => pretty(r.building));

/** Test *functions* defined. pytest collects more cases than this,
 *  because some are parametrized -- so the slide says "test functions"
 *  and cannot overstate the suite. */
function countTests() {
  const dir = path.join(__dirname, "..", "tests");
  return fs.readdirSync(dir)
    .filter((f) => f.startsWith("test_") && f.endsWith(".py"))
    .reduce((total, f) => total +
      (fs.readFileSync(path.join(dir, f), "utf8").match(/^def test_/gm) || []).length, 0);
}

function countDecisions() {
  return parseCsv(fs.readFileSync(path.join(RESULTS, "decision_log.csv"), "utf8")).length - 1;
}

const FACTS = {
  // RQ1
  ratioMinPct: Math.round(100 * num(best[RATIO])),
  ratioMaxPct: Math.round(100 * num(worst[RATIO])),
  worstBuilding: pretty(worst.building),
  bestBuilding: pretty(best.building),
  worstRatioPct: Math.round(100 * num(worst[RATIO])),
  bestRatioPct: Math.round(100 * num(best[RATIO])),

  // Data quality
  lectureUsablePct: num(lecture["usable %"]),
  lectureMeterOffHours: Math.round(num(lecture["meter-off hours"])),
  buildings: headline.length,

  // External check
  academicOohPct: num(byBuilding(published, "Academic")["out-of-hours share % (clock rule)"]),
  libraryOohPct: num(byBuilding(published, "Library")["out-of-hours share % (clock rule)"]),

  // RQ2
  occupancyR2Gain: contribution.reduce((s, r) => s + num(r["R2 gain from occupancy"]), 0)
    / contribution.length,
  academicModels: modelScores
    .filter((r) => r.building === "Academic")
    .map((r) => ({ model: r.model, mae: num(r["test MAE kW"]), r2: num(r["test R2"]) })),

  // RQ3
  fixedDiff: num(pooledRow("fixed threshold")["difference (O - T)"]),
  matchedDiff: num(pooledRow("matched alert budget")["difference (O - T)"]),
  recallDiff: num(pooledRow("waste events noticed")["difference (O - T)"]),
  rocT: num(pooled.find((r) => r.metric.includes("ROC"))["detector T"]),
  rocO: num(pooled.find((r) => r.metric.includes("ROC"))["detector O"]),

  // Phase 8
  coolingLoPct: Math.min(...identifiable.map((r) => num(r.weather_share_pct))),
  coolingHiPct: Math.max(...identifiable.map((r) => num(r.weather_share_pct))),
  notIdentifiable,

  // Phase 9
  zeroLoPct: Math.round(Math.min(...zeroShares)),
  zeroHiPct: Math.round(Math.max(...zeroShares)),
  selectedModels: selected9,
  degenerate9,
  forecastRows: ["Academic", "Boys_Hostel", "Girls_Hostel", "Mess", "Library"].map((b) => {
    const pick = (m) => {
      const row = scores9.find((r) => r.building === b && r.model === m);
      return row ? num(row.mae_kwh) : NaN;
    };
    return {
      building: pretty(b),
      persistence: pick("Persistence"),
      ridge: pick("Ridge"),
      forest: pick("Random forest"),
      zeroPct: Math.round(num(byBuilding(coverage9, b).zero_waste_day_pct)),
    };
  }),

  // Found without looking
  growthLoPct: Math.round(Math.min(...growth)),
  growthHiPct: Math.round(Math.max(...growth)),

  // Second route to the base load
  baseLoadMaxDiffPct: Math.max(...baseLoad.map((r) => Math.abs(num(r["difference %"])))),

  // Process
  decisions: countDecisions(),
  testFunctions: countTests(),
  figures: fs.readdirSync(path.join(__dirname, "..", "figures"))
    .filter((f) => f.endsWith(".png")).length,
  resultTables: fs.readdirSync(RESULTS).filter((f) => f.endsWith(".csv")).length,
};

module.exports = { FACTS, table, parseCsv, countDecisions, DECISIONS: FACTS.decisions };
