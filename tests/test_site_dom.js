/* End-to-end smoke test for the built site's search UI.
 *
 * Runs the ACTUAL built pages (site/index.html and site/zh/index.html) in jsdom,
 * with their real scripts loaded from disk, then drives the DOM the way a user
 * would: types in the top-bar box and in the paper filter, and inspects what got
 * rendered. This is the check that catches wiring mistakes the pure-function
 * test cannot see — a missing element, a script that throws on load, a render
 * that aborts before the search box is wired.
 *
 * It runs in CI (validate.yml installs jsdom into a scratch prefix first),
 * because the P0 audit found the rendered pages were otherwise untested:
 * a syntax error in a page script, or a pointer-capture regression that
 * swallows card-link clicks, shipped green. Run it by hand before pushing
 * anything that touches web/:
 *
 *     python scripts/build_site.py
 *     npm install --prefix "$(mktemp -d)" jsdom      # or any scratch dir
 *     NODE_PATH=<that dir>/node_modules node tests/test_site_dom.js
 *
 * (Install jsdom into a scratch or isolated prefix, never into your home
 * directory — npm without --prefix writes to ~/node_modules, which is where
 * editor tooling such as vue-language-server and pyright lives.)
 */
"use strict";

const fs = require("fs");
const path = require("path");

let JSDOM, VirtualConsole;
try {
  ({ JSDOM, VirtualConsole } = require("jsdom"));
} catch (e) {
  console.error("jsdom is not installed (this test is local-only, by design).\n" +
    "Install it into a scratch prefix, then point NODE_PATH at it:\n" +
    "  npm install --prefix /tmp/ct-test jsdom\n" +
    "  NODE_PATH=/tmp/ct-test/node_modules node tests/test_site_dom.js");
  process.exit(2);
}

const REPO = path.resolve(__dirname, "..");
const SITE = path.join(REPO, "site");

if (!fs.existsSync(path.join(SITE, "index.html"))) {
  console.error("site/index.html is missing — build the site first:\n" +
    "  python scripts/build_site.py");
  process.exit(2);
}

let pass = 0;
const failures = [];
function ok(name, cond, detail) {
  if (cond) { pass++; console.log("  ✓ " + name + (detail ? "  (" + detail + ")" : "")); return; }
  failures.push(name + (detail ? "  → " + detail : ""));
  console.log("  ✗ " + name + (detail ? "  (" + detail + ")" : ""));
}
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

/* The homepage payload is external now (home.json, P1 slimming): jsdom has
   no file:// fetch, so serve the built file from disk — the same bytes a
   static host would return. */
function stubHomeFetch(rel) {
  return (window) => {
    window.fetch = (url) => {
      const clean = String(url).split("?")[0];
      if (!/(^|\/)home\.json$/.test(clean)) {
        return Promise.reject(new Error("unstubbed fetch: " + url));
      }
      const file = path.join(SITE, path.dirname(rel), "home.json");
      const body = fs.readFileSync(file, "utf8");
      return Promise.resolve({
        ok: true, status: 200,
        json: () => Promise.resolve(JSON.parse(body)),
        text: () => Promise.resolve(body)
      });
    };
  };
}

async function openPage(rel) {
  const dom = await JSDOM.fromFile(path.join(SITE, rel), {
    runScripts: "dangerously",
    resources: "usable",
    pretendToBeVisual: true,
    beforeParse: stubHomeFetch(rel)
  });
  await new Promise((resolve) => {
    if (dom.window.document.readyState === "complete") { resolve(); }
    else { dom.window.addEventListener("load", resolve); }
  });
  /* app.js renders on load; the search boxes debounce at 80–180 ms. */
  await wait(350);
  return dom;
}

function typeInput(win, el, value) {
  el.value = value;
  el.dispatchEvent(new win.Event("input", { bubbles: true }));
}

/* Like openPage, but also captures jsdomError output (uncaught page-script
   throws surface there) instead of letting it print and vanish. */
async function openPageErrors(rel, beforeParse) {
  const errors = [];
  const vc = new VirtualConsole();
  vc.on("jsdomError", (e) => errors.push(e && e.message ? e.message : String(e)));
  const dom = await JSDOM.fromFile(path.join(SITE, rel), {
    runScripts: "dangerously",
    resources: "usable",
    pretendToBeVisual: true,
    virtualConsole: vc,
    beforeParse: beforeParse || stubHomeFetch(rel)
  });
  await new Promise((resolve) => {
    if (dom.window.document.readyState === "complete") { resolve(); }
    else { dom.window.addEventListener("load", resolve); }
  });
  await wait(350);
  return { dom, errors };
}

/* Pointer events for the lineage viewport: jsdom may or may not ship
   PointerEvent, so fall back to a MouseEvent with the fields the
   handlers read (pointerId, clientX/Y) assigned afterwards. */
function pointer(win, target, type, x, y, pid) {
  let ev;
  if (typeof win.PointerEvent === "function") {
    ev = new win.PointerEvent(type, { bubbles: true, cancelable: true, pointerId: pid, clientX: x, clientY: y });
  } else {
    ev = new win.MouseEvent(type, { bubbles: true, cancelable: true, clientX: x, clientY: y });
    ev.pointerId = pid;
  }
  target.dispatchEvent(ev);
  return ev;
}

