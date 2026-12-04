# Maintaining this list

Maintainer notes. This list is curated and maintained by cslht11 alone; it does
not take outside pull requests. Suggestions come in as issues or by email
(heitieya@163.com), and cslht11 verifies and adds them.

## Repository map

```
awesome-computed-tomography/
├── data/                        the only hand-edited content
│   ├── papers/papers-NN.yaml    papers, sharded (new entries go on the LAST shard)
│   ├── summaries/summaries-NN.yaml        hover blurbs, English, keyed by paper id
│   ├── summaries.zh/summaries.zh-NN.yaml  the same blurbs in Chinese
│   ├── toolkits.yaml            toolkits and libraries
│   ├── datasets.yaml            datasets
│   ├── benchmarks.yaml          benchmarks and challenges
│   ├── learning.yaml            books, courses, tutorials
│   ├── teams.yaml               research groups (Teams tab)
│   ├── topics.yaml              topic hub pages: intros and "Start here" picks
│   ├── guides.yaml              /guides/ pages
│   ├── resources.yaml           which datasets/benchmarks get a page of their own
│   ├── lineages.yaml            curated lineage trees (/graph/lineage/)
│   ├── graph/                   knowledge-graph data
│   │   ├── authors.yaml         OpenAlex authorship per paper (fetch_openalex.py)
│   │   ├── citations.yaml       in-library citation pairs (fetch_openalex.py)
│   │   ├── author_overrides.yaml  one person = one node; team PIs pinned by OpenAlex id
│   │   └── paper_datasets.yaml  hand-verified paper -> dataset usage
│   ├── meta.yaml                topic taxonomy, language registry, last_updated
│   └── i18n/
│       ├── en.yaml              every user-visible string, English (source of truth)
│       └── zh.yaml              Chinese overlay; a missing key falls back to English
├── scripts/                     the build pipeline, all of it
│   ├── build.py                 data/*.yaml -> both READMEs, and the validator
│   ├── build_site.py            templates + payload + origin -> site/<lang>/
│   ├── export_site_data.py      the JSON payload on its own (build_site uses it too)
│   ├── changelog.py             CHANGELOG.md (+ its translation) -> /changelog/
│   ├── i18n.py                  overlay lookup and the orphan-key checker
│   ├── resource_pages.py        dataset / benchmark pages and the guides
│   ├── graph.py, graph_layout.py, graph_slices.py, lineage_tree.py   the /graph/ pages
│   ├── brand_assets.py          favicon, touch icon and share image, generated
│   ├── check_last_updated.py    CI guard: last_updated must cover the newest data commit
│   ├── check_links.py           link-health sweep (weekly in CI); writes into scripts/oneoff/
│   ├── changed_urls.py          deploy: which pages changed, for IndexNow
│   ├── check_years.py           Crossref read-back of every paper's year and title (weekly in CI)
│   ├── install-hooks.sh         copies hooks/ into .git/hooks/ (see below)
│   └── oneoff/                  the harvest history — how each entry was found
├── hooks/                       authorship guards — MUST be installed after a clone
│   ├── pre-commit              rejects any commit whose user.email is not cslht11's
│   └── pre-push                rejects pushing any commit not authored by cslht11 (two addresses accepted)
├── web/                         the site's source; no framework, no bundler
│   ├── index.html               the one page: tabs, filters, the top-bar search
│   ├── page.html, pages/        About / Contact / Privacy
│   ├── styles.css               all styling; light and dark from one token set
│   ├── search.js                the search core: tokenise, index, rank, highlight
│   ├── app.js                   filtering and rendering; uses search.js
│   ├── chrome.js                the phone drawer on the standalone pages
│   ├── graph.js, lineage.js     the graph pages and the lineage canvas
│   └── vendor/                  sigma.js + graphology (MIT) and their licences, see vendor/README.md
├── tests/                       search, structured-data and jsdom page tests (all run in CI)
├── assets/logo.svg              the mark
├── site.config.yml              title, origin, licence — the site's single config
├── requirements.txt             PyYAML, and nothing else
├── README.md, README.zh-CN.md   GENERATED — never edit by hand
├── CHANGELOG.md                 what changed, dated; no version numbers
├── CHANGELOG.zh-CN.md           its Chinese translation, for /zh/changelog/
├── MAINTENANCE.md, SITE.md      this file, and how the site is put together
├── LICENSE (MIT)                code
└── LICENSE-content (CC)         the records and the prose
```

To change something, edit the left column and rerun the right one:

| Change | Edit | Then run |
| --- | --- | --- |
| a paper | the last shard in `data/papers/` — see the checklist below | `python scripts/build.py` |
| a toolkit, dataset, benchmark, learning resource or team | the matching `data/*.yaml` | `python scripts/build.py` |
| a user-visible string, in either language | `data/i18n/<lang>.yaml` | `python scripts/build.py` |
| a topic's name, description or order | `data/meta.yaml` and the overlays | `python scripts/build.py` |
| anything about the website | `web/` | `python scripts/build_site.py` |
| the site's title, origin or licence | `site.config.yml` | `python scripts/build_site.py` |
| how the build behaves | `scripts/` | run it; if it is the search, run `tests/` too |

