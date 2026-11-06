"""After an export: a YouTube-ready thumbnail and description built from the measured video.

Everything comes from the validated script and the exact render props: chapter times use
the renderer's own frame arithmetic, so they match the MP4. Nothing is invented; claims in
the description are the narration's own sentences and headlines.
"""
import json
import math
from pathlib import Path
import re

from backend.services.run_state import file_hash
from backend.services.script_generator import write_json_atomic
from backend.tts.kokoro_tts import DEFAULT_VOICE, VOICES

FPS = 30
INTRO_SECONDS, OUTRO_SECONDS, PADDING_SECONDS = 3, 5, .5
END_SCREEN_SECONDS = 20
# YouTube shows chapters only with at least three, the first at 0:00, each at least ten seconds.
MIN_CHAPTERS, MIN_CHAPTER_SECONDS = 3, 10
STOP = {'a', 'an', 'the', 'and', 'or', 'of', 'to', 'in', 'on', 'for', 'is', 'are', 'how', 'what', 'why', 'with', 'your', 'you', 'do', 'does'}


def scene_seconds(scene):
    """Mirror renderer/src/timeline.ts: ceil((duration + padding) * FPS) frames."""
    return math.ceil((scene['duration'] + PADDING_SECONDS) * FPS) / FPS


def stamp(seconds):
    seconds = int(seconds)
    return f'{seconds // 3600}:{seconds // 60 % 60:02d}:{seconds % 60:02d}' if seconds >= 3600 else f'{seconds // 60}:{seconds % 60:02d}'


def sections(parts, style):
    """(start, title) per section from [(title, seconds)], with bookends folded into neighbours."""
    from backend.services.bookends import seconds as bookend_seconds
    rows, cursor = [], bookend_seconds(style, 'intro')
    for title, seconds in parts:
        rows.append([cursor, title, seconds])
        cursor += seconds
    if rows:
        rows[0][2] += rows[0][0]
        rows[0][0] = 0  # The intro belongs to the first chapter; chapters must start at 0:00.
        rows[-1][2] += bookend_seconds(style, 'outro')
        if style.get('endScreen'):
            rows[-1][2] += END_SCREEN_SECONDS
    return rows, cursor + bookend_seconds(style, 'outro') + (END_SCREEN_SECONDS if style.get('endScreen') else 0)


def chapters(rows):
    """Merge sections shorter than YouTube's minimum into their predecessor; None if too few remain."""
    merged = []
    for start, title, seconds in rows:
        if merged and seconds < MIN_CHAPTER_SECONDS:
            merged[-1][2] += seconds
        else:
            merged.append([start, title, seconds])
    if len(merged) > 1 and merged[0][2] < MIN_CHAPTER_SECONDS:
        merged[1] = [0, merged[0][1], merged[0][2] + merged[1][2]]
        merged.pop(0)
    ok = len(merged) >= MIN_CHAPTERS and all(s >= MIN_CHAPTER_SECONDS for _, _, s in merged)
    return [(start, title) for start, title, _ in merged] if ok else None


def first_sentence(text):
    match = re.match(r'(.+?[.!?])(\s|$)', text.strip())
    return (match[1] if match else text.strip())[:300]


def hashtags(topic):
    words = [w for w in re.findall(r"[A-Za-z0-9]+", topic) if w.lower() not in STOP]
    whole = ''.join(w[:1].upper() + w[1:] for w in words)[:40]
    tags = [whole] if whole else []
    tags += [w[:1].upper() + w[1:] for w in words if len(w) > 3 and w[:1].upper() + w[1:] != whole][:2]
    return ' '.join('#' + t for t in [*dict.fromkeys(tags), 'Explained', 'Learning'])


KEY_TERMS = 8
DESCRIPTION_LIMIT = 5000


