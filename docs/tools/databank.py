"""Turns the collected Data Bank texts (_work/databank/raw, not in git) into content/databank.json and content/enemy_names.txt.
The texts are quoted from the game. Character texts and Providence are read from pictures of the game's own Data Bank; the others come from
Gamer Guides and were compared with the Stellar Blade Wiki. Usage: python3 -I databank.py"""
import json, re, os
SITE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); RAW = os.path.dirname(SITE) + '/_work/databank/raw/'
rd = lambda n: json.load(open(RAW + n + '.json'))
slug = lambda s: re.sub(r'[^a-z0-9α-ω]+', '-', re.sub(r"[’'“”]", '', s).lower()).strip('-')
def tidy(t):
    t = t.replace('\u00a0', ' ').replace("'", '’'); t = re.sub(r'^It will be updated in the Data Bank after purchase\.\s*Information\s*', '', t)
    t = re.sub(r'\n\s*(Buy Price|Sell Price)\s*\n.*\Z', '', t, flags=re.S)
    t = re.sub(r'(^|[\s(—“])"', r'\1“', t).replace('"', '”')
    return '\n'.join(re.sub(r'[ \t]+', ' ', l).strip() for l in t.split('\n')).strip()
out = {}
ids = set()
def uid(s):
    b = s or 'entry'; s, i = b, 2
    while s in ids: s = f'{b}-{i}'; i += 1
    ids.add(s); return s

REG = {'Eidos 7': 1, 'Xion': 2, 'Wasteland': 3, 'Altess Levoire': 4, 'Matrix 11': 5, 'Great Desert': 6, 'Eidos 9': 7, 'Spire 4': 8}
out['memorysticks'] = sorted(({'id': uid('m-' + slug(x['name'])), 'name': tidy(x['name']), 'group': x['cols']['Group'], 'text': tidy(x['text'])} for x in rd('gg_memorysticks-1')), key=lambda x: (REG[x['group']], x['name']))
out['documents'] = sorted(({'id': uid('d-' + slug(x['name'])), 'name': tidy(x['name']), 'group': {'Journal': 'Journals'}.get(x['cols']['Group'], x['cols']['Group']), 'text': tidy(x['text'])} for x in rd('gg_documents')), key=lambda x: (x['group'], x['name']))
out['passcodes'] = [{'id': uid('p-' + slug(x['name'])), 'name': x['name'], 'group': x['cols']['Group'], 'text': tidy(x['text'])} for x in rd('gg_passcodes-1')]
out['passcodes'].sort(key=lambda x: (REG[x['group']], x['text']))

fish = []
for x in rd('gg_fish'):
    m = re.match(r'(.*?)\n\s*Information\s*\n(.*?)\n\s*(?:Bait Bite Rate|Fish Rarity)', x['text'], re.S)
    desc, info = (tidy(m[1]), tidy(m[2])) if m else ('', tidy(x['text']))
    size = re.search(r'Fish Size\s*\n\s*(.+)', x['text']); n = x['name']
    g = 'Nikke crossover' if n in ("Neon's Glasses", 'Laplace', 'Poli', 'Rapunzel', 'Snow White') else 'Other catches' if 'strange item' in desc or n == 'Cassette Tape' else 'Fish'
    fish.append({'id': uid('f-' + slug(n)), 'name': tidy(n), 'group': g, 'text': info, 'lead': desc, 'facts': [['Size', size[1].strip()] if size else None, ['Weight', x['cols'].get('Fish Weight', '')]]})
for f in fish: f['facts'] = [a for a in f['facts'] if a and a[1]]
fish.sort(key=lambda x: (['Fish', 'Other catches', 'Nikke crossover'].index(x['group']), x['name'])); out['fish'] = fish
cans = []
for x in rd('gg_cans'):
    m = re.split(r'\n\s*Information\s*\n', x['text'], maxsplit=1); cans.append({'id': uid('c-' + slug(x['name'])), 'name': tidy(x['name']), 'group': 'Cans', 'text': tidy(m[-1])})
out['cans'] = cans

