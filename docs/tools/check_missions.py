"""Checks the texts for a mission page. Usage: check_missions.py NN [NN ...]
Also holds the reader for these files, which build.py uses."""
import re, sys, os, glob
from problems import FOUND, problem, show, blocks
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(SITE)
FLAG = re.compile(r"this player|playthrough|\bplayer'?s?\b|captions?\b|subtitles?\b|recordings?\b|the video|\bwiki|not confirmed|unconfirmed|nobody explains|other files?|\bwriters?\b|a story|legible|could be read|name (?:shown|on this)|the log\b", re.I)

def story(n):
    return open(glob.glob(f'{ROOT}/story/mission_{n:02d}_*.md')[0]).read()

def scenes(t):
    """[(id, title, body)] for every ### or ## heading; the text before the first heading has the id ''."""
    p = re.split(r'^#{2,3} (.*)$', t, flags=re.M); out = [('', '', p[0])]
    for h, b in zip(p[1::2], p[2::2]):
        m = re.match(r'(\d+\.\d+\w?) (.*)', h); out.append((m[1], m[2], b) if m else (h.strip(), h.strip(), b))
    return out

def strip_easy(t):
    """Takes out the warnings to writers: the paragraph and a list that follows it."""
    out, skip = [], False
    for block in re.split(r'\n\n+', t):
        if re.match(r'\s*\*\*(Easy to get wrong|If files disagree)', block): skip = True; continue
        if skip and re.match(r'\s*[-*] ', block): continue
        skip = False
        m = re.search(r'\n\*\*Easy to get wrong', block)      # a warning directly under a list
        out.append(block[:m.start()] if m else block)
    return '\n\n'.join(out)

def edits(n):
    p = f'{SITE}/content/missions/{n:02d}.edits.txt'
    if not os.path.exists(p): return []
    t = open(p).read(); E = re.findall(r'^<<<\n(.*?)\n===\n(.*?)\n?>>>', t, re.M | re.S); c = [len(re.findall(rf'^{x}$', t, re.M)) for x in ('<<<', '===', '>>>')]
    if set(c) != {len(E)}: problem(show(p), f'{c[0]} times <<<, {c[1]} times ===, {c[2]} times >>>, but {len(E)} complete changes')
    return E

def account(n):
    """The story text with the changes applied. Returns text and errors."""
    t, err = story(n), []
    for a, b in edits(n):
        c = t.count(a)
        if c != 1: err.append(f'edit found {c} times: {a[:90]!r}'); continue
        t = t.replace(a, b)
    return strip_easy(t), err

def texts(n):
    """The page texts: {'lead':…, 'Overview':…, 'What changes':[…], scenes:{id:{summary, notes, who, enemies, place}}}"""
    path = f'{SITE}/content/missions/{n:02d}.md'; d = {'lead': '', 'scenes': {}}
    if not os.path.exists(path): problem(show(path), 'the file is missing'); return d
    t = open(path).read(); p = re.split(r'^## (.*)$', t, flags=re.M); line = 1 + p[0].count('\n')
    for i, l in enumerate(p[0].split('\n'), 1):
        if l.startswith('lead:') and not d['lead']: d['lead'] = l[5:].strip()
        elif l.strip(): problem(show(path, i), f'only “lead:” belongs before the first ## heading: “{l[:60]}”')
    if not d['lead']: problem(show(path), 'no “lead:”')
    for h, b in zip(p[1::2], p[2::2]):
        if h.strip() == 'Overview': d['Overview'] = b.strip()
        elif h.strip() == 'What changes': d['What changes'] = [re.sub(r'^[-*] ', '', l).strip() for l in b.strip().split('\n') if l.strip()]
        else:
            for i, s in blocks(path, f'## {h}{b}', ('summary', 'note', 'who', 'enemies', 'place'), ('who', 'enemies'), line).items():
                if i in d['scenes']: problem(show(path, line), f'the scene “{i}” is there twice')
                d['scenes'][i] = s
        line += b.count('\n')
    for k in ('Overview', 'What changes'):
        if k not in d: problem(show(path), f'no “## {k}”')
    ids = [s[0] for s in scenes(story(n)) if s[0]]
    for i in ids:
        if i not in d['scenes']: problem(show(path), f'no block for the scene “{i}”')
        elif not d['scenes'][i].get('summary'): problem(d['scenes'][i]['@'], f'“{i}” has no “summary:”')
    for i, s in d['scenes'].items():
        if i not in ids: problem(s['@'], f'no such scene in story/: “{i}”')
    return d

if __name__ == '__main__':
    names = set(open(SITE + '/content/enemy_names.txt').read().split('\n')); bad = 0
    for a in sys.argv[1:]:
        n = int(a); print(f'== Mission {n}'); err = []
        FOUND.clear(); d = texts(n)
        words = lambda s: len(s.split())
        if not 25 <= words(d['lead']) <= 75: err.append(f'lead has {words(d["lead"])} words')
        if 'Overview' in d and not 120 <= words(d['Overview']) <= 560: err.append(f'overview has {words(d["Overview"])} words')
        for i, s in d['scenes'].items():
            w = words(s.get('summary', ''))
            if not 25 <= w <= 210: err.append(f'{i}: summary has {w} words')
            err += [f'{i}: enemy not in the list: {e}' for e in s.get('enemies', []) if e not in names]
            if 'place' in s and words(s['place']) > 9: err.append(f'{i}: place is long')
        t, e2 = account(n); err += e2 + [f'{w}: {x}' for w, x in FOUND]
        page = open(f'{SITE}/content/missions/{n:02d}.md').read()
        err += [f'page text speaks of the source: …{page[max(0, m.start()-50):m.end()+40]!r}' for m in FLAG.finditer(page)]
        print(*('  ERROR ' + e.replace('\n', ' ') for e in err), sep='\n') if err else print('  no errors')
        left = [t[max(0, m.start()-70):m.end()+50].replace('\n', ' ') for m in FLAG.finditer(t)]
        print(f'  flagged phrases left in the account: {len(left)}'); print(*('   · …' + x + '…' for x in left[:60]), sep='\n')
        bad += bool(err)
    sys.exit(bool(bad))
