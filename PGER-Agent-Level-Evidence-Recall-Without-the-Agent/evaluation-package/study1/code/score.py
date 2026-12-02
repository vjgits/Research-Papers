"""Cluster-aware scorer for multi-hop retrieval (Recall@5) and paired timing.

Recall@5 per question = |gold passages among the first 5 returned| / |gold passages|; an empty list counts as a miss.
Paired comparisons use a bootstrap over CLUSTERS of questions that share a constituent sub-question
(clusters/musique_ans_subq_clusters.jsonl), 10,000 resamples, 2.5/97.5 percentiles, fixed string seeds.

Usage
  python code/score.py recall  PRED.jsonl [--systems A,B,...] [--pairs A:B:seed,...] [--ids splits/test500_ids.txt] [--margin 1.5]
  python code/score.py timing  outputs/timing100_seconds.jsonl SESSION [--pairs A:B:seed,...]
PRED.jsonl: one JSON object per line: {"id": ..., "<system>": [passage ids in rank order], ...}  (see outputs/top5.jsonl).
Run from the release root. Standard library only.
"""
import argparse, collections, json, random, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rd = lambda p: [json.loads(l) for l in open(p) if l.strip()]


def clusters():
    return {r['id']: r['cluster'] for r in rd(ROOT / 'clusters/musique_ans_subq_clusters.jsonl')}


def boot(d, Q, cl, seed, stat):
    groups = collections.defaultdict(list)
    for i in Q: groups[cl[i]].append(i)
    gs = list(groups.values()); rng = random.Random(seed); vals = []
    for _ in range(10000):
        pick = [i for _ in gs for i in gs[rng.randrange(len(gs))]]; vals.append(stat([d[i] for i in pick]))
    vals.sort(); return [vals[249], vals[9749]], len(gs)


def recall(a):
    refs = {r['id']: r for r in rd(ROOT / 'data/references.jsonl')}
    Q = Path(a.ids).read_text().split() if a.ids else sorted(refs)
    P = {r['id']: r for r in rd(a.pred)}
    systems = a.systems.split(',') if a.systems else [k for k in next(iter(P.values())) if k != 'id']
    rec = lambda t, i: len(set(refs[i]['gold_source_ids']) & set((t or [])[:5])) / len(refs[i]['gold_source_ids'])
    S = {s: {i: rec(P.get(i, {}).get(s), i) for i in Q} for s in systems}
    out = {'n': len(Q), 'recall@5': {s: 100 * statistics.mean(S[s].values()) for s in systems},
           'all_gold_in_top5_pct': {s: 100 * statistics.mean(v == 1 for v in S[s].values()) for s in systems},
           'by_hops': {s: {h: 100 * statistics.mean([S[s][i] for i in Q if refs[i]['hops'] == h] or [0]) for h in (2, 3, 4)} for s in systems}}
    cl = clusters()
    for spec in (a.pairs.split(',') if a.pairs else []):
        x, y, seed = spec.split(':'); d = {i: S[x][i] - S[y][i] for i in Q}
        ci, ng = boot(d, Q, cl, seed, lambda v: sum(v) / len(v)); ci = [100 * c for c in ci]
        o = {'delta': 100 * statistics.mean(d.values()), 'ci95_cluster': ci, 'clusters': ng,
             'better': sum(v > 0 for v in d.values()), 'worse': sum(v < 0 for v in d.values()),
             'reading': 'superiority' if ci[0] > 0 else 'inferiority' if ci[1] < 0 else 'not established (interval includes 0)'}
        if a.margin is not None: o['non_inferior_at_margin'] = {'margin': a.margin, 'established': ci[0] > -a.margin}
        out[f'{x} - {y}'] = o
    print(json.dumps(out, indent=1))


def timing(a):
    rows = rd(a.pred); T = collections.defaultdict(dict)
    for r in rows:
        for s, v in r[a.session].items():
            if v is not None: T[s][r['id']] = v
    stats = lambda v: {'n': len(v), 'median_s': statistics.median(v), 'p90_s': sorted(v)[int(0.9 * len(v))]}
    out = {s: stats(list(T[s].values())) for s in T}; cl = clusters(); order = [r['id'] for r in rows]
    for spec in (a.pairs.split(',') if a.pairs else []):
        x, y, seed = spec.split(':'); Q = [i for i in order if i in T[x] and i in T[y]]; d = {i: T[x][i] - T[y][i] for i in Q}
        ci, _ = boot(d, Q, cl, seed, statistics.median)
        out[f'{x} - {y}'] = {'n': len(Q), 'median_diff_s': statistics.median(d.values()), 'ci95_cluster_s': ci,
                             'x_faster_count': sum(v < 0 for v in d.values())}
    print(json.dumps(out, indent=1))


ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['recall', 'timing']); ap.add_argument('pred'); ap.add_argument('session', nargs='?')
ap.add_argument('--systems'); ap.add_argument('--pairs'); ap.add_argument('--ids'); ap.add_argument('--margin', type=float)
a = ap.parse_args(); (recall if a.mode == 'recall' else timing)(a)
