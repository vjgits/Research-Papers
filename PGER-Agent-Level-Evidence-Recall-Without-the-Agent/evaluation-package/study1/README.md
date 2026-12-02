# MHR-Fresh500: a pre-registered, cluster-aware test set and outputs for multi-hop retrieval

Evaluation materials for Study 1 of the paper *PGER: Agent-Level Evidence Recall Without the Agent. A Cost and Latency Evaluation of Multi-Hop Retrieval* (first reported as *Can a Cheap Pipeline Match an Agent?*). This folder holds only what is needed to **check every number in the paper and to score a new system the same way**.
It does not contain any system's implementation.

## Contents
| Path | What it is |
|---|---|
| `data/queries.jsonl`, `data/references.jsonl`, `data/answers.jsonl` | 500 MuSiQue-Ans v1.0 **train-split** questions (262 two-hop, 145 three-hop, 93 four-hop), their gold passage ids and answers |
| `data/corpus.jsonl` | 13,545 passages: all paragraphs of these 500 questions and of 500 further unused questions (distractors) |
| `data/manifest.json` | source file, seeds' outputs and SHA-256 of every data file |
| `splits/test500_ids.txt` | the 500 scored question ids, in scoring order |
| `splits/timing100_ids.txt`, `splits/timing100_blocks.json` | the frozen 100-question timing subset, its 10 blocks and the rotating system order |
| `splits/no_dev_overlap237_ids.txt` | 237 questions sharing no sub-question or gold passage with our development set |
| `clusters/musique_ans_subq_clusters.jsonl` | for **every** MuSiQue-Ans train and dev question: the connected component of questions sharing a constituent sub-question (22,355 questions, 1,556 clusters); reusable for any MuSiQue evaluation |
| `outputs/top5.jsonl` | the final five passages returned by each evaluated system for each test question (`[]` = declared failure) |
| `outputs/timing100_seconds.jsonl` | seconds per question on the timing subset: main run and the one-session re-timing |
| `outputs/cost_summary.json` | cost per question from provider spending ledgers |
| `outputs/preregistered_predictions_main_run.json` | the numeric predictions committed before any test call |
| `code/score.py` | the scorer (standard library only): Recall@5, by hops, all-gold rate, paired cluster-bootstrap intervals, non-inferiority, timing |

## Reproduce the paper's numbers
```
python code/score.py recall outputs/top5.jsonl --ids splits/test500_ids.txt --margin 1.5 \
  --pairs PGER:AgenticSAG2_published:p6-primary,PGER:AgenticSAG2_matched:p6-secondary,AgenticSAG2_published:AgenticSAG2_matched:p6-agentic-models
python code/score.py timing outputs/timing100_seconds.jsonl main_run --pairs PGER:AgenticSAG2_published:p6-time-g,PGER:AgenticSAG2_matched:p6-time-d
python code/score.py timing outputs/timing100_seconds.jsonl retiming_one_session --pairs PGER:AgenticSAG2_published:rt-g,PGER:AgenticSAG2_matched:rt-d
```
The scorer is a line-for-line port of the one committed before the test run; it reproduces the committed results exactly (same seeds,
same cluster grouping).

## Score your own system
Write one line per question `{"id": ..., "MySystem": [passage ids in rank order]}` using passages from `data/corpus.jsonl`, then
`python code/score.py recall my.jsonl --pairs MySystem:...`. Note: this set is **no longer unseen** once you have looked at it. For a
claim about your own system, draw your own fresh set, freeze your system, commit predictions and a margin, and score once.

## How the set was built
Questions were drawn by seed from MuSiQue-Ans v1.0 train questions whose ids appeared nowhere in our earlier work (whole-question
overlap 0), by hop count; 500 more unused questions supply distractor passages, as in the HippoRAG 2 setting. Passage ids are
`md5(title + "\n" + text)`. Gold passages are the paragraphs MuSiQue marks as supporting each sub-question. Before scoring we audited
overlap: 393 of the 500 share at least one constituent sub-question with some earlier-used question (sharing is normal inside MuSiQue train).
Fifteen questions had a first-stage smoke run before the protocol was finalised; its outputs were not kept or inspected.

## Known limitations
One benchmark and one metric (evidence Recall@5, not answer accuracy). Questions come from MuSiQue's train split, which LLMs may have seen.
Clusters are transitive: the largest test cluster holds 82 of the 500 questions. Each system was run once for accuracy.

## Licences
Data: MuSiQue (Trivedi et al., TACL 2022), CC BY 4.0; this derived set is released under CC BY 4.0 with attribution to MuSiQue.
Everything we created: CC BY 4.0. MuSiQue-derived text: CC BY 4.0 (original licence). See `LICENSE`.
