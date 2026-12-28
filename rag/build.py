"""Cuts the whole knowledge base into passages for retrieval (RAG).

    python3 rag/build.py

Reads the lore files and the content of the site, writes
  rag/chunks.jsonl      one passage per line, ready for any embedding tool
  rag/stellarblade.db   the same passages in SQLite, with a full-text index (FTS5)
Needs only Python 3.10 or newer. Stops with status 1, and writes nothing, if a check fails.

If something in site/content has changed, run site/build.py first: the dialogue is read from
dialogue.md and the links are looked up in the finished pages.
"""
import glob
import json
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WEB = "site" if os.path.isdir(ROOT + "/site") else "docs"  # the public copy calls it docs
SITE = f"{ROOT}/{WEB}"
C = SITE + "/content"
sys.dont_write_bytecode = True
sys.path.insert(0, SITE + "/tools")
import check_articles as A  # noqa: E402  the readers that the site uses
import check_missions as M  # noqa: E402
from problems import FOUND  # noqa: E402

MAX = 1800  # characters in the body of a passage: about 450 tokens, so that small models can embed it
AREAS = A.AREAS
OURS, GAME = "ours", "game"
CHUNKS, ERRORS = [], []


def read(path):
    with open(f"{ROOT}/{path}", encoding="utf-8") as f:
        return f.read()


def load(name):
    return json.loads(read(f"{WEB}/content/{name}.json"))


def slug(t):
    return re.sub(r"[^\w]+", "-", t.lower().replace("’", "").replace("'", "")).strip("-")


def flat(t):
    return re.sub(r"\W+", " ", t.replace("’", "'").lower()).strip()


def clean(t):
    """Marks that only the site needs."""
    t = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", t)
    return t.replace(r"\*", "*").strip()


# ---------- links: only addresses that exist in the finished pages
class Pages:
    def __init__(self):
        self.ids, self.heads = {}, {}
        raw = open(SITE + "/assets/data/search.js", encoding="utf-8").read()
        index, _ = json.JSONDecoder().raw_decode(raw[raw.index("=") + 1 :])
        self.index = {}
        for url, title, *_ in index:
            self.index.setdefault((url.split("#")[0], flat(title)), url)

    def page(self, name):
        if name not in self.ids:
            path = f"{SITE}/{name}"
            t = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            self.ids[name] = set(re.findall(r'\bid="([^"]+)"', t))
            self.heads[name] = {}
            for i, h in re.findall(r'<h[2-5][^>]*\bid="([^"]+)"[^>]*>(.*?)</h[2-5]>', t, re.S):
                self.heads[name].setdefault(flat(re.sub(r"<[^>]+>", "", h)), i)
            if not t:
                ERRORS.append(f"no page {name}")
        return self.ids[name]

    def find(self, page, title="", anchor=""):
        ids = self.page(page)
        if anchor and anchor in ids:
            return f"{page}#{anchor}"
        if title and (u := self.index.get((page, flat(title)))):
            return u
        if title and (i := self.heads[page].get(flat(title))):
            return f"{page}#{i}"
        if anchor:
            ERRORS.append(f"no address {page}#{anchor}")
        return page


WEBPAGES = Pages()

# ---------- names that are looked for in every passage
BANK = load("databank")
MISSIONS = load("missions")
# groups, and Go, whose name is also the first word of half the tasks in the mission log
NOT_NAMES = {"Resident", "Residents", "Sentinel", "Sentinels", "Operator", "Drone", "Scavenger", "Scavengers", "Go"}


def person(w):
    return re.sub(r"\s*\(.*?\)", "", w).strip()


