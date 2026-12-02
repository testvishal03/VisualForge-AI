"""The prompt to give Claude for one episode: the visual-script rules plus the playlist's context.

The rules live in data/examples/claude-visual-prompt.md (everything after its "---" line), so the
prompt a person copies by hand and the one the studio builds are always the same.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / 'data/examples/claude-visual-prompt.md'
WORDS_PER_MINUTE = 135  # match the studio's spoken-duration estimate


def rules():
    text = TEMPLATE.read_text(encoding='utf-8')
    return text.split('\n---\n', 1)[1].strip()


def prompt_layers(topic, minutes=7, playlist=None, topics=(), audience='beginners', series=None, questions=''):
    """Three reusable layers; master schema is the same template used for manual copying."""
    from backend.services.prompt_context import episode_context
    topic = topic.strip()
    words = max(150, round(minutes * WORDS_PER_MINUTE))
    minimum_paragraph_words = max(30, (words + 119) // 120)  # scripts are limited to 120 scenes
    body = rules().replace('<TOPIC>', topic).replace('Audience: beginners.', f'Audience: {audience}.')
    body = body.replace('about <N> words (135 words is about 1 minute)', f'about {words} words (about {minutes:g} minutes)')
    body = body.replace('30–55 words in total', f'{minimum_paragraph_words}–55 words in total')
    topics = [t.strip() for t in topics if t.strip()]
    episode = '\n\n'.join(x for x in (episode_context(topic), confusion_block(topic, series, questions).strip()) if x)
    if not playlist or not topics:
        return {'master': body, 'series': '', 'episode': episode}
    known = [t.casefold() for t in topics]
    index = known.index(topic.casefold()) if topic.casefold() in known else None
    lines = [f'SERIES CONTEXT',
             f'- This video is part of the YouTube playlist "{playlist}".']
    if index is not None:
        earlier, later = topics[:index], topics[index + 1:]
        lines.append(f'- It is episode {index + 1} of {len(topics)}: "{topic}".')
        if earlier:
            lines.append(f'- Earlier episodes covered: {"; ".join(earlier)}. Do not re-teach them; mention one in a single sentence only when it helps.')
        else:
            lines.append('- It is the first episode: briefly establish the playlist goal after the opening question when relevant.')
        if later:
            lines.append(f'- The next episode is "{later[0]}". Resolve the current misconception before one sentence sets it up.')
        else:
            lines.append('- It is the final episode: close the recap by connecting everything the playlist covered.')
    from backend.services.series import guide
    lines += [guide(series), f'- Use "{topic}" as the title idea in the first paragraph.']
    return {'master': body, 'series': '\n'.join(lines), 'episode': episode}


def episode_prompt(topic, minutes=7, playlist=None, topics=(), audience='beginners', series=None, questions=''):
    layers = prompt_layers(topic, minutes, playlist, topics, audience, series, questions)
    return '\n\n'.join(value for value in layers.values() if value)


def confusion_block(topic, series=None, questions=''):
    """What beginners get wrong about this topic, so the script fixes that instead of only defining terms."""
    from backend.services.series import viewer_confusions
    found = viewer_confusions(topic, series, questions)
    if not found:
        return ''
    return '\n\n' + '\n'.join(['BEGINNER CONFUSION TO FIX', *[f'- {line}' for line in found],
        'Make the script:',
        '- Open with this confusion as a question in the first paragraph; it is also the "hook" line in the publish block.',
        '- Use one everyday analogy before any technical term.',
        '- Show the wrong idea and the right idea side by side in one scene.',
        '- Use one tiny worked example with real numbers a beginner can check.',
        '- End the recap with one sentence that clears up the confusion directly.'])
