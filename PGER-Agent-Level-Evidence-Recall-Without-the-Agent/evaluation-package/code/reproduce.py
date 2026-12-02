"""Recompute the paper's numbers from this package alone (Python 3 standard library only).
Covers Study 1 (via study1/code/score.py), Study 2 (recall, intervals, prespecified and retrospective margins, per-hop, all-evidence,
fact units, latency, batch time, cost) and the development results whose per-question scores are released. See README "What the check
verifies" for the exact list.
Usage: python code/reproduce.py            -> prints every number and PASS/FAIL against code/expected_numbers.json
       python code/reproduce.py --score MY.jsonl DATASET   (DATASET = musique | frames | mhrag)
         MY.jsonl: one row per Study 2 test question: {"id": ..., "five": [up to five passage ids from the released corpus manifest]}.
         The scorer rejects missing or extra questions, duplicate ids, more than five passages, repeated passages, passage ids that are
         not in the corpus manifest and two passages from one source document; it never truncates. Lists shorter than five are allowed
         (the protocol fills from the system's own ranking but cannot invent a fifth source document) and are counted in the output."""
import collections, json, random, statistics as st, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; S2 = ROOT / 'study2'; DV = ROOT / 'development'
rd = lambda p: [json.loads(l) for l in open(p) if l.strip()]
SYSTEMS = ['PGER-DS+', 'AgenticSAG2_published', 'AgenticSAG2_matched', 'IRCoT', 'HippoRAG2']

class Scorer:
    """Recall@5 of one question = % of its gold evidence units covered by the (at most five, de-duplicated) passages."""
    def __init__(self, ds):
        self.ds = ds
        if ds == 'musique': self.G = {r['id']: set(r['gold_passages']) for r in rd(S2 / 'gold/musique_gold.jsonl')}
        elif ds == 'frames':
            self.G = {r['id']: r['gold_articles'] for r in rd(S2 / 'gold/frames_gold.jsonl')}
            self.own = json.load(open(S2 / 'gold/frames_passage_to_articles.json'))
        else:
            R = rd(S2 / 'gold/mhrag_gold.jsonl'); self.G = {r['id']: r['gold_articles'] for r in R}; self.U = {r['id']: r['gold_units'] for r in R}
            self.doc = json.load(open(S2 / 'gold/mhrag_passage_to_article.json'))
    def __call__(self, i, five, units=False):
        five = list(dict.fromkeys(five))[:5]
        if self.ds == 'musique': g = self.G[i]; return 100.0 * len(g & set(five)) / len(g)
        if self.ds == 'frames':
            got = set().union(*(set(self.own.get(p, [])) for p in five)) if five else set()
            return 100.0 * sum(a in got for a in self.G[i]) / len(self.G[i])
        if units: u = self.U[i]; return 100.0 * sum(any(p in five for p in x) for x in u) / len(u)
        got = {self.doc[p] for p in five if p in self.doc}; g = self.G[i]; return 100.0 * sum(a in got for a in g) / len(g)

def ci(per, a, b, dsets, n=10000, seed=20261127):
    """Paired cluster bootstrap (identical to the committed report code): resample clusters within each dataset, pool by question."""
    if not dsets: return None
    rng = random.Random(seed); groups = []
    for ds in dsets:
        sc, clus, ids = per[ds]
        if a not in sc or b not in sc: return None
        g = collections.defaultdict(list)
        for i in ids: g[clus[i]].append(sc[a][i] - sc[b][i])
        groups.append(list(g.values()))
    pt = st.mean(x for G in groups for c in G for x in c); bs = []
    for _ in range(n):
        xs = [x for G in groups for c in (rng.choice(G) for _ in G) for x in c]; bs.append(sum(xs) / len(xs))
    bs.sort(); return {'diff': round(pt, 2), 'ci95': [round(bs[int(.025 * n)], 2), round(bs[int(.975 * n) - 1], 2)]}

def pct(v, q):
    v = sorted(v); k = (len(v) - 1) * q / 100; f = int(k); c = min(f + 1, len(v) - 1); return v[f] + (v[c] - v[f]) * (k - f)