# characters: as the game shows them once everything is unlocked
C = {
'Tachy': '''Tachy is the commanding officer of the 7th Airborne Squad. They say that in the Colony's combat simulations, her speed was unmatched. Her name is Tachy for a good reason.
The 7th Airborne Squad gets obliterated by Naytibas while entering the Earth's atmosphere. However, the mission is still a go. Tachy finds EVE and intends to regroup with their squad.
Yet the Naytibas' onslaught practically wipes out Tachy's squad. To make matters worse, an Unidentified Naytiba strikes without warning, leaving both Tachy and EVE at death's door. In this desperate moment, Tachy sacrifices herself to save EVE. There is still life in the Flames of Hope.
Tachy, thought to be dead, somehow appears from the abyss of the matrix alive yet contaminated by an Alpha Core. She dies once again in EVE's arms, leaving EVE with her Memorystick, wanting more than anything to return to the stars.''',
'Adam': '''Adam is a Scavenger from Xion. He saved EVE's life from an Unidentified Naytiba. Though EVE did not trust him at first, Adam suggests that he and EVE work together, and so they arrive at Eidos 7.
After their business at Eidos 7 is over, Adam tells EVE about Xion, the Last Remaining City, and suggests that he and EVE work together even further.
Adam is unlike any Scavengers, and his safehouse features advanced facilities like an Aerodrome and a Tetrapod. He even has a silver tongue, which persuaded Orcal to support EVE. He is definitely not an ordinary person.
Before EVE enters the orbit elevator, Adam leaves the group, saying he got an urgent message from Xion. What could have possibly happened?
Raven's onslaught had destroyed Xion and innocent lives were lost. However, Adam is nowhere to be seen.
At the center of the Nest, Adam tells EVE the truth, that he is both Raphael Marks, the creator of Mother Sphere, and the Elder Naytiba, the creator of Naytibas. He has been watching EVE in order to continue humanity and build a new humankind. He reaches his hand out to EVE, saying that the two of them should work together for the sake of humanity's salvation.''',
'Lily': '''Lily Artemis II is an engineering supporter of the 5th Airborne Squad. Although she is a bit small, she is a fully grown individual, and an official member of the Airborne Squad. Due to inaccurate coordinates, she was dropped to an isolated place and was forced to wait for another squad to rescue her.
As her title suggests, she is skilled at maintaining bodies and equipment of Airborne Squads, and can use almost all Earth technology without any hassle. The perfect supporter, her only flaws are that she is a bit snobbish and speaks strangely sometimes.
Lily was trapped in Eidos 9 with her sister-in-arms, Iberis, who had sustained damage to her Body Cell and died. After revisiting the Atelier and retrieving Iberis's Memorystick, Lily became fully committed to the mission.
Equipped with the Providence, the Colony's combat exosuit, Lily enters the final battle with EVE. What does Lily's fate have in store for her?''',
'Orcal': '''Orcal is the leader of Xion. He is a mysterious and wise old man, who is more often than not called the Prophet.
He appeared out of the blue, uniting the people and building the city of Xion. His past is a mystery. He intends to help EVE if she agrees to save Xion, but his true intention is still a mystery just like his past.
The war between the new humankind and the old humankind, the creation of Mother Sphere and artificial humans, the truth behind the evolution of humankind. Orcal confirms the cruel truth that the Naytibas, the arch-nemeses of humans, are actually the true humans. Now, he promised EVE to inform her of other truths that she must accept.
With Xion destroyed by Raven, Orcal also sustains fatal injuries. Sacrificing his life by handing EVE his Alpha Core, Orcal keeps his promise and tells EVE the truth.
The first ever fusion, the first Alpha Naytiba, the One Who Repents, the Prophet of Xion. Yes, Orcal is all those things, but he will forever be remembered as the one who built and saved Xion from destruction, and gave the Angel a way forward.''',
'Mann': '''Mann is the leader of the Sentinels, and Orcal's personal bodyguard. He is a seasoned warrior with both brute strength and wisdom.
The majority of the Sentinels absolutely trust Mann. However, despite Mann's effort, the heavily outnumbered Sentinels lost their ground and had to retreat back to Xion.
Mann knows many secrets the city of Xion hides. To protect Xion from impending doom, Mann has to get his hands dirty.''',
'Raven': '''Raven was a member of the 2nd Airborne Squad. She left information to other squads through Legacies.
She was the first to uncover the "truth", but she was overwhelmed with madness and confusion after learning this harsh "truth".
The Elder Naytiba was salvation itself for the confused Raven. After learning the truth from the Elder Naytiba, she was set with determination. She took an oath to stand by the Elder's side until the very end.
But despite her dedication, the Elder Naytiba chose EVE as the savior of the new humankind. Raven, unable to accept this fact, destroys Xion and slaughters its people to mock EVE. But her scourge of terror is no longer. She will be forgotten, trapped in a body that is neither dead nor alive.''',
'Mother Sphere': 'Everything was planned according to the EVE Protocol.',
'Rael': '''Rael is a mysterious warrior who protects the Presence Chamber. Citizens of Xion call her the Royal Guard.
Some say she was an assassin, some say she is a Naytiba who turned against her own kind after being enlightened by the Prophet, and some even say that she is a prototype Angel.
All rumors aside, one thing is crystal clear: Rael will do anything for Orcal and Xion.''',
'Quiel': '''Quiel is a mysterious warrior who protects Altess Levoire.
Unlike Rael, who protects Orcal by his side, she guards Altess Levoire and tests those who dare to enter.
Only she can decide if someone is worthy of entering Altess Levoire. The test is simple; the challenger must face Quiel's spear. Is she too harsh on her challengers, or is it the Prophet's will?''',
'Shael': '''Shael is a mysterious warrior who protects Abyss Levoire.
Unlike Rael, who protects Orcal by his side, she guards Abyss Levoire and tests those who dare to enter along with Quiel.
Only she can decide if someone is worthy of entering Abyss Levoire, even including those who were sent by Orcal himself. Orcal must know this. Maybe it's his will after all.''',
'Kaya': '''Kaya is the owner of Sisters' Junk. Though she may look frail at first sight, she is a Scavenger with a strong resolve and will.
Not so long ago, she was attacked by Naytibas while working out in the Scrap Plains of the Wasteland, and she had to abandon her precious bike and trunk. But thanks to EVE's help, she could retrieve her trunk.
Later, EVE visits Sisters' Junk again and hears that Kaya's sister is still out there in the desert. Turning a blind eye to such a tragic situation would be too cruel.
EVE finds a Memorystick belonging to a dead Scavenger in the barren desert. It belonged to Kara, Kaya's sister. After receiving Kara's Memorystick, Kaya finally accepts her sister's death. As long as Kaya has the Memorystick, she will never truly be alone. The two sisters, united once more, will make sure Sisters' Junk is up and running.''',
'Enya': '''Enya is a woman who is staying at Xion's underground pub "The Last Gulp." She barely resembles a human, as her body is severely damaged.
Her body was left unattended since there was no way to fix her in Xion, but she recovered due to an unexpected helping hand.
After Su brought some parts to fix her, Enya had her legs repaired and was allowed to live a normal life again.
Above all, her relationship with Su reached a turning point. Enya must have known that, without her past memories, Su is the only person grounding her to the present.
After hints of her past life are discovered, it is revealed that the song she has been singing is titled "Beyond Fate." After learning the title of her song, Enya decides to live in the moment and overcome the loss of her past. Beyond fate, indeed.''',
'Su': '''Su is a senior Sentinel, who is unfriendly to those who approach Enya, and holds a grudge against Angels.
But thanks to EVE's efforts in saving Enya, all misunderstandings have been resolved. Though Su still has a hard time processing everything that happened, he now appreciates EVE for her help.
Yet with Su's sudden disappearance, a rumor arises that Su is secretly meeting another woman, but the truth is yet to be revealed.
It turns out that Su couldn't handle the fact that he couldn't save Enya, and that an Angel, a complete stranger, saved Enya instead. To make up for this, Su tries to salvage parts to repair Enya's legs and almost dies during his journey, not to mention the scandalous rumor surrounding him.
Though the road taken had twists and turns, all is well. Enya can finally walk again, and Su and Enya found out that they have feelings for each other.''',
'Roxanne': '''Roxanne is an Info Dealer in the backstreets of Xion. Rumors say she used to be a part of the mafia, or an agent in an intelligence service, but nothing has been verified.
Anyhow, Roxanne buys information from Scavengers and sells the information at a markup to those who need it. People often compare her to a snake.
But everything she does is surprisingly legal. It's no surprise, considering she's in good standing with the Sentinels and Royal Guard.''',
'Barry': '''Barry runs a strange shop called "Barry's." He is obsessed with the fading art of cooking, which is considered unnecessary in Xion.
For someone so large, he is rather timid. Still, his passion for cooking is admirable. He is always hard at work at his shop, located at the best spot in the plaza.
Barry loves drinking. In fact, his drinking habit has caused trouble in the past. The incident regarding the memorial service wine was rather tame compared to his previous antics.
As for how he lied to an Angel and lived to tell the tale, perhaps it's because he left a good first impression on EVE with his uncompromising stance toward cooking.''',
'D1G-g2r': '''D1G-g2r is a drone living in the Scrap Yard. It can't move due to an unfortunate accident.
After EVE frees it from the pile of scraps it was under, D1G-g2r says that it is a drone who became sentient and gained intelligence due to unknown reasons.
D1G-g2r constantly questions its own identity, but no one on Earth can answer this question.
So D1G-g2r hatches a "Fantabulous Plan", which involves intruding into the NETWORK to solve its question, but this plan fails spectacularly. However, it is not a complete failure, since it gave it a reason to move to Xion.''',
'Kasim': '''Kasim is a rude person who called an Angel "dull".
Of course, he didn't mean for it to be taken the wrong way. Kasim is a hair stylist at the Gwen Hair Salon. He called EVE dull because he thought it was a shame that the potential within EVE's hair was left untouched.
Though he was rude to EVE at first, this fateful encounter helped him open up his salon again. Gwen Hair Salon is named after his daughter, and styling others' hair is more than just work for him; it's a promise between him and his daughter.''',
'Clyde': '''Clyde is a strange person who lives near the Oasis. He seems to refuse to communicate with other people.
Surprised to see an Angel who is interested in fishing, Clyde starts talking to EVE. He is a fisherman through and through. Clyde refuses to associate himself with any group, and instead spends his days fishing by his hut.
After he barely made it out of the Colony Extinction, he had lived his life hating Mother Sphere. However, the sight of the beautiful Oasis gave him a new purpose.
Though his life was devastated by the Colony Extinction, he manages to find laughter in life. After all, he gave an Angel a swimsuit, claiming it is a "Fisherman's Dream".''',
'Scarlet': '''Scarlet is a swordfighter who takes on steel-armored enemies with a single blade. Her way with the sword is said to slice through heaven and earth. Having lost all her belongings, she turns to EVE for help.
After recovering all her lost belongings, Scarlet returns to where she came from. As she thanked EVE and bid her farewell, her hand fidgeted with the hilt of her sword. It's clear what she desired.''',
'Volt': '''Volt is a dog-like robot that uses artificial intelligence to make autonomous decisions and actions.
He's great at digging and running, making him the perfect dog.
The incident caused by the mischievous Volt has been resolved without a hitch.
Volt will now return to where he belongs, digging and running to his heart's content.''',
}
out['characters'] = [{'id': uid('ch-' + slug(n)), 'name': n, 'group': 'Nikke crossover' if n in ('Scarlet', 'Volt') else 'Characters', 'text': tidy(t)} for n, t in C.items()]

