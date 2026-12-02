"""Builds the FRAMES restricted-corpus retrieval set (PGER transfer screen). Free.
Corpus: every article in parasail-ai/frames-benchmark-wikipedia @7aae708 (one corpus for all questions; no question ids or
frames_prompt_id anywhere in files the system reads). Passages: article text split at newlines into paragraphs; consecutive paragraphs
packed up to 120 words; a paragraph over 150 words split at sentence ends into pieces of <= 150 words. Title = article title.
source_id = md5(title \\n text) (PGER convention). Evaluator-only: gold article sets per question, article -> passage ids."""
import pandas as pd, json, hashlib, re, random, collections, ast, urllib.parse, sys
OUT = 'WORKDIR/data/frames'; EV = 'WORKDIR/frames_work/evaluator'
import os; os.makedirs(EV, exist_ok=True); os.makedirs(OUT, exist_ok=True)
P = pd.read_parquet('WORKDIR/frames_src/parasail.parquet'); T = pd.read_csv('WORKDIR/frames_src/frames_test.tsv', sep='\t')
def norm(u):
    u = str(u).strip().split('#')[0]; u = urllib.parse.unquote(u); u = re.sub(r'^https?://(en\.)?(m\.)?wikipedia\.org/wiki/', '', u).replace(' ', '_').rstrip('/')
    return (u[:1].upper() + u[1:]) if u else u
words = lambda s: len(s.split())
def sent_split(p):
    return re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"(])', p)
def passages(text):
    paras = [x.strip() for x in text.split('\n') if x.strip()]; units = []
    for p in paras:
        if words(p) <= 150:
            units.append(p); continue
        cur = []
        sents = []
        for s0 in sent_split(p):
            w0 = s0.split(); sents += [' '.join(w0[j:j + 150]) for j in range(0, len(w0), 150)] if len(w0) > 150 else [s0]
        for s in sents:
            if cur and words(' '.join(cur + [s])) > 150:
                units.append(' '.join(cur)); cur = []
            cur.append(s)
        if cur: units.append(' '.join(cur))
    out, cur = [], []
    for u in units:
        if cur and words(' '.join(cur + [u])) > 120:
            out.append(' '.join(cur)); cur = []
        cur.append(u)
    if cur: out.append(' '.join(cur))
    return out
corpus, art_pass, alias, seen, by_text = [], collections.defaultdict(list), {}, set(), {}
empty_rows = []
for _, r in P.iterrows():
    txt = str(r['text'] or ''); title = str(r['title']).replace('_', ' ')
    keys = [norm(r['link'])] + [norm(u) for u in r['original_link']]
    if len(txt.strip()) < 50:
        empty_rows.append(keys[0]); continue
    th = hashlib.md5(txt.encode()).hexdigest(); canon = by_text.setdefault(th, keys[0])   # identical text = same article
    for k in keys: alias.setdefault(k, canon)
    if canon != keys[0]:
        continue  # duplicate row of an article already stored: aliases kept, text not stored twice
    for ptxt in passages(txt):
        sid = hashlib.md5(f'{title}\n{ptxt}'.encode()).hexdigest()
        if sid not in seen:
            seen.add(sid); corpus.append({'source_id': sid, 'title': title, 'text': ptxt})
        art_pass[canon].append(sid)   # mapping kept even when the passage text was already stored
# questions (text only to the system); gold article sets for the evaluator only
Q, G = [], []
for _, r in T.iterrows():
    n = int(r['Unnamed: 0']); raw = []
    try: links = ast.literal_eval(r['wiki_links'])
    except Exception: links = []
    for x in list(links) + [r[c] for c in T.columns if c.startswith('wikipedia_link_')]:
        if isinstance(x, str): raw += [p.strip().strip("',\"[] ") for p in re.split(r',?\s*(?=https?://)', x) if p.strip().startswith('http')]
    rawk = list(dict.fromkeys(norm(x) for x in raw if 'wikipedia.org/wiki/' in x and norm(x)))
    refs_ = []
    for k in rawk:
        optional = 'NOT_REQUIRED' in k
        base = re.sub(r'_\(NOT_REQUIRED,_BUT_HELPFUL\)$', '', k) if optional else k
        refs_.append({'raw': k, 'article': alias.get(base), 'optional': optional})
    req = [x for x in refs_ if not x['optional']]
    arts = list(dict.fromkeys(x['article'] or ('MISSING:' + x['raw']) for x in req))
    qid = f'frames__{n:03d}'
    Q.append({'id': qid, 'question': str(r['Prompt']).strip()})
    G.append({'id': qid, 'references': refs_, 'gold_articles': arts, 'missing_from_corpus': [a for a in arts if a.startswith('MISSING:')], 'n_articles': len(arts),
              'reasoning_types': [t.strip() for t in str(r['reasoning_types']).split('|')], 'answer': str(r['Answer'])})