def names():
    P = {e["name"] for e in BANK["characters"]}
    for h in re.findall(r"^### (.+)$", read(f"{WEB}/content/people/residents.md"), re.M):
        P |= set(re.split(r", | and ", h))
    for f in glob.glob(C + "/people/*.md"):
        P.add(re.search(r"^title: (.+)$", open(f, encoding="utf-8").read(), re.M)[1])
    P |= {"Lily", "Tachy", "Raven", "Rael", "Quiel", "Shael", "Mael", "Iberis", "Arisa", "Mann", "Orcal"}
    P |= {"Mother Sphere", "Raphael Marks", "Scarlet", "Volt", "Kaya", "Enya", "Su", "Roxanne", "Kasim"}
    P = {p for p in P if re.fullmatch(r"[A-Z][\w'’.-]*( [A-Z][\w'’.-]*){0,2}", p)}
    return {p for p in P if not p.startswith("The ")} - NOT_NAMES - {"Lily Artemis II"}  # she is found as Lily


PEOPLE = names()
ENEMIES = {e["name"] for e in BANK["naytiba"]} - PEOPLE
FINDER = {
    k: re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, V), key=len, reverse=True)) + r")(?![\w-])")
    for k, V in (("people", PEOPLE), ("areas", set(AREAS)), ("enemies", ENEMIES))
}


# ---------- one passage
def add(ident, kind, title, body, source, line, wording=OURS, label="", **extra):
    """The header at the top of the text says what the passage is about, so that it can be understood alone."""
    body = clean(body)
    head = title + (f" > {label}" if label else "")
    text = f"[{head}]\n{body}"
    c = {
        "id": ident,
        "kind": kind,
        "wording": wording,
        "title": title,
        "mission": extra.pop("mission", None),
        "scene": extra.pop("scene", None),
        "place": extra.pop("place", None),
        "present": sorted({person(w) for w in extra.pop("present", [])}),
        "areas": sorted(extra.pop("areas", [])),
        "mentions": {k: sorted(set(r.findall(text))) for k, r in FINDER.items()},
        "source": source,
        "line": line,
        "url": extra.pop("url", None),
        "group": extra.pop("group", ident),
        "part": extra.pop("part", 1),
        "parts": extra.pop("parts", 1),
        "text": text,
    }
    assert not extra, extra
    CHUNKS.append(c)


# ---------- cutting
def split_long(t):
    """A paragraph that is too long for one passage: first at line ends, then at sentences."""
    if len(t) <= MAX:
        return [t]
    P = t.split("\n") if "\n" in t else re.split(r"(?<=[.!?…”)])\s+(?=[“*A-Z0-9(])", t)
    if len(P) == 1:
        return [t]
    out = []
    for p in P:
        for q in split_long(p):
            j = "\n" if "\n" in t else " "
            if out and len(out[-1]) + len(q) < MAX * 0.6:
                out[-1] += j + q
            else:
                out.append(q)
    return out


def units(body, first):
    """[(line, text, table head, label)]: paragraphs, list entries and table rows, the smallest things to pack."""
    out, label, L, i = [], "", body.split("\n"), 0
    while i < len(L):
        l = L[i]
        if not l.strip() or l.strip() == "---":
            i += 1
            continue
        if l.startswith("|"):
            j = i
            while j < len(L) and L[j].startswith("|"):
                j += 1
            head = "\n".join(L[i : i + 2])
            for n in range(i + 2, j):
                out.append((first + n, L[n], head, label))
            i = j
            continue
        if m := re.match(r"\*\*([^*]{2,70}?)[.:]?\*\*", l):
            label = m[1].strip(" .:")
        if re.match(r"\s*([-*]|\d+\.)\s", l):
            for q in split_long(l):
                out.append((first + i, q, "", label))
            i += 1
            continue
        j = i
        while j < len(L) and L[j].strip() and not L[j].startswith("|") and (j == i or not re.match(r"\s*([-*]|\d+\.)\s|\*\*", L[j])):
            j += 1
        for q in split_long("\n".join(L[i:j])):
            out.append((first + i, q, "", label))
        i = j
    return out


SHORT_LABELS = {"Where", "When", "Who", "Place", "Where, who", "Present"}


