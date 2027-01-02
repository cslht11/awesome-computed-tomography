/* Structured-data and changelog checks against the built site.
 *
 * Reads the generated files under site/ (run `python scripts/build_site.py`
 * first) and checks what search engines read rather than what users click:
 *
 *   - the homepage DataCatalog JSON-LD (English and Chinese) sits beside the
 *     Organization / WebSite blocks (no papers ItemList), references the
 *     Organization, and its counts and dateModified equal the live payload in data.json —
 *     the same numbers the stat tiles show;
 *   - /changelog/ and /zh/changelog/ exist with their own title, description,
 *     canonical, hreflang (each language + x-default) and BreadcrumbList, list
 *     every CHANGELOG.md entry newest first, and are in sitemap.xml, llms.txt
 *     and the About page body;
 *   - every dataset, benchmark and guide page (and the /datasets/ and /guides/
 *     indexes): unique title and description, canonical, hreflang, a
 *     BreadcrumbList, working internal links, an inbound link (no orphans);
 *     the Dataset JSON-LD agrees with the visible name, description, licence,
 *     DOI and citation; each guide's FAQPage JSON-LD equals its visible FAQ and
 *     its Article dateModified equals the visible last-updated date.
 *
 * No packages needed, so it runs in CI next to test_search.js.
 *
 *     python scripts/build_site.py
 *     node tests/test_seo.js
 */
"use strict";

const fs = require("fs");
const path = require("path");

const REPO = path.resolve(__dirname, "..");
const SITE = path.join(REPO, "site");
const ORIGIN = "https://computedtomography.org/";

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
const read = (rel) => fs.readFileSync(path.join(SITE, rel), "utf8");

function jsonld(html) {
  const out = [];
  const re = /<script type="application\/ld\+json">([\s\S]*?)<\/script>/g;
  let m;
  while ((m = re.exec(html))) out.push(JSON.parse(m[1]));
  return out;
}
function attr(html, re) { const m = html.match(re); return m ? m[1] : null; }

/* CHANGELOG.md's own dates, file order. */
const clDates = fs.readFileSync(path.join(REPO, "CHANGELOG.md"), "utf8")
  .split("\n").filter((l) => l.startsWith("## ")).map((l) => l.slice(3, 13));

const LANGS = [
  { code: "en", prefix: "", hreflang: "en" },
  { code: "zh", prefix: "zh/", hreflang: "zh-Hans" }
];

const titles = new Set();
const descs = new Set();
const sitemap = read("sitemap.xml");
const llms = read("llms.txt");

