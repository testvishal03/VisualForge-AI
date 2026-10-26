"""Where a beginner listening to the script would get lost.

Rules, not a model: a technical term is used before it is explained (or never explained), a
paragraph brings in too many new terms at once, a paragraph full of new ideas has no example, a
paragraph opens with "It" or "This" while a new picture is on screen, a sentence is too long to
follow by ear. Each finding names the scene and says what to change.
"""
import functools
import re

# Technical terms a beginner may not know, across the channel's series. Generic words ("model",
# "data", "computer") are left out on purpose: flagging them would bury the useful findings.
TERMS = '''
machine learning; deep learning; artificial intelligence; neural network; neuron; perceptron; weight; bias;
activation function; activation; relu; sigmoid; tanh; softmax; loss function; loss; cost function; gradient;
gradient descent; learning rate; backpropagation; epoch; batch; mini-batch; overfitting; underfitting;
regularization; dropout; feature; label; training data; test data; validation set; cross-validation;
supervised learning; unsupervised learning; reinforcement learning; classification; regression;
linear regression; logistic regression; decision tree; random forest; k-means; clustering; centroid;
support vector machine; hyperparameter; parameter; confusion matrix;
convolution; convolutional neural network; kernel; feature map; pooling; stride; padding;
recurrent neural network; hidden state; transformer; attention mechanism; self-attention; encoder; decoder;
embedding; vector; tensor; matrix; token; tokenizer; tokenization; large language model; language model;
context window; prompt; fine-tuning; pretraining; inference; hallucination; diffusion;
generative adversarial network; latent space; retrieval-augmented generation; vector database; agent;
reward; q-learning; markov decision process; recursion; endpoint; status code;
authentication; authorization; primary key; foreign key; schema; normalization; docker; kubernetes;
virtual machine; serverless; load balancer; latency; throughput; encryption; hashing; firewall; phishing;
malware; vulnerability; two-factor authentication
'''
TERMS = sorted({t.strip() for t in TERMS.split(';') if t.strip()}, key=len, reverse=True)
# Acronyms every viewer knows; the rest need their words spelled out once.
COMMON_ACRONYMS = {'AI', 'OK', 'TV', 'US', 'UK', 'USA', 'PC', 'PDF', 'FAQ', 'ID', 'IT', 'CEO', 'GPS', 'DNA', 'PM', 'AM'}
ACRONYM = re.compile(r'\b[A-Z]{2,6}s?\b')
EXAMPLE = re.compile(r'''\d|\b(?:for example|for instance|imagine|picture|suppose|say you|let's say|such as|like|think of|think about|remember|one|two|three|four|five|ten|hundred|thousand|million)\b|["“]''', re.I)
# A callback to an earlier episode or a teaser for the next one: the term is not being taught here.
CALLBACK = re.compile(r'\b(?:last (?:episode|video|time)|previous (?:episode|video)|earlier episodes?|we learned|remember|recall|callback)\b', re.I)
TEASER = re.compile(r'\b(?:next (?:up|time|episode|video)|coming up|in the next|we will see|we\'ll see|next,)', re.I)
QUOTED = re.compile(r'"[^"\n]{1,120}"|“[^”\n]{1,120}”')
RECAP = re.compile(r'\b(?:recap|summary|to sum up|in short)\b', re.I)
OPENER = re.compile(r'^(it|this|that|these|those|they)\s+(is|was|are|were|means|can|does|did|has|have|will|works|helps|lets|makes|uses|gives|takes|tells|shows|turns|keeps)\b', re.I)
NEW_TERMS_PER_SCENE = 2
HARD_SENTENCE = 28   # under 25 is the prompt's rule; above this a listener loses the start of the sentence
LONG_SENTENCE = 40   # script_check already warns above this


def _mention(term):
    word = re.escape(term).replace(r'\ ', r'[\s-]+').replace(r'\-', r'[\s-]?')
    return re.compile(rf'(?<![\w-]){word}(?:e?s)?(?![\w-])', re.I)


MENTIONS = {term: _mention(term) for term in TERMS}


