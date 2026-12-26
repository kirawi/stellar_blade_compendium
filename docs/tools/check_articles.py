"""Checks article and enemy files. Usage: check_articles.py FILE ...   Also the reader that build.py uses."""
import re, sys, os, json, glob
from check_missions import SITE, ROOT, FLAG
from problems import FOUND, problem, unknown, show, blocks, need
AREAS = ['Star Descent', 'Eidos 7', 'Xion', 'Wasteland', 'Altess Levoire', 'Matrix 11', 'Great Desert', 'Abyss Levoire', 'Eidos 9', 'Spire 4', 'Nest']
ADDRESS = re.compile(r'easy to get wrong|do not write|don.t write|when you write|make sure|in a story|\bthe reader\b', re.I)

QKEYS = ('title', 'kind', 'giver', 'place', 'areas', 'who', 'enemies', 'reward', 'start', 'short', 'story', 'note')
KINDS = ('Side mission', 'Request', 'Optional boss', 'Encounter')

def article(path):
    t = open(path).read(); head, _, body = t.partition('\n## '); d = {'facts': [], 'body': '## ' + body if body else ''}
    for n, l in enumerate(head.split('\n'), 1):
        k, c, v = l.partition(':'); v = v.strip()
        if k == 'fact':
            a, bar, b = v.partition('|'); d['facts'].append((a.strip(), b.strip()))
            if not (bar and a.strip() and b.strip()): problem(show(path, n), f'a fact needs “name | value”: “{l[:60]}”')
        elif k in ('title', 'tag', 'lead'):
            if k in d: problem(show(path, n), f'“{k}:” is there twice')
            d[k] = v
        elif l.strip():
            if c and re.fullmatch(r'[a-z]+', k): unknown(show(path, n), k, ('title', 'tag', 'lead', 'fact'))
            else: problem(show(path, n), f'line before the first ## heading: “{l[:60]}”')
    for k in ('title', 'tag', 'lead'):
        if not d.get(k): problem(show(path), f'no “{k}:”'); d[k] = ''
    if not d['body']: problem(show(path), 'no ## headings')
    return d

def enemies(path):
    E = blocks(path, open(path).read(), ('short', 'look', 'fight', 'where', 'areas', 'note'), ('areas',))
    for i, e in E.items():
        need(e, ('short', 'look', 'fight', 'where', 'areas'), i)
        for a in e.get('areas', []):
            if a not in AREAS: unknown(e['@'], a, AREAS, 'area')
    return E

def quests(path):
    """Side missions, requests, optional bosses, encounters: one block each."""
    Q = blocks(path, open(path).read(), QKEYS, ('areas', 'who', 'enemies'))
    for i, q in Q.items():
        need(q, ('title', 'kind', 'short', 'story'), i)
        if not re.fullmatch(r'[a-z0-9-]+', i): problem(q['@'], f'the heading “{i}” must be a short address: small letters, digits, hyphens')
        if q.get('kind') and q['kind'] not in KINDS: unknown(q['@'], q['kind'], KINDS, 'kind')
        for a in q.get('areas', []):
            if a not in AREAS: unknown(q['@'], a, AREAS, 'area')
    return Q

if __name__ == '__main__':
    ids = {m for f in glob.glob(ROOT + '/story/*.md') for m in re.findall(r'^### (\d+\.\d+\w?) ', open(f).read(), re.M)}
    nay = json.load(open(SITE + '/content/databank.json'))['naytiba']
    said = re.sub(r'\W+', ' ', ' '.join(l[2] for f in ('transcripts', 'transcripts_extra', 'quest_transcripts') for L in json.load(open(f'{SITE}/content/{f}.json')).values() for l in L) + ' ' + ' '.join(open(f).read() for f in glob.glob(ROOT + '/story/*.md') + glob.glob(ROOT + '/*.md')) + json.dumps(nay, ensure_ascii=False) + ' '.join(open(f'{SITE}/content/{f}.json').read().replace('\\n', ' ') for f in ('databank', 'items', 'quest_log', 'quest_log_extra') if os.path.exists(f'{SITE}/content/{f}.json'))).lower()
    bad = 0
    for p in sys.argv[1:]:
        t = open(p).read(); err = []; FOUND.clear()
        if '/enemies/' in os.path.abspath(p):
            E = enemies(p); g = {'misc': 'Miscellaneous'}.get(os.path.basename(p)[:-3], os.path.basename(p)[:-3].title()); want = [e['id'] for e in nay if e['group'] == g]
            err += [f'missing: {i}' for i in want if i not in E] + [f'not in this group: {i}' for i in E if i not in want]
            for i, e in E.items():
                if len(e.get('short', '').split()) > 24: err.append(f'{i}: short is long')
        elif '/quests/' in os.path.abspath(p):
            names = {e['name'] for e in nay}
            for i, q in quests(p).items():
                err += [f'{i}: enemy not in the Data Bank: {a}' for a in q.get('enemies', []) if a not in names]
                if len(q.get('short', '').split()) > 28: err.append(f'{i}: short is long')
        else:
            d = article(p)
            if d.get('lead') and not 20 <= len(d['lead'].split()) <= 75: err.append(f'lead has {len(d["lead"].split())} words')
        err += [f'{w}: {x}' for w, x in FOUND] + [f'no such scene: {m}' for m in re.findall(r'\((\d{1,2}\.\d{1,2}[a-e]?)\)', t) if m not in ids]
        err += [f'speaks of the source or to a writer: …{t[max(0, m.start()-40):m.end()+30]!r}' for r in (FLAG, ADDRESS) for m in r.finditer(t)]
        quotes = [q for q in re.findall(r'“([^”]{12,})”', t)]
        err += [f'quote not found word for word: {q[:80]!r}' for q in quotes if any(re.sub(r'\W+', ' ', x).strip().lower() not in said for x in re.split(r'\.\.\.|…', q))]
        print(f'== {os.path.basename(p)}: {len(t.split())} words, {len(quotes)} quotes', *('  ERROR ' + e.replace(chr(10), ' ') for e in err), sep='\n')
        bad += bool(err)
    sys.exit(bool(bad))