for (const L of LANGS) {
  console.log("\n[" + L.code + "] homepage DataCatalog");
  const base = ORIGIN + L.prefix;
  const home = read(L.prefix + "index.html");
  const data = JSON.parse(read(L.prefix + "data.json"));
  const blocks = jsonld(home);
  const types = blocks.map((b) => b["@type"]);
  ["Organization", "WebSite", "DataCatalog"].forEach((t) =>
    ok(t + " JSON-LD present", types.includes(t), types.join(", ")));
  // The papers ItemList was dropped (off-site URLs, a third copy of every
  // title); keep it from coming back unnoticed.
  ok("no papers ItemList on the homepage", !types.includes("ItemList"));
  // P1 homepage slimming (2027-01-02): no inline payload; the catalogue
  // loads from home.json (compact, blurbs included for the hover cards),
  // the static list is the latest 30 papers, and the HTML stays small
  // enough for Google to bother indexing it.
  ok("no inline site-data payload", !home.includes('id="site-data"'));
  const homeJson = JSON.parse(read(L.prefix + "home.json"));
  ok("home.json carries every paper with its blurb",
     homeJson.papers.length === data.papers.length &&
     homeJson.papers.filter((p) => p.blurb).length ===
       data.papers.filter((p) => p.blurb).length,
     homeJson.papers.length + " papers");
  ok("homepage points at a hashed home.json",
     /home\.json\?v=[0-9a-f]{10}/.test(home));
  const staticRows = (home.match(/<li class="paper">/g) || []).length;
  ok("static list is the latest 30 papers", staticRows === 30, staticRows + " rows");
  ok("browse-all link to /papers/", home.includes('href="./papers/"'));
  const homeBytes = Buffer.byteLength(home, "utf8");
  ok("homepage HTML under 200 KB", homeBytes < 200 * 1024,
     Math.round(homeBytes / 1024) + " KB");
  const inlineBytes = [...home.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/g)]
    .reduce((a, m) => a + Buffer.byteLength(m[1], "utf8"), 0);
  ok("inline scripts under 30 KB", inlineBytes < 30 * 1024,
     Math.round(inlineBytes / 1024) + " KB");
  const org = blocks.find((b) => b["@type"] === "Organization") || {};
  const cat = blocks.find((b) => b["@type"] === "DataCatalog") || {};
  ok("url is the page URL", cat.url === base, cat.url);
  ok("name matches the page title", cat.name &&
     home.includes("<title>" + cat.name.replace(/&/g, "&amp;")), cat.name);
  const metaDesc = attr(home, /<meta name="description" content="([^"]*)">/);
  ok("description equals the meta description",
     metaDesc && metaDesc.replace(/&amp;/g, "&") === cat.description);
  ok("inLanguage", cat.inLanguage === L.hreflang, cat.inLanguage);
  ok("og:locale is a full locale (en_US / zh_CN) with an alternate",
     home.includes('<meta property="og:locale" content="' + (L.code === "en" ? "en_US" : "zh_CN") + '">') &&
     home.includes('<meta property="og:locale:alternate" content="' + (L.code === "en" ? "zh_CN" : "en_US") + '">'));
  ok("license is CC BY-NC-SA 4.0",
     cat.license === "https://creativecommons.org/licenses/by-nc-sa/4.0/");
  ok("dateModified is data's last_updated", cat.dateModified === data.counts.updated,
     cat.dateModified + " vs " + data.counts.updated);
  ok("the Updated stat tile shows the same date",
     home.includes("<dd>" + data.counts.updated + "</dd>"));
  ok("creator and publisher reference the Organization",
     cat.creator && cat.publisher && cat.creator["@id"] === org["@id"] &&
     cat.publisher["@id"] === org["@id"], org["@id"]);
  const ds = cat.dataset || [];
  ok("three datasets", ds.length === 3, String(ds.length));
  for (const key of ["papers", "datasets", "benchmarks"]) {
    const d = ds.find((x) => x["@id"] === base + "#dataset-" + key) || {};
    const n = data.counts[key];
    ok("dataset " + key + ": count " + n + " from live data",
       typeof d.description === "string" && d.description.startsWith(n + " "), d.description);
    ok("dataset " + key + ": same count on a stat tile", home.includes("<dd>" + n + "</dd>"));
    ok("dataset " + key + ": dateModified + license", d.dateModified === data.counts.updated &&
       d.license === cat.license);
  }

  console.log("\n[" + L.code + "] changelog page");
  const url = base + "changelog/";
  const rel = L.prefix + "changelog/index.html";
  ok("page written", fs.existsSync(path.join(SITE, rel)));
  const page = read(rel);
  const title = attr(page, /<title>([^<]*)<\/title>/);
  const desc = attr(page, /<meta name="description" content="([^"]*)">/);
  ok("has a title and a description", !!title && !!desc && desc.length > 50, title);
  titles.add(title); descs.add(desc);
  ok("canonical", page.includes('<link rel="canonical" href="' + url + '">'));
  for (const [hl, u] of [["en", ORIGIN + "changelog/"],
                         ["zh-Hans", ORIGIN + "zh/changelog/"],
                         ["x-default", ORIGIN + "changelog/"]]) {
    ok("hreflang " + hl, page.includes('<link rel="alternate" hreflang="' + hl + '" href="' + u + '">'));
  }
  const crumbs = jsonld(page).find((b) => b["@type"] === "BreadcrumbList");
  ok("BreadcrumbList ends at this page", !!crumbs &&
     crumbs.itemListElement[crumbs.itemListElement.length - 1].item === url &&
     crumbs.itemListElement[0].item === base);
  const dates = [...page.matchAll(/<article class="cl-entry" id="[^"]+"(?: lang="[^"]+")?>\s*<h2><a href="#[^"]+"><time datetime="(\d{4}-\d{2}-\d{2})">/g)]
    .map((m) => m[1]);
  ok("every CHANGELOG.md entry is listed", dates.length === clDates.length,
     dates.length + " of " + clDates.length);
  ok("entries are newest first", dates.every((d, i) => i === 0 || dates[i - 1] >= d));
  ok("same multiset of dates as CHANGELOG.md",
     JSON.stringify([...dates].sort()) === JSON.stringify([...clDates].sort()));
  ok("no template placeholder leaked", !/\{\{[A-Z_]+\}\}/.test(page));
  const fallback = (page.match(/<article class="cl-entry" id="[^"]+" lang="en">/g) || []).length;
  if (L.code === "en") {
    ok("English entries carry no lang override", !/class="cl-entry" id="[^"]+" lang=/.test(page));
  } else {
    // Translated entries are matched by date + English title; every heading in
    // CHANGELOG.zh-CN.md must reach the page, and only untranslated entries
    // may fall back to English, with the page saying how many.
    const zhHeads = fs.readFileSync(path.join(REPO, "CHANGELOG.zh-CN.md"), "utf8")
      .split("\n").filter((l) => l.startsWith("## ")).map((l) => l.slice(3).replace(/^\S+\s+\S+\s+/, ""));
    const shown = [...page.matchAll(/<time datetime="[^"]+">[^<]+<\/time><\/a> \u2014 ([^<]*)<\/h2>/g)].map((m) => m[1]);
    const esc = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
    const plain = (h) => esc(h.replace(/`([^`]+)`/g, "$1"));
    const strip = (h) => h.replace(/<[^>]+>/g, "");
    ok("every translated entry is shown in Chinese",
       zhHeads.every((h) => shown.map(strip).includes(plain(h))), zhHeads.length + " translations");
    ok("translated + English fallbacks = all entries",
       zhHeads.length + fallback === clDates.length, zhHeads.length + " + " + fallback + " of " + clDates.length);
    ok("untranslated note shown only when something falls back",
       (fallback > 0) === page.includes("暂以英文显示"));
    ok("no blanket 'entries are in English' notice", !page.includes("各条目以英文记录"));
  }
  ok("in sitemap.xml", sitemap.includes("<loc>" + url + "</loc>"));
  ok("in llms.txt", llms.includes(url));
  const about = read(L.prefix + "about/index.html");
  const main = (about.match(/<main\b[\s\S]*?<\/main>/) || [""])[0];
  ok("linked from the About page body", main.includes('href="../changelog/"'));
  const homeMain = (home.match(/<main\b[\s\S]*?<\/main>/) || [""])[0];
  ok("not linked from the homepage body", !homeMain.includes("changelog/"));
}

/* ---------------------------------------------------------------------------
 * Dataset / benchmark pages, the /datasets/ index and the guides.
 */
const text = (h) => h.replace(/<[^>]+>/g, "").replace(/&amp;/g, "&").replace(/&lt;/g, "<")
  .replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&#39;/g, "'")
  .replace(/\s+/g, " ").trim();
const mainOf = (h) => (h.match(/<main\b[\s\S]*?<\/main>/) || [""])[0];
const fileFor = (u) => path.join(SITE, u.slice(ORIGIN.length), "index.html");
/* Resolve every relative href in a page to a site URL (or null if outside). */
function internalLinks(h, pageUrl) {
  const out = [];
  for (const m of mainOf(h).matchAll(/href="([^"#?]*)(?:[?#][^"]*)?"/g)) {
    const href = m[1];
    if (/^(https?:|mailto:)/.test(href)) continue;
    out.push(new URL(href || "./", pageUrl).href);
  }
  return out;
}
const newUrls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])
  .filter((u) => /\/(datasets|benchmarks|guides)\//.test(u));

for (const L of LANGS) {
  const base = ORIGIN + L.prefix;
  const mine = newUrls.filter((u) => u.startsWith(base) && (L.prefix || !u.startsWith(ORIGIN + "zh/")));
  const resources = mine.filter((u) => /\/(datasets|benchmarks)\/[^/]+\/$/.test(u));
  const guides = mine.filter((u) => /\/guides\/[^/]+\/$/.test(u));
  console.log("\n[" + L.code + "] dataset, benchmark and guide pages");
  ok("/datasets/ and /guides/ in sitemap", mine.includes(base + "datasets/") && mine.includes(base + "guides/"));
  ok("at least one dataset and one benchmark page", resources.some((u) => u.includes("/datasets/")) &&
     resources.some((u) => u.includes("/benchmarks/")), resources.length + " pages");
  ok("eight guides", guides.length === 8, String(guides.length));

  const home = read(L.prefix + "index.html");
  const homeLd = jsonld(home).find((b) => b["@type"] === "DataCatalog") || {};
  const ptitles = new Set(), pdescs = new Set();
  const inbound = {};
  let bad = [];
  for (const url of mine) {
    const f = fileFor(url);
    if (!fs.existsSync(f)) { bad.push(url + ": file missing"); continue; }
    const h = fs.readFileSync(f, "utf8");
    const title = attr(h, /<title>([^<]*)<\/title>/);
    const desc = attr(h, /<meta name="description" content="([^"]*)">/);
    if (!title || ptitles.has(title)) bad.push(url + ": title missing or duplicate");
    if (!desc || desc.length < (L.code === "zh" ? 25 : 50) || pdescs.has(desc)) bad.push(url + ": description missing, short or duplicate");
    ptitles.add(title); pdescs.add(desc);
    if (!h.includes('<link rel="canonical" href="' + url + '">')) bad.push(url + ": canonical");
    const rel = url.slice(base.length);
    for (const [hl, u] of [["en", ORIGIN + rel], ["zh-Hans", ORIGIN + "zh/" + rel], ["x-default", ORIGIN + rel]]) {
      if (!h.includes('<link rel="alternate" hreflang="' + hl + '" href="' + u + '">')) bad.push(url + ": hreflang " + hl);
    }
    const blocks = jsonld(h);
    const crumbs = blocks.find((b) => b["@type"] === "BreadcrumbList");
    if (!crumbs || crumbs.itemListElement[0].item !== base ||
        crumbs.itemListElement[crumbs.itemListElement.length - 1].item !== url) bad.push(url + ": BreadcrumbList");
    if (/\{\{[A-Z_]+\}\}/.test(h)) bad.push(url + ": placeholder leaked");
    for (const target of internalLinks(h, url)) {
      if (!target.startsWith(ORIGIN)) continue;
      const tf = path.join(SITE, target.slice(ORIGIN.length), target.endsWith("/") ? "index.html" : "");
      if (!fs.existsSync(tf)) bad.push(url + ": broken internal link " + target);
      if (target !== url) (inbound[target] = inbound[target] || []).push(url);
    }
    const main = mainOf(h);
    if (resources.includes(url)) {
      /* Benchmarks are challenges, not datasets: CreativeWork. */
      const wantType = url.includes("/benchmarks/") ? "CreativeWork" : "Dataset";
      const ds = blocks.find((b) => b["@type"] === wantType);
      if (!ds) { bad.push(url + ": no " + wantType + " JSON-LD"); continue; }
      const h1 = text((main.match(/<h1>([\s\S]*?)<\/h1>/) || ["", ""])[1]);
      const lede = text((main.match(/<p class="lede">([\s\S]*?)<\/p>/) || ["", ""])[1]);
      if (ds.name !== h1) bad.push(url + ": " + wantType + " name != h1");
      if (ds.description !== lede) bad.push(url + ": " + wantType + " description != visible lede");
      if (ds.url !== url) bad.push(url + ": " + wantType + " url");
      if (ds.license && !(main.includes('href="' + ds.license + '"') || text(main).includes(ds.license)))
        bad.push(url + ": license not visible");
      [].concat(ds.identifier || []).forEach((id) => {
        if (!main.includes(id.replace("https://doi.org/", ""))) bad.push(url + ": identifier not visible");
      });
      (ds.citation || []).forEach((c) => { if (!text(main).includes(c.name)) bad.push(url + ": citation not visible"); });
      (ds.sameAs || []).forEach((u) => { if (!main.includes('href="' + u + '"')) bad.push(url + ": sameAs not visible"); });
      /* The catalog link lives on the property its type allows:
         includedInDataCatalog is Dataset-only; a benchmark (CreativeWork)
         points at the catalog with isPartOf instead. */
      const catalog = wantType === "CreativeWork" ? ds.isPartOf : ds.includedInDataCatalog;
      if (!catalog || catalog["@id"] !== homeLd["@id"])
        bad.push(url + ": catalog link does not point at the homepage DataCatalog");
    }
    if (guides.includes(url)) {
      const faq = blocks.find((b) => b["@type"] === "FAQPage");
      const art = blocks.find((b) => b["@type"] === "Article");
      const sec = (main.match(/<section class="faq">([\s\S]*?)<\/section>/) || ["", ""])[1];
      const pairs = [...sec.matchAll(/<h3>([\s\S]*?)<\/h3>\s*<p>([\s\S]*?)<\/p>/g)].map((m) => [text(m[1]), text(m[2])]);
      if (!faq || !pairs.length || faq.mainEntity.length !== pairs.length ||
          faq.mainEntity.some((q, i) => q.name !== pairs[i][0] || q.acceptedAnswer.text !== pairs[i][1]))
        bad.push(url + ": FAQPage JSON-LD does not match the visible FAQ");
      const shown = attr(main, /<p class="updated">[^<]*<time datetime="(\d{4}-\d{2}-\d{2})">/);
      if (!art || !shown || art.dateModified !== shown) bad.push(url + ": visible last-updated date != Article dateModified");
      if (!/<table class="grid"/.test(main)) bad.push(url + ": no comparison table");
      if (!/href="\.\.\/\.\.\/topics\/[^"]+\/"/.test(main) && !/href="\.\.\/\.\.\/datasets\//.test(main))
        bad.push(url + ": links to no topic or dataset page");
    }
    if (llms.indexOf(url) === -1 && L.code === "en") bad.push(url + ": not in llms.txt");
  }
  ok("every new page: title, description, canonical, hreflang, BreadcrumbList, links",
     bad.length === 0, bad.slice(0, 5).join("; ") || (mine.length + " pages"));
  ok("titles and descriptions unique", ptitles.size === mine.length && pdescs.size === mine.length);

  const idx = read(L.prefix + "datasets/index.html");
  ok("/datasets/ links every dataset and benchmark page",
     resources.every((u) => idx.includes('href="../' + u.slice(base.length) + '"')), resources.length + " pages");
  const gidx = read(L.prefix + "guides/index.html");
  ok("/guides/ links every guide", guides.every((u) => gidx.includes('href="../' + u.slice(base.length) + '"')));
  const about = mainOf(read(L.prefix + "about/index.html"));
  ok("About links /datasets/ and /guides/", about.includes('href="../datasets/"') && about.includes('href="../guides/"'));
  // Index pages (/datasets/, /benchmarks/, /guides/) are reached from the
  // footer on every page, not from other pages' main content.
  const orphans = mine.filter((u) => ![base + "datasets/", base + "benchmarks/", base + "guides/"].includes(u) &&
                                     !(inbound[u] || []).length);
  ok("no orphan pages", orphans.length === 0, orphans.join(", "));
  // Topic pages link the dataset pages they list and the relevant guides.
  let topicLinks = 0, topicBroken = [];
  // Topic hub directories only: topics/ also holds the index page itself.
  for (const t of fs.readdirSync(path.join(SITE, L.prefix, "topics"), { withFileTypes: true })
                    .filter((d) => d.isDirectory()).map((d) => d.name)) {
    const tu = base + "topics/" + t + "/";
    const th = read(L.prefix + "topics/" + t + "/index.html");
    for (const target of internalLinks(th, tu)) {
      if (/\/(datasets|benchmarks|guides)\//.test(target)) {
        topicLinks++;
        if (!fs.existsSync(path.join(SITE, target.slice(ORIGIN.length), "index.html"))) topicBroken.push(target);
      }
    }
  }
  ok("topic pages link dataset/benchmark pages and guides", topicLinks > 0 && !topicBroken.length,
     topicLinks + " links" + (topicBroken.length ? ", broken: " + topicBroken.join(", ") : ""));
  // The homepage links the new pages only from its Datasets, Benchmarks and
  // Learning tabs, which web/app.js renders from data.json: a row's `page`
  // and the Guides group. Exactly these links: every page row and guide, plus
  // the /guides/ index, nothing else, and each resolves to a built page.
  const homeMain = mainOf(home);
  const data = JSON.parse(read(L.prefix + "data.json"));
  const pageRels = [].concat(data.datasets, data.benchmarks).filter((r) => r.page).map((r) => r.page);
  const G = data.guides || {};
  const homeRels = pageRels.concat((G.items || []).map((g) => g.url), G.index ? [G.index] : []);
  const wantRels = resources.concat(guides).map((u) => u.slice(base.length)).concat(["guides/"]);
  const same = (a, b) => a.length === b.length && [...a].sort().join("|") === [...b].sort().join("|");
  ok("homepage links exactly the dataset/benchmark pages, the guides and /guides/",
     same(homeRels, wantRels), pageRels.length + " entries + " + (G.items || []).length + " guides + index");
  const missing = homeRels.filter((r) => !fs.existsSync(path.join(SITE, L.prefix, r, "index.html")));
  ok("every homepage detail/guide link resolves to a built page", missing.length === 0, missing.join(", "));
  // P1: the Datasets/Benchmarks tabs also carry a static index fallback
  // link (shown until home.json loads), so those two index rels are legal.
  const allowed = new Set(wantRels.concat(["datasets/", "benchmarks/"]));
  // graph/... links belong to the Graph tab (graph/datasets/ is a graph page,
  // not the /datasets/ directory), so they are not counted here.
  const stray = [...homeMain.matchAll(/href="(?!https?:|graph\/)([^"]*(?:datasets|guides|benchmarks)\/[^"]*)"/g)]
    .map((m) => m[1].replace(/^\.\//, "")).filter((h) => !allowed.has(h));
  ok("homepage body: no other link to the new pages", stray.length === 0, stray.join(", "));
}

/* ---------------------------------------------------------------------------
 * Curated lineage pages (/graph/lineage/<id>/): forking family trees
 * on a pan/zoom canvas (cards positioned at build time, one versioned
 * lineage.js viewport controller) with a full-text reading list below.
 * Scoped strictly to the /graph/lineage/ prefix — the
 * dataset/benchmark/guide sweep above keys on URL segments and must
 * never grow to cover these (the 2026-10-22 /graph/datasets/ incident),
 * so lineage pages get their own block instead.
 */
const lineageUrls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])
  .filter((u) => u.includes("/graph/lineage/"));

for (const L of LANGS) {
  const base = ORIGIN + L.prefix;
  const mine = lineageUrls.filter((u) => u.startsWith(base) && (L.prefix || !u.startsWith(ORIGIN + "zh/")));
  console.log("\n[" + L.code + "] curated lineage pages");
  ok("at least one lineage page in the sitemap", mine.length > 0, mine.length + " pages");
  const ltitles = new Set(), ldescs = new Set();
  const gindex = read(L.prefix + "graph/index.html");
  let bad = [];
  for (const url of mine) {
    const f = fileFor(url);
    if (!fs.existsSync(f)) { bad.push(url + ": file missing"); continue; }
    const h = fs.readFileSync(f, "utf8");
    const title = attr(h, /<title>([^<]*)<\/title>/);
    const desc = attr(h, /<meta name="description" content="([^"]*)">/);
    if (!title || ltitles.has(title)) bad.push(url + ": title missing or duplicate");
    if (!desc || ldescs.has(desc)) bad.push(url + ": description missing or duplicate");
    ltitles.add(title); ldescs.add(desc);
    if (!h.includes('<link rel="canonical" href="' + url + '">')) bad.push(url + ": canonical");
    const rel = url.slice(base.length);
    for (const [hl, u] of [["en", ORIGIN + rel], ["zh-Hans", ORIGIN + "zh/" + rel], ["x-default", ORIGIN + rel]]) {
      if (!h.includes('<link rel="alternate" hreflang="' + hl + '" href="' + u + '">')) bad.push(url + ": hreflang " + hl);
    }
    const crumbs = jsonld(h).find((b) => b["@type"] === "BreadcrumbList");
    if (!crumbs || crumbs.itemListElement[crumbs.itemListElement.length - 1].item !== url)
      bad.push(url + ": BreadcrumbList does not end at this page");
    if (/\{\{[A-Z_]+\}\}/.test(h)) bad.push(url + ": placeholder leaked");
    // Canvas structure: every expectation is read from the page's own
    // embedded layout JSON, never hardcoded, so a future lineage with
    // a different tree passes unchanged.
    const lm = h.match(/<script type="application\/json" class="tree-layout">([\s\S]*?)<\/script>/);
    if (!lm) bad.push(url + ": tree layout JSON missing");
    else {
      let lay = null;
      try { lay = JSON.parse(lm[1]); } catch (e) { bad.push(url + ": layout JSON unparseable"); }
      if (lay) {
        const papers = lay.nodes.filter((n) => !n.group).length;
        const count = (re) => (h.match(re) || []).length;
        if (count(/class="tree-viewport"/g) !== 1) bad.push(url + ": tree-viewport != 1");
        if (count(/class="tn-node"/g) !== papers) bad.push(url + ": tn-node != paper nodes (" + papers + ")");
        if (count(/class="tn-group"/g) !== lay.nodes.length - papers) bad.push(url + ": tn-group != group boxes");
        const svg = (h.match(/<svg class="tree-edges"[\s\S]*?<\/svg>/) || [""])[0];
        if ((svg.match(/<path/g) || []).length !== lay.edges.length) bad.push(url + ": svg paths != edges");
        if (lay.edges.length !== lay.nodes.length - 1) bad.push(url + ": edges != nodes - 1");
        if (count(/class="tn-label"/g) !== lay.edges.length) bad.push(url + ": tn-label != edges");
        if (count(/class="lr-item"/g) !== papers) bad.push(url + ": reading entries != paper nodes");
        if (!/lineage\.js\?v=[0-9a-f]{10}/.test(h)) bad.push(url + ": versioned lineage.js missing");
      }
    }
    if (!gindex.includes('href="' + rel.slice("graph/".length) + '"'))
      bad.push(url + ": graph index does not link it (orphan)");
    for (const target of internalLinks(h, url)) {
      if (!target.startsWith(ORIGIN)) continue;
      const tf = path.join(SITE, target.slice(ORIGIN.length), target.endsWith("/") ? "index.html" : "");
      if (!fs.existsSync(tf)) bad.push(url + ": broken internal link " + target);
    }
    if (L.code === "en" && !llms.includes(url)) bad.push(url + ": not in llms.txt");
  }
  ok("every lineage page: title, description, canonical, hreflang, BreadcrumbList, index link, working links",
     bad.length === 0, bad.slice(0, 5).join("; ") || (mine.length + " pages"));
  ok("lineage titles and descriptions unique", ltitles.size === mine.length && ldescs.size === mine.length);
}

/* The visible language switcher, on every page in the sitemap: its link
 * must point at the SAME page in the other language — the page's own
 * hreflang alternate — never at that language's homepage. (Regression
 * check: the switcher was once built once per language from the language
 * root alone and shared by every page, so switching from any subpage
 * dropped the reader on the other homepage.) */
{
  console.log("\nlanguage switcher");
  const bad = [];
  const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  for (const u of urls) {
    const file = path.join(SITE, u.slice(ORIGIN.length), u.endsWith("/") ? "index.html" : "");
    if (!fs.existsSync(file)) { bad.push(u + ": page missing"); continue; }
    const h = fs.readFileSync(file, "utf8");
    const other = u.startsWith(ORIGIN + "zh/") ? "en" : "zh-Hans";
    const alt = attr(h, new RegExp('<link rel="alternate" hreflang="' + other + '" href="([^"]+)"'));
    const sw = attr(h, /<span class="lang-switch"><a href="([^"]+)"/);
    if (!sw) bad.push(u + ": no language switcher");
    else if (sw !== alt) bad.push(u + ": switcher " + sw + " != alternate " + alt);
  }
  ok("every page's language switcher points at the same page in the other language",
     bad.length === 0, bad.slice(0, 5).join("; ") || (urls.length + " pages"));
}

/* Section pages: each homepage tab also as a standalone, indexable page
 * (/toolkits/, /benchmarks/, /learning/, /teams/, /graph/). Each must be
 * canonical to itself with both hreflang editions, in the sitemap, linked
 * from every page's footer, and carry every row of its section, written at
 * build time (search engines see the table without running app.js). */
{
  for (const L of LANGS) {
    console.log("\n[" + L.code + "] section pages");
    const data = JSON.parse(read(L.prefix + "data.json"));
    const home = read(L.prefix + "index.html");
    const want = { toolkits: data.toolkits.length, benchmarks: data.benchmarks.length,
                   learning: data.learning.length, teams: data.teams.length };
    const bad = [];
    for (const sec of ["toolkits", "benchmarks", "learning", "teams", "graph"]) {
      const url = ORIGIN + L.prefix + sec + "/";
      const h = read(L.prefix + sec + "/index.html");
      if (!h.includes('<link rel="canonical" href="' + url + '">')) bad.push(sec + ": canonical");
      for (const [hl, u] of [["en", ORIGIN + sec + "/"], ["zh-Hans", ORIGIN + "zh/" + sec + "/"]])
        if (!h.includes('<link rel="alternate" hreflang="' + hl + '" href="' + u + '">')) bad.push(sec + ": hreflang " + hl);
      if (!sitemap.includes("<loc>" + url + "</loc>")) bad.push(sec + ": not in sitemap");
      if (!home.includes('href="./' + sec + '/"') && !home.includes('href="' + sec + '/"')) bad.push(sec + ": not linked from the homepage footer");
      if (!h.includes('<p class="panel-intro">')) bad.push(sec + ": no shared intro");
      const main = mainOf(h);
      if (sec === "teams") {
        const n = (main.match(/<li class="team" id="team-/g) || []).length;
        if (n !== want.teams) bad.push(sec + ": " + n + " team cards, want " + want.teams);
      } else if (want[sec] !== undefined) {
        const rows = (main.match(/<tbody>[\s\S]*?<\/tbody>/g) || []).join("").match(/<tr[\s>]/g) || [];
        if (rows.length !== want[sec]) bad.push(sec + ": " + rows.length + " rows, want " + want[sec]);
      }
    }
    ok("toolkits, benchmarks, learning, teams, graph: canonical, hreflang, sitemap, footer link, every row",
       bad.length === 0, bad.join("; ") || "5 pages");
  }
}

/* Sub-page nav underline: every page built from page.html carries
 * data-nav links, and exactly the current section's link (if any) is
 * marked aria-current="page" — the underline the homepage tabs get from
 * aria-selected. A page with no section (changelog, about, ...) marks
 * none; a page marking two, or the wrong one, fails here. (This is the
 * regression test for the missing underline on /graph/ and friends:
 * the nav used to be plain links with no current-state at all.) */
{
  console.log("\nsub-page nav current section");
  const SECTION = { graph: "graph", datasets: "datasets", benchmarks: "benchmarks",
                    toolkits: "toolkits", learning: "learning", teams: "teams", news: "news" };
  const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  const bad = [];
  for (const u of urls) {
    const file = path.join(SITE, u.slice(ORIGIN.length), u.endsWith("/") ? "index.html" : "");
    if (!fs.existsSync(file)) continue;
    const h = fs.readFileSync(file, "utf8");
    if (!h.includes("data-nav=")) continue;
    const marked = [...h.matchAll(/data-nav="([^"]+)" aria-current="page"/g)].map((m) => m[1]);
    const rel = u.slice(ORIGIN.length).replace(/^zh\//, "");
    const want = SECTION[rel.split("/")[0]];
    if (marked.length > 1) bad.push(u + ": " + marked.length + " marked");
    else if (want && (marked.length !== 1 || marked[0] !== want)) bad.push(u + ": want " + want + ", got " + (marked[0] || "none"));
    else if (!want && marked.length !== 0) bad.push(u + ": unexpected mark " + marked[0]);
  }
  ok("every sub-page marks exactly its own nav section (or none)",
     bad.length === 0, bad.slice(0, 5).join("; ") || (urls.length + " pages"));
}

/* Cache-busting and sitemap dates. Every page's shared stylesheet and
 * scripts carry ?v=<content hash>, so a deploy never pairs new HTML with a
 * cached old app.js / styles.css (GitHub Pages: max-age=600). And
 * <lastmod> is the content date from data/meta.yaml, not the build date. */
{
  console.log("\ncore asset versions and sitemap dates");
  const CORE = ["styles.css", "search.js", "app.js", "chrome.js", "lang.js"];
  const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  const bad = [];
  for (const u of urls) {
    const file = path.join(SITE, u.slice(ORIGIN.length), u.endsWith("/") ? "index.html" : "");
    if (!fs.existsSync(file)) continue;
    const h = fs.readFileSync(file, "utf8");
    for (const a of CORE) {
      const refs = [...h.matchAll(new RegExp('(?:href|src)="(?:[^"?#]*/)?' + a.replace(".", "\\.") + '(\\?v=[0-9a-f]{10})?"', "g"))];
      refs.filter((m) => !m[1]).forEach(() => bad.push(u + ": unversioned " + a));
    }
  }
  ok("every page references its stylesheet and scripts with ?v=<hash>",
     bad.length === 0, bad.slice(0, 5).join("; ") || (urls.length + " pages"));
  const meta = fs.readFileSync(path.join(REPO, "data", "meta.yaml"), "utf8");
  const updated = (meta.match(/^last_updated:\s*["']?([0-9-]{10})/m) || [])[1];
  const lastmods = new Set([...sitemap.matchAll(/<lastmod>([^<]+)<\/lastmod>/g)].map((m) => m[1]));
  ok("sitemap <lastmod> is data/meta.yaml last_updated",
     lastmods.size === 1 && lastmods.has(updated), [...lastmods].join(", ") + " vs " + updated);
}

/* Every page's meta description is unique within its language (the 17
 * topic graph pages once shared one sentence), and /topics/ is a real
 * index of the topic hubs rather than a 404. */
{
  console.log("\ndescriptions and the topics index");
  const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1]);
  const seen = new Map();
  const dup = [];
  const tooLong = [];
  const badTitle = [];
  for (const u of urls) {
    const file = path.join(SITE, u.slice(ORIGIN.length), u.endsWith("/") ? "index.html" : "");
    if (!fs.existsSync(file)) continue;
    const h = fs.readFileSync(file, "utf8");
    const d = attr(h, /<meta name="description" content="([^"]*)"/);
    const key = (u.startsWith(ORIGIN + "zh/") ? "zh|" : "en|") + d;
    if (seen.has(key)) dup.push(u + " = " + seen.get(key)); else seen.set(key, u);
    /* Search results show ~155 characters (English) / ~80 (Chinese) of the
       decoded text: measure after unescaping, or a "&" (raw "&amp;") would
       cost four characters it does not cost a reader. */
    const limit = u.startsWith(ORIGIN + "zh/") ? 80 : 155;
    const plain = d ? d.replace(/&amp;/g, "&").replace(/&lt;/g, "<").replace(/&gt;/g, ">")
      .replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&#39;/g, "'") : "";
    if (plain && plain.length > limit) tooLong.push(u + ": " + plain.length + " chars");
    /* Deep pages carry the short suffix; only the two homepages keep the
       long "title — tagline" form. */
    if (u !== ORIGIN && u !== ORIGIN + "zh/") {
      const t = attr(h, /<title>([^<]*)<\/title>/);
      if (!t || !t.endsWith(" | Awesome CT")) badTitle.push(u + ": " + (t || "no title"));
    }
  }
  ok("every sitemap page has its own meta description", dup.length === 0, dup.slice(0, 3).join("; ") || (urls.length + " pages"));
  ok("meta descriptions fit the search snippet (155 en / 80 zh)", tooLong.length === 0, tooLong.slice(0, 3).join("; "));
  ok("deep-page titles end with the short suffix", badTitle.length === 0, badTitle.slice(0, 3).join("; "));
  for (const L of LANGS) {
    const hubs = urls.filter((u) => new RegExp("^" + ORIGIN + L.prefix + "topics/[^/]+/$").test(u));
    const idx = path.join(SITE, L.prefix, "topics", "index.html");
    const h = fs.existsSync(idx) ? fs.readFileSync(idx, "utf8") : "";
    ok("[" + L.code + "] /topics/ exists, is in the sitemap and links every topic page",
       h && urls.includes(ORIGIN + L.prefix + "topics/") &&
       hubs.every((u) => h.includes('href="../' + u.slice((ORIGIN + L.prefix).length) + '"')),
       hubs.length + " topic pages");
  }
}

/* The custom 404: one bilingual page at the site root, served for any
 * unknown path. Its links must be root-relative (a relative "./" would
 * resolve against the missing path), it carries no canonical, hreflang or
 * og:url, it is noindex, and its switcher links to both homepages. */
{
  console.log("\ncustom 404");
  const f = path.join(SITE, "404.html");
  ok("404.html written", fs.existsSync(f));
  const h = fs.existsSync(f) ? fs.readFileSync(f, "utf8") : "";
  const head = h.split("</head>")[0];
  ok("404: no canonical", !h.includes('rel="canonical"'));
  ok("404: no hreflang alternates in head", !head.includes('rel="alternate" hreflang='));
  ok("404: no og:url", !h.includes('property="og:url"'));
  ok("404: noindex", h.includes('<meta name="robots" content="noindex">'));
  ok("404: absolute links to the homepages and topics",
     h.includes('href="/"') && h.includes('href="/zh/"') &&
     h.includes('href="/topics/"') && h.includes('href="/zh/topics/"'));
  ok("404: stylesheet is root-relative", h.includes('href="/styles.css?v='));
  ok("404: skip link", h.includes('class="skip" href="#main"'));
  ok("404: Chinese section is lang-tagged", h.includes('<section lang="zh-Hans">'));
  ok("404: switcher links both homepages",
     h.includes('href="/" hreflang="en"') && h.includes('href="/zh/" hreflang="zh-Hans"'));
  ok("404: analytics beacon present", h.includes("cloudflareinsights.com/beacon.min.js"));
}

/* Paper pages (P2, 2027-01-02): /papers/ index + one page per paper per
 * language, ScholarlyArticle + BreadcrumbList, hreflang pair, in sitemap;
 * topic FAQPage matches the visible FAQ; changelog RSS + llms-full exist.
 * Paper pages mark no top-nav section (papers live in the footer/home). */
{
  console.log("\npaper pages + P4 quick wins");
  const papers = JSON.parse(read("data.json")).papers || [];
  const bad = [];
  for (const L of LANGS) {
    const base = ORIGIN + L.prefix;
    const idx = read(L.prefix + "papers/index.html");
    if (!idx.includes('rel="canonical" href="' + base + 'papers/"'))
      bad.push(L.code + " papers index canonical");
    for (const p of papers) {
      const rel = "papers/" + p.id + "/";
      if (!sitemap.includes("<loc>" + base + rel + "</loc>"))
        bad.push(base + rel + " not in sitemap");
      const h = read(L.prefix + rel + "index.html");
      const ld = jsonld(h);
      const art = ld.find((b) => b["@type"] === "ScholarlyArticle");
      if (!art || art.url !== base + rel) bad.push(base + rel + " ScholarlyArticle");
      const crumbs = ld.find((b) => b["@type"] === "BreadcrumbList");
      const items = crumbs ? crumbs.itemListElement.map((x) => x.item) : [];
      if (!(items.length === 3 && items[1] === base + "papers/"))
        bad.push(base + rel + " crumbs " + items.join(" > "));
      if (!h.includes('hreflang="zh-Hans"') || !h.includes('hreflang="en"'))
        bad.push(base + rel + " hreflang pair");
      if (/data-nav="[^"]+" aria-current="page"/.test(h))
        bad.push(base + rel + " marks a nav section");
      if (!idx.includes('href="../papers/' + p.id + '/"') &&
          !idx.includes('href="../../papers/' + p.id + '/"') &&
          !idx.includes("papers/" + p.id + "/"))
        bad.push(L.code + " papers index missing " + p.id);
      if (bad.length > 8) break;
    }
    const topic = read(L.prefix + "topics/sparse-view/index.html");
    if (!topic.includes('<section class="faq">') ||
        !jsonld(topic).some((b) => b["@type"] === "FAQPage"))
      bad.push(L.code + " topic FAQ/FAQPage missing");
    const feed = read(L.prefix + "changelog/feed.xml");
    if (!feed.includes("<rss") || !feed.includes("feed.xsl"))
      bad.push(L.code + " changelog feed");
    const cl = read(L.prefix + "changelog/index.html");
    if (!cl.includes('type="application/rss+xml"'))
      bad.push(L.code + " changelog autodiscovery");
  }
  const full = read("llms-full.txt");
  if (!full.includes("## Papers") || !full.includes(papers[0].id))
    bad.push("llms-full.txt incomplete");
  if (!llms.includes(ORIGIN + "llms-full.txt")) bad.push("llms.txt -> llms-full");
  if (!llms.includes(ORIGIN + "papers/")) bad.push("llms.txt -> papers index");
  const home = read("index.html");
  const org = jsonld(home).find((b) => b["@type"] === "Organization");
  if (!org || !org.logo || !String(org.logo.url || "").endsWith("og-image.png"))
    bad.push("Organization logo missing");
  ok("paper pages, topic FAQ, changelog RSS, llms-full, org logo",
     bad.length === 0, bad.slice(0, 5).join("; ") ||
     (papers.length + " papers x2 + indexes"));
}

/* llms.txt lists every public index: the privacy page, the bare topics
 * index and one graph page per topic. */
{
  console.log("\nllms.txt coverage");
  ok("llms.txt links /privacy/", llms.includes(ORIGIN + "privacy/"));
  ok("llms.txt links the bare /topics/ index", llms.includes(ORIGIN + "topics/"));
  const topics = JSON.parse(read("data.json")).topics || [];
  const missing = topics.filter((t) => !llms.includes(ORIGIN + "graph/topic/" + t.id + "/"));
  ok("llms.txt links every /graph/topic/<id>/ page", missing.length === 0,
     missing.map((t) => t.id).join(", ") || (topics.length + " topics"));
}


/* CT-013/CT-018 regressions: JSON-LD breadcrumbs mirror the visible ones
 * (benchmarks through /benchmarks/, topic pages through /topics/),
 * gated datasets never claim isAccessibleForFree, CC0 1.0 maps to its
 * canonical URL, and the noscript Markdown link renders as an anchor. */
{
  console.log("\nstructured-data breadcrumb/access regressions (CT-013/CT-018)");
  const bad = [];
  for (const L of LANGS) {
    const base = ORIGIN + L.prefix;
    const urls = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1])
      .filter((u) => u.startsWith(base) && (L.prefix || !u.startsWith(ORIGIN + "zh/")));
    for (const u of urls) {
      const rel = u.slice(base.length);
      const file = path.join(SITE, L.prefix, rel, "index.html");
      if (!fs.existsSync(file)) continue;
      const h = fs.readFileSync(file, "utf8");
      const crumbs = jsonld(h).find((b) => b["@type"] === "BreadcrumbList");
      const items = crumbs ? crumbs.itemListElement.map((x) => x.item) : [];
      if (/^benchmarks\/[^/]+\/$/.test(rel) &&
          !(items.length === 3 && items[1] === base + "benchmarks/"))
        bad.push(u + ": benchmark crumbs " + items.join(" > "));
      if (/^topics\/[^/]+\/$/.test(rel) &&
          !(items.length === 3 && items[1] === base + "topics/"))
        bad.push(u + ": topic crumbs " + items.join(" > "));
      const ds = jsonld(h).find((b) => b["@type"] === "Dataset");
      if (ds && /restricted|request access|requires registration|login\/subscription/i.test(ds.description || "") &&
          ds.isAccessibleForFree === true)
        bad.push(u + ": gated dataset claims isAccessibleForFree");
      if (ds && /CC0/.test(h) && ds.license === "CC0 1.0")
        bad.push(u + ": CC0 1.0 licence not mapped to its URL");
    }
    const home = read(L.prefix + "index.html");
    if (!home.includes('<a href="./data.json">data.json</a>') || home.includes("[data.json]"))
      bad.push(L.code + ": noscript data.json link is not a real anchor");
  }
  // Named cases from the audit, checked directly so a rename cannot
  // silently drop the coverage above.
  const gated = jsonld(read("datasets/ct-rate/index.html"))
    .find((b) => b["@type"] === "Dataset") || {};
  if (gated.isAccessibleForFree !== false)
    bad.push("CT-RATE isAccessibleForFree=" + gated.isAccessibleForFree);
  const cc0 = jsonld(read("datasets/ct-cmm-benchmark/index.html"))
    .find((b) => b["@type"] === "Dataset") || {};
  if (cc0.license !== "https://creativecommons.org/publicdomain/zero/1.0/")
    bad.push("CT-CMM CC0 licence=" + cc0.license);
  ok("benchmark/topic crumbs, gated access, CC0 URL, noscript link",
     bad.length === 0, bad.slice(0, 5).join("; ") || "all pages");
}

/* CT-011: every topic link in the READMEs must resolve. "other" and
   "related" have no hub page (build_site.TOPIC_SKIP), so the README grid
   links them to the homepage ?topic= filter; a /topics/<id>/ link whose
   page was never built is a 404 shipped in both languages. */
{
  const bad = [];
  for (const readme of ["README.md", "README.zh-CN.md"]) {
    const text = fs.readFileSync(path.join(REPO, readme), "utf8");
    const re = /computedtomography\.org\/(zh\/)?topics\/([a-z0-9-]+)\//g;
    let m;
    while ((m = re.exec(text))) {
      const rel = (m[1] || "") + "topics/" + m[2] + "/index.html";
      if (!fs.existsSync(path.join(SITE, rel))) bad.push(readme + " → /" + rel.replace("index.html", ""));
    }
    for (const id of ["other", "related"]) {
      if (!text.includes("?topic=" + id)) bad.push(readme + " lacks ?topic=" + id + " link");
    }
  }
  ok("README topic links resolve (no hub-less 404s)", bad.length === 0, bad.join("; ") || "both READMEs");
}


/* Toolkit pages + dataset thickening (P3, 2027-01-02): one page per
 * toolkit per language with SoftwareSourceCode, in sitemap; dataset
 * pages carry distribution + access section; guides = 8. */
{
  console.log("\ntoolkit pages + dataset thickening");
  const toolkits = JSON.parse(read("data.json")).toolkits || [];
  const bad = [];
  const slugify = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  for (const L of LANGS) {
    const base = ORIGIN + L.prefix;
    for (const r of toolkits) {
      const rel = "toolkits/" + slugify(r.name) + "/";
      if (!sitemap.includes("<loc>" + base + rel + "</loc>"))
        bad.push(base + rel + " not in sitemap");
      const h = read(L.prefix + rel + "index.html");
      const soft = jsonld(h).find((b) => b["@type"] === "SoftwareSourceCode");
      if (!soft || soft.url !== base + rel) bad.push(base + rel + " SoftwareSourceCode");
      if (!h.includes('hreflang="zh-Hans"') || !h.includes('hreflang="en"'))
        bad.push(base + rel + " hreflang pair");
      if (bad.length > 8) break;
    }
    const ds = read(L.prefix + "datasets/2detect/index.html");
    const dld = jsonld(ds).find((b) => b["@type"] === "Dataset") || {};
    if (!dld.distribution || !dld.distribution.contentUrl)
      bad.push(L.code + " 2DeteCT distribution missing");
    if (!ds.includes('id="access"')) bad.push(L.code + " 2DeteCT access section");
    const lp = read(L.prefix + "datasets/lodopab-ct/index.html");
    if (!lp.includes('class="bibtex"')) bad.push(L.code + " LoDoPaB BibTeX missing");
  }
  if (!llms.includes(ORIGIN + "toolkits/")) bad.push("llms.txt -> toolkits");
  ok("toolkit pages, dataset distribution/access/BibTeX",
     bad.length === 0, bad.slice(0, 5).join("; ") || (toolkits.length * 2 + " toolkit pages"));
}

console.log("\nacross languages");
ok("titles are unique per language", titles.size === LANGS.length);
ok("descriptions are unique per language", descs.size === LANGS.length);

console.log("\n%d passed, %d failed", pass, failures.length);
if (failures.length) {
  failures.forEach((f) => console.log("  ✗ " + f));
  process.exit(1);
}
console.log("seo checks passed ✓");
