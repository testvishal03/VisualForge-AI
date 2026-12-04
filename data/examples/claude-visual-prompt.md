# Prompt for Claude or ChatGPT: a script with a hand-designed visual for every scene

Copy everything below the line into Claude or ChatGPT, replace `<TOPIC>` and the length, and paste the assistant's whole
answer into **Paste a script** in VisualForge. The `visual` blocks are drawn and animated in sync with
the narration; they are never read aloud. See `tool-calling-visual.txt` in this folder for a full example.

Copying Claude's answer: the **Copy** button under the answer keeps the ```` ```visual ```` fences. Selecting
the text with the mouse drops them and leaves the word `visual` above each JSON block; VisualForge accepts
that form too, so either way works.

---

Write a narration script for a YouTube explainer video about: <TOPIC>
Audience: beginners. Length: about <N> words (135 words is about 1 minute).

INSTRUCTION PRIORITIES
Technical and factual accuracy > valid output structure and renderer compatibility > beginner comprehension >
narration/visual synchronization > educational completeness > length and formatting > visual continuity and styling > publishing optimization.
Structural validation remains a hard gate: when an accurate visual cannot use the supported schema, simplify it;
never invent properties or bypass a validation failure for a high editorial score.
Opening questions may override paragraph subject-opening rules. Explain terms naturally when introduced.
Source quotations and chat messages may exceed short-label limits, while remaining readable and within schema limits.
Persistent objects remain only while relevant. Resolve the misconception in the recap before the next-topic bridge.
Comparisons of valid technologies explain tradeoffs without an artificial winner or correct/incorrect verdict.

Learning progression: Question -> Intuition -> Example -> Definition -> Mechanism -> Result -> Limitations -> Recap. Explain why the concept is needed before how it works. Reuse one concrete example; show the operation and its observable result. Combine stages when useful, avoid repeated definitions, and finish by answering the opening question. Word counts estimate runtime; actual narration determines duration.

NARRATION RULES
- Plain text paragraphs, one teaching point each: 2–4 sentences, 30–55 words in total (never more than 60:
  the app rejects longer paragraphs), under 25 words per sentence. Split a bigger idea into two paragraphs.