**After cloning, run `sh scripts/install-hooks.sh` once.** Git deliberately never
enables a repository's own `hooks/` directory, so the authorship guards are inert
until they are copied into `.git/hooks/`.

**Generated, never hand-edited:** `README.md`, `README.zh-CN.md` and `site/`.
Editing them by hand produces a change the next build erases, and CI fails the
push that contains it.

## The list is data-driven

`README.md` is a **build artefact**, not a source file. It is generated from `data/*.yaml`
by `scripts/build.py`. Editing it by hand produces a change that the next build erases,
and CI fails the push that contains it.

Every change is therefore the same four steps:

```bash
git pull
# edit data/*.yaml
python scripts/build.py          # regenerate README.md and README.zh-CN.md
python scripts/build.py --check  # validate (this is also CI's first step)
```

then commit the data change **and** every regenerated README together. Running
`build.py` with no arguments renders **all** languages at once, so one command
writes both `README.md` and `README.zh-CN.md`; committing only the English one
leaves the Chinese file stale, and CI now fails on that.

CI (`.github/workflows/validate.yml`), in order:

1. **Sole authorship** — every pushed commit is attributed to cslht11 (see below)
2. `python scripts/build.py --check`
3. `python scripts/check_last_updated.py` — `data/meta.yaml` `last_updated` must not be
   older than the newest commit that touched `data/` (the commit's own date or its
   Asia/Shanghai date, whichever is earlier)
4. rebuild and fail if **any** generated README (`README.md`, `README.zh-CN.md`) is not
   byte-identical to the committed copy — the loop covers every language, so a stale
   translation fails the push just like a stale English file
5. `python scripts/build_site.py` — build the website too, so a change that breaks it
   fails here rather than at deploy time
6. `tests/test_search.js`, `tests/test_seo.js` and `tests/test_site_dom.js` (jsdom)

**The deploy waits for all of this.** `deploy.yml` runs on `workflow_run` after
`validate` succeeds on a push to `main`, and builds the commit validate checked. A red
`validate` means the website is not updated (see SITE.md, *Deploying*).

So if `--check` and `check_last_updated.py` pass locally, `git status` is clean after a
rebuild, `build_site.py` exits 0 and the three test suites pass, CI will pass.

## What `build.py` validates

- required fields per entry: `id`, `title`, `year`, `topics`
- at least one link (`paper` / `code` / `project`)
- no duplicate `id`
- no `topics` value that is missing from `data/meta.yaml`
- **no duplicate work**: the same arXiv id, DOI, or normalised title appearing twice

That last check is the one worth understanding. Duplicate detection compares a
*canonical identity*, never the `id` field. Entry ids here are short abbreviations
(`lpd`, `dip`, `super`) while newly harvested entries get title-derived slugs, so the
two id schemes never collide — which is exactly how 88 duplicates once accumulated
without anything complaining. If you add an entry, check the arXiv id and DOI against
the rest of the file first.

## The topic taxonomy

The README's Papers section is a topic index: one cell per topic, linking to
the site with that topic already selected. The site's sections are the
`topics` list in `data/meta.yaml`, **in the order they appear there** — not
alphabetically, and not by entry count. To move a section, move it in
`meta.yaml`. To add a topic, add it to `meta.yaml` and drop a broader one if
the taxonomy is getting long.

A paper may carry several topics and will then appear in several sections. That is
intended: the sections are lenses on the literature, not a partition of it.

## Verify venues by DOI, not by search

When you fill in a `venue`, confirm it against the DOI in Crossref and read back the
title that DOI actually has. Crossref's loose bibliographic search returns
plausible-looking hits for the wrong paper — it once "matched" a limited-view
reconstruction entry to a completely different 2021 TMI paper — and at low similarity
the response is not trustworthy. Only accept a hit whose title matches; then fill in
the venue and the year from that record.

`year` means the year **at the venue**. When a work appeared on arXiv first, the value
belongs to the publication, not the posting. For an entry with no venue, `year` is the
first public posting and the site prints `_preprint <year>_`.

At the venue means, precisely:

- **journal article:** the year of the issue it appears in (Crossref `published-print`),
  as a bibliography would cite it. While it has no issue yet (online-first, IEEE early
  access), the year it went online; update it when the issue is assigned. Example: a
  TPAMI paper in early access in 2020 and in the 2023 volume is 2023.
- **conference paper, chapter, monograph:** the conference or publication year
  (Crossref `issued`), even when the printed proceedings appear the next year.