def pack(U):
    """Units to passages: [(line, label, text)]. A table that goes on repeats its head."""
    out, cur, size, head, start, lab = [], [], 0, "", 0, ""

    def close():
        if cur:
            out.append((start, lab, "\n".join(cur)))

    for line, t, th, label in U:
        new = (len(th) + 1 if th and th != head else 0) + len(t) + 1
        if cur and size + new > MAX:
            close()
            cur, size, head = [], 0, ""
        if not cur:
            start = line
            lab = "" if label in SHORT_LABELS or re.match(r"\*\*" + re.escape(label), t) else label
        if th != head:
            if th:
                cur.append(th)
                size += len(th) + 1
            head = th
        cur.append(t)
        size += len(t) + 1
    close()
    # a tail of one or two sentences goes to the passage before it
    if len(out) > 1 and len(out[-1][2]) < 200 and len(out[-2][2]) + len(out[-1][2]) < MAX * 1.12:
        a, b = out[-2], out[-1]
        if not b[2].startswith("|"):
            out[-2:] = [(a[0], a[1], a[2] + "\n" + b[2])]
    return out


def passages(ident, kind, title, body, source, first, wording=OURS, **meta):
    P = pack(units(body, first or 0))
    for n, (line, label, text) in enumerate(P, 1):
        line = line if first else None  # the JSON files have no useful line numbers
        add(
            ident + (f".{n}" if len(P) > 1 else ""),
            kind, title, text, source, line, wording, label,
            group=ident, part=n, parts=len(P), **meta,
        )  # fmt: skip


def sections(text, first=1):
    """[(headings from the top, line of the text, text)] for every heading that has text of its own."""
    path, out, buf, start = [], [], [], first
    for n, l in enumerate(text.split("\n") + ["# end"], first):
        if m := re.match(r"(#{1,6}) (.*)", l):
            if any(x.strip() and x.strip() != "---" for x in buf):
                out.append(([h for _, h in path], start, "\n".join(buf)))
            path = [p for p in path if p[0] < len(m[1])] + [(len(m[1]), clean(m[2]).replace("*", ""))]
            buf, start = [], n + 1
        else:
            buf.append(l)
    return out


# ---------- the story, scene by scene
NOTES = {}  # scene -> what the site knows about it
for m in MISSIONS:
    NOTES[m["n"]] = M.texts(m["n"])


def scene_key(h):
    m = re.match(r"(\d+\.\d+\w?) ", h)
    return m[1] if m else h


for m in MISSIONS:
    n = m["n"]
    path = os.path.relpath(glob.glob(f"{ROOT}/story/mission_{n:02d}_*.md")[0], ROOT)
    top = f"Mission {n}: {m['t']}"
    page = f"mission-{n:02d}.html"
    T = NOTES[n]
    for heads, line, body in sections(read(path)):
        h = heads[-1]
        k = scene_key(h)
        s = T["scenes"].get(k)
        base = dict(mission=n, url=WEBPAGES.find(page, h) if len(heads) > 1 else page)
        if s:
            base |= dict(scene=k, place=s.get("place"), present=s.get("who", []))
        t = f"{top} > {h}" if len(heads) > 1 else f"{top} > Before it begins"
        passages(f"story/{n}/{slug(k if len(heads) > 1 else 'start')}", "scene", t, body, path, line, **base)
    # the same in short
    path = f"{WEB}/content/missions/{n:02d}.md"
    where = f"{m['where']}. {m['when']}."
    body = f"{T['lead']}\n\n**Where and when:** {where}\n**Over the Drone or radio:** {m['comms']}\n\n{T['Overview']}"
    passages(f"summary/{n}", "summary", f"{top} > The mission in short", body, path, 1, mission=n, url=page)
    if T.get("What changes"):
        body = "\n".join("- " + x for x in T["What changes"])
        passages(f"summary/{n}/changes", "summary", f"{top} > What is different afterwards", body, path, 1, mission=n, url=page)
    for k, s in T["scenes"].items():
        h = next(f"{a} {b}" if a != b else a for a, b, _ in M.scenes(M.story(n)) if a == k)
        body = s["summary"] + "".join(f"\n- Note: {x}" for x in s["notes"])
        if s.get("enemies"):
            body += "\n**Enemies:** " + ", ".join(s["enemies"])
        if s.get("place"):
            body += "\n**Where:** " + s["place"]
        if s.get("who"):
            body += "\n**Present:** " + ", ".join(s["who"])
        passages(
            f"summary/{n}/{slug(k)}", "summary", f"{top} > {h} (in short)", body, path, int(s["@"].split(":")[1]),
            mission=n, scene=k, place=s.get("place"), present=s.get("who", []), url=WEBPAGES.find(page, h),
        )  # fmt: skip

