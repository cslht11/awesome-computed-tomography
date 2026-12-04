# One-off scripts

These are the scripts that are still useful after the list was built. They are
kept for provenance and for the occasional re-run — but they are not part of the
normal maintenance workflow. Day-to-day changes only need `scripts/build.py`.

The first-version builders (`collect.sh`, `verify_core.sh`, `verify.sh`,
`import_existing.py`, `build_supp.py`, `merge_papers.py`, `papers_draft.yaml`
and the other import/verification scripts and their intermediate files) were
removed in the 2026-12 cleanup: the list they built is long since in `data/`,
and the intermediates they produced are no longer needed to trace an entry.

| File | What it does |
| --- | --- |
| `fetch_openalex.py` | OpenAlex enrichment for the knowledge graph. Matches each library paper to an OpenAlex work (DOI, then arXiv DOI, then a title search with a year + similarity check — never a forced match) and writes `authors.yaml` (OpenAlex work id + ordered authors), `citations.yaml` (in-library citation pairs) and `stats.md` (coverage report) in this folder. Results are cached in `cache/` so a re-run resumes instead of re-querying. Usage: `python3 fetch_openalex.py` (reads the public shards from `raw.githubusercontent.com`). |
| `harvest_recent.py` | Harvests recent CT-reconstruction papers from the arXiv API, windowed by submission date. Read-only for `data/`; writes `recent_candidates.json` for the weekly sweep to triage. Usage: `python scripts/oneoff/harvest_recent.py [--from 20250101] [--to 20261231]`. |
| `audit_doi_hosts.py` | One-off audit: where does every `paper` DOI actually land? The link checker only reports a status code, and a 200 is not enough — a DOI can resolve to a paywalled per-paper store while the paper is open access elsewhere. Writes `doi-hosts.txt` (final host behind every DOI, plus a histogram). |
| `set_repo_metadata.py` | Sets and verifies the repository description and the 20 topics; the topic set is chosen by where we can actually be *seen*, not by keyword count. |
| `link-report.txt` | Output of `scripts/check_links.py` over the whole dataset (a report, not a script). |

## Outputs in this folder

- `authors.yaml`, `citations.yaml`, `stats.md` — produced by `fetch_openalex.py`
  (see above); `cache/` holds the raw OpenAlex responses and the matches ledger.
- `link-report.txt` — the link-check report (see above).
