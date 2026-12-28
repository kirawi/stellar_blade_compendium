# Stellar Blade Knowledge Base

Lore for writing stories set in the world of *Stellar Blade*. Full spoilers.

| File | Use it for |
|---|---|
| `writers_reference.md` | **Read first.** The Drone, who speaks when, enemies by place, who knows what, common mistakes |
| `main_story.md` | Index: file list, where key items come from, threads across missions |
| `story/mission_01_…` to `story/mission_15_…` | Every main mission and all three endings, one file each, scene by scene: full descriptions of the places, who is present, what is done and said, and the fights |
| `story/free_conversations.md` | Talks that belong to no mission or quest: over the Drone, in the shops of Xion, with D1G-g2r and Clyde |
| `dialogue.md` | Every spoken line with its speaker, by mission and scene, then the side stories, then the talks outside them. Good for looking something up. Written by `docs/build.py` |
| `enemies.md` | Look, movements and way of fighting of every kind of enemy. **Read it for any scene with a fight** |
| `music.md` | Songs that characters can hear (camps, Enya, the Siren), the mood of each area, and which piece belongs to which scene |
| `characters_and_voices.md` | Appearance, speech, arcs and relationships of the main cast |
| `lore.md` | **Not reliable, see the warning below.** World history, factions, documents, bestiary, places, residents and side quests. Not in the search database |

**If files disagree,** the files in `story/` win over `lore.md` on plot. The conflicts found so far have been corrected in `lore.md`; section 7 of `writers_reference.md` lists them.

**Warning about `lore.md`.** It was generated from web search before this project began, without a note of its sources. Parts of it were corrected later, but most of its sentences still stand as they were and have not been checked against the game. Other files here, among them the articles in `docs/`, took statements from it. Look a statement up in `dialogue.md`, in the game's own texts (`docs/content/databank.json`, `docs/content/items.json`) or in `story/` before you rely on it.

Some statements are marked `owner O-12` or in similar words. They come from the owner of this project, who has played the game. The record of these statements is not part of this repository.

The folder `docs/` holds a compendium website made from these files, for people to read: open `docs/index.html`. How it is built is described in `docs/README.md`.

The folder `rag/` holds all of this once more as a database of about 3,600 short passages, for programs that look things up for a language model: `rag/chunks.jsonl`, or `python3 rag/search.py …`. It is made by `rag/build.py`; see `rag/README.md`.

## Instructions for a model writing a story

1. Decide *when* the story is set, using section 4 of `writers_reference.md`. That fixes who is present, who is on comms, what EVE knows and what the Drone can do.
2. Use only enemies listed for that place.
3. Do not let characters know what they have not yet learned (section 3).
4. Match the voices in `characters_and_voices.md`. Write new dialogue in that style; reuse actual lines sparingly and only in their own scenes.
5. If the story follows the finale, say which ending it assumes.
6. If a detail is not in these files, keep it vague instead of inventing canon.
7. **When retelling a scene from the game,** add no new lines, and give a line to a character only if the file names the speaker. If the file does not name one, leave the line out or in the narration. Do not pad a short scene to reach a word count.
8. After the story, list anything you invented.

An unofficial fan project. *Stellar Blade*, its characters, texts, pictures and music belong to SHIFT UP Corporation.
