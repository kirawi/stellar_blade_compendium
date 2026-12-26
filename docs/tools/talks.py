"""Reads story/free_conversations.md: the talks that belong to no mission and no side story.

A talk is a ### heading (or a ## heading that has lines of its own) with lines of the form
- Name: “What is said.”
- “A line without a name.” *(EVE or Lily)*
free() returns {address: {'title', 'region', 'place', 'lines': [[0, speaker, line]]}}. A speaker who is not known is "?"."""
import re, check_missions as M
from problems import problem, show
PATH = M.ROOT + '/story/free_conversations.md'
def free():
    out, region, title, cur = {}, '', '', None
    for n, l in enumerate(open(PATH), 1):
        l = l.strip()
        if m := re.match(r'(#{2,3}) (.*)', l):
            title = m[2]; cur = None
            if m[1] == '##': region = title
            place = ''; continue
        if m := re.match(r'\*\*(Where|When):\*\*\s*(.*)', l):
            place = re.sub(r'\s*\*\(.*?\)\*', '', m[2]).split(' **Who:**')[0].strip(); continue
        if not l.startswith('- '): continue
        m = re.fullmatch(r'- (?:([^“”:]{1,30}): )?“(.+)”(?: \*\((.+?)\)\*)?', l)
        if not m: problem(show(PATH, n), f'not of the form - Name: “…”: “{l[:60]}”'); continue
        if cur is None:
            i = 'free-' + re.sub(r'[^a-z0-9]+', '-', title.lower()).strip('-')
            if i in out: problem(show(PATH, n), f'the talk “{title}” is there twice')
            cur = out[i] = {'title': title, 'region': region, 'place': place, 'lines': []}
        who = m[1] or (m[3] if m[3] and len(m[3]) < 25 else '?')
        cur['lines'].append([0, who, m[2]])
    return out
