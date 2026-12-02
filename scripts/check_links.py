# -*- coding: utf-8 -*-
"""Verify every URL in data/*.yaml.

- arXiv abs URLs are checked against the arXiv API *and* their title is compared
  with the entry title (catches wrong-ID / right-ID-wrong-paper mistakes).
- All other URLs get an HTTP request with a browser user-agent.
  403 / 405 / 429 are reported as BLOCKED (reachable, but refuses bots) rather
  than DEAD, because publisher sites routinely do this. Hosts verified by
  hand to do this are listed under KNOWN BOT-BLOCKING instead (see
  KNOWN_BOT_403 below), so the weekly report stops asking for a re-check.

Usage:  python scripts/check_links.py [--strict]

--strict exits 1 when anything is a PROBLEM (BLOCKED and WARN never fail);
the weekly link-check workflow uses it to decide whether to open an issue.
"""
import io
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# Papers live in data/papers/*.yaml shards now; build.load() merges them,
# so this checker keeps seeing every paper without caring about the layout.
from build import load as build_load  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
FILES = ["papers.yaml", "toolkits.yaml", "datasets.yaml", "benchmarks.yaml", "learning.yaml",
         "teams.yaml"]
URL_FIELDS = ("url", "repo", "homepage", "paper", "code", "project", "data")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
# Certificate verification is off on purpose. This checker only ever fetches
# public URLs listed in data/*.yaml, sends no credentials and stores no
# response body — only the status code — so there is nothing for a
# man-in-the-middle to steal, while verification would produce false "dead
# link" reports for hosts whose certificates are simply mismatched or expired
# (medicaldecathlon.com is a known case: its certificate does not cover the
# hostname). Liveness is what this script measures, not trust.
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def similar(a, b):
    wa, wb = set(norm(a).split()), set(norm(b).split())
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / max(len(wa), len(wb))


# Hosts that drop automated clients at the connection (TLS EOF / reset)
# while serving browsers, checked by hand. A transport error from one of
# them is reported as BLOCKED, not PROBLEM; an HTTP error (404 ...) still
# counts. Add a host only with the evidence beside it.
KNOWN_BOT_BLOCKING = {
    # 2026-10-30: archive.org captured it normally in Oct 2026 and the
    # Slicer repository is active; only scripted TLS handshakes fail.
    "www.slicer.org": "drops scripted TLS handshakes",
    # Unreachable from outside its region since 2026-10-11 (see the note in
    # data/datasets.yaml); the entry also links a Kaggle mirror.
    "mosmed.ai": "unreachable from outside its region; entry has a mirror",
}

# URL prefixes that answer 403 to automated clients while serving browsers,
# verified by hand on 2026-11-30 with the same browser user-agent this
# script sends. A 403/405/429 from one of them is listed under KNOWN
# BOT-BLOCKING, not BLOCKED (spot-check by hand), so the weekly report
# stops asking a human to re-verify them every week. Any other status
# (404, 500, ...) still counts. Add a prefix only with the evidence
# beside it.
KNOWN_BOT_403 = {
    # All four sampled DOIs redirect to epubs.siam.org and return 403
    # there; the DOIs themselves resolve (302 from doi.org).
    "https://doi.org/10.1137/": "SIAM (epubs.siam.org) 403s automated clients",
    # 403 with this script's browser UA, 200 with a default curl UA:
    # the block is UA-based, not a dead link.
    "https://gvirtualxray.sourceforge.io/": "SourceForge 403s browser-UA requests",
    # 403 with this script's browser UA; the lab site is live.
    "https://istar.jhu.edu/": "JHU I-STAR 403s automated clients",
    # 403 with this script's browser UA; the profile page is live.
    "https://medschool.umich.edu/profile/1686/jeffrey-fessler":
        "Michigan Medicine 403s automated clients",
    # 403 with this script's browser UA; the center page is live.
    "https://www.mayo.edu/research/centers-programs/ct-clinical-innovation-center/overview":
        "Mayo Clinic 403s automated clients",
}

# arXiv's API guidelines ask for at least 3 seconds between requests. Going
# faster gets a *silently empty* feed rather than an error, which this script
# used to read as "id not found" — that produced 70+ phantom dead links in
# scripts/oneoff/link-report.txt. The delay below is deliberately above the
# documented floor, and arxiv_title() now distinguishes the two cases so a
# throttle can never be reported as a missing paper.
ARXIV_DELAY = 3.1


def arxiv_title(aid):
    """Title for an arXiv id, or None when the id genuinely has none.

    Returns a ``(title, unreachable)`` pair: on a throttle or transport error
    ``unreachable`` is True and the caller must NOT treat the entry as broken.
    A well-formed feed with no entry for the id is a real miss (True is False).
    """
    url = "https://export.arxiv.org/api/query?id_list=%s" % aid
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
            xml = r.read().decode("utf-8", "replace")
    except Exception:
        return None, True
    if "<entry>" not in xml:
        # The feed came back without an entry. That is either a genuinely
        # absent id or an empty throttle response; the two are indistinguishable
        # by body alone, so confirm with one slower retry before calling it gone.
        time.sleep(ARXIV_DELAY)
        try:
            with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
                xml = r.read().decode("utf-8", "replace")
        except Exception:
            return None, True
        if "<entry>" not in xml:
            return None, False
    ts = re.findall(r"<title>([^<]*)</title>", xml)
    if len(ts) < 2:
        return None, False
    return re.sub(r"\s+", " ", ts[1]).strip(), False


