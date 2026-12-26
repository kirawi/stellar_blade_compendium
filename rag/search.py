"""Searches rag/stellarblade.db.

    python3 rag/search.py what was the Great Desert before the wars
    python3 rag/search.py "Raven's Legacy" --kind scene --missions 4-8 -k 3
    python3 rag/search.py Hyper Cell --present Orcal --whole

--kind      only passages of these kinds (scene,dialogue,…); --kinds lists them
--missions  only passages that belong to these missions: 6, 1-6 or -6. Articles belong to none and are left out
--present   only passages in which this person is there;  --names: only passages that name this person, place or enemy
--game      only the game's own wording: dialogue, Data Bank, items, logs
--whole     give the whole scene or section, not just the passage that was found
--json      one passage per line, for programs

From Python: import search; search.search("…", k=8, missions=(1, 6))
"""
import argparse
import json
import os
import re
import sqlite3

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stellarblade.db")
STOP = set(
    "a about an and are as at be been before being but by can could did do does for from get gets had has have he her "
    "hers him his how i if in into is it its me my of on one or she so than that the their them then there these they "
    "this to up us was we were what when where which who whom whose why will with would you your happen happens tell".split()
)


def connect():
    if not os.path.exists(DB):
        raise SystemExit("There is no stellarblade.db yet. Run: python3 rag/build.py")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def terms(text):
    """The words and phrases that count. Words in any order; “…” or "…" is searched as one phrase."""
    text = text.replace("“", '"').replace("”", '"').replace("’", "'")
    phrases = [re.sub(r"\W+", " ", p).strip() for p in re.findall(r'"([^"]+)"', text)]
    words = re.findall(r"\w+(?:'\w+)?", re.sub(r"'s\b", "", re.sub(r'"[^"]*"', " ", text)))
    keep = [w for w in words if w.lower() not in STOP] or words
    return [*filter(None, phrases), *dict.fromkeys(keep)]


def search(text, k=8, kinds=None, missions=None, present=None, names=None, game=False, per_group=2, con=None):
    """The k best passages as dictionaries, best first; at most per_group from the same scene or section."""
    con = con or connect()
    words = terms(text)
    if not words:
        return []
    where, args = ["search MATCH ?"], [" OR ".join(f'"{w}"' for w in words)]
    if kinds:
        where.append(f"c.kind IN ({','.join('?' * len(kinds))})")
        args += kinds
    if missions:
        where.append("c.mission BETWEEN ? AND ?")
        args += missions
    if game:
        where.append("c.wording = 'game'")
    for name, what in ((present, "= 'present'"), (names, "<> 'present'")):
        if name:
            where.append(f"EXISTS (SELECT 1 FROM tags t WHERE t.n = c.n AND t.what {what} AND t.name = ? COLLATE NOCASE)")
            args.append(name)
    rows = con.execute(
        f"SELECT c.*, -bm25(search) AS score FROM search JOIN chunks c ON c.n = search.rowid "
        f"WHERE {' AND '.join(where)} ORDER BY score DESC LIMIT ?",
        [*args, 300],
    )
    # the index likes passages of one line with one rare word in them; the longer ones answer more questions
    rows = [dict(r) for r in rows]
    for r in rows:
        r["score"] *= min(1, len(r["text"]) / 600) ** 0.3
    out, seen = [], {}
    for r in sorted(rows, key=lambda r: -r["score"]):
        seen[r["group"]] = seen.get(r["group"], 0) + 1
        if seen[r["group"]] <= per_group:
            out.append(r)
        if len(out) == k:
            break
    return out


def whole(group, con=None):
    """All passages of a scene or section, in order."""
    con = con or connect()
    return [dict(r) for r in con.execute('SELECT * FROM chunks WHERE "group" = ? ORDER BY part', [group])]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("text", nargs="*")
    p.add_argument("-k", type=int, default=6, help="how many (6)")
    for o in ("--kind", "--missions", "--present", "--names"):
        p.add_argument(o)
    for o in ("--game", "--whole", "--json", "--kinds"):
        p.add_argument(o, action="store_true")
    a = p.parse_args()
    con = connect()
    if a.kinds:
        for r in con.execute("SELECT kind, COUNT(*) FROM chunks GROUP BY kind ORDER BY 2 DESC"):
            print(f"{r[1]:6} {r[0]}")
        return
    if not a.text:
        p.error("what should be searched for?")
    m = None
    if a.missions:
        if not (x := re.fullmatch(r"(\d*)(-?)(\d*)", a.missions)) or not (x[1] or x[3]):
            p.error("--missions needs a form like 6, 1-6 or -6")
        m = (int(x[1] or 1), int(x[3] or (15 if x[2] else x[1])))
    kinds = [x.strip() for x in a.kind.split(",")] if a.kind else None
    found = search(" ".join(a.text), a.k, kinds, m, a.present, a.names, a.game, 1 if a.whole else 2, con)
    if not found:
        print("Nothing found.")
    for r in found:
        if a.whole:
            r["text"] = "\n".join(x["text"] if i == 0 else x["text"].split("\n", 1)[1] for i, x in enumerate(whole(r["group"], con)))
        if a.json:
            print(json.dumps(r, ensure_ascii=False))
        else:
            at = r["source"] + (f":{r['line']}" if r["line"] else "")
            print(f"--- {r['kind']}, {r['score']:.1f}, {at}\n{r['text']}\n")


if __name__ == "__main__":
    main()