# ---------- side stories
QUESTS = {i: (p, q) for p in ("side", "requests", "bosses") for i, q in A.quests(f"{C}/quests/{p}.md").items()}
BOARD, QLOG, XLOG = load("quest_board"), {q["id"]: q for q in load("quest_log")}, load("quest_log_extra")
for i, (p, q) in QUESTS.items():
    path, line = f"{WEB}/content/quests/{p}.md", int(q["@"].split(":")[1])
    meta = dict(
        areas=q.get("areas", []), present=q.get("who", []), place=q.get("place"), url=WEBPAGES.find("quests.html", anchor=i)
    )
    title = f"{q['kind']}: {q['title']}"
    facts = [
        ("From", "giver"), ("Begins", "start"), ("Where", "place"), ("Region", "areas"),
        ("Present", "who"), ("Enemies", "enemies"), ("Reward", "reward"),
    ]  # fmt: skip
    body = q["short"] + "".join(
        f"\n- {a}: {', '.join(q[k]) if isinstance(q[k], list) else q[k]}" for a, k in facts if q.get(k)
    )
    body += "".join(f"\n- Note: {x}" for x in q["notes"])
    passages(f"quest/{i}/facts", "side story", f"{title} > At a glance", body, path, line, **meta)
    passages(f"quest/{i}", "side story", title, q["story"], path, line, **meta)
    B = BOARD.get(i)
    if B:
        for k, h in (("notice", "The notice on the board"), ("report", "EVE's report"), ("log", "EVE's mission log")):
            if B[k]:
                passages(f"quest/{i}/{k}", "quest text", f"{title} > {h}", "\n\n".join(B[k]), f"{WEB}/content/quest_board.json", None, GAME, **meta)
    else:
        L = QLOG.get(i, {}).get("log", []) or XLOG.get(i, [])
        body = "\n".join(("- Task: " if a == "o" else "") + t for a, t in L if a != "s")
        if body:
            src = "quest_log" if QLOG.get(i, {}).get("log") else "quest_log_extra"
            passages(f"quest/{i}/log", "quest text", f"{title} > The mission log of the game", body, f"{WEB}/content/{src}.json", None, GAME, **meta)

# ---------- every spoken line. The talks outside missions come with their notes, from story/free_conversations.md
BY_TITLE = {q["title"]: i for i, (_, q) in QUESTS.items()}
for heads, line, body in sections(read("dialogue.md")):
    if len(heads) < 3 or heads[1] == "Outside missions and side stories":
        continue
    _, group, h = heads
    who = set(re.findall(r"^- \*\*(.+?):\*\*", body, re.M)) - {"?"}
    if m := re.match(r"Mission (\d+)", group):
        n, k = int(m[1]), scene_key(h)
        s = NOTES[n]["scenes"].get(k, {})
        meta = dict(mission=n, scene=k, place=s.get("place"), url=WEBPAGES.find(f"mission-{n:02d}.html", h))
        ident, t = f"dialogue/{n}/{slug(k)}", f"Dialogue > {group} > {h}"
    else:
        i = BY_TITLE[h]
        q = QUESTS[i][1]
        meta = dict(areas=q.get("areas", []), place=q.get("place"), url=WEBPAGES.find("quests.html", anchor=i))
        ident, t = f"dialogue/{i}", f"Dialogue > {q['kind']}: {h}"
    passages(ident, "dialogue", t, body, "dialogue.md", line, GAME, present=who, **meta)
