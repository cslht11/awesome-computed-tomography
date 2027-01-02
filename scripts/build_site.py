#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Build the static website into site/.

Reads data/*.yaml (via export_site_data.build_payload, so the site and
README.md can never disagree) plus site.config.yml, and writes:

    site/index.html     the page; the latest papers are server-rendered so
                        it works without JavaScript and is crawlable, and
                        the full payload loads from home.json (P1 slimming:
                        the homepage HTML stays under 200 KB)
    site/styles.css
    site/search.js     the search core (shared by the paper tab and the top box)
    site/app.js
    site/data.json      the same payload as a standalone file
    site/robots.txt
    site/sitemap.xml
    site/.nojekyll
    site/CNAME          only when a custom domain is configured

Switching to a custom domain is a one-line change in site.config.yml followed
by a rebuild — every absolute URL (canonical, og:url, JSON-LD, sitemap,
robots.txt) is derived from that single origin.

Usage:
    python scripts/build_site.py
    python scripts/build_site.py --url https://ct-awesome.org/
"""

import argparse
import datetime
import hashlib
import html
import io
import json
import os
import re
import sys
from collections import Counter

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build import load, fill, validate_lineages  # noqa: E402
from export_site_data import build_payload  # noqa: E402
import i18n  # noqa: E402
import changelog  # noqa: E402
import resource_pages as RP  # noqa: E402
import brand_assets  # noqa: E402
import graph as graph_mod  # noqa: E402
import lineage_tree  # noqa: E402
import graph_slices as graph_slices_mod  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
OUT = os.path.join(ROOT, "site")
CONFIG = os.path.join(ROOT, "site.config.yml")

# The two legends used to be constants in build.py; they now live in
# data/i18n/en.yaml so the README can render them in any language. Until the
# site grows its own per-language pages it simply uses the English ones, and
# both outputs stay in step because they read the same source.
_EN = i18n.load(i18n.SOURCE)
PAPERS_LEGEND = _EN.readme("legendPapers", "")
DATASET_LEGEND = _EN.readme("legendDatasets", "")

PAPER_LINK_LABELS = ("paper", "code", "project", "data")
# The same labels app.js renders after it runs (web/app.js LINK_LABEL):
# the pre-rendered static lists must already carry them, or the first
# paint shows English on the Chinese site until the re-render lands.
PAPER_LINK_LABELS_ZH = {"paper": "论文", "code": "代码", "project": "项目", "data": "数据"}


def paper_link_label(k, code):
    """A paper/code/project/data link label in the page's language."""
    if code == "zh":
        return PAPER_LINK_LABELS_ZH.get(k, k)
    return k

# ui.* keys that are inserted verbatim: they carry their own markup and would
# be broken by escaping. Everything else is HTML-escaped on the way out.
RAW_UI = {"footLegal", "pressSlash"}
# ui.* keys written as inline Markdown, so they may use `code`, **bold**,
# [link](url).
MD_UI = {"noscript"}
# The payload.ui key set (JS_UI) now lives in i18n.py, so the site build and
# the standalone data export publish identical `ui` dictionaries.

# <meta name="keywords"> when an overlay does not carry its own.
DEFAULT_KEYWORDS = ("computed tomography, CT reconstruction, sparse-view CT, "
                    "limited-angle tomography, low-dose CT, metal artifact reduction, "
                    "cone-beam CT, deep learning, awesome list")


# ------------------------------------------------------------------ helpers
def read(path):
    with io.open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def write_bytes(path, data):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    with open(path, "wb") as f:
        f.write(data)


def esc(s):
    return html.escape(str(s), quote=True)


def md_inline(text):
    """The legends in build.py are Markdown; the site needs HTML. Same words,
    so the README and the page cannot drift apart."""
    out = esc(text)
    # Inline Markdown links ([data.json](./data.json) in the noscript
    # string): render a real anchor. Only relative, root-relative,
    # fragment, http(s) and mailto targets link; anything else stays text.
    def _link(m):
        label, target = m.group(1), m.group(2)
        if re.match(r"^(?:https?://|mailto:|\./|\.\./|/|#)", target):
            ext = ' target="_blank" rel="noopener"' if target.startswith(("http://", "https://")) else ""
            return '<a href="%s"%s>%s</a>' % (target, ext, label)
        return m.group(0)
    out = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, out)
    out = out.replace("`", "\x00")
    out = re.sub(r"\x00([^\x00]+)\x00", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = italics(out)
    out = re.sub(r"\s+", " ", out).strip()
    return out


# *emphasis* and _emphasis_. Kept identical to mdInline() in web/app.js. The
# delimiters must sit at word edges, so snake_case names, URLs and products
# such as 3*4 are left alone (a scan of every note and legend found only
# intended emphasis when this was added).
_EM_STAR = re.compile(r"(?<![\w*])\*(?![\s*])([^*\n]+?)(?<!\s)\*(?![\w*])", re.ASCII)
_EM_UNDER = re.compile(r"(?<![\w])_(?![\s_])([^_\n]+?)(?<!\s)_(?![\w])", re.ASCII)


def italics(out):
    out = _EM_STAR.sub(r"<em>\1</em>", out)
    return _EM_UNDER.sub(r"<em>\1</em>", out)


def top_for(ov, code, key, fallback):
    """Top-level strings (tagline, description): English keeps the wording in
    site.config.yml, which is what the site has always shipped; the other
    languages take the overlay, falling back through English to that same value.
    """
    if code == i18n.SOURCE:
        return fallback
    return ov.top(key, fallback)


def ui_placeholder(key):
    """``menuAria`` -> ``{{UI_MENU_ARIA}}``."""
    return "{{UI_%s}}" % re.sub(r"(?<!^)(?=[A-Z])", "_", key).upper()


def ui_subs(ov, shared):
    """Every ``{{UI_*}}`` placeholder filled for one language.

    The key set comes from English, the source of truth, so a template cannot
    ask for a string that no translation will ever carry.
    """
    out = {}
    for key in sorted((i18n.load(i18n.SOURCE).data.get("ui") or {})):
        v = fill(ov.ui(key), shared)
        if key in MD_UI:
            v = md_inline(v)
        elif key not in RAW_UI:
            v = esc(v)
        out[ui_placeholder(key)] = v
    return out


def js_ui(ov):
    """payload.ui: the strings web/app.js renders at run time."""
    return i18n.js_ui(ov)


def abbr_title(p):
    """Mirror build.py: 'DM4CT: Benchmarking ...' -> abbr DM4CT + rest."""
    name = p.get("abbr")
    # Inline TeX like "$K$-NeAS" shows as plain text: drop the $ delimiters.
    title = re.sub(r"\$([^$]+)\$", r"\1", p["title"])
    if name and title.lower().startswith(name.lower()):
        head = title.strip().split()[0].rstrip(".,:;").lower() if title.strip() else ""
        if head == name.lower():
            rest = title[len(name):].lstrip(" \t\r\n:,\u2014\u2013-")
            m = re.search(r"\(([^()]*)\)\s*$", rest)
            if m:
                body = m.group(1).strip().lower()
                low = name.lower()
                if body == low or body.endswith(": " + low) or body.split(", ")[-1] == low:
                    rest = rest[:m.start()].rstrip(" ,;")
            if rest:
                return name, rest
            return name, title
    return name, title


def safe_json(obj, indent=None):
    """JSON that is safe to inline in a <script> block.

    '<' cannot legally appear outside a string in JSON, so escaping every one
    of them as \\u003c is lossless and makes '</script>' (or '<!--') impossible.
    """
    text = json.dumps(obj, ensure_ascii=False, indent=indent,
                      separators=None if indent else (",", ":"))
    return text.replace("<", "\\u003c")


# ------------------------------------------------------------------ rendering
# Papers server-rendered on the homepage. The full list lives at /papers/
# (and in home.json for search/filter); 30 keeps the homepage HTML under
# the 200 KB budget while the newest work is visible without JavaScript.
HOME_LATEST = 30

# Topics with no hub page of their own (also used by the topic renderer).
TOPIC_SKIP = ("other", "related")


def home_json(payload):
    """The homepage payload as a standalone compact JSON file (home.json).

    Unlike the old inline payload it keeps the paper blurbs: only the
    latest HOME_LATEST titles are server-rendered with a `title=` tooltip,
    so the hover cards for the rest need the blurb from here. Returns
    (text, cache-buster) so the homepage can point at a hashed URL and a
    deploy never pairs new HTML with a cached payload."""
    text = json.dumps(payload, ensure_ascii=False,
                      separators=(",", ":")) + "\n"
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]


def render_static_papers(payload, ov, limit=HOME_LATEST):
    """The latest `limit` papers as static HTML (payload order is already
    newest first). app.js replaces this with the full filtered list once
    home.json loads and the reader searches or filters."""
    rows = []
    for p in payload["papers"][:limit]:
        name, title = abbr_title(p)
        # The title is plain text now: it used to be a link to the same URL as
        # the `paper` link below it. Where we have a blurb, `title=` gives
        # readers without JavaScript the browser's own tooltip, and app.js
        # upgrades it to a hover card when it runs.
        blurb = p.get("blurb")
        head = ""
        if name:
            head += '<span class="abbr">%s</span>' % esc(name)
        if blurb:
            # No aria-label: it would replace the title as the accessible
            # name, so a screen reader heard every paper as the same phrase.
            # app.js upgrades this tooltip to a hover card (data-blurb)
            # once home.json — which carries every blurb — has loaded.
            head += ('<span class="p-titletext has-blurb" tabindex="0"'
                     ' role="button" data-id="%s" title="%s">%s</span>'
                     % (esc(p["id"]), esc(blurb), esc(title)))
        else:
            head += '<span class="p-titletext">%s</span>' % esc(title)

        meta = ['<span class="venue%s">%s</span>'
                % (" is-preprint" if p["preprint"] else "",
                   esc(p["venue"] or ov.ui("venuePreprint", "preprint"))),
                '<span class="sep">\u00b7</span>',
                str(p["year"])]
        if p["topics"]:
            names = " \u00b7 ".join(
                dict((t["id"], t["name"]) for t in payload["topics"]).get(t, t)
                for t in p["topics"])
            meta += ['<span class="sep">\u00b7</span>',
                     '<span class="topics">%s</span>' % esc(names)]

        links = "".join(
            '<a href="%s" class="%s" target="_blank" rel="noopener">%s</a>'
            % (esc(p["links"][k]), k, paper_link_label(k, ov.code))
            for k in PAPER_LINK_LABELS if p["links"].get(k))

        rows.append(
            '<li class="paper">\n'
            '<p class="p-title">%s</p>\n'
            '<p class="p-meta">%s</p>\n'
            '<div class="p-links">%s</div>\n'
            '</li>' % (head, "".join(meta), links))
    return "\n".join(rows)


def render_static_topics(payload):
    """Topic hub links for the homepage before/without JavaScript: the
    #topics host app.js later fills with filter chips. Topics without a
    hub page (other/related) link to the homepage filter instead."""
    out = []
    for t in payload["topics"]:
        if not t.get("count"):
            continue
        href = ("?topic=" + t["id"]) if t["id"] in TOPIC_SKIP \
            else ("topics/" + t["id"] + "/")
        out.append('<a class="chip chip-link" href="%s">%s'
                   '<span class="n">%s</span></a>'
                   % (esc(href), esc(t["name"]), t["count"]))
    return "".join(out)


# --------------------------------------------------- section pages
# /toolkits/, /benchmarks/, /learning/, /teams/: each homepage tab also as a
# page of its own, so search engines can index the section (a ?tab= URL is the
# homepage to them). The tables mirror web/app.js (renderToolkits,
# renderBenchmarks, renderLearning) column for column, but are written at
# build time, so the page reads without JavaScript.
SECTION_PAGES = ("toolkits", "benchmarks", "learning", "teams")
TOOLKIT_GROUP_ORDER = ("engines", "classical", "learning", "simulation",
                       "correction", "platforms")      # = build.TOOLKIT_GROUPS


def _ext(url, text):
    return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(url), text)


def _grid(cols, rows, tbody_extra="", row_ids=None):
    """cols: [(label, css class or "")]; rows: [[cell html]] (as app.js's
    renderTable: class, then data-label for the phone card layout).
    row_ids: optional ids, one per row, emitted as <tr id="..."> so a
    section table can be deep-linked (the /toolkits/ rows)."""
    head = "".join("<th>%s</th>" % esc(lab) for lab, _ in cols)
    body = "".join(
        "<tr%s>%s</tr>" % ((' id="%s"' % esc(rid)) if rid else "",
                           "".join(
            '<td%s data-label="%s">%s</td>' % ((' class="%s"' % c) if c else "", esc(lab), cell)
            for (lab, c), cell in zip(cols, r)))
        for r, rid in zip(rows, row_ids or [None] * len(rows)))
    return ('<table class="grid"><thead><tr>%s</tr></thead>%s<tbody>%s</tbody></table>'
            % (head, tbody_extra, body))


def render_section_tables(payload, ov, section, root, rp_table=None):
    """The table(s) of one homepage tab as static HTML; ``root`` prefixes
    this site's own links (detail pages, guides)."""
    u = ov.ui
    if section == "toolkits":
        cols = [(u("tableToolkit", "Toolkit"), ""), (u("tableLanguage", "Language"), ""),
                (u("tableLicense", "License"), "lic"), (u("tableStars", "Stars"), "n"),
                (u("tableNotes", "Notes"), "note")]

        def row(r):
            # Name links to the toolkit's own page (P3); the repository
            # stays one click away there and via the [site] link.
            nm = '<a href="%stoolkits/%s/">%s</a>' % (
                root, RP.slugify(r["name"]), esc(r.get("label") or r["name"]))
            if r.get("homepage"):
                nm += ' <a href="%s" target="_blank" rel="noopener" title="%s"><span class="mono">[site]</span></a>' % (
                    esc(r["homepage"]), esc(u("homepageTitle", "homepage")))
            return [nm, esc(r.get("language") or "-"), esc(r.get("license") or "-"),
                    "-" if r.get("stars") is None else str(r["stars"]), md_inline(r.get("note") or "")]
        out, seen = [], set()
        groups = [(g, u("toolkitGroup" + g[0].upper() + g[1:], g)) for g in TOOLKIT_GROUP_ORDER]
        groups.append((None, u("toolkitGroupOther", "Other")))
        for gid, label in groups:
            rows = [r for r in payload["toolkits"]
                    if (r.get("group") == gid if gid else r["name"] not in seen)]
            rows.sort(key=lambda r: -(r.get("stars") or 0))
            if not rows:
                continue
            seen.update(r["name"] for r in rows)
            out.append('<h3 class="toolkit-group">%s (%d)</h3>' % (esc(label), len(rows)))
            # Row ids: the graph and the teams page link ../toolkits/#<slug>.
            out.append(_grid(cols, [row(r) for r in rows],
                             row_ids=[RP.slugify(r["name"]) for r in rows]))
        return "\n".join(out)
    G = payload.get("guides") or {}

    def resource_name(r):
        label = esc(r.get("label") or r["name"])
        if not r.get("page"):
            return _ext(r["url"], label)
        html_ = '<a href="%s%s">%s</a>' % (root, esc(r["page"]), label)
        if r.get("url"):
            html_ += (' <a class="ext" href="%s" target="_blank" rel="noopener" title="%s">'
                      '<span class="mono">%s</span></a>'
                      % (esc(r["url"]), esc(G.get("officialTitle") or "official page"),
                         esc(G.get("official") or "[official]")))
        return html_
    if section == "benchmarks":
        cols = [(u("tableBenchmark", "Benchmark / Challenge"), ""), (u("tableYear", "Year"), "n"),
                (u("tableTasks", "Tasks"), "tasks"), (u("tableNotes", "Notes"), "note")]
        rows = sorted(payload["benchmarks"], key=lambda b: -(b.get("year") or 0))
        return _grid(cols, [[resource_name(b), "-" if b.get("year") is None else str(b["year"]),
                             esc(", ".join(b.get("tasks") or []) or "-"), md_inline(b.get("note") or "")]
                            for b in rows])
    if section == "learning":
        order = {"book": 1, "course": 2, "tutorial": 3, "tool": 4, "list": 5}
        cols = [(u("tableResource", "Resource"), ""), (u("tableType", "Type"), "n"),
                (u("tableNotes", "Notes"), "note")]
        rows = sorted(payload["learning"], key=lambda l: (order.get(l.get("type"), 9),
                                                          (l.get("label") or l["name"]).lower()))
        guides = ""
        if G.get("items"):
            lab = lambda i: ' data-label="%s"' % esc(cols[i][0])
            guides = ('<tbody class="grp-guides"><tr class="grp-head"><th colspan="3" scope="rowgroup">%s '
                      '<a href="%s%s">%s \u2192</a></th></tr>%s</tbody>'
                      % (esc(G["label"]), root, esc(G["index"]), esc(G["indexLabel"]),
                         "".join('<tr><td%s><a href="%s%s">%s</a></td><td class="n"%s>%s</td>'
                                 '<td class="note"%s>%s</td></tr>'
                                 % (lab(0), root, esc(g["url"]), esc(g["title"]), lab(1), esc(G["kind"]),
                                    lab(2), esc(g["note"])) for g in G["items"])))
        return _grid(cols, [[_ext(l["url"], esc(l.get("label") or l["name"])), esc(l.get("type") or "-"),
                             md_inline(l.get("note") or "")] for l in rows], tbody_extra=guides)
    if section == "teams":
        return ('<p class="panel-intro">%s</p>' % md_inline(ov.readme("legendTeams", ""))
                + render_static_teams(payload, ov, root, rp_table))
    raise ValueError(section)


TEAM_REGIONS = (("north-america", "regionNorthAmerica", "North America"),
                ("europe", "regionEurope", "Europe"),
                ("asia", "regionAsia", "Asia"))


def render_static_teams(payload, ov, root="./", rp_table=None):
    """Server-rendered team cards, grouped by region (like the paper list:
    readable and crawlable without JavaScript).

    Work references point at the work itself: a paper links to its primary
    URL (there is no /p/<id>/ page on this site); a toolkit links to the
    toolkits index (there is no per-toolkit page); a dataset or benchmark
    links to its own page when it has one, else to its index. ``root`` is
    the path back to the language root from the page this renders on.
    """
    teams = payload.get("teams") or []
    if not teams:
        return ""
    by_id = dict((p["id"], p) for p in payload["papers"])
    topic_names = dict((t["id"], t["name"]) for t in payload["topics"])

    def work_links(tm):
        works = tm.get("works") or {}
        out = []
        for pid in works.get("papers") or []:
            p = by_id.get(pid)
            if not p:
                continue
            url = paper_url(p)
            label = esc(paper_label(p))
            out.append('<a href="%s" target="_blank" rel="noopener">%s</a>'
                       % (esc(url), label) if url else label)
        # Datasets/benchmarks link to their own page when they have one;
        # without one they link out to the source, as the table rows do —
        # a link to the bare index would say nothing about which entry
        # this is (and the homepage test forbids stray index links).
        rows = {r["name"]: r for t in ("datasets", "benchmarks")
                for r in payload.get(t) or []}
        for table in ("toolkits", "datasets", "benchmarks"):
            for n in works.get(table) or []:
                if table == "toolkits":
                    # Deep-link to the toolkit's row on the section page.
                    href = root + "toolkits/#" + RP.slugify(n)
                    out.append('<a href="%s">%s</a>' % (esc(href), esc(n)))
                    continue
                rel = (rp_table or {}).get((table, n))
                if rel:
                    out.append('<a href="%s%s">%s</a>' % (esc(root), esc(rel), esc(n)))
                elif (rows.get(n) or {}).get("url"):
                    out.append('<a href="%s" target="_blank" rel="noopener">%s</a>'
                               % (esc(rows[n]["url"]), esc(n)))
                else:
                    out.append(esc(n))
        return out

    bits = []
    for region, key, default in TEAM_REGIONS:
        group = [tm for tm in teams if tm["region"] == region]
        if not group:
            continue
        bits.append('<h3 class="region-head">%s</h3>'
                    % esc(ov.ui(key, default)))
        bits.append('<ul class="teams">')
        for tm in group:
            name = tm.get("label") or tm["name"]
            head = '<a href="%s" target="_blank" rel="noopener">%s</a>' \
                % (esc(tm["homepage"]), esc(name))
            if tm.get("name_zh"):
                head += ' <span class="t-namezh" lang="zh-Hans">%s</span>' % esc(tm["name_zh"])
            if tm["status"] == "legacy":
                head += ' <span class="t-badge">%s</span>' \
                    % esc(ov.ui("teamsLegacy", "Legacy"))
            where = " \u00b7 ".join(x for x in (tm["institution"],
                                               ", ".join(y for y in
                                                         (tm["city"], tm["country"]) if y)) if x)
            meta = ['<span class="t-where">%s</span>' % esc(where)]
            meta += ['<span class="sep">\u00b7</span>',
                     '<span class="t-pi">%s %s</span>'
                     % (esc(ov.ui("teamsLead", "Led by")),
                        esc(", ".join(tm["pi"])))]
            if tm["focus"]:
                meta += ['<span class="sep">\u00b7</span>',
                         '<span class="topics">%s</span>' % esc(" \u00b7 ".join(
                             topic_names.get(t, t) for t in tm["focus"]))]
            rows = ['<li class="team" id="team-%s">' % esc(tm["id"]),
                    '<p class="t-name">%s</p>' % head,
                    '<p class="t-meta">%s</p>' % "".join(meta),
                    '<p class="t-intro">%s</p>' % esc(tm["intro"])]
            links = work_links(tm)
            if links:
                rows.append('<p class="t-works"><span class="t-works-label">%s</span> %s</p>'
                            % (esc(ov.ui("teamsInLibrary", "In this library:")),
                               " \u00b7 ".join(links)))
            if tm.get("software"):
                rows.append('<p class="t-software">%s</p>' % md_inline(tm["software"]))
            rows.append("</li>")
            bits.append("\n".join(rows))
        bits.append("</ul>")
    return "\n".join(bits)


def desc_short(text, code):
    """Meta description, cut to the length search results show: 155
    characters in English, 80 in Chinese, at a sentence boundary."""
    return RP.short_text(text or "", 80 if code == "zh" else 155)


def analytics_beacon(cfg, base):
    """Cloudflare Web Analytics beacon, as an inline loader that only fires
    on the site's own host (mirrored in scripts/resource_pages.py, which
    cannot import it from here). Empty when no token is configured."""
    token = cfg.get("analytics_token")
    if not token:
        return ""
    return ("<script>if(location.hostname===new URL(%s).hostname){"
            "var s=document.createElement('script');"
            "s.src='https://static.cloudflareinsights.com/beacon.min.js';"
            "s.dataset.cfBeacon=JSON.stringify({token:%s});"
            "document.head.appendChild(s);}</script>"
            % (json.dumps(base), json.dumps(token)))


def render_head(cfg, payload, base, root, entry, langs, ov, tokens):
    """``base`` is this language's own canonical URL, ``root`` the site origin
    the hreflang alternates are built from. ``tokens`` holds the live counts,
    so a description can say {papers} instead of a number that goes stale."""
    title = top_for(ov, entry["code"], "title", cfg["title"])
    # Counts are filled in rather than written out: a description that spells
    # out "289 papers" is stale the moment the next paper lands, and this text
    # is what search engines show. site.config.yml's own description carries no
    # placeholders, so filling it is a no-op.
    desc = desc_short(re.sub(r"\s+", " ",
                             fill(top_for(ov, entry["code"], "description",
                                          cfg["description"]), tokens)).strip(),
                      entry["code"])
    canonical = base
    default = i18n.default_language(langs)
    hreflang = "".join(
        '<link rel="alternate" hreflang="%s" href="%s">'
        % (esc(e["hreflang"]), esc(i18n.url_for(root, e)))
        for e in langs)
    hreflang += ('<link rel="alternate" hreflang="x-default" href="%s">'
                 % esc(i18n.url_for(root, default)))
    hreflang += ('<link rel="alternate" type="application/rss+xml" '
                 'title="News" href="%snews/feed.xml">' % esc(base))
    # Maintainer Person: only the existing public identity (the GitHub
    # handle), per the maintainer's 2026-12-29 decision — no real name,
    # no ORCID, no email. The project itself stays an Organization.
    ld_person = {
        "@context": "https://schema.org",
        "@type": "Person",
        "@id": base + "#maintainer",
        "name": cfg.get("author", "cslht11"),
        "sameAs": ["https://github.com/" + cfg.get("author", "cslht11")],
    }
    ld_org = {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": base + "#organization",
        "name": cfg["title"],
        "url": base,
        "sameAs": [cfg["repo_url"]],
        "logo": {"@type": "ImageObject", "url": root + "og-image.png"},
        "maintainer": {"@id": base + "#maintainer"},
    }
    ld_site = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": title,
        "url": base,
        "description": desc,
        "inLanguage": entry["hreflang"],
        "publisher": {"@id": base + "#organization"},
        "license": cfg["content_license_url"],
        "copyrightHolder": {"@id": base + "#organization"},
    }
    # No ItemList of the papers: every item pointed off-site (DOIs, arXiv),
    # which no search feature uses, and it was the page's third copy of the
    # titles (~120 KB). The DataCatalog below and data.json describe them.

    ld_catalog = render_datacatalog(cfg, payload, base, entry, ov, tokens,
                                    title, desc)

    bits = [
        "<title>%s \u2014 %s</title>" % (esc(title), esc(top_for(ov, entry["code"], "tagline", cfg["tagline"]))),
        '<meta name="description" content="%s">' % esc(desc),
        '<link rel="canonical" href="%s">' % esc(canonical),
        hreflang,
        '<meta name="robots" content="index,follow,max-snippet:180,max-image-preview:large">',
        '<meta name="googlebot" content="index,follow,max-snippet:180,max-image-preview:large">',
        '<meta name="author" content="%s">' % esc(cfg.get("author", "")),
        '<meta name="keywords" content="%s">'
        % esc(re.sub(r"\s+", " ", ov.top("keywords", DEFAULT_KEYWORDS)).strip()),
        '<meta property="og:site_name" content="%s">' % esc(title),
        '<meta property="og:type" content="website">',
        '<meta property="og:url" content="%s">' % esc(canonical),
        '<meta property="og:title" content="%s \u2014 %s">' % (esc(title), esc(top_for(ov, entry["code"], "tagline", cfg["tagline"]))),
        '<meta property="og:description" content="%s">' % esc(desc),
        '<meta property="og:locale" content="%s">' % esc(entry["og_locale"]),
        brand_assets.head_brand(root),
        '<meta name="twitter:title" content="%s \u2014 %s">' % (esc(title), esc(top_for(ov, entry["code"], "tagline", cfg["tagline"]))),
        '<meta name="twitter:description" content="%s">' % esc(desc),
        '<link rel="license" href="%s">' % esc(cfg["content_license_url"]),
        '<link rel="alternate" type="application/json" href="./data.json" title="Machine-readable dataset">',
        '<script type="application/ld+json">%s</script>' % safe_json(ld_person),
        '<script type="application/ld+json">%s</script>' % safe_json(ld_org),
        '<script type="application/ld+json">%s</script>' % safe_json(ld_site),
        '<script type="application/ld+json">%s</script>' % safe_json(ld_catalog),
    ]

    # Search-engine ownership tags (Google Search Console HTML-tag method).
    # Removing this un-verifies the site, so keep it.
    gsv = cfg.get("google_site_verification")
    if gsv:
        bits.append('<meta name="google-site-verification" content="%s">' % esc(gsv))
    msv = cfg.get("bing_site_verification")
    if msv:
        bits.append('<meta name="msvalidate.01" content="%s">' % esc(msv))

    alt_locale = next((e["og_locale"] for e in langs if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">' % esc(alt_locale))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    return "\n".join(bits)


def render_datacatalog(cfg, payload, base, entry, ov, tokens, title, desc):
    """Homepage DataCatalog JSON-LD.

    Every number is filled from the live payload (the same counts as the stat
    tiles), dateModified is data/meta.yaml's last_updated (the "Updated" tile),
    and name/description are the page's own <title> and meta description, so
    the structured data cannot say anything the page does not. The three
    datasets are the three tables the homepage shows: papers, datasets and
    benchmarks.
    """
    org = {"@id": base + "#organization"}
    updated = str(tokens["updated"])
    common = {
        "inLanguage": entry["hreflang"],
        "license": cfg["content_license_url"],
        "isAccessibleForFree": True,
        "creator": org,
        "publisher": org,
        "dateModified": updated,
        "distribution": {
            "@type": "DataDownload",
            "encodingFormat": "application/json",
            "contentUrl": base + "data.json",
        },
    }

    def dataset(key, url):
        d = {
            "@type": "Dataset",
            "@id": base + "#dataset-" + key,
            "name": ov.ui("ld%sName" % key.title()),
            "description": re.sub(r"\s+", " ", fill(ov.ui("ld%sDesc" % key.title()), tokens)).strip(),
            "url": url,
        }
        d.update(common)
        return d

    return {
        "@context": "https://schema.org",
        "@type": "DataCatalog",
        "@id": base + "#datacatalog",
        "name": title,
        "url": base,
        "description": desc,
        "inLanguage": entry["hreflang"],
        "license": cfg["content_license_url"],
        "isAccessibleForFree": True,
        "dateModified": updated,
        "creator": org,
        "publisher": org,
        "dataset": [
            dataset("papers", base),
            dataset("datasets", base + "datasets/#datasets"),
            dataset("benchmarks", base + "benchmarks/"),
        ],
    }


PAGES = ("about", "contact", "privacy")


def render_sitemap(urls, lastmod):
    body = "".join(
        "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n"
        "    <changefreq>%s</changefreq>\n    <priority>%s</priority>\n  </url>\n"
        % (esc(u), lastmod, f, pr) for u, f, pr in urls)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + body + '</urlset>\n')


def render_robots(base):
    # No Crawl-delay: Googlebot ignores it, and it only throttles the
    # crawlers that honour it for no benefit.
    return "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % base


def render_llms(cfg, base, c, topics, topic_pages=(), rp_pages=(), rp_guides=(), payload=None, lineages=(), graph_papers=None):
    """site/llms.txt: a plain-Markdown map of the site for AI answer engines
    (llmstxt.org proposal). Counts and topics come from the same payload as the
    page, so it cannot go stale. Cheap to ship; its effect is unproven.
    ``graph_papers`` is the number of paper nodes in the knowledge graph
    (the classic subset, not the whole library)."""
    # The graph is a classic subset of the library, so say so with the
    # real count rather than implying every paper is graphed.
    if graph_papers is not None:
        graph_desc = ("%d of the directory's %d papers — the classic subset —"
                      % (graph_papers, c["papers"]))
    else:
        graph_desc = "the directory's classic papers"
    # Only the topics with a guide page get one; the rest (Other, Related)
    # are listed by name so the count cannot be misread as "all 20".
    no_guide = ", ".join(t["id"].capitalize() for t in topics
                         if t["id"] not in topic_pages)
    lines = [
        "# %s" % cfg["title"], "",
        "> A curated, verified directory of computed tomography (CT / CBCT /",
        "> micro-CT) reconstruction research: %d papers (%d-%d), %d toolkits,"
        % (c["papers"], c["year_min"], c["year_max"], c["toolkits"]),
        "> %d datasets, %d benchmarks and %d learning resources, grouped by"
        % (c["datasets"], c["benchmarks"], c["learning"]),
        "> problem and method family. Content licence: %s." % cfg["content_license"],
        "",
        "Entries are checked against Crossref, arXiv and publisher records. "
        "Last updated %s." % c["updated"], "",
        "## Directory", "",
        "- [Paper directory (English)](%s): searchable list of all papers, "
        "toolkits, datasets and benchmarks" % base,
        "- [Toolkits](%stoolkits/): %d open-source CT reconstruction "
        "toolkits and libraries, grouped by kind, each with its own page "
        "under %stoolkits/<slug>/ (Chinese editions under %szh/toolkits/)"
        % (base, c["toolkits"], base, base),
        "- [Benchmarks & challenges](%sbenchmarks/): %d CT reconstruction "
        "benchmarks and challenges" % (base, c["benchmarks"]),
        "- [Learning resources](%slearning/): %d books, courses, tutorials "
        "and tools, and this site's guides" % (base, c["learning"]),
        "- [Research teams](%steams/): %d research groups and labs behind "
        "the papers, toolkits and datasets in this directory"
        % (base, c.get("teams", 0)),
        "- [Knowledge graph](%sgraph/): how %s connect with the toolkits, "
        "datasets, benchmarks, teams, topics and authors, as small "
        "per-category graphs: a team backbone, dataset relations and one "
        "graph per topic (Chinese edition: %szh/graph/)"
        % (base, graph_desc, base),
        "- [Team backbone graph](%sgraph/backbone/): the knowledge graph's "
        "backbone — research teams, topics, toolkits and guides, and how "
        "they connect" % base,
        "- [Dataset relations graph](%sgraph/datasets/): which papers in "
        "the directory use which datasets and benchmarks, as a graph" % base,
    ]
    for lin in lineages or ():
        lines.append("- [Curated lineage: %s](%sgraph/lineage/%s/): %s "
                     "(Chinese edition: %szh/graph/lineage/%s/)"
                     % (lin_text(lin["title"], i18n.SOURCE), base, lin["id"],
                        re.sub(r"\s+", " ",
                               lin_text(lin["description"], i18n.SOURCE)).strip(),
                        base, lin["id"]))
    lines += [
        "- [论文目录（中文）](%szh/): Chinese edition of the same directory" % base,
        "- [About](%sabout/): scope, sourcing, verification and how to cite" % base,
        "- [Contact](%scontact/): how to suggest or correct an entry" % base,
        "- [Privacy](%sprivacy/): what happens to your information when you "
        "visit this site" % base,
        "- [Changelog](%schangelog/): every dated change to the list and the "
        "site, newest first (Chinese edition: %szh/changelog/)" % (base, base),
        "- [Papers index](%spapers/): all %d papers grouped by topic, each "
        "with its own page (venue, year, code, summary, related work; "
        "Chinese editions under %szh/papers/<id>/)" % (base, c["papers"], base),
        "- [News](%snews/): daily academic and industry news in CT "
        "reconstruction, plus deep dives on influential new papers, newest "
        "first (Chinese edition: %szh/news/; RSS: %snews/feed.xml)"
        % (base, base, base),
        "", "## Data", "",
        "- [llms-full.txt](%sllms-full.txt): the full catalogue as plain "
        "text — every paper, toolkit, dataset, benchmark, team and news "
        "item with links and notes, for AI answer engines" % base,
        "- [data.json](%sdata.json): machine-readable export of the full "
        "catalogue (English)" % base,
        "- [data.json (中文)](%szh/data.json): the same catalogue with Chinese "
        "notes" % base,
        "- [GitHub repository](%s): source YAML data; the site is generated "
        "from it" % cfg["repo_url"],
        "", "## Topics", "",
        "- [Topic index](%stopics/): all %d topics, %d with a guide page (%s)"
        % (base, len(topics), len(topic_pages), no_guide),
    ]
    for t in topics:
        if t["id"] in topic_pages:
            lines.append("- [%s](%stopics/%s/) (%d papers): %s"
                         % (t["name"], base, t["id"], t["count"], t["desc"]))
        else:
            lines.append("- %s (%d papers): %s" % (t["name"], t["count"], t["desc"]))
    if topic_pages:
        lines += ["", "Each linked topic page is a guide: a short introduction, "
                  "a start-here reading list, the topic's newest papers and the "
                  "matching datasets, benchmarks and toolkits. Chinese editions "
                  "are at %szh/topics/<topic>/." % base]
    lines += ["", "## Knowledge graph", "",
              "One small graph per topic — the full graph is split by category "
              "so each page stays fast. The index is at %sgraph/; every topic "
              "graph below has its Chinese edition at %szh/graph/topic/<topic>/."
              % (base, base)]
    for t in topics:
        lines.append("- [%s graph](%sgraph/topic/%s/): %d papers"
                     % (t["name"], base, t["id"], t["count"]))
    if rp_guides:
        lines += ["", "## Guides", "",
                  "- [Guides index](%sguides/): practical guides built from the "
                  "directory (Chinese editions under %szh/guides/)" % (base, base)]
        for g in rp_guides:
            lines.append("- [%s](%sguides/%s/): %s"
                         % (g["en"]["title"], base, g["slug"], re.sub(r"\s+", " ", g["en"]["description"]).strip()))
    if rp_pages:
        rows = dict(((t, r["name"]), r) for t in ("datasets", "benchmarks") for r in payload[t])
        lines += ["", "## Datasets and benchmarks", "",
                  "- [Datasets and benchmarks index](%sdatasets/): every dataset and "
                  "benchmark with a page of its own (Chinese editions under %szh/)" % (base, base)]
        for pg in rp_pages:
            r = rows[(pg["table"], pg["name"])]
            bits = [str(x) for x in (r.get("modality"), r.get("license"),
                                str(r["year"]) if pg["table"] == "benchmarks" and r.get("year") else None) if x]
            lines.append("- [%s](%s%s) (%s%s)" % (pg["name"], base, pg["rel"],
                         "dataset" if pg["table"] == "datasets" else "benchmark",
                         (", " + ", ".join(bits)) if bits else ""))
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------- topic pages
# One hub page per topic at /topics/<id>/ (and /zh/topics/<id>/). The prose
# (intro, "Start here" reasons, page strings) is hand-written in
# data/topics.yaml; the paper table, counts and related resources come from the
# same payload as the directory, so a page cannot fall out of step with it.
TOPICS_FILE = os.path.join(ROOT, "data", "topics.yaml")
# A catch-all is not a topic worth a hub page, and `related` is outside the
# list's scope (context only), so neither gets one.
TOPIC_PAPER_CAP = 30
RESOURCE_TABLES = (("datasets", "tasks", "kindDataset"),
                   ("benchmarks", "tasks", "kindBenchmark"),
                   ("toolkits", "tags", "kindToolkit"))


def load_topic_pages(payload):
    """data/topics.yaml, checked against the payload so a renamed paper id or
    dataset name fails the build instead of silently vanishing from a page."""
    if not os.path.exists(TOPICS_FILE):
        return None
    with io.open(TOPICS_FILE, encoding="utf-8") as f:
        doc = yaml.safe_load(f) or {}
    pages = doc.get("topics") or {}
    known = [t["id"] for t in payload["topics"]]
    paper_ids = set(p["id"] for p in payload["papers"])
    names = dict((tbl, set(r["name"] for r in payload[tbl]))
                 for tbl, _, _ in RESOURCE_TABLES)
    problems = []
    for tid, tp in pages.items():
        where = "data/topics.yaml: topic '%s'" % tid
        if tid not in known:
            problems.append("%s is not in data/meta.yaml" % where)
            continue
        for s in tp.get("start") or []:
            if s.get("id") not in paper_ids:
                problems.append("%s: start paper '%s' does not exist" % (where, s.get("id")))
        for tbl, extra in (tp.get("also") or {}).items():
            if tbl not in names:
                problems.append("%s: also.%s is not a table" % (where, tbl))
                continue
            for n in extra or []:
                if n not in names[tbl]:
                    problems.append("%s: also.%s '%s' does not exist" % (where, tbl, n))
        for lang in ("en", "zh"):
            for k in ("title", "description", "intro"):
                if not ((tp.get(lang) or {}).get(k) or "").strip():
                    problems.append("%s: %s.%s is empty" % (where, lang, k))
    for tid in known:
        if tid not in TOPIC_SKIP and tid not in pages:
            problems.append("data/topics.yaml: topic '%s' has no entry" % tid)
    if problems:
        print("TOPIC DATA INVALID:")
        for x in problems:
            print("  -", x)
        sys.exit(1)
    return doc


def topic_text(tp, code, key):
    """A topic's own text in this language, falling back to English."""
    return ((tp.get(code) or {}).get(key) or (tp.get(i18n.SOURCE) or {}).get(key) or "").strip()


def topic_strings(doc, code):
    s = dict((doc.get("strings") or {}).get(i18n.SOURCE) or {})
    s.update((doc.get("strings") or {}).get(code) or {})
    return s


def short_note(text, limit=240):
    """First sentence or two of a directory note, for a one-line list item."""
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= limit:
        return text
    out = ""
    for sent in re.split(r"(?<=[.!?。])\s+", text):
        if out and len(out) + len(sent) + 1 > limit:
            break
        out = (out + " " + sent).strip()
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0] + "\u2026"
    return out


def topic_resources(tp, payload):
    want = set(m.lower() for m in (tp.get("match") or []))
    also = tp.get("also") or {}
    out = []
    for tbl, field, kind in RESOURCE_TABLES:
        extra = set(also.get(tbl) or [])
        for r in payload[tbl]:
            tags = set(str(x).lower() for x in (r.get(field) or []))
            if (tags & want) or r["name"] in extra:
                out.append((kind, r))
    return out


def paper_url(p):
    l = p["links"]
    return l.get("paper") or l.get("project") or l.get("code") or l.get("data")


def paper_label(p):
    name, rest = abbr_title(p)
    title = re.sub(r"\$([^$]+)\$", r"\1", p["title"])
    if name and title.lower().startswith(name.lower() + ","):
        # "LoDoPaB-CT, a benchmark dataset ..." keeps its comma, matching
        # the citation name in the Dataset JSON-LD.
        return title
    return ("%s: %s" % (name, rest)) if name and rest != p["title"] and rest != name else (
        re.sub(r"\$([^$]+)\$", r"\1", p["title"]))


def topic_url(lang_base, tid):
    return "%stopics/%s/" % (lang_base, tid)


def render_topic_body(tid, tp, payload, code, s, ov, res_pages=None, guides=None, rs=None):
    """The <main> of one topic page. Links are relative ({{ROOT}} is ../../)."""
    topic = dict((t["id"], t) for t in payload["topics"])[tid]
    papers = [p for p in payload["papers"] if tid in p["topics"]]
    n = len(papers)
    shown = papers[:TOPIC_PAPER_CAP]
    by_id = dict((p["id"], p) for p in payload["papers"])
    pre = s.get("preprint", "preprint")
    fmt = lambda key, **kw: esc(s.get(key, "").replace("{n}", str(kw.get("n", n)))
                                .replace("{shown}", str(kw.get("shown", len(shown))))
                                .replace("{name}", kw.get("name", topic["name"])))

    def venue(p):
        return esc(p["venue"]) if p["venue"] else '<em>%s</em>' % esc(pre)

    def links(p):
        return " \u00b7 ".join(
            '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(p["links"][k]), paper_link_label(k, code))
            for k in PAPER_LINK_LABELS if p["links"].get(k))

    def ext(url, text):
        if not url:
            return esc(text)
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(url), esc(text))

    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / <a href="{{ROOT}}topics/">%s</a> / %s</p></nav>'
           % (esc(s.get("home", "Home")), esc(ov.ui("footTopics", "Topics")),
              esc(topic["name"])),
           '<h1>%s</h1>' % esc(topic["name"])]
    paras = [x.strip() for x in re.split(r"\n\s*\n", topic_text(tp, code, "intro")) if x.strip()]
    for i, para in enumerate(paras):
        out.append('<p%s>%s</p>' % (' class="lede"' if i == 0 else "",
                                    esc(re.sub(r"\s+", " ", para))))
    out.append('<p><a href="{{ROOT}}?topic=%s">%s</a></p>' % (esc(tid), fmt("viewAll")))

    start = tp.get("start") or []
    if start:
        out += ['<h2 id="start-here">%s</h2>' % esc(s.get("startHere", "Start here")),
                '<p>%s</p>' % esc(s.get("startHereLede", "")), "<ul>"]
        for item in start:
            p = by_id[item["id"]]
            why = (item.get(code) or item.get(i18n.SOURCE) or "").strip()
            extra = ""
            if p["links"].get("code"):
                extra = ' \u00b7 <a href="%s" target="_blank" rel="noopener">code</a>' % esc(p["links"]["code"])
            out.append('<li><strong>%s</strong> <span class="sep">(%s, %d%s)</span><br>%s</li>'
                       % (ext(paper_url(p), paper_label(p)), venue(p), p["year"], extra, esc(why)))
        out.append("</ul>")

    out += ['<h2 id="papers">%s</h2>' % esc(s.get("papers", "Papers")),
            '<p>%s</p>' % (fmt("papersLede") if n > len(shown) else fmt("papersLedeAll")),
            '<table class="grid"><thead><tr><th>%s</th><th>%s</th><th>%s</th><th>%s</th></tr></thead><tbody>'
            % (esc(s["colPaper"]), esc(s["colVenue"]), esc(s["colYear"]), esc(s["colLinks"]))]
    for p in shown:
        out.append('<tr><td>%s</td><td data-label="%s">%s</td><td class="n" data-label="%s">%d</td>'
                   '<td data-label="%s">%s</td></tr>'
                   % ('<a href="{{ROOT}}papers/%s/">%s</a>' % (esc(p["id"]), esc(paper_label(p))),
                      esc(s["colVenue"]), venue(p),
                      esc(s["colYear"]), p["year"], esc(s["colLinks"]), links(p)))
    out.append("</tbody></table>")
    out.append('<p><a href="{{ROOT}}?topic=%s">%s</a></p>' % (esc(tid), fmt("viewAll")))

    res = topic_resources(tp, payload)
    if res:
        out += ['<h2 id="resources">%s</h2>' % esc(s.get("resources", "")),
                '<p>%s</p>' % esc(s.get("resourcesLede", "")), "<ul>"]
        for kind, r in res:
            note = short_note(r.get("note") or "")
            own = (res_pages or {}).get((kind, r["name"]))
            if own:
                # A dataset or benchmark with a page of its own: link the page,
                # keep the official site one click away.
                name = ('<a href="{{ROOT}}%s">%s</a>' % (own, esc(r.get("label") or r["name"]))
                        + ' <span class="sep">(%s)</span>' % ext(r.get("url"), (rs or {}).get("official", "official page")))
            else:
                name = ext(r.get("url"), r.get("label") or r["name"])
            out.append('<li><strong>%s</strong> <span class="sep">\u00b7 %s</span>%s</li>'
                       % (name, esc(s.get(kind, "")),
                          (" \u2014 " + md_inline(note)) if note else ""))
        out.append("</ul>")

    if guides:
        out += ['<h2 id="guides">%s</h2>' % esc((rs or {}).get("topicGuides", "Guides")),
                '<p>%s</p>' % esc((rs or {}).get("topicGuidesLede", "")), "<ul>"]
        for slug, gtitle in guides:
            out.append('<li><a href="{{ROOT}}guides/%s/">%s</a></li>' % (esc(slug), esc(gtitle)))
        out.append("</ul>")

    out.append(topic_faq_html(tid, tp, payload, code, s, ov, res_pages))
    out += ['<h2 id="topics">%s</h2>' % esc(s.get("siblings", "Other topics")),
            render_topic_links(payload, tid, "{{ROOT}}")]
    return "\n".join(out)


def render_topics_index(payload, topic_ids, s):
    """The <main> of /topics/: every topic hub page with its paper count and
    one-line description. Links are relative ({{ROOT}} is ../)."""
    by_id = dict((t["id"], t) for t in payload["topics"])
    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / %s</p></nav>'
           % (esc(s.get("home", "Home")), esc(s.get("indexTitle", "Topics"))),
           '<h1>%s</h1>' % esc(s.get("indexTitle", "Topics")),
           '<p class="lede">%s</p>' % esc(s.get("indexLede", "")),
           '<ul class="topic-index">']
    for tid in topic_ids:
        t = by_id[tid]
        desc = (" \u2014 %s" % esc(t["desc"])) if t.get("desc") else ""
        out.append('<li><a href="{{ROOT}}topics/%s/">%s</a> <span class="sep">(%d)</span>%s</li>'
                   % (esc(tid), esc(t["name"]), t["count"], desc))
    out.append("</ul>")
    return "\n".join(out)


def render_topic_links(payload, current, root):
    """The list of topic hub pages, used on every topic page and on About."""
    items = []
    for t in payload["topics"]:
        if t["id"] in TOPIC_SKIP or t["id"] == current:
            continue
        items.append('<li><a href="%stopics/%s/">%s</a> <span class="sep">(%d)</span></li>'
                     % (root, esc(t["id"]), esc(t["name"]), t["count"]))
    return "<ul>\n" + "\n".join(items) + "\n</ul>"


def head_extra_topic(cfg, base, langs, entry, tid, title, desc, payload, ov=None):
    """hreflang alternates + og + JSON-LD for one topic page."""
    desc = desc_short(desc, entry["code"])
    default = i18n.default_language(langs)
    url = topic_url(i18n.url_for(base, entry), tid)
    bits = ['<link rel="alternate" hreflang="%s" href="%s">'
            % (esc(e["hreflang"]), esc(topic_url(i18n.url_for(base, e), tid))) for e in langs]
    bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                % esc(topic_url(i18n.url_for(base, default), tid)))
    bits += ['<meta property="og:type" content="website">',
             '<meta property="og:url" content="%s">' % esc(url),
             '<meta property="og:title" content="%s">' % esc(title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">' % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">' % esc(cfg["title"]),
             '<meta name="twitter:title" content="%s">' % esc(title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    bits.append(brand_assets.head_brand(base))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    home = i18n.url_for(base, entry)
    topic = dict((t["id"], t) for t in payload["topics"])[tid]
    papers = [p for p in payload["papers"] if tid in p["topics"]][:TOPIC_PAPER_CAP]
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": cfg["title"], "item": home},
            # The visible breadcrumb is Home / Topics / <topic>; the
            # JSON-LD must carry the same middle level (/topics/).
            {"@type": "ListItem", "position": 2,
             "name": ov.ui("footTopics", "Topics") if ov else "Topics",
             "item": home + "topics/"},
            {"@type": "ListItem", "position": 3, "name": topic["name"], "item": url},
        ],
    }
    coll = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "@id": url, "url": url, "name": title, "description": desc,
        "inLanguage": entry["hreflang"],
        "isPartOf": {"@type": "WebSite", "name": cfg["title"], "url": home},
        "about": {"@type": "Thing", "name": topic["name"]},
        "license": cfg["content_license_url"],
        "mainEntity": {
            "@type": "ItemList", "numberOfItems": len(papers),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1,
                 "name": re.sub(r"\$([^$]+)\$", r"\1", p["title"]),
                 "url": paper_url(p) or url}
                for i, p in enumerate(papers)],
        },
    }
    bits.append('<script type="application/ld+json">%s</script>' % safe_json(crumbs))
    bits.append('<script type="application/ld+json">%s</script>' % safe_json(coll))
    return "\n".join(bits)


def faq_jsonld(html_):
    """FAQPage JSON-LD built from the visible FAQ on the About page, so the
    structured data can never say something the page does not."""
    m = re.search(r'<section class="faq"[^>]*>(.*?)</section>', html_, re.S)
    if not m:
        return None, 0
    pairs = re.findall(r"<h3[^>]*>(.*?)</h3>\s*<p>(.*?)</p>", m.group(1), re.S)

    def text(h):
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": text(q),
                          "acceptedAnswer": {"@type": "Answer", "text": text(a)}}
                         for q, a in pairs]}
    return '<script type="application/ld+json">%s</script>' % safe_json(ld), len(pairs)


# ---------------------------------------------------------- changelog page
# /changelog/ and /zh/changelog/, generated from CHANGELOG.md on every build
# (scripts/changelog.py parses it). The entries are written in English; a
# translated edition reads each entry's translation from that language's
# CHANGELOG.<suffix>.md (e.g. CHANGELOG.zh-CN.md) and shows any entry not yet
# translated in English, with a note saying how many.
CHANGELOG_PATH = "changelog/"


def changelog_for(entries, entry):
    """(entries for this language, number left in English)."""
    if entry["code"] == i18n.SOURCE:
        return entries, 0
    path = os.path.join(ROOT, entry["changelog"])
    try:
        out, missing = changelog.translate(
            entries, changelog.load_translations(path), entry["html"], path)
    except changelog.ChangelogError as e:
        sys.exit(str(e))
    return out, len(missing)


def render_changelog_body(entries, code, ov, strings, cfg, page_lang=None, untranslated=0,
                          translation_file=None):
    first, latest = entries[-1]["date"].isoformat(), entries[0]["date"].isoformat()
    src = '<a href="%s/blob/main/CHANGELOG.md" target="_blank" rel="noopener"><code>CHANGELOG.md</code></a>' % esc(cfg["repo_url"])
    # A translated edition also links its translation file ({translation}).
    tsrc = ""
    if translation_file:
        tsrc = ('<a href="%s/blob/main/%s" target="_blank" rel="noopener"><code>%s</code></a>'
                % (esc(cfg["repo_url"]), esc(translation_file), esc(translation_file)))
    counts = esc(ov.ui("changelogEntries")).replace("{n}", str(len(entries))) \
        .replace("{first}", first).replace("{latest}", latest)
    # Entries are newest first. The current year's stay open; older years
    # fold into one <details> each, so the page stays scannable as the log
    # grows. (Every entry is 2026 today, so no <details> appears yet —
    # the fold only takes effect once a new year arrives.)
    cur_year = entries[0]["date"].year

    def render_grouped(es):
        groups = []
        for e in es:
            y = e["date"].year
            if groups and groups[-1][0] == y:
                groups[-1][1].append(e)
            else:
                groups.append((y, [e]))
        parts = []
        for y, ges in groups:
            html_entries = changelog.render_entries(ges, cfg["repo_url"], page_lang)
            if y == cur_year:
                parts.append(html_entries)
            else:
                summary = ("%d 年" % y) if code == "zh" else str(y)
                parts.append('<details class="cl-year"><summary>%s</summary>\n%s\n</details>'
                             % (esc(summary), html_entries))
        return "\n".join(parts)

    # Only the newest 20 entries show by default; the rest fold into one
    # <details> behind a "show all" button, so the page stays light as the
    # log grows. (The year fold above still applies inside the tail.)
    head, tail = entries[:20], entries[20:]
    body = render_grouped(head)
    if tail:
        label = esc(ov.ui("changelogShowAll", "Show all ({n} more)")).replace("{n}", str(len(tail)))
        body += ('\n<details class="cl-more"><summary>%s</summary>\n%s\n</details>'
                 % (label, render_grouped(tail)))
    # The entries quote template placeholders such as {{N_PAPERS}} in code
    # spans; neutralise every brace so the page substitution leaves them alone.
    body = body.replace("{", "&#123;").replace("}", "&#125;")
    title = ov.ui("pageChangelogTitle", "Changelog")
    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / %s</p></nav>' % (esc(strings.get("home", "Home")), esc(title)),
           "<h1>%s</h1>" % esc(title),
           '<p class="lede">%s</p>' % esc(ov.ui("changelogLede")),
           "<p>%s %s</p>" % (esc(ov.ui("changelogSource")).replace("{source}", src)
                             .replace("{translation}", tsrc), counts)]
    if untranslated:
        out.append("<p>%s</p>" % esc(ov.ui("changelogUntranslated"))
                   .replace("{n}", str(untranslated)))
    out += ['<div class="changelog">', body, "</div>"]
    return "\n".join(out)


def head_extra_changelog(cfg, base, langs, entry, ov, desc):
    """hreflang alternates + og + BreadcrumbList for the changelog page."""
    desc = desc_short(desc, entry["code"])
    default = i18n.default_language(langs)
    home = i18n.url_for(base, entry)
    url = home + CHANGELOG_PATH
    title = "%s \u2014 %s" % (ov.ui("pageChangelogTitle", "Changelog"),
                               top_for(ov, entry["code"], "title", cfg["title"]))
    bits = ['<link rel="alternate" hreflang="%s" href="%s">'
            % (esc(e["hreflang"]), esc(i18n.url_for(base, e) + CHANGELOG_PATH)) for e in langs]
    bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                % esc(i18n.url_for(base, default) + CHANGELOG_PATH))
    bits += ['<meta property="og:type" content="website">',
             '<meta property="og:url" content="%s">' % esc(url),
             '<meta property="og:title" content="%s">' % esc(title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">' % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">'
             % esc(top_for(ov, entry["code"], "title", cfg["title"])),
             '<meta name="twitter:title" content="%s">' % esc(title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    bits.append(brand_assets.head_brand(base))
    bits.append('<link rel="alternate" type="application/rss+xml" '
                'title="Changelog" href="%sfeed.xml">' % esc(url))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    crumbs = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1,
             "name": top_for(ov, entry["code"], "title", cfg["title"]), "item": home},
            {"@type": "ListItem", "position": 2,
             "name": ov.ui("pageChangelogTitle", "Changelog"), "item": url},
        ],
    }
    bits.append('<script type="application/ld+json">%s</script>' % safe_json(crumbs))
    return "\n".join(bits)



# --------------------------------------------------------------- news page
# /news/ and /zh/news/ (user decision, 2027-01-02): a daily-updated digest
# of academic and industry news in CT reconstruction, plus longer deep
# dives on influential new papers. Entries live in data/news.yaml, newest
# first, each bilingual with a verified source link; summaries are written
# in our own words, never copied. The homepage carries the latest few and
# each language gets an RSS feed at news/feed.xml.
NEWS_PATH = "news/"
NEWS_CATS = ("academic", "industry", "deep-dive")


def load_news():
    doc = load("news.yaml")
    items = (doc or {}).get("news") or []
    problems, seen = [], set()
    for it in items:
        nid = it.get("id") or "?"
        if nid in seen:
            problems.append("news %s: duplicate id" % nid)
        seen.add(nid)
        if it.get("category") not in NEWS_CATS:
            problems.append("news %s: bad category %r" % (nid, it.get("category")))
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(it.get("date") or "")):
            problems.append("news %s: bad date %r" % (nid, it.get("date")))
        if not str(it.get("source") or "").startswith("https://"):
            problems.append("news %s: source must be an https URL" % nid)
        for lang in ("en", "zh"):
            for field in ("title", "summary"):
                if not str((it.get(lang) or {}).get(field) or "").strip():
                    problems.append("news %s: missing %s.%s" % (nid, lang, field))
    dates = [str(it.get("date")) for it in items]
    if dates != sorted(dates, reverse=True):
        problems.append("news.yaml: entries must be newest first")
    if problems:
        print("NEWS DATA INVALID:")
        for x in problems:
            print("  -", x)
        sys.exit(1)
    return items


def news_cat_label(ov, cat):
    return ov.ui("newsCat" + cat.replace("-", " ").title().replace(" ", ""), cat)


def render_news_items(items, code, ov):
    out = []
    for it in items:
        loc = it.get(code) or it["en"]
        body = loc.get("body") or ""
        paras = "".join("<p>%s</p>" % md_inline(p.strip())
                        for p in body.split("\n\n") if p.strip())
        cover = ""
        if it.get("image"):
            cover = ('<a class="news-cover" href="%s" target="_blank" '
                     'rel="noopener"><img src="%s" alt="" loading="lazy">'
                     '<span class="news-cover-credit">%s</span></a>'
                     % (esc(it["source"]), esc(it["image"]),
                        esc(it.get("image_credit") or it.get("source_name") or "")))
        out.append(
            '<article class="news-item" id="%s" data-cat="%s">%s'
            '<p class="news-meta"><time datetime="%s">%s</time> '
            '<span class="news-cat news-cat-%s">%s</span></p>'
            '<h2><a href="%s" target="_blank" rel="noopener">%s</a></h2>'
            '<p class="news-summary">%s</p>%s'
            '<p class="news-source"><a class="news-read" href="%s" '
            'target="_blank" rel="noopener">%s</a> '
            '<span>%s %s</span></p></article>'
            % (esc(it["id"]), esc(it["category"]), cover,
               esc(str(it["date"])), esc(str(it["date"])),
               esc(it["category"]), esc(news_cat_label(ov, it["category"])),
               esc(it["source"]), esc(loc["title"]),
               md_inline(loc["summary"].strip()), paras,
               esc(it["source"]), esc(ov.ui("newsRead", "Read the source")),
               esc(ov.ui("newsSource", "Source:")),
               esc(it.get("source_name") or it["source"])))
    return "\n".join(out)


def render_news_body(items, code, ov, strings):
    home_label = strings.get("home", "Home")
    title = ov.ui("pageNewsTitle", "News")
    counts = {}
    for it in items:
        counts[it["category"]] = counts.get(it["category"], 0) + 1
    filters = ['<button type="button" class="news-filter is-on" '
               'data-filter="all">%s (%d)</button>'
               % (esc(ov.ui("newsFilterAll", "All")), len(items))]
    for cat in NEWS_CATS:
        if counts.get(cat):
            filters.append(
                '<button type="button" class="news-filter" data-filter="%s">'
                '%s (%d)</button>'
                % (cat, esc(news_cat_label(ov, cat)), counts[cat]))
    script = (
        "<script>(function(){var bs=document.querySelectorAll("
        "'.news-filter');bs.forEach(function(b){b.addEventListener("
        "'click',function(){bs.forEach(function(x){x.classList.remove("
        "'is-on')});b.classList.add('is-on');var f=b.dataset.filter;"
        "document.querySelectorAll('.news-item').forEach(function(it){"
        "it.style.display=(f==='all'||it.dataset.cat===f)?'':'none'})"
        "})})})();</script>")
    return ('<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
            '<a href="{{ROOT}}">%s</a> / %s</p></nav>'
            '<h1>%s</h1><p class="lede">%s</p>'
            '<div class="news-filters" role="group">%s</div>'
            '<div class="news-list">%s</div>%s'
            % (esc(home_label), esc(title), esc(title),
               esc(ov.ui("newsLede")), "".join(filters),
               render_news_items(items, code, ov), script))



NEWS_FEED_XSL = """<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0" xmlns:xsl="http://www.w3.org/1999/XSL/Transform">
<xsl:output method="html" encoding="UTF-8"/>
<xsl:template match="/">
<html lang="zh"><head><meta charset="utf-8"/>
<title><xsl:value-of select="rss/channel/title"/></title>
<style>body{font-family:system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;line-height:1.65;color:#1a1a1a}
h1{font-size:26px}.hint{background:#f4f4f5;border-radius:10px;padding:12px 16px;font-size:14px}
article{border:1px solid #e2e2e2;border-radius:12px;padding:16px 20px;margin:14px 0}
h2{font-size:18px;margin:4px 0}h2 a{color:inherit;text-decoration:none}h2 a:hover{text-decoration:underline}
.meta{color:#666;font-size:13px;margin:0}</style></head><body>
<h1><xsl:value-of select="rss/channel/title"/></h1>
<p><xsl:value-of select="rss/channel/description"/></p>
<p class="hint">这是 RSS 订阅源：把本页地址粘贴到 RSS 阅读器（如 Feedly、Inoreader、Follow）即可订阅，每日动态自动送达。也可以直接看 <a><xsl:attribute name="href"><xsl:value-of select="rss/channel/link"/></xsl:attribute>动态页面</a>。This is an RSS feed: paste this URL into a feed reader to subscribe.</p>
<xsl:for-each select="rss/channel/item">
<article><p class="meta"><xsl:value-of select="pubDate"/> · <xsl:value-of select="category"/></p>
<h2><a><xsl:attribute name="href"><xsl:value-of select="link"/></xsl:attribute><xsl:value-of select="title"/></a></h2>
<p><xsl:value-of select="description"/></p></article>
</xsl:for-each>
</body></html>
</xsl:template>
</xsl:stylesheet>
"""

def render_news_latest(items, code, ov, limit=3):
    if not items:
        return ""
    rows = []
    for it in items[:limit]:
        loc = it.get(code) or it["en"]
        rows.append('<li><time datetime="%s">%s</time> '
                    '<span class="news-cat news-cat-%s">%s</span> '
                    '<a href="news/#%s">%s</a></li>'
                    % (esc(str(it["date"])), esc(str(it["date"])),
                       esc(it["category"]),
                       esc(news_cat_label(ov, it["category"])),
                       esc(it["id"]), esc(loc["title"])))
    return ('<section class="news-latest"><h2>%s</h2><ul>%s</ul>'
            '<p><a href="news/">%s</a></p></section>'
            % (esc(ov.ui("newsLatest", "Latest news")), "".join(rows),
               esc(ov.ui("newsAll", "All news"))))


def render_news_rss(items, code, ov, lang_base, cfg):
    def x(s):
        return esc(str(s))
    entries = []
    for it in items[:50]:
        loc = it.get(code) or it["en"]
        link = lang_base + NEWS_PATH + "#" + it["id"]
        entries.append(
            "<item><title>%s</title><link>%s</link>"
            '<guid isPermaLink="false">%s</guid>'
            "<pubDate>%sT09:00:00+08:00</pubDate>"
            "<category>%s</category><description>%s</description></item>"
            % (x(loc["title"]), x(link), x(it["id"]), x(it["date"]),
               x(it["category"]), x(loc["summary"].strip())))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<?xml-stylesheet type="text/xsl" href="feed.xsl"?>\n'
            '<rss version="2.0"><channel><title>%s — %s</title>'
            "<link>%s</link><description>%s</description>%s"
            "</channel></rss>\n"
            % (x(ov.ui("pageNewsTitle", "News")),
               x(top_for(ov, code, "title", cfg["title"])),
               x(lang_base + NEWS_PATH), x(ov.ui("pageNewsDesc")),
               "".join(entries)))



# ------------------------------------------------- llms-full / changelog RSS
# P4 quick wins (2027-01-02): a full-text catalogue for AI answer engines
# and an RSS feed for the changelog, mirroring the news feed.

def _plain(text):
    return re.sub(r"\s+", " ", re.sub(r"\*\*([^*]+)\*\*", r"\1", text or "")).strip()


def render_llms_full(cfg, base, payload, news_items, rp_pages):
    """site/llms-full.txt: every entry as plain text, generated from the
    same payload as the pages so it cannot drift from them."""
    c = payload["counts"]
    rp_rel = dict(((pg["table"], pg["name"]), pg["rel"]) for pg in rp_pages)
    lines = [
        "# %s — full catalogue" % cfg["title"], "",
        "> Every entry in the directory as plain text: %d papers, %d "
        "toolkits, %d datasets, %d benchmarks, %d teams. Last updated %s. "
        "Content licence: %s. Index: %sllms.txt"
        % (c["papers"], c["toolkits"], c["datasets"], c["benchmarks"],
           c.get("teams", 0), c["updated"], cfg["content_license"], base),
        "", "## Papers", "",
    ]
    for p in payload["papers"]:
        lines.append("### %s" % paper_label(p))
        meta = [str(p["year"]), p["venue"] or "preprint",
                ", ".join(p["topics"])]
        lines.append("- " + " · ".join(meta))
        lines.append("- Page: %spapers/%s/ (Chinese: %szh/papers/%s/)"
                     % (base, p["id"], base, p["id"]))
        for k in PAPER_LINK_LABELS:
            if p["links"].get(k):
                lines.append("- %s: %s" % (k, p["links"][k]))
        if p.get("blurb"):
            lines.append("- Summary: " + _plain(p["blurb"]))
        if p.get("note"):
            lines.append("- Note: " + _plain(p["note"]))
        lines.append("")
    lines += ["## Toolkits", ""]
    for r in payload["toolkits"]:
        bits = [str(x) for x in (r.get("language"), r.get("license"),
                            r.get("group")) if x]
        lines.append("### %s" % r["name"])
        lines.append("- " + " · ".join(bits))
        lines.append("- Page: %stoolkits/%s/ (Chinese: %szh/toolkits/%s/)"
                     % (base, RP.slugify(r["name"]), base, RP.slugify(r["name"])))
        lines.append("- %s" % r["url"])
        if r.get("note"):
            lines.append("- " + _plain(r["note"]))
        lines.append("")
    for table, heading in (("datasets", "Datasets"),
                           ("benchmarks", "Benchmarks")):
        lines += ["## " + heading, ""]
        for r in payload[table]:
            lines.append("### %s" % r["name"])
            bits = [x for x in (r.get("modality"), r.get("license"),
                                str(r["year"]) if r.get("year") else None) if x]
            if bits:
                lines.append("- " + " · ".join(bits))
            rel = rp_rel.get((table, r["name"]))
            if rel:
                lines.append("- Page: %s%s" % (base, rel))
            lines.append("- %s" % r["url"])
            if r.get("note"):
                lines.append("- " + _plain(r["note"]))
            lines.append("")
    lines += ["## Research teams", ""]
    for t in payload["teams"]:
        lines.append("### %s" % t["name"])
        bits = [str(x) for x in (t.get("institution"), t.get("country"),
                            t.get("pi")) if x]
        if bits:
            lines.append("- " + " · ".join(bits))
        if t.get("homepage"):
            lines.append("- %s" % t["homepage"])
        if t.get("intro"):
            lines.append("- " + _plain(t["intro"]))
        lines.append("")
    lines += ["## News", ""]
    for it in news_items:
        loc = it["en"]
        lines.append("### %s" % loc["title"])
        lines.append("- %s · %s · %s" % (it["date"], it["category"],
                                         it["source"]))
        lines.append("- " + _plain(loc["summary"]))
        lines.append("")
    return "\n".join(lines) + "\n"


def render_changelog_rss(entries, code, ov, lang_base, cfg):
    """Changelog RSS, same shape as the news feed (XSLT human view)."""
    def x(s):
        return esc(str(s))
    items = []
    for e in entries[:50]:
        date = e["date"].isoformat()
        link = lang_base + CHANGELOG_PATH
        items.append(
            "<item><title>%s</title><link>%s</link>"
            '<guid isPermaLink="false">changelog-%s-%s</guid>'
            "<pubDate>%sT09:00:00+08:00</pubDate>"
            "<category>changelog</category>"
            "<description>%s</description></item>"
            % (x(e["title"]), x(link), x(date),
               x(re.sub(r"[^a-z0-9]+", "-", e["title"].lower())[:60]),
               x(date), x(e["title"])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<?xml-stylesheet type="text/xsl" href="feed.xsl"?>\n'
            '<rss version="2.0"><channel><title>%s — %s</title>'
            "<link>%s</link><description>%s</description>%s"
            "</channel></rss>\n"
            % (x(ov.ui("pageChangelogTitle", "Changelog")),
               x(top_for(ov, code, "title", cfg["title"])),
               x(lang_base + CHANGELOG_PATH),
               x(ov.ui("pageChangelogDesc")), "".join(items)))


def topic_faq_html(tid, tp, payload, code, s, ov, res_pages=None):
    """Data-driven FAQ for a topic page (P4 GEO): every number comes from
    the live payload, so the answers cannot go stale. Rendered as a
    visible <section class="faq">; faq_jsonld() turns it into FAQPage
    JSON-LD, so the structured data says only what the page says."""
    topic = dict((t["id"], t) for t in payload["topics"])[tid]
    papers = [p for p in payload["papers"] if tid in p["topics"]]
    n = len(papers)
    n_code = sum(1 for p in papers if p["links"].get("code"))
    years = [p["year"] for p in papers]
    start = tp.get("start") or []
    by_id = dict((p["id"], p) for p in payload["papers"])
    res = topic_resources(tp, payload)
    name = topic["name"]
    intro_first = re.split(r"\n\s*\n", topic_text(tp, code, "intro"))[0]
    intro_first = re.sub(r"\s+", " ", intro_first).strip()
    if code == "zh":
        qa = [
            ("什么是%s？" % name, intro_first),
            ("这个目录收了多少篇%s论文？" % name,
             "共 %d 篇（%d–%d 年），其中 %d 篇有官方代码链接。完整列表见本页上方，"
             "也可以在首页按主题筛选。" % (n, min(years), max(years), n_code)),
        ]
        if start:
            first = by_id[start[0]["id"]]
            qa.append(("从哪篇开始读？",
                       "先读本页「入门阅读」的第一篇：%s（%s，%d）。"
                       % (paper_label(first),
                          first["venue"] or "预印本", first["year"])))
        if res:
            qa.append(("有哪些相关数据集、基准和工具包？",
                       "本页「相关资源」列了 %d 项，包括 %s。"
                       % (len(res), "、".join(r["name"] for _, r in res[:5]))))
        qa.append(("这些论文的链接核实过吗？",
                   "每条都对照 Crossref、arXiv 或出版方记录核验；代码链接只认作者官方仓库。"))
        heading = "常见问题"
    else:
        qa = [
            ("What is %s?" % name, intro_first),
            ("How many %s papers are in this directory?" % name,
             "%d papers (%d–%d), %d of them with a link to official code. "
             "The full list is above; the home page filters by topic too."
             % (n, min(years), max(years), n_code)),
        ]
        if start:
            first = by_id[start[0]["id"]]
            qa.append(("Where should I start reading?",
                       "Start with the first paper in the reading list above: "
                       "%s (%s, %d)." % (paper_label(first),
                                          first["venue"] or "preprint",
                                          first["year"])))
        if res:
            qa.append(("Which datasets, benchmarks and toolkits relate to it?",
                       "The resources section above lists %d, including %s."
                       % (len(res), ", ".join(r["name"] for _, r in res[:5]))))
        qa.append(("Are these paper links verified?",
                   "Every entry is checked against Crossref, arXiv or "
                   "publisher records; code links point only to the "
                   "authors' official repositories."))
        heading = "Frequently asked questions"
    out = ['<h2 id="faq">%s</h2>' % esc(heading), '<section class="faq">']
    for q, a in qa:
        out.append("<h3>%s</h3>" % esc(q))
        out.append("<p>%s</p>" % esc(a))
    out.append("</section>")
    return "\n".join(out)


# ------------------------------------------------------------ paper pages
# One page per paper at /papers/<id>/ (and /zh/papers/<id>/), P2
# (2027-01-02): 744 papers had no page of their own, so search engines
# had nothing per-paper to index. Content is assembled from the payload
# (note + summary in the page's language), the graph enrichment
# (authors, verified paper->dataset edges) and same-topic neighbours.
PAPERS_PATH = "papers/"


def paper_page_url(lang_base, pid):
    return "%spapers/%s/" % (lang_base, pid)


def related_papers(p, payload, limit=8):
    """Same-topic neighbours, most shared topics first, then newest."""
    mine = set(p["topics"])
    scored = []
    for q in payload["papers"]:
        if q["id"] == p["id"]:
            continue
        shared = len(mine & set(q["topics"]))
        if shared:
            scored.append((-shared, -q["year"], q["id"], q))
    scored.sort(key=lambda x: x[:3])
    return [q for *_x, q in scored[:limit]]


def render_paper_body(p, payload, code, ov, authors, datasets_used,
                      res_pages, topic_ids):
    """The <main> of one paper page. Links relative ({{ROOT}} = ../../)."""
    topics_by_id = dict((t["id"], t) for t in payload["topics"])
    title = paper_label(p)
    venue = p["venue"] or ov.ui("paperPreprint", "preprint")
    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / <a href="{{ROOT}}papers/">%s</a> / %s</p></nav>'
           % (esc("首页" if code == "zh" else "Home"),
              esc(ov.ui("tabPapers", "Papers")), esc(p.get("abbr") or p["id"])),
           '<h1>%s</h1>' % esc(title),
           '<p class="lede">%s · %d</p>' % (esc(venue), p["year"])]
    if authors:
        out.append('<p><strong>%s:</strong> %s</p>'
                   % (esc(ov.ui("paperAuthors", "Authors")),
                      esc(", ".join(authors))))
    tlinks = []
    for tid in p["topics"]:
        t = topics_by_id.get(tid)
        if not t:
            continue
        if tid in topic_ids:
            tlinks.append('<a href="{{ROOT}}topics/%s/">%s</a>'
                          % (esc(tid), esc(t["name"])))
        else:
            tlinks.append('<a href="{{ROOT}}?topic=%s">%s</a>'
                          % (esc(tid), esc(t["name"])))
    if tlinks:
        out.append('<p><strong>%s:</strong> %s</p>'
                   % (esc(ov.ui("paperTopics", "Topics")),
                      " · ".join(tlinks)))
    links = ['<a href="%s" target="_blank" rel="noopener">%s</a>'
             % (esc(p["links"][k]), paper_link_label(k, code))
             for k in PAPER_LINK_LABELS if p["links"].get(k)]
    if links:
        out.append('<p><strong>%s:</strong> %s</p>'
                   % (esc(ov.ui("paperLinks", "Links")), " · ".join(links)))
    if p.get("blurb"):
        out += ['<h2 id="summary">%s</h2>' % esc(ov.ui("paperSummary", "Summary")),
                "<p>%s</p>" % md_inline(re.sub(r"\s+", " ", p["blurb"]).strip())]
    if p.get("note"):
        out += ['<h2 id="note">%s</h2>' % esc(ov.ui("paperNote", "Curator's note")),
                "<p>%s</p>" % md_inline(re.sub(r"\s+", " ", p["note"]).strip())]
    if datasets_used:
        out.append('<h2 id="datasets">%s</h2>'
                   % esc(ov.ui("paperDatasets", "Datasets used")))
        out.append("<ul>")
        for name in datasets_used:
            rel = (res_pages or {}).get(("kindDataset", name)) \
                or (res_pages or {}).get(("datasets", name))
            if rel:
                out.append('<li><a href="{{ROOT}}%s">%s</a></li>'
                           % (esc(rel), esc(name)))
            else:
                out.append("<li>%s</li>" % esc(name))
        out.append("</ul>")
    rel_papers = related_papers(p, payload)
    if rel_papers:
        out.append('<h2 id="related">%s</h2>'
                   % esc(ov.ui("paperRelated", "Related papers")))
        out.append("<ul>")
        for q in rel_papers:
            out.append('<li><a href="{{ROOT}}papers/%s/">%s</a> '
                       '<span class="sep">(%s, %d)</span></li>'
                       % (esc(q["id"]), esc(paper_label(q)),
                          esc(q["venue"] or ov.ui("paperPreprint", "preprint")),
                          q["year"]))
        out.append("</ul>")
    out.append("<p>%s</p>" % esc(ov.ui("paperInDirectory", "").replace(
        "{id}", p["id"])))
    return "\n".join(out)


def head_extra_paper(cfg, base, langs, entry, p, title, desc, ov, authors):
    """hreflang + og + ScholarlyArticle + BreadcrumbList for a paper page."""
    desc = desc_short(desc, entry["code"])
    default = i18n.default_language(langs)
    home = i18n.url_for(base, entry)
    url = paper_page_url(home, p["id"])
    site_title = top_for(ov, entry["code"], "title", cfg["title"])
    og_title = "%s — %s" % (title, site_title)
    bits = ['<link rel="alternate" hreflang="%s" href="%s">'
            % (esc(e["hreflang"]),
               esc(paper_page_url(i18n.url_for(base, e), p["id"])))
            for e in langs]
    bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                % esc(paper_page_url(i18n.url_for(base, default), p["id"])))
    bits += ['<meta property="og:type" content="article">',
             '<meta property="og:url" content="%s">' % esc(url),
             '<meta property="og:title" content="%s">' % esc(og_title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs
                       if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">'
                    % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">' % esc(site_title),
             '<meta name="twitter:title" content="%s">' % esc(og_title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    bits.append(brand_assets.head_brand(base))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": site_title,
                   "item": home},
                  {"@type": "ListItem", "position": 2,
                   "name": ov.ui("tabPapers", "Papers"),
                   "item": home + PAPERS_PATH},
                  {"@type": "ListItem", "position": 3, "name": title,
                   "item": url}]}
    art = {"@context": "https://schema.org", "@type": "ScholarlyArticle",
           "@id": url, "url": url,
           "headline": re.sub(r"\$([^$]+)\$", r"\1", p["title"]),
           "name": title, "description": desc,
           "inLanguage": entry["hreflang"],
           "datePublished": str(p["year"]),
           "isPartOf": {"@type": "WebSite", "name": site_title, "url": home},
           "license": cfg["content_license_url"]}
    if authors:
        art["author"] = [{"@type": "Person", "name": a} for a in authors]
    if p["venue"]:
        art["publisher"] = {"@type": "Organization", "name": p["venue"]}
    same = [p["links"][k] for k in ("paper", "code", "project")
            if p["links"].get(k)]
    if same:
        art["sameAs"] = same
    bits.append('<script type="application/ld+json">%s</script>'
                % safe_json(crumbs))
    bits.append('<script type="application/ld+json">%s</script>'
                % safe_json(art))
    return "\n".join(bits)


def render_papers_index(payload, code, ov, topic_ids):
    """The <main> of /papers/: every paper grouped by topic."""
    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / %s</p></nav>'
           % (esc("首页" if code == "zh" else "Home"),
              esc(ov.ui("tabPapers", "Papers"))),
           '<h1>%s</h1>' % esc(ov.ui("pagePapersTitle", "Papers")),
           '<p class="lede">%s</p>' % esc(ov.ui("papersIndexLede", ""))]
    for t in payload["topics"]:
        papers = [p for p in payload["papers"] if t["id"] in p["topics"]]
        if not papers:
            continue
        if t["id"] in topic_ids:
            head = '<a href="{{ROOT}}topics/%s/">%s</a>' % (esc(t["id"]),
                                                            esc(t["name"]))
        else:
            head = esc(t["name"])
        out.append('<h2 id="topic-%s">%s <span class="sep">(%d)</span></h2>'
                   % (esc(t["id"]), head, len(papers)))
        out.append("<ul>")
        for p in papers:
            out.append('<li><a href="{{ROOT}}papers/%s/">%s</a> '
                       '<span class="sep">(%s, %d)</span></li>'
                       % (esc(p["id"]), esc(paper_label(p)),
                          esc(p["venue"] or ov.ui("paperPreprint", "preprint")),
                          p["year"]))
        out.append("</ul>")
    return "\n".join(out)



# One page per toolkit at /toolkits/<slug>/ (P3, 2027-01-02), mirroring
# the per-paper pages: facts only from data/toolkits.yaml (language,
# license, stars snapshot, group, tags, note) — geometry/GPU/install
# details appear only where tags or the note already state them.
TOOLKITS_PATH = "toolkits/"


def toolkit_slug(r):
    return RP.slugify(r["name"])


def render_toolkit_body(r, payload, code, ov):
    group_label = ov.ui("toolkitGroup" + (r.get("group") or "other").capitalize(),
                        r.get("group") or "")
    out = ['<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
           '<a href="{{ROOT}}">%s</a> / <a href="{{ROOT}}toolkits/">%s</a> / %s</p></nav>'
           % (esc("首页" if code == "zh" else "Home"),
              esc(ov.ui("tabToolkits", "Toolkits")), esc(r["name"])),
           '<h1>%s</h1>' % esc(r.get("label") or r["name"]),
           '<p class="lede">%s</p>' % md_inline(r.get("note") or "")]
    facts = []
    if r.get("language"):
        facts.append((ov.ui("toolkitLanguage", "Language"), esc(r["language"])))
    if r.get("license"):
        facts.append((ov.ui("toolkitLicense", "License"), esc(r["license"])))
    if r.get("stars") is not None:
        facts.append((ov.ui("toolkitStars", "GitHub stars"), str(r["stars"])))
    if group_label:
        facts.append((ov.ui("toolkitGroup", "Group"), esc(group_label)))
    if r.get("tags"):
        facts.append((ov.ui("toolkitTags", "Tags"), esc(", ".join(r["tags"]))))
    if r.get("url"):
        facts.append((ov.ui("toolkitRepo", "Repository"),
                      _ext(r["url"], esc(r["url"]))))
    if r.get("homepage"):
        facts.append((ov.ui("toolkitHomepage", "Homepage"),
                      _ext(r["homepage"], esc(r["homepage"]))))
    out.append('<table class="facts"><tbody>%s</tbody></table>'
               % "".join('<tr><th scope="row">%s</th><td>%s</td></tr>' % (esc(k), v)
                         for k, v in facts))
    same = [q for q in payload["toolkits"]
            if q["name"] != r["name"] and q.get("group") == r.get("group")]
    same.sort(key=lambda q: -(q.get("stars") or 0))
    if same:
        out.append('<h2 id="same-group">%s</h2>'
                   % esc(ov.ui("toolkitSameGroup", "More in this group")))
        out.append("<ul>")
        for q in same[:10]:
            out.append('<li><a href="{{ROOT}}toolkits/%s/">%s</a> '
                       '<span class="sep">(%s, %s)</span></li>'
                       % (esc(toolkit_slug(q)), esc(q["name"]),
                          esc(q.get("language") or "-"),
                          esc(q.get("license") or "-")))
        out.append("</ul>")
    out.append("<p>%s</p>" % esc(ov.ui("toolkitInDirectory", "")
               .replace("{name}", r["name"])
               .replace("{n}", str(len(payload["toolkits"])))))
    return "\n".join(out)


def head_extra_toolkit(cfg, base, langs, entry, r, title, desc, ov):
    """hreflang + og + SoftwareSourceCode + BreadcrumbList."""
    desc = desc_short(desc, entry["code"])
    default = i18n.default_language(langs)
    home = i18n.url_for(base, entry)
    rel = TOOLKITS_PATH + toolkit_slug(r) + "/"
    url = home + rel
    site_title = top_for(ov, entry["code"], "title", cfg["title"])
    og_title = "%s \u2014 %s" % (title, site_title)
    bits = ['<link rel="alternate" hreflang="%s" href="%s">'
            % (esc(e["hreflang"]), esc(i18n.url_for(base, e) + rel))
            for e in langs]
    bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                % esc(i18n.url_for(base, default) + rel))
    bits += ['<meta property="og:type" content="website">',
             '<meta property="og:url" content="%s">' % esc(url),
             '<meta property="og:title" content="%s">' % esc(og_title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs
                       if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">'
                    % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">' % esc(site_title),
             '<meta name="twitter:title" content="%s">' % esc(og_title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    bits.append(brand_assets.head_brand(base))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": [
                  {"@type": "ListItem", "position": 1, "name": site_title,
                   "item": home},
                  {"@type": "ListItem", "position": 2,
                   "name": ov.ui("tabToolkits", "Toolkits"),
                   "item": home + TOOLKITS_PATH},
                  {"@type": "ListItem", "position": 3, "name": title,
                   "item": url}]}
    soft = {"@context": "https://schema.org", "@type": "SoftwareSourceCode",
            "@id": url, "url": url, "name": r["name"],
            "description": desc, "inLanguage": entry["hreflang"],
            "isPartOf": {"@type": "WebSite", "name": site_title, "url": home}}
    if r.get("language"):
        soft["programmingLanguage"] = r["language"]
    if r.get("license"):
        soft["license"] = r["license"]
    if r.get("url"):
        soft["codeRepository"] = r["url"]
    if r.get("tags"):
        soft["keywords"] = ", ".join(r["tags"])
    bits.append('<script type="application/ld+json">%s</script>'
                % safe_json(crumbs))
    bits.append('<script type="application/ld+json">%s</script>'
                % safe_json(soft))
    return "\n".join(bits)


# ------------------------------------------------------------ graph pages
# /graph/ and /zh/graph/: the knowledge graph, split into small
# per-category graphs (user decision, 2026-10-22: the single-page
# 1,004-node graph was too big and too slow to use). /graph/ itself is
# now an index of category cards; each category is its own page —
# /graph/backbone/, /graph/datasets/, /graph/topic/<id>/ — loading
# only its own slice (scripts/graph.py projects the full graph,
# scripts/graph_slices.py cuts it and precomputes positions with
# scripts/graph_layout.py, web/graph.js renders one slice with the
# vendored sigma.js — WebGL, batched, no runtime force simulation
# anywhere, and no full-graph mode anywhere). Each page degrades to a
# static list of its entries when JavaScript or the vendor files are
# unavailable, so no build state can ship a blank page.
GRAPH_PATH = "graph/"


def head_extra_graph(cfg, base, langs, entry, ov, desc, rel=GRAPH_PATH,
                     title=None, parent=False):
    """hreflang alternates + og + brand + BreadcrumbList for a graph page.

    `rel` is the page's path under the language root ("graph/" for the
    index, "graph/backbone/" etc. for a category page); `title` is the
    page's own title (the index defaults to the graph title); `parent`
    adds the graph index as a middle breadcrumb on category pages.
    """
    default = i18n.default_language(langs)
    home = i18n.url_for(base, entry)
    url = home + rel
    site_title = top_for(ov, entry["code"], "title", cfg["title"])
    if title is None:
        title = ov.ui("pageGraphTitle", "Knowledge Graph")
    og_title = "%s \u2014 %s" % (title, site_title)
    desc = desc_short(desc, entry["code"])
    bits = ['<link rel="alternate" hreflang="%s" href="%s">'
            % (esc(e["hreflang"]), esc(i18n.url_for(base, e) + rel)) for e in langs]
    bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                % esc(i18n.url_for(base, default) + rel))
    bits += ['<meta property="og:type" content="website">',
             '<meta property="og:url" content="%s">' % esc(url),
             '<meta property="og:title" content="%s">' % esc(og_title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">' % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">' % esc(site_title),
             '<meta name="twitter:title" content="%s">' % esc(og_title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    bits.append(brand_assets.head_brand(base))
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    items = [{"@type": "ListItem", "position": 1,
              "name": site_title, "item": home}]
    if parent:
        items.append({"@type": "ListItem", "position": 2,
                      "name": ov.ui("pageGraphTitle", "Knowledge Graph"),
                      "item": home + GRAPH_PATH})
    items.append({"@type": "ListItem", "position": len(items) + 1,
                  "name": title, "item": url})
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList",
              "itemListElement": items}
    bits.append('<script type="application/ld+json">%s</script>' % safe_json(crumbs))
    return "\n".join(bits)


def lin_text(field, code):
    """A {en, zh} text field from data/lineages.yaml in this language.

    build.py's validate_lineages guarantees both languages are present,
    so the English fallback here is only a belt over those braces.
    """
    if isinstance(field, dict):
        return (field.get(code) or field.get(i18n.SOURCE) or "").strip()
    return str(field or "").strip()


def lin_rich(text):
    """Lineage prose is written with light Markdown emphasis; render it
    like the legends (md_inline) plus the single-star emphasis that
    md_inline does not handle."""
    return re.sub(r"\*([^*]+)\*", r"<em>\1</em>", md_inline(text))


def render_lineage_body(payload, ov, code, lineage):
    """The <main> of one /graph/lineage/<id>/ page: the family tree on
    a pan/zoom canvas, with every node's full text in a reading list
    below it. Card facts come from the payload, never the data file."""
    by_id = dict((p["id"], p) for p in payload["papers"])
    # normalize_nodes: v2 tree data passes through; the retired v1 chain
    # shape is synthesized into a single-chain tree (push sequencing).
    nodes = lineage_tree.normalize_nodes(lineage)
    by_key = dict((n["key"], n) for n in nodes)
    pos, edges, width, height = lineage_tree.layout(nodes)
    num = lineage_tree.num

    def head_of(p):
        url = paper_url(p)
        label = esc(paper_label(p))
        return ('<a href="%s" target="_blank" rel="noopener">%s</a>'
                % (esc(url), label)) if url else label

    def meta_of(p):
        # "venue · year", or the year alone for a preprint.
        return ("%s \u00b7 %d" % (esc(p["venue"]), p["year"])) if p["venue"] \
            else str(p["year"])

    def links_of(p):
        return " \u00b7 ".join(
            '<a href="%s" target="_blank" rel="noopener">%s</a>'
            % (esc(p["links"][k]),
               paper_link_label(k, code) if code == "zh" else k.capitalize())
            for k in PAPER_LINK_LABELS if p["links"].get(k))

    def prose_of(n, cls):
        return ('<p class="%s">%s</p>' % (cls, lin_rich(lin_text(n["prose"], code)))) if n.get("prose") else ""

    bits = ['<p class="graph-back"><a href="{{ROOT}}graph/">%s</a></p>'
            % esc(ov.ui("graphBackToIndex", "\u2190 All graph categories")),
            '<h1>%s</h1>' % esc(lin_text(lineage["title"], code)),
            '<p class="lede">%s</p>'
            % lin_rich(lin_text(lineage["intro"], code))]

    # A parent link is the curators' reading of the field, not a citation:
    # most children do not cite their parent. Links where the child does
    # cite it (data/graph/citations.yaml) are drawn solid, the rest dashed,
    # and the legend under the lede says which is which.
    cites = set((c["from"], c["to"]) for c in (load("graph/citations.yaml") or []))

    def cited(par, key):
        a, b = by_key[key].get("paper"), by_key[par].get("paper")
        return bool(a and b and (a, b) in cites)
    n_cited = sum(1 for par, key, _lx, _ly, _d in edges if cited(par, key))
    bits.append('<p class="tree-legend"><span class="lg-item"><span class="lg lg-cited" aria-hidden="true"></span>%s</span>'
                '<span class="lg-item"><span class="lg" aria-hidden="true"></span>%s</span></p>'
                % (esc(fill(ov.ui("treeLegendCited", "Solid: the later paper cites the earlier one ({n})."),
                            {"n": n_cited})),
                   esc(fill(ov.ui("treeLegendEditorial", "Dashed: a step the curators drew between related work, not a citation ({n})."),
                            {"n": len(edges) - n_cited}))))

    # ---- the canvas: positioned cards + one SVG connector layer.
    stage = ['<div class="tree-stage" style="width:%spx;height:%spx">'
             % (num(width), num(height))]
    paths, heads = [], []
    for par, key, _lx, _ly, d in edges:
        cls = ' class="cited"' if cited(par, key) else ""
        paths.append('<path%s d="%s"/>' % (cls, d))
        x2, y2 = pos[key][0] + pos[key][2] / 2.0, pos[key][1]
        heads.append('<polygon class="tn-arrowhead%s" points="%s,%s %s,%s %s,%s"/>'
                     % (" cited" if cls else "",
                        num(x2 - 5), num(y2 - 9), num(x2 + 5), num(y2 - 9), num(x2), num(y2)))
    stage.append('<svg class="tree-edges" width="%s" height="%s" viewBox="0 0 %s %s" aria-hidden="true">%s%s</svg>'
                 % (num(width), num(height), num(width), num(height), "".join(paths), "".join(heads)))
    for _par, key, lx, ly, _d in edges:
        stage.append('<span class="tn-label" style="left:%spx;top:%spx">%s</span>'
                     % (num(lx), num(ly), esc(lin_text(by_key[key]["label"], code))))
    for n in nodes:
        x, y, w, h = pos[n["key"]]
        box = ('style="left:%spx;top:%spx;width:%spx;height:%spx"'
               % (num(x), num(y), num(w), num(h)))
        if "group" in n:
            stage.append('<div class="tn-group" id="%s" %s><h3>%s</h3><p class="tn-blurb">%s</p></div>'
                         % (esc(n["key"]), box, esc(lin_text(n["group"], code)), esc(lin_text(n["blurb"], code))))
        else:
            p = by_id[n["paper"]]
            rows = ['<span class="tn-year">%d</span>' % p["year"],
                    '<h3>%s</h3>' % head_of(p), '<p class="tn-meta">%s</p>' % meta_of(p),
                    '<p class="tn-note">%s</p>' % lin_rich(lin_text(n["note"], code))]
            lk = links_of(p)
            if lk:
                rows.append('<p class="tn-links">%s</p>' % lk)
            stage.append('<article class="tn-node" id="%s" %s>%s</article>'
                         % (esc(n["paper"]), box, "".join(rows)))
    stage.append("</div>")
    layout = {"width": num(width), "height": num(height),
              "nodes": [dict(key=n["key"], paper=n.get("paper"),
                             group=("group" in n), x=num(pos[n["key"]][0]),
                             y=num(pos[n["key"]][1]), w=num(pos[n["key"]][2]),
                             h=num(pos[n["key"]][3])) for n in nodes],
              "edges": [dict([("from", par), ("to", key)])
                        for par, key, _lx, _ly, _d in edges]}
    # The cards carry <h3>s; this heading (read by screen readers, not shown)
    # gives them a parent level below the page's <h1>.
    bits.append('<h2 class="sr-only">%s</h2>' % esc(ov.ui("treeHeading", "The tree")))
    bits.append(
        '<div class="tree-ui"><div class="tree-bar"><span class="tree-hint">%s</span>'
        '<span class="tree-btns"><button type="button" class="tree-btn" data-act="out" aria-label="%s">\u2212</button>'
        '<button type="button" class="tree-btn" data-act="in" aria-label="%s">+</button>'
        '<button type="button" class="tree-btn" data-act="reset">%s</button></span></div>'
        '<div class="tree-viewport" tabindex="0">%s</div>'
        '<script type="application/json" class="tree-layout">%s</script>'
        '<script src="{{ROOT}}lineage.js?v=%s"></script></div>'
        % (esc(ov.ui("treeHint", "Drag to pan \u00b7 scroll to zoom")),
           esc(ov.ui("treeZoomOut", "Zoom out")),
           esc(ov.ui("treeZoomIn", "Zoom in")),
           esc(ov.ui("treeReset", "Reset view")), "".join(stage),
           safe_json(layout), _asset_version("lineage.js")))

    # ---- the reading list: every node's full text, in file order
    # (the data file is written depth-first, so this reads root-down).
    items = []
    for n in nodes:
        if "group" in n:
            items.append('<li class="lr-group" id="read-%s"><h3>%s</h3><p class="lr-blurb">%s</p>%s</li>'
                         % (esc(n["key"]), esc(lin_text(n["group"], code)),
                            esc(lin_text(n["blurb"], code)), prose_of(n, "lr-prose")))
        else:
            p = by_id[n["paper"]]
            rows = ['<span class="lr-year">%d</span>' % p["year"],
                    '<h3>%s</h3>' % head_of(p), '<p class="lr-meta">%s</p>' % meta_of(p),
                    '<p class="lr-note">%s</p>' % lin_rich(lin_text(n["note"], code)),
                    prose_of(n, "lr-prose")]
            lk = links_of(p)
            if lk:
                rows.append('<p class="lr-links">%s</p>' % lk)
            items.append('<li class="lr-item" id="read-%s">%s</li>' % (esc(n["paper"]), "".join(rows)))
    bits.append('<section class="lineage-reading"><ol>%s</ol></section>' % "".join(items))
    return "\n".join(bits)


def graph_strings(ov):
    """The string table web/graph.js renders with, keyed as the JS expects.

    Values come from the language overlay (ui.graph* keys), reusing the
    existing kind*/region* keys where the site already has the word.
    """
    def u(key, default=""):
        return ov.ui(key, default)
    out = {
        "counts": u("graphCounts"),
        "mYear": u("graphYear", "Year"), "mTitle": u("graphTitle", "Title"),
        "mVenue": u("graphVenue", "Venue"),
        "mInstitution": u("graphInstitution", "Institution"),
        "mPi": u("graphPi", "Lead"), "mLanguage": u("graphLanguage", "Language"),
        "mLicense": u("graphLicense", "License"),
        "mStars": u("graphStars", "Stars"),
        "mModality": u("graphModality", "Modality"),
        "mKind": u("graphKind", "Kind"),
        "mPapersHere": u("graphPapersHere", "Papers here"),
        "mCount": u("graphCount", "Entries"),
        "coverage": u("graphCoverage", ""),
        "listToggle": u("graphListToggle", ""),
    }
    for tname, key in (("paper", "kindPaper"), ("toolkit", "kindToolkit"),
                       ("dataset", "kindDataset"), ("benchmark", "kindBenchmark"),
                       ("learning", "kindLearning"), ("team", "kindTeam"),
                       ("topic", "graphTypeTopic"), ("venue", "graphTypeVenue"),
                       ("author", "graphTypeAuthor"), ("guide", "graphTypeGuide")):
        out["type_" + tname] = u(key, tname)
    for kind in ("topic", "start", "focus", "works", "uses", "cite",
                 "sibling", "code", "venue", "authored", "leads",
                 "coauthor", "cites"):
        out["edge_" + kind] = u("graphEdge" + kind.capitalize(), kind)
    return out


def _graph_card(href, title, desc, counts):
    return ('<a class="g-card" href="%s"><h3>%s</h3><p>%s</p>'
            '<span class="g-counts">%s</span></a>'
            % (esc(href), esc(title), esc(desc), esc(counts)))


def render_graph_index_body(payload, ov, code, slices, lineages=(), prefix="",
                            panel=False, root="./", rp_table=None):
    """The <main> of /graph/: an index of the per-category small
    graphs — overview cards (backbone, datasets, lineage trees), one
    card per topic — over the static team -> works list the page has
    always carried (it is also the no-JS content of the index; there
    is no canvas here any more)."""
    def counts_of(name):
        sl = slices[name]
        return ov.ui("graphCardCounts", "{nodes} nodes \u00b7 {edges} relations") \
            .replace("{nodes}", str(len(sl["nodes"]))) \
            .replace("{edges}", str(len(sl["edges"])))

    by_id = dict((p["id"], p) for p in payload["papers"])
    # One overview section: the library-wide views (backbone, datasets)
    # plus the curated lineage trees. Lineages used to sit under their
    # own heading, which left a single-card section and made the index
    # look fragmented; they are index cards like the others, so they
    # live in the same row now. Topics stay a section of their own:
    # 17 cards would drown the three overview cards.
    # Rendered twice from this one function: as the homepage's Graph tab
    # (panel=True: links prefixed with "graph/", headed by the panel's CSS
    # heading like the other tabs, no team list -- the Teams tab has it) and
    # as the standalone /graph/ page, kept for search engines and old links,
    # which opens with a graph hero (its <h1> is the graph title) and so
    # needs no panel heading of its own.
    bits = []
    bits += ['<p class="panel-intro">%s</p>' % esc(ov.ui("graphIntro", "")),
            '<h2>%s</h2>' % esc(ov.ui("graphSectionOverview", "Overview")),
            '<div class="graph-cards">',
            _graph_card(prefix + "backbone/", ov.ui("graphBackboneTitle", "Team backbone"),
                        ov.ui("graphBackboneDesc", ""), counts_of("backbone")),
            _graph_card(prefix + "datasets/",
                        ov.ui("graphDatasetsTitle", "Datasets & the papers that use them"),
                        ov.ui("graphDatasetsDesc", ""), counts_of("datasets"))]
    for lin in lineages:
        # Milestones are the paper nodes; group boxes are structure.
        pnodes = [n for n in lin["nodes"] if n.get("paper") in by_id]
        years = [by_id[n["paper"]]["year"] for n in pnodes]
        counts = ov.ui("graphLineageCounts",
                       "{n} milestones \u00b7 {y0}\u2013{y1}") \
            .replace("{n}", str(len(pnodes))) \
            .replace("{y0}", str(min(years))) \
            .replace("{y1}", str(max(years)))
        bits.append(_graph_card(prefix + "lineage/%s/" % lin["id"],
                                lin_text(lin["title"], code),
                                lin_text(lin["description"], code),
                                counts))
    bits.append('</div>')
    bits += ['<h2>%s</h2>' % esc(ov.ui("graphSectionTopics", "By topic")),
             '<div class="graph-cards">']
    for t in payload["topics"]:
        bits.append(_graph_card(prefix + "topic/%s/" % t["id"], t["name"],
                                ov.ui("graphTopicDesc", ""),
                                counts_of("topic/" + t["id"])))
    bits.append('</div>')
    if panel:
        return "\n".join(bits)
    bits += ['<div id="graph-fallback" class="graph-fallback">',
             '<h2>%s</h2>' % esc(ov.ui("graphFallbackTitle",
                                       "Teams and their works in the library"))]
    for tm in payload.get("teams") or []:
        works = tm.get("works") or {}
        links = []
        for pid in works.get("papers") or []:
            p = by_id.get(pid)
            if p:
                links.append('<a href="%s" target="_blank" rel="noopener">%s</a>'
                             % (esc(paper_url(p)), esc(paper_label(p))))
        rows = {r["name"]: r for t in ("datasets", "benchmarks")
                for r in payload.get(t) or []}
        for table in ("toolkits", "datasets", "benchmarks"):
            for n in works.get(table) or []:
                if table == "toolkits":
                    # Deep-link to the toolkit's row on the section page.
                    links.append('<a href="%stoolkits/#%s">%s</a>'
                                 % (esc(root), esc(RP.slugify(n)), esc(n)))
                    continue
                rel = (rp_table or {}).get((table, n))
                if rel:
                    links.append('<a href="%s%s">%s</a>' % (esc(root), esc(rel), esc(n)))
                elif (rows.get(n) or {}).get("url"):
                    links.append('<a href="%s" target="_blank" rel="noopener">%s</a>'
                                 % (esc(rows[n]["url"]), esc(n)))
                else:
                    links.append(esc(n))
        bits.append('<p class="gf-team"><a href="%s" target="_blank" '
                    'rel="noopener"><strong>%s</strong></a> \u00b7 %s%s</p>'
                    % (esc(tm["homepage"]),
                       esc(tm.get("label") or tm["name"]),
                       esc(tm["institution"]),
                       (" \u2014 " + " \u00b7 ".join(links)) if links else ""))
    bits.append('</div>')
    return "\n".join(bits)


def _slice_label(n, code):
    return (n.get("lz") if code == "zh" else None) or n["l"]


_ASSET_V = {}

# Shared stylesheet and scripts referenced by the homepage and the standalone
# pages; main() appends ?v=<content hash> to every reference to them.
CORE_ASSETS = ("styles.css", "search.js", "app.js", "chrome.js", "lang.js")


def _asset_version(rel):
    """Short content hash of a web/ source file, used as a ?v=
    cache-buster on the graph pages' script URLs. The graph pages are
    useless when their HTML, renderer and data come from different
    deploys (a stale graph.js against a new page fails silently), so
    every graph asset URL carries the hash of the bytes it serves:
    a new deploy is a new URL, and version skew cannot occur."""
    if rel not in _ASSET_V:
        path = os.path.join(WEB, rel)
        if os.path.exists(path):
            with open(path, "rb") as fh:
                _ASSET_V[rel] = hashlib.sha256(fh.read()).hexdigest()[:10]
        else:
            # Vendored libraries are optional at build time; a missing
            # one simply gets no cache-buster (and no library at all —
            # graph.js then surfaces the load note).
            _ASSET_V[rel] = ""
    return _ASSET_V[rel]


def _datasets_note(ov, sl, payload_en):
    """The datasets slice's honesty line, as HTML for under its intro.

    Every dataset and benchmark ships on the slice (datasets are
    never filtered by paper quality; scripts/graph_slices.py keeps
    resource isolates), so shown == total and the line states the
    totals and points at the datasets-and-benchmarks directory.
    Counts come from the slice itself, so the line cannot drift
    from what the graph actually shows. (The ui.graphDatasetsNote /
    graphDatasetsDesc wording lives in data/i18n/*.yaml.)
    """
    types = Counter(n["t"] for n in sl["nodes"])
    note = esc(ov.ui("graphDatasetsNote", ""))
    note = note.replace("{d_shown}", str(types.get("dataset", 0)))
    note = note.replace("{d_total}", str(len(payload_en["datasets"])))
    note = note.replace("{b_shown}", str(types.get("benchmark", 0)))
    note = note.replace("{b_total}", str(len(payload_en["benchmarks"])))
    note = note.replace(
        "{ds}", '<a href="{{ROOT}}datasets/">%s</a>'
        % esc(ov.ui("graphDirDatasets", "datasets and benchmarks directory")))
    return note


def _backbone_note(ov):
    """The backbone slice's honesty line, as HTML for under its intro.

    The choosing-a-ct-reconstruction-dataset guide deliberately has
    no topics (option (b), user decision 2026-10-27), so the graph
    builder gives it no topic edges and the slice drops it as an
    isolate. The page says so explicitly instead of silently
    omitting it, mirroring _datasets_note's honesty line.
    """
    return esc(ov.ui("graphBackboneGuideNote", ""))


def render_graph_slice_body(ov, code, title, intro, sl, back="../",
                            data_v="", note_html=""):
    """The <main> of one category graph page: back link, controls,
    canvas, detail panel, and the no-JS fallback — this slice's own
    entries as a plain grouped list of links. `back` is the relative
    path back to the graph index (the homepage's Graph tab). `note_html` is an optional extra intro
    paragraph (the datasets slice's shown-vs-total line)."""
    strings = graph_strings(ov)
    bits = ['<p class="graph-back"><a href="%s">%s</a></p>'
            % (esc(back), esc(ov.ui("graphBackToIndex",
                                    "\u2190 All graph categories"))),
            '<h1>%s</h1>' % esc(title),
            '<p class="lede">%s</p>' % esc(intro),
            ('<p class="lede graph-note">%s</p>' % note_html)
            if note_html else '',
            '<div id="graph-bar" class="graph-bar" hidden>',
            '<input id="graph-search" type="search" list="graph-search-list" '
            'placeholder="%s" aria-label="%s">'
            % (esc(ov.ui("graphSearchPlaceholder", "Search\u2026")),
               esc(ov.ui("graphSearchPlaceholder", "Search\u2026"))),
            '<datalist id="graph-search-list"></datalist>',
            '<button type="button" id="graph-reset">%s</button>'
            % esc(ov.ui("graphReset", "Reset")),
            '<span id="graph-counts" class="g-counts"></span>',
            '</div>',
            '<div id="graph-stage" class="graph-cy"></div>',
            '<aside id="graph-panel" class="graph-panel" hidden>',
            '<button type="button" id="gp-close" class="gp-close" '
            'aria-label="%s">\u00d7</button>' % esc(ov.ui("graphClose", "Close")),
            '<span id="gp-type" class="gp-type"></span>',
            '<h2 id="gp-name"></h2>',
            '<dl id="gp-meta" class="gp-meta"></dl>',
            '<p class="gp-actions">'
            '<a id="gp-open" class="gp-open" href="#">%s</a></p>'
            % esc(ov.ui("graphOpen", "Open in the directory")),
            '<h3>%s</h3>' % esc(ov.ui("graphNeighbours", "Connections")),
            '<div id="gp-neighbours"></div>',
            '</aside>',
            '<p id="graph-load-note" class="g-note" hidden>%s</p>'
            % esc(ov.ui("graphLoadNote", "")),
            '<div id="graph-fallback" class="graph-fallback">',
            '<h2>%s</h2>' % esc(title)]
    groups = {}
    for n in sl["nodes"]:
        groups.setdefault(n["t"], []).append(n)
    for ty in ("team", "topic", "paper", "toolkit", "dataset", "benchmark",
               "author", "venue", "learning", "guide"):
        members = groups.get(ty)
        if not members:
            continue
        bits.append('<h3>%s</h3>' % esc(strings.get("type_" + ty, ty)))
        bits.append('<ul>')
        for n in sorted(members, key=lambda n: _slice_label(n, code).lower()):
            lab = esc(_slice_label(n, code))
            href = n.get("href")
            if href:
                if href.startswith(("http://", "https://")):
                    bits.append('<li><a href="%s" target="_blank" '
                                'rel="noopener">%s</a></li>' % (esc(href), lab))
                else:
                    bits.append('<li><a href="{{ROOT}}%s">%s</a></li>'
                                % (esc(href), lab))
            else:
                bits.append('<li>%s</li>' % lab)
        bits.append('</ul>')
    bits += ['</div>',
             '<script>window.GRAPH_STRINGS = %s;'
             'window.GRAPH_LANG = "%s";'
             'window.GRAPH_ROOT = "{{ROOT}}";'
             'window.GRAPH_DATA = "data.json?v=%s";</script>'
             % (safe_json(strings), esc(code), esc(data_v)),
             # SVG is the default renderer. Sigma remains an explicit
             # rollback path via ?renderer=sigma; missing vendor files
             # leave window.Sigma undefined and the static fallback in charge.
             # The ?v= hashes keep HTML, renderer and data from the
             # same deploy (see _asset_version).
             # Vendor scripts load only for the explicit sigma renderer;
             # the default SVG path must not pay their download/parse cost.
             '<script>if(/[?&]renderer=sigma\\b/.test(location.search)){'
             'document.write(\'<script src="{{ROOT}}graphology.min.js?v=%s"><\\/script>\');'
             'document.write(\'<script src="{{ROOT}}sigma.min.js?v=%s"><\\/script>\');}</script>'
             % (_asset_version(os.path.join("vendor", "graphology.min.js")),
                _asset_version(os.path.join("vendor", "sigma.min.js"))),
             '<script src="{{ROOT}}graph.js?v=%s"></script>'
             % _asset_version("graph.js")]
    return "\n".join(bits)


def head_extra_static(cfg, base, langs, entry, name, title, desc, site_title):
    """hreflang alternates + og for a standalone page (about/contact/privacy).

    These pages take their head from web/page.html, which carries no
    hreflang or og tags of its own — so without this they are the only
    pages search engines see without them.
    """
    default = i18n.default_language(langs)
    desc = desc_short(desc, entry["code"])
    # name="" is the custom 404 page: it has no per-language URL, so it
    # carries no hreflang alternates and no og:url (a 404 is not a page
    # to index — it also gets noindex below), and the build's brand
    # self-check exempts it from the hreflang requirement.
    url = i18n.url_for(base, entry) + (name + "/" if name else "")
    bits = []
    if name:
        bits = ['<link rel="alternate" hreflang="%s" href="%s">'
                % (esc(e["hreflang"]),
                   esc(i18n.url_for(base, e) + (name + "/" if name else "")))
                for e in langs]
        bits.append('<link rel="alternate" hreflang="x-default" href="%s">'
                    % esc(i18n.url_for(base, default) + (name + "/" if name else "")))
    og_title = "%s \u2014 %s" % (title, site_title)
    bits += ['<meta property="og:type" content="website">']
    if name:
        bits.append('<meta property="og:url" content="%s">' % esc(url))
    bits += ['<meta property="og:title" content="%s">' % esc(og_title),
             '<meta property="og:description" content="%s">' % esc(desc),
             '<meta property="og:locale" content="%s">' % esc(entry["og_locale"])]
    alt_locale = next((e["og_locale"] for e in langs if e["code"] != entry["code"]), None)
    if alt_locale:
        bits.append('<meta property="og:locale:alternate" content="%s">' % esc(alt_locale))
    bits += ['<meta property="og:site_name" content="%s">' % esc(site_title),
             '<meta name="twitter:title" content="%s">' % esc(og_title),
             '<meta name="twitter:description" content="%s">' % esc(desc)]
    if not name:
        bits.append('<meta name="robots" content="noindex">')
    beacon = analytics_beacon(cfg, base)
    if beacon:
        bits.append(beacon)
    return "\n".join(bits)


def add_to_head(page, canonical, extra):
    """Insert extra <head> markup right after the canonical link."""
    tag = '<link rel="canonical" href="%s">' % esc(canonical)
    if tag not in page:
        sys.exit("canonical link %s not found while adding head markup" % canonical)
    return page.replace(tag, tag + "\n" + extra, 1)

# Sub-page nav section for the underline: first path segment -> the nav
# item that counts as "you are here". Pages with no entry (changelog,
# about, contact, privacy) get no underline, honestly.
# Topics/guides live in the footer only (2027-01-02): top nav keeps the
# core sections, so their pages mark no nav section.
_NAV_SECTION = {"graph": "graph", "datasets": "datasets",
                "benchmarks": "benchmarks", "toolkits": "toolkits",
                "learning": "learning", "teams": "teams", "news": "news"}


def mark_nav(html_, where):
    """Mark the current section's nav link in a page.html build.

    ``where`` is "<lang>/<rel path>" (or "<lang>/<rel path>" for the
    manual blocks); the first segment names the section. The nav links
    carry data-nav="<section>", and the marked one gets aria-current,
    which styles.css underlines exactly like a selected homepage tab.
    """
    rel = where.split("/", 1)[1] if "/" in where else ""
    sec = _NAV_SECTION.get(rel.split("/")[0])
    if not sec:
        return html_
    return html_.replace('class="nav-ext" data-nav="%s"' % sec,
                         'class="nav-ext" data-nav="%s" aria-current="page"' % sec, 1)


def fill_page(tpl, body, title, desc, url, root, subs, where, switch):
    """page.html filled for one standalone page; fails on a leftover {{X}}.

    ``switch`` is this page's own language-switcher HTML (see
    i18n.switch_links): it is per-page, so it cannot ride in ``subs``,
    which is built once per language."""
    code = where.split("/")[0] if "/" in where else i18n.SOURCE
    desc = desc_short(desc, code)
    html_ = (tpl.replace("{{BODY}}", body)
             .replace("{{PAGE_TITLE}}", esc(title))
             .replace("{{PAGE_DESC}}", esc(desc))
             .replace("{{PAGE_URL}}", esc(url))
             .replace("{{ROOT}}", root))
    for k, v in subs.items():
        html_ = html_.replace(k, v)
    html_ = html_.replace("{{LANG_SWITCH}}", switch)
    html_ = mark_nav(html_, where)
    left = re.findall(r"\{\{[A-Z_]+\}\}", html_)
    if left:
        sys.exit("%s: unreplaced placeholders: %s" % (where, ", ".join(sorted(set(left)))))
    return html_


def guide_topic_map(guides, rp_pages):
    """topic id -> [guide] for the topic pages. A guide names its topics; a
    guide whose table lists every dataset page is linked from every topic page
    that lists one of those datasets."""
    out = {}
    for g in guides:
        tids = list(g.get("topics") or [])
        if any(((b.get("table") or {}).get("all")) for b in g.get("blocks") or []):
            for pg in rp_pages:
                if pg["table"] == "datasets":
                    tids += pg["topics"]
        for t in tids:
            if g not in out.setdefault(t, []):
                out[t].append(g)
    return out


# ------------------------------------------------------------------- config
def load_config():
    if not os.path.exists(CONFIG):
        sys.exit("site.config.yml not found at the repository root")
    import yaml
    with io.open(CONFIG, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        sys.exit("site.config.yml: expected a mapping at the top level")
    for key in ("title", "tagline", "description", "repo",
                "code_license", "content_license", "content_license_url"):
        if not cfg.get(key):
            sys.exit("site.config.yml: missing required key '%s'" % key)
    return cfg


def resolve_base(cfg, cli_url):
    if cli_url:
        cfg["_url_from_cli"] = True
    url = (cli_url or cfg.get("url") or "").strip()
    if not url:
        repo = cfg.get("repo") or ""
        owner = repo.split("/")[0] if "/" in repo else ""
        name = repo.split("/")[-1]
        if not owner or not name:
            sys.exit("site.config.yml: set `url`, or set `repo` to 'owner/name'")
        url = "https://%s.github.io/%s/" % (owner, name)
        cfg["_url_from_repo"] = True
    if not re.match(r"^https?://", url):
        sys.exit("site.config.yml: `url` must start with http:// or https://")
    if not url.endswith("/"):
        url += "/"
    return url


def host_of(base):
    """'https://computedtomography.org/' -> 'computedtomography.org'."""
    return re.sub(r"^https?://", "", base).split("/")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", help="override site.config.yml's `url`")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    cfg = load_config()

    # P0-3: CI never executed the site's own scripts, so a syntax error
    # in app.js / graph.js / lineage.js / chrome.js / lang.js / search.js
    # shipped green. Check them here, inside the build, so the failure
    # bites in BOTH workflows (validate and deploy both run build_site.py)
    # with no workflow-file change — the connector cannot edit .github/*.
    # This is parse-only: it catches syntax errors, not top-level runtime
    # throws; those are the DOM suite's job (tests/test_site_dom.js).
    import shutil
    import subprocess
    node = shutil.which("node")
    if not node:
        sys.exit("node is required to syntax-check web/*.js")
    for _js in ("search.js", "app.js", "chrome.js", "lang.js",
                "graph.js", "lineage.js"):
        _r = subprocess.run([node, "--check", os.path.join(WEB, _js)],
                            capture_output=True, text=True)
        if _r.returncode != 0:
            sys.exit("web/%s fails node --check:\n%s" % (_js, _r.stderr))

    base = resolve_base(cfg, args.url)
    cfg["repo_url"] = "https://github.com/" + cfg["repo"]

    # Counts are language-independent, so one build of the source-language
    # payload is enough to size the page tokens. The per-language loop below
    # rebuilds the payload so each language's data.json carries its own notes.
    payload = build_payload(i18n.SOURCE)
    c = payload["counts"]
    # The site is maintained from Asia/Shanghai (UTC+8, no DST); stamp its date, not the build server's UTC one.
    today = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date().isoformat()

    # The coverage sentence now comes from ui.coverage per language, so it reads
    # in the page's own language; see `shared["coverage"]` below.

    out = args.out
    # Clean the output tree first: a deleted entry's page must not linger
    # in a local build and mask a broken reference (the LIDC-RealPairs
    # SEO-test failure shipped exactly that way). Guarded to a directory
    # named like a site output, never the repo root.
    if os.path.isdir(out) and os.path.basename(os.path.abspath(out)) not in ("", os.path.basename(ROOT)):
        shutil.rmtree(out)
    meta = yaml.safe_load(io.open(os.path.join(ROOT, "data", "meta.yaml"),
                                  encoding="utf-8"))
    langs = i18n.languages(meta)

    # Tokens available inside every ui.* and readme.* string. Only ever numbers
    # and known-safe config values — see the header comment in data/i18n/en.yaml.
    tokens = {
        "papers": c["papers"],
        "preprints": c["preprints"], "toolkits": c["toolkits"],
        "datasets": c["datasets"], "benchmarks": c["benchmarks"],
        "learning": c["learning"], "teams": c.get("teams", 0),
        "year_min": c["year_min"],
        "year_max": c["year_max"], "updated": str(meta["last_updated"]),
        "title": cfg["title"],
        "tagline": cfg["tagline"], "repo": cfg["repo"],
        "repo_url": cfg["repo_url"], "build_date": today,
        "code_license": cfg["code_license"],
        "code_license_url": cfg["repo_url"] + "/blob/main/LICENSE",
        "content_license": cfg["content_license"],
        "content_license_url": cfg["content_license_url"],
        "license_year": today[:4], "host": host_of(base),
    }

    # The page bodies live in data/i18n so a translation can replace a whole
    # page; data/i18n/en.yaml `pages.*` is what the build serves, and
    # web/pages/ is the maintainers' copy of the English. Drift between
    # the two fails the build: a printed note that always fires is a note
    # nobody reads, and the copy silently stops being the page.
    src_en = i18n.load(i18n.SOURCE)
    for name in PAGES:
        disk = re.sub(r"<!-- (title|description): .*? -->\n", "",
                      read(os.path.join(WEB, "pages", name + ".html"))).strip("\n")
        if disk.strip() != (src_en.page(name) or "").strip():
            sys.exit("web/pages/%s.html and data/i18n/en.yaml `pages.%s` "
                     "differ; sync the two (the build serves the yaml copy)"
                     % (name, name))

    tpl = read(os.path.join(WEB, "page.html"))
    index_tpl = read(os.path.join(WEB, "index.html"))
    # The homepage intro, shared with /graph/ (the last item of the same nav
    # row), so the two open identically; filled from the homepage's subs.
    hero_tpl = read(os.path.join(WEB, "hero.html"))
    hero_tpl = hero_tpl[hero_tpl.index("-->") + 4:]
    sitemap_urls = []
    # Topic hub pages (data/topics.yaml). Validated once, against English.
    topic_doc = load_topic_pages(payload)
    topic_ids = ([t["id"] for t in payload["topics"]
                  if t["id"] not in TOPIC_SKIP and t["id"] in topic_doc["topics"]]
                 if topic_doc else [])
    faq_counts = {}
    # Dataset / benchmark pages and guides (scripts/resource_pages.py).
    res_cfg, guides_doc = RP.load_config()
    rp_pages, rp_skipped = RP.select(payload, topic_doc, topic_resources, res_cfg)
    rp_res = dict(((pg["kind"], pg["name"]), pg["rel"]) for pg in rp_pages)
    rp_table = dict(((pg["table"], pg["name"]), pg["rel"]) for pg in rp_pages)
    rp_guides = guides_doc.get("guides") or []
    rp_topic_guides = guide_topic_map(rp_guides, rp_pages)
    payload_en = payload
    new_pages = {}          # code -> [rel path] of every page added here
    graph_rels = {}         # code -> [rel path] of the graph category pages
    lineage_rels = {}       # code -> [rel path] of the lineage pages

    # ------------------------------------------------------------ graph data
    # The knowledge graph is projected once (scripts/graph.py) and cut
    # into per-category slices (scripts/graph_slices.py), each with
    # its own precomputed layout; the language loop below renders the
    # index + one page per category and writes each slice's data.json
    # at every language root (both editions carry both labels, so the
    # files are identical). The enrichment files under data/graph/ are
    # optional: absent, the graph is the P0 graph without authors or
    # citation edges.
    _enrichment = graph_mod.load_enrichment()
    g_authors, g_citations = _enrichment[0], _enrichment[1]
    # Tolerate a graph.py that predates the paper_datasets file (returns a
    # 2-tuple): the graph then simply has no verified usage edges yet.
    g_paper_datasets = _enrichment[2] if len(_enrichment) > 2 else None
    # Tolerate a graph.py that predates the exclusion file (3-tuple).
    g_excluded = _enrichment[3] if len(_enrichment) > 3 else None
    g_problems = graph_mod.validate_graph(
        payload_en["papers"], payload_en["teams"], g_authors, g_citations,
        g_paper_datasets,
        set(r["name"] for r in payload_en["datasets"]),
        graph_excluded_doc=g_excluded)
    if g_problems:
        print("GRAPH DATA INVALID:")
        for x in g_problems:
            print("  -", x)
        sys.exit(1)
    # i18n orphan check, papers included (keyed by paper id): a
    # translation for a renamed/dropped entry silently stops applying,
    # so it fails here. scripts/build.py runs the same check without
    # the papers section until it passes names["papers"].
    _orphan_names = dict((t, [r["name"] for r in payload_en[t]])
                         for t in ("toolkits", "datasets", "benchmarks", "learning"))
    _orphan_names["papers"] = [p["id"] for p in payload_en["papers"]]
    _orphan_names["teams"] = [t["id"] for t in payload_en["teams"]]
    _orphan_problems = []
    for _e in langs:
        _orphan_problems.extend(i18n.check(
            i18n.load(_e["code"]),
            [t["id"] for t in payload_en["topics"]], _orphan_names))
    if _orphan_problems:
        print("I18N ORPHAN CHECK FAILED:")
        for x in _orphan_problems:
            print("  -", x)
        sys.exit(1)
    other = next((e["code"] for e in langs if e["code"] != i18n.SOURCE),
                 i18n.SOURCE)
    graph = graph_mod.build_graph(
        payload_en, build_payload(other), topic_doc, topic_resources,
        rp_pages, rp_guides, g_authors, g_citations, g_paper_datasets,
        g_excluded)
    g_problems = graph_mod.check_graph(graph)
    if g_problems:
        print("GRAPH BUILD INVALID:")
        for x in g_problems:
            print("  -", x)
        sys.exit(1)
    graph_slices = graph_slices_mod.build_slices(graph)
    # A payload topic with no graph node (empty topic) still gets its
    # slice page below, which indexes graph_slices by topic id: fill
    # any missing slice instead of crashing on a legal empty topic.
    for _t in payload_en["topics"]:
        graph_slices.setdefault("topic/" + _t["id"],
                                {"nodes": [], "edges": [], "dropped": []})
    graph_slices.setdefault("backbone", {"nodes": [], "edges": [], "dropped": []})
    graph_slices.setdefault("datasets", {"nodes": [], "edges": [], "dropped": []})
    graph_slice_json = {}
    for name, sl in graph_slices.items():
        graph_slice_json[name] = graph_slices_mod.slice_json(
            graph_slices_mod.slice_payload(sl, total=len(sl["nodes"]) + len(sl.get("dropped") or [])))
        print("  graph slice %-24s %3d nodes, %4d edges, %.0f KB"
              % (name, len(sl["nodes"]), len(sl["edges"]),
                 len(graph_slice_json[name].encode("utf-8")) / 1024.0))
    news_items = load_news()
    try:
        _, cl_entries = changelog.parse()
    except changelog.ChangelogError as e:
        sys.exit(str(e))

    # Curated lineages (data/lineages.yaml). Validated here as well as in
    # build.py --check, because the renderer dereferences every paper id
    # it names; the file is optional, like the graph enrichment files.
    lineages_doc = load("lineages.yaml")
    lineages = []
    if lineages_doc is not None:
        lin_problems = validate_lineages(payload["papers"], lineages_doc)
        if lin_problems:
            print("LINEAGE DATA INVALID:")
            for x in lin_problems:
                print("  -", x)
            sys.exit(1)
        lineages = lineages_doc.get("lineages") or []

    # The custom 404 page (built after the loop) reuses the English
    # substitutions; keep them here so the loop below can capture them.
    subs_en = None

    for entry in langs:
        code = entry["code"]
        ov = i18n.load(code)
        lang_base = i18n.url_for(base, entry)
        sub = os.path.join(out, entry.get("path") or "")

        # Rebuild per language rather than mutating one shared payload: the
        # notes (and the topic names below) differ by language, and the
        # previous iteration's edits would otherwise leak into this one.
        payload = build_payload(code)

        # `tokens` is built once, with the English tagline from site.config.yml.
        # Give each language its own copy so `{tagline}` in ui.* strings reads in
        # the page's language (the /zh/ hero used to open with the English one).
        tokens_lang = dict(tokens, tagline=top_for(ov, code, "tagline", cfg["tagline"]))
        shared = dict(tokens_lang)
        shared["coverage"] = fill(ov.ui("coverage"), tokens_lang)
        payload["ui"] = js_ui(ov)
        # Topic names/descs already arrive translated: build_payload()
        # applies the overlay to the topics list itself. (A previous
        # build translated them here only, which left the graph payload
        # English — P0-1. Do not re-add a second translation point.)

        # Homepage links to the detail pages and guides (web/app.js renders
        # them): a row's own page, relative to the language root, and the
        # Guides group at the top of the Learning tab.
        for table in ("datasets", "benchmarks"):
            for r in payload[table]:
                rel = rp_table.get((table, r["name"]))
                if rel:
                    r["page"] = rel
        rs_home = RP.strings(res_cfg, code)
        payload["guides"] = {
            "label": rs_home["guides"], "kind": rs_home["guideKicker"],
            "official": rs_home["homeOfficial"], "officialTitle": rs_home["official"],
            "index": RP.GUIDES_PATH, "indexLabel": rs_home["homeGuidesAll"],
            "items": [{"url": RP.GUIDES_PATH + g["slug"] + "/",
                       "title": ((g.get(code) or {}).get("title") or g["en"]["title"]).strip(),
                       "note": ((g.get(code) or {}).get("description")
                                or g["en"]["description"]).strip()}
                      for g in rp_guides],
        }

        # The homepage's own switcher: its twin is the other homepage.
        switch = i18n.switch_links(base, langs, code, "")

        home_text, home_v = home_json(payload)
        write(os.path.join(sub, "home.json"), home_text)
        subs = {
            "{{HEAD}}": render_head(cfg, payload, lang_base, base, entry, langs,
                                   ov, tokens_lang),
            "{{HOME_JSON_URL}}": "./home.json?v=" + home_v,
            "{{PAPERS_STATIC}}": render_static_papers(payload, ov),
            "{{TOPICS_STATIC}}": render_static_topics(payload),
            "{{TEAMS_STATIC}}": render_static_teams(payload, ov, "./", rp_table),
            "{{SKIP}}": "跳到主要内容" if code == "zh" else "Skip to content",
            "{{NEWS_LATEST}}": render_news_latest(news_items, code, ov),
            "{{GRAPH_PANEL}}": render_graph_index_body(payload, ov, code, graph_slices,
                                                       lineages, prefix="graph/", panel=True),
            "{{PAPERS_LEGEND}}": md_inline(ov.readme("legendPapers", PAPERS_LEGEND)),
            "{{TEAMS_LEGEND}}": md_inline(ov.readme("legendTeams", "")),
            "{{DATASET_LEGEND}}": md_inline(ov.readme("legendDatasets", DATASET_LEGEND)),
            "{{TITLE}}": esc(top_for(ov, code, "title", cfg["title"])),
            "{{TAGLINE}}": esc(top_for(ov, code, "tagline", cfg["tagline"])),
            "{{REPO_URL}}": esc(cfg["repo_url"]),
            "{{REPO_NAME}}": esc(cfg["repo"]),
            "{{CODE_LICENSE}}": esc(cfg["code_license"]),
            "{{CODE_LICENSE_URL}}": esc(cfg["repo_url"] + "/blob/main/LICENSE"),
            "{{CONTENT_LICENSE}}": esc(cfg["content_license"]),
            "{{CONTENT_LICENSE_URL}}": esc(cfg["content_license_url"]),
            "{{BUILD_DATE}}": today,
            "{{COVERAGE}}": esc(shared["coverage"]),
            "{{HTML_LANG}}": esc(entry["html"]),
            "{{N_PAPERS}}": str(c["papers"]),
            "{{N_LATEST}}": str(min(HOME_LATEST, c["papers"])),
            "{{N_TOOLKITS}}": str(c["toolkits"]),
            "{{N_DATASETS}}": str(c["datasets"]),
            "{{N_BENCHMARKS}}": str(c["benchmarks"]),
            "{{N_LEARNING}}": str(c["learning"]),
            "{{N_TEAMS}}": str(c.get("teams", 0)),
            "{{YEAR_MIN}}": str(c["year_min"]),
            "{{YEAR_MAX}}": str(c["year_max"]),
            "{{UPDATED}}": esc(str(meta["last_updated"])),
        }
        subs.update(ui_subs(ov, shared))
        if code == i18n.SOURCE:
            subs_en = subs

        page = index_tpl.replace("{{HERO}}", hero_tpl).replace("{{ROOT}}", "./")
        for k, v in subs.items():
            page = page.replace(k, v)
        page = page.replace("{{LANG_SWITCH}}", switch)
        left = re.findall(r"\{\{[A-Z_]+\}\}", page)
        if left:
            sys.exit("%s: unreplaced placeholders: %s"
                     % (code, ", ".join(sorted(set(left)))))
        if ('<link rel="canonical" href="%s">' % lang_base) not in page:
            sys.exit("%s: canonical URL missing or wrong" % code)
        if ('<meta property="og:url" content="%s">' % lang_base) not in page:
            sys.exit("%s: og:url missing or wrong" % code)

        write(os.path.join(sub, "index.html"), page)
        write(os.path.join(sub, "styles.css"), read(os.path.join(WEB, "styles.css")))
        write(os.path.join(sub, "search.js"), read(os.path.join(WEB, "search.js")))
        write(os.path.join(sub, "app.js"), read(os.path.join(WEB, "app.js")))
        write(os.path.join(sub, "chrome.js"), read(os.path.join(WEB, "chrome.js")))
        write(os.path.join(sub, "lang.js"), read(os.path.join(WEB, "lang.js")))
        write(os.path.join(sub, "graph.js"), read(os.path.join(WEB, "graph.js")))
        write(os.path.join(sub, "lineage.js"), read(os.path.join(WEB, "lineage.js")))
        # The vendored sigma + graphology are optional at build time:
        # without them the graph page still ships, with its static
        # fallback list visible (graph.js checks for the globals).
        # The release builds carry no licence text, and MIT requires the
        # notice in every copy, so the deployed copy opens with it
        # (web/vendor/<name>.LICENSE.txt, as shipped in the npm package).
        for vend in ("graphology.min.js", "sigma.min.js"):
            vendor = os.path.join(WEB, "vendor", vend)
            if os.path.exists(vendor):
                lic = read(os.path.join(WEB, "vendor",
                                        vend.split(".")[0] + ".LICENSE.txt"))
                if "*/" in lic:
                    sys.exit("web/vendor/%s LICENSE text contains '*/', which would end the comment"
                             % vend)
                write_bytes(os.path.join(sub, vend),
                            ("/*!\n%s\n*/\n" % lic.strip()).encode("utf-8")
                            + open(vendor, "rb").read())
            else:
                print("  note: web/vendor/%s is absent; "
                      "/graph/ will serve its static fallback" % vend)
        sitemap_urls.append((lang_base, "weekly", "1.0"))

        for name in PAGES:
            body = ov.page(name)
            if not body.strip():
                sys.exit("data/i18n/%s.yaml carries no `pages.%s`" % (code, name))
            # About carries the list of topic pages, so none is orphaned.
            body = body.replace("{{TOPIC_LINKS}}",
                                render_topic_links(payload, None, "{{ROOT}}")
                                if topic_doc else "")
            # About also lists the guides, so none is orphaned.
            rs_about = RP.strings(res_cfg, code)
            body = body.replace("{{GUIDE_LINKS}}", "<ul>\n%s\n</ul>" % "\n".join(
                ['<li><a href="{{ROOT}}datasets/">%s</a></li>' % esc(rs_about["indexTitle"]),
                 '<li><a href="{{ROOT}}guides/">%s</a></li>' % esc(rs_about["guidesTitle"])]
                + ['<li><a href="{{ROOT}}guides/%s/">%s</a></li>'
                   % (esc(g["slug"]), esc(((g.get(code) or {}).get("title") or g["en"]["title"])))
                   for g in rp_guides]))
            p_title = ov.ui("page%sTitle" % name.title(), name.title())
            p_desc = desc_short(fill(ov.ui("page%sDesc" % name.title(), ""), shared), code)
            # The eyebrow (a lone kicker line) becomes a breadcrumb, like
            # every other page: Home / <title>. The kicker text lives in
            # data/i18n/*.yaml's pages.* body, which this build does not
            # own, so the swap happens here at render time.
            home_label = (topic_strings(topic_doc, code).get("home", "Home")
                          if topic_doc else "Home")
            body = re.sub(r'<p class="kicker">.*?</p>',
                          '<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
                          '<a href="{{ROOT}}">%s</a> / %s</p></nav>'
                          % (esc(home_label), esc(p_title)),
                          body, count=1, flags=re.S)
            html_ = (tpl.replace("{{BODY}}", body)
                     .replace("{{PAGE_TITLE}}", esc(p_title))
                     .replace("{{PAGE_DESC}}", esc(p_desc))
                     .replace("{{PAGE_URL}}", esc(lang_base + name + "/"))
                     .replace("{{ROOT}}", "../"))
            for k, v in subs.items():
                html_ = html_.replace(k, v)
            html_ = html_.replace("{{LANG_SWITCH}}", i18n.switch_links(
                base, langs, code, name + "/"))
            html_ = mark_nav(html_, "%s/%s" % (code, name))
            left = re.findall(r"\{\{[A-Z_]+\}\}", html_)
            if left:
                sys.exit("%s/%s: unreplaced placeholders: %s"
                         % (code, name, ", ".join(sorted(set(left)))))
            # Every page carries the favicon + share image, even the
            # standalone pages whose head comes from page.html.
            html_ = add_to_head(html_, lang_base + name + "/",
                                brand_assets.head_brand(base))
            # ... and the standalone pages need hreflang + og too, for the
            # same reason: page.html carries neither.
            html_ = add_to_head(html_, lang_base + name + "/",
                                head_extra_static(
                                    cfg, base, langs, entry, name,
                                    p_title, p_desc,
                                    top_for(ov, code, "title", cfg["title"])))
            if name == "about":
                ld, nfaq = faq_jsonld(html_)
                faq_counts[code] = nfaq
                if ld:
                    html_ = add_to_head(html_, lang_base + name + "/", ld)
            write(os.path.join(sub, name, "index.html"), html_)
            sitemap_urls.append((lang_base + name + "/", "monthly", "0.3"))

        strings = topic_strings(topic_doc, code) if topic_doc else {}

        cl_url = lang_base + CHANGELOG_PATH
        cl_desc = desc_short(re.sub(r"\s+", " ", fill(ov.ui("pageChangelogDesc"), shared)).strip(), code)
        cl_lang, cl_untranslated = changelog_for(cl_entries, entry)
        html_ = (tpl.replace("{{BODY}}", render_changelog_body(
                     cl_lang, code, ov, strings, cfg, entry["html"], cl_untranslated,
                     None if code == i18n.SOURCE else entry["changelog"]))
                 .replace("{{PAGE_TITLE}}", esc(ov.ui("pageChangelogTitle", "Changelog")))
                 .replace("{{PAGE_DESC}}", esc(cl_desc))
                 .replace("{{PAGE_URL}}", esc(cl_url))
                 .replace("{{ROOT}}", "../"))
        for k, v in subs.items():
            html_ = html_.replace(k, v)
        html_ = html_.replace("{{LANG_SWITCH}}", i18n.switch_links(
            base, langs, code, CHANGELOG_PATH))
        html_ = mark_nav(html_, "%s/changelog" % code)
        left = re.findall(r"\{\{[A-Z_]+\}\}", html_)
        if left:
            sys.exit("%s/changelog: unreplaced placeholders: %s"
                     % (code, ", ".join(sorted(set(left)))))
        html_ = add_to_head(html_, cl_url, head_extra_changelog(
            cfg, base, langs, entry, ov, cl_desc))
        write(os.path.join(sub, "changelog", "index.html"), html_)
        write(os.path.join(sub, "changelog", "feed.xml"),
              render_changelog_rss(cl_lang, code, ov, lang_base, cfg))
        write(os.path.join(sub, "changelog", "feed.xsl"), NEWS_FEED_XSL)
        sitemap_urls.append((cl_url, "weekly", "0.4"))

        n_url = lang_base + NEWS_PATH
        n_desc = desc_short(re.sub(r"\s+", " ", fill(ov.ui("pageNewsDesc"), shared)).strip(), code)
        html_ = fill_page(tpl, render_news_body(news_items, code, ov, strings),
                          ov.ui("pageNewsTitle", "News"), n_desc,
                          n_url, "../", subs, "%s/news" % code,
                          i18n.switch_links(base, langs, code, NEWS_PATH))
        html_ = add_to_head(html_, n_url, head_extra_changelog(
            cfg, base, langs, entry, ov, n_desc).replace(
                CHANGELOG_PATH, NEWS_PATH).replace(
                ov.ui("pageChangelogTitle", "Changelog"),
                ov.ui("pageNewsTitle", "News")))
        write(os.path.join(sub, "news", "index.html"), html_)
        write(os.path.join(sub, "news", "feed.xml"),
              render_news_rss(news_items, code, ov, lang_base, cfg))
        write(os.path.join(sub, "news", "feed.xsl"), NEWS_FEED_XSL)
        sitemap_urls.append((n_url, "daily", "0.7"))

        g_url = lang_base + GRAPH_PATH
        g_desc = re.sub(r"\s+", " ", fill(ov.ui("pageGraphDesc"), shared)).strip()
        # The graph index gets its own hero, not the shared one: the shared
        # hero's <h1> is the site title and its stat tiles duplicate the
        # homepage's. This one is the graph title plus one count line of
        # the graph itself (category graphs, nodes, relations).
        g_counts = ov.ui("graphCardCounts", "{nodes} nodes · {edges} relations") \
            .replace("{nodes}", str(len(graph["nodes"]))) \
            .replace("{edges}", str(len(graph["edges"])))
        if code == "zh":
            g_counts = "%d 个分类图 · %s" % (len(graph_slices), g_counts)
        else:
            g_counts = "%d category graphs · %s" % (len(graph_slices), g_counts)
        g_hero = ('<section class="hero"><h1 class="hero-title">%s</h1>'
                  '<p class="g-counts">%s</p></section>'
                  % (esc(ov.ui("pageGraphTitle", "Knowledge Graph")), esc(g_counts)))
        html_ = fill_page(tpl, g_hero + render_graph_index_body(payload, ov, code,
                                                                graph_slices, lineages,
                                                                root="../", rp_table=rp_table),
                          ov.ui("pageGraphTitle", "Knowledge Graph"), g_desc,
                          g_url, "../", subs, "%s/graph" % code,
                          i18n.switch_links(base, langs, code, GRAPH_PATH))
        # Laid out like a homepage tab (full width, panel heading), not like
        # a prose page.
        if html_.count('<main id="main" class="wrap prose">') != 1:
            sys.exit("graph page: expected exactly one <main id=\"main\" class=\"wrap prose\">")
        html_ = html_.replace('<main id="main" class="wrap prose">', '<main id="main" class="wrap section-page">')
        html_ = add_to_head(html_, g_url, head_extra_graph(
            cfg, base, langs, entry, ov, g_desc))
        write(os.path.join(sub, "graph", "index.html"), html_)
        sitemap_urls.append((g_url, "monthly", "0.5"))

        # One page per remaining homepage tab (see SECTION_PAGES), laid out
        # like /graph/: the shared intro, the section heading, its table.
        sec_tokens = dict(shared, teams=c.get("teams", 0))
        for sec in SECTION_PAGES:
            rel = sec + "/"
            s_url = lang_base + rel
            s_title = ov.ui("page%sTitle" % sec.capitalize())
            s_desc = re.sub(r"\s+", " ", fill(ov.ui("page%sDesc" % sec.capitalize()), sec_tokens)).strip()
            # Like /graph/: no shared homepage hero (its <h1> is the site
            # title and its stat tiles duplicate the homepage). The page
            # opens with a breadcrumb and its own <h1> instead.
            home_label = (topic_strings(topic_doc, code).get("home", "Home")
                          if topic_doc else "Home")
            body = ('<nav class="crumbs" aria-label="breadcrumb"><p class="kicker">'
                    '<a href="{{ROOT}}">%s</a> / %s</p></nav>'
                    % (esc(home_label), esc(s_title))
                    + '<h1>%s</h1>' % esc(s_title)
                    + '<p class="panel-intro">%s</p>' % esc(s_desc)
                    + render_section_tables(payload, ov, sec, "{{ROOT}}", rp_table))
            html_ = fill_page(tpl, body, s_title, s_desc, s_url, "../", subs,
                              "%s/%s" % (code, rel), i18n.switch_links(base, langs, code, rel))
            if html_.count('<main id="main" class="wrap prose">') != 1:
                sys.exit("%s page: expected exactly one <main id=\"main\" class=\"wrap prose\">" % sec)
            html_ = html_.replace('<main id="main" class="wrap prose">', '<main id="main" class="wrap section-page">')
            html_ = add_to_head(html_, s_url, head_extra_graph(
                cfg, base, langs, entry, ov, s_desc, rel=rel, title=s_title))
            write(os.path.join(sub, sec, "index.html"), html_)
            sitemap_urls.append((s_url, "weekly", "0.6"))

        # One small graph page per category slice; each loads only its
        # own data.json (written beside data.json at the end of the
        # loop body), so no page ships another category's nodes.
        slice_pages = [
            ("backbone", ov.ui("graphBackboneTitle", "Team backbone"),
             ov.ui("graphBackboneIntro", ""), ov.ui("graphBackboneDesc", ""),
             _backbone_note(ov)),
            ("datasets",
             ov.ui("graphDatasetsTitle", "Datasets & the papers that use them"),
             ov.ui("graphDatasetsIntro", ""), ov.ui("graphDatasetsDesc", ""),
             _datasets_note(ov, graph_slices["datasets"], payload_en)),
        ]
        # Lead each topic page's meta description with the topic's name: the
        # shared sentence alone gave all 17 topic graphs one description.
        topic_sep = "：" if code == "zh" else ": "
        for t in payload["topics"]:
            slice_pages.append(("topic/" + t["id"], t["name"],
                                ov.ui("graphTopicIntro", ""),
                                t["name"] + topic_sep + ov.ui("graphTopicDesc", ""), ""))
        grels = graph_rels.setdefault(code, [])
        for name, title, intro, desc, note_html in slice_pages:
            rel = GRAPH_PATH + name + "/"
            url = lang_base + rel
            desc = re.sub(r"\s+", " ", fill(desc, shared)).strip()
            depth = rel.rstrip("/").count("/") + 1
            html_ = fill_page(
                tpl, render_graph_slice_body(
                    ov, code, title, intro, graph_slices[name],
                    # Back to the graph index, where the nav's Graph
                    # item goes (fill_page fills {{ROOT}}).
                    back="{{ROOT}}graph/",
                    data_v=hashlib.sha256(
                        graph_slice_json[name].encode("utf-8")
                    ).hexdigest()[:10],
                    note_html=note_html),
                title, desc, url, "../" * depth,
                subs, "%s/%s" % (code, rel),
                i18n.switch_links(base, langs, code, rel))
            html_ = add_to_head(html_, url, head_extra_graph(
                cfg, base, langs, entry, ov, desc, rel=rel, title=title,
                parent=True))
            write(os.path.join(sub, "graph", *name.split("/"), "index.html"),
                  html_)
            sitemap_urls.append((url, "monthly", "0.5"))
            grels.append(rel)

        # One static page per curated lineage, under the graph index:
        # the tree canvas (render_lineage_body) — no slice, no
        # data.json, so none of the slice machinery applies to it.
        lin_rels = lineage_rels.setdefault(code, [])
        for lin in lineages:
            rel = GRAPH_PATH + "lineage/" + lin["id"] + "/"
            url = lang_base + rel
            l_title = lin_text(lin["title"], code)
            l_desc = re.sub(r"\s+", " ",
                            fill(lin_text(lin["description"], code),
                                 shared)).strip()
            depth = rel.rstrip("/").count("/") + 1
            html_ = fill_page(
                tpl, render_lineage_body(payload, ov, code, lin),
                l_title, l_desc, url, "../" * depth,
                subs, "%s/%s" % (code, rel),
                i18n.switch_links(base, langs, code, rel))
            html_ = add_to_head(html_, url, head_extra_graph(
                cfg, base, langs, entry, ov, l_desc, rel=rel, title=l_title,
                parent=True))
            write(os.path.join(sub, "graph", "lineage", lin["id"],
                               "index.html"), html_)
            sitemap_urls.append((url, "monthly", "0.5"))
            lin_rels.append(rel)

        for tid in topic_ids:
            tp = topic_doc["topics"][tid]
            t_title = topic_text(tp, code, "title")
            t_desc = desc_short(re.sub(r"\s+", " ", topic_text(tp, code, "description")), code)
            t_url = topic_url(lang_base, tid)
            rs = RP.strings(res_cfg, code)
            body = render_topic_body(
                tid, tp, payload, code, strings, ov, res_pages=rp_res, rs=rs,
                guides=[(g["slug"], (g.get(code) or {}).get("title") or g["en"]["title"])
                        for g in rp_topic_guides.get(tid, [])])
            html_ = (tpl.replace("{{BODY}}", body)
                     .replace("{{PAGE_TITLE}}", esc(t_title))
                     .replace("{{PAGE_DESC}}", esc(t_desc))
                     .replace("{{PAGE_URL}}", esc(t_url))
                     .replace("{{ROOT}}", "../../"))
            for k, v in subs.items():
                html_ = html_.replace(k, v)
            html_ = html_.replace("{{LANG_SWITCH}}", i18n.switch_links(
                base, langs, code, "topics/" + tid + "/"))
            html_ = mark_nav(html_, "%s/topics/%s" % (code, tid))
            left = re.findall(r"\{\{[A-Z_]+\}\}", html_)
            if left:
                sys.exit("%s/topics/%s: unreplaced placeholders: %s"
                         % (code, tid, ", ".join(sorted(set(left)))))
            html_ = add_to_head(html_, t_url, head_extra_topic(
                cfg, base, langs, entry, tid,
                "%s \u2014 %s" % (t_title, top_for(ov, code, "title", cfg["title"])),
                t_desc, payload, ov))
            ld, _nfaq = faq_jsonld(html_)
            if ld:
                html_ = add_to_head(html_, t_url, ld)
            write(os.path.join(sub, "topics", tid, "index.html"), html_)
            sitemap_urls.append((t_url, "weekly", "0.6"))

        # /topics/: the index of the hub pages above. It used to be a 404,
        # although /datasets/, /guides/ and /graph/ all had an index.
        if topic_ids:
            ti_rel = "topics/"
            ti_url = lang_base + ti_rel
            ti_title = strings.get("indexTitle", "Topics")
            ti_desc = re.sub(r"\s+", " ", strings.get("indexDesc", "")
                             .replace("{n}", str(len(topic_ids)))).strip()
            html_ = fill_page(tpl, render_topics_index(payload, topic_ids, strings),
                              ti_title, ti_desc, ti_url, "../", subs,
                              "%s/topics" % code,
                              i18n.switch_links(base, langs, code, ti_rel))
            html_ = add_to_head(html_, ti_url, head_extra_graph(
                cfg, base, langs, entry, ov, ti_desc, rel=ti_rel, title=ti_title))
            write(os.path.join(sub, "topics", "index.html"), html_)
            sitemap_urls.append((ti_url, "weekly", "0.6"))

        # ------------------------------------- datasets, benchmarks, guides
        site_t = top_for(ov, code, "title", cfg["title"])
        rsite = RP.Site(sys.modules[__name__], cfg, res_cfg, guides_doc, topic_doc or {},
                        rp_pages, payload, payload_en, entry, langs, base,
                        meta["last_updated"], topic_ids)
        rs = rsite.s
        # Verified paper->dataset edges (graph enrichment), reversed for
        # the dataset pages' "papers that use it" section.
        verified_by_dataset = {}
        for rec in (g_paper_datasets or []):
            for u in rec.get("uses") or []:
                verified_by_dataset.setdefault(u["dataset"], []).append(rec["paper"])
        rsite.verified_by_dataset = verified_by_dataset
        added = new_pages.setdefault(code, [])
        guides_for = {}
        for g in rp_guides:
            for rel in rsite.guide_members(g):
                guides_for.setdefault(rel, []).append(g)

        def emit(rel, body, title, desc, head, depth):
            url = lang_base + rel
            html_ = fill_page(tpl, body, title, desc, url, "../" * depth, subs,
                              "%s/%s" % (code, rel),
                              i18n.switch_links(base, langs, code, rel))
            html_ = add_to_head(html_, url, head(
                "%s \u2014 %s" % (title, site_t), desc))
            if rel.startswith(RP.GUIDES_PATH) and rel != RP.GUIDES_PATH:
                ld, _ = faq_jsonld(html_)
                if ld:
                    html_ = add_to_head(html_, url, ld)
            write(os.path.join(sub, rel, "index.html"), html_)
            added.append(rel)

        t_ = rs["indexTitle"]
        d_ = rs["indexDesc"]
        # The datasets index also points at the graph's dataset slice
        # (which papers use which datasets): a reader cross-link, and
        # it keeps /graph/datasets/ from being an orphan page.
        emit(RP.DATASETS_PATH,
             rsite.index_body() +
             '<p><a href="../graph/datasets/">%s</a></p>'
             % esc(ov.ui("graphDatasetsTitle",
                         "Datasets & the papers that use them")),
             t_, d_, lambda t, d: rsite.index_head(t, d), 1)
        sitemap_urls.append((lang_base + RP.DATASETS_PATH, "weekly", "0.6"))
        for pg in rp_pages:
            t_ = rsite.resource_title(pg)
            d_ = rsite.resource_desc(pg)
            emit(pg["rel"], rsite.resource_body(pg, guides_for), t_, d_,
                 lambda t, d, pg=pg: rsite.resource_head(pg, t, d), 2)
            sitemap_urls.append((lang_base + pg["rel"], "monthly", "0.5"))
        emit(RP.GUIDES_PATH, rsite.guides_index_body(), rs["guidesTitle"], rs["guidesDesc"],
             lambda t, d: rsite.guides_index_head(t, d), 1)
        sitemap_urls.append((lang_base + RP.GUIDES_PATH, "monthly", "0.5"))
        for g in rp_guides:
            t_ = rsite.g_text(g, "title")
            d_ = rsite.g_text(g, "description")
            emit(RP.GUIDES_PATH + g["slug"] + "/", rsite.guide_body(g), t_, d_,
                 lambda t, d, g=g: rsite.guide_head(g, t, d), 2)
            sitemap_urls.append((lang_base + RP.GUIDES_PATH + g["slug"] + "/", "monthly", "0.6"))
        # Paper pages (P2): /papers/ index + one page per paper.
        authors_by_paper = {}
        for pid, rec in (g_authors or {}).items():
            authors_by_paper[pid] = [a["name"] for a in rec.get("authors") or []]
        datasets_by_paper = {}
        for rec in (g_paper_datasets or []):
            datasets_by_paper[rec["paper"]] = [u["dataset"]
                                               for u in rec.get("uses") or []]
        pidx_title = ov.ui("pagePapersTitle", "Papers")
        pidx_desc = re.sub(r"\s+", " ", fill(
            ov.ui("pagePapersDesc", ""), shared)).strip()
        html_ = fill_page(tpl, render_papers_index(payload, code, ov,
                                                   set(topic_ids)),
                          pidx_title, pidx_desc, lang_base + PAPERS_PATH,
                          "../", subs, "%s/papers" % code,
                          i18n.switch_links(base, langs, code, PAPERS_PATH))
        html_ = add_to_head(html_, lang_base + PAPERS_PATH,
                            head_extra_graph(cfg, base, langs, entry, ov,
                                             pidx_desc, rel=PAPERS_PATH,
                                             title=pidx_title))
        write(os.path.join(sub, "papers", "index.html"), html_)
        sitemap_urls.append((lang_base + PAPERS_PATH, "weekly", "0.7"))
        for p in payload["papers"]:
            rel = PAPERS_PATH + p["id"] + "/"
            p_title = paper_label(p)
            p_desc = desc_short(re.sub(
                r"\s+", " ", p.get("blurb") or p.get("note") or p_title).strip(),
                code)
            body = render_paper_body(
                p, payload, code, ov, authors_by_paper.get(p["id"], []),
                datasets_by_paper.get(p["id"], []), rp_res, set(topic_ids))
            html_ = fill_page(tpl, body, p_title, p_desc, lang_base + rel,
                              "../../", subs, "%s/%s" % (code, rel),
                              i18n.switch_links(base, langs, code, rel))
            html_ = add_to_head(html_, lang_base + rel, head_extra_paper(
                cfg, base, langs, entry, p, p_title, p_desc, ov,
                authors_by_paper.get(p["id"], [])))
            write(os.path.join(sub, "papers", p["id"], "index.html"), html_)
            sitemap_urls.append((lang_base + rel, "monthly", "0.5"))
        # Toolkit pages (P3): one per toolkit under /toolkits/<slug>/.
        for r in payload["toolkits"]:
            rel = TOOLKITS_PATH + toolkit_slug(r) + "/"
            t_title = r.get("label") or r["name"]
            t_desc = desc_short(re.sub(
                r"\s+", " ", r.get("note") or t_title).strip(), code)
            body = render_toolkit_body(r, payload, code, ov)
            html_ = fill_page(tpl, body, t_title, t_desc, lang_base + rel,
                              "../../", subs, "%s/%s" % (code, rel),
                              i18n.switch_links(base, langs, code, rel))
            html_ = add_to_head(html_, lang_base + rel, head_extra_toolkit(
                cfg, base, langs, entry, r, t_title, t_desc, ov))
            write(os.path.join(sub, "toolkits", toolkit_slug(r),
                               "index.html"), html_)
            sitemap_urls.append((lang_base + rel, "monthly", "0.5"))
        if rsite.problems:
            print("RESOURCE / GUIDE PAGES INVALID (%s):" % code)
            for x in rsite.problems:
                print("  -", x)
            sys.exit(1)

        write(os.path.join(sub, "data.json"),
              json.dumps(payload, ensure_ascii=False, indent=1) + "\n")

        # Stub pages for addresses that no longer exist (data/redirects.yaml).
        for old_rel, new_rel in sorted((load("redirects.yaml") or {}).items()):
            if not os.path.exists(os.path.join(sub, new_rel, "index.html")):
                sys.exit("%s: data/redirects.yaml sends %s to %s, which was not built"
                         % (code, old_rel, new_rel))
            old_page = os.path.join(sub, old_rel, "index.html")
            if os.path.exists(old_page) and 'http-equiv="refresh"' not in read(old_page):
                sys.exit("%s: data/redirects.yaml lists %s, which is a real page now"
                         % (code, old_rel))
            target = lang_base + new_rel
            slug = old_rel.rstrip("/").split("/")[-1]
            write(os.path.join(sub, old_rel, "index.html"),
                  '<!DOCTYPE html>\n<html lang="%s"><head><meta charset="utf-8">\n'
                  '<title>Moved \u2014 %s</title>\n'
                  '<meta name="robots" content="noindex">\n'
                  '<link rel="canonical" href="%s">\n'
                  '<meta http-equiv="refresh" content="0; url=%s">\n'
                  '</head><body><p><a href="%s">%s</a></p>'
                  '<script>location.replace(%s)</script></body></html>\n'
                  % (esc(entry["html"]), esc(slug), esc(target), esc(target),
                     esc(target), esc(target), json.dumps(target)))

        # Each category page's own slice, beside its index.html; no
        # monolithic graph.json exists any more.
        for name, text in graph_slice_json.items():
            write(os.path.join(sub, "graph", *name.split("/"), "data.json"),
                  text)

    write(os.path.join(out, "robots.txt"), render_robots(base))
    en_payload = build_payload(i18n.SOURCE)
    write(os.path.join(out, "llms.txt"),
          render_llms(cfg, base, en_payload["counts"], en_payload["topics"],
                      set(topic_ids), rp_pages, rp_guides, payload_en,
                      lineages,
                      graph_papers=sum(1 for n in graph["nodes"]
                                       if n["t"] == "paper")))
    write(os.path.join(out, "llms-full.txt"),
          render_llms_full(cfg, base, payload_en, news_items, rp_pages))
    # Brand files: the favicon, the iOS touch icon and the share image.
    # Generated from assets/logo.svg's geometry (brand_assets), so the repo
    # carries no binary blobs and the build stays stdlib-only.
    write(os.path.join(out, "favicon.svg"),
          read(os.path.join(ROOT, "assets", "logo.svg")))
    write_bytes(os.path.join(out, "favicon.ico"), brand_assets.favicon_ico())
    write_bytes(os.path.join(out, "apple-touch-icon.png"),
                brand_assets.apple_touch_icon())
    write_bytes(os.path.join(out, "og-image.png"), brand_assets.og_image())
    # IndexNow (Bing, Yandex, ...): the key file must be served at the site
    # root; the deploy workflow pings api.indexnow.org with the sitemap URLs.
    if cfg.get("indexnow_key"):
        write(os.path.join(out, "%s.txt" % cfg["indexnow_key"]),
              cfg["indexnow_key"] + "\n")
    # Custom 404 page. GitHub Pages serves /404.html for every unknown path,
    # so one bilingual page at the site root covers both languages (there is
    # no /zh/404.html: Pages never serves it). It is deliberately NOT in
    # sitemap.xml — a 404 is not a page to index. Built with the English
    # substitutions (subs_en); the body itself carries both languages.
    if subs_en is None:
        sys.exit("English substitutions missing; cannot build 404.html")
    body_404 = (
        '<h1>404 — Page not found</h1>'
        '<p class="lede">This page does not exist, or it moved. '
        'The directory is still here:</p>'
        '<ul>'
        '<li><a href="/">Awesome Computed Tomography — home</a></li>'
        '<li><a href="/topics/">Browse papers by topic</a></li>'
        '<li><a href="' + esc(cfg["repo_url"]) + '">The repository on GitHub</a></li>'
        '</ul>'
        '<section lang="zh-Hans">'
        '<h2>页面不存在</h2>'
        '<p>这个页面不存在，或者已经移动。目录还在：</p>'
        '<ul>'
        '<li><a href="/zh/">Awesome Computed Tomography — 首页</a></li>'
        '<li><a href="/zh/topics/">按主题浏览</a></li>'
        '</ul>'
        '</section>'
    )
    # The 404 is served for any unknown path, so every link in it is
    # root-relative (a relative "./" would resolve against the missing
    # path). Its switcher links to both homepages: there is no "same page
    # in the other language" for a page that does not exist.
    switch_404 = "".join(
        '<a href="/%s" hreflang="%s" lang="%s">%s</a>'
        % (esc(e.get("path") or ""), esc(e["hreflang"]), esc(e["html"]), esc(e["label"]))
        for e in langs)
    html_404 = fill_page(tpl, body_404, "Page not found",
                         "The page you asked for does not exist.",
                         base, "/", subs_en, "en/404", switch_404)
    # Like every standalone page, the 404 carries the favicon + share image
    # and og tags (the brand self-check requires them on every HTML file
    # except the hreflang alternates, from which the 404 is exempt — it
    # has no per-language URL). head_extra_static gets name="" and so
    # omits the alternates and og:url and adds noindex.
    html_404 = add_to_head(html_404, base, brand_assets.head_brand(base))
    entry_en = next(e for e in langs if e["code"] == i18n.SOURCE)
    html_404 = add_to_head(html_404, base, head_extra_static(
        cfg, base, langs, entry_en, "", "Page not found",
        "The page you asked for does not exist.",
        top_for(i18n.load(i18n.SOURCE), i18n.SOURCE, "title", cfg["title"])))
    # A 404 carries no canonical: it is not a page to index (the noindex
    # comes from head_extra_static with name=""). fill_page always writes
    # one from PAGE_URL, so strip it back out — after add_to_head, which
    # anchors its inserts on that very link.
    html_404 = re.sub(r'\s*<link rel="canonical" href="[^"]*">', "", html_404, count=1)
    write(os.path.join(out, "404.html"), html_404)
    # <lastmod> is the content date (data/meta.yaml last_updated), not the
    # build date: a rebuild that changes no data must not tell search engines
    # that every page changed today.
    write(os.path.join(out, "sitemap.xml"),
          render_sitemap(sitemap_urls, str(meta["last_updated"])))
    write(os.path.join(out, ".nojekyll"), "")

    # Version every page's core stylesheet and scripts, as the graph and
    # lineage pages already do (see _asset_version). GitHub Pages serves them
    # with max-age=600, so for ten minutes after a deploy a browser could pair
    # the new HTML (and its inline data) with the previous app.js or
    # styles.css. A content hash in the URL makes each deploy a new URL.
    core_re = re.compile(r'((?:href|src)="(?:[^"?#]*/)?)(%s)"'
                         % "|".join(re.escape(a) for a in CORE_ASSETS))
    for dirpath, _dirs, files in os.walk(out):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(dirpath, fn)
            html_text = read(fp)
            new_text = core_re.sub(
                lambda m: '%s%s?v=%s"' % (m.group(1), m.group(2),
                                          _asset_version(m.group(2))),
                html_text)
            if new_text != html_text:
                write(fp, new_text)

    # GitHub Pages reads CNAME from the deployed files. With the Actions source
    # the domain is also set in Settings -> Pages, but writing it here keeps the
    # site's own record of where it belongs beside the canonical URL it was
    # built with, so the two cannot drift apart.
    if not cfg.get("_url_from_repo") and not cfg.get("_url_from_cli"):
        write(os.path.join(out, "CNAME"), host_of(base) + "\n")
    else:
        # No configured custom domain (url cleared -> github.io origin)
        # or a temporary --url preview: a CNAME left over from an
        # earlier build would claim a domain this build is not for,
        # and a --url build must not mint one for the preview host.
        _stale_cname = os.path.join(out, "CNAME")
        if os.path.exists(_stale_cname):
            os.remove(_stale_cname)

    # ------------------------------------------------------------ self-check
    # A deployment must expose exactly one origin, or search engines split the
    # ranking between the custom domain and the free github.io copy.
    #
    # Only *this repository's* Pages address counts as a leak. Third-party
    # project pages on *.github.io are ordinary links in a corpus of papers
    # (ooonesevennn.github.io/DiffNR/, open-pros.github.io, ...), so a bare
    # "github.io" substring test would fail the build on perfectly good data.
    # The canonical / og:url pair is checked per language above, where each
    # language's own URL is known; what is left here is origin-level.
    problems = []
    if "Sitemap: %ssitemap.xml" % base not in read(os.path.join(out, "robots.txt")):
        problems.append("robots.txt sitemap points elsewhere")
    if not cfg.get("_url_from_repo"):
        own_pages = "%s.github.io" % (cfg["repo"].split("/")[0] or "\x00")
        # Scan the whole output tree, not just the three root files:
        # a leak into a subpage, data.json or llms.txt splits ranking
        # exactly the same way.
        for dirpath, _dirs, files in os.walk(out):
            for fname in sorted(files):
                if not fname.endswith((".html", ".txt", ".xml", ".json")):
                    continue
                fp = os.path.join(dirpath, fname)
                if own_pages in read(fp):
                    problems.append("our own Pages address (%s) leaked into %s of a "
                                    "custom-domain build"
                                    % (own_pages, os.path.relpath(fp, out)))
        if not cfg.get("_url_from_cli"):
            cname = os.path.join(out, "CNAME")
            if not os.path.exists(cname) or read(cname).strip() != host_of(base):
                problems.append("CNAME is missing or does not match the configured origin")
    # ------------------------------------------------------- note translation
    # A note lives in English in data/*.yaml and may be translated in
    # data/i18n/<code>.yaml. The overlay is merged at export time, so a
    # translated note has to appear in that language's data.json. This used to
    # silently fall back to English because export_site_data read the raw
    # field; asserting it here keeps that from coming back. Missing *entire*
    # translations are fine (that is a normal fallback), but a translation
    # that exists and gets dropped is a bug.
    for entry in langs:
        code = entry["code"]
        if code == i18n.SOURCE:
            continue
        ov = i18n.load(code)
        sub = os.path.join(out, entry.get("path") or "")
        data = json.load(io.open(os.path.join(sub, "data.json"), encoding="utf-8"))
        for table, key_field in (("papers", "id"), ("toolkits", "name"),
                                 ("datasets", "name"), ("benchmarks", "name"),
                                 ("learning", "name")):
            for rec in data.get(table) or []:
                want = ov.item(table, rec[key_field]).get("note")
                if want and rec.get("note") != want:
                    problems.append(
                        "%s/%s: %s %r has a translated note that did not reach "
                        "data.json" % (code, table, key_field, rec[key_field]))
        # Teams carry their long text in `intro` rather than `note`, keyed by
        # the team's id; the same dropped-translation guard applies.
        for rec in data.get("teams") or []:
            want = ov.item("teams", rec["id"]).get("intro")
            if want and rec.get("intro") != re.sub(r"\s+", " ", want).strip():
                problems.append(
                    "%s/teams: id %r has a translated intro that did not reach "
                    "data.json" % (code, rec["id"]))

    # ------------------------------------------------------------ topic pages
    # Every topic page must name itself as canonical and carry the full set of
    # hreflang alternates (each language plus x-default), or search engines
    # treat the two editions as duplicates instead of translations.
    default = i18n.default_language(langs)
    for entry in langs:
        sub = os.path.join(out, entry.get("path") or "")
        lang_base = i18n.url_for(base, entry)
        for tid in topic_ids:
            f = os.path.join(sub, "topics", tid, "index.html")
            if not os.path.exists(f):
                problems.append("%s: topic page %s was not written" % (entry["code"], tid))
                continue
            page = read(f)
            if ('<link rel="canonical" href="%s">' % esc(topic_url(lang_base, tid))) not in page:
                problems.append("%s/topics/%s: canonical missing or wrong" % (entry["code"], tid))
            want = [(e["hreflang"], topic_url(i18n.url_for(base, e), tid)) for e in langs]
            want.append(("x-default", topic_url(i18n.url_for(base, default), tid)))
            for hl, u in want:
                if ('<link rel="alternate" hreflang="%s" href="%s">' % (esc(hl), esc(u))) not in page:
                    problems.append("%s/topics/%s: hreflang %s missing or wrong"
                                    % (entry["code"], tid, hl))
            if '"BreadcrumbList"' not in page or '"CollectionPage"' not in page:
                problems.append("%s/topics/%s: JSON-LD missing" % (entry["code"], tid))
            if (topic_url(lang_base, tid)) not in read(os.path.join(out, "sitemap.xml")):
                problems.append("%s/topics/%s: not in sitemap.xml" % (entry["code"], tid))
        about = read(os.path.join(sub, "about", "index.html"))
        for tid in topic_ids:
            if 'href="../topics/%s/"' % tid not in about:
                problems.append("%s/about: no link to topic page %s" % (entry["code"], tid))
        if faq_counts.get(entry["code"], 0) and '"FAQPage"' not in about:
            problems.append("%s/about: FAQ present but FAQPage JSON-LD missing" % entry["code"])

    # ------------------------------------------------------------- brand
    # Every page must carry the favicon + share image, or a new page type
    # silently ships without them again. The files themselves must exist:
    # a head that points at a missing favicon.ico is worse than no favicon.
    for name in ("favicon.svg", "favicon.ico", "apple-touch-icon.png",
                 "og-image.png"):
        f = os.path.join(out, name)
        if not os.path.exists(f) or os.path.getsize(f) == 0:
            problems.append("brand file %s was not written" % name)
    for dirpath, _, files in os.walk(out):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            f = os.path.join(dirpath, fn)
            page = read(f)
            if 'http-equiv="refresh"' in page and 'content="noindex"' in page:
                continue            # a redirect stub (data/redirects.yaml)
            if 'rel="icon"' not in page:
                problems.append("%s: favicon link missing"
                                % os.path.relpath(f, out))
            if 'property="og:image"' not in page:
                problems.append("%s: og:image missing"
                                % os.path.relpath(f, out))
            if page.count('name="twitter:card"') != 1:
                problems.append("%s: twitter:card must appear exactly once"
                                % os.path.relpath(f, out))
            # hreflang / og live in the head: the body also carries
            # hreflang on the language switcher, which must not count.
            head = page.split("</head>")[0]
            # 404.html is exempt: a 404 has no per-language URL, so it
            # carries no hreflang alternates (its switcher links to both
            # homepages instead).
            if "hreflang" not in head and os.path.relpath(f, out) != "404.html":
                problems.append("%s: hreflang missing from head"
                                % os.path.relpath(f, out))
            if 'property="og:' not in head:
                problems.append("%s: og: tags missing from head"
                                % os.path.relpath(f, out))

    # ------------------------------------------------- changelog + DataCatalog
    # The changelog page must be canonical, carry every hreflang alternate,
    # a BreadcrumbList, appear in sitemap.xml and be linked from About. The
    # homepage DataCatalog must agree with the live counts and the update date
    # the stat tiles show, or it would be saying something the page does not.
    sitemap = read(os.path.join(out, "sitemap.xml"))
    for entry in langs:
        code = entry["code"]
        sub = os.path.join(out, entry.get("path") or "")
        lang_base = i18n.url_for(base, entry)
        f = os.path.join(sub, "changelog", "index.html")
        if not os.path.exists(f):
            problems.append("%s: changelog page was not written" % code)
        else:
            page = read(f)
            cl_url = lang_base + CHANGELOG_PATH
            if ('<link rel="canonical" href="%s">' % esc(cl_url)) not in page:
                problems.append("%s/changelog: canonical missing or wrong" % code)
            want = [(e["hreflang"], i18n.url_for(base, e) + CHANGELOG_PATH) for e in langs]
            want.append(("x-default", i18n.url_for(base, default) + CHANGELOG_PATH))
            for hl, u in want:
                if ('<link rel="alternate" hreflang="%s" href="%s">' % (esc(hl), esc(u))) not in page:
                    problems.append("%s/changelog: hreflang %s missing or wrong" % (code, hl))
            if '"BreadcrumbList"' not in page:
                problems.append("%s/changelog: BreadcrumbList JSON-LD missing" % code)
            if page.count('class="cl-entry"') != len(cl_entries):
                problems.append("%s/changelog: %d entries rendered, CHANGELOG.md has %d"
                                % (code, page.count('class="cl-entry"'), len(cl_entries)))
            if "<loc>%s</loc>" % esc(cl_url) not in sitemap:
                problems.append("%s/changelog: not in sitemap.xml" % code)
        # Look inside <main> only: the shared footer links the changelog too,
        # and that must not satisfy the check for the About body.
        about = read(os.path.join(sub, "about", "index.html"))
        about_main = re.search(r"<main\b.*?</main>", about, re.S)
        if not about_main or 'href="../changelog/"' not in about_main.group(0):
            problems.append("%s/about: no link to the changelog" % code)

        home = read(os.path.join(sub, "index.html"))
        data = json.load(io.open(os.path.join(sub, "data.json"), encoding="utf-8"))
        cat = None
        for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', home, re.S):
            obj = json.loads(blob)
            if obj.get("@type") == "DataCatalog":
                cat = obj
        if not cat:
            problems.append("%s/index: DataCatalog JSON-LD missing" % code)
            continue
        dc = data["counts"]
        if cat.get("dateModified") != dc["updated"]:
            problems.append("%s/index: DataCatalog dateModified %r != last_updated %r"
                            % (code, cat.get("dateModified"), dc["updated"]))
        if cat.get("url") != lang_base:
            problems.append("%s/index: DataCatalog url is not the page URL" % code)
        names = dict((d["@id"].rsplit("-", 1)[-1], d) for d in cat.get("dataset") or [])
        for key in ("papers", "datasets", "benchmarks"):
            d = names.get(key)
            if not d or not d.get("description", "").startswith(str(dc[key])):
                problems.append("%s/index: DataCatalog dataset %s missing or its count "
                                "is not %d" % (code, key, dc[key]))

    # ------------------------------------- datasets, benchmarks and guides
    # Each new page must be canonical, carry every hreflang alternate and its
    # JSON-LD, be in sitemap.xml, and be linked from another page (no orphans):
    # the index pages from About, entry pages from /datasets/, guides from
    # /guides/ and About. Topic pages must link every entry page they list.
    for entry in langs:
        code = entry["code"]
        sub = os.path.join(out, entry.get("path") or "")
        lang_base = i18n.url_for(base, entry)
        pages_html = {}
        for rel in new_pages.get(code, []):
            f = os.path.join(sub, rel, "index.html")
            page = read(f)
            pages_html[rel] = page
            if ('<link rel="canonical" href="%s">' % esc(lang_base + rel)) not in page:
                problems.append("%s/%s: canonical missing or wrong" % (code, rel))
            want = [(e["hreflang"], i18n.url_for(base, e) + rel) for e in langs]
            want.append(("x-default", i18n.url_for(base, default) + rel))
            for hl, u in want:
                if ('<link rel="alternate" hreflang="%s" href="%s">' % (esc(hl), esc(u))) not in page:
                    problems.append("%s/%s: hreflang %s missing or wrong" % (code, rel, hl))
            if '"BreadcrumbList"' not in page:
                problems.append("%s/%s: BreadcrumbList missing" % (code, rel))
            if rel.startswith(("datasets/", "benchmarks/")) and rel != RP.DATASETS_PATH:
                # Benchmarks are challenges, not datasets (CreativeWork).
                want_type = "CreativeWork" if rel.startswith("benchmarks/") else "Dataset"
                if '"@type":"%s"' % want_type not in page:
                    problems.append("%s/%s: %s JSON-LD missing" % (code, rel, want_type))
            if rel.startswith(RP.GUIDES_PATH) and rel != RP.GUIDES_PATH:
                if '"FAQPage"' not in page or '<section class="faq">' not in page:
                    problems.append("%s/%s: FAQ or FAQPage JSON-LD missing" % (code, rel))
            if "<loc>%s</loc>" % esc(lang_base + rel) not in sitemap:
                problems.append("%s/%s: not in sitemap.xml" % (code, rel))
        about = read(os.path.join(sub, "about", "index.html"))
        idx = pages_html.get(RP.DATASETS_PATH, "")
        gidx = pages_html.get(RP.GUIDES_PATH, "")
        for rel in pages_html:
            if rel in (RP.DATASETS_PATH, RP.GUIDES_PATH):
                linked = ('href="../%s"' % rel) in about
            elif rel.startswith(RP.GUIDES_PATH):
                linked = ('href="../%s"' % rel) in gidx and ('href="../%s"' % rel) in about
            else:
                linked = ('href="../%s"' % rel) in idx
            if not linked:
                problems.append("%s/%s: orphan page (no link from its index or About)" % (code, rel))
        for tid in topic_ids:
            page = read(os.path.join(sub, "topics", tid, "index.html"))
            tp = topic_doc["topics"][tid]
            for kind, r in topic_resources(tp, payload_en):
                rel = rp_res.get((kind, r["name"]))
                if rel and ('href="../../%s"' % rel) not in page:
                    problems.append("%s/topics/%s: no link to %s" % (code, tid, rel))
            for g in rp_topic_guides.get(tid, []):
                if ('href="../../guides/%s/"' % g["slug"]) not in page:
                    problems.append("%s/topics/%s: no link to guide %s" % (code, tid, g["slug"]))

    # ------------------------------------------------------------- graph
    # The graph index must be canonical, carry every hreflang alternate
    # and a BreadcrumbList, appear in sitemap.xml, and link every
    # category page; each category page must meet the same bar, and its
    # data.json must parse, match the slice the build computed, and
    # reconcile with the payload it projects. The retired monolith
    # (graph.json at a language root, a full-graph mode) must not
    # reappear.
    _ov_by_code = {}
    for entry in langs:
        code = entry["code"]
        sub = os.path.join(out, entry.get("path") or "")
        lang_base = i18n.url_for(base, entry)
        f = os.path.join(sub, "graph", "index.html")
        if not os.path.exists(f):
            problems.append("%s: graph page was not written" % code)
            continue
        if os.path.exists(os.path.join(sub, "graph.json")):
            problems.append("%s: retired monolithic graph.json was written"
                            % code)
        page = read(f)
        g_url = lang_base + GRAPH_PATH
        if ('<link rel="canonical" href="%s">' % esc(g_url)) not in page:
            problems.append("%s/graph: canonical missing or wrong" % code)
        want = [(e["hreflang"], i18n.url_for(base, e) + GRAPH_PATH) for e in langs]
        want.append(("x-default", i18n.url_for(base, default) + GRAPH_PATH))
        for hl, u in want:
            if ('<link rel="alternate" hreflang="%s" href="%s">' % (esc(hl), esc(u))) not in page:
                problems.append("%s/graph: hreflang %s missing or wrong" % (code, hl))
        if '"BreadcrumbList"' not in page:
            problems.append("%s/graph: BreadcrumbList JSON-LD missing" % code)
        if "<loc>%s</loc>" % esc(g_url) not in sitemap:
            problems.append("%s/graph: not in sitemap.xml" % code)
        for rel in graph_rels.get(code, []):
            name = rel[len(GRAPH_PATH):].rstrip("/")
            if ('href="%s/"' % name) not in page:
                problems.append("%s/graph: index does not link %s" % (code, rel))
            pf = os.path.join(sub, rel, "index.html")
            if not os.path.exists(pf):
                problems.append("%s/%s: graph page was not written" % (code, rel))
                continue
            ppage = read(pf)
            p_url = lang_base + rel
            if ('<link rel="canonical" href="%s">' % esc(p_url)) not in ppage:
                problems.append("%s/%s: canonical missing or wrong" % (code, rel))
            want = [(e["hreflang"], i18n.url_for(base, e) + rel) for e in langs]
            want.append(("x-default", i18n.url_for(base, default) + rel))
            for hl, u in want:
                if ('<link rel="alternate" hreflang="%s" href="%s">' % (esc(hl), esc(u))) not in ppage:
                    problems.append("%s/%s: hreflang %s missing or wrong"
                                    % (code, rel, hl))
            if '"BreadcrumbList"' not in ppage:
                problems.append("%s/%s: BreadcrumbList JSON-LD missing" % (code, rel))
            if "<loc>%s</loc>" % esc(p_url) not in sitemap:
                problems.append("%s/%s: not in sitemap.xml" % (code, rel))
            if 'id="graph-full"' in ppage or "graph.json" in ppage:
                problems.append("%s/%s: retired full-graph machinery present"
                                % (code, rel))
            # HTML, renderer and slice data must be version-locked to
            # one deploy (see _asset_version); an unversioned URL here
            # means a future stale cache can pair them across deploys.
            for marker in ('graphology.min.js?v=', 'sigma.min.js?v=',
                           'graph.js?v=', 'data.json?v='):
                if marker not in ppage:
                    problems.append("%s/%s: graph asset URL lacks its "
                                    "cache-buster (%s)" % (code, rel, marker))
            if ('<p class="graph-back"><a href="%sgraph/">'
                    % ("../" * (rel.rstrip("/").count("/") + 1))) not in ppage:
                problems.append("%s/%s: back-to-index link wrong" % (code, rel))
            dj = os.path.join(sub, rel, "data.json")
            if not os.path.exists(dj):
                problems.append("%s/%s: data.json was not written" % (code, rel))
                continue
            sdata = json.load(io.open(dj, encoding="utf-8"))
            sl = graph_slices[name]
            if len(sdata["nodes"]) != len(sl["nodes"]) \
                    or len(sdata["edges"]) != len(sl["edges"]) \
                    or len(sdata["pos"]) != len(sl["nodes"]):
                problems.append("%s/%s: data.json does not match its slice "
                                "(%d nodes / %d edges)"
                                % (code, rel, len(sdata["nodes"]),
                                   len(sdata["edges"])))
            types = Counter(n["t"] for n in sdata["nodes"])
            # P0-1 regression: a translated slice's topic nodes must carry
            # the overlay label (lz). graph.node() drops lz when it equals
            # the English label, so only genuinely translated names are
            # asserted here.
            if code != i18n.SOURCE:
                if code not in _ov_by_code:
                    _ov_by_code[code] = i18n.load(code)
                ov_c = _ov_by_code[code]
                en_names = dict((t["id"], t["name"])
                                for t in payload_en["topics"])
                for n in sdata["nodes"]:
                    if n["t"] != "topic":
                        continue
                    tid = n["id"][len("topic:"):]
                    want = ov_c.topic(tid).get("name") or en_names.get(tid)
                    if (want and want != en_names.get(tid)
                            and n.get("lz") != want):
                        problems.append(
                            "%s/%s: topic node %s lacks label '%s' (has %r)"
                            % (code, rel, tid, want, n.get("lz")))
            # A slice ships only nodes with at least one edge inside
            # it; the isolates it dropped ride along on the slice
            # (sl["dropped"]), so completeness is slice + dropped.
            gtype = dict((n["id"], n["t"]) for n in graph["nodes"])
            dropped = Counter(gtype[i] for i in (sl.get("dropped") or [])
                              if i in gtype)
            sdeg = Counter()
            for e in sdata["edges"]:
                sdeg[sdata["nodes"][e[0]]["id"]] += 1
                sdeg[sdata["nodes"][e[1]]["id"]] += 1
            isolates = [n["id"] for n in sdata["nodes"]
                        if sdeg[n["id"]] == 0]
            if name == "datasets":
                # Datasets/benchmarks always ship on the datasets slice,
                # even with no classic paper using them (datasets are
                # never filtered by paper quality).
                isolates = [i for i in isolates
                            if not i.startswith(("dataset:", "benchmark:"))]
            if name.startswith("topic/"):
                # An empty topic's own node ships alone by design.
                isolates = [i for i in isolates
                            if i != "topic:" + name[len("topic/"):]]
            if "dropped" in sl and isolates:
                problems.append("%s/%s: slice ships %d isolated nodes "
                                "(e.g. %s)"
                                % (code, rel, len(isolates), isolates[0]))
            if name == "backbone":
                for tname, want_n in (("team", len(payload_en["teams"])),
                                      ("topic", len(payload_en["topics"])),
                                      ("toolkit", len(payload_en["toolkits"])),
                                      ("guide", len(rp_guides))):
                    if types.get(tname, 0) + dropped.get(tname, 0) != want_n:
                        problems.append("%s/%s: %s nodes %d + %d dropped "
                                        "!= payload %d"
                                        % (code, rel, tname,
                                           types.get(tname, 0),
                                           dropped.get(tname, 0), want_n))
            if name == "datasets":
                for tname, key in (("dataset", "datasets"),
                                   ("benchmark", "benchmarks")):
                    if types.get(tname, 0) + dropped.get(tname, 0) \
                            != len(payload_en[key]):
                        problems.append("%s/%s: %s nodes %d + %d dropped "
                                        "!= payload %d"
                                        % (code, rel, tname,
                                           types.get(tname, 0),
                                           dropped.get(tname, 0),
                                           len(payload_en[key])))
            if name.startswith("topic/"):
                tid = name[len("topic/"):]
                if types.get("topic", 0) != 1 \
                        or ("topic:" + tid) not in set(n["id"] for n in sdata["nodes"]):
                    problems.append("%s/%s: its topic node is missing"
                                    % (code, rel))
                if len(sdata["nodes"]) > graph_slices_mod.CAP:
                    problems.append("%s/%s: %d nodes over the %d cap"
                                    % (code, rel, len(sdata["nodes"]),
                                       graph_slices_mod.CAP))

    # ------------------------------------------------------------- lineages
    # Each curated lineage page must be canonical, carry every hreflang
    # alternate and a BreadcrumbList, appear in sitemap.xml, and be
    # linked from its own language's graph index (no orphans) — the
    # same bar as the other graph pages, minus the slice data: a
    # lineage page ships no data.json; its canvas contract is the
    # inline layout JSON checked below.
    for entry in langs:
        code = entry["code"]
        sub = os.path.join(out, entry.get("path") or "")
        lang_base = i18n.url_for(base, entry)
        gindex = os.path.join(sub, "graph", "index.html")
        index_page = read(gindex) if os.path.exists(gindex) else ""
        for rel in lineage_rels.get(code, []):
            lid = rel[len(GRAPH_PATH + "lineage/"):].rstrip("/")
            pf = os.path.join(sub, rel, "index.html")
            if not os.path.exists(pf):
                problems.append("%s/%s: lineage page was not written"
                                % (code, rel))
                continue
            ppage = read(pf)
            p_url = lang_base + rel
            if ('<link rel="canonical" href="%s">' % esc(p_url)) not in ppage:
                problems.append("%s/%s: canonical missing or wrong"
                                % (code, rel))
            want = [(e["hreflang"], i18n.url_for(base, e) + rel)
                    for e in langs]
            want.append(("x-default",
                         i18n.url_for(base, default) + rel))
            for hl, u in want:
                if ('<link rel="alternate" hreflang="%s" href="%s">'
                        % (esc(hl), esc(u))) not in ppage:
                    problems.append("%s/%s: hreflang %s missing or wrong"
                                    % (code, rel, hl))
            if '"BreadcrumbList"' not in ppage:
                problems.append("%s/%s: BreadcrumbList JSON-LD missing"
                                % (code, rel))
            if "<loc>%s</loc>" % esc(p_url) not in sitemap:
                problems.append("%s/%s: not in sitemap.xml" % (code, rel))
            if ('href="lineage/%s/"' % lid) not in index_page:
                problems.append("%s/graph: index does not link lineage %s"
                                % (code, lid))
            # The tree canvas: the embedded layout JSON is the contract
            # the viewport script and tests/test_seo.js both read, so
            # the markup must agree with it (counts, bounds, no overlap).
            _m = re.search(r'<script type="application/json" class="tree-layout">(.*?)</script>', ppage, re.S)
            if not _m:
                problems.append("%s/%s: tree layout JSON missing" % (code, rel))
            else:
                _lay = json.loads(_m.group(1))
                _boxes = _lay["nodes"]
                _papers = sum(1 for b in _boxes if not b["group"])
                _svgm = re.search(r'<svg class="tree-edges".*?</svg>', ppage, re.S)
                _paths = _svgm.group(0).count("<path") if _svgm else -1
                for _what, _got, _want in (
                        ("tn-node cards", ppage.count('class="tn-node"'), _papers),
                        ("tn-group boxes", ppage.count('class="tn-group"'), len(_boxes) - _papers),
                        ("svg paths", _paths, len(_lay["edges"])),
                        ("edges vs nodes", len(_lay["edges"]), len(_boxes) - 1),
                        ("tn-label chips", ppage.count('class="tn-label"'), len(_lay["edges"])),
                        ("reading entries", ppage.count('class="lr-item"'), _papers)):
                    if _got != _want:
                        problems.append("%s/%s: %s = %d, layout JSON says %d"
                                        % (code, rel, _what, _got, _want))
                for _prob in lineage_tree.check_layout(_lay):
                    problems.append("%s/%s: %s" % (code, rel, _prob))

    if problems:
        print("SITE CHECK FAILED:")
        for x in problems:
            print("  -", x)
        sys.exit(1)

    total = sum(os.path.getsize(os.path.join(dirpath, f))
                for dirpath, _dirs, files in os.walk(out) for f in files)
    # `--out` may point at another drive (H: project, C: scratch). relpath
    # raises ValueError across drives rather than returning a path, so fall
    # back to the absolute one. Same guard as export_site_data.py.
    try:
        out_label = os.path.relpath(out, ROOT)
    except ValueError:
        out_label = out
    print("built %s for %s" % (out_label, base))
    print("  index.html %.0f KB, data.json %.0f KB, whole site %.0f KB"
          % (os.path.getsize(os.path.join(out, "index.html")) / 1024.0,
             os.path.getsize(os.path.join(out, "data.json")) / 1024.0,
             total / 1024.0))
    print("  %d papers (%d peer-reviewed, %d preprints), %d toolkits, %d datasets, "
          "%d benchmarks, %d learning"
          % (c["papers"], c["peer_reviewed"], c["preprints"], c["toolkits"],
             c["datasets"], c["benchmarks"], c["learning"]))
    print("  changelog: %d entries per language, sitemap %d URLs"
          % (len(cl_entries), len(sitemap_urls)))
    if topic_ids:
        print("  %d topic pages per language (%d languages), FAQ entries on About: %s"
              % (len(topic_ids), len(langs),
                 ", ".join("%s %d" % kv for kv in sorted(faq_counts.items()))))
    print("  %d dataset and %d benchmark pages per language, %d entries skipped, %d guides"
          % (sum(1 for pg in rp_pages if pg["table"] == "datasets"),
             sum(1 for pg in rp_pages if pg["table"] == "benchmarks"),
             len(rp_skipped), len(rp_guides)))
    for table, name, why in rp_skipped:
        print("    skipped %s %r: %s" % (table, name, why))
    if cfg.get("_url_from_repo"):
        print("  note: `url` is empty in site.config.yml, so the GitHub Pages "
              "address was used. Set it once the domain is ready.")


if __name__ == "__main__":
    main()