`scripts/check_years.py` reads every DOI back from Crossref and applies this rule (and a
title match); it runs weekly in CI. Its `EXEMPT` table holds the few deliberate
exceptions, each with its reason.

`arXiv` and `TechRxiv` are not venues. If an entry has no venue, leave the field out —
do not fill it with the preprint server.

## Keeping the frontier current

Roughly half the value of a list like this is recency. The practical pattern is to sweep
arXiv for the topics in scope every few months, then verify each candidate before adding
it. The harvesting scripts and their reports are kept under `scripts/oneoff/`;
`scripts/oneoff/README.md` records what each one does, in what order to run them, and
what went wrong when they were first written.

Two things to be careful about when harvesting:

- **Match on canonical identity, not on titles or ids.** See the duplicate note above.
- **Rate-limit politely.** The arXiv API asks for at least three seconds between
  requests. Exceeding it returns an empty response rather than an error, which a naive
  script reads as "not found" — a false negative that looks like a missing paper.

## The website

`web/` + `site.config.yml` + `scripts/build_site.py` render the same corpus as a
searchable single page:

```bash
python scripts/build_site.py       # data/*.yaml -> site/  (git-ignored, regenerated)
python -m http.server 8899 -d site # then open http://127.0.0.1:8899/
```

It reads `data/*.yaml` and calls `build.py`'s own `validate()`, so the site and the
README cannot disagree and there is no second validator to keep in sync. It adds no
dependencies — `requirements.txt` is still just PyYAML.

The origin lives in exactly **one** place: `url:` in `site.config.yml`. Every absolute
address is derived from it (canonical, `og:url`, JSON-LD, `sitemap.xml`, the `Sitemap:`
line in `robots.txt`), and the build refuses to emit output that would be reachable at
two origins. Leaving it empty falls back to the GitHub Pages address, which is the right
behaviour before a domain exists.

Website process — the file map, the deploy workflow and its trigger, switching the domain,
the two constraints that look arbitrary and are not, and its own failure modes — lives in
[SITE.md](SITE.md). The site is live at <https://computedtomography.org/> and republishes
on every push to `main`; `site/` is rebuilt by CI and never committed.

## Licensing

Two licences, split along the code/content line:

| Path | Licence | File |
| --- | --- | --- |
| `scripts/`, `web/`, `.github/`, `assets/`, `site.config.yml` | MIT | `LICENSE` |
| `data/*.yaml`, `data/i18n/*.yaml`, the READMEs, these docs, the rendered site | CC BY-NC-SA 4.0 | `LICENSE-content` |

`web/*.js` and `web/*.css` are copied into `site/` verbatim, so those generated
copies stay MIT — they are code. Everything else under `site/` is generated from
`data/` and is content. `LICENSE-content` lists both halves explicitly; if a path
is added, add it there too.

### Why the content is CC — and the code is not

The awesome standard is explicit that a code licence is the wrong instrument for
list content ("We strongly recommend the CC0 license … Code licenses like MIT,
BSD, Apache, GPL, etc, are not acceptable"), so the content is CC.

The reverse matters just as much, and it is the mistake worth naming: **Creative
Commons advises against using its licences for software**, and a repository that
puts one licence over code *and* content inherits three concrete problems.

- CC licences say nothing about **patents**, and nothing about **source versus
  object form** — the two things a software licence exists to settle.
- **NonCommercial is not an open-source licence.** Neither the OSI nor the Debian
  Free Software Guidelines accept an NC restriction, so CC BY-NC-SA code is
  source-available, not open source, however the repository describes itself.
- **ShareAlike is viral over code.** Copying any part of it forces an entire
  downstream project onto the same licence, which rules out reuse inside an MIT
  or Apache project — the normal way infrastructure code travels.

So this repository keeps MIT for the code and CC for the records and prose. If you
want to reuse the build pipeline, take `scripts/` and `web/` under MIT and leave
the records behind.

### What NC means here, plainly

NC is a real restriction rather than a formality: the records cannot be merged into
a permissively licensed collection, and the content would not count as "open" under
the Open Knowledge Definition. That is the maintainers' deliberate choice (since
2026-10-10), made to keep commercial re-publication of the list under control, and
it is written down here so the trade-off is not rediscovered later.

Five places state the licence and must stay in agreement: the `## License` section of
**both** `README.md` and `README.zh-CN.md` (both generated by `build.py`), the
`LICENSE` / `LICENSE-content` files themselves, and — for the site — the footer, the
JSON-LD `license` field and the `<link rel="license">` in the `<head>`, all driven from
`code_license` / `content_license` in `site.config.yml`. Changing a licence means
changing those, not just the file.

A licence change is not retroactive: what shipped under the old licence stays under it.
The `License` **columns** in the toolkit and dataset tables are a different thing —
they describe the linked projects.

## Citing a snapshot

