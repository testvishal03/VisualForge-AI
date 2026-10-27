"""Pronunciation dictionary: how the voice should say a written word.

Captions and on-screen text keep the written form ("ReLU"); only the text handed to the voice is
respelled ("rayloo"). Word timing phonemizes the respelling for its written word, so captions
stay in sync. Built-in entries fix machine-learning terms Kokoro reads wrongly; a workspace adds
its own entries or overrides these.
"""
import re

# Each respelling was checked against Kokoro's phonemizer (espeak en-us).
DEFAULTS = {
    'ReLU': 'rayloo',
    'sklearn': 'S K learn',
    'scikit-learn': 'sigh-kit learn',
    'Keras': 'kerras',
    'tanh': 'tanch',
    'GAN': 'gan',
    'GANs': 'gans',
    'Jupyter': 'Jupiter',
    'regex': 'regg-ex',
    'logit': 'lowjit',
    'logits': 'lowjits',
    'ONNX': 'onyx',
    'vs': 'versus',
    'LSTMs': 'L-S-T-Ems',
    'GELU': 'jee-loo',
    'CIFAR': 'sigh-far',
    'seq2seq': 'seek-to-seek',
    # Checked with the voice's phonemizer: without these it says "awk", "awz", "oop", "kly", "in-um"…
    'AUC': 'A-U-C',
    'ROC': 'R-O-C',
    'AWS': 'A-W-S',
    'OOP': 'O-O-P',
    'CLI': 'C-L-I',
    'CI/CD': 'C-I C-D',
    'enum': 'ee-num',
    'async': 'A-sink',
    'venv': 'vee env',
    'LLaMA': 'lahma',
    'Bayesian': 'bayzee-un',
    # Generative AI terms, checked mid-sentence (the voice reads "LoRA" as "low R-A", "RAG" as
    # "R-A-G", "FAISS" as "fay-iss", "PaLM" as "pah L-M"). CoT and MoE are left out: matching ignores
    # case, so "cot" and "Moe" would be spelled too; write "chain of thought", "mixture of experts".
    'LoRA': 'lora',
    'QLoRA': 'Q-lora',
    'RAG': 'rag',
    'FAISS': 'face',
    'ViT': 'vit',
    'PaLM': 'palm',
    'GloVe': 'glove',
    'RoPE': 'rope',
    'SwiGLU': 'swig-loo',
    'GGUF': 'G-G-U-F',
    'IDs': 'eye-deez',
}

MAX_ENTRIES = 200
WRITTEN = re.compile(r'[^\s]{1,40}')
SPOKEN = re.compile(r"[A-Za-z][A-Za-z' -]{0,79}")
# Punctuation around a word is kept as written; possessive 's stays after the respelling.
TOKEN = re.compile(r"^([\"'(\[“‘]*)(.*?)((?:['’]s)?[\"'),.:;!?\]”’]*)$")


def validate(entries):
    """A workspace dictionary: {written word: how to say it}, single written words only."""
    if entries is None:
        return {}
    if not isinstance(entries, dict) or len(entries) > MAX_ENTRIES:
        raise ValueError(f'Pronunciations must be up to {MAX_ENTRIES} entries of a word and how to say it.')
    clean = {}
    for written, spoken in entries.items():
        if not isinstance(written, str) or not WRITTEN.fullmatch(written.strip()):
            raise ValueError(f'Pronunciation "{written}": write one word or term without spaces (40 characters maximum).')
        if not isinstance(spoken, str) or not SPOKEN.fullmatch(spoken.strip()):
            raise ValueError(f'Pronunciation for "{written}": spell it with letters, spaces, hyphens and apostrophes (80 characters maximum).')
        clean[written.strip()] = re.sub(r'\s+', ' ', spoken.strip())
    return clean


def parse(text):
    """Dictionary lines as typed in the workspace form: `ReLU = ray loo`, one per line."""
    entries = {}
    for number, line in enumerate((text or '').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        if '=' not in line:
            raise ValueError(f'Pronunciation line {number}: write it as  word = how to say it')
        written, spoken = line.split('=', 1)
        entries[written.strip()] = spoken.strip()
    return validate(entries)


def effective(custom=None):
    """Built-in entries, then the workspace's own (which win). Matching ignores letter case."""
    merged = {}
    for written, spoken in {**DEFAULTS, **(custom or {})}.items():
        merged[written.casefold()] = spoken
    return merged


def say_word(word, lexicon):
    """One whitespace token as the voice should read it."""
    if not lexicon:
        return word
    lead, core, trail = TOKEN.match(word).groups()
    spoken = lexicon.get(core.casefold())
    return f'{lead}{spoken}{trail}' if spoken else word


def respell(text, lexicon):
    """Text for the voice: dictionary words replaced, whitespace and punctuation unchanged."""
    if not lexicon:
        return text
    return re.sub(r'\S+', lambda m: say_word(m[0], lexicon), text)


def used(text, lexicon):
    """The dictionary entries this text uses, as {written: spoken}, for the script check."""
    found = {}
    for word in (text or '').split():
        lead, core, trail = TOKEN.match(word).groups()
        if lexicon and core.casefold() in lexicon:
            found[core] = lexicon[core.casefold()]
    return found
