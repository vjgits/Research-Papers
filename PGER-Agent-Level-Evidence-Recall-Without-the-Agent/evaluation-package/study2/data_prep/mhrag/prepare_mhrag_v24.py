"""MultiHop-RAG for the v2.4 fresh run (PREREG_V2.4_CANDIDATES.md amendment 8; built 27 Nov 2026 before any run on it). Free, no model calls.
Source: huggingface.co/datasets/yixuantt/MultiHopRAG @ 71ac0d0b (MultiHopRAG.json, corpus.json; sha256 pinned; licence ODC-BY).
Corpus, passage split and fact->passage mapping: identical to prepare_mhrag500.py (24 Nov; imported, not copied). Added field doc_id = the
  news article (index 0..608 in corpus.json); this is the document unit for the one-passage-per-document rule and for scoring.
Freshness: offsets 0-2399 were evaluated in Oct 2026 (V10-V12; a ranker trained on 0-399) -> TEST = every eligible question at offsets
  2400-2555 (never run or scored by any system). CALIBRATION = 100 eligible questions drawn by seed from offsets 0-399 (development use only).
Eligible: non-null query, every evidence fact mapped to passage(s), >= 2 distinct gold ARTICLES.
Primary metric (amendment 8): article-level recall@5 = % of a question's distinct gold articles with >= 1 passage in the final five.
  Secondary: fact-unit recall@5 (prepare_mhrag500 units; a unit is covered if any of its passages is in the five).
Usage: python -I prepare_mhrag_v24.py SRC_DIR OUT_DATA_DIR"""
import collections, hashlib, json, random, sys
from pathlib import Path
SRC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
base = Path(__file__).resolve().parent / 'prepare_mhrag500.py'
code = base.read_text().split('elig, stats')[0].replace('SRC, OUT, RES = (Path(a) for a in sys.argv[1:4])', 'pass')
g = {'SRC': SRC, '__file__': str(base)}; exec(code, g)
Q, A, corpus, by_title, map_fact = g['Q'], g['A'], g['corpus'], g['by_title'], g['map_fact']
art_of = {}
for k, a in enumerate(A):
    for r in by_title[a['title'].strip()]:
        art_of[r['source_id']] = k
for r in corpus:
    r['doc_id'] = f"mhrag_art_{art_of[r['source_id']]:03d}"
title_art = {a['title'].strip(): f'mhrag_art_{k:03d}' for k, a in enumerate(A)}
elig, stats = {}, collections.Counter()
for k, q in enumerate(Q):
    if q['question_type'] == 'null_query': stats['null'] += 1; continue
    units = [map_fact(e['title'], e['fact']) for e in q['evidence_list']]
    if any(u is None for u in units): stats['unmapped_fact'] += 1; continue
    arts = list(dict.fromkeys(title_art[e['title'].strip()] for e in q['evidence_list']))
    if len(arts) < 2: stats['one_gold_article'] += 1; continue
    units = list(dict.fromkeys(units)); ans = q['answer'].strip()
    elig[f'mhrag_{k:04d}'] = {'k': k, 'question': q['query'].strip(), 'type': q['question_type'], 'units': [list(u) for u in units],
                              'gold_articles': arts, 'answer': ans, 'yes_no': ans.lower() in ('yes', 'no')}
test = sorted(i for i, e in elig.items() if e['k'] >= 2400)
calib = sorted(random.Random('pger-v24-mhrag-calib100-2026-11-27').sample(sorted(i for i, e in elig.items() if e['k'] < 400), 100))
assert not set(test) & set(calib)
wj = lambda p, rows: Path(p).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
wj(OUT / 'corpus.jsonl', corpus)
for pre, sel in (('', test), ('calib_', calib)):
    wj(OUT / f'{pre}queries.jsonl', [{'id': i, 'question': elig[i]['question']} for i in sel])
    wj(OUT / f'{pre}references.jsonl', [{'id': i, 'type': elig[i]['type'], 'gold_articles': elig[i]['gold_articles'], 'gold_units': elig[i]['units'],
                                         'gold_source_ids': sorted({s for u in elig[i]['units'] for s in u})} for i in sel])
    wj(OUT / f'{pre}answers.jsonl', [{'id': i, 'answer': elig[i]['answer'], 'aliases': [], 'type': elig[i]['type'], 'yes_no': elig[i]['yes_no']} for i in sel])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
desc = lambda sel: {'n': len(sel), 'types': dict(collections.Counter(elig[i]['type'] for i in sel)),
                    'gold_articles': dict(collections.Counter(len(elig[i]['gold_articles']) for i in sel)),
                    'units_gt_articles': sum(len(elig[i]['units']) > len(elig[i]['gold_articles']) for i in sel), 'yes_no': sum(elig[i]['yes_no'] for i in sel)}
files = [f'{p}{n}.jsonl' for p in ('', 'calib_') for n in ('queries', 'references', 'answers')] + ['corpus.jsonl']
m = {'source': 'huggingface.co/datasets/yixuantt/MultiHopRAG @ 71ac0d0bd1f951d2d6b70311f7d2ae404e1ffa82', 'licence': 'ODC-BY',
     'source_sha256': g['PIN'], 'prepare_sha256': sha(__file__), 'base_prepare_sha256': sha(base), 'documents': len(corpus), 'articles': len(A),
     'eligibility': dict(stats, eligible=len(elig)), 'test': desc(test), 'calibration': desc(calib),
     'files_sha256': {n: sha(OUT / n) for n in files}}
json.dump(m, open(OUT / 'manifest.json', 'w'), indent=1); print(json.dumps({k: m[k] for k in ('documents', 'eligibility', 'test', 'calibration')}, indent=1))
