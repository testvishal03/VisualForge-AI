"""Where real viewers leave or rewind, scene by scene, from YouTube's audience-retention curve.

YouTube reports, for 100 points along the video, the share of views still watching (above 1 where
people jump back to rewatch). The video's own render props give each scene's start and end, so the
curve becomes per-scene numbers: how many viewers a scene loses per minute, and how much rewinding
happens inside it. A scene that loses viewers fast, or that people replay, is where to look first.
"""
LEAVE_LIMIT = 3
REWIND_MIN = .03   # 3 % of views jumping back inside one scene
LEAVE_MIN = .03    # a scene must lose at least 3 % of viewers to be singled out
MIN_POINTS = 10    # fewer points: YouTube has not got enough views yet


def spans(data):
    """[{scene, title, start, end}] in seconds of the finished video, and its total length."""
    from backend.services.bookends import seconds as bookend_seconds
    from backend.services.publishing import scene_seconds, sections
    style = data.get('style') or {}
    _, total = sections([(s['headline'], scene_seconds(s)) for s in data['scenes']], style)
    found, cursor = [], bookend_seconds(style, 'intro')
    for number, scene in enumerate(data['scenes'], 1):
        found.append({'scene': number, 'title': scene['headline'], 'start': round(cursor, 2), 'end': round(cursor + scene_seconds(scene), 2)})
        cursor += scene_seconds(scene)
    return found, total


def report(curve, data):
    """Per-scene retention with the scenes to look at first; {'ready': False} until YouTube has data."""
    if len(curve) < MIN_POINTS:
        return {'ready': False, 'message': 'YouTube shows retention once a video has enough views (often about 100). Check again later.'}
    curve = sorted(curve, key=lambda p: p['at'])
    rows, total = spans(data)

    def watching(second):
        share = min(max(second / total, curve[0]['at']), curve[-1]['at'])
        for a, b in zip(curve, curve[1:]):
            if a['at'] <= share <= b['at']:
                return a['watch'] + (b['watch'] - a['watch']) * ((share - a['at']) / ((b['at'] - a['at']) or 1))
        return curve[-1]['watch']

    for row in rows:
        start, end = watching(row['start']), watching(row['end'])
        inside = [p for p in curve if row['start'] <= p['at'] * total < row['end']]
        row['kept'] = round(end, 3)
        row['lost'] = round(max(0.0, start - end), 3)
        row['lost_per_minute'] = round(max(0.0, start - end) / max((row['end'] - row['start']) / 60, .1), 3)
        row['rewind'] = round(sum(max(0.0, b['watch'] - a['watch']) for a, b in zip(inside, inside[1:])), 3)
    # The first seconds of every video lose viewers; the opening scene is shown but not singled out.
    # Every video drifts down slowly; a scene stands out when it loses clearly faster than the typical one.
    rates = sorted(r['lost_per_minute'] for r in rows[1:])
    typical = rates[len(rates) // 2] if rates else 0
    leaves = sorted((r for r in rows[1:] if r['lost'] >= LEAVE_MIN and r['lost_per_minute'] >= 1.5 * typical),
                    key=lambda r: -r['lost_per_minute'])[:LEAVE_LIMIT]
    rewinds = sorted((r for r in rows if r['rewind'] >= REWIND_MIN), key=lambda r: -r['rewind'])[:LEAVE_LIMIT]
    return {'ready': True, 'seconds': round(total, 1), 'average': round(sum(p['watch'] for p in curve) / len(curve), 3),
            'curve': [[round(p['at'], 3), round(p['watch'], 3)] for p in curve], 'scenes': rows,
            'leaves': [r['scene'] for r in leaves], 'rewinds': [r['scene'] for r in rewinds]}
