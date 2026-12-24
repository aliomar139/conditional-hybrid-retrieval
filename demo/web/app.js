"use strict";

const $ = id => document.getElementById(id);
const NAMES = {cascade: "Cascade", fusion: "Full fusion", bm25: "Keywords (BM25)", dense: "Dense (MiniLM)", splade: "SPLADE"};
const STEPS = {bm25: "Keyword search", gate: "Gate", dense: "Dense search", splade: "SPLADE search", fuse: "Combine rankings"};
// Chosen to show four different outcomes at the 95% setting, good and bad.
const EXAMPLES = {
  "Hypoglycemia increases the risk of dementia.": "Keyword search was enough",
  "The availability of safe places to study is effective at decreasing homelessness.": "The neural searches found what keywords missed",
  "Bariatric surgery has a positive impact on mental health.": "The extra searches were not needed",
  "Vitamin D deficiency effects the term of delivery.": "Stopping early ranked the evidence lower",
};
const GAIN_MAX = 0.2; // Right edge of the gate scale. Larger gains are pinned there.

const state = {live: false, data: null, current: null, target: "95", method: "cascade"};

function el(tag, options = {}, ...children) {
  const {data, ...properties} = options;
  const node = Object.assign(document.createElement(tag), properties);
  Object.assign(node.dataset, data);
  node.append(...children);
  return node;
}

const ms = value => `${value < 10 ? value.toFixed(1) : Math.round(value)} ms`;
const percent = value => `${(100 * value).toFixed(1)}%`;
const limit = () => state.data.thresholds[state.target];
const escalates = claim => claim.gain > limit();
const fusionTime = t => t.bm25 + t.dense + t.splade + t.fuse;
const cascadeTime = claim => claim.times.bm25 + claim.times.gate +
  (escalates(claim) ? claim.times.dense + claim.times.splade + claim.times.fuse : 0);
const source = method => method === "cascade" ? (escalates(state.current) ? "fusion" : "bm25") : method;

/* ---------- Choosing a claim ---------- */

const words = text => text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];

function matching(text) {
  const wanted = words(text);
  if (!wanted.length) return Object.keys(EXAMPLES).map(q => state.data.claims.find(c => c.query === q)).filter(Boolean);
  return state.data.claims
    .map(claim => {
      const have = words(claim.query);
      return {claim, hits: wanted.filter(w => have.some(h => h.startsWith(w))).length};
    })
    .filter(item => item.hits)
    .sort((a, b) => b.hits - a.hits)
    .slice(0, 5)
    .map(item => item.claim);
}

function listMatches(text) {
  const found = matching(text), examples = !words(text).length;
  $("matches").replaceChildren(...found.map(claim => {
    const button = el("button", {type: "button", textContent: claim.query});
    button.addEventListener("click", () => { $("query").value = claim.query; show(claim); });
    if (examples) button.append(el("small", {textContent: EXAMPLES[claim.query]}));
    return el("li", {}, button);
  }));
  return found;
}

async function search(event) {
  event.preventDefault();
  const text = $("query").value.trim();
  $("message").textContent = "";
  const recorded = state.data.claims.find(c => c.query.toLowerCase() === text.toLowerCase());
  if (!state.live) {
    if (recorded) return show(recorded);
    const found = listMatches(text);
    $("message").textContent = !text ? "Type a word, or pick one of the claims above."
      : found.length ? "This page has recorded results only. Pick one of the matching claims above."
      : "No recorded claim uses those words. Try cancer, diabetes or vitamin.";
    return;
  }
  const button = event.target.querySelector("button");
  button.disabled = true;
  try {
    const response = await fetch("api/search", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({query: text}),
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof body.detail === "string" ? body.detail : "The search failed. Try other words, or restart the server.");
    // The judged abstracts are known only for the test claims.
    if (recorded) {
      body.relevant = recorded.relevant;
      for (const id of Object.keys(recorded.relevant)) body.documents[id] ??= state.data.documents[id];
    }
    show(body);
  } catch (error) {
    $("message").textContent = error instanceof TypeError ? "The demo server did not answer. Check that it is still running." : error.message;
  } finally {
    button.disabled = false;
  }
}