path = "story/free_conversations.md"
for heads, line, body in sections(read(path)):
    if len(heads) == 1:
        continue
    who = set(re.findall(r"^- ([^“”:]{1,30}): “", body, re.M))
    t = "Conversations outside the missions > " + " > ".join(heads[1:])
    passages("dialogue/outside/" + slug(heads[-1]), "dialogue", t, body, path, line, GAME, present=who, url=WEBPAGES.find("dialogue.html"))

# ---------- the articles
for folder, kind, pre in (("people", "person", ""), ("places", "place", "place-"), ("world", "world", "world-")):
    for f in sorted(glob.glob(f"{C}/{folder}/*.md")):
        s, path = os.path.basename(f)[:-3], os.path.relpath(f, ROOT)
        d, page = A.article(f), "music.html" if s == "music" else f"{pre}{s}.html"
        meta = dict(areas=[a for a in AREAS if slug(a) == s])
        body = d["lead"] + "".join(f"\n- {a}: {b}" for a, b in d["facts"])
        passages(f"{folder}/{s}", kind, f"{d['title']} ({d['tag']})", body, path, 1, url=WEBPAGES.find(page), **meta)
        text = read(path)
        first = text[: text.index("\n## ") + 1].count("\n") + 1
        for heads, line, body in sections(d["body"], first):
            t = " > ".join([d["title"], *heads])
            passages(f"{folder}/{s}/" + "/".join(map(slug, heads)), kind, t, body, path, line, url=WEBPAGES.find(page, heads[-1]), **meta)

RANKS = {e["id"]: e for e in BANK["naytiba"]}
for f in sorted(glob.glob(C + "/enemies/*.md")):
    path = os.path.relpath(f, ROOT)
    for i, e in A.enemies(f).items():
        b = RANKS[i]
        body = f"{e['short']}\n\n**Look:** {e['look']}\n\n**Fight:** {e['fight']}\n\n**Where it is met:** {e['where']}\n\n**Regions:** {', '.join(e['areas'])}"
        body += "".join(f"\n\n**Note:** {x}" for x in e["notes"])
        passages(
            f"enemy/{i}", "enemy", f"Enemy: {b['name']} ({b['group']})", body, path, int(e["@"].split(":")[1]),
            areas=e["areas"], url=WEBPAGES.find(f"enemy-{i}.html"),
        )  # fmt: skip

# ---------- the lore files at the top. Left out: lists of files, sources, and the table of old mistakes.
# lore.md is left out as a whole: it came from a web search and is not reliable (sources/owner.md, O-27)
SKIP = {
    "writers_reference.md": ("7. Corrections to", "8. Sources"),
    "main_story.md": ("",),  # the list of files stands before the first heading
    "music.md": ("4. Who made it",),
}
for path, kind in (
    ("characters_and_voices.md", "voices"), ("enemies.md", "enemy"),
    ("music.md", "music"), ("writers_reference.md", "guide"), ("main_story.md", "guide"),
):  # fmt: skip
    name = {"characters_and_voices.md": "Characters and voices", "enemies.md": "Enemies",
            "music.md": "Music", "writers_reference.md": "Writer's reference", "main_story.md": "Main story"}[path]  # fmt: skip
    for heads, line, body in sections(read(path)):
        rest = heads[1:]
        if any((x == "" and not rest) or (x and rest and rest[0].startswith(x)) for x in SKIP.get(path, ())):
            continue
        t = " > ".join([name, *(re.sub(r"^\d+\. ", "", h) for h in rest)])
        passages(f"{path[:-3]}/" + ("/".join(map(slug, rest)) or "about"), kind, t, body, path, line)
for heads, line, body in sections(read("README.md")):
    if heads[-1].startswith("Instructions for a model"):
        passages("guide/instructions", "guide", heads[-1], body, "README.md", line)

