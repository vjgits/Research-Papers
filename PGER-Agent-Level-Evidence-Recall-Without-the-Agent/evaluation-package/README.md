# PGER evaluation package (v1)

Companion to *PGER: Agent-Level Evidence Recall Without the Agent. A Cost and Latency Evaluation of Multi-Hop Retrieval* (Vijay Suresh, 2026).

Materials to **recompute the paper's benchmark statistics** from saved outputs and to **score a new system under the same rules**.
No system implementation is included. No API key, network access or GPU is needed. Python 3.8+ (standard library only).

## Quick check (about 2 minutes on a laptop)
```
python code/reproduce.py
```
Recomputes the numbers listed below from the released files and compares each with `code/expected_numbers.json`.
It ends with `CHECK ... PASS`. A pass means these computations reproduce the paper's values; it is not a check of every sentence in
the paper.

## What the check verifies
The paper's benchmark statistics listed here, and only these:

| Paper result | Recomputed from |
|---|---|
| Study 1: Recall@5 of the three systems; paired differences and intervals against both agents; 1.5-point non-inferiority; 100-question re-timing; cost per question | `study1/` via its own pre-registered scorer and `cost_summary.json` |
| Study 2: Recall@5 per dataset and pooled; all-evidence share; per-hop recall (MuSiQue); MultiHop-RAG fact-level recall | final passage lists + gold labels |
| Study 2: paired cluster-bootstrap intervals (pooled and per dataset); prespecified 1.0-point and retrospective 1.5-point margins | per-question scores + clusters |
| Study 2: median and p90 latency per dataset; pooled median; batch minutes | released timings |
| Study 2: cost per question per dataset and pooled | ledger totals in `cost_summary.json` |
| Development: deployed recall and best-five, one-swap and two-swap oracle values (development and calibration cohorts) | released per-question scores |
| Development, MuSiQue cohort only: proof repair; provider study (57 questions); trained-selector deltas | released per-question scores |

## What it does not verify
- **Study 1 judge-graded answer accuracy.** Gold answers are released; system answers and judge grades are not, so this is not recomputed.
- **Oracles are not rebuilt from candidate pools.** Pools are not released; oracle values are released per question and averaged.
- **Trained selectors on the FRAMES and calibration cohorts.** Those per-question files are released but not checked against the paper.
- **Error taxonomy:** hand labels and definitions are released; the apportionment of headroom into categories is not automated.
- **Other development rows** (memory, prompt aids, navigation hints, five-IDs output, compression, output caps, engineering parity) are
  reported from the project's internal records and are not in this package.
- **Re-running PGER.** The package contains outputs, not the system; it recomputes statistics but cannot regenerate the outputs.

## The passage-list rule
Each system's final list holds **up to five** passages, **at most one per source document** (each MuSiQue passage is its own source;
FRAMES and MultiHop-RAG passages belong to articles). Lists were filled in order from the system's own ranked candidates (up to 20).
When those candidates span fewer than five source documents the list is shorter: in Study 2 this happened for 0 of 500 MuSiQue,
28 of 155 FRAMES and 25 of 137 MultiHop-RAG PGER-DS+ lists, and similarly for the other systems. An empty list (a failed question)
scores zero.

## Score your own system on Study 2
```
python code/reproduce.py --score MY.jsonl musique      # or frames | mhrag
```
`MY.jsonl` has one row per Study 2 test question: `{"id": "...", "five": ["passage_id", ...]}`, using passage ids from the released
corpus manifests (`study2/data/musique_corpus.jsonl`; `study2/gold/frames_passage_to_source.json` and `frames_passage_to_articles.json`;
`study2/gold/mhrag_passage_to_article.json`). The scorer **rejects** a file with missing or extra questions, duplicate question ids,
more than five passages, a repeated passage, a passage id not in the manifest, or two passages from the same source document, and scores
nothing in that case. It never truncates. Lists shorter than five are accepted and counted in the output. To compare with the released
systems, use the same cluster bootstrap.