function paperTitles(win) {
  return Array.prototype.map.call(
    win.document.querySelectorAll("#papers-list .paper .p-title"),
    (n) => n.textContent.trim()
  );
}

/* Section tables render on first use (app.js renderTab), not all at load:
   a datasets deep link used to pay for every table before the visible one
   appeared. Opening each tab must fill its table; papers is left active
   afterwards so the filter tests below read the papers list. */
function openSectionTabs(doc, win) {
  ["toolkits", "datasets", "benchmarks", "learning"].forEach(function (tab) {
    const before = doc.querySelectorAll("#t-" + tab + " tr").length;
    ok("lazy tab: #" + tab + " empty at load", before === 0, before + " rows");
    doc.querySelector('#tabs button[data-tab="' + tab + '"]').dispatchEvent(new win.MouseEvent("click", { bubbles: true }));
    const after = doc.querySelectorAll("#t-" + tab + " tr").length;
    ok("lazy tab: #" + tab + " fills on first open", after > 0, after + " rows");
  });
  doc.querySelector('#tabs button[data-tab="papers"]').dispatchEvent(new win.MouseEvent("click", { bubbles: true }));
}

/* Dataset / benchmark names link to their own page (official link kept
   beside it), and the Learning tab opens with the Guides group. Every such
   link must resolve to a page in the build. */
function homeDetailLinks(doc, prefix) {
  const exists = (href) => fs.existsSync(path.join(SITE, prefix, href, "index.html"));
  ["datasets", "benchmarks"].forEach(function (kind) {
    const rows = Array.prototype.slice.call(doc.querySelectorAll("#t-" + kind + " tbody tr"));
    const linked = rows.filter((r) => {
      const a = r.querySelector("td:first-child a");
      return a && a.getAttribute("href").indexOf(kind + "/") === 0;
    });
    ok(kind + " tab: names link to detail pages", linked.length > 0, linked.length + " of " + rows.length + " rows");
    ok(kind + " tab: those rows keep the official link (new tab)",
      linked.every((r) => !!r.querySelector('td:first-child a.ext[target="_blank"][href^="http"]')));
    const broken = linked.map((r) => r.querySelector("td:first-child a").getAttribute("href")).filter((h) => !exists(h));
    ok(kind + " tab: every detail link resolves", broken.length === 0, broken.join(", "));
  });
  const gl = Array.prototype.map.call(doc.querySelectorAll("#t-learning tbody.grp-guides a"),
    (a) => a.getAttribute("href"));
  ok("learning tab: Guides group lists 8 guides + /guides/",
    gl.length === 9 && gl.indexOf("guides/") !== -1 && gl.every((h) => exists(h)), gl.join(", "));
  const first = doc.querySelector("#t-learning table tbody");
  ok("learning tab: Guides group is at the top", !!first && first.classList.contains("grp-guides"));
}

/* lang.js on its own, at a real https address (a file:// page cannot
   rewrite its query): the switch link must follow the address as it is when
   the link is used, so a tab or filter chosen after load survives the
   switch (it used to carry only the query present at load). */
async function testLangSwitch() {
  console.log("\n[lang.js] language switch follows the address");
  const dom = new JSDOM(
    '<span class="lang-switch"><a href="https://computedtomography.org/zh/">中文</a></span>',
    { url: "https://computedtomography.org/?tab=toolkits", runScripts: "outside-only" });
  const win = dom.window, a = win.document.querySelector("a");
  win.eval(fs.readFileSync(path.join(SITE, "lang.js"), "utf8"));
  ok("query present at load is carried", a.getAttribute("href") === "https://computedtomography.org/zh/?tab=toolkits", a.getAttribute("href"));
  win.history.replaceState(null, "", "?tab=datasets&topic=low-dose");
  a.dispatchEvent(new win.Event("focus"));
  ok("a tab and filter chosen after load are carried",
    a.getAttribute("href") === "https://computedtomography.org/zh/?tab=datasets&topic=low-dose", a.getAttribute("href"));
  win.history.replaceState(null, "", "/graph/lineage/x/#red-cnn");
  a.dispatchEvent(new win.Event("click"));
  ok("an #anchor is carried, and no stale query", a.getAttribute("href") === "https://computedtomography.org/zh/#red-cnn", a.getAttribute("href"));
}