# ---------- the game's own texts
KIND = {"memorysticks": "memorystick", "documents": "document", "passcodes": "passcode", "fish": "fish", "cans": "can"}
bank = f"{WEB}/content/databank.json"
for k, kind in KIND.items():
    for e in BANK[k]:
        g = e["group"]
        title = f"{kind.capitalize()}: {e['name']}" + (f" ({g})" if flat(g) != flat(k) else "")
        body = f"The code {e['name']} opens: {e['text']}" if k == "passcodes" else e["text"]
        if e.get("lead"):
            body = f"{e['lead']}\n{body}"
        body += "".join(f"\n- {a}: {b}" for a, b in e.get("facts") or [])
        passages(f"{kind}/{e['id'].split('-', 1)[1]}", kind, title, body, bank, None, GAME,
                 areas=[g] if g in AREAS else [], url=WEBPAGES.find(k + ".html", anchor=e["id"]))  # fmt: skip
for e in BANK["characters"]:
    passages(f"data bank/{e['id'][3:]}", "data bank", f"Data Bank, Characters: {e['name']}", e["text"], bank, None, GAME)
for e in BANK["naytiba"]:
    body = f"**Ecology:** {e['eco']}" + (f"\n\n**Combat:** " + "\n".join(e["combat"]) if e.get("combat") else "")
    passages(f"data bank/naytiba-{e['id']}", "data bank", f"Data Bank, Naytibas: {e['name']} ({e['group']})", body, bank, None, GAME,
             url=WEBPAGES.find(f"enemy-{e['id']}.html"))  # fmt: skip

ITEMS, TREE = load("items"), load("skill_tree")
CATEGORY = {
    "Miscellaneous", "Materials", "Important Items", "Sub Missions", "Main Missions", "Nano Suits", "Hair", "Documents",
    "Usable Items", "Ammo", "Mission Items", "Design Patterns", "Earrings", "Face Decorations", "Requests",
    "Memorysticks", "Adams Clothes", "Lilys Clothes", "Drone Appearance", "Bait", "Drone",
}  # fmt: skip
PAGE = {
    "items.html": ("usable", "important", "materials", "ammo", "mission", "misc", "patterns"),
    "modules.html": ("exospines", "gear"),
    "wardrobe.html": ("suits", "hair", "glasses", "earrings", "adam", "lily", "drone"),
    "skills.html": ("attack", "survival", "beta", "burst", "tachy", "droneskills"),
}
FACTS = (
    ("Price", "Buy Price"), ("Sells for", "Sell Price"), ("Can be exchanged for", "Can Trade For"),
    ("Made from", "Crafting Recipe"), ("Reward of", "Quest Reward From"), ("Upgrade costs", "Drone Upgrade Cost"),
)  # fmt: skip
FROM = {"NieR": "the NieR:Automata crossover", "NIKKE": "the NIKKE crossover", "Seasonal Content": "a seasonal event",
        "Deluxe Pack": "the Deluxe Edition", "Tachyon Pack": "the Tachyon Pack"}  # fmt: skip


def listed(t):
    return ", ".join(x for x in t.split("\n") if x not in CATEGORY and len(x) > 1)


missing = set(ITEMS) - {k for K in PAGE.values() for k in K}
if missing:
    ERRORS.append(f"items.json has groups that no page shows: {missing}")
