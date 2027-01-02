# Changelog

All notable changes to this list are recorded here, newest first, **dated rather than
versioned**.

This project does **not** tag releases. The list is a curated dataset that is refined
continuously — entries added, venues corrected, links repaired — so there is no point
at which it is "finished" and no boundary a version number could mark. To cite a fixed
snapshot, use a commit hash or `main` as of a date.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) in spirit,
with dates in place of version numbers. The stable public contract is the pair of `id`
fields — topic ids in `data/meta.yaml` and entry ids in `data/*.yaml`. Anything else
may be reformatted at any time.

## 2027-01-02 — Homepage slimming: latest 30 papers, payload in home.json

### Changed

- **The homepage HTML dropped from 1.31 MB to about 138 KB** (Chinese:
  1.17 MB to 131 KB). It now server-renders the introduction, latest
  news, topic links, the latest 30 papers and the team cards; the full
  catalogue payload loads from a cacheable `home.json` beside it, and
  search, filters and the section tabs render from that exactly as
  before. The complete paper list lives at `/papers/` (linked as
  "Browse all 744 papers"), and each section tab carries a static index
  link until the payload arrives, so the page still works without
  JavaScript — only search and filtering need it (and an http(s) origin:
  opening the file directly can no longer load the payload).

## 2027-01-02 — Toolkit pages, thicker dataset pages, five new guides

### Added

- **One page per toolkit** at `/toolkits/<slug>/` (Chinese:
  `/zh/toolkits/<slug>/`): language, licence, stars, group, tags,
  repository and same-group toolkits, with SoftwareSourceCode structured
  data. All 70 toolkits are in the sitemap; the toolkits table now links
  each name to its page.
- **Dataset pages**: a "How to get it" section (projection vs image data,
  licence, gated access), BibTeX where a descriptor paper or DOI is on
  record, papers verified to use the dataset, and Dataset
  `distribution` structured data.
- **Five new guides**: ASTRA vs TIGRE vs TomoPy, limited-angle CT,
  metal artifact reduction, FBP vs iterative vs deep learning, and a
  getting-started path (Chinese edition written for Chinese search).
- Chinese page titles and descriptions rewritten in Chinese search
  terms rather than literal translations.

## 2027-01-02 — Paper pages and GEO quick wins

### Added

- **One page per paper** at `/papers/<id>/` (Chinese: `/zh/papers/<id>/`),
  plus a `/papers/` index grouped by topic: venue, year, authors where
  known, official links, the curator summary and note, datasets used and
  related papers, with ScholarlyArticle structured data. All 744 papers
  are in the sitemap.
- **llms-full.txt**: the full catalogue as plain text for AI answer
  engines, linked from llms.txt.
- **Changelog RSS** at `/changelog/feed.xml` (and the Chinese edition),
  mirroring the news feed.
- **Topic-page FAQ**: data-driven questions and answers with FAQPage
  structured data on every topic hub page; Organization structured data
  now carries a logo.

## 2027-01-02 — News section

### Added

- **News digest** at `/news/` (Chinese: `/zh/news/`), updated daily: academic
  and industry news in CT reconstruction plus deep dives on influential new
  papers, each item bilingual with a verified source link and an RSS feed
  (`news/feed.xml`). The homepage carries the latest three items. Entries
  live in `data/news.yaml`; the build validates categories, dates, ordering
  and bilingual completeness.

## 2026-12-29 — SVG graph becomes the default renderer

### Changed

- **Default graph renderer**: graph pages now use SVG by default. Sigma remains available explicitly via `?renderer=sigma` as a rollback path; unknown renderer values fall back to SVG.
- **Vendor loading**: `sigma.min.js` and `graphology.min.js` load only for `?renderer=sigma`, so the default graph path keeps the smaller transfer and lower main-thread cost.
- **Regression coverage**: DOM tests now cover the default SVG path, explicit `?renderer=svg`, and unknown-value fallback.

## 2026-12-29 — SVG optional renderer: normalize scale and screen-space labels

### Fixed

- **SVG graph scaling**: slice coordinates are normalized before rendering, and node radius, label size and edge width are kept in screen-space units. The datasets graph no longer collapses to sub-pixel dots because its raw layout span is much larger than the topic graphs.
- **SVG label budget**: labels are limited by viewport width, rejected when they overlap or would be clipped, and resized consistently on zoom and resize. DOM regression coverage now includes both the sparse-view and datasets SVG slices.

## 2026-12-29 — Comprehensive audit fixes: content accuracy, search and graph counts

### Added

- **Three papers from the pending-candidate window**: ADAPT (AAAI 2027, low-dose CT restoration), 2D-LInFBP (continuous FBP, library only) and GeXCo (biplanar X-ray-to-CT, library only, Apache-2.0 code). Library 737 → 740 papers.

### Fixed

- **Dataset licences and access**: ToothFairy2, KiTS23, FICS PCB X-ray, CT-RATE and HECKTOR now state their real licence/access terms (gated or closed access is no longer marked free in structured data); the withdrawn LIDC-RealPairs record was removed; Helsinki Tomography Challenge composition corrected to 5 training + 21 challenge phantoms; image-only datasets are labelled as such.
- **Search and graph**: the hidden search input no longer waits 120 ms; guides are in the global search index; punctuation-only queries match nothing; static and dynamic paper titles agree; graph counts are slice-local; the graph toolbar reserves its space so the stage no longer jumps on load.
- **Build**: the site build cleans its output tree first, so a deleted entry's page cannot linger and mask a broken reference.

## 2026-12-16 — Read-only audit fixes: interaction, search, graph and build hardening

### Fixed

- **Tab/drawer selector pollution**: the drawer close button was treated as a tab, so ArrowLeft on Papers hid every panel and wrote `?tab=undefined`; selectors now require `data-tab`, unknown tabs fall back to Papers, and an invalid `?tab=` deep link no longer blanks the page when app.js is blocked.
- **Global search stale results**: clearing or retyping no longer leaves a selectable old result that Enter could open; IME composition Enter is no longer intercepted.
- **Mobile and accessibility**: search dropdown and header no longer overflow at small widths; the drawer traps focus, stays out of the tab order when closed, and clears `inert` across the 860px breakpoint; header focus ring and graph type badges now meet contrast requirements; combobox/tablist ARIA state completed.
- **Search accuracy**: arXiv ids match exactly (one result, not same-prefix papers); `github` finds every paper with a GitHub link; `C++`/`C#`/single-letter queries behave consistently; single-character CJK queries highlight; substring fallback no longer drops variants.
- **Content and structured data**: README topic links for Other/Related no longer 404; a corrupted DDDM summary was rewritten; DaPT gained its now-real code link; benchmark/topic JSON-LD breadcrumbs match the visible ones; restricted datasets are no longer marked free to access; CC0 1.0 maps to its licence URL; the no-JS note renders a real data.json link; the datasets graph text now states that unlinked resources appear as unconnected nodes.
- **Graph and build**: graph search is case-insensitive and disambiguates same-name nodes; graph builds are deterministic across hash seeds; empty/isolated graph slices no longer crash the build; the standalone JSON export matches the full build; About source drift now fails the build; Chinese detail pages use Chinese link labels; i18n orphan checks cover papers; stale CNAME handling, origin-leak scanning and site-size reporting fixed.

## 2026-12-02 — Audit fixes batch B: repository rules, data corrections, site fixes, Chinese notes

### Added

- **Paper 724**: the "Deep Image Prior for Computed Tomography Reconstruction" survey (arXiv 2602.14709) moved from Learning to Papers, where survey papers belong.
- **7 papers from the arXiv sweep** (716→723, library only — preprints, excluded from the knowledge graph): RouteDiff, Learned Warm Starts, BreathSplat, DPS for trabecular-bone deblurring, FlowSlide-GS, CalibGS, LesionGuard-CT.
- **Chinese notes for every paper**: 255 missing translations added, so all 261 paper notes now have a Chinese version (the gap is closed).

### Removed

- **Pull-request template** (`.github/PULL_REQUEST_TEMPLATE.md`), added on 2026-11-30: it contradicted the rule that this list takes no outside pull requests, and the 2026-10-10 entry already records the template as gone.
- **Sensitive and broken files removed**: `papers_draft.yaml` (a signed token URL), `build_supp.py` and `import_existing.py` (local Windows paths with a username), and the three unreferenced, broken toolkit-harvest shell scripts (`collect.sh`, `verify.sh`, `verify_core.sh`) are deleted.

### Changed

- **CI actions pinned to commit SHAs** (`validate.yml`, `deploy.yml`, `links.yml`): every `actions/*` step now pins the full commit SHA with the major version in a comment, instead of a floating major-version tag.
- **Deploy permissions narrowed** (`deploy.yml`): `pages: write` and `id-token: write` now belong to the deploy job only; the build job runs with `contents: read`. Manual dispatch is restricted to `main`, and the deploy build now runs the jsdom page suite (`test_site_dom.js`) as validation does. IndexNow reads host and key from `site.config.yml` instead of a second hardcoded copy, pings with `--fail-with-body`, and warns visibly on failure.
- **`SECURITY.md`**: the private-vulnerability-reporting channel is replaced with an email address (the GitHub feature is off); the dependency description now mentions Node.js and the analytics beacon.
- **Licences**: `LICENSE` now says it applies to code only; `LICENSE-content` lists `hooks/` and `tests/` among the code.
- **Hook and maintainer wording**: `hooks/pre-commit` no longer names the old identities, and `MAINTENANCE.md` now says the list is maintained by `cslht11` alone, with the two accepted author addresses described consistently everywhere.
- **`.gitignore`**: `node_modules/`, `*.log`, editor directories and CI-generated `*-report.txt` files are ignored; the agent-workspace pattern is now generic.
- **Changelog catch-up**: the 2026-11-30 entry below, and the 2026-10-16 authorship entry moved to the head of its date group in the English file.
- **Data corrections** (papers, toolkits, datasets): 13 papers that had since been published got their venue, year and published link; 12 titles corrected to the version of record; venue spellings unified; code links fixed (unofficial re-implementations unlinked, empty repositories cleared); toolkit records refreshed (LION moved to cat-imaging, VoxPlane renamed, stars and licences); Chinese terminology unified and about 20 missing topic tags added.
- **Site fixes**: the custom 404 page uses absolute paths; 96 self-referring `?tab=` links now point at the real pages; the analytics beacon is on every page; dataset JSON-LD gains creator and licence, benchmarks are typed as CreativeWork; titles and descriptions shortened; search gains a relevance sort, filters the non-paper tabs, and matches Chinese queries; the header gains Topics and Guides links; breadcrumbs name the page; skip link and focus styles added.

### Fixed

- **`hooks/pre-push` whitelist**: both accepted author addresses are now accepted (`cslht11@users.noreply.github.com` and `heitieya@163.com`), and a new branch is checked only for commits the remote does not have yet — the hook used to reject every connector-authored push.
- **Force-push fallback in `validate.yml`**: when the pushed range is unknowable, the authorship check now tries `origin/main@{1}..HEAD` and falls back to a full-history scan instead of checking only the tip commit.
- **Link-check 5xx retries** (`scripts/check_links.py`): an HTTP 500/502/503 is retried like a transport error instead of being reported as a dead link on the first failure; problems are now reported by entry `id` instead of a merged-list index into a `papers.yaml` that no longer exists, and the weekly issue text no longer swallows the `KNOWN BOT-BLOCKING` section.
- **A CI step now blocks a maintainer-defined list of forbidden terms** (`validate.yml`): a new step fails the run if the push adds a forbidden term or a commit message names one; paper data is excluded from the check.
- **DOI pattern accepts parentheses** (`scripts/build.py`): the deduplication-key extractor now recognises DOIs containing parentheses, so ART/SIRT DOIs decode correctly instead of being truncated.

## 2026-11-30 — Audit fixes batch A: custom 404, link underlines, SECURITY.md

### Added

- **Custom 404 page.** `build_site.py` now renders a `site/404.html` for missing pages, served by GitHub Pages for any unmatched path.
- **`SECURITY.md`.** How to report a vulnerability, and what the build actually depends on.
- **Pull-request template** (`.github/PULL_REQUEST_TEMPLATE.md`), for the maintainer's own pull requests. (It contradicted the no-outside-PRs rule and was removed again on 2026-12-02.)

### Fixed

- **Links in article text are underlined** (`web/styles.css`), so a link no longer depends on colour alone to be recognised.
- **arXiv 2504.07927 title** corrected to its v2 title in `data/papers/papers-02.yaml`.
- **Link-check allowlist** (`scripts/check_links.py`): five URL prefixes that return 403 to automated clients but serve browsers are now recorded as known bot-blocking, so the weekly report stops asking for a re-check.
- **Issue #9 closed** — the external COBRA2026 dataset suggestion, already in the list.

## 2026-11-28 — CL-PSF paper added (715→716)

### Added

- **CL-PSF** — PSF-compensated analytical reconstruction for cone-beam computed laminography; the library grows from 715 to 716 papers.

## 2026-11-26 — PhysX-ResUNet dataset added (83→84)

### Added

- **PhysX-ResUNet dataset** — multi-material segmentation benchmark for industrial micro-CT; the dataset count grows from 83 to 84.

## 2026-11-21 — aprict toolkit and ACUS paper added

### Added

- **aprict toolkit** — GPU Python library for X-ray CT transmission simulation and reconstruction (61→62 toolkits).
- **ACUS paper** (714→715 papers, library only; the knowledge graph is unchanged).

## 2026-11-18 — Abbreviation collisions fixed; old preprints re-verified

### Fixed

- **Abbreviation collisions fixed** — DPS-NMM and DINR-Neutron no longer collide with other entries.
- **9 old preprints re-verified** as still preprints (data.json scan).