async function testEnglish() {
  console.log("\n[en] site/index.html");
  const dom = await openPage("index.html");
  const win = dom.window, doc = win.document;

  ok("search.js loaded (window.CTSearch)", typeof win.CTSearch === "object" && win.CTSearch !== null);
  /* P1: the plain homepage shows the latest 30 (static, upgraded in
     place); the full catalogue renders on search/filter. */
  ok("latest 30 papers rendered on load", paperTitles(win).length === 30,
     paperTitles(win).length + " rows");
  ok("browse-all link visible in the plain view",
     !!doc.querySelector("#papers-more a[href$='papers/']") &&
     doc.getElementById("papers-more").hidden === false);

  /* init() used to run every section render in sequence, so a throw in any
     one of them silently skipped every step after it — including the search
     wiring. Tables now render on first open instead, so the guard moves
     there: each tab must fill on click, and init finishing is still proven
     by the papers list above plus the search wiring below. */
  openSectionTabs(doc, win);

  homeDetailLinks(doc, "");

  /* All seven sections are tabs of this page, the Knowledge Graph included;
     its panel links every graph page that was built. */
  const tabs = Array.prototype.map.call(doc.querySelectorAll('#tabs [role="tab"]'), (b) => b.dataset.tab);
  ok("seven section tabs, Graph last",
     tabs.join() === "papers,toolkits,datasets,benchmarks,learning,teams,graph", tabs.join());
  const gl = Array.prototype.map.call(doc.querySelectorAll("#panel-graph a.g-card"), (a) => a.getAttribute("href"));
  const gmissing = gl.filter((h) => !fs.existsSync(path.join(SITE, h, "index.html")));
  ok("Graph tab: every card links a built graph page", gl.length >= 20 && gmissing.length === 0,
     gl.length + " cards" + (gmissing.length ? ", missing " + gmissing.join(", ") : ""));

  /* html[data-tab] drives which panel shows before app.js runs (no flash of
     the Papers list when a page opens on ?tab=...); app.js must keep it in
     step with the selected tab, and drop it on Papers. */
  doc.querySelector('#tabs button[data-tab="datasets"]').click();
  ok("tab state: html[data-tab] follows the selected tab",
    doc.documentElement.getAttribute("data-tab") === "datasets" &&
    doc.getElementById("panel-datasets").hidden === false);
  doc.querySelector('#tabs button[data-tab="papers"]').click();
  ok("tab state: Papers clears html[data-tab]",
    !doc.documentElement.hasAttribute("data-tab") && doc.getElementById("panel-papers").hidden === false);

  /* Year headings: one per year while the list is in year order, each
     counting its own rows; none once the list is ranked by a search. */
  const seps = Array.prototype.slice.call(doc.querySelectorAll("#papers-list li.year-sep h2"));
  const years = new Set(Array.prototype.map.call(doc.querySelectorAll("#papers-list .paper .p-meta"),
    (m) => (m.textContent.match(/\b(19|20)\d\d\b/) || [""])[0]));
  /* P1: the plain view is the latest 30, spanning only the newest
     year or two — one heading per year present, however many that is. */
  ok("year headings: one per year in the list", seps.length >= 1 && seps.length === years.size,
    seps.length + " headings, " + years.size + " years");
  const sumN = seps.reduce((a, h) => a + Number(h.querySelector(".n").textContent), 0);
  ok("year headings: counts add up to the rows shown", sumN === paperTitles(win).length,
    sumN + " vs " + paperTitles(win).length);

  /* ---- hover cards -----------------------------------------------------
     A paper title used to be an <a> to the same URL as the `paper` link beside
     it, so clicking either went to the same place. It is plain text now, and
     papers we hold a blurb for explain themselves instead of navigating. This
     is the interaction, so it is worth asserting rather than eyeballing. */
  ok("title is no longer a link",
    doc.querySelectorAll("#papers-list .p-title a").length === 0);
  const blurred = doc.querySelectorAll("#papers-list .p-titletext.has-blurb[data-blurb]");
  ok("papers with a blurb are marked", blurred.length > 0, blurred.length + " titles");
  /* Coverage is a moving target — every paper carries a blurb today, none
     might tomorrow. What has to hold either way: only titles marked
     `has-blurb` carry a `data-blurb`, so a title without one can never become
     hoverable. (The earlier form asserted that at least one paper lacked a
     blurb, which quietly turned into a false failure once coverage hit 100%.) */
  const allTitles = doc.querySelectorAll("#papers-list .p-titletext");
  const marked = doc.querySelectorAll("#papers-list .p-titletext.has-blurb");
  const withData = doc.querySelectorAll("#papers-list .p-titletext[data-blurb]");
  ok("has-blurb and data-blurb agree",
    marked.length === withData.length && marked.length <= allTitles.length,
    marked.length + " of " + allTitles.length + " titles carry a blurb");
  if (blurred.length) {
    const first = blurred[0];
    const want = first.getAttribute("data-blurb").trim();
    first.dispatchEvent(new win.MouseEvent("mouseover", { bubbles: true }));
    const card = doc.getElementById("blurb-card");
    ok("hover opens the card", !!card && card.hidden === false);
    ok("card shows that paper's blurb verbatim",
      !!card && card.textContent.trim() === want,
      (card ? card.textContent.trim().slice(0, 60) : "—") + "…");
    doc.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    ok("Escape closes the card", !!card && card.hidden === true);
  }

  const q = doc.getElementById("q");
  typeInput(win, q, "mamba");
  await wait(150);
  ok("filter: \"mamba\" finds a Mamba paper",
    paperTitles(win).some((t2) => /mamba/i.test(t2)), paperTitles(win)[0] || "—");
  ok("filter: matched text is marked",
    doc.querySelectorAll("#papers-list .p-title mark").length > 0);

  /* A query ranks by relevance: the sort box follows it and says so. */
  ok("sort: a query switches the sort box to Relevance",
     doc.getElementById("sort").value === "rel");
  const help = doc.getElementById("sort-help");
  ok("sort: the relevance helper shows while a query is active",
     help && help.hidden === false && /relevance/i.test(help.textContent),
     help ? help.textContent : "—");

  typeInput(win, q, "sparse zzqqzz");
  await wait(150);
  ok("filter: one junk word still returns results (strict AND used to empty the list)",
    paperTitles(win).length > 0, paperTitles(win).length + " rows");

  typeInput(win, q, "denomamba");
  await wait(150);
  ok("filter: relevance puts DenoMamba first", /denomamba/i.test(paperTitles(win)[0] || ""),
    paperTitles(win)[0] || "—");
  ok("year headings: none while results are ranked by a search",
    doc.querySelectorAll("#papers-list li.year-sep").length === 0);
  typeInput(win, q, "");
  await wait(150);

  const gq = doc.getElementById("gq");
  typeInput(win, gq, "LoDoPaB");
  await wait(250);
  const rows = doc.querySelectorAll("#gres .gr");
  ok("top box: \"LoDoPaB\" produces a dropdown", rows.length > 0, rows.length + " rows");
  const kinds = Array.prototype.map.call(rows, (r) => r.querySelector(".gk").textContent);
  ok("top box: the dataset is among the results", kinds.some((k) => /Dataset/i.test(k)), kinds.join(", "));
  ok("top box: result titles are marked", doc.querySelectorAll("#gres .gt mark").length > 0);

  typeInput(win, gq, "denoising");
  await wait(250);
  ok("top box: a paper match offers \"show all papers\"", !!doc.querySelector("#gres .gall"));

  /* A query also filters the Datasets table (not only papers), with a
     count and a clear-search button; clearing restores the full table. */
  doc.querySelector('#tabs button[data-tab="datasets"]').click();
  const totalDs = doc.querySelectorAll("#t-datasets table tbody tr").length;
  typeInput(win, q, "LoDoPaB");
  await wait(150);
  const shownDs = doc.querySelectorAll("#t-datasets table tbody tr").length;
  const note = doc.getElementById("note-datasets");
  ok("datasets tab: a query filters the table",
     shownDs >= 1 && shownDs < totalDs, shownDs + " of " + totalDs + " rows");
  ok("datasets tab: the filter note shows the count",
     note && note.hidden === false && /matched/.test(note.textContent),
     note ? note.textContent : "—");
  note.querySelector("button").click();
  await wait(150);
  ok("datasets tab: clear-search restores the full table",
     doc.querySelectorAll("#t-datasets table tbody tr").length === totalDs);
  ok("datasets tab: the note hides once the query is cleared",
     note.hidden === true);

  /* Back/forward changes the URL without touching the page: the list must
     follow the address bar, not the stale query. jsdom refuses
     history.replaceState on a file:// page (SecurityError), so the plain
     URL is set with reconfigure instead — the handler under test only
     reads location.search when popstate fires. */
  doc.querySelector('#tabs button[data-tab="papers"]').click();
  typeInput(win, q, "mamba");
  await wait(150);
  const filtered = paperTitles(win).length;
  dom.reconfigure({ url: "http://localhost/" });
  win.dispatchEvent(new win.PopStateEvent("popstate"));
  ok("popstate: going back to the plain URL restores the latest 30",
     paperTitles(win).length === 30,
     paperTitles(win).length + " rows (was " + filtered + ")");
  ok("popstate: the sort box is back to Newest",
     doc.getElementById("sort").value === "new");

  win.close();
}