def study2():
    out, per = {'recall': {}, 'all_evidence': {}, 'by_hop_musique': {}, 'latency': {}}, {}
    CL = {r['id']: r['cluster'] for r in rd(S2 / 'clusters/musique_test_clusters.jsonl')}
    for ds in ('musique', 'frames', 'mhrag'):
        ids = (S2 / f'splits/{ds}_test_ids.txt').read_text().split(); S = Scorer(ds)
        F = {r['id']: r for r in rd(S2 / f'outputs/final5_{ds}.jsonl')}; T = {r['id']: r for r in rd(S2 / f'outputs/seconds_{ds}.jsonl')}
        systems = [s for s in SYSTEMS if s in F[ids[0]]]
        sc = {s: {i: (S(i, F[i][s]) if F[i][s] else 0.0) for i in ids} for s in systems}
        per[ds] = (sc, {i: (CL[i] if ds == 'musique' else f'{ds}:{i}') for i in ids}, ids)
        out['recall'][ds] = {s: round(st.mean(sc[s].values()), 2) for s in systems}
        out['all_evidence'][ds] = {s: round(100 * st.mean(v >= 100 - 1e-9 for v in sc[s].values()), 1) for s in systems}
        out['latency'][ds] = {s: {'median': round(st.median(v), 1), 'p90': round(pct(v, 90), 1)} for s in systems
                              for v in [[T[i][s] for i in ids if T[i].get(s) is not None]] if v}
        if ds == 'musique':
            out['by_hop_musique'] = {s: {h: round(st.mean(sc[s][i] for i in ids if i[0] == h), 1) for h in '234'} for s in systems}
        if ds == 'mhrag':
            out['mhrag_fact_units'] = {s: round(st.mean((S(i, F[i][s], units=True) if F[i][s] else 0.0) for i in ids), 2) for s in systems}
    pooled_ids = sum(len(per[d][2]) for d in per)
    out['recall']['pooled'] = {s: round(sum(sum(per[d][0][s].values()) for d in per) / pooled_ids, 2) for s in SYSTEMS[:3]}
    out['claims'] = {}
    for name, dsets in (('pooled', ['musique', 'frames', 'mhrag']), ('musique', ['musique']), ('frames', ['frames']), ('mhrag', ['mhrag'])):
        out['claims'][name] = {'vs_published': ci(per, 'PGER-DS+', 'AgenticSAG2_published', dsets), 'vs_matched': ci(per, 'PGER-DS+', 'AgenticSAG2_matched', dsets),
                               'vs_IRCoT': ci(per, 'PGER-DS+', 'IRCoT', dsets), 'vs_HippoRAG2': ci(per, 'PGER-DS+', 'HippoRAG2', [d for d in dsets if d != 'frames'])}
    return out

def study1():
    """Runs Study 1's own (pre-registered) scorer and extracts the numbers the paper reports."""
    run = lambda *a: json.loads(subprocess.run([sys.executable, str(ROOT / 'study1/code/score.py'), *a], cwd=ROOT / 'study1',
                                               capture_output=True, text=True, check=True).stdout)
    r = run('recall', 'outputs/top5.jsonl', '--ids', 'splits/test500_ids.txt', '--margin', '1.5',
            '--pairs', 'PGER:AgenticSAG2_published:p6-primary,PGER:AgenticSAG2_matched:p6-secondary')
    p = r['PGER - AgenticSAG2_published']
    t = run('timing', 'outputs/timing100_seconds.jsonl', 'retiming_one_session', '--pairs', 'PGER:AgenticSAG2_published:rt-g')
    tp = t['PGER - AgenticSAG2_published']
    q = r['PGER - AgenticSAG2_matched']
    C = json.load(open(ROOT / 'study1/outputs/cost_summary.json'))['cost_per_question_usd']
    return {'recall': {k: round(v, 2) for k, v in r['recall@5'].items()},
            'vs_matched': {'diff': round(q['delta'], 2), 'ci95': [round(x, 2) for x in q['ci95_cluster']]},
            'usd_per_q': {k: round(v[0] if isinstance(v, list) else v, 4) for k, v in C.items()},
            'vs_published': {'diff': round(p['delta'], 2), 'ci95': [round(x, 2) for x in p['ci95_cluster']],
                             'non_inferior_1_5': p['non_inferior_at_margin']['established']},
            'retiming_median_diff_s': {'diff': round(tp['median_diff_s'], 1), 'ci95': [round(x, 1) for x in tp['ci95_cluster_s']]}}

def study2_extra(s2):
    """Pooled latency, batch time, cost, and the 1.0 (prespecified) and 1.5 (retrospective) margin checks."""
    out = {}
    T = {ds: {r['id']: r for r in rd(S2 / f'outputs/seconds_{ds}.jsonl')} for ds in ('musique', 'frames', 'mhrag')}
    ids = {ds: (S2 / f'splits/{ds}_test_ids.txt').read_text().split() for ds in T}
    out['pooled_median_s'] = {s: round(st.median([T[d][i][s] for d in T for i in ids[d] if T[d][i].get(s) is not None]), 1)
                              for s in SYSTEMS[:3]}
    C = json.load(open(S2 / 'outputs/cost_summary.json'))['cost']
    out['batch_minutes'] = {d: {s: round(C[d][s]['run_seconds'] / 60, 1) for s in SYSTEMS[:3]} for d in C}
    out['usd_per_q'] = {d: {s: round(C[d][s].get('usd_per_q_incl_index', C[d][s]['usd_per_q']), 4) for s in C[d]} for d in C}
    n = sum(len(v) for v in ids.values())
    out['usd_per_q']['pooled'] = {s: round(sum(C[d][s]['usd_total'] for d in C) / n, 4) for s in SYSTEMS[:3]}
    m = {}
    for name, c in s2['claims'].items():
        m[name] = {k: {'lower': c[k]['ci95'][0], 'within_1_0': c[k]['ci95'][0] > -1.0, 'within_1_5': c[k]['ci95'][0] > -1.5}
                   for k in ('vs_published', 'vs_matched')}
    out['margins'] = m
    return out

