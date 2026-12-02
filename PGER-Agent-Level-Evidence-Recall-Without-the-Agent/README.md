# PGER: Agent-Level Evidence Recall Without the Agent

**A Cost and Latency Evaluation of Multi-Hop Retrieval**
Current version: **v1.0 · December 2026**

Multi-hop questions need several facts chained together, and agentic retrievers find that
evidence by searching and reasoning step by step, which costs money and time at every step.
This report evaluates **PGER (Proof-Gap Evidence Retrieval)**, a multi-hop evidence retrieval
system, against a leading agentic LLM retriever on 792 MuSiQue, FRAMES and MultiHop-RAG
questions whose IDs had not been used in development.

- **Project folder:** [PGER-Agent-Level-Evidence-Recall-Without-the-Agent](./)
- **Current PDF v1.0:** [Download manuscript](./paper/v1.0/PGER-Agent-Level-Evidence-Recall-Without-the-Agent-v1.0.pdf)
- **Evaluation package (browse here):** [evaluation-package](./evaluation-package/)
- **Paper and evaluation package (v1.0):** [doi:10.5281/zenodo.24738723](https://doi.org/10.5281/zenodo.24738723)
- **All versions (concept DOI):** [doi:10.5281/zenodo.24738722](https://doi.org/10.5281/zenodo.24738722)
- **arXiv:** pending endorsement

## Cite this work

Canonical citation DOI: **10.5281/zenodo.24738722**

```bibtex
@article{suresh2026pger,
  title   = {PGER: Agent-Level Evidence Recall Without the Agent. A Cost and Latency Evaluation of Multi-Hop Retrieval},
  author  = {Suresh, Vijay},
  year    = {2026},
  version = {1.0},
  doi     = {10.5281/zenodo.24738722},
  url     = {https://doi.org/10.5281/zenodo.24738722}
}
```

**Keywords:** multi-hop retrieval; retrieval-augmented generation; evaluation methodology;
cost and latency; Recall@5; cluster bootstrap; non-inferiority; MuSiQue; FRAMES; MultiHop-RAG.

## What it measures

Evidence Recall@5 (how much of the gold evidence a system places in its top five passages,
at most one per source document), measured API cost per question, and per-question response
time (median, tail and batch). Comparisons are paired, with 95% cluster-bootstrap intervals
over sub-question clusters. "Matches" means the lower end of the interval stays within
1.5 points of the comparator.

## Findings

- **Against the agent with its published (GPT) models:** evidence recall 91.69% vs 92.15%
  (difference −0.47 points, 95% interval [−1.31, +0.48]), within a 1.5-point non-inferiority
  margin. The margin was prespecified in the first study, where an earlier PGER configuration
  met it (93.30% vs 93.37%), and is applied to the second study retrospectively.
- **About 79% lower API cost** per question ($0.0084 vs $0.0400) and a **25% lower median
  response time** (18.0 s vs 24.0 s).
- **Against the same agent on PGER's own low-cost models:** evidence recall matched within
  the same margin, about 9% lower cost, and **about half the median response time**
  (18.0 s vs 35.4 s).
- Ahead of IRCoT by 21.6 points and HippoRAG 2 by 29.8 points.
- A diagnostic oracle on development data finds 6.17 of the 8.79 missing MuSiQue points
  inside PGER's own candidate pool, making selection the most promising target for further
  gains.
- More than a dozen follow-up experiments are reported, including those that did not beat
  the baseline, along with six practical lessons for evaluating retrieval systems under cost
  and time constraints.

## Reproducing

The evaluation package is in [`evaluation-package/`](./evaluation-package/) and, as
`pger-eval-v1.zip`, in the Zenodo record. It needs no network, API key or GPU:

```bash
cd evaluation-package
python3 code/reproduce.py            # ends with "CHECK ... PASS"
python3 code/reproduce.py --score MY.jsonl musique   # score your own system
```

It recomputes the benchmark statistics listed in its README from saved outputs, rebuilds
the FRAMES and MultiHop-RAG corpora from pinned public sources, and scores new systems under
the same rules. PGER's implementation (prompts, routing and system code) is not released, so
the package recomputes results but cannot re-run the system.

## Limitations worth knowing before citing

- The metric is evidence recall, not final-answer accuracy.
- Study 2's prespecified 1.0-point non-inferiority and superiority tests were not met; the
  1.5-point reading is retrospective and pooled, not per dataset.
- Intervals reflect question sampling, not run-to-run variability, and each system was scored
  in a single run.
- On MuSiQue, PGER's slowest 10% of questions and two batch runs took longer than the agent's.
- Cohorts are previously unused question IDs, not wholly unseen content.

## Licence

Paper and evaluation package: CC BY 4.0. Benchmark-derived content keeps its original licence
(MuSiQue CC BY 4.0, FRAMES Apache-2.0, MultiHop-RAG ODC-BY).