async function testChinese() {
  console.log("\n[zh] site/zh/index.html");
  const dom = await openPage(path.join("zh", "index.html"));
  const win = dom.window, doc = win.document;

  openSectionTabs(doc, win);
  homeDetailLinks(doc, "zh");

  // The hero lead fills {tagline}; it must be the Chinese tagline, not the
  // English one from site.config.yml.
  const lead = (doc.querySelector(".lead") || {}).textContent || "";
  ok("zh hero lead opens in Chinese (no English tagline)",
     !/A curated list of CT reconstruction resources/.test(lead) && /[一-鿿]/.test(lead.slice(0, 12)),
     lead.slice(0, 40));

  const q = doc.getElementById("q");
  typeInput(win, q, "稀疏视角");
  await wait(180);
  ok("zh filter: \"稀疏视角\" has broad recall (CJK bigrams)",
    paperTitles(win).length > 100, paperTitles(win).length + " rows");

  typeInput(win, q, "稀疏视角 zzqqzz");
  await wait(180);
  ok("zh filter: one junk word still returns results", paperTitles(win).length > 0);

  typeInput(win, q, "稀疏重建");
  await wait(180);
  ok("zh filter: matches across a gap (稀疏…重建 not adjacent)",
    paperTitles(win).length > 50, paperTitles(win).length + " rows");

  typeInput(win, q, "锥束");
  await wait(200);
  ok("zh filter: topic names are marked", doc.querySelectorAll("#papers-list .topics mark").length > 0,
    doc.querySelectorAll("#papers-list .topics mark").length + " marks");

  typeInput(win, q, "");
  const gq = doc.getElementById("gq");
  typeInput(win, gq, "锥束");
  await wait(250);
  ok("top box: Chinese query produces a dropdown", doc.querySelectorAll("#gres .gr").length > 0);

  win.close();
}

