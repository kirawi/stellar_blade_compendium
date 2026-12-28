# Stellar Blade compendium

Open `index.html` in a browser, or serve the folder with `python3 -m http.server 8000 --bind 127.0.0.1 -d docs` and open http://localhost:8000. No internet connection is needed. Press `/` to search.

An unofficial fan compendium. *Stellar Blade*, its characters, texts, pictures and music belong to SHIFT UP Corporation. Credits and sources are on the About page (`content/about.md`).

## Changing something

Edit the texts in `content/`, then run:

    python3 docs/build.py

It needs Python 3.12 or newer, Node.js and Prettier (`npm install -g prettier`). It takes a few seconds, writes every `.html` file and the search index again, and reformats the pages with Prettier. Do not edit the `.html` files; they are overwritten.

If something in the content is wrong, the build lists every mistake with its file and line, writes nothing and ends with status 1. It reports:

- unknown, repeated or empty keys (`rewrd:`), unknown kinds, areas, enemies and scenes, missing files
- rows in `pictures.tsv` with the wrong number of columns, and pictures that do not exist
- `**` without its partner, scene numbers such as (6.77) that do not exist, and links that lead nowhere

| Folder | What is in it |
|---|---|
| `content/missions/` | One file for each main mission, with the scenes in short |
| `content/people/`, `places/`, `enemies/`, `world/` | The articles |
| `content/quests/` | Side missions, requests, optional bosses and encounters |
| `content/transcripts.json` | The dialogue, scene by scene |
| `../story/free_conversations.md` | The talks outside missions and side stories. Every line has the form `- Name: “…”`; `tools/talks.py` reads it |
| `content/quest_transcripts.json` | The dialogue of the side stories, by the address of the entry (`fallen-angel`) |
| `content/databank.json`, `items.json`, `quest_log*.json` | The game's own texts |
| `content/pictures.tsv`, `content/pics/` | Which picture belongs to which scene, with video and second; `pictures_4k.tsv` names the 4K source where there is one |
| `assets/css/`, `js/`, `fonts/` | Style, scripts and typefaces |
| `../dialogue.md` | All the dialogue as one text; written by `build.py` |
| `assets/data/` | Search index and dialogue for the browser; written by `build.py` |
| `assets/img/scenes/` | Stills of the scenes. `-s` at the end of a name is the small version, here and in the folders below |
| `assets/img/enemies/`, `items/`, `suits/`, `missions/` | Data Bank pictures, item icons, Nano Suits, mission headers |
| `assets/img/people/` | Portraits without background; `-face` is the round one for the search |
| `assets/img/ui/` | Icon, front page picture, title texture |
| `tools/` | `problems.py` reads the blocks of `key: value` lines and collects mistakes for the build; the rest are checkers and picture scripts |

The full accounts on the mission pages come from `../story/`. The pages use them without copies of their own, so a correction there reaches the site with the next build.

## Articles

The lines at the top of an article (`title:`, `tag:`, `lead:`, `fact:`) make its head. A number such as (6.7) in the text becomes a link to that scene. Names of people, places, enemies and items are linked by themselves; further words can be added in `content/world_links.json`.

`\*` is a star that is meant as a star. `---` on a line of its own makes a break, for a jump to another time or place. Links to other sites are written `[words](https://…)`. Links inside the site are made by themselves.

## Quotations

Words in “ ” become a button that opens the dialogue at that line, if the build finds the line. It looks in the scene that the text is about and in the scenes named in brackets soon after the quotation. If it opens the wrong line, or none, put the number of the scene after it: “A long time ago.” (2.13). One or two words are tied only if they are a whole sentence there, with the same marks.

## Advice on a text

No text has a word limit: everything is as long as its content needs.

These look at wording and write nothing:

    python3 docs/tools/check_articles.py FILE …     quotations word for word, names, scene numbers
    python3 docs/tools/check_missions.py 6 7 …      the same for mission pages, by number
