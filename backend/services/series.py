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
        'guide': GENERAL_GUIDE,
    },
    'machine-learning': {
        'name': 'Machine Learning',
        'topics': ['What is Machine Learning?', 'AI vs ML vs Deep Learning', 'Supervised Learning', 'Unsupervised Learning',
                   'Reinforcement Learning', 'Features and Labels', 'Training vs Testing Data', 'Overfitting and Underfitting',
                   'Linear Regression', 'Logistic Regression', 'Decision Trees', 'Random Forest', 'K-Nearest Neighbors',
                   'K-Means Clustering', 'Model Evaluation', 'Accuracy, Precision, Recall, F1', 'Confusion Matrix',
                   'Cross Validation', 'Feature Engineering', 'End-to-End ML Project'],
        'guide': GENERAL_GUIDE + """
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


def listing():
    """Presets for the studio's workspace dialog."""
    return [{'key': key, 'name': p['name'], 'topics': p['topics']} for key, p in PRESETS.items()]
