"""Playlist presets: each series' topic sequence and the visual language its episodes share.

The guide goes into every episode's Claude prompt, so episode 9 looks like episode 1: the same
colours mean the same things and the same idea is always drawn with the same kind of picture.
"""

GENERAL_GUIDE = """- Keep the visual language identical across episodes: yellow = the model or main idea, cyan = data and inputs,
  pink = outputs and predictions, green = correct or good, red = errors and risks. Reuse the same kind of
  picture for the same idea in every episode (for example, data is always points on a plot)."""

PRESETS = {
    'generative-ai': {
        'name': 'Generative AI Visualized',
        'topics': ['What is Generative AI?', 'How Large Language Models Work', 'Tokens and Context Windows', 'Embeddings',
                   'Vector Databases', 'RAG', 'Prompt Engineering', 'Fine-Tuning', 'Tool Calling', 'AI Agents', 'MCP',
                   'Multimodal AI', 'Guardrails and AI Safety', 'Build a RAG Application', 'Build an AI Agent'],
        'guide': """- Keep the visual language identical across episodes: yellow = the AI model, cyan = the user's input, prompts and
  documents, pink = what the model generates, purple = tools and outside systems, green = safe, grounded or correct,
  red = hallucination, risk or blocked.
- The model (the LLM) is always a yellow "box" with id "model" and icon "brain"; keep it on screen across scenes with the
  same id so it stays the main character of the story.
- Text becomes tokens as a row of small "pill" elements, one per token (show that a long word can split into two).
  Next-token prediction is a few "bar" elements, one per candidate word with its probability as the label; the chosen
  one pulses. A context window is a "bracket" over the tokens that fit (or a "grid" with a sliding "window").
- Prompts and chat replies are "bubble" elements with "typing": true: cyan for the user, pink for the model; code and
  JSON use "mono": true.
- Embeddings are "points" on a plot where similar meanings sit close ("cat" next to "kitten", far from "car"); a
  vector database search is a cyan query point with arrows to its nearest neighbours.
- RAG is always the same left-to-right pipeline: documents, chunks, embeddings, vector database, retrieved chunks,
  prompt, model, answer; "mover" packets carry the data along it.
- Tool calling is a round trip: the model sends a "mono" bubble request to a purple tool "box", and a "mover" brings the
  result back. An agent is a loop of arrows around the model: plan, act with a tool, observe, repeat.
- MCP is one app in the middle with a standard plug (a box) to each tool and data source. Guardrails are checks before
  and after the model; risky content gets a red "BLOCKED" stamp.
- Contrasts (RAG versus fine-tuning, prompt versus fine-tune, model versus agent) use a "compare" element with a
  verdict; image generation uses "denoise"; attention between tokens uses "attention".""",
    },
    'machine-learning': {
        'name': 'Machine Learning',
        'topics': ['What is Machine Learning?', 'AI vs ML vs Deep Learning', 'Supervised Learning', 'Unsupervised Learning',
                   'Reinforcement Learning', 'Features and Labels', 'Training vs Testing Data', 'Overfitting and Underfitting',
                   'Linear Regression', 'Logistic Regression', 'Decision Trees', 'Random Forest', 'K-Nearest Neighbors',
                   'K-Means Clustering', 'Model Evaluation', 'Accuracy, Precision, Recall, F1', 'Confusion Matrix',
                   'Cross Validation', 'Feature Engineering', 'End-to-End ML Project'],
        'guide': GENERAL_GUIDE + """
- Contrasts (supervised vs unsupervised, overfit vs good fit, training vs test) use a "compare" element with a verdict.
- Data is points on a plot; a fitted model is a curve; datasets are tables; decision trees use "tree", K-means "clusters",
  cross-validation "folds"; accuracy and scores are counters.""",
    },
    'deep-learning': {
        'name': 'Deep Learning Visualized',
        'topics': ['What is Deep Learning?', 'The Artificial Neuron', 'Activation Functions', 'Layers and Neural Networks',
                   'Forward Propagation', 'Loss Functions', 'Gradient Descent', 'Backpropagation', 'Learning Rate and Optimizers',
                   'Overfitting, Dropout and Regularization', 'Batch Normalization', 'Convolutional Neural Networks',
                   'Convolution and Pooling', 'Recurrent Neural Networks', 'LSTMs and GRUs', 'Word Embeddings',
                   'Attention Mechanism', 'Transformers', 'Transfer Learning', 'Generative Models: GANs and Diffusion'],
        'guide': """- Keep the visual language identical across episodes: cyan = inputs and data, yellow = signals flowing forward and the
  idea in focus, pink = outputs and predictions, purple = weights and parameters, red = loss and error, green = correct.
- A neural network is always a "network" element; when the narration says data flows forward, give it "flow" so pulses
  travel layer by layer, and "weights": true when weights are the point (thickness = strength, cyan positive, pink negative).
- One neuron is a "neuron" element (it computes inputs x weights + bias and the activation itself); gradient descent is a
  "descent" element on a plot; backpropagation is a network with "flow": {"direction": "backward"} after a forward flow.
- RNNs and LSTMs are an "rnn" element; attention is an "attention" element for one token (plus a heatmap "grid" for all
  tokens); diffusion is a "denoise" element.
- A neuron is always the same picture: input rings on the left, arrows labelled with weights into one yellow box
  ("sum + bias"), then an activation box, then the output ring on the right.
- Activation functions are curves on a plot: {"type": "relu"}, {"type": "relu", "slope": 0.1} (leaky), {"type": "sigmoid"},
  {"type": "tanh"}.
- Matrices, images, weights, feature maps and attention scores are "grid" elements ("heat": true colours by value). A
  convolution is a 3x3 "window" sliding over an input grid while the output grid next to it "reveal"s one cell per step
  (same "at", "delay" and "step" on both). Attention is a grid with "rowLabels" and "colLabels" (the tokens).
- Loss is a red curve falling over epochs on a plot; gradient descent is a "dot" with a "path" rolling down a loss curve.
- Sequences (RNN, LSTM, transformer tokens) are rows of boxes left to right with a "mover" carrying the hidden state.
- Use real, consistent numbers: if a cell shows 0.8 and a weight 0.5, the product shown is 0.4.""",
    },
}