for page, K in PAGE.items():
    for k in K:
        g, done = ITEMS[k], {}
        for e in g["items"][: 1 if k == "patterns" else None]:  # the patterns all have the same words
            base = re.sub(r" Mk2$", "", e["name"]) if page == "modules.html" else e["name"]
            done.setdefault(base, []).append(e)
        for base, E in done.items():
            e, skill = E[0], page == "skills.html"
            if k == "patterns":
                base = "Design Pattern"
            use = e["text"].replace("press {attack_strong} to perform", "a heavy attack performs")
            use = use.replace("Press {attack_strong} to attack successively.", "Heavy attacks follow it up.")
            body = use + (f"\n\n{e['Information']}" if e.get("Information") and e["Information"] != e["text"] else "")
            if k == "patterns":
                body += f"\nThere is a separate one for each of {len(g['items'])} suits: " + ", ".join(
                    x["name"].split(": ", 1)[1] for x in g["items"]
                )
            for x in E:
                mark = " (Mk2)" if x is not e else ""
                ef = [x[f"Effect {z}"] for z in (1, 2, 3) if x.get(f"Effect {z}")]
                if ef:
                    body += f"\n- Effects{mark}: " + "; ".join(ef)
            if skill:
                body += f"\n- Kind: {e['Type']}"
                if need := TREE[k]["nodes"][e["name"]][2]:
                    body += f"\n- Needs: {', '.join(need)}"
                if e.get("SP Cost"):
                    body += f"\n- Cost: {e['SP Cost']} SP"
            body += "".join(f"\n- {a}: {listed(e[b])}" for a, b in FACTS if e.get(b) and listed(e[b]))
            if e.get("DLC Item"):
                body += f"\n- Comes from {FROM.get(e['DLC Item'], e['DLC Item'])}"
            if "NG+ Item" in e:
                body += "\n- Only in New Game Plus"
            if e.get("Note"):
                body += f"\n- Note: {e['Note']}"
            kind = "skill" if skill else "item"
            title = f"{'Skill' if skill else 'Item'}: {base} ({g['title']})"
            url = WEBPAGES.find(page, base, slug(base) if slug(base) in WEBPAGES.page(page) else "")
            passages(f"{kind}/{k}/{slug(base)}", kind, title, body, f"{WEB}/content/items.json", None, GAME, url=url)
for k, t in TREE.items():
    body = t["open"] + "\n- Skills: " + ", ".join(t["nodes"])
    passages(f"skill/{k}", "skill", f"The {ITEMS[k]['title']} skill tree", body, f"{WEB}/content/skill_tree.json", None, url="skills.html")

# ---------- what the pictures show, one passage for each scene
PICS = defaultdict(list)
for n, l in enumerate(read(f"{WEB}/content/pictures.tsv").rstrip("\n").split("\n")[1:], 2):
    f = l.split("\t")
    PICS[f[4].split(",")[0]].append((n, f[0], f[5]))
SCENE_TITLE = {}
for c in CHUNKS:
    if c["kind"] == "scene" and c["scene"]:
        SCENE_TITLE[c["scene"]] = c
for target, P in PICS.items():
    k, _, i = target.partition(":")
    body = "\n".join(f"- {cap} ({WEB}/assets/img/scenes/{p}.webp)" for _, p, cap in P)
    for _, p, _ in P:
        if not os.path.exists(f"{SITE}/assets/img/scenes/{p}.webp"):
            ERRORS.append(f"no picture {p}")
    if k == "scene" and i in SCENE_TITLE:
        s = SCENE_TITLE[i]
        meta = {x: s[x] for x in ("mission", "scene", "place", "present", "url")}
        t = s["title"]
    elif k == "quest" and i in QUESTS:
        q = QUESTS[i][1]
        t, meta = f"{q['kind']}: {q['title']}", dict(areas=q.get("areas", []), url=WEBPAGES.find("quests.html", anchor=i))
    else:
        ERRORS.append(f"pictures.tsv: unknown target {target}")
        continue
    passages(f"pictures/{slug(i)}", "pictures", f"Pictures > {t}", body, f"{WEB}/content/pictures.tsv", P[0][0], **meta)