/* ---------- One result ---------- */

function show(claim) {
  state.current = claim;
  state.method = "cascade";
  $("message").textContent = "";
  $("matches").replaceChildren();
  $("hint").textContent = state.live ? "Type anything else to search again." : "Type a word to find another of the 300 test claims.";
  $("result").hidden = false;
  document.querySelector("#methods input").checked = true;
  render();
  $("verdict").focus({preventScroll: true});
  $("result").scrollIntoView({behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth"});
}

function render() {
  if (!state.current) return;
  renderDecision();
  renderGate();
  renderTimeline();
  renderJudged();
  renderRanking();
}

function renderDecision() {
  const claim = state.current, up = escalates(claim);
  document.querySelector(".decision").dataset.route = up ? "go" : "stop";
  $("claim").textContent = claim.query;
  $("verdict").textContent = up ? "Ran the neural searches too" : "Stopped after keyword search";
  const saved = fusionTime(claim.times) - cascadeTime(claim);
  const first = up
    ? "The gate expected the neural searches to find enough extra documents to be worth the time."
    : `The gate expected little from the neural searches, so it skipped them and saved ${ms(saved)}.`;
  const none = claim.no_keyword_match ? " None of these words appear in the collection, so the keyword ranking means nothing here." : "";
  $("reason").textContent = first + none;
}

function renderGate() {
  const claim = state.current, up = escalates(claim);
  const at = value => `${100 * Math.min(1, value / GAIN_MAX)}%`;
  // Keeps a label inside the scale near either end.
  const label = (kind, value, text) => {
    const share = Math.min(1, value / GAIN_MAX);
    const node = el("div", {className: `label ${kind}`, textContent: text});
    node.style.left = `${100 * share}%`;
    node.style.transform = `translateX(-${share < .2 ? 0 : share > .8 ? 100 : 50}%)`;
    return node;
  };
  const place = (className, value) => {
    const node = el("div", {className});
    node.style.left = at(value);
    return node;
  };
  const stop = el("div", {className: "zone stop", textContent: "Stop here"});
  stop.style.cssText = `left:0;width:${at(limit())}`;
  const go = el("div", {className: "zone go", textContent: "Keep searching"});
  go.style.cssText = `left:${at(limit())};right:0`;
  const others = Object.values(state.data.thresholds).filter(v => v !== limit()).map(v => place("bar other", v));
  $("gate").replaceChildren(stop, go, ...others, place("bar", limit()), place("needle", claim.gain),
    label("gain", claim.gain, `Predicted gain ${claim.gain.toFixed(3)}`),
    label("limit", limit(), `Limit ${limit().toFixed(3)}`));
  $("gate").setAttribute("aria-label",
    `Predicted recall gain ${claim.gain.toFixed(3)} is ${up ? "above" : "at or below"} the limit of ${limit().toFixed(3)}.`);
}

function renderTimeline() {
  const claim = state.current, up = escalates(claim);
  const longest = Math.max(...Object.values(claim.times));
  $("timeline").replaceChildren(...Object.entries(STEPS).map(([step, name]) => {
    const skipped = !up && ["dense", "splade", "fuse"].includes(step);
    const fill = el("div", {className: "fill"});
    fill.style.width = `${100 * claim.times[step] / longest}%`;
    return el("div", {className: skipped ? "step skipped" : "step"},
      el("span", {textContent: name}),
      el("div", {className: "track"}, fill),
      el("span", {className: "ms", textContent: skipped ? `skipped, ${ms(claim.times[step])}` : ms(claim.times[step])}));
  }));
  $("timenote").textContent = `Cascade ${ms(cascadeTime(claim))}, full fusion ${ms(fusionTime(claim.times))}. ` +
    "To make this comparison the demo runs every search, then counts only the steps the cascade needs.";
}

function renderJudged() {
  const claim = state.current;
  if (!claim.relevant) {
    $("judged").replaceChildren(el("p", {className: "prose", textContent:
      "This is your own query, so there is no answer key to score it against. Compare the rankings yourself."}));
    return;
  }
  const ids = Object.keys(claim.relevant), several = ids.length > 1;
  const head = el("tr", {}, el("th", {scope: "col", textContent: "Search"}), el("th", {scope: "col", className: "n", textContent: "Time"}),
    el("th", {scope: "col", className: "n", textContent: several ? "Found in top 100" : "Rank of the abstract"}));
  const time = {cascade: cascadeTime(claim), fusion: fusionTime(claim.times), bm25: claim.times.bm25, dense: claim.times.dense, splade: claim.times.splade};
  const rows = Object.keys(NAMES).map(method => {
    const ranks = ids.map(id => claim.relevant[id][source(method)]);
    const found = ranks.filter(Boolean).length;
    const text = several ? `${found} of ${ids.length}` : ranks[0] ?? "not in top 100";
    return el("tr", {className: method === "cascade" ? "on" : ""}, el("th", {scope: "row", textContent: NAMES[method]}),
      el("td", {className: "n", textContent: ms(time[method])}), el("td", {className: "n", textContent: text}));
  });
  $("judged").replaceChildren(
    el("p", {className: "prose", textContent: several
      ? `SciFact's annotators marked ${ids.length} abstracts as evidence for or against this claim.`
      : "SciFact's annotators marked one abstract as evidence for or against this claim."}),
    el("div", {className: "scroll"}, el("table", {}, el("thead", {}, head), el("tbody", {}, ...rows))));
}

function renderRanking() {
  const claim = state.current;
  $("ranking").replaceChildren(...claim.rankings[source(state.method)].map((id, index) => {
    const doc = (claim.documents || state.data.documents)[id];
    const body = el("div", {}, el("h3", {textContent: doc.title}));
    if (claim.relevant && id in claim.relevant) body.append(el("p", {className: "judged", textContent: "Marked as evidence for this claim"}));
    body.append(el("p", {textContent: doc.text}));
    return el("li", {}, el("span", {className: "rank", textContent: index + 1}), body);
  }));
}

/* ---------- All 300 claims ---------- */

const cascadeKeys = () => Object.keys(state.data.thresholds).map(key => `cascade${key}`);
const label = key => key.startsWith("cascade") ? `Cascade, ${key.slice(7)}% aim` : NAMES[key];

function renderOverall() {
  const s = state.data.summary, c = s.cascade95;
  $("overall").hidden = false;
  $("overall-text").textContent =
    `At the 95% aim the cascade found ${percent(c.recall)} of the marked abstracts in ${ms(c.ms)} on average, against ` +
    `${percent(s.fusion.recall)} in ${ms(s.fusion.ms)} for full fusion. It stopped early on ${c.exits} of 300 claims. ` +
    `It is not the best choice for every goal: dense search alone took ${ms(s.dense.ms)} and found ${percent(s.dense.recall)}.`;
  $("chart-note").textContent = `Up and to the left is better. The vertical scale starts at 85%. Recall@100 and mean time per query, recorded on one CPU without a GPU, median of ${state.data.repeats} runs.`;
  const row = key => el("tr", {className: key === `cascade${state.target}` ? "on" : "", data: {key}},
    el("th", {scope: "row", textContent: label(key)}),
    el("td", {className: "n", textContent: percent(s[key].recall)}),
    el("td", {className: "n", textContent: ms(s[key].ms)}),
    el("td", {className: "n", textContent: s[key].exits ?? ""}));
  $("summary").replaceChildren(
    el("thead", {}, el("tr", {}, el("th", {scope: "col", textContent: "Search"}), el("th", {scope: "col", className: "n", textContent: "Recall@100"}),
      el("th", {scope: "col", className: "n", textContent: "Mean time"}), el("th", {scope: "col", className: "n", textContent: "Stopped early"}))),
    el("tbody", {}, ...["fusion", ...cascadeKeys().reverse(), "splade", "dense", "bm25"].map(row)));
  renderChart();
}

function renderChart() {
  const s = state.data.summary, width = Math.max(320, $("chart").clientWidth), small = width < 560;
  const height = small ? 340 : 380, box = {l: 44, r: 16, t: 28, b: 44};
  const top = Math.ceil(Math.max(...Object.values(s).map(p => p.ms)) / 25) * 25;
  const x = v => box.l + v / top * (width - box.l - box.r);
  const y = v => box.t + (1 - v) / .15 * (height - box.t - box.b);
  const svg = (tag, attributes, text) => {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const root = svg("svg", {viewBox: `0 0 ${width} ${height}`, role: "img",
    "aria-label": "Recall against mean time for every method. The same numbers are in the table below."});
  for (const v of [.85, .9, .95, 1]) root.append(
    svg("line", {class: "grid", x1: box.l, x2: width - box.r, y1: y(v), y2: y(v)}),
    svg("text", {class: "axis", x: box.l - 8, y: y(v) + 5, "text-anchor": "end"}, `${Math.round(100 * v)}%`));
  const ticks = small ? 50 : 25;
  for (let v = 0; v <= top; v += ticks) root.append(
    svg("text", {class: "axis", x: x(v), y: height - box.b + 22, "text-anchor": "middle"}, v));
  root.append(svg("text", {class: "axis", x: 0, y: 14}, "Recall@100"),
    svg("text", {class: "axis", x: width - box.r, y: height - 2, "text-anchor": "end"}, "Mean time per query, ms"));
  const line = cascadeKeys().map(key => `${x(s[key].ms)},${y(s[key].recall)}`).join(" ");
  root.append(svg("polyline", {class: "path", points: line}));
  const names = {fusion: ["Full fusion", -12, "end"], bm25: ["Keywords", 5, "right"], dense: ["Dense", 5, "right"], splade: ["SPLADE", 24, "middle"], cascade90: ["Cascade", 5, "left"]};
  for (const [key, point] of Object.entries(s)) {
    const cx = x(point.ms), cy = y(point.recall);
    root.append(svg("circle", {class: key.startsWith("cascade") ? "dot cascade" : "dot", cx, cy, r: 7}));
    if (names[key]) {
      const [text, dy, side] = names[key];
      root.append(side === "right" ? svg("text", {x: cx + 13, y: cy + dy}, text)
        : side === "left" ? svg("text", {x: cx - 13, y: cy + dy, "text-anchor": "end"}, text)
        : side === "end" ? svg("text", {x: Math.min(cx + 7, width), y: cy + dy, "text-anchor": "end"}, text)
        : svg("text", {x: cx, y: cy + dy, "text-anchor": "middle"}, text));
    }
    const hit = svg("circle", {class: "hit", cx, cy, r: 14});
    hit.append(svg("title", {}, `${label(key)}: ${percent(point.recall)} in ${ms(point.ms)}`));
    root.append(hit);
  }
  $("chart").replaceChildren(root);
}

/* ---------- Start ---------- */

function radios(id, options, selected, change) {
  for (const [value, text] of options) {
    const input = el("input", {type: "radio", name: id, value, checked: value === selected});
    input.addEventListener("change", () => change(value));
    $(id).append(el("label", {}, input, el("span", {textContent: text})));
  }
}

async function load(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path);
  return response.json();
}

async function start() {
  $("hint").textContent = "Loading the claims.";
  try {
    const [mode, data] = await Promise.all([load("mode.json"), load("recorded.json")]);
    state.live = mode.live;
    state.data = data;
  } catch {
    $("hint").textContent = "";
    $("message").textContent = "The demo data did not load. Reload the page to try again.";
    return;
  }
  $("hint").textContent = state.live
    ? "Live: type anything, or start with one of these test claims."
    : "Recorded results from real runs. Type a word to find one of 300 test claims, or start with one of these.";
  radios("targets", Object.keys(state.data.thresholds).map(key => [key, `${key}%`]), state.target, value => {
    state.target = value;
    render();
    for (const row of $("summary").querySelectorAll("tr[data-key]")) row.classList.toggle("on", row.dataset.key === `cascade${value}`);
  });
  radios("methods", Object.entries(NAMES), state.method, value => { state.method = value; renderRanking(); });
  $("search").addEventListener("submit", search);
  $("query").addEventListener("input", () => { $("message").textContent = ""; listMatches($("query").value); });
  listMatches("");
  renderOverall();
  let timer;
  addEventListener("resize", () => { clearTimeout(timer); timer = setTimeout(renderChart, 100); });
}

start();