w = lambda p, rows: open(p, 'w').write(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in rows))
w(OUT + '/corpus.jsonl', corpus); w(OUT + '/queries.jsonl', Q)
w(EV + '/gold_articles.jsonl', G); json.dump({k: v for k, v in art_pass.items()}, open(EV + '/article_passages.json', 'w')); json.dump(alias, open(EV + '/article_aliases.json', 'w'))
# frozen splits: seeded, stratified by (more than 5 articles?, first reasoning type)
strata = collections.defaultdict(list)
for g in G:
    strata[(g['n_articles'] > 5, g['reasoning_types'][0])].append(g['id'])
rng = random.Random('pger-frames-splits-2026-11-21'); order = []
for k in sorted(strata):
    ids = sorted(strata[k]); rng.shuffle(ids); strata[k] = ids
# systematic proportional placement: item j of a stratum of size n sits at (j + u)/n, u seeded in [0,1); sort all by position
pl = []
for k in sorted(strata):
    n = len(strata[k])
    for j, i in enumerate(strata[k]):
        pl.append(((j + rng.random()) / n, i))
order = [i for _, i in sorted(pl)]
splits = {'pilot': order[:10], 'screen': order[10:60], 'confirmation_order': order[60:], 'rule': 'seed pger-frames-splits-2026-11-21; strata (n_articles>5, first reasoning type); systematic proportional placement; confirmation = first N of confirmation_order, N fixed before any screen result'}
json.dump(splits, open(OUT + '/splits.json', 'w'), indent=1)
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
man = {'sources': {'google/frames-benchmark': {'revision': '58d9fb6330f3ab1316d1eca12e5e8ef23dcc22ef', 'file': 'test.tsv', 'sha256': sha('WORKDIR/frames_src/frames_test.tsv')},
                   'parasail-ai/frames-benchmark-wikipedia': {'revision': '7aae7084416224f1530aaae5b6fda673787f4122', 'file': 'data/train-00000-of-00001.parquet', 'sha256': sha('WORKDIR/frames_src/parasail.parquet'), 'retrieved': 'Oct 2024 per dataset card'}},
       'articles': len(art_pass), 'aliases': len(alias), 'empty_rows_skipped': empty_rows, 'passages': len(corpus),
       'passage_words': {'median': sorted(words(c['text']) for c in corpus)[len(corpus)//2], 'p90': sorted(words(c['text']) for c in corpus)[int(.9*len(corpus))], 'p99': sorted(words(c['text']) for c in corpus)[int(.99*len(corpus))], 'max': max(words(c['text']) for c in corpus)},
       'passages_shared_by_several_articles': sum(1 for c in collections.Counter(p for v in art_pass.values() for p in v).values() if c > 1),
       'optional_references': [(g['id'], [x['raw'] for x in g['references'] if x['optional']]) for g in G if any(x['optional'] for x in g['references'])],
       'questions': len(Q), 'files_sha256': {f: sha(OUT + '/' + f) for f in ('corpus.jsonl', 'queries.jsonl', 'splits.json')},
       'evaluator_files_sha256': {f: sha(EV + '/' + f) for f in ('gold_articles.jsonl', 'article_passages.json', 'article_aliases.json')}}
json.dump(man, open(OUT + '/manifest.json', 'w'), indent=1); print(json.dumps(man, indent=1))
print('split strata check:', {s: dict(collections.Counter((next(g for g in G if g['id']==i)['n_articles']>5) for i in v)) for s, v in (('pilot', splits['pilot']), ('screen', splits['screen']))})
print('types in screen:', dict(collections.Counter(t for i in splits['screen'] for t in next(g for g in G if g['id']==i)['reasoning_types'])))
print('missing-article questions:', [(g['id'], g['missing_from_corpus']) for g in G if g['missing_from_corpus']])
