"""How often does the search find the answer? Asks the questions in questions.tsv.

    python3 rag/test.py          the numbers, and every question whose answer is not among the first 5
"""
import os
import re

import search

con, ranks, bad = search.connect(), [], []
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "questions.tsv"), encoding="utf-8"):
    if l[0] == "#" or not l.strip():
        continue
    q, want = l.rstrip("\n").split("\t")
    hits = search.search(q, 10, con=con)
    rank = next((n for n, h in enumerate(hits, 1) if re.search(want, h["text"], re.I)), 99)
    ranks.append(rank)
    if rank > 5:
        bad.append((rank, q, [h["id"] for h in hits[:4]]))
for k in (1, 3, 5, 10):
    print(f"among the first {k:2}: {sum(r <= k for r in ranks)} of {len(ranks)}")
for rank, q, ids in bad:
    print(f"  {'later' if rank < 99 else 'not found'}: {q}  ->  {', '.join(ids)}")