/* P0-4/P0-5: the lineage tree page. lineage.js only moves the stage, so
   jsdom can run it for real: nodes render, and the pointer-capture rule
   that once swallowed every card-link click is asserted directly — a
   pointerdown must NOT capture (that retargets the following click to
   the viewport in Chrome), a >10px move MUST capture (a real pan), and
   a clean tap's click must reach its link. */
async function testLineage() {
  console.log("\n[lineage] site/graph/lineage/fbp-to-foundation/index.html");
  const { dom, errors } = await openPageErrors(path.join("graph", "lineage", "fbp-to-foundation", "index.html"));
  const win = dom.window, doc = win.document;
  const vp = doc.querySelector(".tree-viewport");
  ok("lineage script ran (viewport is live)", !!vp && vp.getAttribute("data-live") === "1");
  ok("lineage cards rendered (30 papers + 2 groups)",
    doc.querySelectorAll(".tn-node").length === 30 && doc.querySelectorAll(".tn-group").length === 2,
    doc.querySelectorAll(".tn-node").length + " nodes, " + doc.querySelectorAll(".tn-group").length + " groups");
  const link = doc.querySelector(".tn-node h3 a[href^=\"http\"]");
  ok("card title links to a real URL", !!link, link ? link.getAttribute("href") : "—");
  const ownErrors = errors.filter((m) => !/sigma|graphology|canvas|webgl/i.test(m));
  ok("no page-script errors on load", ownErrors.length === 0, errors.join("; ") || "clean");

  let captures = 0;
  const native = vp.setPointerCapture;
  vp.setPointerCapture = function () {
    captures++;
    if (native) { try { return native.apply(this, arguments); } catch (e) { /* jsdom stub */ } }
  };
  pointer(win, link, "pointerdown", 100, 100, 1);
  ok("pointerdown alone does NOT capture (click must reach the link)", captures === 0, captures + " captures");
  pointer(win, link, "pointermove", 102, 101, 1);
  ok("a 2px wobble does NOT capture (tap tremor)", captures === 0, captures + " captures");
  pointer(win, link, "pointermove", 160, 100, 1);
  ok("a >10px move DOES capture (a real pan still works)", captures === 1, captures + " captures");
  pointer(win, link, "pointerup", 160, 100, 1);

  let clicked = false, prevented = null;
  link.addEventListener("click", (e) => { clicked = true; prevented = e.defaultPrevented; });
  pointer(win, link, "pointerdown", 100, 100, 2);
  pointer(win, link, "pointerup", 100, 100, 2);
  link.dispatchEvent(new win.MouseEvent("click", { bubbles: true, cancelable: true }));
  ok("a clean tap's click reaches the card link", clicked && prevented === false,
    "clicked=" + clicked + " prevented=" + prevented);

  win.close();
}

/* P0-4: a graph slice page. jsdom has no file:// fetch, so the interactive
   renderer cannot take over here by design; what must hold is
   the graceful path — the static fallback list stays in charge, the load
   note shows, no page script throws — plus the P0-1 label check: the
   Chinese slice's topic entry reads Chinese, not English. */
async function testGraphSlice() {
  console.log("\n[graph] slice pages");
  const noFetch = (window) => { window.fetch = () => Promise.reject(new Error("file fetch unavailable in jsdom")); };
  for (const [rel, wantTopic, lang] of [
    [path.join("graph", "topic", "sparse-view", "index.html"), "Sparse-View CT", "en"],
    [path.join("zh", "graph", "topic", "sparse-view", "index.html"), "稀疏视角 CT", "zh"]
  ]) {
    const { dom, errors } = await openPageErrors(rel, noFetch);
    const win = dom.window, doc = win.document;
    const fb = doc.getElementById("graph-fallback");
    ok("[" + lang + "] fallback list is present and visible",
      !!fb && fb.hidden !== true, fb ? fb.querySelectorAll("li").length + " entries" : "missing");
    ok("[" + lang + "] fallback has entries", !!fb && fb.querySelectorAll("li").length > 10,
      fb ? fb.querySelectorAll("li").length + " entries" : "missing");
    const topicLink = fb ? Array.prototype.find.call(
      fb.querySelectorAll("a"), (a) => (a.getAttribute("href") || "").indexOf("topics/sparse-view/") !== -1) : null;
    ok("[" + lang + "] topic entry reads " + wantTopic,
      !!topicLink && topicLink.textContent.trim() === wantTopic,
      topicLink ? topicLink.textContent.trim() : "no topic link");
    /* Fallback search (filterFallback): the box filters the static list
       even when the canvas never starts — it is wired at load, not in
       init. A matching word narrows the list, a word with no match
       empties it (and hides the group headings), clearing restores it.
       Query words are language-specific, so this runs on the EN page
       only; the wiring and logic are shared with the ZH page. */
    if (lang === "en") {
      const search = doc.getElementById("graph-search");
      const reset = doc.getElementById("graph-reset");
      const total = fb ? fb.querySelectorAll("li").length : 0;
      const visible = () => Array.prototype.filter.call(
        fb.querySelectorAll("li"), (li) => !li.hidden);
      ok("[en] fallback search box and reset exist", !!search && !!reset);
      typeInput(win, search, "diffusion");
      const hit = visible();
      ok("[en] fallback search narrows the list",
        hit.length > 0 && hit.length < total,
        hit.length + "/" + total + " visible");
      ok("[en] every visible entry matches the query",
        hit.every((li) => li.textContent.toLowerCase().indexOf("diffusion") !== -1));
      typeInput(win, search, "zzzzqqq");
      ok("[en] fallback search with no match empties the list",
        visible().length === 0, visible().length + " visible");
      ok("[en] group headings hide when every entry is filtered out",
        Array.prototype.every.call(fb.querySelectorAll("h3"), (h) => h.hidden));
      typeInput(win, search, "");
      ok("[en] clearing the search restores the list",
        visible().length === total && !Array.prototype.some.call(
          fb.querySelectorAll("h3"), (h) => h.hidden),
        visible().length + "/" + total + " visible");
    }
    const note = doc.getElementById("graph-load-note");
    ok("[" + lang + "] load note shows when data cannot load", !!note && note.hidden === false);
    const ownErrors = errors.filter((m) => !/sigma|graphology|canvas|webgl/i.test(m));
    ok("[" + lang + "] no page-script errors on load", ownErrors.length === 0, errors.join("; ") || "clean");
    win.close();
  }
}


