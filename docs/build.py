"""Builds the compendium. Usage: python3 site/build.py

Reads site/content/ (texts written for the site, Data Bank, transcripts, list of pictures) and ../story/ (the full accounts).
Writes the .html files next to this script and assets/data/search.js, assets/data/*.js. No server is needed to read the result.
If something in the content is wrong, it lists every mistake with its place, writes nothing and ends with status 1. Needs Python 3.12 and Prettier (`npm install -g prettier`).
"""

import re, os, sys, json, html, glob, difflib, subprocess
from collections import Counter

SITE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SITE + "/tools")
import check_missions as M, check_articles as A, talks
from problems import FOUND, problem, unknown, show

C = SITE + "/content"
ROOT = M.ROOT


def load(p):
    try:
        return json.load(open(f"{C}/{p}"))
    except FileNotFoundError:
        sys.exit(f"{show(f'{C}/{p}')}: the file is missing; nothing was written")
    except json.JSONDecodeError as x:
        sys.exit(
            f"{show(f'{C}/{p}', x.lineno)}: not valid JSON, column {x.colno}: {x.msg}; nothing was written"
        )


esc = lambda s: html.escape(s, quote=False)
att = lambda s: html.escape(s, quote=True)
slug = lambda s: re.sub(r"[^a-z0-9α-ω]+", "-", re.sub(r"[“”‘’*]", "", s).lower()).strip(
    "-"
)


def plain(t):
    return re.sub(r"\s+", " ", re.sub(r"[*`#|]", "", t)).strip()


def snip(t, n=190):
    t = plain(t)
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"


has = lambda p: os.path.exists(f"{SITE}/assets/img/{p}.webp")

MISS = load("missions.json")
BANK = load("databank.json")
LINES = load("transcripts.json")
if os.path.exists(C + "/transcripts_extra.json"):
    LINES.update(load("transcripts_extra.json"))
QLINES = load(
    "quest_transcripts.json"
)  # the dialogue of the side stories: {address: [[second, speaker, line]]}
STORY = {n: M.story(n) for n in range(1, 16)}
SC = {
    n: [s for s in M.scenes(STORY[n]) if s[0]] for n in STORY
}  # scenes of a mission: (id, title, text)
anchor = lambda i: "s-" + i.replace(".", "-") if re.match(r"\d", i) else slug(i)
SCENE = {s[0]: (n, s[1]) for n, L in SC.items() for s in L}
TEXT = {}
for n in STORY:
    TEXT[n] = M.texts(n)
    for e in M.account(n)[1]:
        problem(show(f"{C}/missions/{n:02d}.edits.txt"), e)
url = lambda i: f"mission-{SCENE[i][0]:02d}.html#{anchor(i)}"
key = lambda i: (
    i
    if i in LINES
    else next(
        (
            k
            for k in LINES
            if not k[0].isdigit() and (i.startswith(k + ":") or i.startswith(k + " "))
        ),
        None,
    )
)
entries = []  # for search and previews: address, title, kind, text, picture


# ---------- articles, enemies, pictures
def folder(f):
    return {
        os.path.basename(p)[:-3]: A.article(p)
        for p in sorted(glob.glob(f"{C}/{f}/*.md"))
    }


PEOPLE, PLACES, WORLD = folder("people"), folder("places"), folder("world")
ENEMY = {}
for p in glob.glob(C + "/enemies/*.md"):
    for i, e in A.enemies(p).items():
        if i in ENEMY:
            problem(e["@"], f"“{i}” is also in {ENEMY[i]['@']}")
        ENEMY[i] = e
MAJOR = [
    "eve",
    "adam",
    "lily",
    "drone",
    "tachy",
    "raven",
    "orcal",
    "mother-sphere",
    "mann",
]
FIG = {"mother-sphere": "mother"}
CHAR = {
    "mann": ["Mann"],
    "royal-guards": ["Rael", "Quiel", "Shael"],
    "lily": ["Lily"],
    "iberis-and-arisa": [],
}
# pictures: id, video, second, crop, targets, caption
PICS = []
for n, l in enumerate(open(C + "/pictures.tsv"), 1):
    f = l.rstrip("\n").split("\t")
    at = show(C + "/pictures.tsv", n)
    if n == 1 and f[0] == "id":
        continue
    if len(f) != 6 or not re.fullmatch(r"\d+(\.\d+)?", f[2]):
        problem(
            at,
            f"needs 6 columns (id, video, second, crop, targets, caption) with tabs between them, has {len(f)}: “{l[:50].strip()}”",
        )
        continue
    if not (has("scenes/" + f[0]) and has(f"scenes/{f[0]}-s")):
        problem(
            at, f"no picture assets/img/scenes/{f[0]}.webp (or its small version -s)"
        )
        continue
    if any(p["id"] == f[0] for p in PICS):
        problem(at, f"the picture {f[0]} is there twice")
    PICS.append(
        dict(id=f[0], video=f[1], sec=float(f[2]), to=f[4].split(","), cap=f[5], at=at)
    )
WPIC = load("world_pics.json")


def pics(target):
    if target.startswith("world:"):
        return [p for i in WPIC.get(target[6:], []) for p in PICS if p["id"] == i]
    return [p for p in PICS if target in p["to"]]


def shot(p, cls=""):
    return f'<a class="shot {cls}" href="assets/img/scenes/{p["id"]}.webp" data-cap="{att(p["cap"])}"><img src="assets/img/scenes/{p["id"]}-s.webp" alt="{att(p["cap"])}" loading="lazy" width="480" height="270"></a>'


def strip(L):
    return f'<div class="shots">{"".join(map(shot, L))}</div>' if L else ""


def lead_pic(target, other=None):
    """The wide picture for a page head."""
    L = pics(target)
    return f"assets/img/scenes/{L[0]['id']}.webp" if L else other


# ---------- links inside the texts
LINK = {}
NAMES = {
    "adam": ["Adam"],
    "lily": ["Lily Artemis II", "Lily"],
    "drone": ["Drone"],
    "tachy": ["Tachy"],
    "raven": ["Raven"],
    "orcal": ["Orcal"],
    "mann": ["Mann"],
    "mother-sphere": ["Mother Sphere"],
    "eve": [],
    "royal-guards": ["Rael", "Quiel", "Shael", "Mael", "Royal Guards", "Royal Guard"],
    "iberis": ["Iberis"],
    "arisa": ["Arisa"],
    "d1g-g2r": ["D1G-g2r"],
    "residents": [],
}
for s, d in PEOPLE.items():
    for w in NAMES.get(s, [d["title"]]):
        LINK[w] = s + ".html"
PNAME = {
    "star-descent": ["Star Descent", "Drop Point"],
    "colony": ["the Colony"],
    "nest": ["the Nest", "Hall of Life"],
    "wasteland": ["Wasteland"],
    "great-desert": ["Great Desert"],
    "world": [],
}
for s, d in PLACES.items():
    for w in PNAME.get(s, [d["title"]]):
        LINK[w] = f"place-{s}.html"
for e in BANK["naytiba"]:
    if e["id"] not in (
        "adam",
        "orcal",
        "raven",
        "tachy",
        "hive",
        "mite",
        "tentacle",
        "barnacle",
        "cocoon",
        "droid",
        "lump",
        "guardian",
        "providence",
    ):
        LINK[e["name"]] = f"enemy-{e['id']}.html"
LINK["Providence"] = "enemy-providence.html"
WLINK = load("world_links.json") if os.path.exists(C + "/world_links.json") else {}
for w, u in WLINK.items():
    if u.startswith("world-") and u.split("#")[0][6:-5] not in WORLD:
        problem(
            show(C + "/world_links.json"), f"“{w}” leads to {u}, which does not exist"
        )
    LINK[w] = u
for kind, file in (
    ("documents", "documents.html"),
    ("memorysticks", "memorysticks.html"),
):
    for e in BANK[kind]:
        if (
            len(e["name"].split()) >= 3 or (len(e["name"]) > 13 and " " in e["name"])
        ) and e["name"] not in LINK:
            LINK[e["name"]] = f"{file}#{e['id']}"
# ---------- items and side stories: names and addresses
ITEMS = load("items.json") if os.path.exists(C + "/items.json") else {}
QLOG = load("quest_log.json") if os.path.exists(C + "/quest_log.json") else []
XLOG = (
    load("quest_log_extra.json") if os.path.exists(C + "/quest_log_extra.json") else {}
)
BOARD = load(
    "quest_board.json"
)  # requests: notice, EVE's report and log, word for word
QUESTS = {}
for p in ("side", "requests", "bosses"):
    for i, q in A.quests(f"{C}/quests/{p}.md").items():
        if i in QUESTS:
            problem(q["@"], f"“{i}” is also in {QUESTS[i]['@']}")
        QUESTS[i] = q
for i in BOARD:
    if i not in QUESTS:
        unknown("site/content/quest_board.json", i, QUESTS, "request")
for i in QLINES:
    if i not in QUESTS:
        unknown(show(C + "/quest_transcripts.json"), i, QUESTS, "side story")
LINES.update(QLINES)
FREE = talks.free()  # the talks outside missions and side stories, by address
LINES.update({i: d["lines"] for i, d in FREE.items()})
IPAGE = {
    "items.html": (
        "Things to carry",
        "Everything EVE can find, buy, use and exchange, with the description that the game gives it.",
        ["usable", "important", "materials", "ammo", "mission", "misc"],
    ),
    "modules.html": (
        "Exospines and Gear",
        "The modules that EVE plugs into her spine and her sockets, with the notes that the game attaches to them.",
        ["exospines", "gear"],
    ),
    "wardrobe.html": (
        "Suits and looks",
        "Nano Suits, hairstyles, glasses, earrings, and what Adam, Lily and the Drone can wear.",
        ["suits", "hair", "glasses", "earrings", "adam", "lily", "drone"],
    ),
    "skills.html": (
        "Skills",
        "What EVE and the Drone can learn, tree by tree, and when each tree opens.",
        ["attack", "survival", "beta", "burst", "tachy", "droneskills"],
    ),
}
HOME, IDS = {}, {}  # name -> address
for p, (_, _, K) in IPAGE.items():
    for k in K:
        for e in ITEMS.get(k, {}).get("items", []):
            e["base"] = (
                re.sub(r" Mk2$", "", e["name"]) if p == "modules.html" else e["name"]
            )
            i = slug(e["base"])
            if IDS.setdefault((p, i), k) != k:
                i += "-" + k
            e["aid"] = i
            HOME.setdefault(e["name"], f"{p}#{i}")