# ---------- checks
def check():
    ERRORS.extend(f"{w}: {x}" for w, x in FOUND)
    for i, c in Counter(c["id"] for c in CHUNKS).items():
        if c > 1:
            ERRORS.append(f"{c} passages are called {i}")
    for c in CHUNKS:
        if len(c["text"]) > MAX * 1.35:
            ERRORS.append(f"{c['id']} has {len(c['text'])} characters")
        if not c["text"].split("\n", 1)[1].strip():
            ERRORS.append(f"{c['id']} is empty")
    # nothing may get lost: every sentence of the prose files must be in a passage from the same file
    have = defaultdict(list)
    for c in CHUNKS:
        have[c["source"]].append(flat(c["title"]) + " " + flat(c["text"].split("\n", 1)[1]))
    lost = 0
    for path in sorted(p for p in have if p.endswith(".md") and p != "README.md"):
        all_ = " " + " ".join(have[path]) + " "
        text = read(path)
        for heads, line, body in sections(text):
            rest = heads[1:]
            skip = SKIP.get(path, ())
            if any((x == "" and not rest) or (x and rest and rest[0].startswith(x)) for x in skip):
                continue
            if path == "dialogue.md" and (len(heads) < 3 or heads[1].startswith("Outside")):
                continue
            if path == "story/free_conversations.md" and not rest:
                continue
            for l in body.split("\n"):
                l = re.sub(r"^(title|tag|lead|fact|kind|areas|who|enemies|[a-z]+): ", "", clean(l))
                for s in re.split(r"(?<=[.!?…”)|])\s+", l):
                    if len(flat(s)) > 3 and flat(s) not in all_:
                        lost += 1
                        if lost <= 40:
                            ERRORS.append(f"{path}:{line}: not in any passage: “{s[:90]}”")
    if lost > 40:
        ERRORS.append(f"… and {lost - 40} more sentences that are in no passage")


def write():
    with open(HERE + "/chunks.jsonl", "w", encoding="utf-8") as f:
        for c in CHUNKS:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    db = HERE + "/stellarblade.db"
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE chunks (n INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, wording TEXT NOT NULL,
            title TEXT NOT NULL, mission INTEGER, scene TEXT, place TEXT, source TEXT NOT NULL, line INTEGER, url TEXT,
            "group" TEXT NOT NULL, part INTEGER NOT NULL, parts INTEGER NOT NULL, text TEXT NOT NULL);
        CREATE INDEX by_kind ON chunks (kind);
        CREATE INDEX by_scene ON chunks (mission, scene);
        CREATE INDEX by_group ON chunks ("group", part);
        -- what: present (who is there), area (the region it belongs to), person / place / enemy (named in the text)
        CREATE TABLE tags (n INTEGER NOT NULL REFERENCES chunks, what TEXT NOT NULL, name TEXT NOT NULL);
        CREATE INDEX by_tag ON tags (name, what);
        CREATE VIRTUAL TABLE search USING fts5 (title, text, content='chunks', content_rowid='n',
            tokenize="porter unicode61 remove_diacritics 2");
    """)
    cols = ("id", "kind", "wording", "title", "mission", "scene", "place", "source", "line", "url", "group", "part", "parts", "text")
    for n, c in enumerate(CHUNKS, 1):
        con.execute(f"INSERT INTO chunks VALUES (?{',?' * len(cols)})", (n, *(c[k] for k in cols)))
        T = [("present", x) for x in c["present"]] + [("area", x) for x in c["areas"]]
        for k, w in (("people", "person"), ("areas", "place"), ("enemies", "enemy")):
            T += [(w, x) for x in c["mentions"][k]]
        con.executemany("INSERT INTO tags VALUES (?,?,?)", [(n, *t) for t in T])
    con.execute("INSERT INTO search (search) VALUES ('rebuild')")
    con.commit()
    con.execute("VACUUM")
    con.close()


if __name__ == "__main__":
    check()
    if ERRORS:
        print(*ERRORS, sep="\n")
        sys.exit(f"{len(ERRORS)} mistakes; nothing was written")
    write()
    size = sorted(len(c["text"]) for c in CHUNKS)
    print(*(f"{v:6} {k}" for k, v in Counter(c["kind"] for c in CHUNKS).most_common()), sep="\n")
    print(f"{len(CHUNKS)} passages, {sum(size):,} characters; middle {size[len(size) // 2]}, longest {size[-1]}")