def _defines(term, sentence):
    """True when this sentence says what the term means (or opens the question it then answers)."""
    t = MENTIONS[term].pattern
    article = r'(?:an?\s+|the\s+)?'
    return bool(re.search(
        rf'{t}\s*(?:,\s*)?(?:is|are|means|refers to|stands for|describes|measures|works like|is like|are like)\b'
        rf'|^{article}{t}\s+(?!is\b|was\b|has\b|does\b)\w+s\b'   # "Classification predicts a category"
        rf'|{t}\s+(?:plays?|acts?|works?) (?:the role of|as|like)\b'
        rf'|{t}\s*,\s*(?:where|in which)\b'
        rf'|\b(?:called|named|known as|we call(?: it| this| that| them)?)\s+{article}{t}'
        rf'|{t}\s*(?:\(|:|—|–|\s-\s)|{t}\s*,\s*(?:which|that is|or|meaning|short for|a|an)\b'
        rf'|\bthink of {article}{t}\s+as\b|\bwhat (?:is|are) {article}{t}'
        rf'|\bmeaning of {article}{t}', sentence, re.I))


def _spelled_out(acronym, sentence):
    """True when the acronym's words appear in the sentence ("large language model (LLM)")."""
    letters = acronym.rstrip('s').upper()
    words = re.findall(r'[A-Za-z]+', sentence.replace('-', ' '))
    joined = re.findall(r'[A-Za-z]+(?:-[A-Za-z]+)*', sentence)
    for pool in (words, [w.replace('-', '') for w in joined]):
        for start in range(len(pool) - len(letters) + 1):
            if ''.join(w[0] for w in pool[start:start + len(letters)]).upper() == letters:
                return True
    return bool(re.search(rf'\b{acronym}\b\s+(?:stands for|is short for)', sentence))


def _issue(level, message, scene, excerpt=None):
    row = {'level': level, 'message': 'Clarity: ' + message, 'scene': scene}
    if excerpt:
        row['excerpt'] = excerpt if len(excerpt) <= 90 else excerpt[:87].rstrip() + '...'
    return row


def mentions(sentence):
    """The technical terms and unfamiliar acronyms in one sentence, longest terms first."""
    return list(_mentions(sentence))


@functools.lru_cache(maxsize=8192)
def _mentions(sentence):
    # Cached: the studio re-reads the same sentences on every refresh, and this runs ~150 patterns.
    found, covered = [], []  # a span matched by "gradient descent" is not also "gradient"
    sentence = QUOTED.sub(' ', sentence)  # a quoted example ("HR policy PDF") is content, not vocabulary
    for term in TERMS:
        for match in MENTIONS[term].finditer(sentence):
            if not any(a <= match.start() < b for a, b in covered):
                covered.append(match.span())
                found.append(term)
    for acronym in dict.fromkeys(ACRONYM.findall(sentence)):
        key = acronym[:-1] if acronym.endswith('s') else acronym
        if key not in COMMON_ACRONYMS and key.casefold() not in TERMS:
            found.append(key)
    return tuple(dict.fromkeys(found))


def terms_in(texts, topic=''):
    """The terms these narrations teach (casefolded), leaving out callbacks and the next episode's teaser."""
    from backend.services.director import sentences
    return {term.casefold() for term in review([sentences(text or '') for text in texts], topic)[1]['introduced']}


def _shown(term):
    return term if term.isupper() else f'"{term}"'


# Numeric fields drawn as numbers (counters, neurons, scores); coordinates and plot data are not.
SHOWN_NUMBERS = {'value', 'begin', 'inputs', 'bias', 'products', 'sum', 'output', 'scores', 'weights', 'xRange', 'yRange'}
# "70 percent", "0.5", "1,200" in the narration; small counts and years are left out.
NUMBER = re.compile(r'(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)(\s*(?:%|percent\b))?(\s+(?:thousand|million|billion)\b)?', re.I)
SCALE = {'thousand': 1e3, 'million': 1e6, 'billion': 1e9}


def numbers(text, spoken=False):
    """The numbers in a text as values (70 percent -> 70); spoken ones skip 0-3 and years."""
    found = set()
    for match in NUMBER.finditer(text or ''):
        value = float(match[1].replace(',', ''))
        if spoken and (value <= 3 and value == int(value) or 1900 <= value <= 2100 and value == int(value)):
            continue
        found.add(value)
        if match[3]:  # "10 thousand" may be shown as 10K or 10,000
            found.add(value * SCALE[match[3].strip().lower()])
    return found