This list is deliberately **not versioned** — no tags, no releases. It is refined
continuously (entries added, venues corrected, links repaired) and has no point at which
it is "finished", so a version number would be a promise with nothing behind it. In
place of a release page, `CHANGELOG.md` records what changed when, by date.

A reader who needs a fixed point to cite should use a commit hash, or `main` as of a
date. If a tag is ever reintroduced, this is the wrong decision to make quietly — it
imposes a compatibility contract on the `id` fields that nothing currently promises.

**Do not tag or release, for a second reason too** (learned the hard way,
2026-10-11): a tag is a *ref* to a commit, and a tag that outlives a history rewrite
keeps the rewritten-away commits reachable. GitHub counts contributors over every
reachable commit, so a stale tag made a deleted author reappear in Insights long
after the branch itself was clean. Tags are not free bookkeeping here; they are
anchors into history.

## Sole authorship: one author, no bots, no pull requests

This repository is authored by **cslht11 and nobody else**. That is a property of the
commit graph, not just of the prose, and it is easy to break without noticing — GitHub
never warns you, and the damage cannot be undone:

- **Squash-merging or merge-committing a pull request attributes the commit to the
  pull request's author.** Merge Dependabot's pull request and `main` gains a commit
  authored by `dependabot[bot]`, which then appears in Insights → Contributors as a
  second author. This happened once; it took a history rewrite to undo.
- **`refs/pull/N/head` cannot be deleted.** `DELETE /repos/{o}/{r}/git/refs/pull/1/head`
  answers `refs/pull/* is read-only` (HTTP 422). Closing or never merging the pull
  request does not help — the ref, and the author behind it, stay.

So the rule is: **do not let a pull request come into existence on this repository.**

| Do | Don't |
| --- | --- |
| Commit directly to `main` as cslht11 | Enable Dependabot version updates (`.github/dependabot.yml` is deliberately absent) |
| Apply a dependency bump by hand, as a cslht11 commit, then close the bot's PR unmerged | Merge a bot's pull request "just this once" |
| Keep Dependabot **security alerts** on — they are a separate setting, need no config file, and create no commits | Assume closing an unmerged pull request keeps the graph clean |

Four guards are in place. The first two ship in `hooks/` and are installed by
`sh scripts/install-hooks.sh` — Git never enables a repository's own `hooks/`
directory on its own, so **a fresh clone starts with no protection at all until
that is run**:

1. **`hooks/pre-commit`** refuses any commit whose `user.email` is not
   `cslht11@users.noreply.github.com`. This catches the account-mix-up case:
   the wrong identity was used for a batch of commits once, and only cslht11
   may sign here.
2. **`hooks/pre-push`** walks every commit about to be pushed and refuses if any
   author is not `cslht11` under either of the two accepted addresses (see the
   table below). This is the one that actually matters — squash-merging
   signs with *the pull request author's* identity, which has nothing to do with
   local `git config`, so `pre-commit` cannot see it coming. It is what would have
   stopped `dependabot[bot]` at the door.
3. **The `Sole authorship` step in `validate.yml`** applies the same rule
   **server-side**, so it holds for a checkout that never ran the installer —
   which is exactly how a batch of commits signed with the wrong identity
   reached `main` on 2026-10-15. A local hook is a convenience; this one cannot
   be skipped, and it leaves a record in the run.
4. **Verify after pushing**, because nothing above sees what GitHub computed:
   ```
   curl -s https://github.com/cslht11/awesome-computed-tomography/graphs/contributors-data \
     | grep -o '"login":"[^"]*"'
   ```
   It must print `"login":"cslht11"` and nothing else. A `202` response means
   GitHub is still recalculating — wait a minute and retry. This is the same
   endpoint the Insights page reads, so it is the page's own answer, not a proxy
   for it. (`gh api repos/.../graphs/contributors-data` will 404: the endpoint has
   no `/repos/` prefix and is not part of the REST API.)

### Which addresses count as cslht11

The rule is "authored by cslht11", not "one exact string". **Two** addresses are
accepted, because commits reach `main` by two different routes:

| Address | How it gets there |
| --- | --- |
| `cslht11@users.noreply.github.com` | A commit made from a local checkout — the identity `hooks/pre-commit` pins. |
| `heitieya@163.com` | A commit made through the **GitHub Contents API** (a connector push). GitHub signs those with the account's *primary* email, and that endpoint takes **no author parameter at all** — the address is not the caller's to choose. |

Rejecting the second would protect nothing: it would fail every
connector-authored push while still accepting locally-made ones, which is the
opposite of the intent. What must never appear is a commit attributed to a
*different* account — that is the failure all four guards exist for.

If the account's primary email ever changes, add the new address to the list in
`.github/workflows/validate.yml` (and to this table) — otherwise connector
pushes will start failing.

