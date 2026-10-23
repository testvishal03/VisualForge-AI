"""A one-question quick check at the start of the outro, built from the episode's own definitions.

"Quick check before you go. Which one means the right answer for one example: feature, or label?"
The narration pauses so viewers can guess (see pacing), then answers: "It's label." The question,
the right answer and the wrong option all come from definitions the episode itself speaks; an
episode without two clean definitions gets no quiz rather than an invented one.
"""
import hashlib

from backend.services.clarity import mentions, review
from backend.services.reminders import meaning


_BUILT = {}


def build(document):
    """{'question', 'options', 'answer', 'text'} for the outro, or None (kept per document)."""
    from backend.services.run_state import fingerprint
    key = fingerprint(document)
    if key not in _BUILT:
        if len(_BUILT) >= 64:
            _BUILT.pop(next(iter(_BUILT)))
        _BUILT[key] = _build(document)
    return _BUILT[key] and dict(_BUILT[key], options=list(_BUILT[key]['options']))


def _build(document):
    from backend.services.director import sentences
    scenes = [sentences(s.get('narration') or '') for s in document.get('scenes') or []]
    topic = document.get('topic') or document.get('title') or ''
    # Every clean definition the episode speaks (first per term), and every term it uses.
    pairs, used = {}, review(scenes, topic)[1]['introduced']
    for parts in scenes:
        for sentence in parts:
            for term in mentions(sentence):
                if term not in pairs and (text := meaning(term, sentence)):
                    pairs[term] = text
    if not pairs:
        return None
    about = set(mentions(topic))
    # Ask about what the episode teaches rather than its title term; the wrong option is another term
    # the episode defines, else another one it uses.
    answer = next((t for t in pairs if t not in about), next(iter(pairs)))
    text = pairs[answer]
    # One option inside the other ("vector database" and "vector") would confuse rather than test.
    wrong = next((t for t in [*pairs, *used] if t != answer and t not in about and not t.isupper()
                  and t.casefold() not in answer.casefold() and answer.casefold() not in t.casefold()), None)
    if not wrong or wrong.casefold() in text.casefold() or answer.casefold() in text.casefold():
        return None  # the meaning must not give the answer away
    # A fixed order per episode that is not always "right answer second".
    first_is_answer = hashlib.sha256((answer + wrong).encode()).digest()[0] % 2 == 0
    options = [answer, wrong] if first_is_answer else [wrong, answer]
    question = f'Which one means {text}?'
    spoken = f"Quick check before you go. Which one means {text}: {options[0]}, or {options[1]}? It's {answer}."
    return {'question': question, 'options': [o[:1].upper() + o[1:] if not o.isupper() else o for o in options],
            'answer': options.index(answer), 'text': spoken}


def timed(quiz, beats):
    """When the quiz shows in the outro: the question from its sentence, the reveal at the answer."""
    asked = next((i for i, beat in enumerate(beats) if beat['text'].rstrip().endswith('?')), None)
    if asked is None or asked + 1 >= len(beats):
        return None
    return {'question': quiz['question'], 'options': quiz['options'], 'answer': quiz['answer'],
            'ask': round(beats[asked]['start'], 3), 'reveal': round(beats[asked + 1]['start'], 3),
            'end': round(beats[asked + 1]['end'] + .9, 3)}