for i, q in QUESTS.items():
    HOME[q["title"]] = HOME[q["title"].replace("’", "'")] = "quests.html#" + i
    if (
        len(q["title"].split()) > 1
        and q["title"] not in LINK
        and q["kind"] in ("Side mission", "Request")
    ):
        LINK[q["title"]] = "quests.html#" + i  # one-word titles would match everywhere
for k in (
    "usable",
    "important",
    "materials",
    "ammo",
    "misc",
    "exospines",
    "gear",
    "suits",
):
    for e in ITEMS.get(k, {}).get("items", []):
        if " " in e["name"] or e["name"] in ("Vitcoin", "Omnibolt", "Militaria"):
            LINK.setdefault(e["name"], HOME[e["name"]])
LINK.setdefault("skill trees", "skills.html")
KEYS = {re.sub(r"[’']", "'", esc(k)): v for k, v in LINK.items()}
WORDS = (
    re.compile(
        r"(?<![\w-])("
        + "|".join(
            re.escape(k).replace("'", "[’']")
            for k in sorted(KEYS, key=len, reverse=True)
        )
        + r")(?![\w-])"
    )
    if KEYS
    else re.compile(r"(?!)")
)


# ---------- checks that need several files; from here on every mistake that would make a page wrong or incomplete is known
def stop():
    if FOUND:
        print(
            f"{len(FOUND)} mistake{'s' * (len(FOUND) > 1)} in the content; nothing was written:",
            *(f"  {w}: {t}" for w, t in FOUND),
            sep="\n",
            file=sys.stderr,
        )
        sys.exit(1)


NAY = {e["id"]: e["name"] for e in BANK["naytiba"]}
for i, e in ENEMY.items():
    if i not in NAY:
        unknown(e["@"], i, NAY, "enemy (it is not in the Data Bank)")
for i in NAY:
    if i not in ENEMY:
        problem("site/content/enemies/", f"no block for “{i}”")
for L in [T["scenes"] for T in TEXT.values()] + [QUESTS]:
    for i, x in L.items():
        for e in x.get("enemies", []):
            if e not in NAY.values() and e not in open(
                C + "/enemy_names.txt"
            ).read().split("\n"):
                unknown(x["@"], e, NAY.values(), "enemy")
TARGET = {
    "scene": SCENE,
    "enemy": NAY,
    "person": PEOPLE,
    "place": PLACES,
    "head": PLACES,
    "world": WORLD,
    "quest": QUESTS,
}
for p in PICS:
    for t in p["to"]:
        k, _, v = t.partition(":")
        if k not in TARGET:
            unknown(p["at"], k, TARGET, "kind of target")
        elif v not in TARGET[k]:
            unknown(p["at"], v, TARGET[k], k)
for w, L in WPIC.items():
    if w not in WORLD:
        unknown(show(C + "/world_pics.json"), w, WORLD, "article")
    for i in L:
        if not any(p["id"] == i for p in PICS):
            problem(
                show(C + "/world_pics.json"), f"“{w}”: no picture {i} in pictures.tsv"
            )
for p in sorted(glob.glob(C + "/**/*.md", recursive=True)) + sorted(
    glob.glob(ROOT + "/story/*.md")
):
    for n, l in enumerate(open(p), 1):
        for m in re.findall(
            r"\((\d{1,2}\.\d{1,2}[a-z]?(?:, \d{1,2}\.\d{1,2}[a-z]?)*)\)", l
        ):
            for i in m.split(", "):
                if i not in SCENE:
                    problem(show(p, n), f"no such scene: ({i})")
stop()

# ---------- quotes: find the line in the transcripts
norm = lambda s: re.sub(
    r"[^a-z0-9 ]+",
    "",
    re.sub(r"['’]", "", re.sub(r"<[^>]+>", "", html.unescape(s)).lower()).replace(
        "-", " "
    ),
).split()
FLAT = {}
for i, L in LINES.items():
    W = []
    at = []
    for j, l in enumerate(L):
        for w in norm(l[2]):
            W.append(w)
            at.append(j)
    FLAT[i] = (" " + " ".join(W) + " ", W, at)


def marks(t):
    """Words together with the marks that end a sentence: “Ta... Tachy?” becomes “ ta ~ tachy ? ”."""
    T = re.findall(
        r"[a-z0-9]+|[.!?…]+",
        re.sub(r"['’]", "", re.sub(r"<[^>]+>", "", html.unescape(t)).lower()),
    )
    return (
        " "
        + " ".join(
            x
            if x[0].isalnum()
            else "?"
            if "?" in x
            else "!"
            if "!" in x
            else "."
            if x == "."
            else "~"
            for x in T
        )
        + " "
    )


EXACT = {
    i: [(marks(l[2]), [norm(x) for x in re.findall(r"“([^”]+)”", l[2])]) for l in L]
    for i, L in LINES.items()
}


def exact(q, i):
    """The line that has the quotation as one or more whole sentences with the same marks. A quotation without a mark at its end
    must be the whole line, or stand in quotation marks there as well; most of these are names or signs."""
    m = marks(q)
    w = norm(q)
    comma = q.rstrip().endswith(",")
    for j, (l, names) in enumerate(EXACT[i]):
        if m[-2] in ".!?~":
            k = l.find(m)
            while k >= 0:
                if k == 0 or l[k - 1] in ".!?~":
                    return j
                k = l.find(m, k + 1)
        elif (
            l in (m, m + ". ", m + "~ ")
            or w in names
            or (comma and re.search(r"(^|[.!?~])" + re.escape(m) + "[.~] ", l))
        ):
            return j


def hit(words, i):
    s, W, at = FLAT[i]
    q = " " + " ".join(words) + " "
    p = s.find(q)
    if p >= 0:
        return at[s[: p + 1].count(" ") - 1]
    k = len(words)
    if k < 4:
        return None
    best, where = 0.82, None
    for a in range(0, max(1, len(W) - k + 1)):
        if W[a : a + 3] and not set(W[a : a + 3]) & set(words[:4]):
            continue
        r = difflib.SequenceMatcher(None, words, W[a : a + k], autojunk=False).ratio()
        if r > best:
            best, where = r, at[a]
    return where


COUNT = {"quotes": 0, "found": 0}


def find_line(q, near, cited=()):
    """cited: the scenes that the text names after the quotation. near: the scene or scenes that the text is about. Both are searched in order,
    first for the exact sentences, then for something close to them. One or two words are too few for the second search,
    and count only in a scene that is named or is the page's own. A whole match elsewhere counts only for longer sentences."""
    order = [*near, *cited] if len(near) == 1 else [*cited, *near]
    if not (w := norm(q)):
        return
    for i in order if len(w) > 2 else [*near, *cited] if len(near) == 1 else cited:
        if (j := exact(q, i)) is not None:
            return i, j
    for part in sorted(re.split(r"\.\.\.|…", q), key=len, reverse=True)[:2]:
        w = norm(part)
        if len(w) < 3:
            continue
        for i in order:
            if (j := hit(w, i)) is not None:
                return i, j
        if len(w) >= 5:
            f = " " + " ".join(w) + " "
            for i, (s, W, at) in FLAT.items():
                if f in s:
                    return i, at[s[: s.find(f) + 1].count(" ") - 1]


def quotes(h, near):
    def one(m):
        t = m[1]
        if t.count("<") and re.sub(
            r"<(a|i|strong)\b[^>]*>(?:(?!</\1>).)*</\1>", "", t
        ).count("<"):
            return m[0]
        c = re.search(
            r"\((\d{1,2}\.\d{1,2}[a-e]?(?:, \d{1,2}\.\d{1,2}[a-e]?)*)\)",
            re.sub(r"<[^>]+>", "", h[m.end() :])[:250],
        )
        COUNT["quotes"] += 1
        r = find_line(
            t, near, [k for i in c[1].split(", ") if (k := key(i))] if c else []
        )
        if not r:
            return m[0]
        COUNT["found"] += 1
        return f'<span class="say-q" role="button" aria-haspopup="dialog" tabindex="0" data-q="{att(r[0])}:{r[1]}">“{t}”</span>'

    return re.sub(r"“([^“”]{2,600})”", one, h) if near is not None else h


# ---------- the small part of markdown that the files use
def inline(t, page, seen, near=None):
    raw = t
    t = esc(t).replace("\\*", "\x01")
    t = re.sub(r"`([^`]+)`", r"\1", t)
    t = re.sub(r"\*\*(.+?:)\*\*", r'<b class="k">\1</b>', t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<i>\1</i>", t)
    t = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" rel="noopener">\1</a>', t
    )

    def ref(m):
        return f'<a href="{url(m[0])}">{m[0]}</a>' if m[0] in SCENE else m[0]

    if "**" in t:
        problem(
            page,
            f"** without its partner: “{raw[max(0, raw.rfind('**') - 40) :][:80]}”",
        )
    if m := re.search(r"\[[^\]]*\]\([^)]*\)?", t):
        problem(
            page,
            f"only links to http(s) addresses are possible, others are made by themselves: “{m[0][:80]}”",
        )
    parts = re.split(r"(<[^>]+>)", t)
    inside = False
    for i in range(0, len(parts), 2):
        if i:
            inside = parts[i - 1].startswith("<a ") or (
                inside and parts[i - 1] != "</a>"
            )
        if inside:
            continue  # the words of an outside link stay as they are
        s = re.sub(
            r"(?<![\d.:])\d{1,2}\.\d{1,2}[a-e]?(?![\d.%]|\w| ?m\b| metres| per| hours| kg| cm)",
            ref,
            parts[i],
        )

        def nm(m):
            u = KEYS[m[0].replace("’", "'")]
            if u in seen or u.split("#")[0] == page:
                return m[0]
            seen.add(u)
            return f'<a href="{u}">{m[0]}</a>'

        q = re.split(r"(<a.*?</a>)", s)
        for j in range(0, len(q), 2):
            q[j] = WORDS.sub(nm, q[j])
        parts[i] = "".join(q)
    return quotes("".join(parts), near).replace(
        "\x01", "*"
    )  # \* is a star that is meant as a star