/* SVG renderer (default, ?renderer=svg, and unknown-value fallback): jsdom
   can run it (no WebGL needed) with a
   stubbed fetch serving the slice data.json from disk. Covers the parity
   blockers: nodes render, click opens the panel with a title, fallback
   collapses into details, legend checkboxes exist, no nested-interactive
   role=img wrapper. */
async function testGraphSvg() {
  console.log("\n[graph] SVG renderer");
  const cases = [
    { rel: path.join("graph", "topic", "sparse-view", "index.html"), prefix: "[svg default]", query: "" },
    { rel: path.join("graph", "datasets", "index.html"), prefix: "[svg explicit]", query: "?renderer=svg" },
    { rel: path.join("graph", "topic", "sparse-view", "index.html"), prefix: "[svg unknown fallback]", query: "?renderer=bogus" },
  ];
  for (const c of cases) {
    const data = JSON.parse(fs.readFileSync(
      path.join(SITE, path.dirname(c.rel), "data.json"), "utf8"));
    const errors = [];
    const vc = new VirtualConsole();
    vc.on("jsdomError", (e) => errors.push(e && e.message ? e.message : String(e)));
    const dom = await JSDOM.fromFile(path.join(SITE, c.rel), {
      runScripts: "dangerously", resources: "usable", pretendToBeVisual: true,
      virtualConsole: vc,
      url: "file://" + path.join(SITE, c.rel) + c.query,
      beforeParse: (window) => {
        window.fetch = () => Promise.resolve({
          ok: true, json: () => Promise.resolve(data) });
        window.matchMedia = window.matchMedia || (() => ({ matches: false }));
      }
    });
    await new Promise((resolve) => {
      if (dom.window.document.readyState === "complete") resolve();
      else dom.window.addEventListener("load", resolve);
    });
    await wait(500);
    const win = dom.window, doc = win.document;
    const svg = doc.querySelector("#graph-stage svg");
    ok(c.prefix + " svg renders in stage", !!svg);
    ok(c.prefix + " svg is not role=img (nested-interactive)",
      !!svg && svg.getAttribute("role") !== "img", svg && svg.getAttribute("role"));
    const nodes = svg ? svg.querySelectorAll("g[data-nid]") : [];
    ok(c.prefix + " nodes render", nodes.length > 50, nodes.length + " nodes");
    ok(c.prefix + " roving tabindex: one tabbable node",
      Array.prototype.filter.call(nodes, (g) => g.getAttribute("tabindex") === "0").length === 1);
    ok(c.prefix + " legend checkboxes exist",
      doc.querySelectorAll(".graph-legend input[type=checkbox]").length >= 3);
    const fb = doc.getElementById("graph-fallback");
    ok(c.prefix + " fallback collapsed into details",
      !!fb && fb.parentNode && fb.parentNode.tagName === "DETAILS");
    if (svg) {
      const vb = (svg.getAttribute("viewBox") || "").split(/\s+/).map(Number);
      ok(c.prefix + " normalized viewBox span", vb.length === 4 && vb[2] <= 1200 && vb[3] <= 1200,
        svg.getAttribute("viewBox"));
      const circle = svg.querySelector("circle");
      ok(c.prefix + " node radius stays screen-readable",
        !!circle && Number(circle.getAttribute("r")) > 0.5 && Number(circle.getAttribute("r")) < 100,
        circle && circle.getAttribute("r"));
      const text = svg.querySelector("text");
      ok(c.prefix + " label font stays screen-readable",
        !!text && Number(text.getAttribute("font-size")) > 1,
        text && text.getAttribute("font-size"));
      const visibleLabels = Array.prototype.filter.call(svg.querySelectorAll("text"),
        (el) => el.style.display !== "none");
      ok(c.prefix + " label budget is bounded", visibleLabels.length <= 22,
        visibleLabels.length + " visible labels");
    }
    if (nodes.length) {
      nodes[0].dispatchEvent(new win.MouseEvent("click", { bubbles: true }));
      await wait(100);
      const panel = doc.getElementById("graph-panel");
      const name = doc.getElementById("gp-name");
      ok(c.prefix + " click opens panel with title",
        !!panel && panel.hidden === false && !!name && name.textContent.trim().length > 0,
        name ? name.textContent.trim() : "no gp-name");
      if (c.prefix === "[svg default]") {
        const nb = doc.getElementById("gp-neighbours");
        ok(c.prefix + " panel neighbours rendered", !!nb && nb.querySelectorAll("a").length > 0);
      }
    }
    const ownErrors = errors.filter((m) => !/sigma|graphology|canvas|webgl|navigationStart/i.test(m));
    ok(c.prefix + " no page-script errors", ownErrors.length === 0, errors.join("; ") || "clean");
    win.close();
  }
}

