"""Builds content/transcripts.json: every spoken line of the main story with its second in the video, speaker and scene.
Sources: _work/ocr/named.tsv (read from the subtitles), _work/agents/*/coverage.tsv (which scene), content/transcript_fixes.tsv (corrections by hand).
Usage: transcript.py [--show FROM TO]"""
import re, json, glob, sys, difflib, os
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
scene, drop = {}, set()
for f in sorted(glob.glob(root + '/_work/agents/*/coverage.tsv')):
    for l in open(f):
        t, s, how, *note = l.rstrip('\n').split('\t') + ['', '']
        if how == 'dropped': drop.add(int(t))
        scene.setdefault(int(t), s)
# quoted speech in the story files, by scene: proofread earlier against the pictures
quotes = {}
for f in glob.glob(root + '/story/mission_*.md'):
    p = re.split(r'^### (.*)$', open(f).read(), flags=re.M)
    for h, b in zip(p[1::2], p[2::2]):
        m = re.match(r'(\d+\.\d+)', h)
        if m: quotes.setdefault(m[1], []).extend(re.findall(r'“([^”]+)”', b))
norm = lambda s: re.sub(r'[^a-z0-9 ]', '', s.lower().replace('’', "'")).strip()
def best(text, sid):
    a = norm(text); q = quotes.get(re.match(r'[\d.]*\d', sid)[0] if re.match(r'\d', sid) else sid, [])
    r = max(((difflib.SequenceMatcher(None, a, norm(x)).ratio(), x) for x in q), default=(0, ''))
    return r
def tidy(s):
    s = s.replace('’', "'").replace('Ta..,', 'Ta...').replace('..,', '...')
    s = re.sub(r'(?<=[a-z?!])l$', '', s) if re.search(r'[?!]l$', s) else s
    s = re.sub(r'(?<!\.)\.\.(?!\.)', '...', s); s = re.sub(r'\bAdami\b', 'Adam!', s); s = re.sub(r'\bMonsterl', 'Monster!', s)
    return s.strip()
NAMES = {'acly': 'Tachy'}
rows, seen = [], {}
for l in open(root + '/_work/ocr/named.tsv'):
    t, who, text = l.rstrip('\n').split('\t'); t = int(t); k = seen[t] = seen.get(t, 0) + 1; key = str(t) + ('' if k == 1 else 'abcdef'[k-1])
    rows.append([key, t, scene.get(t, ''), NAMES.get(who, who), tidy(text), t in drop])
fixes = {}
p = root + '/site/content/transcript_fixes.tsv'
if os.path.exists(p):
    for l in open(p):
        if l.strip() and l[0] != '#':
            key, who, text = (l.rstrip('\n').split('\t') + ['', ''])[:3]; fixes[key] = (who, text)
out = []
for key, t, sid, who, text, d in rows:
    src = ''
    w, x = fixes.pop(key, ('', ''))
    if x == '-' or (d and not x): continue
    who = w or who
    if x: text, src = x, 'f'
    else:
        r, q = best(text, sid)
        if r > .86 and abs(len(q) - len(text)) < 6 and q[-1:] in '.!?…' and q != text: text, src = q, 'q'
    out.append([t, sid, who, text, src])
for key, (who, text) in fixes.items():   # lines that the reading missed: "+second"
    if key[0] == '+':
        t = int(re.match(r'\+(\d+)', key)[1]); sid = scene.get(t) or max((r for r in out if r[0] <= t), key=lambda r: r[0])[1]; out.append([t, sid, who, text, '+'])
    else: print('unused correction', key, file=sys.stderr)
out.sort(key=lambda r: r[0])
if '--show' in sys.argv:
    a, b = map(int, sys.argv[-2:]); last = ''
    for t, sid, who, text, src in out:
        if a <= t < b:
            if sid != last: print('##', sid); last = sid
            print(t, who + '|' + text + (' ~' if src == 'q' else ''))
else:
    S = {}
    for t, sid, who, text, src in out: S.setdefault(sid, []).append([t, who, text])
    json.dump(S, open(root + '/site/content/transcripts.json', 'w'), ensure_ascii=False, indent=0, separators=(',', ':'))
    print(len(out), 'lines in', len(S), 'scenes;', sum(r[2] == '-' for r in out), 'without a speaker')
