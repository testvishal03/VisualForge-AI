"""Shared educational policy and configurable topic context for local and copied prompts."""
import json
import re
from pathlib import Path

CURRICULUM = Path(__file__).resolve().parents[2] / 'data/curriculum'
_MASTER = (CURRICULUM.parent / 'examples/claude-visual-prompt.md').read_text(encoding='utf-8')
_POLICY = _MASTER.split('INSTRUCTION PRIORITIES\n', 1)[1].split('\nNARRATION RULES', 1)[0]
_PRIORITIES, TEACHING = _POLICY.split('\n\nLearning progression: ', 1)
PRIORITIES = 'INSTRUCTION PRIORITIES\n' + _PRIORITIES.strip()
TEACHING = TEACHING.strip()


def topic_profile(topic):
    key = re.sub(r'[^a-z0-9]+', ' ', topic.casefold()).strip()
    for file in sorted(CURRICULUM.glob('*.json')):
        profile = json.loads(file.read_text(encoding='utf-8'))
        if any(re.search(r'\b' + re.escape(re.sub(r'[^a-z0-9]+', ' ', alias.casefold()).strip()) + r'\b', key)
               for alias in profile['aliases']):
            return profile
    return None


def episode_context(topic, *, compact=False):
    profile = topic_profile(topic)
    if not profile:
        return ''
    lines = ['EPISODE CONTEXT', 'Learning objectives:', *['- ' + x for x in profile['objectives']],
             'Technical requirements:', *['- ' + x for x in profile['accuracy']],
             'Use this consistent fictional example (all values are illustrative):',
             json.dumps(profile['example'], ensure_ascii=False)]
    if not compact:
        lines += ['Recommended teaching sequence (combine/split to fit the requested length):',
                  '; '.join(profile['sequence']), 'Visual goals:', *['- ' + x for x in profile['visuals']]]
    return '\n'.join(lines)
