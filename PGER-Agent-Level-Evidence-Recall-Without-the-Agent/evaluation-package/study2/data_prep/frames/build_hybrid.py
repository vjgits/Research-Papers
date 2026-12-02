"""FRAMES hybrid restricted corpus (free). Mechanical source rule, applied after alias resolution and before any score:
  for each canonical referenced article (Parasail alias table): MLCommons HTML (2026 snapshot) if the bundle has it -> generic extraction
  (mlc_extract.extract: headings, paragraphs, lists, wikitables with merged cells expanded, infoboxes); otherwise Parasail's text (2024).
No question information is used to choose a source. Provenance per article: source, revision id / last-edited date (MLCommons), sha256.
Passages: lines -> units (table rows carry "[Table: caption]"); units > 150 words split at sentence ends / 150-word windows; packed <= 120 words.
Usage: python -I build_hybrid.py"""
import json, re, os, sys, hashlib, urllib.parse, collections
import pandas as pd
sys.argv = ['x', '/tmp', '/dev/null', '/dev/null']; G = {}
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mlc_extract.py')).read().split("if __name__ == '__main__':")[0], G); extract = G['extract']
EX = 'WORKDIR/mlc/ex'; MAP = json.load(open('WORKDIR/mlc/dl/doc_html/url_mapping.json'))
OUT = 'WORKDIR/data/frames_hybrid'; EV = 'WORKDIR/frames_work/evaluator_hybrid'; os.makedirs(OUT, exist_ok=True); os.makedirs(EV, exist_ok=True)
alias = json.load(open('WORKDIR/frames_work/evaluator/article_aliases.json'))
def norm(u):
    u = str(u).strip().split('#')[0]; u = urllib.parse.unquote(u); u = re.sub(r'^https?://(en\.)?(m\.)?wikipedia\.org/wiki/', '', u).replace(' ', '_').rstrip('/')
    return (u[:1].upper() + u[1:]) if u else u
# MLCommons: canonical -> file
mfile = {}
for fn in sorted(os.listdir(EX)):
    url = MAP.get(fn[:-len('.html')]) or ('https://en.wikipedia.org/wiki/' + fn[len('en.wikipedia.org_wiki_'):-len('.html')])
    c = alias.get(norm(url))
    if c and c not in mfile:
        mfile[c] = fn
# Parasail: canonical -> text
P = pd.read_parquet('WORKDIR/frames_src/parasail.parquet'); ptxt = {}
for _, r in P.iterrows():
    c = alias.get(norm(r['link']))
    t = str(r['text'] or '')
    if c and len(t.strip()) >= 50 and c not in ptxt:
        ptxt[c] = t
canon = sorted(set(alias.values()))
words = lambda s: len(s.split())
def split_long(u):
    if words(u) <= 150: return [u]
    out, cur = [], []
    for s in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"(])', u):
        w = s.split(); pieces = [' '.join(w[j:j + 150]) for j in range(0, len(w), 150)] if len(w) > 150 else [s]
        for s2 in pieces:
            if cur and words(' '.join(cur + [s2])) > 150: out.append(' '.join(cur)); cur = []
            cur.append(s2)
    if cur: out.append(' '.join(cur))
    return out
def passages(text):
    units, cap = [], None
    for line in [x.strip() for x in text.split('\n') if x.strip()]:
        if line.startswith('Table: '): cap = line[7:][:80]; units.append(line); continue
        if line.startswith('\u00a7 '):
            line = f'[Table: {cap or "table"}] ' + line[2:]
        else:
            cap = None
        units += split_long(line)
    out, cur = [], []
    for u in units:
        if cur and words(' '.join(cur + [u])) > 120: out.append(' '.join(cur)); cur = []
        cur.append(u)
    if cur: out.append(' '.join(cur))
    return out
corpus, art_pass, seen, prov = [], collections.defaultdict(list), set(), {}
for c in canon:
    title = c.replace('_', ' ')
    if c in mfile:
        raw = open(os.path.join(EX, mfile[c]), 'rb').read(); html = raw.decode('utf-8', errors='replace'); text = extract(html)
        rv = re.search(r'"wgRevisionId":(\d+)', html); le = re.search(r'This page was last edited on (\d+ \w+ \d{4})', html)
        prov[c] = {'source': 'mlcommons', 'file': mfile[c], 'revision_id': int(rv.group(1)) if rv else None, 'last_edited': le.group(1) if le else None,
                   'sha256': hashlib.sha256(raw).hexdigest(), 'words': words(text)}
    elif c in ptxt:
        text = ptxt[c]; prov[c] = {'source': 'parasail', 'revision_id': None, 'snapshot': 'Oct 2024 (dataset card)', 'sha256': hashlib.sha256(text.encode()).hexdigest(), 'words': words(text)}
    else:
        prov[c] = {'source': 'missing'}; continue
    for pt in passages(text):
        sid = hashlib.md5(f'{title}\n{pt}'.encode()).hexdigest()
        if sid not in seen:
            seen.add(sid); corpus.append({'source_id': sid, 'title': title, 'text': pt})
        art_pass[c].append(sid)
w = lambda p, rows: open(p, 'w').write(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in rows))
w(OUT + '/corpus.jsonl', corpus)
import shutil
for f in ('queries.jsonl', 'splits.json'):
    shutil.copy('WORKDIR/data/frames/' + f, OUT + '/' + f)
shutil.copy('WORKDIR/frames_work/evaluator/gold_articles.jsonl', EV + '/gold_articles.jsonl')
json.dump(art_pass, open(EV + '/article_passages.json', 'w')); json.dump(prov, open(OUT + '/provenance.json', 'w'), indent=0)
gold = [json.loads(l) for l in open(EV + '/gold_articles.jsonl')]
miss_q = [(g['id'], [a for a in g['gold_articles'] if a.startswith('MISSING') or prov.get(a, {}).get('source') == 'missing']) for g in gold]
miss_q = [m for m in miss_q if m[1]]
sha = lambda p: hashlib.sha256(open(p, 'rb').read()).hexdigest()
wl = sorted(words(c['text']) for c in corpus)
man = {'setting': 'FRAMES hybrid restricted corpus (MLCommons 2026 HTML where present, else Parasail Oct-2024 text)',
       'rule': 'MLCommons whenever the canonical article exists in the bundle; else Parasail; chosen after alias resolution, no question information',
       'articles': {k: v for k, v in collections.Counter(p['source'] for p in prov.values()).items()}, 'passages': len(corpus),
       'passage_words': {'median': wl[len(wl) // 2], 'p90': wl[int(.9 * len(wl))], 'p99': wl[int(.99 * len(wl))], 'max': wl[-1]},
       'table_row_passages': sum(1 for c in corpus if '[Table:' in c['text']), 'questions_with_missing_required_article': miss_q,
       'files_sha256': {f: sha(OUT + '/' + f) for f in ('corpus.jsonl', 'queries.jsonl', 'splits.json', 'provenance.json')},
       'evaluator_sha256': {f: sha(EV + '/' + f) for f in ('gold_articles.jsonl', 'article_passages.json')},
       'mlcommons_bundle_md5': 'v41-results/frames_prep/mlc_bundle.md5', 'extraction': 'v41-experiments/frames/mlc_extract.py'}
json.dump(man, open(OUT + '/manifest.json', 'w'), indent=1); print(json.dumps(man, indent=1))