Study 1 has its own scorer and instructions in `study1/README.md`.

## Contents
| Folder | What it is |
|---|---|
| `study1/` | MHR-Fresh500: 500 pre-registered MuSiQue questions, corpus, clusters, every system's final five passages, timing, cost, pre-registered predictions, scorer |
| `study2/splits/` | calibration and test question ids for MuSiQue, FRAMES and MultiHop-RAG |
| `study2/outputs/final5_*.jsonl` | final five passages per test question for each reported system |
| `study2/outputs/seconds_*.jsonl` | measured seconds per question |
| `study2/outputs/cost_summary.json` | cost per question from provider spending ledgers (aggregate) |
| `study2/outputs/committed_claims_REPORT_V24.json` | the claims and margins committed before the test run |
| `study2/gold/` | gold passages; for FRAMES and MultiHop-RAG, the passage-to-article maps used for one-passage-per-document scoring |
| `study2/data_prep/` | corpus construction for FRAMES and MultiHop-RAG: sources, versions, extraction, chunking, id rule |
| `study2/data/`, `study2/clusters/` | MuSiQue queries, corpus, and sub-question clusters used by the bootstrap |
| `development/splits/` | development and locked-calibration ids (never the paper test set) |
| `development/scores/*_deployed_and_oracles.jsonl` | per-question recall of the deployed system and of the best-five, one-swap and two-swap oracles |
| `development/scores/trained_selector_*.jsonl` | per-question recall of each trained-selector variant (Stages 1b–4) |
| `development/scores/proof_repair_phase1a_dev_musique.jsonl` | per-question recall for the proof-repair experiment |
| `development/scores/provider_study_*` | per-question recall (57 questions) and call-level latency/status for the provider study |
| `development/scores/error_taxonomy_*` | hand-labelled error categories and their definitions |
| `development/scores/perf8_integration_parity_*.json` | exact-parity results for the faster retrieval implementation |
| `code/` | `reproduce.py` and `expected_numbers.json` |

## What is deliberately not included, and why
Prompts, model routing and decision rules, intermediate reasoning chains, candidate pools, per-call traces, per-question cost breakdowns
and the system code are withheld. They are not needed for the benchmark statistics, which are functions of the released final
passages, gold labels, timings and ledger totals. Without them the package cannot re-run PGER or rebuild the oracles from candidate
pools (see "What it does not verify"). The paper describes the method at the level needed to understand the results.

## FRAMES and MultiHop-RAG corpora
Passage **text** for FRAMES (Wikipedia) and MultiHop-RAG (news) is not redistributed. The package does include the full corpus
**manifests** (passage id → source document and article; ids and titles only), which is all the scorer needs. A new system must return
passage ids from these manifests. `study2/data_prep/` rebuilds the passage text from the original downloads (pinned revisions and hashes,
extraction, chunking, id rule `md5(title + "\n" + text)`), with step-by-step commands. A clean rebuild on 1 December 2026 reproduced
every passage id and text, the passage-to-article maps, the test ids and the gold labels exactly.
MuSiQue's corpus is included in full.

## Limitations
- Latency was measured on our infrastructure and provider endpoints at the time of the run; absolute seconds will differ elsewhere.
- Costs are provider prices at the time of the run.
- Recall@5 checks retrieval of gold passages, not final-answer correctness.
- Development and calibration results were used for model selection; only the frozen test cohorts support the papers' claims.

## Licence
Everything we created (code, labels, outputs, annotations): CC BY 4.0, so please credit and cite.
Benchmark-derived text keeps its original licence: MuSiQue (CC BY 4.0), FRAMES (Apache-2.0), MultiHop-RAG (ODC-BY). See `LICENSE`.

## Citation
Please cite the PGER papers (see the Zenodo record) and the original MuSiQue, FRAMES and MultiHop-RAG papers.