def http_status(url, tries=3):
    last = None
    for k in range(tries):
        req = urllib.request.Request(url, headers={"User-Agent": UA}, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=40, context=CTX) as r:
                return r.status
        except urllib.error.HTTPError as e:
            # 5xx is usually a transient publisher wobble (a 502 from a DOI
            # resolver, a 500 from a journal host), not a dead link — retry
            # it like a transport error instead of reporting it once.
            if e.code >= 500 and k < tries - 1:
                time.sleep(3 + 3 * k)
                continue
            return e.code
        except Exception as e:
            last = type(e).__name__
            time.sleep(1.5 + 1.5 * k)
    return "ERR:%s" % last


def main():
    rows = []
    for fn in FILES:
        items = build_load(fn) or []
        # Papers live in shards, so a merged-list index no longer locates
        # anything; report the entry id instead (every entry has one).
        label = fn[:-5] if fn.endswith(".yaml") else fn
        for e in items:
            if not isinstance(e, dict):
                continue
            eid = e.get("id") or "?"
            title = e.get("title") or e.get("name") or eid
            for k in URL_FIELDS:
                v = e.get(k)
                if not v or not str(v).startswith("http"):
                    continue
                rows.append((label, eid, title, k, str(v)))

    out = []
    out.append("checking %d URLs ..." % len(rows))
    print(out[-1] + "\n")
    bad, blocked, known, ok, warn = [], [], [], 0, []
    for fn, i, title, k, url in rows:
        m = re.match(r"https?://arxiv\.org/abs/(.+)$", url)
        if m:
            aid = m.group(1)
            try:
                got, unreachable = arxiv_title(aid)
            except Exception as e:
                got, unreachable = None, True
                warn.append((fn, i, title, url, "arxiv api %s" % type(e).__name__))
            if unreachable:
                # Throttled or unreachable: say so instead of inventing a dead
                # link, and keep it out of the PROBLEM list entirely.
                warn.append((fn, i, title, url, "arxiv api unreachable (not a dead link)"))
            elif got is None:
                bad.append((fn, i, title, url, "arxiv id not found"))
            else:
                s = similar(title, got)
                # A toolkit or dataset is keyed by its short name ("CTrex"),
                # which the paper's title contains but does not resemble.
                if s < 0.5 and not (norm(title) and norm(title) in norm(got)):
                    bad.append((fn, i, title, url, "title mismatch (%.2f): %s" % (s, got[:60])))
                else:
                    ok += 1
            time.sleep(ARXIV_DELAY)
            continue

        st = http_status(url)
        if st in (200, 202, 301, 302, 307, 308):
            # 202 is what IEEE's DOI resolver returns to non-browser clients;
            # the DOI itself is valid (verified separately against Crossref).
            ok += 1
        elif st in (403, 405, 429):
            note = next((v for k, v in KNOWN_BOT_403.items()
                         if url.startswith(k)), None)
            if note:
                known.append((fn, i, title, url, "%s (%s)" % (st, note)))
            else:
                blocked.append((fn, i, title, url, st))
        elif str(st).startswith("ERR") and urllib.parse.urlsplit(url).hostname in KNOWN_BOT_BLOCKING:
            blocked.append((fn, i, title, url, "%s (%s)" % (
                st, KNOWN_BOT_BLOCKING[urllib.parse.urlsplit(url).hostname])))
        else:
            bad.append((fn, i, title, url, st))
        time.sleep(0.4)

    out.append("=" * 78)
    out.append("OK      : %d" % ok)
    out.append("BLOCKED : %d  (reachable, refuses bots)" % len(blocked))
    out.append("PROBLEM : %d" % len(bad))
    if bad:
        out.append("\n--- PROBLEM ---")
        for fn, i, title, url, why in bad:
            out.append("  %s[%s] %s" % (fn, i, str(title)[:44]))
            out.append("      %s\n      -> %s" % (url, why))
    if blocked:
        out.append("\n--- BLOCKED (spot-check by hand) ---")
        for fn, i, title, url, st in blocked:
            out.append("  %-16s %-5s %s" % (fn, st, url))
    if known:
        out.append("\n--- KNOWN BOT-BLOCKING (verified by hand, no action) ---")
        for fn, i, title, url, st in known:
            out.append("  %-16s %-5s %s" % (fn, st, url))
    if warn:
        out.append("\n--- WARN ---")
        for w in warn:
            out.append("   %s" % (w,))

    text = "\n".join(out)
    print(text)
    with io.open(os.path.join(ROOT, "scripts", "oneoff", "link-report.txt"),
                 "w", encoding="utf-8", newline="\n") as f:
        f.write(text + "\n")
    print("\n报告已写入 scripts/oneoff/link-report.txt")
    if bad and "--strict" in sys.argv:
        sys.exit(1)


if __name__ == "__main__":
    main()