One thing worth knowing, because it is counter-intuitive and it changes what is
worth doing about it: **the contributor graph counts commits on the default branch
and anything a tag can still reach — it does not read `refs/pull/*`.** After the
`dependabot[bot]` commit was rewritten, `refs/pull/1/head` still pointed at the bot's
commit and still could not be deleted, and the graph was clean anyway. So a leftover
pull request ref is untidy but harmless; recreating the repository to get rid of one
is not worth the custom-domain certificate reissue.

## Failure modes seen so far

Worth knowing, because each of these was silent:

| Symptom | Cause |
| --- | --- |
| Counts higher than reality, no errors | Duplicates added under a different `id` scheme. Detection compared `id`, not identity. |
| A venue printed with a stray year, e.g. `(AAAI 2026, 2026)` | The year was left inside the venue string, and the renderer prints venue and year separately. |
| An entry whose year and venue belong to an unrelated paper | Both were inherited from a paper that shared its short id. |
| `(2017)` on a paper posted in 2020 | The `YYMM` of an arXiv id (`2008.02839`) read as a year. |
| A plausible venue that is entirely the wrong paper | Crossref bibliographic search at low similarity. Verify by DOI. |
| A venue-less entry indistinguishable from a published one | Both printed as a bare year. Now `_preprint year_`, against `_venue year_` for the rest. |

## Adding entries

### What we accept

| Category | File | Bar |
| --- | --- | --- |
| Papers | `data/papers/papers-NN.yaml` | Peer-reviewed, arXiv preprint, or a well-documented technical report on CT reconstruction. |
| Toolkits & libraries | `data/toolkits.yaml` | Publicly available, actively usable code (reconstruction, simulation, geometry, denoising). |
| Datasets | `data/datasets.yaml` | Publicly downloadable CT datasets with a stable landing page. |
| Benchmarks & challenges | `data/benchmarks.yaml` | Community benchmarks and challenge campaigns with published results. |
| Learning resources | `data/learning.yaml` | Books, courses, tutorials, teaching tools and related curated lists. |

We are deliberately **topic-first**: a paper is filed under every topic it
belongs to (a sparse-view diffusion paper goes under both `sparse-view` and
`diffusion`). Use the topic ids defined in `data/meta.yaml`.

**Scope.** The list is about *reconstruction*: turning tomographic measurements
into images, and the corrections that belong to that step (artifacts, scatter,
geometry, dose). Tomography outside X-ray CT (cryo-ET, ultrasound CT, emission or
schlieren tomography) is in scope when the contribution is the reconstruction;
file it under its problem topics plus `other`.

Some work outside that scope is still worth listing for context: CT foundation,
analysis and generation models, all-in-one restoration models trained across
imaging modalities, methods from another modality (e.g. MRI unrolling), and
general-purpose networks that reconstruction papers build on (CycleGAN,
Noise2Noise). Tag it `related`, not `other`. It may keep the problem topics it
genuinely addresses (an all-in-one model evaluated on low-dose CT keeps
`low-dose`), but `related` has no hub page and sits last in every list, so a
reader can tell context from core. When unsure, ask whether the paper's own
contribution changes how an image is formed from projections; if not, it is
`related`.

**Classical vs. learned.** `classical` means analytical and iterative methods
with hand-crafted models: FBP/FDK, ART/SART/SIRT, statistical and
penalised-likelihood reconstruction, sparsity, dictionaries, TV and its
relatives, PnP/RED as frameworks. A method that trains a network or a learned
prior (unrolled networks, learned filters or regularisers, diffusion priors
inside an iterative loop) is not `classical`: use `unrolling`, `diffusion`,
`self-supervised` or the matching method topic. Surveys that span both may carry
both.

### Entry schemas

#### `data/papers/papers-NN.yaml`

```yaml
- id: fbpconvnet                 # required, unique, lowercase slug
  abbr: FBPConvNet               # optional short name used in the list
  title: Deep Convolutional Neural Network for Inverse Problems in Imaging
  authors: Kyong Hwan Jin, Michael T. McCann, Emmanuel Froustey, Michael Unser  # optional
  year: 2017                     # required, 4-digit
  venue: IEEE TIP                # optional; journal or conference
  topics: [low-dose, unrolling]  # required, >=1 id from data/meta.yaml
  paper: https://arxiv.org/abs/1611.03679   # at least one link is required
  code: https://github.com/...              # optional
  project: https://...                      # optional
  data: https://...                         # optional
  note: optional one-liner                  # optional
```

**How `venue` and `year` are rendered.** A paper with a `venue` prints as
`_venue year_` in italics, and the year is the year **at that venue** — for a work that
first appeared on arXiv and was later published, put the publication year, not
the posting year. A paper with **no** `venue` prints as `_preprint year_`, where
the year is the first public posting. The distinction is deliberate: it lets a
reader tell a peer-reviewed entry from an unrefereed preprint at a glance, and
the list reports the split in its coverage line. If you know the venue of a
`preprint` entry, adding it is the single most useful contribution you can
make — verify it against the DOI in Crossref first, because a title search at low
similarity will happily return a different paper.

