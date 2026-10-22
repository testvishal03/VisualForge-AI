"""Where the narration should stop for a moment: after a definition, and after a question it then answers.

Beginners fall behind when the voice runs straight from "A label is the right answer for one
example" into the next idea. A slightly longer silence after a definition lets it land; a real
question followed by its answer gets a longer one, shown as "Pause and think", so viewers guess
before they hear the answer. Each scene is paced from its own sentences only, so its narration
cache does not depend on the rest of the episode.
"""
import re

DEFINITION_PAUSE = .75
THINK_PAUSE = 1.6
QUESTION = re.compile(r"^(?:so,?\s+|but\s+|now,?\s+|and\s+)?(?:what|which|why|how|who|where|when|can|could|does|do|did|is|are|will|would|should)\b", re.I)


def defines(sentence):
    """True when the sentence says what a term means, or names it ("That number is called a weight.")."""
    from backend.services.clarity import mentions
    from backend.services.reminders import meaning
    for term in mentions(sentence):
        if meaning(term, sentence) or re.search(rf"\b(?:called|known as)\s+(?:an?\s+|the\s+)?{re.escape(term)}s?\W*$", sentence, re.I):
            return True
    return False


def thinks(sentence, following):
    """A real question the next sentence answers: worth a moment to guess. Rhetorical tags ("right?")
    and question runs ("Why? How?") are not."""
    words = sentence.split()
    return (sentence.rstrip('"\'”’ ').endswith('?') and len(words) >= 4 and bool(QUESTION.match(sentence))
            and following is not None and not following.rstrip('"\'”’ ').endswith('?'))


def kinds(parts):
    """Per sentence: 'think', 'define' or None. At most one think pause per scene; the last sentence
    gets none (the scene transition already pauses)."""
    result, thought = [], False
    for index, sentence in enumerate(parts):
        following = parts[index + 1] if index + 1 < len(parts) else None
        if following is None:
            result.append(None)
        elif not thought and thinks(sentence, following):
            result.append('think')
            thought = True
        else:
            result.append('define' if defines(sentence) else None)
    return result


def think_moment(beats):
    """The silence after the scene's think question, {t, until} in scene seconds, or None."""
    for index, kind in enumerate(kinds([b['text'] for b in beats])):
        if kind == 'think' and index + 1 < len(beats):
            return {'t': round(beats[index]['end'], 3), 'until': round(beats[index + 1]['start'], 3)}
    return None