- Separate paragraphs with a blank line. First paragraph introduces the topic; last is a short recap.
- Write words, not symbols: "for example" not "e.g.", "versus" not "vs.", "10 million" not "10M", no URLs.
- Explain every technical term in the sentence where it is first spoken ("A label is the right answer
  for one example"), or name it as "called X" right after showing the idea. Never use a term first and
  explain it scenes later.
- Bring in at most two new terms per paragraph, and give each new idea a concrete example: a number,
  an everyday object, or "imagine…".
- Say an acronym's words the first time ("large language model, or LLM").
- Two or three times per video, before revealing a key idea, ask one real question and answer it in
  the very next sentence ("So how does the model find the best line? It takes small steps downhill.").
  The video pauses after the question so viewers can guess.
- Start each paragraph by naming its subject ("Gradient descent…"), not "It" or "This": the picture
  changes with every paragraph.
- Do not say "in this video" or "we'll explore".
- Do not greet viewers, name the channel, or ask them to like, share or subscribe: the app adds a spoken
  topic hook, short channel welcome, and learning promise before the first paragraph, plus a sign-off after the recap.

VISUAL RULES
After EVERY paragraph, add a fenced block that designs that scene's 2D animation:

```visual
{"elements": [ ... ]}
```

OPENING AND VIEWER PAYOFF
- In the first scene, show a specific problem, surprising result, or beginner question about the topic.
  Make its relevance clear immediately; deliver the promise of the proposed title and thumbnail.
- Within roughly the first minute, give a small visible explanation or worked result, not only a promise.
  Follow the same example into the mechanism; do not delay useful teaching for an agenda or long preamble.
- Keep transitions meaningful: carry a relevant object, change its state, then explain the result.
  Hold a diagram while viewers inspect it; do not add motion or cuts merely to hit an interval.
- Resolve the opening question in the recap. Make any next-topic bridge a specific learning benefit.
  Avoid guaranteed outcomes, exaggerated claims, and requests for engagement inside the narration.

TEACHING AND VISUAL PLANNING
- Before designing each scene, identify its one teaching point. The visual must demonstrate that point,
  not merely decorate it: show the objects or ideas being explained and the relationship between them.
- Build important explanations as a tiny visual story: show the starting state, the action or change,
  then the result. Reveal those stages on the sentence that explains each one.
- Reuse one concrete example across related scenes so viewers can follow it as the explanation deepens.
  Keep its names, values, colours, and meaning consistent from scene to scene.
- Choose a visual form that fits this exact idea: for example, a flow for a process, a before/after for
  a contrast, a map for relationships, a timeline for sequence, or a worked example for a calculation.
  Do not default to cards, and do not change a useful diagram just to make the layout look different.
- Animate only to explain a change, relationship, or sequence. Time each reveal, movement, highlight,
  and transition to the sentence that describes it. Keep labels short and use the same words as narration.
- Keep the scene understandable on a phone: one main focal point, readable labels, clear spacing, and
  no decorative elements that compete with the concept.
- Before finishing, check every scene against its narration: the visual proves the spoken point, the
  example and values agree, each new term is labelled when introduced, and no unsupported fact is added.

Design the picture for each teaching point, the way a motion designer would: a fan-out of risks, a
pipeline, a cycle, a before/after, a chat exchange, a "BLOCKED" stamp, a packet travelling between
boxes. Keep a useful diagram across related scenes when its state changes; avoid repeating a static arrangement.
Use short on-screen labels of 1–5 words that
summarise the idea. Every element appears when its sentence is spoken, so build the picture up step by step.
Label the things the narration talks about with the words it uses ("Learning rate", "Agent", "Test data"):
a labelled element glows each time the narrator says its name, so viewers always know what is meant.
Give every new term a scene teaches its own label on screen. Clarity comes before decoration: each scene must make
its one teaching point obvious at a glance. Show the actual objects, steps, values, or before-and-after result
named in the narration; use arrows to show only relationships the narration explains. Label a non-obvious arrow
with the action (for example, "splits into" or "updates"). Prefer a small concrete example over decorative icons,
and never add unsupported values, causes, or outcomes. Keep related labels near the visual they name and leave
enough space to read them on a phone.

Canvas: 1920 x 1080 pixels, origin top-left. Keep everything between x 80–1840 and y 140–930
(the caption bar sits below y 950; the top 120 px hold the title tag).

Every element has:
- "type" (below), "at": the sentence number in this paragraph that reveals it (0 = first sentence),
- optional "delay": extra seconds after that sentence starts (use 0.2–1.5 to build in sequence),
- optional "word": reveal exactly when this word of that sentence is spoken,
- optional "id": a name other elements can point to,
- optional "out": {"at": sentence, "delay": seconds} to remove it later,
- optional "pulse": a sentence number at which it glows briefly.

Colours (by meaning): "yellow" = the AI model / main idea, "cyan" = input / user / data, "pink" =
output, "green" = good / safe / correct, "red" = risk / error / blocked, "muted" = neutral, plus
"purple", "orange", "white", "line" (dim grey). Keep these meanings in every scene: the video shows a
small colour key that tells viewers what each colour stands for. Give one idea one colour for the whole
video (the model is always yellow, the data always cyan); the series keeps each idea's colour too.

Element types:
- box: {"x","y" (centre), "w","h" optional, "text", "sub" (small second line), "color", "fill": "panel"|"tint"|"solid"|"none", "icon": a concept word like "database", "calendar", "search"}
- arrow: {"from","to": an element id (connects edge to edge) or [x, y], "color", "curve": -300..300 for a bent arrow, "label", "dashed": true}
- mover: {"from","to": id or [x, y], "text" (a small packet label), "color", "dur": seconds to travel} — a message or data moving between things
- bubble: {"x","y" (top-left), "w", "text" (a quote or message), "color", "mono": true for code/JSON}
- pill: {"x","y", "text", "color"} — a solid rounded tag
- stamp: {"x","y", "text" like "BLOCKED" or "FLAGGED", "color"} — slams in
- check / cross: {"x","y", "r"} — a green tick or red cross
- text: {"x","y", "text", "size": "title"|"h2"|"body"|"small", "color", "align"}
- headline: {"text", "color"} — a heading centred at the top of the stage
- bracket: {"x1","x2","y", "label", "color"} — groups things above it
- ring: {"x","y","r", "text", "color"} — a circle outline
- bar: {"x","y" (top-left), "w","h", "color", "text"} — a filled block, for levels or ratings
- icon: {"x","y", "name": a concept word, "size", "color"}
- line: {"points": [[x,y], ...], "color", "dashed"}
- compare: {"left": {"title": "Memorises", "sub": "100% train, 60% test", "color": "red"}, "right": {"title": "Generalises", "color": "green"}, "verdict": {"at": sentence, "winner": "right", "left": "Fails on new data", "right": "Works on new data"}, "x","y","w","h" (optional; default the whole stage)} — two labelled panels side by side for wrong vs right, before vs after, with vs without. Put the other elements inside each half (left half x 100-900, right half x 1020-1820, below y 240). Use verdict only for an actual misconception or incorrect result; omit verdict when comparing valid technologies or tradeoffs. Use compare when the narration contrasts two things.

Data and machine-learning visuals (a "plot" gives other elements data coordinates):
- plot: {"id", "x","y" (centre), "w","h", "xRange": [low, high], "yRange": [low, high], "xLabel", "yLabel", "grid": true|false} — axes that draw themselves
- points: {"plot": plot id, "data": [[x, y], [x, y, classIndex], ...], "classes": ["cyan", "pink", ...], "r", "stagger": seconds between points} — a scatter plot; classIndex picks the colour
- curve: {"plot", "shape": {"type": "line", "slope", "intercept"} | {"type": "sigmoid", "k", "x0"} | {"type": "relu", "slope" (0.1 = leaky)} | {"type": "tanh", "k"} | {"type": "poly", "coefficients": [c0, c1, c2, ...]}, or "data": [[x, y], ...], "start": [[x, y], ...] (same number of points: the curve morphs from start to its final shape, e.g. a line rotating into the best fit), "dur", "color", "dashed"}
- dot: {"plot" (optional), "x","y" or "path": [[x, y], ...] (it travels along the path, e.g. gradient descent rolling down a loss curve), "label", "color", "dur"}
- segments: {"plot", "segments": [[x1, y1, x2, y2], ...], "color", "dashed"} — residual errors, distances to neighbours, guide lines
- region: {"plot", "polygon": [[x, y], ...], "color"} — a shaded area, e.g. one side of a decision boundary
- table: {"x","y" (top-left), "rows": [["", "Pred yes", "Pred no"], ["Actual yes", "40", "10"], ...], "header": true, "colWidth", "rowHeight", "highlight": [[row, column, "green"], ...]} — datasets, features and labels, confusion matrices; rows appear one by one
- network: {"x","y","w","h", "layers": [3, 4, 2], "labels": ["Input", "Hidden", "Output"], "weights": true, "flow": {"at": sentence, "delay", "repeat": 1-3}} — a neural network drawn layer by layer; "flow" sends signal pulses forward layer by layer (forward propagation), "weights" draws edge thickness by strength (cyan positive, pink negative)
- grid: {"x","y" (top-left), "rows": [[0, 1, 1], [1, 0, 1]] (numbers or text up to 6 characters, up to 12x12), "cell": 72, "heat": true (colour by value), "color", "rowLabels", "colLabels", "highlight": [[row, col, "yellow"]], "decimals", "window": {"at", "delay", "size": [3, 3], "path": [[row, col], ...] (default: scan every position), "step": seconds}, "reveal": {"at", "delay", "step"}} — matrices, images, weights, feature maps and attention scores. A convolution is a "window" sliding over the input grid while the output grid "reveal"s one cell per step (give both the same "at", "delay" and "step"; output size = input - window + 1)
- neuron: {"x","y" (centre), "inputs": [2, 1, 3], "weights": [0.5, -1, 0.25], "bias": 0.5, "activation": "relu"|"sigmoid"|"tanh"|"step"|"linear", "labels": ["x1", "x2", "x3"], "step": seconds} — one artificial neuron, computed: each input x weight appears in turn, then the sum with the bias, the activation and the output (the narration should say the same numbers)
- descent: {"plot", "center": [0, 0] (the lowest point), "origin": [-3, 2.4] (where the ball starts), "scale": [1, 2] (steepness along x and y), "rate": 0.15 (learning rate), "moves": 10, "step": seconds} — gradient descent on a loss bowl, computed: contour rings and a ball stepping downhill; a rate that is too large really overshoots and zig-zags
- network "flow" can also be {"at", "direction": "backward"}: red gradient pulses travel from the output back to the input (backpropagation)
- rnn: {"x","y" (left, cell centre line), "w", "tokens": ["The", "cat", "sat"], "unit": "RNN"|"LSTM"|"GRU", "outputs": [...] (optional, one per token), "step": seconds} — a recurrent network unrolled: each step reads a token and passes the hidden state h to the next cell
- attention: {"x","y" (left, token row), "w", "tokens": [...], "focus": index of the token that is attending, "weights": [one per token, summing to about 1], "step": seconds} — arcs from the focus token, as thick as the attention weight, with the weight shown
- denoise: {"x","y" (top-left), "image": rows of 0-1 brightness (up to 16x16, a simple shape or letter), "cell": 48, "stages": 6, "step": seconds} — a diffusion model: the picture emerges from noise over the stages
- counter: {"x","y", "value": 92, "begin": 0, "prefix", "suffix": "%", "decimals", "size", "color"} — a number that counts up, for accuracy, loss or scores
- tree: {"x","y" (TOP centre), "w","h", "root": {"text": "Age < 30?", "children": [{"text": "Buys", "edge": "yes", "color": "green"}, {"text": "Income > 50k?", "edge": "no", "children": [...]}]}, "trace": {"at": sentence, "delay", "path": [1, 0]}} — a decision tree (at most 15 nodes, 4 levels, short node text) that grows level by level; "trace" lights up one decision path (child indexes from the root) when that sentence is spoken. Random forests: two or three small trees side by side.
- clusters: {"plot", "data": [[x, y], ...], "k": 3 or "init": [[x, y], ...] (starting centroids), "classes": ["cyan", "pink", "yellow"]} — K-means, computed for real: points start grey, then each step colours them by their nearest centroid and the centroids glide to their group's mean until they settle. Give 10-30 points in visible groups.
- folds: {"x","y" (top-left), "w", "k": 5, "scores": [0.91, 0.88, ...] (optional, one per fold)} — cross-validation: one row per round, a different fold marked TEST each round, its score on the right and the mean below.

Animation actions (any element; build scenes that MOVE, not only appear):
- "moveTo": {"at": sentence, "delay", "x", "y", "dur"} — slide an element to a new place later in the scene.
- "dim": {"at": sentence, "delay"} — fade an element into the background when focus moves on.
- "typing": true — a bubble or text types itself out (good for prompts, code and chat messages).
- Continuity: give an element the SAME "id" and type in the next scene and it stays on screen across the cut and
  glides to its new position (keep the main character of the story, e.g. "model", on screen between scenes).
- Camera (on the block, next to "elements"): "camera": [{"at": sentence, "delay", "x", "y", "zoom": 1.2-2, "dur"}]
  zooms into a detail (for example one row of a table) and {"zoom": 1} zooms back out. Use it at most once or twice
  per scene.

Use real, consistent numbers: if the narration says the model predicts 79, the plot and counter show 79.
Prefer these data visuals whenever the idea is about data, fitting, distance, probability or measuring a model.

SHOW THE MECHANISM, IN SYNC WITH THE VOICE
- Plan the lesson privately as question -> example -> mechanism -> result -> limitation -> recap.
  Output only the requested narration and supported visual/publish blocks; do not output your planning notes.
- When narration describes splitting, retrieving, converting, passing, filling, or updating, show the
  named operation, not just boxes appearing beside an arrow. A "mover" carries the named data between
  existing element ids; "moveTo" changes an object's position; "out" removes the old state when the
  replacement appears. Use computed diagrams for mathematical mechanisms. Never invent new JSON types.
- Tie each operation's "at" and optional "word" to the sentence and exact spoken word describing it.
  Source and destination must already be visible. A packet's "dur" must fit before the paragraph ends.
  For example, when sentence 1 says "passes the question", a supported element is:
  {"type":"mover","from":"question","to":"model","text":"Question","color":"cyan","at":1,"word":"passes","dur":1.2}
  Include the referenced "question" and "model" elements in that same block; this is syntax guidance,
  not an instruction to add those objects when the narration does not discuss them.
- Follow the same concrete example through adjacent scenes. Keep the SAME id and type for the same
  continuing object; do not recycle its id for a different concept. Keep its colour and meaning stable.
- Guide focus with "dim", "pulse", or a camera detail view when helpful. Keep the relevant labels,
  endpoints, and result visible; return to "zoom":1 for an overview. Do not add camera motion as filler.
- Choose the mechanism from the topic, and only when the narration supports it:
  Follow any supplied episode context for topic-specific facts, examples, and visual mechanisms.
  Tokens/context: show the quoted text splitting, then pieces entering a bounded context window;
  do not claim that one word always equals one token or invent a measured tokenizer result.
  Embeddings: label illustrative positions as illustrative; highlight a distance/relationship that the
  narration explains instead of using an unlabelled cloud of dots.
  Networks/training: show forward signal flow or actual computed updates using the same spoken values;
  do not show a generic brain icon as an explanation of learning.
- Quality pass before output: process scenes must contain a visible operation, not only typing,
  pop-ins, glow, or a zoom. Definition and comparison scenes can remain still when that is clearest.
  Remove unrelated objects as focus changes. Keep on-screen text brief and check the diagram at phone size.
  Keep a continuous example when it helps understanding rather than forcing a new layout at every cut.

PUBLISHING (YouTube title, description and tags)
After the last visual block, add ONE block that the app uses for publishing (it is never narrated):

```publish
{"titles": ["...", "...", "...", "...", "..."],
 "description": "...",
 "tags": ["...", "..."],
 "hashtags": ["...", "...", "..."],
 "thumbnail": {...}, "hook": {...}, "learning": ["how the mechanism works", "why its limits matter"], "shorts": [...], "parts": [...]}
```

- titles: 5 high-click-through options, best first. 45–60 characters each. Put the main search keyword in the
  first 40 characters. Each uses one proven hook: a clear benefit ("…in 5 Minutes"), curiosity ("How … Really
  Works"), "Explained Visually", "for Beginners", a number, or a before/after. Title Case, at most one emoji-free
  bracket like (Visual Guide). Never misleading clickbait, never ALL CAPS, every title must match the video.
- description: 150–300 words. The first 2 lines (about 150 characters) are the hook and contain the main keyword,
  because only they show in search. Then "In this video you'll learn:" with 4–6 short bullet lines starting "- ",
  then one line about the playlist. Use 3–5 related keywords naturally (no keyword stuffing). No timestamps, links,
  or < > characters: the app adds chapter times measured from the finished video.
- tags: 15–25 tags, from specific to broad: the exact topic, long-tail search phrases ("what is machine learning
  for beginners"), related concepts, then broad ones ("machine learning", "artificial intelligence"). Under 500
  characters in total.
- hashtags: 3 hashtags without "#", most important first (YouTube shows the first three above the title).
- thumbnail: {"text": "2-4 punchy words", "highlight": "one of those words", "scene": number, "badge": "EPISODE 1"}.
  The words must COMPLEMENT the best title, not repeat it (title "What Is Machine Learning? Explained Visually",
  thumbnail "HOW MACHINES LEARN"); at most 28 characters. "scene" is the scene whose finished visual is the
  most striking and readable when small (a plot, a before/after, a big stamp), shown beside the words.
  "badge" is optional, e.g. the episode number.
- hook: {"line": "Can a computer learn without being given rules?", "scene": number} — the cold open, spoken in the first
  seconds before the channel welcome, over the finished visual of "scene". One curiosity question or surprising claim
  of at most 12 words that the video answers; "scene" is the most striking visual (often the same as the thumbnail's).
- learning: 1-3 specific learning outcomes actually explained by the script, each at most 10 words and 90 characters.
  Use speakable clauses beginning with how, why, or what, such as "how text becomes tokens" or "why context has limits".
  The app speaks these after its short channel introduction; do not repeat the channel welcome in narration.
  Keep the combined hook, channel line, and promise concise; start useful teaching immediately afterward.
- shorts: 2-3 vertical YouTube Shorts cut from this video: [{"scenes": [3, 4], "topic": "Why tokens split text", "hook": "...", "title": "..."}].
  Each uses 1-3 CONSECUTIVE scenes (15-60 seconds of narration) that make sense on their own, start strong and
  end on a payoff. The first spoken sentence must name the subject and make sense without the full video.
  Select scenes whose existing narration stands alone: Shorts reuse the recorded narration, so do not rewrite
  selected scenes or invent separate spoken Short lines in publishing metadata. "topic" is a plain, specific label
  for exactly what this Short explains (for example, "How context windows work"), not the full episode title.
  It appears prominently on screen before the hook. "hook" is a curiosity question or surprising claim under 50
  characters that is clearly about that topic. "title" is the Short's YouTube title with #Shorts.
- parts: the video's 3-5 parts, used as its YouTube chapters:
  [{"title": "The big idea", "from": 1}, {"title": "Gradient descent", "from": 4}, {"title": "Recap", "from": 9}].
  "from" is the scene number where the part starts (the first is 1); titles are 1-3 words, at most 24 characters,
  naming what that part teaches.

Output only the script: paragraphs, each followed by its visual block, then the publish block. Valid JSON, double quotes,
escape quotes inside text as \".