#### `data/toolkits.yaml`

```yaml
- name: TIGRE
  repo: CERN/TIGRE          # or use `url:` for a non-GitHub project
  homepage: https://...     # optional
  language: MATLAB / Python
  license: BSD-3-Clause
  stars: 812                # refreshed manually; approximate is fine
  tags: [CBCT, GPU, iterative]
  note: GPU-accelerated iterative reconstruction toolbox.
```

#### `data/datasets.yaml`

```yaml
- name: LoDoPaB-CT
  url: https://...          # stable landing page, not a direct download
  modality: CT
  tasks: [low-dose]
  license: CC-BY-4.0
  note: "**Projection + image.** 40k+ slice pairs from the LIDC/IDRI collection."
```

Start the `note` with one of two markers when raw projections are available:

| Marker | Meaning |
| --- | --- |
| `**Projection + image.**` | Raw projections **and** a reference volume are released. |
| `**Projection only.**` | Raw projections with no reference volume. |

No marker means the release is image-domain only — still useful, but it cannot
be used to test a forward model. The site renders this convention as a legend,
so keep the wording exactly as above.

#### `data/benchmarks.yaml`

```yaml
- name: AAPM Low Dose CT Grand Challenge
  year: 2016
  url: https://...
  tasks: [low-dose]
  note: 25 patients, quarter-dose reference data.
```

#### `data/learning.yaml`

```yaml
- name: Computed Tomography: Principles, Design, Artifacts and Recent Advances
  type: book                # book | course | tutorial | tool | list
  url: https://...
  note: Jiang Hsieh. The standard practitioner reference.
```

Survey papers are **not** listed here — file them under `data/papers/` with
the `survey` topic, so they appear in the Papers section instead of being
duplicated.

### Checklist: adding one paper

One entry is never one edit. The paper entry is the only source of truth, but
several other files are derived from it or have to be kept beside it, and most
of them are silent when you skip them — the build still succeeds, the site still
serves, and the gap only shows up as a stale number, an English blurb on the
Chinese site, or a paper missing from the graph.

**Edit by hand (one commit):**

| # | Do | Why | What happens if you skip it |
| --- | --- | --- | --- |
| 1 | Add the entry to the **last** shard in `data/papers/` (`papers-NN.yaml`); start a new shard when it nears ~130 KB | The only source of truth; shards exist because of a per-file push limit | — |
| 2 | **Resolve the identifiers first** — Crossref by exact title (accept at ≥ 0.90 similarity), arXiv only as a fallback. When you upgrade an arXiv link to a DOI, **read title and year back from that DOI** | A PDF-to-markdown conversion keeps the arXiv ids of the *bibliography*. Upgrading a link without a read-back left three entries with the preprint's title or year (fixed 2026-10-29) | A plausible-looking link to a different paper, or the wrong year/title |
| 3 | Add the hover blurb to the last shard of **both** `data/summaries/` and `data/summaries.zh/` (keyed by the paper id; your own words, not abstract sentences) | Every paper has one in both languages; nothing validates this | No hover card for that paper, or an English one on the Chinese site |
| 4 | If the entry has a `note`, add `zh.yaml` → `papers: "<id>": note:` | The list is bilingual; `build.py` prints the shortfall rather than failing | The Chinese site shows one English note among Chinese ones |
| 5 | Optional, by judgement: a "Start here" pick in `data/topics.yaml`; a node in `data/lineages.yaml` (a lineage's `description` and `intro` must not hand-write a paper count — use the `{n_lineage_papers}` token when a count is needed, EN and ZH; `build.py --check` rejects a bare number before "papers"/"篇"); a verified usage edge in `data/graph/paper_datasets.yaml` (quote the paper's own experiments section) | Curated layers on top of the list | — |
| 6 | Set `data/meta.yaml` **`last_updated`** to today | The only date on the site that nothing updates for you: the homepage "Updated" stat, both READMEs, the meta description, `llms.txt`, the JSON-LD `dateModified` and every sitemap `<lastmod>` read it | CI fails (`check_last_updated.py`), so nothing deploys |
| 7 | Run `python scripts/build.py` | Rewrites both READMEs (counts, date, badge) and re-validates | CI fails on the stale README, so nothing deploys |
| 8 | Run `python scripts/build_site.py`, then `node tests/test_search.js`, `node tests/test_seo.js` and `tests/test_site_dom.js` (jsdom@31.0.1, see tests/README.md) | Same checks CI runs | CI fails, so nothing deploys |
| 9 | Add a dated entry to `CHANGELOG.md`, and its translation to `CHANGELOG.zh-CN.md` (same date, `<!-- en: English title -->` under the heading; `python scripts/changelog.py --status CHANGELOG.zh-CN.md` lists what is missing) | There are no version numbers, so the changelog *is* the history | The change is invisible to anyone not reading diffs; without the translation, `/zh/changelog/` shows that entry in English |
| 10 | Commit as cslht11 and push | `hooks/pre-push` and CI refuse any commit that is not | Push or CI rejected |