def guide(key):
    return PRESETS.get(key, {}).get('guide', GENERAL_GUIDE)


# What beginners commonly get wrong about each episode's topic: "they think X; the truth is Y". Used for
# the episode's Claude prompt when the workspace's own Viewer questions say nothing about that topic.
CONFUSIONS = {
    'machine-learning': {
        'Supervised Learning': 'Many beginners think the model is told the rule; the truth is it only sees examples with answers (labels) and works out the rule itself.',
        'Unsupervised Learning': 'Many beginners cannot see how a model learns without answers; the truth is it finds structure (groups, patterns) in the data itself, and a person decides what the groups mean.',
        'Training vs Testing Data': 'Many beginners test a model on the data it trained on; the truth is that only unseen test data shows whether it learned the pattern or memorised the examples.',
        'Overfitting and Underfitting': 'Many beginners think higher training accuracy is always better; the truth is a perfect training score can mean the model memorised the data and fails on new data.',
        'Linear Regression': 'Many beginners think "regression" means going backwards; the truth is it fits a line that predicts a number, made less wrong step by step.',
        'Logistic Regression': 'Many beginners think it predicts numbers because it is called regression; the truth is it predicts a probability between 0 and 1, then a yes or no answer.',
        'Decision Trees': 'Many beginners think the computer reasons like a human; the truth is it just asks the yes or no question that splits the data best, again and again.',
        'Random Forest': 'Many beginners think more trees just repeat the same tree; the truth is each tree sees different data and the vote cancels out individual mistakes.',
        'K-Nearest Neighbors': 'Many beginners think the model learns rules while training; the truth is it learns nothing in advance and compares each new point with its closest neighbours.',
        'K-Means Clustering': 'Many beginners think K-means needs labels; the truth is it finds groups with no labels at all, and the person chooses K.',
        'Model Evaluation': 'Many beginners judge a model by one number; the truth is the right measure depends on which mistakes are costly.',
        'Accuracy, Precision, Recall, F1': 'Many beginners think 95% accuracy means a great model; the truth is that if 95% of patients are healthy, a model that always says "healthy" scores 95% and finds no one who is sick.',
        'Confusion Matrix': 'Many beginners think it is something confusing; the truth is it is a 2 by 2 table counting right and wrong answers by type.',
        'Cross Validation': 'Many beginners trust one train and test split; the truth is one lucky split can mislead, and several rounds give an honest average.',
        'Feature Engineering': 'Many beginners think a better algorithm matters most; the truth is better inputs often improve a model more than a fancier model does.',
    },
    'generative-ai': {
        'What is Generative AI?': 'Many beginners think generative AI looks answers up in a database; the truth is it creates new text or images by predicting likely next pieces from patterns it learned.',
        'How Large Language Models Work': 'Many beginners think a large language model understands like a person or searches the internet; the truth is it predicts the next token from patterns in its training text, and only sees the web if a tool fetches it.',
        'Tokens and Context Windows': 'Many beginners think tokens are whole words and the model remembers everything; the truth is tokens are often pieces of words, and anything outside the context window is simply not seen.',
        'Embeddings': 'Many beginners think an embedding stores the words themselves; the truth is it is a list of numbers, and texts with similar meaning get numbers that sit close together.',
        'Vector Databases': 'Many beginners think a vector database is keyword search; the truth is it finds text by meaning, returning the stored vectors nearest to the question.',
        'RAG': 'Many beginners think RAG retrains the model on their documents; the truth is nothing is retrained: the most relevant passages are found at question time and added to the prompt.',
        'Prompt Engineering': 'Many beginners think prompting is about magic words; the truth is clear instructions, the right context, an example and the wanted format do the work.',
        'Fine-Tuning': 'Many beginners think fine-tuning is the best way to teach new facts; the truth is it mostly changes style and behaviour, while RAG is better for fresh or private facts.',
        'Tool Calling': 'Many beginners think the model runs the tool itself; the truth is it only writes a structured request, and the app runs the tool and hands back the result.',
        'AI Agents': 'Many beginners think an agent is a different, smarter model; the truth is it is a loop around an ordinary model: plan, use a tool, look at the result, repeat until the goal is met.',
        'MCP': 'Many beginners think MCP is a new AI model; the truth is it is a standard way for AI apps to plug into tools and data, like one shape of plug for every device.',
        'Multimodal AI': 'Many beginners think the model sees pictures the way we do; the truth is images and sound are turned into tokens or embeddings and processed together with the text.',
        'Guardrails and AI Safety': 'Many beginners think a safe model needs nothing around it; the truth is guardrails check what goes in and what comes out, and block or fix risky content.',
        'Build a RAG Application': 'Many beginners think they must train their own model to use their documents; the truth is a RAG app reuses an existing model and only adds search over their documents.',
        'Build an AI Agent': 'Many beginners think an agent can be trusted to act freely; the truth is a useful agent has a clear goal, a few safe tools and limits on what it may do.',
    },
    'deep-learning': {
        'The Artificial Neuron': 'Many beginners think an artificial neuron is like a brain cell that thinks; the truth is it multiplies inputs by weights, adds them up and applies one simple function.',
        'Activation Functions': 'Many beginners think activation functions are optional decoration; the truth is without them, any number of layers collapses into one straight line.',
        'Gradient Descent': 'Many beginners think the model searches every possible answer; the truth is it only looks at the slope where it stands and takes a small step downhill.',
        'Backpropagation': 'Many beginners think backpropagation is a different network; the truth is it is the same network run in reverse to share out the blame for the error.',
        'Learning Rate and Optimizers': 'Many beginners think a bigger learning rate learns faster; the truth is too big a step overshoots the minimum and never settles.',
        'Overfitting, Dropout and Regularization': 'Many beginners think switching neurons off (dropout) must hurt the model; the truth is it stops neurons relying on each other, so the model generalises better.',
        'Convolutional Neural Networks': 'Many beginners think a CNN looks at the whole image at once; the truth is small filters slide across it, finding edges first and shapes later.',
        'Recurrent Neural Networks': 'Many beginners think an RNN reads the whole sentence at once; the truth is it reads one word at a time and carries a memory forward.',
        'Attention Mechanism': 'Many beginners think attention means the model is aware or focused like a person; the truth is it is a set of weights deciding how much each word uses every other word.',
        'Transformers': 'Many beginners think transformers read words in order like humans; the truth is they look at all words at once and use attention to relate them.',
        'Transfer Learning': 'Many beginners think every model must be trained from scratch; the truth is you can start from a model that already learned general features and fine-tune it.',
    },
}


