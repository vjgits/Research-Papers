"""Second dataset (paid step 1): MultiHop-RAG, frozen 500 + separate pilot 12. Free, deterministic, no model calls.
Source: huggingface.co/datasets/yixuantt/MultiHopRAG @ 71ac0d0b (MultiHopRAG.json, corpus.json; sha256 pinned below).
Corpus (fixed before sampling, independent of the sample): all 609 articles, split into passages of MuSiQue-like length
  (paragraphs packed greedily up to TARGET words; a paragraph longer than MAXW is split at sentence ends). Passage title =
  "<article title> | <source> | <YYYY-MM-DD>" (the queries name sources and dates; the same metadata for every system).
Gold: each evidence fact is mapped to the passage(s) that contain it (normalised substring; a fact split across a passage
  boundary maps to the consecutive passages covering it, which ALL count as one gold unit: covered if any of them is in the top 5).
  Gold units = distinct mapped units per question.
Eligible: non-null queries, every fact mapped, >= 2 distinct gold units. Pilot 12 and main 500: seeded, disjoint.
Usage: python -I prepare_mhrag500.py SRC_DIR OUT_DATA_DIR OUT_RESULTS_DIR"""
import collections, hashlib, json, random, re, sys
from pathlib import Path
SRC, OUT, RES = (Path(a) for a in sys.argv[1:4])
PIN = {'MultiHopRAG.json': '03cfb4926461f868684903aadc8024447bdda5bb3f6804741424cce338515bff',
       'corpus.json': '20b61b5ab84de84a927420c5d265b7ec8d859ae49980699958a787ade9e4d28f'}
TARGET, MAXW = 110, 150
SEED_MAIN, SEED_PILOT = 'pger-mhrag-main-2026-11-24', 'pger-mhrag-pilot-2026-11-24'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
for n, h in PIN.items(): assert sha(SRC / n) == h, f'{n} differs from the pinned file'
Q = json.load(open(SRC / 'MultiHopRAG.json')); A = json.load(open(SRC / 'corpus.json'))
assert (len(Q), len(A)) == (2556, 609)

def paras(body):
    ps = [p.strip() for p in re.split(r'\n+', body) if p.strip()]
    out = []
    for p in ps:
        if len(p.split()) <= MAXW: out.append(p); continue
        sents = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"“(])', p); cur = []
        for s in sents:
            if cur and len(' '.join(cur + [s]).split()) > TARGET: out.append(' '.join(cur)); cur = []
            cur.append(s)
        if cur: out.append(' '.join(cur))
    return out

def chunks(body):
    out, cur = [], []
    for p in paras(body):
        if cur and len(' '.join(cur + [p]).split()) > TARGET: out.append('\n'.join(cur)); cur = []
        cur.append(p)
    if cur: out.append('\n'.join(cur))
    return out

norm = lambda s: re.sub(r'\s+', ' ', re.sub(r'[^0-9a-z]+', ' ', s.lower())).strip()
corpus, by_title, seen = [], {}, set()
for a in A:
    title = f"{a['title'].strip()} | {a['source'].strip()} | {str(a['published_at'])[:10]}"
    rows = []
    for t in chunks(a['body']):
        sid = hashlib.md5((title + '\n' + t).encode()).hexdigest()
        if sid in seen: continue          # exact duplicate passage inside one article
        seen.add(sid); rows.append({'source_id': sid, 'title': title, 'text': t}); corpus.append(rows[-1])
    by_title[a['title'].strip()] = rows

def map_fact(title, fact):
    rows = by_title.get(title.strip()); f = norm(fact)
    if not rows or not f: return None
    N = [norm(r['text']) for r in rows]
    for k, n in enumerate(N):
        if f in n: return (rows[k]['source_id'],)
    for k in range(len(N)):                # spans a boundary: smallest run of consecutive passages containing it
        for j in range(k + 1, min(k + 4, len(N))):
            if f in ' '.join(N[k:j + 1]): return tuple(r['source_id'] for r in rows[k:j + 1])
    return None