def key_terms(scenes, style):
    """[(seconds, "Term: meaning")]: each term the narration defines cleanly, at the moment it is said.

    The meanings are the narration's own definition sentences, cut down (see reminders.meaning)."""
    from backend.services.bookends import seconds as bookend_seconds
    from backend.services.clarity import mentions
    from backend.services.reminders import meaning
    found, cursor = {}, bookend_seconds(style, 'intro')
    for scene in scenes:
        for beat in scene.get('beats') or []:
            for term in mentions(beat['text']):
                text = term not in found and meaning(term, beat['text'])
                if text:
                    found[term] = (cursor + beat['start'], f"{term if term.isupper() else term[:1].upper() + term[1:]}: {text}")
        cursor += scene_seconds(scene)
    return sorted(found.values())[:KEY_TERMS]


def fitted(lines, scenes, style, parts):
    """The description lines with a "Key terms" list after the chapters (single videos only), when the
    result still fits YouTube's 5000 characters."""
    terms = [] if parts else key_terms(scenes, style)
    if not terms:
        return lines
    block = ['', 'Key terms:', *[f'{stamp(start)} {text}' for start, text in terms]]
    at = next((i for i, line in enumerate(lines) if line == 'Chapters:'), None)
    end = len(lines) if at is None else next((i for i in range(at + 1, len(lines)) if not lines[i]), len(lines))
    if at is None:
        end = next((i for i, line in enumerate(lines) if line.startswith('#')), len(lines)) - 1
    longer = lines[:end] + block + lines[end:]
    return longer if len('\n'.join(longer)) + 1 <= DESCRIPTION_LIMIT else lines


def description(title, topic, scenes, style, parts=None, seo=None):
    """Plain-text description; `parts` overrides scene sections (chapter videos). With `seo` (written
    alongside the script), its description and hashtags lead, followed by the measured chapters."""
    # Chapters follow the episode's parts when it has them: a few named
    # chapters read better than one per scene titled with the scene's first words.
    named = [(p['title'], sum(scene_seconds(s) for s in scenes if p['from'] <= s.get('id', 0) <= p['to'])) for p in style.get('sections') or []]
    if named and named[0][0] == 'The big idea' and topic:
        # Chapter titles show in search: the opening chapter names the topic ("What Is Logistic Regression?").
        opening = topic if re.match(r'(?i)(what|how|why|when|which|who)\b', topic) or len(topic) > 45 else f'What Is {topic}?'
        named[0] = (opening, named[0][1])
    rows, total = sections(parts or (named if named and all(seconds for _, seconds in named) else None)
                           or [(s['headline'], scene_seconds(s)) for s in scenes], style)
    marks = chapters(rows)
    points = [s for s in scenes if s.get('headline')][:8]
    voice = VOICES.get(style.get('voice', DEFAULT_VOICE), (style.get('voice', 'Kokoro'),))[0]
    if seo and seo.get('description'):
        lines = [seo['description']]
        if marks:
            lines += ['', 'Chapters:', *[f'{stamp(start)} {name}' for start, name in marks]]
        if style.get('nextTopic'):
            lines += ['', f"Next in this series: {style['nextTopic']}"]
        tags = ' '.join('#' + h for h in seo.get('hashtags') or []) or hashtags(topic)
        lines += ['', tags, '', f'Narration is AI-generated (Kokoro "{voice}" voice). Please check facts against reliable sources.']
        lines = fitted(lines, scenes, style, parts)
        return '\n'.join(lines) + '\n', {'seconds': round(total, 3), 'chapters': len(marks) if marks else 0,
                                        'chapters_note': None if marks else 'YouTube needs 3+ chapters of 10s+; this video is too short for chapter markers.'}
    lines = [title, '', first_sentence(scenes[0]['narration']) if scenes else topic, '', 'In this video:']
    if parts:
        # Chapter videos summarise by chapter; listing every scene would bury the structure.
        lines += [f'• {name}' for name, _ in parts[:12]]
    else:
        lines += [f"• {s['headline']}" + (f" - {s['body']}" if s.get('body') and s['body'].casefold() != s['headline'].casefold() else '') for s in points]
    if marks:
        lines += ['', 'Chapters:', *[f'{stamp(start)} {name}' for start, name in marks]]
    # Only a recap makes a takeaway; a closing teaser ("But here's the problem.") does not.
    from backend.services.sections import ROLES
    recap = ROLES[0][1]
    if scenes and scenes[-1].get('body') and recap.search(f"{scenes[-1].get('headline', '')} {scenes[-1].get('narration', '')[:200]}"):
        lines += ['', f"Key takeaway: {scenes[-1]['body']}"]
    if style.get('nextTopic'):
        lines += ['', f"Next in this series: {style['nextTopic']}"]
    lines += ['', hashtags(topic), '',
              f'Narration is AI-generated (Kokoro "{voice}" voice). Diagrams are illustrative. '
              'Please check facts against reliable sources.']
    lines = fitted(lines, scenes, style, parts)
    return '\n'.join(lines) + '\n', {'seconds': round(total, 3), 'chapters': len(marks) if marks else 0,
                                    'chapters_note': None if marks else 'YouTube needs 3+ chapters of 10s+; this video is too short for chapter markers.'}


