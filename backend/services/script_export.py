"""A project's script in the pasteable form: narration paragraphs, each followed by its visual block,
then the publish block. Used to ask an AI chat to improve particular scenes of a finished video.

Stored visuals are the validated form, which adds computed fields (a gradient-descent path, K-means
steps); only the fields a writer can set are kept, so the script pastes back as a new video.
"""
import json

from backend.services.canvas import COMMON, TYPES


def editable(canvas):
    """A stored visual reduced to what can be written in a visual block."""
    elements = []
    for row in (canvas or {}).get('elements') or []:
        required, optional = TYPES.get(row.get('type'), (set(), set()))
        allowed = required | optional | COMMON
        clean = {k: v for k, v in row.items() if k in allowed}
        if clean.get('delay') == 0:
            clean.pop('delay')
        elements.append(clean)
    block = {'elements': elements}
    if canvas.get('camera'):
        block['camera'] = canvas['camera']
    return block


def script_text(project):
    """The whole script as it would be pasted: narration, visual blocks, publish block."""
    parts = []
    for scene in (project.get('document') or {}).get('scenes') or []:
        parts.append(scene['narration'].strip())
        canvas = (scene.get('visual') or {}).get('canvas')
        if canvas:
            parts.append('```visual\n' + json.dumps(editable(canvas), ensure_ascii=False) + '\n```')
    seo = (project.get('source') or {}).get('seo')
    if seo:
        parts.append('```publish\n' + json.dumps(seo, ensure_ascii=False, indent=1) + '\n```')
    return '\n\n'.join(parts) + '\n'