/* P0-5 (drawer half): chrome.js on a static page. */
async function testDrawer() {
  console.log("\n[drawer] site/about/index.html");
  const { dom, errors } = await openPageErrors(path.join("about", "index.html"));
  const win = dom.window, doc = win.document;
  const menu = doc.getElementById("menu"), scrim = doc.getElementById("scrim");
  ok("drawer controls exist", !!menu && !!scrim);
  menu.click();
  ok("menu opens the drawer", doc.body.classList.contains("drawer-open") && menu.getAttribute("aria-expanded") === "true"
    && scrim.hidden === false);
  scrim.click();
  ok("scrim closes the drawer", !doc.body.classList.contains("drawer-open") && scrim.hidden === true);
  menu.click();
  doc.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  ok("Escape closes the drawer", !doc.body.classList.contains("drawer-open"));
  const ownErrors = errors.filter((m) => !/sigma|graphology|canvas|webgl/i.test(m));
  ok("no page-script errors on load", ownErrors.length === 0, errors.join("; ") || "clean");
  win.close();
}

/* Audit regressions CT-001/002/004/008/009: tab/drawer selector
   pollution, stale global-search results, drawer focus, bogus ?tab=,
   and combobox/tablist/theme accessibility wiring. */
async function testAuditFixes() {
  console.log("\n[audit] CT-001/002/008/009 homepage");
  const dom = await openPage("index.html");
  const win = dom.window, doc = win.document;
  const opened = [];
  win.open = (u) => { opened.push(u); return null; };
  win.Element.prototype.scrollIntoView = function () {};

  /* CT-001: #drawer-close is not a tab. ArrowLeft from Papers wraps to
     Graph (it used to select the close button's undefined data-tab and
     hide every panel), and showTab never writes aria-selected onto it. */
  ok("CT-001 drawer-close carries no aria-selected",
    !doc.getElementById("drawer-close").hasAttribute("aria-selected"));
  const papers = doc.querySelector('#tabs button[data-tab="papers"]');
  papers.focus();
  papers.dispatchEvent(new win.KeyboardEvent("keydown", { key: "ArrowLeft", bubbles: true, cancelable: true }));
  ok("CT-001 ArrowLeft from Papers wraps to Graph, panel visible",
    doc.documentElement.getAttribute("data-tab") === "graph" &&
    doc.getElementById("panel-graph").hidden === false,
    "data-tab=" + doc.documentElement.getAttribute("data-tab"));
  doc.querySelector('#tabs button[data-tab="graph"]')
    .dispatchEvent(new win.KeyboardEvent("keydown", { key: "ArrowRight", bubbles: true, cancelable: true }));
  ok("CT-001 ArrowRight from Graph wraps back to Papers",
    !doc.documentElement.hasAttribute("data-tab") &&
    doc.getElementById("panel-papers").hidden === false);
  /* CT-009 roving tabindex + theme pressed state + live regions. */
  ok("CT-009 roving tabindex: only the selected tab is tabbable",
    papers.tabIndex === 0 &&
    doc.querySelector('#tabs button[data-tab="graph"]').tabIndex === -1);
  const theme = doc.getElementById("theme");
  const pressed0 = theme.getAttribute("aria-pressed");
  theme.click();
  ok("CT-009 theme button aria-pressed tracks the theme",
    (pressed0 === "true" || pressed0 === "false") &&
    theme.getAttribute("aria-pressed") !== pressed0,
    pressed0 + " -> " + theme.getAttribute("aria-pressed"));
  theme.click();
  ok("CT-009 result-count live region exists",
    !!doc.querySelector("#result-status[aria-live]") &&
    !!doc.querySelector("#gres-status[aria-live]"));

  const gq = doc.getElementById("gq"), res = doc.getElementById("gres");
  typeInput(win, gq, "denoising");
  await wait(250);
  const opt = res.querySelector(".gr");
  ok("CT-009 options have ids and aria-selected",
    !!opt && /^gres-opt-\d+$/.test(opt.id) && opt.getAttribute("aria-selected") === "false",
    opt ? opt.id : "no option");
  gq.dispatchEvent(new win.KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
  ok("CT-009 ArrowDown sets aria-activedescendant + aria-selected",
    gq.getAttribute("aria-activedescendant") === res.querySelector(".gr.on").id &&
    res.querySelector(".gr.on").getAttribute("aria-selected") === "true");
  ok("CT-009 search status announces a count",
    /\d+ results/.test(doc.getElementById("gres-status").textContent),
    doc.getElementById("gres-status").textContent);

  /* CT-002: clearing drops the stale results entirely; Enter on the
     empty box must not open the previously selected row. */
  typeInput(win, gq, "");
  await wait(30);
  ok("CT-002 clearing empties the dropdown DOM and aria-expanded",
    res.hidden === true && res.querySelectorAll(".gr").length === 0 &&
    gq.getAttribute("aria-expanded") === "false" &&
    !gq.hasAttribute("aria-activedescendant"));
  gq.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await wait(30);
  ok("CT-002 Enter on a cleared box opens nothing", opened.length === 0, opened.join(","));

  /* CT-002: Enter inside the 80 ms debounce window acts on the new
     text (flush), not the previous query's selected row. */
  typeInput(win, gq, "denoising");
  await wait(250);
  gq.dispatchEvent(new win.KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
  typeInput(win, gq, "LoDoPaB");
  gq.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true }));
  await wait(30);
  ok("CT-002 Enter before the debounce fires does not open the old row",
    opened.length === 0, opened.join(","));

  /* CT-009: "Show all" works from the keyboard (click, no mousedown),
     and Escape resets aria-expanded. */
  typeInput(win, gq, "denoising");
  await wait(250);
  const gall = res.querySelector(".gall");
  ok("CT-009 show-all button present", !!gall);
  if (gall) gall.dispatchEvent(new win.MouseEvent("click", { bubbles: true, cancelable: true }));
  await wait(30);
  ok("CT-009 show-all click commits the filter",
    doc.getElementById("q").value === "denoising" && res.hidden === true,
    "q=" + doc.getElementById("q").value);
  typeInput(win, gq, "denoising");
  await wait(250);
  gq.dispatchEvent(new win.KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  ok("CT-009 Escape hides results and resets aria-expanded",
    res.hidden === true && gq.getAttribute("aria-expanded") === "false");
  win.close();

  /* CT-008: an unknown ?tab= must not blank the page before app.js
     runs (external scripts never load here, simulating a blocked
     app.js); a known tab still pre-selects. */
  const html = fs.readFileSync(path.join(SITE, "index.html"), "utf8");
  for (const [tab, want] of [["bogus", null], ["toolkits", "toolkits"]]) {
    const d2 = new JSDOM(html, {
      url: "https://computedtomography.org/?tab=" + tab,
      runScripts: "dangerously", pretendToBeVisual: true,
      virtualConsole: new VirtualConsole()
    });
    await wait(50);
    ok("CT-008 ?tab=" + tab + " -> html[data-tab]=" + want,
      d2.window.document.documentElement.getAttribute("data-tab") === want,
      String(d2.window.document.documentElement.getAttribute("data-tab")));
    d2.window.close();
  }

  /* CT-004: drawer focus on a phone viewport (matchMedia stubbed,
     since jsdom's viewport is desktop-width). */
  console.log("\n[audit] CT-004 drawer (chrome.js, phone viewport)");
  const view = { mobile: true, handlers: [] };
  const stubMq = (window) => {
    window.matchMedia = (q) => ({
      get matches() { return q.indexOf("860") !== -1 ? view.mobile : false; },
      media: q,
      addEventListener: (t, fn) => view.handlers.push(fn),
      removeEventListener: () => {}
    });
  };
  const { dom: ddom } = await openPageErrors(path.join("about", "index.html"), stubMq);
  const dwin = ddom.window, ddoc = ddom.window.document;
  const nav = ddoc.getElementById("tabs");
  ok("CT-004 closed drawer nav is inert on a phone", nav.inert === true);
  ddoc.getElementById("menu").click();
  ok("CT-004 open drawer: nav live, page behind inert (skip link too)",
    nav.inert === false && ddoc.getElementById("main").inert === true &&
    ddoc.querySelector(".skip").inert === true);
  const items = Array.prototype.filter.call(nav.querySelectorAll("a[href]"),
    (a) => dwin.getComputedStyle(a).display !== "none");
  items[items.length - 1].focus();
  ddoc.dispatchEvent(new dwin.KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true }));
  ok("CT-004 Tab from the last drawer item wraps inside the drawer",
    nav.contains(ddoc.activeElement), ddoc.activeElement.textContent.trim());
  view.mobile = false;
  view.handlers.forEach((fn) => fn());
  dwin.dispatchEvent(new dwin.Event("resize"));
  ok("CT-004 widening past 860px closes the drawer and clears inert",
    !ddoc.body.classList.contains("drawer-open") &&
    ddoc.getElementById("main").inert === false && nav.inert === false);
  dwin.close();
}

(async function () {
  console.log("site DOM smoke test (jsdom, against the real build)");
  await testEnglish();
  await testLangSwitch();
  await testChinese();
  await testLineage();
  await testGraphSlice();
  await testGraphSvg();
  await testDrawer();
  await testAuditFixes();
  console.log("\n%d passed, %d failed", pass, failures.length);
  if (failures.length) {
    failures.forEach((f) => console.log("  ✗ " + f));
    process.exit(1);
  }
  console.log("site DOM smoke test passed ✓");
})().catch((e) => { console.error("the test itself threw:", e); process.exit(2); });