def publish(jobs, project, folder: Path, data, render, profile, parts=None):
    """Write thumbnail.png and description.txt next to the export and record them on the project."""
    out = folder/'publish'
    out.mkdir(exist_ok=True)
    props = out/'thumbnail-props.json'
    seo = project.get('source', {}).get('seo') or {}
    cover = seo.get('thumbnail')
    # A designed cover needs its chosen scene to have a hand-designed visual; otherwise the classic cover is used.
    usable = cover and cover['scene'] <= len(data['scenes']) and data['scenes'][cover['scene'] - 1].get('canvas')
    write_json_atomic(props, {'videoData': {**data, 'thumbnail': cover} if usable else data})
    pending, thumbnail = out/'thumbnail.pending.png', out/'thumbnail.png'
    render(['still', 'VisualForgeThumbnail', pending, f'--props={props}'], 'thumbnail')
    pending.replace(thumbnail)
    seo = project.get('source', {}).get('seo') or None
    text, meta = description(data['title'], project.get('topic') or data['title'], data['scenes'], data.get('style', {}), parts, seo)
    if seo:
        meta['seo'] = {'titles': seo['titles'], 'tags': seo['tags']}
    notes = out/'description.txt'
    notes.write_text(text, encoding='utf-8')
    from backend.services.subtitles import srt
    captions = out/'captions.srt'
    captions.write_text(srt(data), encoding='utf-8')
    record = {'profile': profile, 'thumbnail': {'file': 'publish/thumbnail.png', 'sha256': file_hash(thumbnail)},
              'description': {'file': 'publish/description.txt', 'sha256': file_hash(notes)},
              'captions': {'file': 'publish/captions.srt', 'sha256': file_hash(captions)}, **meta}
    record['shorts'] = make_shorts(jobs, project, out, data, render, (seo or {}).get('shorts') or [])
    jobs.store.update_artifact(project['id'], 'publish', record)
    return record


SHORT_MAX_SECONDS = 90


def make_shorts(jobs, project, out, data, render, specs):
    """Render the requested vertical Shorts; a Short that cannot be made is skipped with a note."""
    made = []
    for number, spec in enumerate(specs, 1):
        scenes = [data['scenes'][n - 1] for n in spec['scenes'] if n <= len(data['scenes'])]
        if len(scenes) != len(spec['scenes']) or not all(s.get('canvas') for s in scenes):
            made.append({'skipped': f"Short {number}: its scenes need hand-designed visuals"})
            continue
        if sum(s['duration'] for s in scenes) > SHORT_MAX_SECONDS:
            made.append({'skipped': f"Short {number}: longer than {SHORT_MAX_SECONDS} seconds"})
            continue
        props = out/f'short-{number}-props.json'
        write_json_atomic(props, {'videoData': {**data, 'scenes': scenes}, 'short': {'hook': spec['hook'],
            **({'topic': spec['topic']} if spec.get('topic') else {}),
            **({'title': spec['title']} if spec.get('title') else {})}})
        pending, final = out/f'short-{number}.pending.mp4', out/f'short-{number}.mp4'
        try:
            render(['render', 'VisualForgeShort', pending, f'--props={props}'], 'shorts')
            pending.replace(final)
        except (RuntimeError, OSError) as exc:
            made.append({'skipped': f'Short {number} could not be rendered: {str(exc)[:120]}'})
            continue
        made.append({'file': f'publish/short-{number}.mp4', 'sha256': file_hash(final), 'hook': spec['hook'],
                     **({'topic': spec['topic']} if spec.get('topic') else {}), 'scenes': spec['scenes']})
    return made


