"""Reminder cards: a term an earlier episode of the series taught, recalled where this episode first uses it.

Viewers often arrive from search in the middle of a series. When episode 6 says "features" without
explaining it, a small card reads "Feature = one clue the model looks at · Ep 2: Features and
Labels". The meaning is the earlier episode's own definition sentence, cut down; a term whose
definition does not read cleanly as a card gets no card rather than an invented one.
"""
import re

from backend.services.clarity import MENTIONS, mentions, review

CARDS_PER_EPISODE = 4
CARD_SECONDS = 4.5
MEANING_CHARACTERS = 70
DEFINES = r'(?:is|are|means|refers to)'
# A meaning that leans on its own scene ("that chaos", "this", "anyway"), or describes instead of
# defining ("the most common way…"), does not stand alone on a card.
CONTEXT = re.compile(r'\b(?:this|these|those|it|its|they|them|their|here|anyway|above|below|circle|box|arrow|picture|screen)\b'
                     r'|^(?:the|one of the) (?:most|best|biggest|main|simplest|first|last|key)\b|^(?:just|also|really|actually|still|not)\b'
                     r'|^(?:behind|everywhere|used|seriously|super|very|pretty|kind of|sort of|a whole)\b|\bvibe\b'
                     r'|^(?:drawn|shown|built|made|like|called|named)\b', re.I)  # how it looks or what it is like, not what it is


def meaning(term, sentence):
    """What a definition sentence says the term is ("a number that says how much an input matters"), or None.

    Only a sentence that opens with the term ("A weight is…", "Features, which are…") is used: the
    words after "is" elsewhere in a sentence are rarely a definition ("…and the loss is high")."""
    pattern = MENTIONS.get(term)
    if not pattern:
        return None
    found = re.match(rf'\s*(?:(?:a|an|the|each|every|in short,?|so,?)\s+)?{pattern.pattern}\s*(?:,\s*(?:which|that)\s+{DEFINES}|{DEFINES}|[—–:])\s+(.+)',
                     sentence, re.I)
    if not found:
        return None
    text = re.sub(r'[.!?]+$', '', found[1].strip())
    text = re.sub(r'^(?:simply|basically|just|really|actually)\s+', '', text, flags=re.I)  # "simply a penalty score"
    text = re.split(r'\s*(?:;|—|–|, (?:and|but|so|while|because)\b)\s*', text)[0]  # one idea per card
    if len(text) > MEANING_CHARACTERS:
        text = text[:MEANING_CHARACTERS].rsplit(' ', 1)[0].rstrip(',') + '…'
    return text if len(text.split()) >= 2 and not CONTEXT.search(text) else None


def glossary(store, workspace, project_id):
    """Terms the series taught before this project: {term: {meaning, episode, title}}, earliest first."""
    from backend.services.director import sentences
    if not workspace or workspace.get('kind') != 'series' or project_id not in workspace.get('episodes', []):
        return {}
    found = {}   # term -> (the episode is about this term, card)
    episodes = workspace['episodes']
    for number, pid in enumerate(episodes[:episodes.index(project_id)], 1):
        try:
            project = store.load(pid)
        except (OSError, ValueError):
            continue
        document = project.get('document') or {}
        title = document.get('title') or project.get('topic') or ''
        key = (pid, project.get('revision'))
        if key not in _DEFINED:
            about = set(mentions(document.get('topic') or project.get('topic') or ''))
            _DEFINED[key] = [(term, term in about, text) for scene in document.get('scenes', []) for sentence in sentences(scene['narration'])
                             for term in mentions(sentence) if (text := meaning(term, sentence))]
        for term, is_topic, text in _DEFINED[key]:
            # The episode about a term explains it best; otherwise the earliest clean definition.
            if term not in found or is_topic and not found[term][0]:
                found[term] = (is_topic, {'meaning': text, 'episode': number, 'title': title})
    return {term: card for term, (_, card) in found.items()}


_DEFINED = {}  # (project id, revision) -> [(term, the episode is about it, meaning)]


def plan(document, taught):
    """Per scene uid: the card to show, at the first sentence using a taught term this episode does not
    explain again itself. At most one card a scene and CARDS_PER_EPISODE an episode."""
    from backend.services.director import sentences
    scenes = [sentences(s['narration']) for s in document.get('scenes') or []]
    _, summary = review(scenes, document.get('topic') or '')
    explained_here = set(summary['definitions'])
    cards, used = {}, set()
    for scene, parts in zip(document.get('scenes') or [], scenes):
        if len(cards) >= CARDS_PER_EPISODE:
            break
        for index, sentence in enumerate(parts):
            term = next((t for t in mentions(sentence) if t in taught and t not in used and t not in explained_here), None)
            if term:
                used.add(term)
                cards[scene['uid']] = {'term': term, 'sentence': index, **taught[term]}
                break
        # Later uses of a term are not new to the viewer any more, whether or not a card showed it.
        used.update(t for sentence in parts for t in mentions(sentence))
    return cards


def card(planned, beats):
    """The timed card for one scene: shown just as the term is spoken."""
    from backend.utils.word_timing import cue_time, phrase_time
    beat = beats[min(planned['sentence'], len(beats) - 1)]
    start = cue_time(beat, phrase_time(beat, planned['term']))
    term = planned['term']
    return {'term': term if term.isupper() else term[:1].upper() + term[1:], 'meaning': planned['meaning'],
            'source': f"Ep {planned['episode']}: {planned['title']}"[:60], 't': round(start, 3), 'until': round(start + CARD_SECONDS, 3)}
