# The knowledge base as a database

Everything that the lore files and the site know about *Stellar Blade*, cut into about 3,600 short passages, so that a program can find the right ones and hand them to a language model (RAG). Full spoilers.

| File | What it is |
|---|---|
| `chunks.jsonl` | One passage per line. Feed this to any embedding tool |
| `stellarblade.db` | The same in SQLite, with a full-text index. Nothing has to be installed |
| `search.py` | Searches the database, from the command line or from Python |
| `build.py` | Writes both files again. Do not change them by hand |
| `questions.tsv`, `test.py` | Questions with known answers, and how many of them the search finds |

    python3 rag/search.py what was the Great Desert before the wars
    python3 rag/search.py "Hyper Cell" --kind scene,dialogue --missions 1-6
    python3 rag/search.py -h

Python 3.10 or newer is enough. After a change in the texts, run `build.py` of the site first and then `python3 rag/build.py`; it takes a few seconds. It stops without writing if a sentence of a prose file is in no passage, a link leads nowhere, or two passages have the same name.

## A passage

A passage has at most about 2,000 characters (some 500 tokens), so that small embedding models can read it whole. Cuts are made only between paragraphs, list entries, table rows or, in very long paragraphs, sentences. A table that goes on repeats its head.

| Field | Meaning |
|---|---|
| `text` | **Embed this.** The first line, in [ ], says what the passage is about, so that it can be understood alone |
| `id` | Name of the passage, such as `story/3/3-4.2`. Stays the same until the text is cut differently |
| `kind` | `scene` (the story in full), `summary`, `dialogue`, `side story`, `quest text`, `person`, `place`, `enemy`, `world`, `voices`, `music`, `guide`, `data bank`, `memorystick`, `document`, `passcode`, `fish`, `can`, `item`, `skill`, `pictures` |
| `wording` | `game`: the game's own words. `ours`: written for this project. The talks outside the missions count as `game`, but hold short notes of ours |
| `mission`, `scene`, `place` | Where it belongs in the story. Articles have no mission: they tell the whole story |
| `present` | Who is there. In dialogue: who speaks |
| `areas` | The regions it belongs to, where the source says so |
| `mentions` | People, areas and enemies whose names stand in the text |
| `group`, `part`, `parts` | Passages with the same `group` are one scene or section. Fetch all of them if one is not enough |
| `source`, `line` | The file it comes from |
| `url` | The page of the site, seen from its folder |

In the database, `present`, `areas` and `mentions` are in the table `tags`.

## Advice

- **What a character may know:** search only up to the mission in which the story is set (`--missions -6`). That leaves out the articles, which know the ending.
- **If passages disagree,** `scene` and `dialogue` win. `lore.md` is not in the database, because it is not reliable.
- **For a writer:** give the model the passages of kind `guide` and `voices` as well as what the search finds.
- **Meaning, not only words:** the search here compares words. It does not know that “sister soldiers” are the Airborne Squad. For that, embed `text` with a model of your choice, and use both searches together.

## Left out

Working material, lists of files and sources, and the table of old mistakes in `writers_reference.md`, because a search would bring up the wrong statements as if they were true.

The passages quote the game at length. *Stellar Blade*, its names, dialogue and texts belong to SHIFT UP Corporation.