def publish_safely(jobs, project, folder, data, render, profile, parts=None):
    """Publishing extras must never cost the user their verified video."""
    try:
        return publish(jobs, project, folder, data, render, profile, parts)
    except Exception as exc:  # noqa: BLE001 - reported, then the finished video is kept
        jobs.state['publish_error'] = f'Thumbnail and description were not created: {exc}'
        (folder/'logs').mkdir(exist_ok=True)
        with (folder/'logs'/'publish.log').open('a', encoding='utf-8') as log:
            log.write(f'{exc!r}\n')
        return None


def present(jobs, project, result):
    """Expose current publishing files: only when intact and made for the export being shown."""
    record = project.get('publish')
    current, previous = result.get('video_url') or result.get('draft_url'), result.get('previous_export_url')
    # A video made before an app update or a settings change is still a finished video: its kit stays
    # available (marked outdated) so it can be downloaded or uploaded without rendering again.
    if current:
        shown = 'draft' if not result.get('video_url') and result.get('draft_url') else 'final'
    else:
        shown = 'final' if previous and '/video?' in previous else 'draft'
    result['publish'] = None
    if not record or record.get('profile') != shown or not (current or previous):
        return result
    base = jobs.store.folder(project['id']).resolve()
    for kind in ('thumbnail', 'description'):
        target = (base/record[kind]['file']).resolve()
        if not target.is_relative_to(base) or not target.is_file() or file_hash(target) != record[kind]['sha256']:
            return result
    result['publish'] = {'thumbnail_url': f"/media/{project['id']}/thumbnail?v={record['thumbnail']['sha256'][:12]}",
                         'description_url': f"/media/{project['id']}/description?v={record['description']['sha256'][:12]}",
                         'description': (base/record['description']['file']).read_text(encoding='utf-8'),
                         'chapters': record.get('chapters', 0), 'chapters_note': record.get('chapters_note'),
                         'outdated': not current}
    captions = record.get('captions')
    if captions and (base/captions['file']).is_file() and file_hash(base/captions['file']) == captions['sha256']:
        result['publish']['captions_url'] = f"/media/{project['id']}/captions?v={captions['sha256'][:12]}"
    shorts = []
    for number, short in enumerate(record.get('shorts') or [], 1):
        target = (base/short['file']).resolve() if short.get('file') else None
        if target and target.is_relative_to(base) and target.is_file() and file_hash(target) == short['sha256']:
            shorts.append({'url': f"/media/{project['id']}/short/{number}?v={short['sha256'][:12]}", 'hook': short['hook'],
                           **({'topic': short['topic']} if short.get('topic') else {}), 'scenes': short['scenes']})
        elif short.get('skipped'):
            shorts.append({'note': short['skipped']})
    result['publish']['shorts'] = shorts
    # Links for the description from real uploads (series playlist, previous episode, subscribe).
    from backend.services.youtube import previous_video, series_links
    result['publish']['links'] = series_links(jobs, project)
    result['publish']['previous_video'] = previous_video(jobs, project)
    if record.get('seo'):
        from backend.services.seo import title_notes
        result['publish']['titles'] = [{'text': t, 'chars': len(t), 'notes': title_notes(t)} for t in record['seo']['titles']]
        from backend.services.seo import fit_tags, tags_length
        result['publish']['tags'] = fit_tags(record['seo']['tags'])  # exactly what the upload sends
        result['publish']['tags_chars'] = tags_length(result['publish']['tags'])
    return result