def unshown_numbers(sentences, text):
    """Numbers a scene says that its visual does not show (70 percent also matches 0.7 on screen)."""
    on_screen = numbers(text)
    on_screen |= {v * 100 for v in on_screen if 0 < v < 1} | {v / 100 for v in on_screen}
    missing = []
    for sentence in sentences:
        for match in NUMBER.finditer(QUOTED.sub(' ', sentence)):
            forms = numbers(match[0], spoken=True)
            if forms and not any(abs(v - shown) < 1e-6 for v in forms for shown in on_screen):
                value = min(forms)
                value = int(value) if value == int(value) else value
                if value not in missing:
                    missing.append(value)
    return missing


def canvas_text(spec):
    """Every word shown on a hand-designed visual (labels, table cells, axis names), for matching terms."""
    found = []
    def walk(value, key=''):
        if isinstance(value, str) and key not in ('type', 'id', 'color', 'fill', 'size', 'align', 'side', 'plot', 'from', 'to', 'icon', 'activation', 'direction', 'winner'):
            found.append(value)
        elif isinstance(value, (int, float)) and not isinstance(value, bool) and key in SHOWN_NUMBERS:
            found.append(str(value))  # a counter's value or a neuron's inputs are on screen as numbers
        elif isinstance(value, dict):
            for k, v in value.items():
                walk(v, k)
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
    walk((spec or {}).get('elements') or [])
    return ' · '.join(found)


def review(scenes, topic='', known=(), shown=None):
    """Clarity findings for scenes given as lists of sentences (scene 1 first).

    `topic` is the episode's subject, which the opening scene introduces; `known` are terms earlier
    episodes of the series already taught; `shown` holds, per scene, the text on its hand-designed
    visual (None for scenes without one). Returns (issues, summary)."""
    known = {k.casefold() for k in known}
    first_use, first_definition, new_in = {}, {}, {}   # term -> (scene, sentence)
    # "Linear Regression" introduces "regression" too.
    topic_terms = set(mentions(topic or '')) | {term for term in TERMS if MENTIONS[term].search(topic or '')}
    last = len(scenes)
    for number, sentences in enumerate(scenes, 1):
        for sentence in sentences:
            aside = CALLBACK.search(sentence) or number >= last - 1 and TEASER.search(sentence)
            for term in mentions(sentence):
                if term.casefold() in known:
                    continue
                if term not in first_use:
                    # "the matrix" after "confusion matrix" refers back to it: the last word, after "the" or
                    # "this" ("Regression predicts a number" is a new idea, not short for logistic regression).
                    short = (re.search(rf'\b(?:the|this|that|our|its)\s+{re.escape(term)}s?\b', sentence, re.I)
                             and any(term != t and re.search(rf'\b{re.escape(term)}$', t) for t in first_use))
                    if aside or short:
                        known.add(term.casefold())
                        continue
                    first_use[term] = (number, sentence)
                    # "large language model, or LLM" brings in one idea, not two.
                    if not (number == 1 and term in topic_terms) and not (term.isupper() and _spelled_out(term, sentence)):
                        new_in.setdefault(number, []).append(term)
                if term not in first_definition and (_spelled_out(term, sentence) if term.isupper() else _defines(term, sentence)):
                    first_definition[term] = (number, sentence)

    issues = []
    for term, (number, sentence) in first_use.items():
        defined = first_definition.get(term)
        if number == 1 and term in topic_terms:
            continue  # the opening scene is about the topic itself
        if defined and defined[0] == number + 1:
            continue  # named, then explained by the next scene: a reveal, not a gap
        if defined and defined[0] > number:
            issues.append(_issue('warning', f'{_shown(term)} is used here but explained only in scene {defined[0]}. '
                                            'Explain it the first time it is spoken.', number, sentence))
        elif not defined and term.isupper():
            issues.append(_issue('warning', f'{term} is never spelled out. Say its words once, for example "large language model, or LLM".', number, sentence))
        elif not defined:
            issues.append(_issue('info', f'{_shown(term)} is never explained. Add a one-line meaning or an everyday comparison where it first appears.', number, sentence))
    for number, sentences in enumerate(scenes, 1):
        fresh = new_in.get(number, [])
        if len(fresh) > NEW_TERMS_PER_SCENE:
            issues.append(_issue('warning', f'{len(fresh)} new terms in one scene ({", ".join(map(_shown, fresh))}). Viewers keep up with '
                                            'about two at a time: split the scene or bring one in earlier.', number))
        text = ' '.join(sentences)
        if len(fresh) >= 2 and len(text.split()) >= 35 and number < last and not RECAP.search(text) and not EXAMPLE.search(text):
            issues.append(_issue('info', 'New ideas with no example. Add a number, a quoted example or "imagine…" so it is concrete.', number, sentences[0]))
        if number > 1 and sentences and OPENER.match(sentences[0]):
            issues.append(_issue('info', f'Starts with "{OPENER.match(sentences[0])[1].capitalize()}" while a new picture is on screen. '
                                         'Name the thing again.', number, sentences[0]))
        for sentence in sentences:
            size = len(sentence.split())
            if HARD_SENTENCE < size <= LONG_SENTENCE:
                issues.append(_issue('info', f'{size}-word sentence: hard to follow by ear. Split it in two.', number, sentence))
    # A term taught in a scene with a hand-designed visual should be on screen: viewers hear it and look for it.
    for term in first_use:
        number, sentence = first_definition.get(term) or first_use[term]
        text = shown[number - 1] if shown and number <= len(shown) else None
        # "large language model" is shown when the screen says LLM.
        initials = ''.join(word[0] for word in term.split()).upper() if ' ' in term else None
        on_screen = re.search(rf'\b{term}s?\b', text or '') if term.isupper() else (
            MENTIONS[term].search(text or '') or initials and re.search(rf'\b{initials}s?\b', text or ''))
        if text is not None and not on_screen:
            issues.append(_issue('info', f'{_shown(term)} is introduced here, but nothing on screen is labelled with it. '
                                         'Add a label so viewers can see what is being described.', number, sentence))
    # Numbers in a worked example are where beginners get lost: what is said should be seen.
    for number, sentences in enumerate(scenes, 1):
        text = shown[number - 1] if shown and number <= len(shown) else None
        missing = unshown_numbers(sentences, text) if text is not None else []
        if missing:
            listed = ', '.join(f'{m:,}' if isinstance(m, int) else str(m) for m in missing[:4])
            issues.append(_issue('info', f'Spoken but not shown: {listed}. Put the number{"s" if len(missing) > 1 else ""} on screen '
                                         '(a label, table or counter) so viewers can follow the example.', number,
                                 next((s for s in sentences if numbers(s, spoken=True)), None)))
    explained = [t for t, (number, _) in first_use.items()
                 if t in first_definition and first_definition[t][0] <= number + 1 or number == 1 and t in topic_terms]
    order = {'warning': 0, 'info': 1}
    issues.sort(key=lambda row: (order[row['level']], row['scene']))
    return issues, {'introduced': list(first_use), 'definitions': {t: sentence for t, (_, sentence) in first_definition.items()}, 'terms': len(first_use), 'explained': len(explained), 'unexplained': [t for t in first_use if t not in explained]}