def md(t, page, toc=None, pre="", near=None, shift=0):
    H, L, seen = [], t.strip("\n").split("\n"), set()
    i = 0
    while i < len(L):
        l = L[i]
        if not l.strip():
            i += 1
            continue
        if l.strip() == "---":
            H.append("<hr>")
            i += 1
            continue  # a jump to another time or place
        m = re.match(r"(#{2,4}) (.*)", l)
        if m:
            seen = set()
            title = re.sub(r"^\d+\. ", "", plain(m[2]))
            a = slug(pre + title)
            lev = min(5, len(m[1]) + shift)
            H.append(f'<h{lev} id="{a}">{esc(title)}</h{lev}>')
            if toc is not None:
                toc.append((lev, a, title))
            i += 1
            continue
        if l.startswith("|"):
            R = []
            while i < len(L) and L[i].startswith("|"):
                R.append([c.strip() for c in L[i].strip().strip("|").split("|")])
                i += 1
            R = [r for r in R if not all(re.fullmatch(r":?-+:?", c) for c in r)]
            H.append(
                '<div class="tw"><table><thead><tr>'
                + "".join(f"<th>{inline(c, page, seen)}</th>" for c in R[0])
                + "</tr></thead><tbody>"
                + "".join(
                    "<tr>"
                    + "".join(f"<td>{inline(c, page, seen, near)}</td>" for c in r)
                    + "</tr>"
                    for r in R[1:]
                )
                + "</tbody></table></div>"
            )
            continue
        m = re.match(r"\s*([-*]|\d+\.)\s+(.*)", l)
        if m and not l.startswith("**"):
            tag = "ol" if m[1][0].isdigit() else "ul"
            I = []
            while (
                i < len(L)
                and (x := re.match(r"(\s*)([-*]|\d+\.)\s+(.*)", L[i]))
                and not L[i].startswith("**")
            ):
                I.append(
                    f"<li{' class=in' if len(x[1]) > 1 else ''}>{inline(x[3], page, seen, near)}</li>"
                )
                i += 1
            st = f' start="{m[1][:-1]}"' if tag == "ol" and m[1] != "1." else ""
            q = (
                tag == "ul"
                and sum(
                    re.search(r"<li[^>]*>(<span[^>]*>)?“", x) is not None for x in I
                )
                * 2
                > len(I)
                and len(I) > 1
            )
            H.append(f"<{tag}{st}{' class=q' if q else ''}>{''.join(I)}</{tag}>")
            continue
        H.append(f"<p>{inline(l, page, seen, near)}</p>")
        i += 1
    return "\n".join(H)


def under(body, title):
    """The text below a heading, for previews. If a smaller heading follows at once, the text below that one."""
    L = re.split(r"^(#{2,4}) (.*)$", body, flags=re.M)
    level = 0
    for h, t, b in zip(L[1::3], L[2::3], L[3::3]):
        if level and len(h) <= level:
            break
        if not level and re.sub(r"^\d+\. ", "", plain(t)) == title:
            level = len(h)
        if level and b.strip():
            return snip(b.strip())
    return ""


# ---------- the frame of a page
NAV = [
    ("missions.html", "Missions"),
    ("quests.html", "Side stories"),
    ("people.html", "People"),
    ("places.html", "Places"),
    ("enemies.html", "Enemies"),
    ("world.html", "World"),
    ("things.html", "Items"),
    ("databank.html", "Data Bank"),
    ("gallery.html", "Gallery"),
    ("music.html", "Music"),
]
WRITTEN = {}


def page(name, title, body, tab="", cls="", script=""):
    nav = "".join(
        f'<a href="{u}"{" aria-current=page" if u == tab else ""}>{t}</a>'
        for u, t in NAV
    )
    WRITTEN[
        name
    ] = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} | Stellar Blade compendium</title><link rel="icon" href="assets/img/ui/icon.svg"><link rel="stylesheet" href="assets/css/site.css"></head><body class="{cls}">