def development():
    out = {}
    for c in ('dev_musique', 'dev_frames', 'calib_musique', 'calib_mhrag'):
        R = rd(DV / f'scores/{c}_deployed_and_oracles.jsonl'); o = {'n': len(R), 'deployed': round(st.mean(r['deployed_recall'] for r in R), 2)}
        if 'oracle_best_5' in R[0]:
            for k in ('oracle_one_swap', 'oracle_two_swap', 'oracle_best_5'): o[k] = round(st.mean(r[k] for r in R), 2)
            o['questions_with_headroom'] = sum(r['oracle_best_5'] > r['deployed_recall'] + 0.01 for r in R)
        out[c] = o
    P = rd(DV / 'scores/proof_repair_phase1a_dev_musique.jsonl'); d = [r['repair_recall'] - r['deployed_recall'] for r in P]
    out['proof_repair'] = {'delta_pp': round(st.mean(d), 2), 'fixed': sum(x > 1e-9 for x in d), 'broken': sum(x < -1e-9 for x in d)}
    V = rd(DV / 'scores/provider_study_dev_musique_57.jsonl'); m = lambda k: st.mean(r[k] for r in V)
    out['provider_study_57'] = {k: round(m(k), 2) for k in ('logged_recall', 'DEFAULT_recall', 'SAIL_recall', 'PEARL_recall')}
    for name in ('1b_pick_aware_trees', '2_question_passage', '3_hop_conditioned', '4_joint_set'):
        R = rd(DV / f'scores/trained_selector_{name}_dev_musique.jsonl'); base = st.mean(r['baseline'] for r in R)
        out[f'trained_selector_{name}'] = {k: round(st.mean(r[k] for r in R) - base, 2) for k in R[0] if k not in ('id', 'baseline')}
    return out

def check(got, exp, path=''):
    bad = []
    if isinstance(exp, dict):
        for k, v in exp.items(): bad += check(got.get(k) if isinstance(got, dict) else None, v, f'{path}/{k}')
    elif isinstance(exp, list): bad += [] if got == exp else [f'{path}: got {got} expected {exp}']
    elif got is None or abs(got - exp) > 0.021: bad.append(f'{path}: got {got} expected {exp}')
    return bad

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '--score':
        if len(sys.argv) != 4 or sys.argv[3] not in ('musique', 'frames', 'mhrag'): sys.exit(__doc__)
        ds = sys.argv[3]; S = Scorer(ds); R = rd(sys.argv[2]); errs = []
        want = (S2 / f'splits/{ds}_test_ids.txt').read_text().split(); got_ids = [r.get('id') for r in R]
        dup = [i for i, c in collections.Counter(got_ids).items() if c > 1]
        if dup: errs.append(f'{len(dup)} duplicate question ids, e.g. {dup[:3]}')
        if set(want) - set(got_ids): errs.append(f'{len(set(want) - set(got_ids))} test questions missing')
        if set(got_ids) - set(want): errs.append(f'{len(set(got_ids) - set(want))} ids are not Study 2 {ds} test questions')
        # Source document of every corpus passage (ids only). MuSiQue: each passage is its own source document.
        if ds == 'musique': SRC = {r['source_id']: r['source_id'] for r in rd(S2 / 'data/musique_corpus.jsonl')}
        elif ds == 'frames': SRC = json.load(open(S2 / 'gold/frames_passage_to_source.json'))
        else: SRC = S.doc
        short = 0
        for r in R:
            five = r.get('five'); i = r.get('id')
            if not isinstance(five, list) or not all(isinstance(p, str) for p in five): errs.append(f'{i}: "five" must be a list of passage ids'); continue
            if len(five) > 5: errs.append(f'{i}: {len(five)} passages (maximum 5; nothing is truncated)')
            if len(set(five)) != len(five): errs.append(f'{i}: repeated passage id')
            unk = [p for p in five if p not in SRC]
            if unk: errs.append(f'{i}: passage ids not in the {ds} corpus manifest: {unk[:2]}'); continue
            if len({SRC[p] for p in five}) != len(five): errs.append(f'{i}: two passages from the same source document')
            short += len(five) < 5
        if errs:
            print(f'REJECTED: {len(errs)} problem(s); nothing was scored.'); [print('  ', e) for e in errs[:20]]; sys.exit(2)
        v = [S(r['id'], r['five']) for r in R]
        print(json.dumps({'dataset': ds, 'n': len(v), 'lists_shorter_than_5': short, 'recall_at_5': round(st.mean(v), 2),
                          'all_evidence_pct': round(100 * st.mean(x >= 100 - 1e-9 for x in v), 1)})); sys.exit(0)
    s2 = study2(); s2.update(study2_extra(s2))
    got = {'study1': study1(), 'study2': s2, 'development': development()}
    print(json.dumps(got, indent=1))
    exp = json.load(open(ROOT / 'code/expected_numbers.json')); bad = check(got, exp)
    print('\nCHECK against code/expected_numbers.json:', 'PASS' if not bad else f'FAIL ({len(bad)})'); [print('  ', b) for b in bad]
    sys.exit(1 if bad else 0)