def recognise(topics):
    """The preset a playlist was built from, recognised by its topics (for workspaces made before presets)."""
    mine = {t.strip().casefold() for t in topics or []}
    best = max(PRESETS, key=lambda key: len(mine & {t.casefold() for t in PRESETS[key]['topics']}))
    return best if len(mine & {t.casefold() for t in PRESETS[best]['topics']}) >= max(3, len(mine) // 2) else None


def viewer_confusions(topic, series=None, own=''):
    """The confusions to fix in this episode: the workspace's own lines for this topic, the series' built-in
    one, then lines for every episode. A line "Topic: text" belongs to that episode; other lines apply to all."""
    topic_key = (topic or '').strip().casefold()
    lines, specific = [], []
    for line in (own or '').splitlines():
        line = line.strip().lstrip('-•* ').strip()
        if not line:
            continue
        head, sep, rest = line.partition(':')
        if sep and head.strip().casefold() == topic_key:
            specific.append(rest.strip())
        elif sep and head.strip().casefold() in {t.casefold() for p in PRESETS.values() for t in p['topics']} | {topic_key}:
            continue  # meant for another episode of a playlist
        else:
            lines.append(line)
    # The built-in line says what the truth is; a viewer's own words (kept first) usually only say what confused them.
    built_in = next((text for name, text in CONFUSIONS.get(series or '', {}).items() if name.casefold() == topic_key), None)
    if built_in:
        specific.append(built_in)
    return specific + lines


def listing():
    """Presets for the studio's workspace dialog."""
    return [{'key': key, 'name': p['name'], 'topics': p['topics']} for key, p in PRESETS.items()]