# Naytiba: ecological and combat information
rank = {}
for r, f in (('Minion', 'gg_n_naytiba-minion'), ('Warrior', 'gg_n_naytiba-warrior'), ('Elite', 'gg_n_elite-naytiba'), ('Alpha', 'gg_n_alpha-naytiba'), ('Elder', 'gg_n_elder-naytiba')):
    for x in rd(f): rank[x['url'].rsplit('/', 1)[1]] = (tidy(x['name']), r)
N = []
for x in rd('gg_naytiba_full'):
    n, r = rank[x['slug']]; N.append({'id': x['slug'], 'name': n, 'group': r, 'eco': tidy(x['eco']), 'combat': [tidy(l).lstrip('*').strip() for l in x['desc'].split('\n') if l.strip()]})
N.append({'id': 'kokeshi', 'name': 'Kokeshi', 'group': 'Minion', 'eco': tidy('The Kokeshi series drones are devices linked to the Karakuri series robots. They were originally designed for performance and mood-making services. Now no one wants to face these small, demon-like machines.'), 'combat': []})
N.append({'id': 'providence', 'name': 'Providence', 'group': 'Miscellaneous', 'eco': tidy('Mother Sphere developed a dedicated tactical exoskeleton system for the Airborne Squad, the Providence, for the end of "A Starry Night." Combat weapons from generations ago like Belial and Battle Droids were no match to this machine, and its power and purpose very much lived up to its name. One disadvantage was that the safety of the Airborne Squad member on board was not considered at all. Even then, being in the arms of Mother Sphere meant that one\'s memories could be recovered anytime to shine eternally.'),
          'combat': [tidy(t) for t in ('Tachyon Blades are placed inside of both arms of the Providence, allowing it to slice and destroy virtually anything.', 'Missile, energy shells, blasters, and other weapons pour from the machine with frightening precision. Any mistakes are deadly.', 'Always remember that an Airborne Squad member will be inside an activated Providence.')]})
O = ['Minion', 'Warrior', 'Elite', 'Alpha', 'Elder', 'Miscellaneous']; N.sort(key=lambda x: (O.index(x['group']), x['name'])); out['naytiba'] = N
os.makedirs(SITE + '/content', exist_ok=True)
json.dump(out, open(SITE + '/content/databank.json', 'w'), ensure_ascii=False, indent=1)
open(SITE + '/content/enemy_names.txt', 'w').write('\n'.join(x['name'] for x in N) + '\n')
print({k: len(v) for k, v in out.items()})
left = [(k, x['name']) for k, v in out.items() for x in v if re.search(r'updated in the Data Bank|^Information|Bait Bite|http|\bView Full', x.get('text', '') + x.get('eco', '') + x.get('lead', ''))]
print('leftovers from the web pages:', left)