**Then, after that push (a second commit):**

| # | Do | Why | What happens if you skip it |
| --- | --- | --- | --- |
| 11 | Run `python3 scripts/oneoff/fetch_openalex.py` (needs `requests`; it reads the paper shards **from GitHub main**, which is why this step comes after the push), then copy the `authors.yaml` and `citations.yaml` it writes beside itself over `data/graph/`. If a new paper brings a known person under a new OpenAlex id (same name as a node or a team PI), add that id to their `same:` list in `data/graph/author_overrides.yaml`, with the evidence the file's header asks for | Authors, team links and in-library citations for the knowledge graph | The new paper has no authors and no citation edges in the graph (as EFMCT, SR4ZCT and the multi-stage parallel-beam paper had on 2026-10-28) |
| 12 | Rebuild, run the tests, commit and push | Same as steps 7–10 | — |

**Watch the deploy:**

| # | Do | Why |
| --- | --- | --- |
| 13 | Wait for `validate`, then `Deploy site to GitHub Pages` (it starts only after validate succeeds) | A red `validate` means the website was not updated |
| 14 | Confirm the live `data.json` counts and the homepage "Updated" date match the local build | The one check no hook can do, because it is the only one that sees what GitHub actually computed |

**Generated for you at build time — never edit:** the homepage and topic-page counts,
both READMEs (after step 7), `data.json`, the JSON-LD, `llms.txt`, `sitemap.xml`, the
dataset/benchmark pages, the graph slices and the counts inside the guides.

**Refreshed by hand from time to time (not per paper):** toolkit `stars` (snapshot date
in the header of `data/toolkits.yaml`), and each team's `verified` date in
`data/teams.yaml`.

`site/` is gitignored — it is a build artifact, never committed. That is
deliberate, and it is why step 9 matters: the website is built from the pushed
data, not from anyone's working copy.

Two more that are easy to miss because they are not about the new entry:

- **`web/pages/{about,contact,privacy}.html` are the maintainers' copy of the
  English; `data/i18n/en.yaml` `pages.*` is what the build serves.** Edit one
  and `build_site.py` prints a note about the drift. A note that always fires
  is a note nobody reads, so fix it the same day.
- **Adding a `note` to a paper also changes the count in the status comment at
  the top of `zh.yaml`** — but only if the note is on a toolkit, dataset,
  benchmark or learning entry. That count covers the four tables, not papers.

### How entries are verified

Every link in this list was opened before being added, and papers were resolved
against a bibliographic database rather than typed by hand:

- A paper's `paper` link is either a publisher DOI (`https://doi.org/...`) or an
  arXiv abstract page, obtained by title lookup against **Crossref** first and
  the **arXiv API** as a fallback. The returned title is compared with the entry
  title, and a mismatch above a similarity threshold is rejected rather than
  silently accepted.
- Every link was then normalised to one of those two forms, and each DOI was
  fetched back from Crossref a second time to confirm that the title behind it
  really is the paper in the entry. Two wrong DOIs were caught this way.
- `year` and `venue` are written back from the authoritative Crossref record, so
  they reflect the version of record (e.g. a MICCAI paper is dated to the
  proceedings year, not the arXiv preprint year). The exact year rule is in
  "Verify venues by DOI" above, and `scripts/check_years.py` enforces it weekly.
- Toolkit `stars` are a snapshot and are refreshed by hand; `license` comes from
  the repository's declared SPDX identifier.
- `scripts/check_links.py` requests every URL in `data/` and writes a report to
  `scripts/oneoff/link-report.txt`. It runs every Monday in CI
  (`.github/workflows/links.yml`), which opens a `link-check` issue on a PROBLEM. Status handling follows what the sites
  actually do to automated clients: `200`/`202`/`30x` count as **OK** (`202` is
  what IEEE's DOI resolver returns to a non-browser client, so it is not a
  failure), `403`/`405`/`429` are reported as **BLOCKED** — reachable but
  refusing bots — and anything else is a **PROBLEM**. A transport error is not
  treated as proof that a site is down.
- `scripts/oneoff/audit_doi_hosts.py` resolves every DOI and records the host it
  actually ends on, because a `200` is not by itself evidence that a link is
  *useful*. Two findings from that audit are worth knowing: the NeurIPS
  Foundation's own prefix (`10.52202/...`) resolves to `www.proceedings.com`, a
  commercial per-paper store, for papers that are free on arXiv — those entries
  link the arXiv page instead; and four Springer/IEEE DOIs pass through
  `validate.perfdrive.com`, which is a bot check in front of the real publisher
  page, not a redirect somewhere else.