<a class="skip" href="#main">To the text</a><header class="top"><a class="logo" href="index.html">STELLAR <b>BLADE</b><small>Compendium</small></a><nav aria-label="Sections">{nav}</nav><button class="find" id="find"><span>Search</span><kbd>/</kbd></button></header>
{body}
<footer>An unofficial fan compendium. <i>Stellar Blade</i>, its characters, texts, pictures and music belong to SHIFT UP Corporation. It tells the whole story, endings included. <a href="about.html">About and sources</a></footer><script src="assets/data/search.js"></script><script src="assets/js/site.js"></script>{script}</body></html>'''


def head(tag, title, text, facts, extra="", pic="", cls=""):
    """The head of a page, laid out like the detail panel of the game's menu."""
    rows = "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in facts if b and b != "—")
    return f'<div class="head {cls}">{pic}<div><p class="tag">{tag}</p><h1 class="glow">{title}</h1><p class="say">{text}</p>{f"<dl>{rows}</dl>" if rows else ""}{extra}</div></div>'


wide = lambda src: (
    f'<i class="pic" style="background-image:url({src})"></i>' if src else ""
)


def toc_html(toc, lev=(2, 3), title="On this page", count=""):
    return (
        '<nav class="toc" aria-label="On this page"><h2>'
        + title
        + (f"<i>{count}</i>" if count else "")
        + '</h2><ol class="scroll">'
        + "".join(
            f'<li class="l{l}"><a href="#{a}">{esc(t)}</a></li>'
            for l, a, t in toc
            if l in lev
        )
        + "</ol></nav>"
    )


def barcode(L, W=3.4, link=None, label="Scenes of this mission", cap=""):
    """The game's barcode. Every item (id, title, length) is a group of bars, and the group is as wide as the item is long."""
    total = sum(s[2] for s in L)
    seed = len(L) * 977 + total
    H = ""

    def rnd():
        nonlocal seed
        seed = seed * 16807 % 2147483647
        return seed / 2147483647

    for s in L:
        w, x, G = W * s[2] / total, 0, []
        while x < w - 0.03:
            b, g = (
                [0.022, 0.022, 0.034, 0.05, 0.066][int(rnd() * 5)],
                [0.02, 0.02, 0.03, 0.044][int(rnd() * 4)],
            )
            e = min(x + b, w - 0.018)
            if e - x < 0.012:
                break
            G += [
                f"currentColor {x / w * 100:.2f}% {e / w * 100:.2f}%",
                f"transparent 0 {min(100, (e + g) / w * 100):.2f}%",
            ]
            x = e + g
        n = att(((s[0] + " ") if s[0] != s[1] else "") + s[1])
        H += f'<a href="{link(s) if link else "#" + anchor(s[0])}" style="--n:{s[2]};--b:linear-gradient(90deg,{",".join(G) or "currentColor 60%"},transparent 0)" title="{n}" aria-label="{n}"></a>'
    return f'<div class="bars" role="group" aria-label="{label}">{H}{cap and f"<span class=cap>{cap}</span>"}</div>'


bars = {n: [(s[0], s[1], max(300, len(s[2]))) for s in L] for n, L in SC.items()}

# ---------- people and enemies named in a scene
WHO = {}
for s, d in PEOPLE.items():
    for w in NAMES.get(s) or [d["title"]]:
        WHO[w] = s
WHO["EVE"] = "eve"
WHO["The Drone"] = WHO["Drone"] = "drone"
EN = {e["name"]: e for e in BANK["naytiba"]}


def person(w):
    m = re.match(r"(.*?)( \(.*\))?$", w)
    s = WHO.get(re.sub(r"^the ", "", m[1]))
    return (f'<a href="{s}.html">{esc(m[1])}</a>' if s in PEOPLE else esc(m[1])) + (
        f"<small>{esc(m[2])}</small>" if m[2] else ""
    )


enemy_link = lambda n: (
    f'<a href="enemy-{EN[n]["id"]}.html">{esc(n)}</a>' if n in EN else esc(n)
)
SEEN = {}  # enemy id -> scenes; person slug -> scenes
for n in TEXT:
    for i, s in TEXT[n]["scenes"].items():
        for x in s.get("enemies", []):
            if x in EN:
                SEEN.setdefault("enemy:" + EN[x]["id"], []).append(i)
        for x in s.get("who", []):
            w = WHO.get(re.sub(r"^the ", "", re.sub(r" \(.*", "", x)))
            if w and i not in SEEN.get("person:" + w, []):
                SEEN.setdefault("person:" + w, []).append(i)


def scene_list(L, title):
    """Scenes grouped by mission."""
    if not L:
        return ""
    G = {}
    for i in L:
        G.setdefault(SCENE[i][0], []).append(i)
    return (
        f'<h2 id="scenes">{title}</h2><ul class="scn">'
        + "".join(
            f"<li><b>{MISS[n - 1]['t']}</b> "
            + " ".join(
                f'<a href="{url(i)}">{(i + " ") if i != SCENE[i][1] else ""}{esc(SCENE[i][1])}</a>'
                for i in I
            )
            + "</li>"
            for n, I in G.items()
        )
        + "</ul>"
    )


# ---------- missions
DATA = {}  # files for assets/data
for m in MISS:
    n = m["n"]
    name = f"mission-{n:02d}.html"
    T = TEXT[n]
    toc = []
    B = ""
    acc = {s[0]: s[2] for s in M.scenes(M.account(n)[0])}
    if "Overview" in T:
        toc.append((2, "overview", "Overview"))
        B += f'<h2 id="overview">Overview</h2>{md(T["Overview"], name, near=[i for i in FLAT if i in SCENE and SCENE[i][0] == n])}'
    if "What changes" in T:
        toc.append((2, "what-changes", "What changes"))
        B += (
            '<h2 id="what-changes">What changes</h2><ul>'
            + "".join(f"<li>{inline(x, name, set())}</li>" for x in T["What changes"])
            + "</ul>"
        )
    B += '<div class="tools"><h2 id="scenes">Scene by scene</h2><button data-all aria-pressed="false">Open every full account</button></div>'
    if acc[""].strip():
        intro = re.sub(r"\A\s*# .*\n", "", acc[""])
        B += (
            f'<details class="acc first"><summary>Before the first scene</summary><div>{md(intro, name)}</div></details>'
            if intro.strip()
            else ""
        )
    for i, title, _ in SC[n]:
        s = T["scenes"].get(i, {})
        k = key(i)
        near = [k] if k else []
        a = anchor(i)
        lines = len(LINES[k]) if k else 0
        toc.append((3, a, f"{i} {title}" if i != title else title))
        num = f"<span>{i}</span> " if i != title else ""
        meta = "".join(
            f"<div><dt>{t}</dt><dd>{v}</dd></div>"
            for t, v in (
                ("Place", esc(s.get("place", ""))),
                ("Present", ", ".join(map(person, s.get("who", [])))),
                ("Enemies", ", ".join(map(enemy_link, s.get("enemies", [])))),
            )
            if v
        )
        P = pics("scene:" + i)
        full = md(acc.get(i, ""), name, pre=a + "-", near=near, shift=2)
        B += (
            f'<section class="sc"><h3 id="{a}">{num}{esc(title)}</h3>'
            + (f'<dl class="meta">{meta}</dl>' if meta else "")
            + (
                f"<figure>{shot(P[0])}<figcaption>{esc(P[0]['cap'])}</figcaption></figure>"
                if P
                else ""
            )
            + (md(s["summary"], name, near=near) if s.get("summary") else "")
            + (
                f'<ul class="notes">{"".join(f"<li>{inline(x, name, set(), near)}</li>" for x in s["notes"])}</ul>'
                if s.get("notes")
                else ""
            )
            + strip(P[1:])
            + (
                f'<div class="acts"><button class="tb" data-t="{att(k)}">Dialogue <small>{lines} lines</small></button></div>'
                if lines
                else ""
            )
            + (
                f'<details class="acc"{"" if s else " open"}><summary>Full account</summary><div>{full}</div></details>'
                if full
                else ""
            )
            + "</section>"
        )
        entries.append(
            [
                f"{name}#{a}",
                f"{i} {title}" if i != title else title,
                "Scene",
                snip(
                    s.get("summary")
                    or re.sub(r"^\*\*Where:\*\*\s*", "", acc.get(i, "").strip())
                ),
                (f"scenes/{P[0]['id']}-s" if P else f"missions/{n:02d}-s"),
            ]
        )
    prev = (
        f'<a href="mission-{n - 1:02d}.html"><small>Mission {n - 1}</small>{MISS[n - 2]["t"]}</a>'
        if n > 1
        else "<span></span>"
    )
    nxt = (
        f'<a href="mission-{n + 1:02d}.html" class="r"><small>Mission {n + 1}</small>{MISS[n]["t"]}</a>'
        if n < 15
        else "<span></span>"
    )
    top = head(
        f"<b>{n}</b>Mission",
        esc(m["t"]),
        esc(T["lead"]),
        [
            ("Where", esc(m["where"])),
            ("When", esc(m["when"])),
            ("On comms", esc(m["comms"])),
        ],
        barcode(bars[n]),
        wide(f"assets/img/missions/{n:02d}.webp"),
    )
    page(
        name,
        m["t"],
        f'{top}<div class="art two-col">{toc_html(toc, title="Contents")}<main id="main" class="text">{B}<nav class="pn" aria-label="Missions">{prev}{nxt}</nav></main></div>',
        "missions.html",
    )
    entries.append(
        [name, m["t"], f"Mission {n}", snip(T["lead"]), f"missions/{n:02d}-s"]
    )
    data = {i: LINES[k] for i, _, _ in SC[n] if (k := key(i))}
    data = {key(i): v for i, v in data.items()}
    titles = {key(i): (f"{i} {t}" if i != t else t) for i, t, _ in SC[n] if key(i)}
    DATA[f"t-{n:02d}"] = (
        "window.TALK=window.TALK||{};Object.assign(TALK,"
        + json.dumps(
            {
                i: [titles[i], anchor(next(j for j, _, _ in SC[n] if key(j) == i)), v]
                for i, v in data.items()
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + ");\n"
    )
rows = "".join(
    f'<li><a href="mission-{m["n"]:02d}.html"><img src="assets/img/missions/{m["n"]:02d}-s.webp" alt="" width="104" height="43"><b>{m["n"]}</b><span><strong>{esc(m["t"])}</strong><small>{esc(m["area"])}</small></span></a></li>'
    for m in MISS
)
page(
    "missions.html",
    "Missions",
    '<div class="wide" id="main"><h1 class="glow">Missions</h1><p class="lead">The main story in order. Every mission has an overview, a summary of each scene, the complete dialogue and a full account. <a href="dialogue.html">All the dialogue on one page</a></p><ol class="ml">'
    + "".join(
        f'<li><a class="pl" href="mission-{m["n"]:02d}.html"><span class="im" style="background-image:url(assets/img/missions/{m["n"]:02d}.webp)"></span><span class="tx"><small>Mission {m["n"]} · {esc(m["area"])}</small><strong>{esc(m["t"])}</strong><span>{esc(m["d"])}</span></span><em>{len(SC[m["n"]])} scenes</em></a></li>'
        for m in MISS
    )
    + "</ol></div>",
    "missions.html",
)

# ---------- Data Bank
KINDS = [
    (
        "memorysticks",
        "Memorysticks",
        "The last words, memories and orders of the dead, sorted by the region where they lie.",
        "Memorystick",
    ),
    (
        "documents",
        "Documents",
        "Books, journals, messages, prayers and log data from before and after the war.",
        "Document",
    ),
    (
        "passcodes",
        "Passcodes",
        "The Greek-letter codes that open locked doors and chests.",
        "Passcode",
    ),
    ("fish", "Fish", "What bites in the waters of Earth.", "Fish"),
    ("cans", "Cans", "The forty-nine kinds of drink that can still be found.", "Can"),
]
paras = lambda t: "".join(f"<p>{esc(p)}</p>" for p in t.split("\n") if p.strip())


def reader(name, title, about, E, tab, up, kind, body, order=None, below=""):
    """A page like the game's own lists: titles on the left, the chosen text on the right. E: entries with id, name, group, text."""
    G = list(dict.fromkeys(e["group"] for e in E))
    if order:
        G.sort(key=lambda g: order.index(g) if g in order else 4)
    flt = (
        '<div class="flt" role="group" aria-label="Show"><button aria-pressed="true" data-g="">All <small>'
        + str(len(E))
        + "</small></button>"
        + "".join(
            f'<button aria-pressed="false" data-g="{slug(g)}">{g} <small>{sum(e["group"] == g for e in E)}</small></button>'
            for g in G
        )
        + "</div>"
        if len(G) > 1
        else ""
    )
    icon = lambda e, c: (
        f'<img{c} src="{e["im"]}" alt="" loading="lazy">' if e.get("im") else ""
    )
    lst = "".join(
        f'<li class="gr" data-g="{slug(g)}"><b>{g}</b></li>'
        + "".join(
            f'<li data-g="{slug(g)}"><a href="#{e["id"]}">{icon(e, "")}{esc(e["name"])}</a></li>'
            for e in E
            if e["group"] == g
        )
        for g in G
    )

    def entry(e):
        return f'<article id="{e["id"]}" data-g="{slug(e["group"])}">{icon(e, " class=ico") if not e.get("big") else ""}<p class="cat">{esc(e["group"]) if len(G) > 1 else kind}</p><h2>{esc(e["name"])}</h2><div class="doc">{body(e)}</div></article>'

    page(
        name,
        title,
        f'<div class="wide rd" id="main"><p class="up"><a href="{up[0]}">{up[1]}</a></p><h1 class="glow">{title}</h1><p class="lead">{about}</p>{flt}<div class="reader"><nav class="lst" aria-label="Entries"><label class="fi"><input type="search" placeholder="Filter by title or text" aria-label="Filter the entries"></label><ul>{lst}</ul></nav><main class="text">{"".join(entry(e) for g in G for e in E if e["group"] == g)}{below}</main></div></div>',
        tab,
        "bank",
    )
    for e in E:
        entries.append(
            [
                f"{name}#{e['id']}",
                e["name"],
                e.get("kind") or kind,
                snip(e["text"]),
                e["im"][11:-5] if e.get("im") else "",
            ]
        )


def metas(L):
    return (
        '<dl class="meta">'
        + "".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a, b in L if b)
        + "</dl>"
        if any(b for _, b in L)
        else ""
    )


for k, title, about, kind in KINDS:

    def body(e):
        if k == "passcodes":
            return f'<p class="code">{esc(e["name"])}</p>{paras(e["text"])}'
        return (
            (f'<p class="dim">{esc(e["lead"])}</p>' if e.get("lead") else "")
            + paras(e["text"])
            + metas([(a, esc(b)) for a, b in e.get("facts") or []])
        )

    reader(
        k + ".html",
        title,
        about,
        BANK[k],
        "databank.html",
        ("databank.html", "Data Bank"),
        kind,
        body,
        [m["area"] for m in MISS] if k in ("memorysticks", "passcodes") else None,
    )


def tile(u, t, d, c, im=""):
    return f'<li><a class="tile" href="{u}">{f'<img src="{im}" alt="" loading="lazy">' if im else ""}<strong>{t}</strong><em>{c}</em><span>{d}</span></a></li>'


page(
    "databank.html",
    "Data Bank",
    '<div class="wide" id="main"><h1 class="glow">Data Bank</h1><p class="lead">The texts that the game itself keeps, word for word.</p><ul class="tiles">'
    + "".join(tile(k + ".html", t, d, len(BANK[k])) for k, t, d, _ in KINDS)
    + tile(
        "people.html",
        "Characters",
        "On the page of each person, under “From the Data Bank”.",
        len(BANK["characters"]),
    )
    + tile(
        "enemies.html",
        "Naytiba",
        "On the page of each enemy, with ecology and combat notes.",
        len(BANK["naytiba"]),
    )
    + "</ul></div>",
    "databank.html",
)
for k, t, d, _ in KINDS:
    entries.append([k + ".html", t, "Data Bank", d, ""])


def bank_box(title, body):
    return f'<section class="bankbox"><h2 id="data-bank">From the Data Bank</h2>{f"<h3>{title}</h3>" if title else ""}{body}</section>'


# ---------- items, outfits, skills: the game's own texts
LOW = {re.sub(r"\W+", "", a.lower()): u for a, u in HOME.items()}
for k in ("documents", "memorysticks"):
    for e in BANK[k]:
        LOW.setdefault(re.sub(r"\W+", "", e["name"].lower()), f"{k}.html#{e['id']}")


def named(t):
    """Lists such as “200× Micro Motor / Miscellaneous”: name and category take turns; linked where there is a page."""
    out = []
    for l in t.split("\n"):
        m = re.match(r"(?:([\d,.]+)× )?(.*)", l)
        w = m[2]
        if (
            w
            in (
                "Miscellaneous",
                "Materials",
                "Important Items",
                "Sub Missions",
                "Main Missions",
                "Nano Suits",
                "Hair",
                "Documents",
                "Usable Items",
                "Ammo",
                "Mission Items",
                "Design Patterns",
                "Earrings",
                "Face Decorations",
                "Requests",
                "Memorysticks",
                "Adams Clothes",
                "Lilys Clothes",
                "Drone Appearance",
                "Bait",
            )
            or len(w) < 2
        ):
            continue
        u = LOW.get(re.sub(r"\W+", "", re.sub(r"^Design Pattern: ", "", w).lower()))
        x = f'<a href="{u}">{esc(w)}</a>' if u else esc(w)
        out.append(f"{m[1]} × {x}" if m[1] else x)
    return ", ".join(out)


PRICE = [
    ("Price", "Buy Price"),
    ("Sells for", "Sell Price"),
    ("Can be exchanged for", "Can Trade For"),
    ("Made from", "Crafting Recipe"),
    ("Reward of", "Quest Reward From"),
]
KIND1 = {
    "exospines": "Exospine",
    "gear": "Gear",
    "suits": "Nano Suit",
    "hair": "Hairstyle",
    "glasses": "Face decoration",
    "earrings": "Earrings",
    "adam": "Clothes",
    "lily": "Clothes",
    "drone": "Drone look",
}
PATT = ITEMS.get("patterns", {}).get("items", [])
FROM = {
    "NieR": "the NieR:Automata crossover",
    "NIKKE": "the NIKKE crossover",
    "Seasonal Content": "a seasonal event",
    "Deluxe Pack": "the Deluxe Edition",
    "Tachyon Pack": "the Tachyon Pack",
}


def iname(k, e):
    return (
        f"assets/img/items/{k}__{e['id']}.webp" if has(f"items/{k}__{e['id']}") else ""
    )


NTHINGS = {}
TREE = load(
    "skill_tree.json"
)  # {tree: {open: when it opens, nodes: {skill: [x, y, [needs]]}}}, made by _work/scripts/skill_tree.py from the game's own menu


def skills(k, L):
    at = {e["base"]: e["aid"] for e in ITEMS[k]["items"]}
    return ", ".join(f'<a href="#{at[n]}">{esc(n)}</a>' for n in L)


def trees(E):
    """The trees as in the game's menu: a ring with every skill at its place. The script shows the one that the chosen skill belongs to."""
    out = ""
    for k, t in TREE.items():
        X = {e["name"]: e for e in E if e["k"] == k}
        N = t["nodes"]
        title = ITEMS[k]["title"]
        box = k == "droneskills"
        for n in set(X) ^ set(N):
            problem(
                show(C + "/skill_tree.json"),
                f"“{n}” ({k}) is not in both skill_tree.json and items.json",
            )
        P = {n: (round(x * 300), round(y * 300)) for n, (x, y, _) in N.items()}
        lines = "".join(
            f'<path{" class=ng" if "NG+ Item" in X[n] else ""} d="M{P[q][0]} {P[q][1]}L{P[n][0]} {P[n][1]}"/>'
            for n in N
            for q in N[n][2]
        )
        shape = lambda e: (
            '<path d="M0-19 16.5-9.5V9.5L0 19-16.5 9.5V-9.5Z"/>'
            if e.get("Type") == "Passive" and not box
            else '<rect x="-18" y="-18" width="36" height="36" rx="4"/>'
            if box
            else '<circle r="18"/>'
        )
        dots = "".join(
            f'<a href="#{X[n]["id"]}" class="n{" ng" if "NG+ Item" in X[n] else ""}" transform="translate({x} {y})"><title>{esc(n)}{", " + X[n]["SP Cost"] + " SP" if X[n].get("SP Cost") else ""}</title>{shape(X[n])}'
            + (
                f'<image href="{X[n]["im"]}" x="-13" y="-13" width="26" height="26"/>'
                if X[n]["im"]
                else ""
            )
            + "</a>"
            for n, (x, y) in P.items()
        )
        ys = [y for _, y in P.values()]
        view = (
            f"-250 {min(ys) - 30} 500 {max(ys) - min(ys) + 60}"
            if box
            else "-316 -316 632 632"
        )
        out += (
            f'<figure class="tree" data-g="{slug(title)}"><h3>{"What the Drone can learn" if box else "The " + title + " tree"}</h3><p>{inline(t["open"], "skills.html", set())}</p><svg viewBox="{view}" role="group" aria-label="{title}: the skills and how they lead to each other">'
            + (
                ""
                if box
                else '<circle class="ring" r="312"/><circle class="in" r="86"/>'
            )
            + f'<g class="ln">{lines}</g>{dots}'
            + ("" if box else f'<text y="6">{title}</text>')
            + "</svg>"
            + (
                ""
                if box
                else "<figcaption>Round: skills that EVE performs. Six-sided: skills that work by themselves."
                + (
                    " Dashed: New Game Plus."
                    if any("NG+ Item" in e for e in X.values())
                    else ""
                )
                + "</figcaption>"
            )
            + "</figure>"
        )
    return out


for p, (title, about, K) in IPAGE.items():
    E = []
    for k in K:
        done = {}
        for e in ITEMS.get(k, {}).get("items", []):
            if e["base"] in done:
                done[e["base"]]["mk2"] = e
                continue
            x = done[e["base"]] = dict(
                e,
                sid=e["id"],
                id=e["aid"],
                name=e["base"],
                group=ITEMS[k]["title"],
                k=k,
                im=iname(k, e),
                kind=KIND1.get(k, "Item") if p != "skills.html" else "Skill",
                text=e.get("Information") or e["text"],
                use=e["text"],
                big=k == "suits" and has("suits/" + e["id"]),
            )
            E.append(x)
        if k == "materials" and PATT:
            E.append(
                dict(
                    PATT[0],
                    sid="",
                    id="design-pattern",
                    name="Design Pattern",
                    group=ITEMS[k]["title"],
                    k=k,
                    im=iname("patterns", PATT[0]),
                    kind="Item",
                    use=PATT[0]["text"]
                    + f" There is a separate one for each of {len(PATT)} suits.",
                    text=PATT[0]["Information"],
                )
            )

    def body(e):
        use = (
            e["use"]
            .replace("press {attack_strong} to perform", "a heavy attack performs")
            .replace(
                "Press {attack_strong} to attack successively.",
                "Heavy attacks follow it up.",
            )
        )
        k = e["k"]
        r = ""
        m = e.get("mk2", {})
        if k == "suits" and has("suits/" + e["sid"]):
            r += f'<a class="shot suit" href="assets/img/suits/{e["sid"]}.webp" data-cap="{att(e["name"])}"><img src="assets/img/suits/{e["sid"]}.webp" alt="EVE wearing {att(e["name"])}" loading="lazy" width="960" height="540"></a>'
        if not re.match(
            r"Changes the appearance of|An accessory that can|A hairstyle\.", use
        ):
            r += "".join(f'<p class="use">{esc(x)}</p>' for x in use.split("\n"))
        if e["text"] != e["use"]:
            r += f"<blockquote>{paras(e['text'])}</blockquote>"
        ef = [x for x in ("Effect 1", "Effect 2", "Effect 3") if x in e or x in m]
        g = k == "gear"
        if ef:
            r += (
                '<div class="tw"><table><thead><tr>'
                + ("<th>Grade</th>" if g else "")
                + "<th>"
                + ("Effect" if g else "Effects")
                + "</th>"
                + ("<th>Mk2</th>" if m else "")
                + "</tr></thead><tbody>"
                + "".join(
                    "<tr>"
                    + (f"<td>{'★' * int(x[-1])}</td>" if g else "")
                    + f"<td>{esc(e.get(x, '—'))}</td>"
                    + (f"<td>{esc(m.get(x, '—'))}</td>" if m else "")
                    + "</tr>"
                    for x in ef
                )
                + "</tbody></table></div>"
            )
        L = [(a, named(e[b])) for a, b in PRICE if e.get(b)]
        if p == "skills.html":
            L = [
                ("Kind", esc(e.get("Type", ""))),
                ("Needs", skills(k, TREE[k]["nodes"][e["base"]][2])),
                (
                    "Leads to",
                    skills(
                        k, [n for n, v in TREE[k]["nodes"].items() if e["base"] in v[2]]
                    ),
                ),
                (
                    "Cost",
                    (esc(e["SP Cost"]) + " SP")
                    if e.get("SP Cost")
                    else named(e.get("Drone Upgrade Cost", "")),
                ),
            ]
        if e.get("DLC Item"):
            L.append(("Comes from", FROM.get(e["DLC Item"], e["DLC Item"])))
        if "NG+ Item" in e:
            L.append(
                (
                    "Opens in" if p == "skills.html" else "Found in",
                    "New Game Plus" if p == "skills.html" else "New Game +",
                )
            )
        if e.get("Note"):
            r += f'<p class="dim">{esc(e["Note"])}</p>'
        return r + metas(L)

    if E:
        reader(
            p,
            title,
            about,
            E,
            "things.html",
            ("things.html", "Items"),
            "Item",
            body,
            below=trees(E) if p == "skills.html" else "",
        )
        NTHINGS[p] = E
TH = {"items.html": "items/usable__wb-pump", "modules.html": ""}
if NTHINGS:
    face4 = lambda E: "".join(
        f'<img src="{e["im"]}" alt="" loading="lazy">'
        for e in E[:: max(1, len(E) // 4)][:4]
        if e.get("im")
    )
    ART = [
        (s, WORLD[s])
        for s in (
            "equipment",
            "growing-stronger",
            "supply-camps",
            "supply-boxes",
            "suits-hair-and-looks",
            "corporations",
        )
        if s in WORLD
    ]
    page(
        "things.html",
        "Items",
        '<div class="wide" id="main"><h1 class="glow">Items</h1><p class="lead">What EVE carries, wears, learns and builds into herself. Every object in the game has a few lines of its own; they are all here.</p><ul class="tiles four">'
        + "".join(
            f'<li><a class="tile" href="{p}"><div class="icons">{face4(E)}</div><strong>{IPAGE[p][0]}</strong><em>{len(E)}</em><span>{IPAGE[p][1]}</span></a></li>'
            for p, E in NTHINGS.items()
        )
        + "</ul>"
        + (
            '<h2 class="o">How it works</h2><ul class="tiles">'
            + "".join(
                tile(f"world-{s}.html", esc(d["title"]), esc(d["lead"]), "")
                for s, d in ART
            )
            + "</ul>"
            if ART
            else ""
        )
        + "</div>",
        "things.html",
    )
    entries.append(
        [
            "things.html",
            "Items",
            "Items",
            "What EVE carries, wears, learns and builds into herself.",
            "",
        ]
    )

# ---------- people
for s, d in PEOPLE.items():
    name = s + ".html"
    toc = []
    body = md(d["body"], name, toc, near=[])
    own = (
        [
            c
            for c in BANK["characters"]
            if c["name"] in CHAR.get(s, [d["title"], d["title"].split(" ")[0]])
        ]
        if s != "drone"
        else []
    )
    if s == "mother-sphere":
        own = [c for c in BANK["characters"] if c["name"] == "Mother Sphere"]
    P = pics("person:" + s)
    extra = ""
    if P:
        toc.append((2, "pictures", "Pictures"))
        extra += f'<h2 id="pictures">Pictures</h2>{strip(P)}'
    if own:
        toc.append((2, "data-bank", "From the Data Bank"))
        extra += bank_box(
            "",
            "".join(
                (f"<h3>{c['name']}</h3>" if len(own) > 1 else "") + paras(c["text"])
                for c in own
            ),
        )
    if SEEN.get("person:" + s):
        toc.append((2, "scenes", "Scenes"))
        extra += scene_list(SEEN["person:" + s], "Scenes")
    f = FIG.get(s, s)
    fig = (
        f'<img class="fig" src="assets/img/people/{f}.webp" alt="{att(d["title"])}">'
        if has("people/" + f)
        else (wide(f"assets/img/scenes/{P[0]['id']}.webp") if P else "")
    )
    top = head(
        esc(d["tag"]),
        esc(d["title"]),
        esc(d["lead"]),
        [(esc(a), inline(b, name, set())) for a, b in d["facts"]],
        "",
        fig,
        "who" if has("people/" + f) else "",
    )
    page(
        name,
        d["title"],
        f'{top}<div class="art two-col">{toc_html(toc)}<main id="main" class="text">{body}{extra}</main></div>',
        "people.html",
        "dark",
    )
    entries.append(
        [
            name,
            d["title"],
            "Person",
            snip(d["lead"]),
            f"people/{f}-face"
            if has(f"people/{f}-face")
            else (f"scenes/{P[0]['id']}-s" if P else ""),
        ]
    )
    if s == "residents":
        for l, a, t in toc:
            if l == 3:
                entries.append([f"{name}#{a}", t, "Person", under(d["body"], t), ""])


def face(s):
    d = PEOPLE[s]
    f = FIG.get(s, s)
    P = pics("person:" + s)
    im = (
        f"assets/img/people/{f}.webp"
        if has("people/" + f)
        else (f"assets/img/scenes/{P[0]['id']}-s.webp" if P else "")
    )
    return f'<li><a href="{s}.html"{"" if has("people/" + f) else " class=sq"}>{f'<img src="{im}" alt="" loading="lazy">' if im else "<i></i>"}<span>{esc(d["title"])}</span></a></li>'


major = [s for s in MAJOR if s in PEOPLE]
minor = [s for s in PEOPLE if s not in MAJOR and s != "residents"]
page(
    "people.html",
    "People",
    f'<div class="wide" id="main"><h1 class="glow">People</h1><ul class="faces">{"".join(map(face, major))}</ul><h2 class="o">More people of Earth and the Colony</h2><ul class="faces small">{"".join(map(face, minor))}</ul>'
    + (
        '<p class="lead"><a class="more" href="residents.html">Everybody else who can be met: the residents</a></p>'
        if "residents" in PEOPLE
        else ""
    )
    + "</div>",
    "people.html",
    "dark",
)

# ---------- enemies
RANK = ["Minion", "Warrior", "Elite", "Alpha", "Elder", "Miscellaneous"]
RT = {
    "Minion": "Minions",
    "Warrior": "Warriors",
    "Elite": "Elites",
    "Alpha": "Alphas",
    "Elder": "The Elder",
    "Miscellaneous": "Other",
}


def beast(i):
    return f"assets/img/enemies/{i}.webp" if has("enemies/" + i) else ""


AREA_SLUG = {a: slug(a) for a in A.AREAS}


def area_links(L):
    return ", ".join(
        f'<a href="place-{slug(a)}.html">{a}</a>' if slug(a) in PLACES else a for a in L
    )


order = [e for r in RANK for e in BANK["naytiba"] if e["group"] == r]
for z, e in enumerate(order):
    i = e["id"]
    name = f"enemy-{i}.html"
    t = ENEMY.get(i, {})
    toc = []
    B = ""
    for k, h in (
        ("look", "Appearance"),
        ("fight", "Behaviour and fighting"),
        ("where", "Where it is met"),
    ):
        if t.get(k):
            toc.append((2, slug(h), h))
            B += f'<h2 id="{slug(h)}">{h}</h2>{md(t[k], name, near=[])}'
    if t.get("notes"):
        toc.append((2, "notes", "Notes"))
        B += (
            '<h2 id="notes">Notes</h2><ul>'
            + "".join(f"<li>{inline(x, name, set(), [])}</li>" for x in t["notes"])
            + "</ul>"
        )
    P = pics("enemy:" + i)
    own = (
        f'<a class="shot sq" href="{beast(i)}" data-cap="{att(e["name"])} in the Data Bank"><img src="assets/img/enemies/{i}-s.webp" alt="{att(e["name"])} in the Data Bank" loading="lazy" width="560" height="560"></a>'
        if beast(i)
        else ""
    )
    if P or own:
        toc.append((2, "pictures", "Pictures"))
        B += f'<h2 id="pictures">Pictures</h2><div class="shots">{own}{"".join(map(shot, P))}</div>'
    toc.append((2, "data-bank", "From the Data Bank"))
    B += bank_box(
        "Ecology",
        paras(e["eco"])
        + (
            "<h3>Combat</h3>" + "".join(paras(x) for x in e["combat"])
            if e.get("combat")
            else ""
        ),
    )
    S = SEEN.get("enemy:" + i)
    if S:
        toc.append((2, "scenes", "Scenes"))
        B += scene_list(S, "Scenes")
    p, q = order[z - 1], order[(z + 1) % len(order)]
    B += f'<nav class="pn" aria-label="Enemies"><a href="enemy-{p["id"]}.html"><small>{p["group"]}</small>{esc(p["name"])}</a><a class="r" href="enemy-{q["id"]}.html"><small>{q["group"]}</small>{esc(q["name"])}</a></nav>'
    fig = (
        f'<i class="pic beast" style="background-image:url({beast(i)})"></i>'
        if beast(i)
        else (wide(f"assets/img/scenes/{P[0]['id']}.webp") if P else "")
    )
    also = {
        "adam": "adam",
        "orcal": "orcal",
        "raven": "raven",
        "tachy": "tachy",
        "unidentified-naytiba": "raven",
        "elder-naytiba": "adam",
    }.get(i)
    facts = [
        ("Rank", e["group"]),
        ("Met in", area_links(t.get("areas", []))),
        (
            "Person",
            f'<a href="{also}.html">{PEOPLE[also]["title"]}</a>'
            if also in PEOPLE
            else "",
        ),
    ]
    page(
        name,
        e["name"],
        head(
            "Naytiba" if e["group"] != "Miscellaneous" else "Machine",
            esc(e["name"]),
            esc(t.get("short") or snip(e["eco"])),
            facts,
            "",
            fig,
            "low mob",
        )
        + f'<div class="art two-col">{toc_html(toc)}<main id="main" class="text">{B}</main></div>',
        "enemies.html",
    )
    entries.append(
        [
            name,
            e["name"],
            "Enemy"
            if e["name"] not in ("Adam", "Orcal", "Raven", "Tachy")
            else "Enemy form",
            snip(t.get("short") or e["eco"]),
            ("enemies/" + i + "-s") if beast(i) else "",
        ]
    )
cards = ""
for r in RANK:
    cards += (
        f'<section data-r="{r}"><h2 class="o" id="{r.lower()}">{RT[r]}</h2><ul class="mobs">'
        + "".join(
            f'<li data-p="{" ".join(slug(a) for a in ENEMY.get(e["id"], {}).get("areas", []))}"><a href="enemy-{e["id"]}.html">{f'<img src="assets/img/enemies/{e["id"]}-s.webp" alt="" loading="lazy" width="320" height="320">' if beast(e["id"]) else "<i></i>"}<strong>{esc(e["name"])}</strong><small>{esc(ENEMY.get(e["id"], {}).get("short", ""))}</small></a></li>'
            for e in order
            if e["group"] == r
        )
        + "</ul></section>"
    )
used = [a for a in A.AREAS if any(a in t.get("areas", []) for t in ENEMY.values())]
flt = (
    '<div class="flt mobf" role="group" aria-label="Show by place"><button aria-pressed="true" data-p="">All places</button>'
    + "".join(
        f'<button aria-pressed="false" data-p="{slug(a)}">{a}</button>' for a in used
    )
    + "</div>"
    if used
    else ""
)
rules = (
    '<p class="lead"><a class="more" href="world-fighting-naytibas.html">What holds for all of them: how Naytibas move, hunt and die</a></p>'
    if "fighting-naytibas" in WORLD
    else ""
)
page(
    "enemies.html",
    "Enemies",
    f'<div class="wide" id="main"><h1 class="glow">Enemies</h1><p class="lead">The {len(order)} Naytibas and machines of the game’s own Data Bank, by rank.</p>{flt}{cards}{rules}</div>',
    "enemies.html",
)

# ---------- side stories
QK = {
    "Side mission": "Side missions",
    "Request": "Requests",
    "Optional boss": "Optional bosses",
    "Encounter": "Encounters",
}
if QUESTS:
    LOGS = {q["id"]: q for q in QLOG}
    E = [
        dict(
            q,
            id=i,
            name=q["title"],
            group=QK[q["kind"]],
            text=q["short"],
            im=(
                f"assets/img/scenes/{pics('quest:' + i)[0]['id']}-s.webp"
                if pics("quest:" + i)
                else ""
            ),
            kind=q["kind"],
            big=True,
        )
        for K in QK
        for i, q in QUESTS.items()
        if q["kind"] == K
    ]

    def body(q):
        n = "quests.html"
        one = lambda k: inline(q.get(k, ""), n, set())
        r = strip(pics("quest:" + q["id"])) + metas(
            [
                ("From", one("giver")),
                ("Begins", one("start")),
                ("Where", one("place")),
                ("Region", area_links(q.get("areas", []))),
                ("Present", ", ".join(map(person, q.get("who", [])))),
                ("Enemies", ", ".join(map(enemy_link, q.get("enemies", [])))),
                ("Reward", one("reward")),
            ]
        )
        B = BOARD.get(q["id"])
        ps = lambda L: "".join(f"<p>{esc(t)}</p>" for t in L)
        if B:
            r += f'<section class="board"><h4>{esc(q["title"])}</h4>{ps(B["notice"])}</section>'
        r += md(q["story"], n, near=[q["id"]] if q["id"] in QLINES else [])
        if B and B["report"]:
            r += (
                f'<section class="board rep"><h4>Report</h4>{ps(B["report"])}</section>'
            )
        if B and B["log"]:
            r += f'<section class="evelog"><h4>EVE\'s mission log</h4>{ps(B["log"])}</section>'
        if q["notes"]:
            r += (
                '<ul class="notes">'
                + "".join(
                    f"<li>{inline(x, n, set(), [q['id']] if q['id'] in QLINES else [])}</li>"
                    for x in q["notes"]
                )
                + "</ul>"
            )
        if q["id"] in QLINES:
            r += f'<div class="acts"><button class="tb" data-t="{q["id"]}">Dialogue <small>{len(QLINES[q["id"]])} lines</small></button></div>'
        L = LOGS.get(q["id"], {}).get("log", []) or XLOG.get(q["id"], [])
        if L and not B:
            r += (
                '<details class="acc log"><summary>The mission log of the game</summary><div>'
                + "".join(
                    f'<p class="obj">{esc(t)}</p>'
                    if a == "o"
                    else ""
                    if a == "s"
                    else f"<p>{esc(t)}</p>"
                    for a, t in L
                )
                + "</div></details>"
            )
        return r

    for e in E:
        e.pop("im") if not e["im"] else None
    DATA["t-quests"] = (
        "window.TALK=window.TALK||{};Object.assign(TALK,"
        + json.dumps(
            {i: [QUESTS[i]["title"], i, L] for i, L in QLINES.items() if i in QUESTS},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        + ");\n"
    )
    reader(
        "quests.html",
        "Side stories",
        "What happens off the main road: the errands and griefs of the people of Xion, the notes on the bulletin board, and what waits in the corners of the map.",
        E,
        "quests.html",
        ("missions.html", "The main story"),
        "Side story",
        body,
    )

# ---------- places
PORDER = [
    "colony",
    "star-descent",
    "eidos-7",
    "xion",
    "wasteland",
    "altess-levoire",
    "matrix-11",
    "great-desert",
    "abyss-levoire",
    "eidos-9",
    "spire-4",
    "nest",
]
PSTILL = {
    "star-descent": 1,
    "eidos-7": 2,
    "xion": 3,
    "wasteland": 13,
    "altess-levoire": 4,
    "matrix-11": 6,
    "great-desert": 8,
    "eidos-9": 10,
    "spire-4": 11,
    "nest": 14,
}


def pstill(s, small=""):
    return (
        lead_pic("head:" + s)
        or lead_pic("place:" + s)
        or (f"assets/img/missions/{PSTILL[s]:02d}{small}.webp" if s in PSTILL else "")
    )


for s in [x for x in PORDER if x in PLACES] + [x for x in PLACES if x not in PORDER]:
    d = PLACES[s]
    name = f"place-{s}.html"
    toc = []
    body = md(d["body"], name, toc, near=[])
    extra = ""
    P = pics("place:" + s)
    if P:
        toc.append((2, "pictures", "Pictures"))
        extra += f'<h2 id="pictures">Pictures</h2>{strip(P)}'
    here = [
        e
        for e in order
        if any(slug(a) == s for a in ENEMY.get(e["id"], {}).get("areas", []))
    ]
    if here:
        toc.append((2, "enemies-here", "Enemies here"))
        extra += (
            '<h2 id="enemies-here">Enemies here</h2><ul class="mobs mini-m">'
            + "".join(
                f'<li><a href="enemy-{e["id"]}.html">{f'<img src="assets/img/enemies/{e["id"]}-s.webp" alt="" loading="lazy" width="320" height="320">' if beast(e["id"]) else "<i></i>"}<strong>{esc(e["name"])}</strong></a></li>'
                for e in here
            )
            + "</ul>"
        )
    for k, t, _, kind in KINDS[:3]:
        L = [e for e in BANK[k] if slug(e["group"]) == s]
        if k != "documents" and L:
            toc.append((2, k + "-here", f"{t} found here"))
            extra += (
                f'<h2 id="{k}-here">{t} found here</h2><ul class="pills">'
                + "".join(
                    f'<li><a href="{k}.html#{e["id"]}">{esc(e["name"])}</a></li>'
                    for e in L
                )
                + "</ul>"
            )
    ms = [m for m in MISS if slug(m["area"]) == s or s in m.get("places", [])]
    facts = [(esc(a), inline(b, name, set())) for a, b in d["facts"]] + (
        [
            (
                "Missions",
                ", ".join(
                    f'<a href="mission-{m["n"]:02d}.html">{esc(m["t"])}</a>' for m in ms
                ),
            )
        ]
        if ms
        else []
    )
    page(
        name,
        d["title"],
        head(esc(d["tag"]), esc(d["title"]), esc(d["lead"]), facts, "", wide(pstill(s)))
        + f'<div class="art two-col">{toc_html(toc)}<main id="main" class="text">{body}{extra}</main></div>',
        "places.html",
    )
    entries.append(
        [
            name,
            d["title"],
            "Place",
            snip(d["lead"]),
            re.sub(r"^assets/img/|\.webp$", "", pstill(s)),
        ]
    )
    for l, a, t in toc:
        if l == 3:
            entries.append(
                [f"{name}#{a}", t, "Place in " + d["title"], under(d["body"], t), ""]
            )
page(
    "places.html",
    "Places",
    '<div class="wide" id="main"><h1 class="glow">Places</h1><p class="lead">From the Colony in orbit down to the Nest, in the order in which EVE comes to them.</p><ul class="cards">'
    + "".join(
        f'<li><a class="card" href="place-{s}.html"><i style="background-image:url({pstill(s)})"></i><strong>{esc(PLACES[s]["title"])}</strong><small>{esc(PLACES[s]["tag"])}</small></a></li>'
        for s in PORDER
        if s in PLACES
    )
    + "</ul></div>",
    "places.html",
)

# ---------- world and music
WORDER = [
    "history",
    "colony-teaching-and-truth",
    "three-endings",
    "factions",
    "corporations",
    "airborne-squads",
    "andro-eidos",
    "naytibas",
    "fighting-naytibas",
    "sentinels",
    "xion-fills-up",
    "daily-life",
    "seasons-in-xion",
    "beyond-the-game",
    "books-and-records",
    "equipment",
    "growing-stronger",
    "getting-around",
    "supply-camps",
    "supply-boxes",
    "suits-hair-and-looks",
]
wl = [x for x in WORDER if x in WORLD] + [
    x for x in WORLD if x not in WORDER and x != "music"
]
for z, s in enumerate(wl + ["music"] * ("music" in WORLD)):
    d = WORLD[s]
    name = f"world-{s}.html" if s != "music" else "music.html"
    toc = []
    body = md(d["body"], name, toc, near=[])
    P = pics("world:" + s)
    if P:
        toc.append((2, "pictures", "Pictures"))
        body += f'<h2 id="pictures">Pictures</h2>{strip(P)}'
    q = wl[(z + 1) % len(wl)] if wl else s
    nav = (
        f'<nav class="pn" aria-label="World"><a href="world.html"><small>All articles</small>World</a><a class="r" href="world-{q}.html"><small>Next</small>{esc(WORLD[q]["title"])}</a></nav>'
        if s != "music"
        else ""
    )
    page(
        name,
        d["title"],
        head(
            esc(d["tag"]),
            esc(d["title"]),
            esc(d["lead"]),
            [(esc(a), inline(b, name, set())) for a, b in d["facts"]],
            "",
            wide(lead_pic("world:" + s)),
            "" if s != "music" else "low",
        )
        + f'<div class="art two-col">{toc_html(toc)}<main id="main" class="text">{body}{nav}</main></div>',
        "world.html" if s != "music" else "music.html",
    )
    entries.append(
        [name, d["title"], "World" if s != "music" else "Music", snip(d["lead"]), ""]
    )
    for l, a, t in toc:
        if l == 3 or (l == 2 and s != "glossary" and a != "pictures"):
            entries.append([f"{name}#{a}", t, d["title"], under(d["body"], t), ""])
page(
    "world.html",
    "World",
    '<div class="wide" id="main"><h1 class="glow">World</h1><p class="lead">What happened to the Earth, who fought for it, and how its people and machines work.</p><ul class="tiles">'
    + "".join(
        tile(
            f"world-{s}.html",
            esc(WORLD[s]["title"]),
            esc(WORLD[s]["lead"]),
            "",
            lead_pic("world:" + s)
            and lead_pic("world:" + s).replace(".webp", "-s.webp"),
        )
        for s in wl
    )
    + "</ul></div>",
    "world.html",
)

# ---------- gallery, about
groups = [
    (
        m["t"],
        f"mission-{m['n']:02d}.html",
        [
            p
            for p in PICS
            if any(
                t.startswith("scene:") and SCENE.get(t[6:], (0,))[0] == m["n"]
                for t in p["to"]
            )
        ],
    )
    for m in MISS
]
rest = [p for p in PICS if not any(p in g for _, _, g in groups)]
G = "".join(
    f'<section><h2 class="o" id="g-{slug(t)}"><a href="{u}">{esc(t)}</a></h2><div class="shots">{"".join(map(shot, L))}</div></section>'
    for t, u, L in groups
    if L
) + (
    f'<section><h2 class="o" id="g-more">More places and encounters</h2>{strip(rest)}</section>'
    if rest
    else ""
)
page(
    "gallery.html",
    "Gallery",
    f'<div class="wide" id="main"><h1 class="glow">Gallery</h1><p class="lead">{len(PICS)} pictures in the order of the story. Click one to see it large; the arrow keys go on to the next.</p>{G}</div>',
    "gallery.html",
    "dark",
)
toc = []
body = md(open(C + "/about.md").read(), "about.html", toc)
page(
    "about.html",
    "About",
    f'<div class="art two-col">{toc_html(toc)}<main id="main" class="text"><h1 class="glow">About</h1>{body}</main></div>',
)

# ---------- all the dialogue on one page, and the same as dialogue.md beside the lore files
TALKS = []  # (address, title, [(address, title, link, lines, where)])
for m in MISS:
    n, L, had = m["n"], [], set()
    for i, title, _ in SC[n]:
        if (k := key(i)) and k not in had:
            had.add(k)
            L.append(
                (
                    "d-" + anchor(i),
                    f"{i} {title}" if i != title else title,
                    url(i),
                    LINES[k],
                    "",
                )
            )
    TALKS.append((f"d-mission-{n}", f"Mission {n}: {m['t']}", L))
for K, g in QK.items():
    TALKS.append(
        (
            "d-" + slug(g),
            g,
            [
                ("d-" + i, q["title"], "quests.html#" + i, QLINES[i], "")
                for i, q in QUESTS.items()
                if q["kind"] == K and i in QLINES
            ],
        )
    )
TALKS.append(
    (
        "d-outside",
        "Outside missions and side stories",
        [(i, d["title"], "", d["lines"], d["place"]) for i, d in FREE.items()],
    )
)
TALKS = [g for g in TALKS if g[2]]
UNSURE = {
    "Ending A": "The lines of this ending come from captions without names and from the fan wiki. A speaker may be wrong here and there.",
    "Ending B": "The lines of this ending come from captions without names and from the fan wiki. A speaker may be wrong here and there.",
}
SPOKEN = Counter(l[1] for _, _, L in TALKS for s in L for l in s[3])


def spoken(L):
    H, who = "", None
    for j, (t, w, s) in enumerate(L):
        if j and t and L[j - 1][0] and t - L[j - 1][0] > 40:
            H += "<hr>"
            who = None
        H += f'<p data-w="{att(w)}"{" class=r" if w == who else ""}><b>{esc(w)}</b><span>{esc(s)}</span></p>'
        who = w
    return H


B = MD = ""
for a, title, L in TALKS:
    B += f'<section><h2 id="{a}">{esc(title)}</h2>'
    MD += f"\n## {title}\n"
    for i, t, u, S, where in L:
        note = next((x for k, x in UNSURE.items() if t.startswith(k)), "")
        where = f"Where and when: {where}" if where else ""
        go = (
            f'<a href="{u}">Go to the {"scene" if u.startswith("mission") else "side story"}</a>'
            if u
            else ""
        )
        about = " ".join(x for x in (go, inline(where, "dialogue.html", set()), note) if x)
        B += f'<details class="dl" id="{i}"><summary>{esc(t)} <small>{len(S)} line{"s" * (len(S) != 1)}</small></summary><div>{f"<p class=go>{about}</p>" if about else ""}<div class="ln">{spoken(S)}</div></div></details>'
        MD += f"\n### {t}\n" + "".join(f"*{re.sub(r'[*]', '', x)}*\n" for x in (where, note) if x) + "\n"
        MD += "".join(f"- **{w}:** {s}\n" for _, w, s in S)
    B += "</section>"
total = sum(SPOKEN.values())
MD = (
    f"# All the dialogue\n\n{total} lines, by mission and scene, then by side story, then the talks that belong to neither. A speaker marked “?” is not known. "
    "This file is written by `site/build.py`; do not change it by hand.\n" + MD
)
page(
    "dialogue.html",
    "Dialogue",
    f'<div class="art two-col">{toc_html([(2, a, t) for a, t, _ in TALKS], title="Contents")}<main id="main" class="text say-all"><h1 class="glow">Dialogue</h1><p class="lead">Every spoken line, {total:,} of them, in the order of the story. Open a scene to read it, or look for a word or a speaker.</p>'
    f'<form class="find-line" role="search"><input type="search" name="q" aria-label="Find a word or a sentence in the dialogue" placeholder="Find a word or a sentence" autocomplete="off"><select name="who" aria-label="Speaker"><option value="">Every speaker</option>{"".join(f"<option value={chr(34)}{att(w)}{chr(34)}>{esc(w) if w != "?" else "Not known"} ({c})</option>" for w, c in SPOKEN.most_common())}</select><button type="button" data-every aria-pressed="false">Open everything</button></form><p class="told" role="status"></p>{B}</main></div>',
    "missions.html",
)
entries.append(
    [
        "dialogue.html",
        "Dialogue",
        "All spoken lines",
        "Every spoken line of the story, the side stories and the talks between them, by mission and scene.",
        "",
    ]
)
DATA["t-free"] = (
    "window.TALK=window.TALK||{};Object.assign(TALK,"
    + json.dumps(
        {i: [d["title"], i, d["lines"]] for i, d in FREE.items()},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    + ");\n"
)

# ---------- front page: the title looks like an area name in the game; its barcode has one group of bars for every mission
front = barcode(
    [(str(m["n"]), m["t"], sum(b[2] for b in bars[m["n"]])) for m in MISS],
    link=lambda s: f"mission-{int(s[0]):02d}.html",
    label="The 15 missions",
    cap=f"<i>{len(MISS)} MISSIONS</i><i>{sum(map(len, SC.values()))} SCENES</i>",
)
mob = [e for e in order if beast(e["id"])]
pick = [mob[int(k * len(mob) / 16)] for k in range(16)] if len(mob) > 16 else order[:16]
home_mobs = (
    '<ul class="mobs mini-m">'
    + "".join(
        f'<li><a href="enemy-{e["id"]}.html">{f'<img src="assets/img/enemies/{e["id"]}-s.webp" alt="" loading="lazy" width="320" height="320">' if beast(e["id"]) else "<i></i>"}<strong>{esc(e["name"])}</strong></a></li>'
        for e in pick
    )
    + "</ul>"
)
pic1 = lambda i: f"assets/img/scenes/{i}-s.webp" if has(f"scenes/{i}-s") else ""
more = "".join(
    tile(u, t, d, c, im)
    for u, t, d, c, im in (
        (
            "quests.html",
            "Side stories",
            "The people of Xion and what they ask of EVE, the notes on the bulletin board, and the bosses in the corners of the map.",
            len(QUESTS),
            pic1("i05268"),
        ),
        (
            "dialogue.html",
            "Dialogue",
            "Every spoken line on one page, by mission and scene, with a search for words and speakers.",
            f"{total:,}",
            pic1("i03702"),
        ),
        (
            "things.html",
            "Items",
            "Exospines, gear, suits, skills and everything else that can be found, in the words of the game.",
            sum(map(len, NTHINGS.values())),
            pic1("i05616"),
        ),
        (
            "music.html",
            "Music",
            "Who sings, who wrote it, and what is heard where.",
            "",
            pic1("i00894"),
        ),
        (
            "gallery.html",
            "Gallery",
            "The whole story in pictures.",
            len(PICS),
            pic1("i24384"),
        ),
    )
)
page(
    "index.html",
    "Home",
    f"""<div class="hero"><i class="pic"></i><main id="main"><div class="area"><h1>The whole story</h1><span class="ko" lang="ko">모든 이야기</span>{front}</div><p>Stellar Blade, scene by scene: what happens, who is there, every spoken line, what the places are like, and what attacks you there.</p><button class="big" data-find><span>Search a person, a scene, an enemy, an item</span><kbd>/</kbd></button></main></div>
<div class="wide home"><section><h2 class="o"><a href="missions.html">The story</a></h2><ol class="mini">{rows}</ol></section>
<section><h2 class="o"><a href="people.html">People</a></h2><ul class="faces">{"".join(map(face, major))}</ul></section>
<section><h2 class="o"><a href="enemies.html">Enemies</a></h2>{home_mobs}</section>
<section><h2 class="o">Off the main road</h2><ul class="tiles">{more}</ul></section>
<section class="cols"><div><h2 class="o"><a href="places.html">Places</a></h2><ul>{"".join(f'<li><a href="place-{s}.html">{esc(PLACES[s]["title"])}</a></li>' for s in PORDER if s in PLACES)}</ul></div><div><h2 class="o"><a href="world.html">World</a></h2><ul>{"".join(f'<li><a href="world-{s}.html">{esc(WORLD[s]["title"])}</a></li>' for s in wl)}</ul></div><div><h2 class="o"><a href="databank.html">Data Bank</a></h2><ul>{"".join(f'<li><a href="{k}.html">{t} <small>{len(BANK[k])}</small></a></li>' for k, t, _, _ in KINDS)}</ul></div></section></div>""",
    "",
    "front",
    '<script src="assets/js/title.js"></script>',
)

# ---------- check that every local link and picture leads somewhere, then write
WHERE = {i: n for n, L in SC.items() for i in [key(s[0]) for s in L] if i} | {
    i: "quests" for i in QLINES
} | {i: "free" for i in FREE}
DATA["search"] = (
    "window.INDEX="
    + json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
    + ";window.WHERE="
    + json.dumps(WHERE, separators=(",", ":"))
    + ";\n"
)
ids = {n: set(re.findall(r'\bid="?([^"\s>]+)', h)) for n, h in WRITTEN.items()}
for n, h in WRITTEN.items():
    for i, k in Counter(re.findall(r'\bid="([^"]+)"', h)).items():
        if k > 1:
            problem(n, f"two headings or entries have the same address #{i}")
    for u in set(
        re.findall(r'(?:href|src)="?([^" >]+)', h)
        + re.findall(r"url\((assets[^)]+)\)", h)
    ):
        p, _, f = u.partition("#")
        p = p or n
        if u.startswith("http") or p == "assets/data/search.js":
            continue
        if not (
            (p in WRITTEN and (not f or f in ids[p]))
            if p.endswith(".html")
            else os.path.exists(f"{SITE}/{p}")
        ):
            problem(n, f"link or picture that leads nowhere: {u}")
for e in entries:
    p, _, f = e[0].partition("#")
    if p not in WRITTEN or (f and f not in ids[p]):
        problem("search", f"entry that leads nowhere: {e[0]}")
stop()
try:
    ready = subprocess.run(
        ["npx", "--no-install", "prettier", "--version"], capture_output=True, text=True
    )
except FileNotFoundError:
    ready = None
if not ready or ready.returncode:
    sys.exit(
        "Prettier is needed to format the pages; install it with: npm install -g prettier"
    )
for n, h in WRITTEN.items():
    open(f"{SITE}/{n}", "w").write(h)
for n, t in DATA.items():
    open(f"{SITE}/assets/data/{n}.js", "w").write(t)
open(f"{ROOT}/dialogue.md", "w").write(MD)
fmt = subprocess.run(
    ["npx", "--no-install", "prettier", "--write", *[f"{SITE}/{n}" for n in WRITTEN]],
    capture_output=True,
    text=True,
)
if fmt.returncode:
    sys.stderr.write(fmt.stderr or fmt.stdout)
    sys.exit("Prettier could not format the pages; they were written unformatted")
for f in sorted(set(map(os.path.basename, glob.glob(SITE + "/*.html"))) - set(WRITTEN)):
    print(
        f"note: {f} is left over from an earlier build; no content leads to it any more"
    )
print(
    f"{len(WRITTEN)} pages, {len(entries)} search entries, {len(PICS)} pictures, {COUNT['found']} of {COUNT['quotes']} quotes tied to a transcript line, no mistakes"
)