## 2026-11-16 — Knowledge graph review batch 1: 10 low-value papers excluded

### Changed

- **Knowledge graph, review batch 1: 10 low-value papers** (`data/graph/graph_excluded.yaml`): the first full review of all 20 graph topics (helical through sparse-view, 616 papers) excluded 10 papers from the graph under a new reason, `low-value` (weak venue + low citations + few graph edges + old enough; young papers exempt) — scatter-dl plus 9 review candidates (coded-aperture, dlmir, kmar-net, noisier2inverse, industrial-ct-dual-mar, cgan-stripe-artefact-removal, photon-pile-up-normalizing-flow, semantic-contrastive-learning-for-orthogonal-x-ray-computed-, enhancing-synthetic-ct-from-cbct-via-multimodal-fusion-and-e). The graph validator (`scripts/graph.py`) now accepts the new reason. The library itself is untouched at 714 papers. The graph now holds 606 papers (714 − 108). Slice sizes: sparse-view 315 → 311 nodes; metal-artifact 112 → 110; spectral 97 → 96; CBCT 146 → 144; scatter 15 → 14; geometry 42 → 41; unrolling 143 → 142; self-supervised 85 → 84; other 73 → 69; all other slices unchanged; every dataset still ships on the datasets slice (166 nodes).

## 2026-11-14 — Knowledge graph shows classic papers only (phase 2 batch 2: remaining preprints)

### Changed

- **Knowledge graph, phase 2 batch 2: remaining preprints** (`data/graph/graph_excluded.yaml`): 14 more preprint papers excluded from the graph (the library itself is untouched at 711 papers), completing the phase-2 sift — including the two remaining highly-cited preprints (learned convex regularizers, 90 citations; CT-FM, 80 citations), excluded by user decision with no exceptions. The graph now holds 616 papers (711 − 95). Slice sizes: low-dose 243 → 242 nodes; CBCT 145, diffusion 106 and sparse-view 315 unchanged; every dataset still ships on the datasets slice (165 nodes).

## 2026-11-13 — Knowledge graph shows classic papers only (phase 2 batch 1: CBCT, low-dose, diffusion)

### Changed

- **Knowledge graph, phase 2 batch 1: CBCT, low-dose and diffusion** (`data/graph/graph_excluded.yaml`): 39 more papers excluded from the graph (the library itself is untouched at 711 papers) — 36 preprints in the three topics, plus 3 weak-venue zero-citation papers and 2 highly-cited preprints, all excluded by user decision with no exceptions this batch. The graph now holds 630 papers (711 − 81). Slice sizes: CBCT 175 → 145 nodes, low-dose 265 → 243, diffusion 122 → 106; every dataset still ships on the datasets slice.

## 2026-11-11 — Knowledge graph shows classic papers only (phase 1: sparse-view)

### Changed

- **Knowledge graph now shows classic papers only, starting with sparse-view** (`data/graph/graph_excluded.yaml`, `scripts/graph.py`, `scripts/graph_slices.py`): 42 preprint papers are excluded from the graph (the library itself is untouched at 711 papers); two highly-cited preprints (Patch-Based DDPM, SNAF) stay in by user decision. Datasets are never filtered by paper quality, so every dataset still ships on the datasets slice. The sparse-view slice drops from 350 nodes to 315 (188 papers; the authors previously cut off by the cap now fit), and the 350 cap no longer binds.

## 2026-11-10 — Raised knowledge-graph topic-slice cap to 350

### Changed

- **Raised the knowledge-graph topic-slice node cap from 260 to 350** (`scripts/graph_slices.py`): with the 25-paper batch from the 2026-11-10 arXiv list review, the sparse-view slice reached 267 nodes, over the 260 cap; the new cap unblocks the batch (papers 687 → 712) and the two approved uses edges (AgentCT → LDCT-and-Projection-data, FFAI → CT-ORG).

## 2026-11-10 — Raised knowledge-graph topic-slice cap

### Changed

- **Raised the knowledge-graph topic-slice node cap from 250 to 260** (`scripts/graph_slices.py`): the sparse-view slice had reached the old cap at 250 nodes, which blocked adding new sparse-view papers; the new cap unblocks the AgentCT addition (papers 686 → 687).

## 2026-11-04 — Added DICOMCBCTRecon toolkit

### Added

- **Added 1 toolkit:** DICOMCBCTRecon (3D Slicer extension for rotational C-arm CBCT reconstruction, FDK with Parker weights + SART on PyTorch) to the engines group; toolkits 60 → 61.

## 2026-11-02 — Added paper-dataset uses edges for FFAI, DriftRecon, RDBM-MAR, SparseTokenGS and P²-Gaussian

### Added

- **Added 5 paper-dataset uses edges:** FFAI → 2016 Low Dose CT Grand Challenge data (train+test), DriftRecon → 2016 Low Dose CT Grand Challenge data (train+test), RDBM-MAR → AAPM CT-MAR challenge data (train+test), SparseTokenGS → LUNA16 (train+test) and P²-Gaussian → 4D-Lung (eval only).
- **Added 1 paper-dataset uses edge:** FFAI → LDCT-and-Projection-data (eval only, cross-dataset generalizability study in §III-E).

## 2026-11-01 — Added paper-dataset uses edges for EUReCA and xSV-CT

### Added

- **Added 5 paper-dataset uses edges:** EUReCA → LUNA16, AMOS22, TotalSegmentator, RibFrac (all train+test) and xSV-CT → CT-RATE (train+test).

## 2026-10-31 — Homepage renders the requested tab first; 4D-Lung note in Chinese; SITE.md tabs fixed

### Fixed

- **Homepage no longer renders every section table before reading the URL.** init() now reads the address first and renders only the visible tab's table on first open (the other tables render when opened); the plain papers view upgrades the served list in place instead of rebuilding 678 rows. A ?tab= deep link no longer flashes the papers list while the other tables build.
- **4D-Lung note is Chinese on the Chinese site.** It was the only dataset of 82 without a Chinese note, so the Chinese detail page showed the English text.
- **SITE.md Tabs line lists all seven tabs.** It still listed five, omitting Teams and Knowledge Graph.

### Added

- **Added eight recent arXiv papers (all October 2026 preprints):** EUReCA (unified linac CBCT, 2-100 views, code), SparseTokenGS (token-pool Gaussian sparse-view CBCT), P^2-Gaussian (prior-driven Gaussian sparse-view CBCT), xSV-CT (extremely sparse-view CT from single-projection training samples), FFAI (unified flow matching for low-dose, sparse-view and limited-angle), RDBM-MAR (diffusion-bridge image-domain metal artifact reduction), DriftRecon (nullspace-drifting one-step reconstruction) and EPC-RawDC (physics-constrained CBCT-to-CT diffusion).

## 2026-10-30 — Graph pages keep a list of their nodes; stale toolkits say when they were last updated

### Added

- **Every graph page now has a "Show this graph as a list" section** under the graph, with all of its nodes as links, for readers who cannot use the canvas (screen readers, keyboard-only). Before, this list was hidden as soon as the graph loaded.
- **Four toolkits that have not been updated in years now say so** in their notes, from the repositories' real last-commit dates: pySART (November 2013), LD-CT simulator (April 2017), leehoy/CTReconstruction (July 2021) and Learned Gradient Tomography (November 2021). They stay listed, as references.

## 2026-10-30 — Duplicate dataset rows merged; old addresses keep working

### Fixed

- **Two duplicate dataset rows are gone** (datasets 84 → 82). "LoDoPaB-CT (benchmark release paper)" was only the descriptor of LoDoPaB-CT, which is already a paper entry cited on the LoDoPaB-CT page. "Walnut-CBCT" pointed at the FIPS catalogue page and duplicated the specific record "Walnut CBCT (FIPS, 3D)" (CC BY 4.0), which stays.

### Added

- **Old addresses redirect.** A removed or merged page now leaves a small stub that sends visitors to its replacement (`data/redirects.yaml`, EN and ZH), instead of a 404: `/datasets/walnut-cbct/` and the earlier `/datasets/cbct-head-and-neck/`.

## 2026-10-30 — Readable knowledge-graph pages

### Changed

- **Labels no longer pile up.** At the opening zoom only the best-connected nodes are labelled (about one per 70 px of width), and more appear as you zoom in; every team name used to be forced on, which on the larger topics stacked dozens of names on top of each other. Labels have a halo in the background colour so they stay legible over the edges, and long paper titles are shortened on the canvas (the panel shows them whole).
- **A legend** under the search bar says what each colour is, with this graph's counts, and what the red arrows (citations) are. A note explains that citation links come from OpenAlex, which has no reference list yet for many recent papers.
- **The canvas uses the full page width** on a desktop instead of the narrow text column.

## 2026-10-30 — Two new topics: Interior, ROI & Truncation, and Helical & Multislice CT

### Added

- **Interior, ROI & Truncation** (12 papers): reconstruction from truncated projections, covering interior and region-of-interest tomography, field-of-view extension, and truncation artifacts in cone-beam and dental CT.
- **Helical & Multislice CT** (8 papers): the geometry of almost every clinical scanner, from Katsevich's exact inversion and PI-line reconstruction to statistical reconstruction and learned 3D methods for high-pitch and sparse helical scans.
- Each has its own topic page (introduction, "start here" picks, papers) and graph, in English and Chinese.

### Changed

- **"Other Topics" shrinks from 54 to 47 papers.** Six papers moved into the new topics, and a diffusion-posterior-sampling CT paper moved to Diffusion & Generative Priors. Ring and stripe artifacts were considered too, but three papers are too few for a topic page.

## 2026-10-30 — Toolkits in six groups that do not overlap

### Changed

- **The 60 toolkits are regrouped by what they are used for**, in six groups instead of nine overlapping ones: reconstruction engines (20); operators, solvers and classical algorithms (9); differentiable and learned reconstruction (11); simulation, phantoms and physics (9); artefact correction and calibration (4); and data, viewers and platforms (7). Before, there were two simulation groups, a two-entry "reference implementations" group, and an "operators" group holding everything from learning frameworks to a Gaussian-splatting project.

## 2026-10-30 — Five research groups added to Teams

### Added

- **Five research groups**, the ones with the most papers in the list among those without a team card, each checked against its official page: Hongming Shan's MIAH Lab (Fudan University), Yi Zhang's Deep Imaging Group (Sichuan University), Qiegen Liu's Imaging and Visual Representation Laboratory (Nanchang University), Lei Xing's group (Stanford Medical Physics) and Hengyong Yu's Imaging and Informatics Lab (UMass Lowell). Each card links the group's papers in the list, and each lead is pinned in the knowledge graph by a verified identity. Teams 20 → 25.
- Jianhua Ma (Southern Medical University), also on the review's list, is not added yet: no official group page could be found, and sources disagree on his current institution.

## 2026-10-30 — Datasets, benchmarks, toolkits and books from the review's list

### Added

