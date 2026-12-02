"""Generic table-preserving text extraction for the MLCommons FRAMES HTML bundle (free), plus a fidelity check against the same HTML.
Rules (identical for every article): drop scripts, styles, edit links, reference markers, navboxes, reference lists and site chrome; keep
section headings ("Section: ..."), paragraphs and list items in order; render each wikitable row as "Header: value; Header: value" (rows
without headers as "value | value") under a "Table: <caption or section>" line; render infobox rows as "Label: value".
Usage: python -I mlc_extract.py EXTRACT_DIR SAMPLE_FILE_LIST OUT_JSON"""
import json, os, re, sys
from bs4 import BeautifulSoup
EX, SAMPLE, OUT = sys.argv[1:4]
clean = lambda s: re.sub(r'\s+', ' ', re.sub(r'\[\d+\]|\[[a-z]\]|\[citation needed\]', '', s)).strip()
def extract(html):
    soup = BeautifulSoup(html, 'lxml')
    body = soup.select_one('#mw-content-text .mw-parser-output') or soup.select_one('.mw-parser-output') or soup.body
    for sel in ['script', 'style', '.mw-editsection', 'sup.reference', '.navbox', '.reflist', '.references', '.mw-references-wrap', '.hatnote',
                '.sidebar', '.metadata', '.mw-empty-elt', '.noprint', 'figure', '.thumb', '.toc', '#toc']:
        for t in body.select(sel):
            t.decompose()
    out, section = [], ''
    def grid(tb):
        # expand rowspan/colspan into a full grid so every value stays under its own header (generic, all tables)
        G, spans = [], {}
        for r in tb.find_all('tr'):
            if r.find_parent('table') is not tb: continue
            row, c = [], 0
            cells = r.find_all(['th', 'td'], recursive=False)
            k = 0
            while k < len(cells) or (c in spans):
                if c in spans:
                    txt, left, ish = spans[c]; row.append((txt, ish)); spans[c] = (txt, left - 1, ish)
                    if left - 1 <= 0: del spans[c]
                    c += 1; continue
                x = cells[k]; k += 1; txt = clean(x.get_text(' ')); ish = x.name == 'th'
                try: cs = max(1, min(20, int(x.get('colspan', 1)))); rs = max(1, min(200, int(x.get('rowspan', 1))))
                except ValueError: cs, rs = 1, 1
                for _ in range(cs):
                    row.append((txt, ish))
                    if rs > 1: spans[c] = (txt, rs - 1, ish)
                    c += 1
            if row: G.append(row)
        return G
    def table_rows(tb):
        G = grid(tb); hdr = []; lines = []
        for row in G:
            if all(ish for _, ish in row) and len(row) > 1:
                new = [t for t, _ in row]
                hdr = [f'{a} {b}'.strip() if hdr and len(hdr) == len(new) and a != b else b for a, b in zip(hdr, new)] if hdr and len(hdr) == len(new) else new
                continue
            vals = [t for t, _ in row]
            if not any(vals): continue
            if hdr and len(hdr) == len(vals):
                lines.append('; '.join(f'{h}: {v}' if h else v for h, v in zip(hdr, vals) if v))
            else:
                lines.append(' | '.join(v for v in vals if v))
        return lines
    for el in body.find_all(['h2', 'h3', 'h4', 'p', 'ul', 'ol', 'table', 'dl'], recursive=True):
        par = el.find_parent('table')
        if par is not None and (el.name != 'table' or any(c in ' '.join(par.get('class', [])) for c in ('wikitable', 'infobox'))):
            continue
        if el.name in ('h2', 'h3', 'h4'):
            section = clean(el.get_text(' '));
            if section.lower() in ('references', 'external links', 'notes', 'see also', 'further reading', 'bibliography', 'sources', 'citations'):
                section = '__STOP__'
            elif section:
                out.append(f'Section: {section}')
            continue
        if section == '__STOP__':
            continue
        if el.name == 'table':
            cls = ' '.join(el.get('class', []))
            if 'infobox' in cls:
                rows = [clean(r.get_text(' : ')) for r in el.find_all('tr')]
                rows = [re.sub(r'\s*:\s*', ': ', r, count=1) for r in rows if r]
                if rows: out.append('Infobox: ' + ' ; '.join(rows))
            elif 'wikitable' in cls:
                cap = el.find('caption'); out.append('Table: ' + (clean(cap.get_text(' ')) if cap else section or 'table'))
                out += ['\u00a7 ' + x for x in table_rows(el)]  # explicit table-row marker (consumed by the passage builder)
            continue
        if el.name in ('ul', 'ol'):
            if el.find_parent(['ul', 'ol']) is not None: continue
            for li in el.find_all('li', recursive=False):
                t = clean(li.get_text(' '))
                if t: out.append('- ' + t)
            continue
        t = clean(el.get_text(' '))
        if t: out.append(t)
    return '\n'.join(out)
if __name__ == '__main__':
    files = [l.strip() for l in open(SAMPLE) if l.strip()]; res = []
    norm = lambda s: re.sub(r'\s+', ' ', re.sub(r'[^\w\s.]', ' ', s.lower())).strip()
    for fn in files:
        html = open(os.path.join(EX, fn), encoding='utf-8', errors='replace').read(); txt = extract(html); body = norm(txt)
        soup = BeautifulSoup(html, 'lxml'); cells = []
        for tb in soup.select('table.wikitable'):
            for c in tb.find_all(['td', 'th']):
                x = clean(c.get_text(' '))
                if 3 <= len(x) <= 60: cells.append(x)
        cells = list(dict.fromkeys(cells)); num = [c for c in cells if re.search(r'\d', c)]
        f = [c for c in cells if norm(c) in body]; nf = [c for c in num if norm(c) in body]
        res.append({'file': fn, 'words': len(txt.split()), 'table_cells': len(cells), 'cells_found': round(len(f) / len(cells), 3) if cells else None,
                    'numeric_found': round(len(nf) / len(num), 3) if num else None, 'missing_examples': [c for c in cells if c not in f][:5],
                    'sample_table_lines': [l for l in txt.split('\n') if l.startswith('Table:')][:2] + [l for l in txt.split('\n') if '; ' in l and ': ' in l][:2]})
    ok = [r for r in res if r['cells_found'] is not None]
    json.dump({'sample': res, 'mean_cells_found': round(sum(r['cells_found'] for r in ok) / len(ok), 3),
               'mean_numeric_found': round(sum(r['numeric_found'] for r in ok if r['numeric_found'] is not None) / max(1, sum(1 for r in ok if r['numeric_found'] is not None)), 3)},
              open(OUT, 'w'), indent=1, ensure_ascii=False)
    print(json.dumps({'mean_cells_found': round(sum(r['cells_found'] for r in ok) / len(ok), 3), 'n': len(ok)}))
    for r in res: print(r['file'][:60], r['table_cells'], r['cells_found'], r['numeric_found'], r['sample_table_lines'][:2])