If you are adding a paper, please include the DOI or arXiv id — that is the
fastest thing to check.

### Where entries come from

Two kinds of pass feed the list, and both leave an audit trail under
`scripts/oneoff/`:

- **Mining comparable lists.** The community CT lists are parsed and subtracted
  against what we already have, and each surviving candidate is resolved through
  Crossref and then arXiv. A source list quoting a *journal* title for an
  arXiv preprint will not resolve this way — `arXiv:2203.15725` is listed
  elsewhere as *"Synergizing Physics/Model-based and Data-driven Methods for
  Low-Dose CT"* while its actual arXiv title is *"Physics-/Model-Based and
  Data-Driven Methods for Low-Dose CT"* — so a human has to read the abstract
  page when the machine comes back empty.
- **Harvesting the recent frontier.** `scripts/oneoff/harvest_recent.py` queries
  the arXiv API across 20 facets of CT reconstruction with a `submittedDate`
  window, because the community lists stop being updated well before the current
  year. Ranking the harvest by keyword density is not enough on its own: it
  favours long abstracts and will quietly drop well-published work, so anything
  carrying an acceptance signal in its arXiv comment (`Accepted to ECCV 2026`)
  is pulled in by a second pass regardless of score.

**Scope.** The list is about *reconstruction* from projection data. Papers whose
subject is CT *segmentation*, CT-based *classification* or *risk prediction*,
MRI synthesis *from* CT, US-CT *registration*, or CBCT *record retrieval* are out
of scope even when CT is the input — several such papers were removed by hand.
Synthetic-CT generation from CBCT is in scope, since it is an image-quality
problem defined against reconstructed volumes. The test is not "does CT appear
in the title" but "would this entry help someone recovering a volume from
projections".

**Recency.** There is no cutoff, but a 2025-2026 paper that a reader could not
find elsewhere is worth more here than another well-known 2018 one. If a recent
preprint is later published, update `year` and `venue` — the preprint link can
stay, since the arXiv page carries the journal reference.

### Repository metadata

The name is descriptive rather than unique: `awesome-computed-tomography` was
already taken by an inactive two-star repository when this one was created, and
that was judged not worth churning the URL over. A descriptive name is what a
field search matches on, and GitHub orders repository search by name match
before stars. What the name does *not* carry is the vocabulary of the sub-fields
— sparse-view, cone-beam, spectral, low-dose — so matching for those has to come
from the other channels, kept in sync by
`scripts/oneoff/set_repo_metadata.py`:

- **description** — leads with "CT (computed tomography) reconstruction" and
  names the acquisition regimes.
- **topics** — capped at 20 by GitHub, and chosen by *where we can be seen*, not
  by keyword count. Browsing a topic page lists repositories by stars, so a
  topic with thousands of repositories buries us while a topic with a handful
  puts us on page one. The rule that follows from that: **one topic per
  acquisition regime the list documents, at the exact spelling people type**
  (`sparse-view-ct`, `limited-angle`, `low-dose-ct`, `metal-artifact-reduction`,
  `cone-beam-ct`, `cbct`, `spectral-ct`, `dual-energy-ct`, `4d-ct`,
  `scatter-correction`), topped up with the identity tags a searcher types
  (`computed-tomography`, `ct`, `tomography`, `ct-reconstruction`) and a small
  number of method/audience tags.
  Two traps are worth knowing, because both look right and reach nobody:
  a spelling nobody else uses is invisible (`limited-angle-tomography` and
  `dynamic-ct` match **zero** repositories), and a near-duplicate wastes a slot
  (`medical-image-processing` said the same thing as `medical-imaging` while
  being 931 repositories deep). Verify counts before swapping a topic:
  `gh api "search/repositories?q=topic:<t>&per_page=1" --jq .total_count`.
  The full reasoning and the measured counts are in the docstring of
  `scripts/oneoff/set_repo_metadata.py`.
- **README intro** — the first two paragraphs name the scope in the vocabulary of
  the field. This is scope, not keyword stuffing: every term listed is covered by
  a section below.

When adding a topic, drop a broader one. Do not add `deep-learning` or similar —
with ~100k repositories behind it, it cannot send anyone here.

### Style rules

- **English only** for entries and descriptions.
- Link to the **canonical** source: the publisher or arXiv page for papers,
  the upstream repository for code.
- Prefer `https://` and avoid link shorteners or tracking parameters.
- Prefer the **open-access** destination when the DOI leads to a reseller or a
  per-paper paywall. The venue of record still goes in `venue`, so nothing is
  lost by pointing `paper` at the arXiv page.
- Do not add an entry you have not opened. Broken links get removed.
- One entry per logical artifact — do not add the same paper twice.