- **3 datasets:** the SynthRAD2023 training data (paired MRI–CT and CBCT–CT), the AAPM CT-MAR challenge data (14,000 simulated cases with and without metal, images and sinograms) and the AAPM DL-Spectral CT challenge data (1,000 simulated dual-energy breast cases).
- **3 benchmarks:** the AAPM CT-MAR Grand Challenge, the AAPM DL-Spectral CT Challenge and LDCTIQAC 2023 (low-dose CT image-quality assessment against radiologists' ratings). The two AAPM entries cite their challenge reports.
- **8 toolkits:** XCIST, MBIRJAX, tomocupy, CONRAD, AIR Tools II, ToMoBAR, MC-GPU and GATE 10, with stars and licences read from each repository (licences from the repositories' own licence files where GitHub reports none). Savu was left out: it has not been updated since 2023.
- **6 learning resources:** Fessler's *Image Reconstruction* (free online); Hansen, Jørgensen & Lionheart's *Computed Tomography: Algorithms, Insight, and Just Enough Theory*; Maier et al.'s open-access *Medical Imaging Systems*; Epstein's and Natterer & Wübbeling's SIAM books; and the CIL-Demos notebooks.

## 2026-10-30 — Authors and citations for the 25 new papers

### Added

- **The 25 papers added today are now in the knowledge graph** with their OpenAlex authors and 459 in-library citation links; classics such as the Siddon projector, OS-EM and DPS are cited by many papers already in the list. One authorship, OpenAlex's "Jianhua Ma" on the CT metal-artifact challenge report, points at an unrelated textile-chemistry profile; under the identity rule it is not merged into the Southern Medical University researcher.

## 2026-10-30 — 25 papers: foundations, challenge reports, diffusion baselines, spectral CT

### Added

25 papers from the review's verified list of missing work (653 → 678), each read back from Crossref or arXiv and given an original summary in English and Chinese:

- **Foundations and projectors:** Hounsfield's 1973 EMI scanner paper; OS-EM (Hudson & Larkin) and ordered subsets for transmission CT (Erdogan & Fessler); Thibault et al.'s 3D statistical reconstruction for helical CT; exact PI-line reconstruction (Zou & Pan); the Joseph, Siddon and distance-driven projectors.
- **Challenge and dataset reports:** the 2016 AAPM–Mayo Low Dose CT Grand Challenge results, the Mayo low-dose CT image and projection dataset, and the AAPM sparse-view, spectral and metal-artifact challenge reports. The first three are now shown as "How to cite" on their benchmark and dataset pages.
- **Learned and diffusion methods:** GloReDi, RegFormer, score-based priors for medical inverse problems (Song et al.), MCG, DPS and DDS, and the LoDoPaB / Apple CT comparison of learned methods (Leuschner et al.).
- **Spectral CT and perspectives:** two photon-counting reviews, statistical multi-material decomposition (Long & Fessler), Wang's "A Perspective on Deep Imaging" and the 2018 TMI special-issue editorial.

## 2026-10-30 — What the paper summaries are, and who maintains the list

### Changed

- **The About page now says what the one-line summaries are for and where they come from.** The summary shown when you point at a title is there to help decide whether a paper is worth opening; many quote the paper's own abstract. The page used to say an entry is "never a copy" of the work, which those quotations contradicted. `LICENSE-content` now states that quoted abstract text and titles stay their authors' and publishers' and are not relicensed; the CC licence covers this project's own selection, organisation, notes and original summaries.
- **The maintainer is named:** About, Contact, Privacy and the README say the list is maintained by [cslht11](https://github.com/cslht11) instead of "its authors".

## 2026-10-30 — Every section has its own page for search engines

### Added

- **Standalone pages for Toolkits, Benchmarks, Learning and Teams** (`/toolkits/`, `/benchmarks/`, `/learning/`, `/teams/`), as Datasets (`/datasets/`) and the Knowledge Graph (`/graph/`) already had. A homepage tab's address (`?tab=…`) is the homepage to a search engine, so these sections had no page of their own to be found by. Each opens with the same intro, carries its full table written into the page, and has its own title and description in both languages. The navigation still switches tabs instantly; the pages are linked from a new row in every page's footer and listed in the sitemap.

### Fixed

- **The footer's "updated" date now matches the figures row.** It showed the build date, which also made every page look changed on every daily build.
- **The weekly link check no longer flags 3D Slicer and MosMedData**, two sites that refuse automated connections but work in a browser (MosMedData's entry also links a working mirror).

## 2026-10-30 — The Knowledge Graph is a homepage tab like the other six

### Changed

- **Knowledge Graph is now the seventh tab of the homepage** (`?tab=graph`), switching instantly like Papers, Toolkits, Datasets, Benchmarks, Learning and Teams, with the same heading, width and language switch. It used to be a separate page, so moving to or from it reloaded the site and flashed.
- Each graph (the backbone, the datasets graph, each topic and the family tree) is still its own page, as each dataset has its own page under the Datasets tab; its "← All graph categories" link and the Graph item in every page's navigation now lead back to the tab.
- **`/graph/` stays** as a standalone page for search engines and existing links, built from the same code as the tab.
- **Smoother moves between pages:** in browsers that support it, going to or from a separate page (a graph, a dataset page, About) cross-fades instead of flashing white.

## 2026-10-30 — Knowledge Graph laid out like the other sections; no nav flash on a first visit

### Changed

- **The Knowledge Graph page now looks like the other six sections.** It opens with the same intro (logo, title, figures) and heads its content the same way, at the same width, instead of a narrow text page with its own heading. Both pages build the intro from one shared template, so they cannot drift apart.
- **Every page has the search box in its header.** On pages other than the homepage it sends the query to the homepage's paper list (press "/" to focus it).

### Fixed

- **On a first, uncached visit, switching language no longer flashes the Papers tab.** The tab underline started under Papers and moved only after the page script had downloaded; it is now set as soon as the navigation appears.

## 2026-10-29 — The homepage intro is big and centred again, without repeating the figures

### Changed

- **The homepage intro is back to its full, centred form:** logo above a large title, one sentence, and the figures in a ruled row. The sentence no longer repeats the counts that the row shows ("653 papers, 52 toolkits, …"); the figures row now also includes learning resources, which only the sentence used to give. On phones the figures sit in two columns.

### Fixed

- **On the Chinese homepage, the Toolkits, Datasets, Benchmarks and Learning tabs were headed in English.** They are now headed in Chinese.

## 2026-10-29 — Language switch keeps the tab you are on; centred homepage intro

### Fixed

- **Switching language keeps the tab and filters you chose.** The language link carried only the address the page was opened with, so after clicking a tab (Datasets, say) the switch landed on the Papers tab of the other language. It now reads the current address when it is used, including #anchors such as a card in the family tree. All 212 pages and every homepage tab were checked in both languages.
- **A topic in the address (?topic=…) now shows as selected.** The list was filtered, but the topic button did not light up.

### Changed

- **The homepage intro is centred and larger:** logo and title on one row, the summary and the figures (papers, toolkits, datasets, benchmarks, updated) centred beneath them. On phones the logo sits above the title. The list below stays a centred column with left-aligned text.

## 2026-10-29 — No more jumps on tab and language switches; centred section links

### Fixed

- **Switching language no longer flashes the Papers tab.** A page opened on another tab (which is what the language switch does) painted the Papers list first and jumped to the right tab once the page script had run. The tab is now applied before the first paint.
- **Switching tabs no longer moves the page.** Hiding the intro on every tab but Papers made each switch jump the page by the intro's height; the intro now stays on every tab.
- **The header no longer shifts sideways** between the homepage and the other pages: it has the same width everywhere (it was wider on the homepage only).

### Changed

- **The section links (Papers … Graph) are centred in their own row** instead of starting at the left edge.

## 2026-10-29 — Authors and citations for three more papers

### Added

- **EFMCT, SR4ZCT and the multi-stage parallel-beam artifact-reduction paper now have their authors and citations in the knowledge graph** (10 in-library citation links). OpenAlex had not indexed them when the graph data was last fetched. Their authors' split OpenAlex identities (Jiayang Shi; K. Joost Batenburg, listed under two spellings) are merged on the same evidence rule as the others. Five papers remain without OpenAlex records: three from CVPR 2026, one from ICLR 2026 and one unpublished manuscript.

## 2026-10-29 — One year rule for papers, checked weekly against Crossref

### Fixed

- **24 paper years now follow one rule.** A journal article is dated by the issue it appears in, as a bibliography cites it; online-first or early-access papers use the year they went online until they have an issue; conference papers use the conference year. This is what 507 of the 533 DOI-linked papers already did. The 24 that did not, mostly IEEE articles dated by their early-access year, now carry their issue or conference year: for example Momentum-Net is TPAMI 2023 (early access 2020), and eight papers listed as 2025 appeared in 2026.
- **The ADMM monograph** (Boyd et al.) linked the 2010 book edition while naming the journal; it now links the journal article (Foundations and Trends in Machine Learning 3(1), 2011).

### Added

- **A weekly Crossref read-back** (`scripts/check_years.py`) checks every paper's year and title against its DOI and runs with the weekly link check, so an arXiv link upgraded to a DOI without reading the record back is caught within a week.

## 2026-10-29 — Knowledge graph: one node per person, team leads pinned by identity

### Fixed

- **Authors split across several OpenAlex identities are now one node.** OpenAlex had split, for example, Jiliu Zhou, Cynthia McCollough, Yang Chen and Qiegen Liu across several author ids, so their papers were divided between duplicate nodes. A new file, `data/graph/author_overrides.yaml`, merges 43 such ids into 56 people. An id is merged only on evidence, recorded beside it: the same ORCID, at least three shared co-authors in the library, or the same institution plus a shared co-author.
- **Team leads are linked by identity, not by name.** Every author named like a team's lead used to get a "leads" edge, so five different "Yang Chen" records all led the Southeast University team, one of them a power-grid engineer's profile. Each team's lead is now pinned to a verified OpenAlex id; LLNL's Hyojin Kim, for instance, now links to the LLNL profile instead of one that OpenAlex mixes with an ophthalmologist.

## 2026-10-29 — Data and graph corrections: a real CBCT dataset, topic fixes, the 2016 Mayo challenge data, editorial lineage links

### Fixed

- **"Cone-Beam CT (CBCT) Head & Neck" is replaced.** It promised paired planning CT and on-board CBCT, but linked TCIA's Head-Neck-Cetuximab collection, which has no CBCT at all. Its place is taken by **Pancreatic-CT-CBCT-SEG** (TCIA, CC BY 4.0): 40 patients, each with a planning CT and two CBCT scans and organ-at-risk contours on both. The old page `/datasets/cbct-head-and-neck/` is gone.
- **18 learned methods left "Classical & Iterative Reconstruction"**, a topic described as hand-crafted regularisers. Unrolled networks (FISTA-Net, Momentum-Net, iRadonMAP and others), learned filters and regularisers, and diffusion priors inside iterative loops now sit under their method topics; the topic has 80 papers.
- **The 2016 Mayo challenge data is its own dataset.** 29 papers from 2017 onward say they used "the 2016 AAPM–Mayo Low Dose CT Grand Challenge" data, but the graph credited them with TCIA's LDCT-and-Projection-data, a later collection (published December 2020) that holds only 13 of the challenge's cases. A new dataset row, **2016 Low Dose CT Grand Challenge data**, links the complete 30-case re-release, and those usage links now point at it. Two papers that did use the TCIA library keep it.

### Changed

- **New topic "Related: Beyond Reconstruction"** (25 papers): CT foundation, analysis and generation models (Merlin, CT-CLIP, MAISI, GenerateCT…), all-in-one restoration models trained across imaging modalities, an MRI method (Deep ADMM-Net), and general networks that reconstruction work builds on (CycleGAN, Noise2Noise, MSD-Net). They stay in the list for context, last and without a topic page, and no longer swell "Other Topics" (now 54). MAINTENANCE.md now states the scope rule and what "classical" means.
- **The family tree says what its links mean.** Only 4 of its 31 links are citations, where the later paper cites the earlier one; the rest are the curators' reading of the field. Citation links are now drawn solid and the others dashed, with a legend that counts each.

## 2026-10-29 — Homepage layout: compact header, topic sidebar, sticky filters, year headings

### Changed

- **The list starts higher.** The opening block (logo, title, summary and figures) was about 600 px tall, so the first paper sat at y = 974 on a laptop and below the fold on a phone. It is now one compact block: the first paper appears at about y = 500 on a laptop. On phones the row of figures is hidden, since the summary above it already gives every count.
- **Topic sidebar on wide screens.** From 1080 px wide, the 17 topics sit in a column beside the list instead of four or five rows of chips above it, and the column stays in view while you scroll. The homepage also uses more of a wide screen (up to 1280 px).
- **Filters stay in reach.** On desktop, the filter bar (status, has-code, year, sort, result count) stays pinned under the header while you scroll the list.
- **The opening block shows on the Papers tab only.** Other tabs open straight on their table.

### Added

- **Year headings in the paper list**, each with its count, whenever the list is in year order. They are real headings, so screen-reader users can jump from year to year. They are left out when the list is sorted by title or ranked by a search.

## 2026-10-29 — Lighter homepage, licence notices for the graph libraries, weekly link check

### Changed

- **Homepage is about a quarter lighter** (1.33 MB → 1.02 MB; 308 → 228 KB compressed). Each paper's one-line summary was stored twice in the page; it is now stored once and read back by the page script. The structured-data list of all papers is gone: every item pointed off-site, no search feature used it, and it was a third copy of every title. `data.json` is unchanged.
- **IndexNow pings only changed pages.** Each deploy used to send search engines all 210 URLs; it now sends only the pages whose content changed since the previous deploy.

### Added

- **Licence notices for sigma.js and graphology.** The MIT licence of each vendored graph library now heads the copy the site serves, and the licence files sit beside the libraries in the repository.
- **Weekly link check.** Every URL in the data (papers, toolkits, datasets, benchmarks, learning resources and teams) is checked every Monday; a broken link opens an issue.

## 2026-10-29 — Site fixes: readable dark mode, wrapping, emphasis, accessibility, /topics/

### Fixed

- **Dark mode:** the "code" link next to every paper with code was white on light indigo (2.49:1); it now uses dark text (7.45:1). A new `--on-accent` colour token carries the choice for both themes.
- **Changelog on phones:** inline `code` was `nowrap`, so long file paths widened the page to 560 px on a 375 px screen and the phone zoomed the whole page out. Inline code now wraps where it has to.
- **Licence column:** licences used the numeric column style, which never wraps. On phones a long licence was cut off, and on wide screens it made the Licence column wider than Notes. It now wraps (Toolkits and Datasets).
- **Emphasis renders:** `*text*` and `_text_` were shown literally (e.g. `*why*`, `_preprint_`). The build's and the browser's markdown renderers now both support emphasis, with identical word-edge rules so `snake_case` names and URLs are left alone.
- **Legends describe the site:** the Papers legend still described the old README ("within each topic", "in italics"); the Datasets legend referred to a "Data" column the site does not have. Both are rewritten (EN and ZH).
- **Accessibility (axe-core, now 0 violations on the homepage, About, topics index, lineage and changelog pages):** paper titles no longer share one ARIA label, which had made a screen reader announce all 653 the same; the tab list holds only tabs (the drawer title and the Graph/GitHub links sit beside it); the search box is a combobox; the logo and GitHub links have names on phones, where their text is hidden; the lineage canvas has a heading for its cards.
- **Lineage canvas:** it opened at about 12% scale (card text ~2 px). It now opens at a readable scale on the root card, and a double-click still shows the whole tree. A plain mouse wheel scrolls the page instead of being trapped by the canvas; Ctrl/⌘ + wheel or a pinch zooms.
- **Topic graph pages** each have their own meta description (all 17 shared one).

### Added

- **`/topics/`** (and `/zh/topics/`) lists every topic page with its paper count and one-line description; it used to be a 404. The "Topic" breadcrumb on each topic page links to it.
- `tests/test_seo.js` checks that every sitemap page has a unique description within its language and that `/topics/` links every topic page.

## 2026-10-29 — Deploys wait for validation; cache-busted assets; a guarded last_updated

### Changed

- **The website is only updated after `validate` passes.** `deploy.yml` used to trigger on every push in parallel with `validate.yml`, so a push that failed validation (a stale README, a commit by another account, the jsdom suite) still went live. It now runs on `workflow_run` after `validate` succeeds on a push to `main`, and builds the exact commit validate checked. Manual deploys from the Actions tab still work.
- **Every page's stylesheet and scripts carry a content hash** (`styles.css?v=…`, `app.js?v=…`, …), as the graph and lineage assets already did. GitHub Pages caches files for ten minutes, so without it a visitor could get the new page with the previous deploy's script. `tests/test_seo.js` fails on any unversioned reference.
- **Sitemap `<lastmod>` is the content date** (`data/meta.yaml` `last_updated`), not the build date, so a rebuild that changes no data no longer marks all 208 pages as modified.

### Added

- `scripts/check_last_updated.py`, run by `validate`: it fails when `data/` changed after `last_updated`, the one hand-set date that the homepage, both READMEs, the JSON-LD, `llms.txt` and the sitemap all read. The commit's own date or its Asia/Shanghai date is accepted, so a late-evening commit in either timezone does not fail.
- MAINTENANCE.md: the repository map covers the sharded papers and blurbs, the graph, teams, topics, guides and lineages; the CI section lists what `validate` now checks; and **"Checklist: adding one paper"** lists every file a new paper touches — both blurb files, `last_updated`, the OpenAlex step (which reads from GitHub, so it is a second commit) and the hand-written count in a lineage's description. SITE.md documents the deploy chain, cache-busting and sitemap dates.

## 2026-10-29 — Corrected records found by an outside review

### Fixed

- **Datasets, benchmarks and learning.** *Foundations of Image Science* linked a DOI that resolves to a different Wiley book (Spall, *Introduction to Stochastic Search and Optimization*); it now links the Wiley page for Barrett & Myers. **CT-RATE** linked Zenodo 6406114, which is RAD-ChestCT; it now links the Hugging Face dataset, with its licence (CC BY-NC-SA 4.0). **2DeteCT** linked Zenodo 6984866, a medical case report; it now links the dataset's *Scientific Data* descriptor. **STOIC 2021** linked an IDC page that lands on the collection index, and gave 10,735 scans and CC BY-NC 3.0; the public release is 2,000 scans under CC BY-NC 4.0 on AWS Open Data. The **AAPM 2016 Low-Dose CT Grand Challenge** note (and the low-dose guide's FAQ) claimed a "quarter-dose / 10% / 5% protocol"; the challenge used quarter-dose data only, 30 abdominal cases (10 training, 20 test). The **SPARE Challenge** is dated 2018, not 2024.
- **Papers.** *Learned denoising with simulated and experimental low-dose CT data* is Sci Rep 2025 (online 2025-12-04), not 2026, and its code link pointed at a repository that does not exist, so it is removed. DDDM now links its IEEE SPL article instead of the TechRxiv preprint. Three entries carry the titles and year of their published versions (same authors as the preprints): the MedIA survey on diffusion models (2023), ProCT (*Universal Pre-training for Generalizable Incomplete-View CT Reconstruction*) and the 4D-CBCT Gaussian paper (*Dynamic Cone Beam CT Reconstruction via Spatiotemporal Gaussian Neural Representation*). Three code links follow renamed repositories (DiffusionMBIR, MAGIC, SparseViewCT-TCI), and three venues read "TRPMS" like the other sixteen.
- **Chinese homepage.** The hero sentence on /zh/ opened with the English tagline; the `{tagline}` token is now filled per language, and the DOM suite checks it.

## 2026-10-28 — 4D-Lung dataset

### Added

- **4D-Lung** (TCIA, CC BY 3.0): 4D fan-beam CT and 4D cone-beam CT of 20 lung-cancer patients during chemoradiotherapy, with contours; images only, no raw projections. PRIOR, which trains and tests on it, gets a verified dataset-usage link. Datasets 79 → 80.

## 2026-10-27 — Three papers added, three withdrawn after an arXiv audit

### Added

- Three papers by Jiayang Shi et al.: **EFMCT** (MICCAI 2026), **Multi-stage deep learning artifact reduction for parallel-beam CT** (J. Synchrotron Radiat. 2025) and **SR4ZCT** (MLMI 2023), with six verified dataset-usage links.

### Removed

- Three entries were withdrawn after an audit of the arXiv-only papers: `baggagect`, `temporal-ct-per-bundle` and `care-ct-foundation` (the last was a scope exception with no published paper). The list is back at 653 papers.

### Fixed

- Audit follow-ups: one paper's venue and year set to TMI 2026; code links added for two papers; notes on two entries describe their repositories' current state.

## 2026-10-26 — Published venues for 11 former preprints; 13 dataset-usage links

### Changed

- **11 papers listed as preprints now carry their published venue**, read from the DOI record: PMB 2026, Off-Grid Workshop 2026, Fully3D 2025, BMVC 2026, NeurIPS 2025, TMI 2026, MICCAI 2025, CVPR 2026, MIDL 2025, WACV 2025 and ECCV 2024, with years set to the published volume.

### Added

- **13 hand-verified dataset-usage links** in the knowledge graph, in five batches (33 → 46), each quoting the paper's own experiments section.

## 2026-10-25 — Team sweeps complete; graph data refreshed

### Added

- **41 papers from the last six groups in the Teams directory** (team sweeps 15–20), plus GeoAtt corrected to its actual paper and a CNN-inverse card in the family tree. The list grows from 611 to 653 papers.
- **Graph data refreshed** for the 116 papers added since 22 October: their OpenAlex authors and 1,110 more in-library citation links.

### Fixed

- The interior-tomography paper's year: 2022 (PMB, from its DOI), not 2025.

## 2026-10-24 — Team sweeps: 65 papers from the research groups

### Added

- **65 papers from the groups in the Teams directory** (team sweeps 3–14): JHU 6, Fessler (Michigan) 4, Mayo Clinic 23, UW–Madison 5, Purdue 2, LLNL 1, Argonne 2, FAU Erlangen 6, Cambridge 4, CWI 4, Antwerp 2 and KTH 6. The list grows from 546 to 611 papers.

## 2026-10-24 — Graph index folds lineages into Overview

### Changed

- **The /graph/ index now has two sections instead of three.** The curated lineage trees used to sit under their own "Curated lineages" heading with a single card, which made the page look fragmented. They now live in the Overview row next to the team backbone and the datasets cards, in the same reading order; "By topic" stays its own section, since 17 topic cards would drown the three overview cards. The index intro now mentions the lineage trees too.

## 2026-10-24 — Chinese graph topic labels, and the test gate closes

### Fixed

- **Chinese graph pages show Chinese topic names now.** The graph was built from a payload that never got the topic-name translation, so every topic node on /zh/graph/ rendered in English while the index cards next to it were Chinese. Topic names are now translated in the payload itself, and the build fails if a translated slice's topic node lacks its translated label.
- **A syntax error in a page script now fails the build.** The site's own scripts were never executed by CI, so a broken app.js / graph.js / lineage.js shipped green. The build now runs `node --check` over all six page scripts, which bites in both workflows because both run the build.
- **The rendered-pages test now covers the lineage tree, a graph slice per language, and the drawer.** It asserts the pointer-capture rule directly (pointerdown alone must not capture, a real pan still must), that a clean tap's click reaches its card link, that the graph fallback list stays in charge with the right language's topic label, and that the drawer opens and closes. Wiring it into CI needs a workflow-file change, which the repo's app connection cannot push — the patch is handed over separately.

## 2026-10-24 — Sub-page nav marks the current section

### Fixed

- **Every sub-page's nav now underlines the section you are in, like the homepage tabs do.** The sub-page nav was plain links with no current-state at all, so on /graph/ (and every dataset, benchmark, guide and topic page) no tab showed the underline — the Knowledge Graph entry looked broken next to the six homepage tabs. Pages built from the shared template now mark their own section (graph, datasets, benchmarks, guides under Learning, topics under Papers); pages with no section (changelog, about, contact, privacy) honestly mark none. The sub-page nav also gains the missing Teams link, so it finally lists the same seven sections as the homepage. The SEO checks assert the marking on every sitemap page.

## 2026-10-24 — Toolkits tab groups by category, stars within each group

### Changed

- **The toolkits tab is now grouped by category, with stars deciding the order inside each group.** It used to be one flat list sorted by stars, so general-purpose giants (MONAI, 3D Slicer, pydicom) sat on top and CT-specific tools were buried far below, and the Stars column scrolled off-screen on phones, which made the order look arbitrary. The nine groups are the sections the data file already used (reconstruction engines, differentiable / learning, simulation & physics, I/O frameworks, classical / statistical, reference implementations, data augmentation & simulation, platforms & viewers, operators / physics / synchrotron). The star snapshot was also refreshed to today; ESRF's pyHST2 still shows no count because its GitLab project is not publicly measurable from here.

## 2026-10-24 — Lineage tree card links are clickable

### Fixed

- **Links on lineage tree cards (title, Paper, Code) now open.** The canvas controller captured the pointer on every press, which retargets the following click to the canvas itself in Chrome, so no card link could ever be clicked — the reading-list links below the canvas were unaffected, which is why this went unnoticed. Capture now engages only once a gesture is really a drag (or a second finger joins for a pinch), and the decorative edge strokes no longer intercept pointer events, so taps and clicks reach the link underneath. Drag-pan click suppression is unchanged. The viewport fit is also hardened: it refuses a degenerate measurement (script running before the stylesheet lays the page out) and refits once the document has loaded, closing the race that could leave the tree collapsed off-view on a slow connection.

## 2026-10-24 — Language switcher stays on the page

### Fixed

- **The 中文/EN switcher now switches the page you are on.** The switcher links were built once per language from the language root, so from every subpage — graph pages and the lineage tree, changelog, topic pages, dataset and guide pages, the standalone pages — switching language landed on the other language's homepage instead of the same page in the other language. The switcher is now generated per page, aimed at the page's own hreflang twin, and the SEO checks assert the target on every page in the sitemap.

## 2026-10-23 — Curated lineages: the family tree on one canvas

### Changed

- **The first curated lineage is now a forking family tree on one pan/zoom canvas.** The lineage page (`/graph/lineage/fbp-to-foundation/`) no longer draws its story as a vertical chain: the canvas carries a hand-curated tree of 29 papers plus two branch group boxes (representations, foundation models), forking from the analytic root FDK through total variation, plug-and-play priors, dual-domain networks, implicit and explicit representations, and generative priors, into foundation models. The layout is computed at build time — positioned cards, orthogonal connectors, and a short label naming each step — and the canvas pans and zooms (drag, scroll wheel, pinch, keyboard), opens fitted to the whole tree, and deep-links to a card via `#<paper-id>`. The curated long-form text moved below the canvas into a reading list in depth-first order, so the page's full text never depends on the canvas. `data/lineages.yaml` now stores the tree itself (single-parent links, canvas labels, group boxes) and the build validates it as a tree: exactly one root, no cycles or orphans, years non-decreasing along every root path. The graph index card counts paper milestones only ("29 milestones · 1984–2026").

## 2026-10-23 — Curated lineages: from FBP to foundation models

### Added

- **A new page type under the knowledge graph: curated lineages** (`/graph/lineage/fbp-to-foundation/`, Chinese edition `/zh/graph/lineage/fbp-to-foundation/`). A lineage is a short, hand-picked chain of papers read as one story, rendered as a vertical timeline of cards: every step carries a curator's note saying why it is a milestone, and every link between steps a written explanation of what the previous step could not do and what idea came next. The first lineage, *From FBP to Foundation Models*, follows eleven papers from FDK (1984) to TAMP (2026) and traces a single thread — where the prior lives: in a fixed filter, a hand-written sparsity assumption, a plug-in denoiser, a learned network, a generative diffusion model, and finally a pretrained foundation model. The chains live in a new data file, `data/lineages.yaml`, and the build validates them like the other curated sections: every referenced paper must exist in the directory, both languages must be complete, and the chain must run in chronological order — while the cards themselves take their titles, years, venues and links from the paper entries, so an entry correction reaches the card automatically. The graph index gains a "Curated lineages" section linking each lineage page. Unlike the graph's category pages, a lineage page is static HTML end to end: no slice data, no JavaScript, nothing to fail blank.

## 2026-10-22 — README: Knowledge Graph section

### Added

- **Both READMEs now link to the knowledge graph.** The graph has been live on the website since it launched, but the GitHub front page never mentioned it: the quick-navigation line and the section list both stopped at Research Teams. A Knowledge Graph section now follows Research Teams in `README.md` and `README.zh-CN.md` — generated by `scripts/build.py` from new `graphHeading`/`graphBody` readme strings — linking to the categorized graph index at computedtomography.org/graph/ (Chinese: /zh/graph/), and the navigation line gains the same link.

## 2026-10-22 — Knowledge Graph: split into small per-category graphs

### Changed

- **The single graph page is replaced by an index and one small graph per category.** The 1,004-node page asked every reader's browser to load and draw the whole graph at once, and on ordinary hardware it was too big and too slow to use. `/graph/` is now an index of categories: a team backbone (92 nodes: teams, topics, toolkits, guides), dataset relations (138 nodes: every dataset and benchmark plus the papers that use them), and one graph per topic (at most 250 nodes each). Each category page loads only its own slice — its nodes, edges and precomputed positions in a single small file (5–76 KB) generated at build time by a new step (`scripts/graph_slices.py`) — and keeps the same detail panel, neighbour highlighting and search. The full-graph mode is removed, and the monolithic `graph.json` with it: the category split is the filter now.

## 2026-10-22 — Knowledge Graph: precomputed layout, one fast renderer

### Changed

- **The graph page is now laid out at build time and drawn by a single WebGL renderer.** Node positions are computed offline by a new build step (`scripts/graph_layout.py`, a Fruchterman–Reingold layout with Barnes–Hut repulsion) and shipped inside `graph.json`; the browser no longer runs any force simulation. Rendering moves to the vendored sigma.js + graphology (batched WebGL programs), replacing both earlier views: the Cytoscape 2D view, which re-ran its cose layout on every interaction, and the 3d-force-graph 3D view, whose per-object three.js rendering lagged at this graph's size — switching between the two also cost a full-page reload and discarded the reader's place. The interaction model is unchanged — backbone first, click to expand, ego view, search, type/topic/region filters, full-graph mode, the same detail panel — it is simply fast now, and labels follow the zoom level instead of overlapping at every distance.

## 2026-10-22 — Knowledge Graph: a 3D view

### Added

- **The graph page gains a 3D view** (`/graph/`, Chinese edition `/zh/graph/`), rendered with the vendored 3d-force-graph library. It shows the same `graph.json` and keeps the same interaction model — team/topic/toolkit backbone, click to expand a node's neighbourhood, search flies the camera to a node, type/topic/region filters, full-graph mode — in a scene the reader can rotate, zoom and drag. A 2D/3D toggle in the toolbar switches back to the Cytoscape view (the choice is remembered); where WebGL or the vendor files are unavailable the 2D view serves the page as before. To keep the scene readable, permanent labels are limited to teams, topics and high-degree hubs and always show the full text; every other node is named by its hover tooltip.

## 2026-10-22 — Knowledge Graph: how everything in the directory connects

### Added

- **A Knowledge Graph page on the website (`/graph/`, Chinese edition `/zh/graph/`).** Every entry in the directory and the relations between them — 1,004 nodes and 6,603 edges at launch. The graph is generated at build time from the same data as the rest of the site (`graph.json`), so it can never drift out of step with the directory. It opens on a backbone of the 20 teams, 17 topics and 52 toolkits; selecting any node expands its neighbourhood, and search, type/topic/region filters and a full-graph mode are provided.
- **Authorship and citation relations, from a new graph-side data set (`data/graph/`).** Author lists and reference lists were fetched from OpenAlex for all 537 papers: 531 matched (413 by DOI, 116 by arXiv id, 2 by title), giving 3,341 citation pairs where both papers are in the library. These live only in the graph data — the library entries themselves are unchanged and still carry no authors field. Author nodes are limited to authors with at least three papers in the library plus the 20 teams' PIs (189 authors); a PI is linked to their team only on an exact name match (19 of 20 teams). Venues with at least two papers in the library (59) are nodes too.
- The build validates the graph like the other sections: every paper id referenced from `data/graph/` must exist, citation pairs must be new and acyclic of self-loops, and the generated graph's node counts must reconcile with the directory tables.

## 2026-10-20 — Research Teams: a directory of 20 CT reconstruction groups

### Added

- **A Teams tab on the website, backed by a new data file (`data/teams.yaml`).** Twenty research groups and labs whose papers, software or data appear in this directory — nine in North America, seven in Europe, four in Asia — each with its institution, principal investigators, research focus, a short factual introduction (in English and Chinese) and links to the works of theirs already in the list. The build now validates the section like the other tables: every referenced paper id, toolkit, dataset and benchmark must resolve, and every focus tag must be a topic id.
- The README gains a **Research Teams** section pointing at the tab; the five-cell stats strip is unchanged.

## 2026-10-18 — Chinese notes for the Apple / Play-Doh / coral datasets and PFITRE

### Fixed

- The three datasets and one toolkit added in `2f27bbb` (Apple CT simulated,
  Play-Doh + stones, deep-sea bamboo corals, PFITRE) shipped with English notes
  only, so the Chinese site rendered them in English — the build reported
  `4 of 173 table notes still fall back to English`. All four now carry Chinese
  notes; the count is back to `0 of 173`.

## 2026-10-17 — Chinese notes for the 35 new datasets

### Fixed

- The 35 dataset entries added on 2026-10-16 (26 from Zenodo, 9 from FIPS) came
  with English notes only, so the Chinese site fell back to English for every
  one of them — the build said `35 of 169 table notes still fall back to
  English`. All 35 now carry Chinese notes and the count is back to `0 of 169`;
  the Chinese dataset list is Chinese end to end again.

## 2026-10-16 — The authorship rule is enforced in CI

### Added

- **`validate` fails when a pushed commit is attributed to an account other
  than `cslht11`.** GitHub attributes a commit by the email on it, and the
  contributor graph counts the default branch only — so a single commit bearing
  another account's address becomes a permanent second "author", which is why
  this repository had to be rebuilt on 2026-10-12.

- `hooks/pre-push` already enforces this locally, and deliberately checks the
  commits themselves rather than `user.email`. But a hook in `hooks/` is not
  enabled until someone runs `scripts/install-hooks.sh`, so **a fresh clone
  starts with no gate at all** — which is how a batch of commits signed with an
  unapproved address reached `main` on 2026-10-15. Doing it in CI closes that gap:
  it cannot be skipped, and it leaves a record in the run.

- `actions/checkout` now uses `fetch-depth: 0`, so the check walks the pushed
  range instead of only the tip.

### Fixed

- The check accepts **two** addresses, not one:
  `cslht11@users.noreply.github.com` (a local commit) and `heitieya@163.com`
  (a commit made through the GitHub Contents API — a connector push; GitHub
  signs those with the account's *primary* email, and the endpoint has no author
  parameter, so the address is not the caller's to choose). The first draft
  pinned the noreply address alone, which would have failed every
  connector-authored push while still passing locally-made ones. The rule is
  "authored by cslht11", not "one exact string"; `MAINTENANCE.md` now spells
  this out in a table, with the reason each address is legitimate.

## 2026-10-16 — Homepage links to the dataset, benchmark and guide pages

### Changed

- In the homepage **Datasets** and **Benchmarks** tabs, the name of each of the
  21 datasets and 11 benchmarks that has a page of its own now links to that
  page (`/datasets/<slug>/`, `/benchmarks/<slug>/`; `/zh/...` on the Chinese
  homepage). The official page is still one click away as a separate
  `[official]` link beside the name. Entries without a page are unchanged.
- The **Learning** tab opens with a small **Guides** group listing the three
  guides, with a link to the `/guides/` index.
- `tests/test_seo.js` now checks that the homepage links exactly these pages
  (every dataset and benchmark page, the three guides and `/guides/`) and that
  each link resolves to a built page; `tests/test_site_dom.js` checks the
  rendered tabs.

### Fixed

- The "updated" date in the site footer is now the date in Asia/Shanghai
  rather than the build server's UTC date, so a build early in the morning no
  longer shows yesterday.

## 2026-10-16 — Dataset and benchmark pages, and three guides

### Added

- **`/datasets/<slug>/` and `/benchmarks/<slug>/`** (English and Chinese) for
  the 21 datasets and 11 benchmarks in the directory with real content: a
  description, an official link, and at least one topic page or paper in the
  directory that uses them. Each page shows the data the entry ships
  (projection and/or image, as its note states), modality, tasks, the
  dataset's own licence, official links and DOI where the record has one, the
  paper that describes it, the papers in the directory that name or link it,
  its topic pages, related entries and guides. Each has its own title,
  description, canonical URL, hreflang alternates, a `BreadcrumbList` and a
  schema.org `Dataset` block built from the same record as the visible page.
  The other 28 entries, mostly segmentation and detection collections with no
  reconstruction topic or paper in the directory yet, stay in the directory
  tables; `build_site.py` prints each one it skips and why. Which entries get
  a page, their URL slugs and the aliases used to find the papers that use
  them live in the new `data/resources.yaml`.
- **`/datasets/`**, an index of every dataset and benchmark page.
- **Three guides under `/guides/`**, with a `/guides/` index:
  [sparse-view CT reconstruction](https://computedtomography.org/guides/sparse-view-ct-reconstruction/),
  [low-dose CT denoising](https://computedtomography.org/guides/low-dose-ct-denoising/) and
  [how to choose a CT reconstruction dataset](https://computedtomography.org/guides/choosing-a-ct-reconstruction-dataset/).
  Each opens with the answer, compares the options in tables generated from
  the directory (method families, datasets, benchmarks, toolkits, start-here
  papers), shows a last-updated date and ends with a short FAQ whose
  `FAQPage` JSON-LD is built from the visible text. Prose lives in
  `data/guides.yaml`; every count in it is filled from the live data.
- Topic pages link the dataset and benchmark pages they list (the official
  site stays one click away) and the guides that cover them; the About page
  links `/datasets/`, `/guides/` and each guide. All new pages are in
  `sitemap.xml` and `llms.txt`. The homepage is unchanged.
- `build_site.py` fails if a new page lacks its canonical, hreflang,
  breadcrumb or JSON-LD, is missing from the sitemap, has no inbound link, or
  if a guide links a page that is not generated. `tests/test_seo.js` also
  checks that each `Dataset` block matches the visible name, description,
  licence, DOI and citation, and that each guide's FAQ and last-updated date
  match its JSON-LD.

### Fixed

- A paper title that starts with its abbreviation followed by a comma
  (LoDoPaB-CT) no longer renders as "LoDoPaB-CT: , a benchmark …" on topic
  pages.

## 2026-10-16 — A changelog page, and the homepage described as a data catalog

### Added

- **`/changelog/` and `/zh/changelog/`**, generated from `CHANGELOG.md` on every
  build by `scripts/changelog.py`: every dated entry, newest first (entries
  that share a date keep their order in the file). The Chinese edition shows
  each entry in Chinese, read from `CHANGELOG.zh-CN.md` and matched to its
  English original by date and title; an entry with no translation yet is
  shown in English, marked `lang="en"`, and the page says so. Each edition has
  its own title, description, canonical URL, hreflang alternates and a
  `BreadcrumbList`; both are in `sitemap.xml` and `llms.txt`, and are linked
  from the About page and the footer. The build fails on an undated `##`
  heading in `CHANGELOG.md`, or on a date more than a day ahead of the build.
- **A `DataCatalog` block in the homepage JSON-LD** (English and Chinese),
  beside the existing Organization, WebSite and ItemList. It names the three
  tables the homepage shows — papers, datasets, benchmarks — with counts filled
  from the live data, `dateModified` from `last_updated` in `data/meta.yaml`,
  and the Organization as creator and publisher. `build_site.py` refuses to
  write a catalog whose counts or date disagree with `data.json`.
- `tests/test_seo.js` checks both, with no packages, and runs in
  `validate.yml`.

## 2026-10-15 — Topic pages for every topic, and an FAQ on the About page

Merged as #2 (squash `3459829`).

### Added

- **`/topics/<id>/` and `/zh/topics/<id>/`** — a hub page for each of the 16
  topics in `data/meta.yaml` (all but `other`), in English and Chinese. Each
  carries a hand-written introduction, a short "start here" reading list chosen
  by the maintainers, the topic's 30 newest papers, the related datasets,
  benchmarks and toolkits, and links to the sibling topics. The editorial text
  lives in the new `data/topics.yaml`; the paper table, counts and related
  resources are generated, so they cannot go stale. Every page has its own
  canonical URL, `hreflang` alternates (en, zh-Hans, x-default), a
  `BreadcrumbList` and a `CollectionPage` block, and is in `sitemap.xml` and
  `llms.txt`.
- **About page (English and Chinese): "Browse by topic" and a six-question
  FAQ** — which datasets suit sparse-view CT, which toolkits are used for
  low-dose CT, how entries are verified, how often the list is updated, how to
  cite it, and how to suggest a paper or report a mistake. The `FAQPage`
  JSON-LD is generated from the visible FAQ text, so the two cannot disagree.
- `build_site.py` checks that every `start` id and `also` name in
  `data/topics.yaml` exists, that each topic page carries its canonical,
  hreflang, JSON-LD and sitemap entry, and that the About page links every
  topic page.

## 2026-10-15 — Ownership verified with Google Search Console and Bing Webmaster Tools

### Added

- `google_site_verification` and `bing_site_verification` in
  `site.config.yml`. `build_site.py` emits them as the
  `google-site-verification` and `msvalidate.01` meta tags in the homepage
  `<head>` (English and Chinese). Both services re-check the tag, so removing
  either un-verifies the site; the config comments say so.

## 2026-10-15 — llms.txt, and IndexNow pings after each deploy

Merged as #1 (squash `6736652`). No change to existing pages, styles or data.

### Added

- **`/llms.txt`**, a plain-Markdown map of the site for AI answer engines (the
  llmstxt.org proposal): what the list covers, links to both editions, the
  About and Contact pages and both `data.json` exports, and every topic with
  its paper count. Counts and topics come from the same payload as the page,
  so it cannot go stale. Cheap to ship; whether anything reads it is unproven.
- **IndexNow.** `indexnow_key` in `site.config.yml`; the build writes the key
  file `site/<key>.txt` at the site root, and `deploy.yml` gained a job that,
  after each deploy, posts every URL in `sitemap.xml` to `api.indexnow.org`
  (Bing, Yandex and the other IndexNow engines). It is best effort — a failed
  ping never fails the deploy. Google does not use IndexNow; it reads the
  sitemap submitted in Search Console.

## 2026-10-15 — Clean-up after the blurb work

### Removed

- `TODO-summaries.md` — the checklist of papers still lacking a blurb. Coverage
  reached 401/401 in both languages, so the file only invited work that no
  longer existed.

### Fixed

- `tests/test_site_dom.js` asserted that at least one paper had **no** blurb, to
  prove such a title stays inert. That premise expired the moment coverage hit
  100%, quietly turning the assertion into a permanent false failure. It now
  checks what actually has to hold — `has-blurb` and `data-blurb` agree, so a
  title without a blurb can never become hoverable.

## 2026-10-15 — README is a landing page; the full lists live on the website

### Changed

- The READMEs keep their structure — header, stats strip, Papers, Toolkits,
  Datasets, Benchmarks, Learning, Contact, License — but no longer expand the
  entries one by one. The Papers section is a topic grid whose cells link to
  the website with that topic already selected; the other four sections each
  link to their site tab. Entry notes and the dataset legend still render on
  the site, which is the full listing.
- `scripts/build.py` no longer contains the per-entry renderers
  (`render_papers`, `render_toolkits`, `render_datasets`, `render_benchmarks`,
  `render_learning`); the i18n keys only those renderers used are removed.

## 2026-10-15 — Stats show the last-updated date, not the paper-year span

### Changed

- The README stats strip, the site stats row and the coverage sentences now
  show "Updated 2026-10-15" (from the new `last_updated` field in
  `data/meta.yaml`) instead of the paper-year span "1917–2026", so a visitor
  can tell at a glance whether the list is still maintained. Bump
  `last_updated` whenever content changes; `scripts/build.py --check` fails
  if it is missing or not a YYYY-MM-DD date.

## 2026-10-14 — Bilingual hover blurbs, and corrections from an outside review

### Added

- **A paper title explains itself on hover.** The title used to be an `<a>` to the
  same URL as the `paper` link beside it, so clicking either went to the same
  place. It is plain text now, and papers we hold a blurb for show one in a card
  on hover, tap or keyboard focus. No second page — the links below are the way
  out. Papers without a blurb stay inert, and a `title=` attribute keeps a
  fallback for readers with JavaScript off.
- `data/summaries.yaml` — one-paragraph blurbs for **256 of 399 papers**, each
  built from **verbatim sentences** of the official abstract (the condense step
  chooses sentences, it never rewrites), so a blurb can be incomplete but never
  invented. Fetched in two passes: arXiv by id (158/158), Crossref by DOI (47
  of 237 — most publishers hand Crossref no abstract), then arXiv by title
  behind a ≥0.90 similarity gate (+51).
- `scripts/oneoff/fetch_summaries.py` and `fetch_summaries_by_title.py`, both
  rate-limited and cache-backed (`--offline` re-derives from the cache).
- **The blurbs are bilingual.** `data/summaries.zh.yaml` carries the Chinese
  wording for all 256, so the Chinese site shows Chinese and the English site
  shows English. They live in their own file rather than inside
  `data/i18n/zh.yaml`, which is a curated overlay that a few hundred
  machine-length entries would swamp; `scripts/export_site_data.py` picks the
  file matching the language being built and falls back to English for anything
  untranslated, so a gap shows up as visible English rather than an empty card.
- `scripts/oneoff/translate_summaries.py` — applies a batch of translations and
  reports what is still missing (`--status`).
- `TODO-summaries.md` — the 143 papers still without a blurb, with a short
  how-to. Nothing is wrong with them; they simply show no card.

### Fixed

An outside review of the site turned up a batch of real errors. Each was
re-checked against a primary source before being applied:

- **Eight papers filed as preprints had already been published**: CTO (ECCV
  2026), NAB-GS (MICCAI 2026), PMF-STGR (PMB 70(16):165011), DREME-adapt (Med
  Phys 52(11):e70119), the accelerated-INR paper (ISBI 2025), EAGLE (J. Med.
  Imaging 12(1):014001), DDDM (IEEE SPL 31:1279–1283) and UncertaINR (TMLR
  2023). Preprints 67 → 59. Note that EAGLE's arXiv page still says "Preprint" —
  the journal page is what settles it.
- Five title typos: "Denosing" → "Denoising", "Low-Dose Ct" → "Low-Dose CT",
  "HorusEye: a …" → "HorusEye: A …", "multi-domain … swin transformer" →
  "Multi-domain … Swin Transformer", "for Cone beam CT" → "for cone-beam CT".
- Twenty-four papers whose title already begins "ABBR: …" had no `abbr`, so the
  site showed no leading tag and the column looked ragged. Added — which also
  makes those abbreviations searchable.
- One blurb still carried the raw `&lt;p&gt;` markup from a publisher's Crossref
  record; unescaped and stripped.

### Not changed, deliberately

- The TomoPhantom and LoDoPaB-CT entries the review called duplicates are
  intentional: each cross-references the other, and the LoDoPaB one is the
  citation for the dataset rather than a second copy of it.
- The review's claim that the Chinese and English sites had drifted was not
  reproducible — both served 399 papers and the same build date.

## 2026-10-13 — Seven papers and one toolkit from an arXiv sweep

Scanned arXiv across `computed tomography`, `sparse-view`, `limited-angle`,
`CT reconstruction`, `cone-beam` and `low-dose CT`, newest first, and took the
work that belongs on this list.

### Added

- **PhyDiCT** (MICCAI 2026) — training-free plug-and-play CT reconstruction from
  a few X-rays: a differentiable Beer–Lambert forward model steers a
  text-conditioned diffusion prior through Split Gibbs sampling, jointly
  optimising projection fidelity and image prior. Sparse-view, with code.
- **OX-NeRF** — X-ray tomography from ultra-sparse views (10 or fewer) by pairing
  cross-scene feature learning with per-scene multi-resolution hash grids.
- **Gradient-based trajectory optimisation for sparse-view CBCT** — every source
  pose becomes a continuous variable moved jointly by gradient ascent on the
  scanner's kinematic manifold, so the scan path is designed rather than picked
  from a fixed candidate pool.
- **Gaussian material fields** — multi-energy CT material decomposition from
  shared anisotropic 3D Gaussian primitives with independent per-material
  coefficients.
- **LINGO** — latent initialisation and gradient optimisation for sparse-view
  X-ray novel-view synthesis and CT reconstruction with 3D Gaussian splatting.
- **Model-based iterative reconstruction with view-dependent detector
  displacements** — folding measured detector motion into the CBCT forward model
  instead of treating the geometry as nominal.
- **Deep Pseudo-Proximal Map** — a self-supervised data-fitting agent standing in
  for the proximal map inside an iterative reconstruction loop.
- **CTrex** (toolkit) — a research-oriented GPU framework that exposes the
  projection–correction–backprojection pipeline down to individual CUDA kernels,
  so non-ideal acquisition effects can be written into the operators rather than
  bolted on as corrections; geometry rides on per-projection homogeneous view
  matrices, keeping kernels agnostic to circular, helical, offset and
  conveyor-belt trajectories. Listed through its preprint: the paper announces
  no code repository, and the entry will point at a repo once one appears.

### Fixed

- **Geometry-Aware Diffusion Approximate Posterior Sampling** was filed under
  `limited-angle` only, though both its title and its method cover sparse-view CT
  as well. Added `sparse-view` — the same kind of under-tagging that left
  DC-PnPDP unsearchable by abbreviation the day before.

### Deliberately left out

Scanned and rejected: **CPF-DDNM** (a general diffusion posterior sampler whose
abstract never mentions CT), randomised batch-sampling coordinate descent (pure
optimisation theory), **EviDent-CBCT** (report generation from dental CBCT, not
reconstruction), a deformable CT–US registration method, and the current crop of
3D Gaussian-splatting and NeRF papers for general scenes — those are
computer-vision view synthesis, not tomography.

## 2026-10-12 — DC-PnPDP findable by its name

### Fixed

- **DC-PnPDP** (ICML 2026) was already listed, but only under its full title, so
  a search for "DC-PnPDP" missed it. It now carries the abbreviation, its project
  page, and the sparse-view and limited-angle topics its CT results cover
  (SVCT-20, LACT-90).

## 2026-10-12 — Cloudflare Web Analytics, and the privacy page that says so

### Changed

- `analytics_token` in `site.config.yml` is now set, so the list page (English and Chinese) carries the
  Cloudflare Web Analytics beacon. The domain is not proxied through Cloudflare,
  which is why the zone dashboard showed zero visitors; the JS beacon counts
  visits regardless. It sets no cookies and no local storage.
- Privacy page (English and Chinese, plus the maintainer copy in
  `web/pages/privacy.html`): the "Analytics: none" section now describes the
  beacon, what Cloudflare receives, and that only aggregate numbers are seen.
  Updated 12 October 2026, as the page promised it would be before any change.

## 2026-10-12 — Search, sorting and language-switch fixes

### Fixed

- **An arXiv id typed into the search box no longer jumps to the wrong page.**
  Toolkit, dataset, benchmark and learning records indexed their whole URL, so
  every number inside it became a searchable token and an id matched an
  unrelated record. They now index the host only, which is what the code always
  said it did. The bare arXiv id is indexed separately — 151 of the papers link
  to one — so searching `2607.14415` finds `$K$-NeAS`, the paper it belongs to,
  instead of a dataset whose URL happens to contain `2607`.
- **Enter needs a real hit before it navigates.** With no paper match, Enter
  opened the top-ranked result however weak it was. It now opens only at a
  score of 2 or more, which is what a name or metadata hit earns; a lone weak
  body hit (~0.7) filters the list instead, so a stray keystroke cannot send
  someone off-site.
- **Title sort no longer files `$K$-NeAS` first.** The sort used the raw title,
  and `$` sorts ahead of every digit and letter; it now sorts on the title as
  displayed, with the inline TeX delimiters stripped. The comparator also
  returns 0 for equal keys, which a `-1/1`-only comparator never did.
- **The year filter's "and later" label is translated.** It was built as a
  hardcoded English string; it now reads the existing `yearAndLater` key, which
  the Chinese overlay already provides.
- **Switching language keeps the filters.** The switch links are written at
  build time and carry no query string, so `/zh/?tab=datasets&q=…` lost every
  filter on switching. `web/lang.js` appends the current query once at load;
  both templates load it.

### Docs

- `SITE.md` still described the search as "filters as you type … multiple words
  are AND-ed", which stopped being true when ranking replaced the strict AND.
  It now describes the dropdown-then-Enter behaviour and why Enter has a
  threshold.

## 2026-10-12 — Corrected two challenge descriptions and two dataset records

### Fixed

- **AAPM DL-Sparse-View CT Challenge** (and its dataset entry): the challenge is
  the 2021 one, not 2022, and it asks for recovery of simulated 2D breast-CT
  phantoms from ideal noiseless **128-view** fan-beam data (4,000 training pairs,
  100 test cases). The earlier text described a 2/4/8/16/32/64-view re-projection
  of the 2016 clinical cohort, which is not what the challenge provides. Dataset
  modality and licence now follow the AAPM page and the Zenodo record
  (CC BY 4.0).
- **Helsinki Tomography Challenge 2022**: the winner was a purely learned
  network trained on synthetic data; the only model-based entry (CIL) placed
  third. The note had this the wrong way round.
- **LDCT-and-Projection-data** licence: TCIA version 7 opened the chest and
  abdomen scans under CC BY 4.0; the head scans stay under NIH controlled access.
  It was recorded as CC BY-NC 4.0.

## 2026-10-12 — Three CT foundation models, and the CT-RATE dataset

### Added

- **TAMP**, **DeepSparse** and **LCTfound.** Each was resolved against Crossref
  before being written down — title match 1.000 for all three — rather than
  taken from the PDF it was harvested from, because the markdown those PDFs
  produce carries the arXiv ids of the *references*, not of the paper itself.
  TAMP (Nat Commun 2026) covers low-dose, sparse-view and limited-angle in one
  backbone; DeepSparse (TMI 2026) is the sparse-view CBCT one; LCTfound
  (Nat Commun 2025) spans eight tasks of which CT enhancement and sparse-view
  reconstruction are the reconstruction-relevant ones.
- **CT-RATE**, in the image-domain half of the datasets: 50,188 reconstructed
  3D chest CT volumes with a paired radiology report each. It gets no
  projection marker — there are no raw sinograms — which is worth knowing before
  reaching for it to test a forward model. Its landing page does not state a
  licence, so it is recorded as `see source` rather than guessed at.
- `scripts/oneoff/verify_foundation_papers.py` and its output, so the batch's
  provenance sits in the repository beside the entries it produced.

### Fixed

- **HorusEye had no code link.** Its repository is now recorded.

### Deliberately left out

Three papers came out of the same batch and were **not** added: CT-RATE's own
paper (CT-CLIP / CT-CHAT), Merlin and TAP-CT. All three are CT foundation
models, but what they contribute is vision-language retrieval, report
generation and frozen-feature classification — not reconstruction. The bar in
`MAINTENANCE.md` is a paper *on CT reconstruction*, and a reader who came here
for reconstruction methods would find them noise. Recorded here rather than
quietly dropped.

## 2026-10-12 — The contributor graph is cslht11-only again

### Fixed (attribution)

- **A merged Dependabot pull request put `dependabot[bot]` in the contributor
  graph.** Squash-merging attributes the new commit to the pull request's author,
  so `main` picked up a commit authored by `dependabot[bot]` — ranked second, with
  one commit, next to cslht11's fourteen. The commit is rewritten as a cslht11
  commit; the change it carried (the PyYAML floor) is kept exactly as it was.
- **`.github/dependabot.yml` is deleted.** A `refs/pull/N/head` ref cannot be
  removed — the API answers `refs/pull/* is read-only` (HTTP 422) — so from the
  moment Dependabot opens a pull request its author is in that graph for good,
  whether the pull request is merged, closed or left open. There is no setting
  that scopes the graph to one author. Version bumps are applied by hand as
  cslht11 commits from here on. Dependabot **security alerts** are a separate
  setting that needs no configuration file, and stay on.

### Added (authorship guards)

- **`hooks/` and `scripts/install-hooks.sh`.** The two guards that keep this from
  happening again lived only in one clone's `.git/hooks/`, which is to say they were
  one recloning away from not existing. Both are now in the repository and installed
  by one command, which the repository map now says to run after a clone.
  - `hooks/pre-commit` — refuses a commit whose `user.email` is not cslht11's.
  - `hooks/pre-push` — refuses any push containing a commit not authored by cslht11.
    This is the one that would have stopped `dependabot[bot]`: squash-merging signs
    with the pull request author's identity, which local `git config` never sees, so
    no `pre-commit` hook can catch it.

## 2026-10-12 — Licences made precise, structure written down, payload 16% smaller

### Fixed (licensing)

- **The content/code boundary was wrong in two places.** `LICENSE-content` listed
  `site/` as content, but the build copies `web/*.js` and `web/*.css` into it
  verbatim — so the same bytes were claimed under both licences. It also missed
  `data/i18n/*.yaml` entirely (`data/*.yaml` does not match a subdirectory), which is
  where all the translated prose lives. Both files now list their paths explicitly,
  including the `site/*.js` and `site/*.css` carve-out.
- `MAINTENANCE.md` explains **why the code is not under the same licence as the
  content** — CC advises against its licences for software: they say nothing about
  patents or about source versus object form, NonCommercial is not an open-source
  licence (the OSI and the DFSG both reject it), and ShareAlike is viral over code.
  The consequence of NC is stated plainly too, rather than left implied.

### Added (structure)

- **A repository map in `MAINTENANCE.md`** — every directory and file, plus a
  "to change X, edit Y, then run Z" table. Written for someone arriving with no
  context, which is what the file is for.
- **`tests/`, in the repository.** The search tests lived in a private ops
  directory; a test that is not next to the code it tests is a test that rots.
  `tests/test_search.js` needs no packages and now runs in `validate.yml` after the
  site build; `tests/test_site_dom.js` drives the real pages in jsdom and stays a
  local pre-push check on purpose — a workflow that can go red because a registry
  was unreachable teaches people to ignore red, which is the argument `SITE.md`
  already makes for keeping the deploy workflow off pull requests.

### Changed (maintenance)

- **GitHub Actions brought up to current majors**: `checkout` v4 → v7,
  `setup-python` v5 → v7, `upload-pages-artifact` v3 → v5, `deploy-pages` v4 → v5.
  The deploy log had been warning that `deploy-pages@v4` still targets Node 20.
- `requirements.txt` pins PyYAML to `>=6.0.3,<7`. The floor is the first 6.x with
  the patched loader; the ceiling keeps a major bump a deliberate change with the
  tests run, not something CI picks up overnight.

### Changed (payload)

- **The `_q` search blob is gone** (payload schema 1 → 2). It was a lower-cased
  concatenation of title, abbreviation, venue, topic names, note and link hosts,
  shipped so the client could substring-match one string. `web/search.js` builds a
  weighted index in the browser from the structured fields instead, so the blob was
  duplicated content with no remaining reader — ~68,000 characters of it.
  `index.html` 541 KB → **472 KB**, `data.json` 263 KB → **192 KB**, the whole site
  868 KB → **727 KB**, and one less derived field to keep in sync.

## 2026-10-12 — The site's search actually works now, and stops throwing

Two name collisions were breaking the site's JavaScript. Both were pre-existing, both were
invisible in the served HTML (which is server-rendered), and together they explain why the
search box did nothing.

- **`renderPapers` declared `var t = titleParts(p)`**, shadowing the i18n helper `t()` used
  a few lines below it. The resulting `TypeError` fired on every render, which aborted
  `init()` before it wired the search box — so typing in the filter never did anything.
- **`renderToolkits` used `function (t)` as its `map` callback**, the same collision, and it
  threw for the 14 toolkits that carry a `homepage`.
- **The top-bar box declared `var t` for its debounce timer**, shadowing its own `t()`: the
  first keystroke turned `t` into a timer id, and the next render threw. The dropdown now
  survives more than one keypress.
- `debounce` and the `/`-to-focus handler had the same shadowing shape without calling
  `t()`, so they worked by luck; both were renamed while fixing the others.

### Added: a real search core (`web/search.js`)

The old search was a case-insensitive substring test over one flat blob, with strict AND
semantics and no ranking — so a query had to be an exact substring, one extra word emptied
the list, and results kept whatever order the data was in.

- **CJK tokenising.** Chinese is not space-separated, so a run of ideographs is indexed as
  both its characters and its adjacent pairs: 「稀疏视角」 becomes 稀 疏 视 角 + 稀疏 疏视
  视角. 「稀疏重建」 now finds a record titled 「稀疏视角 … 重建」 even though the user's two
  words never sit next to each other.
- **Field weighting.** One weighted token map per record (title 5, abbreviation 4, metadata
  2, everything else 1), keeping the highest weight per token, so a title hit outranks the
  same word buried in a note.
- **Ranking.** Token weights scaled by query coverage, plus a bonus for the query appearing
  verbatim. Records matching nothing are dropped, but a partial match is no longer thrown
  away: ranking is a stable sort applied after the user's own sort, so ties keep the order
  they chose.
- **Substring fallback for Latin tokens.** Exact token equality would lose "mamba" →
  DenoMamba and "splat" → Splatting, which the old substring search did find, so a query
  token with no exact key falls back to index keys containing it, at a discount.
- **Highlighting everywhere it matters** — results, the dropdown, and the topic line of each
  paper row (a Chinese query usually matches the topic, not the English title, so without
  that the results would look like nothing had matched).
- **The top-bar box searches all five sections**, not just papers, and Enter now filters the
  paper list only when the query actually found papers; otherwise it opens the best match.
- Verified by two test suites (54 assertions on the core, 23 driving the built pages in
  jsdom), including that a render throws nowhere — the check that would have caught the
  collisions above.

### Changed

- **No web font, and said so.** The system UI face plus the platform's own CJK family is
  faster and better-looking here, and it keeps the page free of third-party requests and of
  any font-licence question. The stack gained `system-ui` and a fuller CJK fallback chain so
  macOS, Windows and Linux agree; the decision is documented where it is made.
- The LoDoPaB-CT paper title no longer repeats "(Scientific Data)" — its venue already says it.

## 2026-10-12 — Three external audits worked through, and the contributor list cleaned up

Three independent audits of the repository — data, i18n, links, CI, docs — were checked
finding by finding rather than applied wholesale. Every repair was re-derived from
Crossref, the publisher's record or the project's own primary source before it was made;
several audit claims turned out to be wrong and were dropped or narrowed (see below).

### Fixed (paper and dataset records)

- **Four wrong years or venues**, each confirmed against the record at the DOI:
  LoDoPaB-CT 2017 → **2021** (Scientific Data), MAP-NN 2021 → **2019** (Nat Mach Intell),
  DL-PICCS 2019 → **2021** (Med Phys), DREAM-Net TMI 2022 → **JBHI 2023** — a mistake the
  DOI's own prefix, `10.1109/jbhi...`, already contradicted. DenoMamba 2025 → **2026**,
  following the volume/issue convention the other IEEE entries use.
- **LoDoPaB-CT's title carried leftover markdown** (`(**Scientific Data**) -->`) from a
  link removed by hand, and `FSTensor`'s title was missing its separator
  ("FSTensorFull-spectrum…", now "FSTensor: Full-spectrum…").
- **Two duplicate pairs removed**, keeping the peer-reviewed record in each case:
  CasRedSCAN's 2020 preprint against its TMI 2021 paper, and the CAIP 2025 registration
  paper against its earlier workshop-titled arXiv posting. Papers 391 → 389.
- **Dataset facts corrected against the primary sources.** LDCT-and-Projection-data
  claimed "four dose levels (full / quarter / 10% / 5%)"; the challenge released routine
  dose plus *one* simulated reduction, and TCIA states 25% for head/abdomen and 10% for
  chest. VerSe claimed "3,741 CT/CBCT spine scans" — it is **374 CT scans from 355
  patients**, with no CBCT. Medical Segmentation Decathlon has **six** CT tasks, not four.
  KiTS23 has **599** scans (489 train + 110 test), not 489 across "three editions".
  RibFrac's two numbers were **swapped**: 660 scans carrying ~5,000 annotations. STOIC 2021
  is **10,735 French first-wave** scans, not "23,000+ multi-centre". LUNGx is a diagnostic
  classification task, not nodule detection. CHAOS's CT is portal-venous contrast, not
  low-dose. AutoPET ran **four** editions by 2025, not three.
- **`sigpy` ships no Radon primitives** and **RadIO is not a Radon/FBP package** — both
  notes now describe what the code actually contains. **LEAP**'s expansion was invented
  (it is LivermorE AI Projector for Computed Tomography). **libcbct** is CC BY-NC-SA 4.0,
  which GitHub's API reports as "Other". **CBCT Scatter Correction Tool** has no source in
  its repository — it ships a Windows executable — so it no longer claims a language.
- **Two splat-based CBCT metal-artifact papers were kept, not merged.** Both exist and
  both are peer-reviewed (CVPR 2026 and Computer Graphics Forum 45(2) 2026, same group);
  each now carries a note saying so, so the near-identical titles read as a pair rather
  than as a duplication error.
- **`generative-modeling-in-sinogram-domain`** now links its published TRPMS DOI
  (10.1109/trpms.2023.3309474) instead of the arXiv posting, and two Transformer papers
  and two purely-learned papers lost topic tags that did not describe them.
- **Chinese strings**: the typo 高斯泼澅 fixed and the three competing renderings of
  "Gaussian splatting" unified.

### Fixed (build and rendering)

- **`paper_head()` treated any title that merely *started* with the abbreviation as a
  prefix match**, so an abbreviation like "A" would have mangled "A benchmark …". It now
  requires the abbreviation to *be* the first token, and drops an abbreviation repeated in
  trailing parentheses. `web/app.js` mirrors both rules and the two implementations
  cross-reference each other so they cannot drift.
- **The dataset marker stripper only recognised the English full stop**, so the Chinese
  ToothFairy2 note — which had translated the marker itself — printed the sentence in both
  the Data and the Description column. The marker stays English now, as everywhere else.
- **A row can be renamed by an overlay**, not only have its note translated. That is what
  `learning."CT Principles and Algorithms".name` was for, and the key had been silently
  dead; the site payload keeps the English name as its stable key and carries the
  translation as `label`.
- **`tableDescription` sat in the `readme:` section but is read through `ov.ui()`**, so it
  could never be found and the Chinese README printed the English header "Description".
  Moved into `ui:` in both language files, together with ten `readme:` keys that reach
  neither README nor site — two of which were actively misleading: `licenseBody1` stated
  CC BY 4.0 with commercial reuse (the licence is CC BY-NC-SA 4.0) and `contributing*`
  linked to CONTRIBUTING.md, deleted on 2026-10-10.
- **The README's site URL is no longer hardcoded.** `build.py` reads the origin from
  `site.config.yml`, the single place the docs promise it lives, so a domain change can
  no longer leave the README badge pointing at the old address.
- **`new entry` label created.** The issue form referenced it, but it did not exist —
  GitHub drops an unknown label silently, so suggestions arrived unlabelled.

### Changed

- **Journal venue strings unified**: the `IEEE ` prefix dropped from TNS, TIT, TSP, SPM
  and JSAIT to match the bare abbreviations used everywhere else (IEEE Access keeps it,
  being the journal's actual name), and `MedIA` → `Med Image Anal`.
- **Chinese terminology unified** (同行评审, 工具包, 出版方), plus wording corrections:
  "on-board imaging" is 机载成像 rather than 在轨成像, "beam hardening" is 射束硬化
  throughout, and `topics.diffusion` is described as covering generative priors generally
  — which its own name ("Diffusion & Generative Priors") already claimed.
- Three Chinese-language books and the XDesign entry now link or describe what the source
  actually is: two books gained their publisher's page, the 1992 one is documented as
  having no publisher page (so it links a title search), the Kak & Slaney note says
  "chapter PDFs" rather than "Free PDF", and XDesign is described as the phantom and
  acquisition-simulation package its README documents, not as "Differentiable".
- `validate.yml` gained `permissions: contents: read`; `check_links.py`'s disabled
  certificate check is now documented and justified rather than silent.
- Corrected **SITE.md**'s description of what CI does: the README-freshness guard lives in
  `validate.yml` and runs on pull requests too, while `deploy.yml` runs only on pushes to
  `main`. The two same-day `2026-10-10` entries were given distinct titles.

### Not changed, deliberately

- **The workshop venues** ("SC Workshops", "NeurIPS Workshop", "Off-Grid Workshop") are
  three different workshops, not three spellings of one; forcing a single string would
  lose information.
- **The 17 truncated `id`s** (e.g. `…-for-low-`) stay as they are: `id` is the permanent
  `/p/<id>` key, so the generator was fixed instead of the data.
- **`oneoff/`'s 2.2 MB of harvested JSON** stays: it is the provenance record that lets
  every entry be traced back to how it was found, and `check_links.py` still writes into
  it.

## 2026-10-11 — 102 more papers, the whole list in Chinese, and a new home

The largest single addition so far. The list moves to a repository of its own and
becomes bilingual end to end.

### Content

- **391 papers** (was 289), spanning **1917–2026** (was 1976) across 17 topics, plus
  **44 toolkits** (was 43), **40 datasets** (was 34), 19 benchmarks/challenges and
  29 learning resources. **328 of 391 (84%)** carry a peer-reviewed venue.
- **Radon 1917** added: the paper that introduces the transform every analytic
  method here inverts, published 54 years before the first CT scanner. No DOI
  exists for the original, so the entry links P. C. Parks's English translation
  in IEEE TMI (1986) and records the original Leipzig imprint as its venue.
- 57 papers added from a Web of Science export, kept only where Crossref confirmed a
  journal article and the work is a reconstruction method rather than an application
  that merely uses CT. A further 44 came from cross-checking a review manuscript's
  bibliography.

### Language

- The list, the site chrome, the static pages and both READMEs now exist in English
  and Chinese. Interface strings live in `data/i18n/`; English is the source of truth
  and every other language is an overlay that falls back to it.
- `/zh/` serves the Chinese site, with its own canonical URL, `hreflang` pair and
  sitemap entries.

### Site

- **`description` is now filled in at build time.** It used to spell out "289 papers",
  which went stale the moment a paper was added — and this is the text search engines
  show.
- Fixed the light/dark toggle: it had one listener in `app.js` and another in
  `chrome.js`, so a click switched the theme twice. It now lives in one inline script
  in `<head>`, applies the saved choice before first paint, and the button shows the
  icon for the theme it will switch to.
- The EN / 中文 switch moves from the footer to the header, next to the theme toggle.
- The site is served from `computedtomography.org`, now published from this repository.
- **Entry notes now translate.** The 132 notes (and the Radon entry's) were rendered
  in English on the Chinese site even where a translation existed, because the site
  export read the English field directly and never consulted the overlay. Each
  language now builds its own payload, and `build_site.py` fails if a translated
  note does not reach that language's `data.json`.

## 2026-10-10 — Static pages, a non-commercial content licence, and no more pull requests

### Added (About, Contact and Privacy pages)

- New static pages at `/about/`, `/contact/` and `/privacy/` (scope and verification method, how to suggest or correct an entry, what the site does and doesn't collect).
- Compact footer on every page linking to them; licence line kept.
- `build_site.py` renders the pages from `web/pages/` and adds them to the sitemap.

### Changed (maintenance)

- The list is maintained by its authors only and no longer takes pull requests.
  `CONTRIBUTING.md` and the pull-request template are gone. The entry schemas and
  verification rules now live in `MAINTENANCE.md#adding-entries`. Suggestions come
  in as issues or by email.

### Changed (licence)

- **Content is now CC BY-NC-SA 4.0** (was CC BY 4.0); code stays MIT. The
  maintainers want the list credited, kept non-commercial, and adaptations shared
  alike. `LICENSE-content` holds the full, unmodified legal code. Not retroactive:
  copies received earlier under CC BY 4.0 keep that licence.
- Contact address added to the README and the site footer: heitieya@163.com.

**The list is now online at <https://computedtomography.org/>**, and the site
republishes on every push to `main`.

## 2026-10-10 — First public release

First public state. The list is stable enough to cite.

### Contents

- **289 papers** spanning **1976–2026** across **17 topics**, plus **43 toolkits**,
  **34 datasets**, **19 benchmarks/challenges** and **29 learning resources**.
- Every paper link was resolved against Crossref, arXiv or the publisher's own record,
  and every URL was checked.
- **226 of 289 papers (78%)** carry a peer-reviewed venue. Entries without one render
  as `preprint year` in italics, so the reviewed/unreviewed split is visible in the
  README itself rather than left for the reader to guess.

### Added

- **The foundational papers of the three thinnest sections.** Spectral, scatter and
  dynamic/4D held 6, 6 and 9 entries while other sections held 45–62, because they
  were missing the works the sub-fields are built on rather than because little
  exists. 17 papers recovered, taking them to 12, 11 and 15: Alvarez & Macovski 1976
  (the founding spectral-CT paper), Roessl & Proksa 2007 and Schlomka 2008
  (photon-counting K-edge imaging), Elbakri & Fessler 2002 and De Man 2001
  (polyenergetic statistical reconstruction), Siewerdsen & Jaffray 2001 and
  Zhu 2006 (the CBCT scatter references), Sonke 2005 (the founding 4D-CBCT paper),
  Chen 2008 (PICCS), Leng 2008, Rit 2009, Bergner 2010 and Gao 2012.
- The 2025–2026 frontier: 94 entries, weighted towards diffusion priors, Gaussian
  splatting, implicit neural representations and dynamic/4D CBCT.
- `MAINTENANCE.md`, this changelog, an `.editorconfig`, and issue/PR templates.
- **The website source, which renders this same corpus as a searchable single page.**
  `web/` (template, stylesheet, client script), `site.config.yml` (title and the single
  `url` that every absolute address is derived from) and `scripts/build_site.py` produce
  a `site/` directory; `scripts/export_site_data.py` produces the JSON payload on its own
  for anything that wants the data programmatically. The build reads `data/*.yaml` and
  calls `build.py`'s own validator, so the page and the README cannot disagree, and it
  adds no dependencies. `site/` is git-ignored and regenerated.

  It is **deployed**: <https://computedtomography.org/>, published by
  `.github/workflows/deploy.yml` on every push to `main`. That workflow deliberately began
  as manual-only — `actions/deploy-pages` fails while Pages is switched off, and a
  workflow that goes red for reasons unrelated to the change under review teaches people
  to ignore red — and the push trigger was added once Pages was enabled. `SITE.md`
  documents the file map, the four Settings-side steps to reproduce the setup, the DNS
  records, the one-line domain switch, and the failure modes seen while writing it.
  `CONTRIBUTING.md` and `MAINTENANCE.md` pointed at it when it was written;
  `CONTRIBUTING.md` was dropped the same day and the README does not link it, so in
  practice `MAINTENANCE.md` is the surviving entry point.

- **The page itself: a hero, six stat tiles and a framed finder panel.** The stat tiles
  read from the same counts as the README coverage line (`{{N_PAPERS}}`, `{{PEER_PCT}}`,
  …) rather than hardcoding numbers, so they cannot drift from `data/`. `data-goto` links
  on the tiles and the hero buttons switch to the matching tab; with JavaScript off they
  degrade to plain `#tabs` / `#q` anchors.
- **A second harvest pass: 32 papers recovered from a cross-check against two private
  papernotes collections.** The two files held 43 works between them (39 ∪ 34, 30 in
  common); 10 were already on the list and 33 were new. 32 are added — the 33rd, a pure
  learning-theory paper that carries no paper link, was left out as out of scope. The
  additions are weighted to the newest venues (CVPR / ICCV / ECCV / ICLR / ICML /
  NeurIPS / AAAI / ICASSP 2024–2026, plus one journal) because that is where the
  collections were densest.
- **Four entries carry a `paper` link that is neither an arXiv id nor a DOI** — the
  first in the list to do so. Three CVPR 2026 papers (`CryoDeRec`, `Exact-GS`,
  `GH-NAF`) have no arXiv posting and no registered DOI, so they link to their CVF
  OpenAccess page; `MedGMAE` (ICLR 2026) links to its OpenReview forum. Each was
  verified against the page's own `citation_title` metadata or the conference's own
  listing, and the coverage line in the README now says so rather than claiming every
  link came from Crossref or arXiv.

### Fixed

- **`scatter-rev` pointed at the wrong half of a pair.** The entry carried Part 1's
  title but Part 2's DOI (`10.1118/1.3589140`), so the link led to a different paper
  than the title promised. Both parts are now present and each points at its own DOI;
  the two subtitles ("Scatter compensation approaches" / "Scatter estimation
  approaches") are in the titles so the pair can be told apart.
- **Removed 88 duplicate entries.** A harvesting pass had appended papers that were
  already on the list, under a different `id`: existing entries use short abbreviation
  ids (`lpd`, `dip`, `super`), harvested ones use title slugs, so the two never
  collided and duplicate detection — which compared `id` — saw nothing wrong. Detection
  now uses a canonical identity (arXiv id, DOI, or normalised title plus year), and
  `build.py` fails CI when the same work appears twice.
- **Normalised venue strings**: 85 distinct spellings collapsed to 70. This repaired
  strings truncated at their source (`the Journal of Machine Learning for Biomedical
  Imaging (MELB` → `MELBA`), an unescaped HTML entity (`Physics in Medicine &amp` →
  `PMB`), synonym splits (`IEEE Transactions on Medical Imaging` vs `TMI`), years
  duplicated inside the venue (which the generated README printed twice), and six
  entries that carried a preprint server (`arXiv`, `TechRxiv`) where a venue belongs.
- **Corrected years** that had recorded the arXiv posting year instead of the year at
  the venue, and one entry whose year and venue had been inherited from an unrelated
  paper that happened to share its short id.
- Recovered 14 missing venues: 11 from the source records, and 3 more — `Epi-NAF` →
  ISBI 2025, `Generative Modeling in Sinogram Domain` → TRPMS 2024, `CoCoDiff` →
  SPIE 2022 — by checking candidate DOIs one at a time in Crossref. Two of those also
  exposed a wrong year that no title-based check would have caught.
- Fixed 8 dead table-of-contents links and a broken badge.
- **Two wrong venues and one imprecise one, all inherited from the source notes.**
  `Regularizing INR with Diffusion Prior … Neutron CT` was recorded as CVPR 2025 — it
  is **ICASSP 2026** (`10.1109/ICASSP55912.2026.11464479`, pp. 21947–21951, Barcelona);
  `Variational Garrote for Sparse Inverse Problems` was recorded as CVPR 2025 — it is
  **Journal of Computational Science** 2026, vol. 100, art. 102980
  (`10.1016/j.jocs.2026.102980`). `Modeling X-ray Photon Pile-up with a Normalizing
  Flow` was recorded as NeurIPS 2025, which is not wrong — it is the **NeurIPS 2025
  ML4PS workshop**, so only the precision needed fixing.

  The two CVPR claims were not simply overruled by a better source; the "a conference
  version came first, a journal version later" reading was ruled out explicitly, since
  that would have made the notes right rather than wrong. No CVPR record exists for
  either paper anywhere: not in the CVPR 2025 main proceedings (2,871 papers), not in
  any of that year's 52 CVF workshop volumes, and likewise nothing in CVPR 2026
  (4,042 papers / 86 workshop volumes) or ICCV 2025 (2,701 / 76) — and OpenAlex, which
  indexes journals, conferences *and* workshops, lists exactly two works for the first
  paper (ICASSP 2026 + arXiv) and exactly three for the second (J. Comput. Sci. + SNU
  repository + arXiv), with no preprint–proceedings relation registered in Crossref.
  The "CVPR 2025" label traces to the note sites themselves, which carry it
  inconsistently next to a March-2026 arXiv id, and is mirrored verbatim across at
  least three of them.

  No venue claim was carried over unchecked: each was re-derived from the arXiv
  `comment` field and re-confirmed against Crossref, OpenAlex or dblp. Every arXiv id
  was also read back through the arXiv API instead of being trusted as printed: 25 of
  26 matched their entry's title at similarity 1.000, the last differing only in
  wording ("neutron computed tomography data" vs "neutron CT data").
- **`MedGMAE` was listed with no paper link.** It is an accepted **ICLR 2026 poster**;
  the OpenReview record and the conference listing were both located.
- **One of the new links was dead on arrival, and the link sweep caught it.**
  `Efficient Unrolled Networks` pointed at `github.com/romainvo/efficientunrolling`
  (404); the repository is `romainvo/efficient-unrolling`. This is the argument for
  running the sweep after any import rather than trusting the source's URL.

### Changed

- **Content is now licensed CC BY 4.0; code stays MIT.** The repository carried a
  single MIT licence over everything, which is the wrong licence for the content half:
  the awesome standard is explicit that code licences are not acceptable for list
  content (*"We strongly recommend the CC0 license, but any Creative Commons license
  will work. Code licenses like MIT, BSD, Apache, GPL, etc, are not acceptable."*).
  `LICENSE-content` now holds the full, unmodified CC BY 4.0 legal code and covers
  `data/`, `README.md` and the generated site; `LICENSE` continues to cover
  `scripts/`, `web/` and `.github/`. The split is stated in the README, the site
  footer, the JSON-LD `license` field, a `<link rel="license">` tag and
  CONTRIBUTING.md.

  Chosen over CC0 because the list wants to be credited, and over CC BY-NC-SA —
  which a comparable project uses — because NC would exclude the industrial-CT and
  medical-device readers who most need this list, and ShareAlike would stop anyone
  merging these entries into a permissively licensed project. The change is not
  retroactive: what was already published under MIT stays MIT for whoever received it.

- Clarified that the `License` column in the toolkit and dataset tables describes
  **those projects**, not this list. `data/` was also checked for text derived from
  another list's notes — there is none; the only non-ASCII prose in it is nine Chinese
  author names (庄天戈, 张朝宗), and paper records carry no `authors`, no abstract and
  no field over 300 characters.
- `README.md` is now generated from `data/*.yaml`. CI fails if the committed copy
  differs from a fresh build, so the README can no longer drift from the data.
- Entries without a venue render as `preprint 2025` in italics instead of a bare year, and
  the coverage line reports the reviewed/preprint split. (The wording was later shortened
  to the bare year inside the italics; see the 2026-10-11 entry.)
- Renamed the repository to `awesome-computed-tomography`, and reworked the description,
  topics and the README scope paragraph so the project is findable by the vocabulary of
  the field rather than by the project name alone.
- **The GitHub topic set is now chosen from measured repository counts**, not by keyword
  guesswork. With one star, only topics holding well under ~100 repositories can put the
  repository on page 1, so six niche tags the list documents were added
  (`spectral-ct`, `dual-energy-ct`, `limited-angle`, `4d-ct`, `scatter-correction`,
  `ct-imaging`) and six unreachable or redundant ones dropped, notably
  `medical-image-processing` (931 repos, saying what `medical-imaging` already said) and
  `awesome` (11,730, redundant with `awesome-list`). Two spellings were rejected for
  matching *zero* repositories: `limited-angle-tomography` and `dynamic-ct`.
