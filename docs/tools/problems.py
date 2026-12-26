"""Finds mistakes in the content. The readers and build.py report here; build.py then lists everything at once and stops without writing."""
import re, os, difflib
FOUND = []
def problem(where, text):
    if (where, text) not in FOUND: FOUND.append((where, text))
def show(path, line=None):
    p = os.path.relpath(path, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); return f'{p}:{line}' if line else p
def unknown(where, k, keys, what='key'):
    near = difflib.get_close_matches(k, list(keys), 1, .5); k = k.split('\n')[0]; problem(where, f'unknown {what} “{k}”' + (f', perhaps “{near[0]}”?' if near else ''))

def blocks(path, t, keys, lists=(), first=1):
    """Reads "## heading" blocks of "key: value" lines. A value goes on until the next key. "note" may come several times.
    Returns {heading: {key: value, 'notes': [...], '@': 'file:line'}}. first is the number of the first line of t in the file."""
    out, e, key = {}, None, None; vals = []
    def close():
        if e is None or key is None: return
        v = '\n'.join(vals).strip()
        if key == 'note': e['notes'].append(v)
        elif key in lists: e[key] = [x.strip() for x in v.split(',') if x.strip()]
        else: e[key] = v
        if not v: problem(at, f'“{key}:” is empty')
    for n, l in enumerate(t.split('\n'), first):
        if l.startswith('## '):
            close(); h = l[3:].strip(); key, vals = None, []
            if h in out: problem(show(path, n), f'the block “{h}” is there twice')
            e = out[h] = {'notes': [], '@': show(path, n)}; continue
        m = re.match(r'([a-z][a-z_-]*): *(.*)', l)
        if m and m[1] in keys:
            close(); key, vals, at = m[1], [m[2]], show(path, n)
            if e is None: problem(at, f'“{key}:” stands before the first ## heading')
            elif key != 'note' and key in e: problem(at, f'“{key}:” is there twice in “{h}”')
            continue
        if m: unknown(show(path, n), m[1], keys)
        if key: vals.append(l)
        elif l.strip() and not l.startswith('# '): problem(show(path, n), f'text without a key: “{l.strip()[:60]}”')
    close(); return out

def need(e, keys, name):
    for k in keys:
        if not e.get(k): problem(e['@'], f'“{name}” has no “{k}:”')