elig, stats = [], collections.Counter()
for k, q in enumerate(Q):
    if q['question_type'] == 'null_query': stats['null'] += 1; continue
    units = [map_fact(e['title'], e['fact']) for e in q['evidence_list']]
    if any(u is None for u in units): stats['unmapped_fact'] += 1; continue
    units = list(dict.fromkeys(units))
    if len(units) < 2: stats['one_gold_unit'] += 1; continue
    stats['spanning_units'] += sum(len(u) > 1 for u in units)
    ans = q['answer'].strip()
    elig.append({'id': f'mhrag_{k:04d}', 'question': q['query'].strip(), 'type': q['question_type'], 'units': [list(u) for u in units],
                 'n_evidence': len(q['evidence_list']), 'answer': ans, 'yes_no': ans.lower() in ('yes', 'no')})
stats['eligible'] = len(elig)
ids = sorted(e['id'] for e in elig); E = {e['id']: e for e in elig}
pilot = random.Random(SEED_PILOT).sample(ids, 12)
rest = [i for i in ids if i not in set(pilot)]
main = sorted(random.Random(SEED_MAIN).sample(rest, 500))

OUT.mkdir(parents=True, exist_ok=True); RES.mkdir(parents=True, exist_ok=True)
def wj(p, rows): Path(p).write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
wj(OUT / 'corpus.jsonl', corpus)
for name, sel in (('', main), ('pilot_', pilot)):
    wj(OUT / f'{name}queries.jsonl', [{'id': i, 'question': E[i]['question']} for i in sel])
    wj(OUT / f'{name}references.jsonl', [{'id': i, 'type': E[i]['type'], 'n_gold': len(E[i]['units']), 'gold_units': E[i]['units'],
                                          'gold_source_ids': sorted({s for u in E[i]['units'] for s in u})} for i in sel])
    wj(OUT / f'{name}answers.jsonl', [{'id': i, 'answer': E[i]['answer'], 'aliases': [], 'type': E[i]['type'], 'yes_no': E[i]['yes_no']} for i in sel])
(RES / 'ids_main500.txt').write_text('\n'.join(main) + '\n'); (RES / 'ids_pilot12.txt').write_text('\n'.join(pilot) + '\n')
desc = lambda sel: {'types': dict(collections.Counter(E[i]['type'] for i in sel)), 'gold_units': dict(collections.Counter(len(E[i]['units']) for i in sel)),
                    'yes_no': sum(E[i]['yes_no'] for i in sel)}
L = sorted(len(r['text'].split()) for r in corpus)
man = {'source': 'huggingface.co/datasets/yixuantt/MultiHopRAG @ 71ac0d0bd1f951d2d6b70311f7d2ae404e1ffa82', 'source_sha256': PIN,
       'prepare_sha256': sha(__file__), 'passage_words': {'target': TARGET, 'max_para': MAXW, 'median': L[len(L) // 2], 'p90': L[int(.9 * len(L))], 'max': L[-1]},
       'documents': len(corpus), 'articles': len(A), 'eligibility': dict(stats), 'seeds': {'main': SEED_MAIN, 'pilot': SEED_PILOT},
       'main': desc(main), 'pilot': desc(pilot),
       'files_sha256': {n: sha(OUT / n) for n in ['corpus.jsonl', 'queries.jsonl', 'references.jsonl', 'answers.jsonl',
                                                   'pilot_queries.jsonl', 'pilot_references.jsonl', 'pilot_answers.jsonl']},
       'ids_sha256': {n: sha(RES / n) for n in ['ids_main500.txt', 'ids_pilot12.txt']}}
json.dump(man, open(OUT / 'manifest.json', 'w'), indent=1); json.dump(man, open(RES / 'manifest.json', 'w'), indent=1)
print(json.dumps({k: man[k] for k in ('passage_words', 'documents', 'eligibility', 'main', 'pilot')}, indent=1))