_TAUGHT, _REVIEWS = {}, {}


def taught(store, project_ids):
    """Terms the given episodes already used, kept per project revision."""
    known = set()
    for pid in project_ids:
        try:
            project = store.load(pid)
        except (OSError, ValueError):
            continue
        key = (pid, project.get('revision'))
        if key not in _TAUGHT:
            _TAUGHT[key] = terms_in((s['narration'] for s in (project.get('document') or {}).get('scenes', [])), project.get('topic') or '')
        known |= _TAUGHT[key]
    return known


def for_project(store, workspace, project):
    """Clarity of a project's script; a series' earlier episodes count as already taught."""
    from backend.services.director import sentences
    from backend.services.run_state import fingerprint
    document = project.get('document') or {}
    episodes = (workspace or {}).get('episodes') or []
    earlier = episodes[:episodes.index(project['id'])] if project['id'] in episodes else []
    known = taught(store, earlier)
    key = (fingerprint(document), tuple(sorted(known)))
    if key not in _REVIEWS:
        if len(_REVIEWS) >= 64:
            _REVIEWS.pop(next(iter(_REVIEWS)))
        scenes = document.get('scenes', [])
        issues, summary = review([sentences(s['narration']) for s in scenes], document.get('topic') or project.get('topic') or '', known,
                                 [canvas_text(s['visual']['canvas']) if s.get('visual', {}).get('canvas') else None for s in scenes])
        from backend.services.visual_clarity import issues as visual_issues
        for number, scene in enumerate(scenes, 1):
            if scene.get('visual', {}).get('canvas'):
                issues = issues + visual_issues(scene['visual']['canvas'], sentences(scene['narration']), number)
        _REVIEWS[key] = {'issues': issues, **summary, 'series_terms': len(known)}
    return _REVIEWS[key]
