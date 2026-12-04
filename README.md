# VisualForge AI

Turn a topic, a script, or a Markdown page into a narrated, animated explainer video, entirely on your own computer. A local language model plans the visuals, a local Kokoro voice reads the narration, and Remotion renders the MP4 with word-synced captions and animations. No cloud services or paid APIs are used.

## Quick start

```powershell
cd "D:\Personal Project\VisualForge AI"
backend\.venv\Scripts\python.exe backend\scripts\review_app.py
```

Open **http://127.0.0.1:8765/**, click **New video**, then either describe an idea or use **Paste a script**. You can paste plain narration, notes, a Markdown page, or a production script with **Voiceover** sections; Markdown is converted to narration automatically. After rendering, the result screen offers the video, a thumbnail and a YouTube description. Try `data/examples/generative-ai-explained.txt` to see every explainer animation.

First-time setup (Python 3.12 environment, model downloads, `npm install`) is under *First-time setup (Windows)* below.

New videos in the studio use **script review → opening preview → full render**. Approve the script to
create a narrated, contiguous preview of roughly the first minute. It keeps complete scenes, so short
videos stay short and a scene may take the preview past one minute. Review the voice, visual timing,
and opening payoff; edit the narration or propose a replacement first-scene visual if needed. Then
choose **Approve opening & render full video**. A changed script, visual, voice, pronunciation dictionary,
theme, or renderer invalidates the approval. This does not mark the finished video accepted or advance
the playlist. Existing projects and unattended queues retain their previous workflow.

Default narrated intros use **topic hook → short channel introduction → learning promise**. The
topic illustration stays visible while the channel name appears; there is no separate full-screen
agenda interruption. Copied Claude/ChatGPT scripts can include `learning` in the publish block:
1–3 short outcomes beginning with “how”, “why”, or “what”, each at most 10 words. Older scripts use
their own scene headings and a topic-based hook. Custom intro scripts and disabled intro settings
remain supported. Generate an updated video to apply the new intro to an existing export.

**Owner's guide:** [docs/GUIDE.md](docs/GUIDE.md) covers making an episode step by step, every clarity feature and its setting, YouTube (including viewer retention), backups, the release check, and what to do when something goes wrong.

## Hand-designed scene visuals (best quality)

The studio's copied prompt now combines master teaching/rendering rules, series context, and topic
context. RAG's shared lesson configuration is `data/curriculum/rag.json`: it uses a clearly fictional
leave policy (20 annual days, 10 sick days, a 5-day carry-forward limit, and an 8-unused-day example).
The same facts feed local generation. The recommended scene sequence adapts to the requested length;
word counts estimate speech length, while actual audio determines the finished runtime.

For a separate production draft with validated scene checkpoints, run:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\production_script.py --generate --topic RAG --minutes 7 --output data\runs\rag-production\script.txt --report data\runs\rag-production\validation.json
```

CPU generation can be slow. Each scene is validated and saved separately; rerunning the same command
reuses accepted checkpoints. Existing output scripts are never overwritten. Inspect and approve a
completed script before importing it into the studio. This command does not publish or upload videos.

Validate a generated script, optionally using actual sentence timestamps from a completed render:

```powershell
backend\.venv\Scripts\python.exe backend\scripts\production_script.py --input data\runs\rag-production\script.txt --topic RAG --report data\runs\rag-production\review.json
```

Add `--measured-props data\editor\PROJECT_ID\draft-props.json` for measured timing, including pauses.
Add `--repair --output NEW_SCRIPT_PATH` to request bounded, isolated repairs from the installed model.
Only structurally valid repaired outputs are written; unresolved failures remain in the report.
Use `--compatibility` to retain legacy metadata/style limits. Strict production requires complete
paragraph/visual pairing and publishing metadata, validates scene references, cue words, geometry,
and animation timing, and never silently clamps an invalid sentence index. Parser capabilities
remain the source of truth. The production report separates deterministic findings from editorial
review; factual accuracy and teaching quality still require review, even when structural checks pass.

Script import and the studio quality review also show canvas animation warnings. Newly imported
complete production scripts opt into a measured timing gate before full rendering. Legacy projects
keep their compatibility behavior and show timing warnings. Audio changes invalidate the timing report.

Implementation map for the production workflow:

| Area | Files |
|---|---|
| Prompt layers and episode facts | `backend/services/prompt_context.py`, `backend/services/claude_prompt.py`, `backend/llm/prompts.py`, `data/curriculum/rag.json`, `data/examples/claude-visual-prompt.md` |
| Validation and isolated repair | `backend/services/production_validation.py`, `backend/services/production_repair.py`, `backend/services/canvas.py` |
| Generation, import, and measured timing | `backend/services/production_generation.py`, `backend/scripts/production_script.py`, `backend/services/script_check.py`, `backend/services/script_projects.py`, `backend/services/editor_jobs.py` |
| Studio feedback and regression coverage | `review/creator.js`, `backend/tests/test_production.py`, `backend/tests/test_script_generation.py` |
| Complete reference episode | `data/examples/rag-policy-visual.txt` (authored reference, not a claimed successful local-model run) |

The reference has 22 scenes and 1,015 narration words. Three muted previews were rendered for chunking,
context augmentation, and the carry-forward calculation, using estimated word timestamps. The initial
full local-model attempt failed safely on a text-size enum; schema-guided single-scene generation was
then verified successfully. A complete new local-model episode and full narrated reference video have
not been rendered. Structural validity does not establish factual accuracy or aesthetic quality.

For videos where every scene has its own picture, ask Claude for the script **and** a visual for each scene. Copy the prompt in `data/examples/claude-visual-prompt.md` into Claude, then paste its whole answer into **Paste a script**. After each narration paragraph, Claude adds a block like:

```visual
{"elements": [
 {"id": "model", "type": "box", "x": 960, "y": 300, "text": "AI MODEL", "color": "yellow", "at": 0},
 {"id": "risk", "type": "box", "x": 480, "y": 620, "text": "Made-up facts", "color": "red", "at": 1},
 {"type": "arrow", "from": "model", "to": "risk", "color": "red", "at": 1, "delay": 0.2},
 {"type": "stamp", "x": 1400, "y": 620, "text": "BLOCKED", "at": 2}
]}
```

The block is never read aloud. Its elements (boxes, arrows, moving messages, chat bubbles, pills, stamps, ticks and crosses, brackets, rings, bars, icons, headlines) are drawn on a dark 1920x1080 stage and each appears when its sentence (`at`, counted from 0) or a named `word` is spoken. Each paragraph with a block becomes its own scene and skips AI planning, so these videos also generate faster. The script check reports any invalid block with its scene number before you prepare. A complete example is `data/examples/tool-calling-visual.txt`.

**Machine-learning visuals.** Blocks can also draw data: `plot` (axes with tick values), `points` (a scatter plot coloured by class), `curve` (a line, sigmoid or polynomial that draws itself, or morphs from a start shape into its final fit), `dot` (a point that travels along a path, such as gradient descent rolling down a loss curve), `segments` (residual errors and guide lines), `region` (a shaded decision area), `table` (datasets, features and labels, confusion matrices), `network` (neural network layers) and `counter` (a number that counts up). See `data/examples/ml-linear-regression-visual.txt`.

**Animation actions.** `moveTo` slides an element later in a scene, `dim` fades it into the background, `typing` types out bubbles and text, a per-scene `camera` zooms into a detail and back, and an element with the same `id` in the next scene glides across the cut instead of disappearing. Example: `data/examples/animation-actions-visual.txt`.

**Scene preview.** In the script check, each hand-designed scene has a Preview button: it renders just that scene, small and muted, with timing estimated from its words (no voice), in about 17 seconds. Edit the visual block and preview again.

**Thumbnails and Shorts.** The publish block can add `"thumbnail": {"text", "highlight", "scene", "badge"}`: a cover with 2-4 big words beside the chosen scene's finished visual. `"shorts": [{"scenes": [2, 3], "hook", "title"}]` makes up to three vertical 1080x1920 Shorts from consecutive scenes, with the hook on top, the scene zoomed to fill the screen, big captions and the same narration. Both appear in the publish kit.

**Playlists.** Create a series workspace (Workspace settings, *Use Machine Learning preset* fills in a 20-episode Machine Learning playlist). In **New video**, the next-lesson bar offers **Copy Claude prompt**: the prompt for that episode, including what earlier episodes covered, the next episode to set up, and one consistent visual language for the whole series. Paste it into Claude, then paste Claude's answer into **Paste a script**.

**Episode queue.** With a series workspace selected in **New video**, *Queue the pasted script* (or *Queue .txt files* for several at once, in file-name order) lines up episodes. They are made one after another while the studio is open, for example overnight, and each waits in its publish kit for review. Scripts are checked when queued, so a broken visual block is reported immediately rather than hours later. An episode interrupted by closing the studio is marked failed and can be retried.

**Pronunciations.** Workspace settings, *Pronunciations*: one `word = how to say it` per line (`XGBoost = X G boost`). Only the voice hears the respelling; captions and visuals keep the written word, and word timing stays measured. Built in: ReLU, scikit-learn, sklearn, Keras, tanh, GAN, Jupyter, regex, logit and ONNX. *Listen* plays the respellings in the chosen voice. Only scenes using an entry are re-voiced.

**Narrated intro and outro.** On by default whenever the intro or outro is shown. The intro says "Welcome to VisualForge AI! Today, we'll learn about *topic*. This is episode *n* of our *series* series. Let's get started." while the logo pops in and the title appears on "Today". The outro says "And that's it for today. Next time, we'll learn about *next topic*. Thanks for watching! If this helped, like the video, share it with a friend, and subscribe..." with the recap, an *Up next* card, and Like, Share and Subscribe buttons that pop in on their words, with captions throughout. Set the *Spoken channel name* in Workspace settings, or write your own lines with `{channel}`, `{topic}`, `{episode}`, `{series}` and `{next}` (a sentence whose placeholder is empty is skipped). The voice lines are cached like scene narration, use the pronunciation dictionary, and set the bookend length, so chapter times stay exact.

**Cold-open hook.** Add `"hook": {"line": "Can a computer learn without being given the rules?", "scene": 7}` to the publish block. The voice says the line first, word by word over that scene's finished visual with a slow push-in, then "Welcome to ..." begins. It is part of the narrated intro, so all timings stay exact.

**Subtitles.** Every finished video gets `publish/captions.srt` built from the measured word timing (intro, scenes and outro; at most two lines of 42 characters per cue). Download it from the publish kit; *Upload to YouTube* adds it as the English caption track, which YouTube indexes for search.

**Sound effects.** Quiet pops, whooshes, stamps, ticks and dings, synthesised locally (no samples, no licences), play exactly as hand-designed elements appear, as a tree's path lights up, as the intro logo lands and as Like, Share and Subscribe pop in. They sit well under the voice; switch them off in Workspace settings.

**More ML visuals.** `tree` (a decision tree that grows level by level, with `trace` lighting up one decision path), `clusters` (K-means computed for real: points recolour by nearest centroid and centroids glide to their means until they settle) and `folds` (k-fold cross-validation rounds with scores and their mean). See `data/examples/ml-trees-clusters-folds-visual.txt`; the Claude prompt documents them.

**Series presets and Deep Learning visuals.** Workspace settings, *Series preset* (Generative AI, Machine Learning, Deep Learning Visualized) fills the playlist and gives every episode's Claude prompt that series' visual language, so all episodes draw the same idea the same way. Deep Learning adds `grid` (matrices, images, feature maps and attention as heatmaps, with a sliding convolution `window` and an output grid that `reveal`s cell by cell), `flow` pulses and `weights` on `network`, and `relu`/`tanh` curve shapes. See `data/examples/dl-neurons-convolution-attention-visual.txt`.

**More Deep Learning visuals.** `neuron` (inputs x weights, sum with bias, activation and output, all computed), `descent` (gradient descent on a loss bowl: contour rings and a ball stepping downhill; too large a learning rate really zig-zags), backward `flow` on a network (red gradient pulses for backpropagation), `rnn` (a recurrent network unrolled over tokens), `attention` (arcs as thick as the attention weights) and `denoise` (a picture emerging from noise). See `data/examples/dl-neuron-descent-sequence-visual.txt`.

**Automatic layout fixing.** When elements in a visual block overlap, the studio moves the later (or smaller) one to the nearest free spot inside the frame and above the captions; arrows attached by id follow. The script check lists every move under *Layout fixed automatically*.

**Managing YouTube uploads.** Upload as Public, Unlisted, Private or *Scheduled* (pick a local date and time; YouTube keeps the video and its Shorts private until then), into one of the channel's playlists, a new one, or none. After uploading, *On YouTube* lists the episode and its Shorts with their visibility, schedule and views; *Edit* changes title, description, tags, visibility or schedule, *Delete* removes one, and *Refresh status* reads back what YouTube has.

**Compare scenes.** A `compare` element splits the stage into two labelled panels (wrong vs right, before vs after, supervised vs unsupervised) with a "vs" divider; other elements go inside each half, and an optional `verdict` crosses out one side and ticks the other on cue. See `data/examples/ml-compare-visual.txt`.

**Update outdated videos.** After an update or a settings change, *Update outdated videos* in the episode queue remakes every out-of-date video of the playlist one after another (scripts are kept; video, thumbnail, subtitles and Shorts are remade).

**Viewer questions and comments.** Workspace settings, *Viewer questions*: one confusion per line (`Topic: ...` for one episode). *Copy Claude prompt* adds them, plus a built-in beginner confusion for Machine Learning and Deep Learning topics, with instructions to open on that confusion and clear it up; the *Episode* picker chooses which episode the prompt is for (default: the first topic without a video). For uploaded videos, *On YouTube* shows views, likes and comment counts; *Comments* lists the newest comments, *Reply* answers as the channel, and *Add to viewer questions* turns a comment into a line for that episode. Reading and replying to comments needs one extra permission: Disconnect and Connect once.

**Channel branding.** Workspace settings: a *Channel logo* (PNG, JPEG or SVG up to 220 KB; otherwise the channel label's initials) pops in at the start of the intro, and *End screen* adds 20 seconds after the outro with two 16:9 boxes and a subscribe circle. In YouTube Studio, Editor, End screen, place a video element on the left box, a playlist on the right and Subscribe on the circle. Without background music, the music bed plays under the end screen only.

**Upload to YouTube.** The publish kit's *Upload to YouTube* sends the video (with the chosen title, description, tags, Education category and not-made-for-kids), the thumbnail, the playlist (the series name, created if missing) and the Shorts (each linking to the full video). One-time setup with your own free Google OAuth client: in Google Cloud enable *YouTube Data API v3*, set up the OAuth consent screen (External, then *In production* so sign-in does not expire weekly), create an OAuth client ID of type **Desktop app**, paste its JSON into the studio and choose *Connect YouTube channel*. Credentials stay in `data/youtube/` (git-ignored). Note: YouTube locks videos uploaded through an API project that has not passed Google's YouTube API audit to **private**, whatever privacy you choose; the studio shows the privacy YouTube actually applied. Request the audit for your project to upload public videos.

## Releases

`main` is the stable line, tagged per release (`v1.0` first). New work happens on branches and is merged only after `backend\.venv\Scripts\python.exe backend\scripts\release_check.py` passes: backend tests, renderer type check and tests, studio UI tests, and the script check (no errors or layout warnings) on every example in `data/examples`. To return to a release: `git checkout v1.0`.

## Make videos on a server or a free GPU

The whole pipeline also runs headless on Linux, so a server can make the videos instead of your laptop. One command turns a script into `video.mp4`, `thumbnail.png`, `description.txt` and a `report.json`:

```
backend/.venv/bin/python backend/scripts/make_video.py --script lesson.txt --out output/ [--music] [--voice af_heart] [--quality final]
```

- **Free Kaggle GPU (recommended):** open `server/kaggle_visualforge.ipynb` on [kaggle.com](https://www.kaggle.com/code) (New Notebook, then File, Import Notebook), set *Accelerator* to **GPU T4 x2** and *Internet* on, paste your script and choose *Run All*. The language model runs on the GPU, so every scene gets AI-planned visuals. Free accounts get about 30 GPU hours a week. If the CUDA build cannot start on the GPU, the notebook falls back to the CPU build.
- **Any Linux x64 machine:** `bash server/install_linux.sh` (add `--cuda` for an NVIDIA GPU) installs the system libraries, Node.js, Python 3.12 packages, the renderer and the models.
- **Docker:** `docker build -f server/Dockerfile -t visualforge .`, then `docker run --rm -v "$PWD/output:/app/output" -v "$PWD/lesson.txt:/app/lesson.txt:ro" visualforge --script lesson.txt --out output/`.

Settings for a GPU server: `VISUALFORGE_GPU_LAYERS=99` puts the language model on the GPU, and `VISUALFORGE_PLANNING_LIMIT=999` lets the AI plan every scene of long scripts (the laptop default plans only the weakest scenes of scripts over 16 scenes). Text renders with Segoe UI on Windows and with the bundled, metric-compatible [Selawik](https://github.com/microsoft/Selawik) font (SIL OFL) on Linux, so layouts are the same on both. Rendering speed depends on CPU cores, not the GPU.

## Word-synced narration, transitions and publishing

- **Word-level sync.** Kokoro's own phoneme durations give every spoken word a start and end time; no extra model is used. Captions highlight the spoken word, and diagram objects, arrows and motion start on the word that names them (0.15 s early). Sentences whose words cannot be matched exactly are marked `estimated` rather than guessed.
- **Transitions.** Scenes exit inside their silent end padding, then the next one enters over a solid background, so two scenes' text is never superimposed. Objects shared by consecutive scenes stay on screen and glide into place. Named-again objects pulse on their word; objects float gently and the stage slowly pushes in.
- **Topic guide.** A "Topic 2 / 4" rail shows progress through the lesson, and an "Up next" card previews the next topic before each cut. Set `style.topicMap: false` to turn it off.
- **Intros and outros.** New workspaces open with the title and an "In this video" topic list (3 s) and close with a "What you learned" recap, sign-off and, for series, the next playlist topic (5 s). Toggle both under **Workspace settings**.
- **Voices.** Choose from ten local English Kokoro voices under **Workspace settings** and use **Listen** to hear a sample. New workspaces use Heart, the highest-rated Kokoro voice; existing workspaces keep their current voice, so recorded narration stays valid. Narration is AI-generated, and the description says so.
- **Thumbnail and description.** After an export passes validation, the studio renders a 1280×720 thumbnail from the lesson's own concepts and writes a YouTube description. The description has chapter times taken from the measured video; they are included only when they meet YouTube's rules of three or more chapters, each at least 10 s. Copy or download both from the result screen. If this step fails, the verified video is still kept.
- **Explanation scenes are illustrated.** Generic explanation and example scenes, which used to be text cards, now draw the concepts their own headline, caption and narration name. Each label is quoted verbatim from the sentence that introduces it, and verbs, adverbs and filler words are filtered out. Every sentence gets a visual cue: a new concept, a highlight on what the sentence mentions, or a camera close-up on the object it is still about. Arrows follow reading order ("converts X into Y" draws X → Y). Negated relationships ("we cannot send…") draw no arrow. Items travel along each arrow and take the shape of their destination: token chips, pages or dots. If a plan cannot be fully grounded, the scene keeps its previous card or diagram.
- **The local model checks labels.** The visual planner (Qwen3-4B, local) picks diagram labels only from noun phrases or short actions found in their own sentence, never sentence fragments like "Now let's see how…". Picks are constrained during generation and validated afterwards. For explanation scenes it also chooses the 2–5 concepts to show. Near-duplicates ("chunk" and "chunks") are rejected. A nearly valid answer is salvaged instead of spending another attempt, and scenes whose picks fail fall back to the rule-based extractor. On six sample scenes, planning took 5m15s on a 4-core CPU, and one scene fell back.
- **Explainer animations.** Narration that explains a familiar idea gets a dedicated animation, timed to its words:
  - **Next token:** prompt words appear as token chips, the likely next pieces rise as bars (labelled illustrative), one joins the sentence, and the loop repeats.
  - **Noise → image:** static resolves into the named shape (heart, star, sun…), with a step counter.
  - **Judge vs. create:** an item drops into the bins the narration names; the other side draws something new.
  - **Learning steps:** numbered "Feed it / Find patterns / Prompt it" cards.
  - **Limitations:** cards for wrong answers, bias and fact-checking.
  - **Tokenization:** a sentence from the narration splits into the local model's real tokens, and then their real token IDs appear.
  - **Embedding map:** concepts appear as they are named. Their positions are measured with a small local embedding model (bge-small-en-v1.5, 37 MB, installed by `setup_gguf.py`): a 2D projection of the real vectors, with each concept joined to its nearest neighbour and labelled with the cosine similarity. Without that model the map falls back to an illustrative layout that groups the concepts the narration calls close, and says so on screen.
  - **Retrieval:** question, embedding, vector search, closest chunks, language model and answer light up in order, but only the stages the narration names.

  Title and takeaway cards keep their own design. Try `data/examples/generative-ai-explained.txt` and `data/examples/embeddings-and-rag.txt` with **Paste a script**.
- **Notes to narration.** In **Paste a script**, paste notes or a Markdown page and click **Convert notes to narration**. The page title becomes the video title, and each `##` section becomes a scene. Bullets become sentences, numbered steps are read as "First / Next / Finally", and bare example lines are read as quoted examples, which the explainers can use. Emoji, arrows and Markdown marks are removed so the voice does not read them out. Your wording is kept, and the result stays editable before you generate. A blank line after any paragraph of 15 or more words now always starts a new scene.
- **Script check.** While you type in **Paste a script**, a check shows the scene count, narration length, the animations each scene will get, and how long generating should take on this computer. It warns about text the voice reads wrongly (web addresses, arrows, "e.g.", "vs.", "#1", "$5", "10M", slashes, stage directions, speaker labels, and acronyms read as words, such as "or ANN." spoken as "an"), plus long, repeated or unquoted sentences. Mechanical problems have an **Apply** button, or **Apply all fixes**; anything that depends on meaning is left to you.
- **AI visuals for long scripts.** Scripts with more than 16 scenes would need about 40 seconds of AI planning per scene, so only the scenes whose rule-based labels are weakest (a lone verb such as "built", vague phrases such as "smarter trick") are planned, worst first, within five minutes. An AI plan replaces the rule-based visual only when its labels score clearer.
- **Labels from real grammar.** Scene labels, the AI planner's choices and concept icons come from noun phrases found by spaCy's small English model (MIT, about 12 MB, installed from `backend/requirements.txt`), so verbs and fragments such as "built", "meaning lines" or "Choosing one" are no longer shown as concepts, and names such as "Approximate Nearest Neighbor search" stay whole. A short list of -ing words that are things in these lessons (embedding, training, ranking) covers the small model's known mistakes. Without spaCy, the earlier word-shape rules are used.
- **Concept icons that draw themselves.** Diagram cards, illustrated scenes and thumbnails pick an icon for each concept from [Lucide](https://lucide.dev) (1,857 icons, ISC license, bundled locally), and the icon sketches itself stroke by stroke when the concept is spoken. Matching is conservative: a hand-checked vocabulary (database, documents, question, model, index, vectors, ...) and exact icon names only, so vague labels such as "smarter trick" keep a neutral glyph instead of a misleading icon.
- **Background music (optional).** Workspace settings can add a quiet generated music bed that dips about 24 dB under the narration. It is off by default, and the render check still verifies every scene's narration.
- **Faster renders.** Each render receives only the narration it uses, instead of Remotion copying the whole shared audio cache on every call, and narration synthesis uses up to four CPU threads. Both changes produce bit-identical output.

## Illustrated story scenes

Source-grounded scene plans can now render as open, light illustrated boards. Narration introduces locally drawn SVG people, objects, and connections at the measured sentence cues. A bounded planner selects layouts for spoken sequences, system parts, relationships, comparisons, and context-window examples across topics. Unsupported claims or missing exact labels retain their existing scene treatment. Authored token, chart, code, and numeric demonstrations keep their specialized renderers.

## Quantized local model

The studio supports **Qwen3-4B-Instruct-2507 Q4_K_M** through a project-local llama.cpp CPU server. Install and activate the pinned model once:

```powershell
backend/.venv/Scripts/python.exe backend/scripts/setup_gguf.py
```

This downloads the 2.5 GB GGUF plus the Windows x64 CPU runtime, verifies both SHA-256 checksums, then writes `backend/models/local-model.json`. It uses Hugging Face's `hf-xet` helper when installed; `--http` selects resumable HTTP blocks as an alternative. Interrupted downloads retain their partial files. Allow roughly 6 GB of free space during installation. No cloud inference or system-wide installation is used. Model weights are from [Unsloth's quantization](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF); runtime binaries are from [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b11206).

After installation, new studio jobs automatically use this profile, including individual scene regeneration. The studio header shows the configured model after reloading. Settings are two CPU threads, a 4,096-token context, no GPU offload, and one request at a time. The private inference server binds only to loopback with a per-worker random API key. The worker starts lazily and stops after script generation or failure, before narration and video rendering. Cancellation stops the stage's process tree.

Outline, caption, and narration requests use JSON schemas; existing content and duration checks still apply. Saved field checkpoints and command-line pipeline runs distinguish models, quantization, and runtime versions. Model changes do not rewrite existing storyboards or invalidate their recorded audio. Facts still need review; structured JSON does not establish factual accuracy.

For a deliberate rollback in PowerShell, set `$env:VISUALFORGE_LLM='transformers'` before starting the studio or a CLI job. Remove that environment variable to use the saved GGUF configuration again. The old Qwen2.5 model remains cached. GGUF inference never downloads weights automatically; a missing installation produces an error instead of silently switching models.


## First-time setup (Windows)

Use Node.js 22.18+ (24 recommended) and **Python 3.12**. Kokoro supports Python 3.10–3.13, but this project's pinned NumPy version requires 3.12+, so use Python 3.12 or 3.13. The system Python on this machine is 3.14, so a separate project-local 3.12 runtime was installed; system Python was not changed.

If `python --version` reports a supported version, run from the project root:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.lock.txt
cd ..
```

`requirements.txt` lists the directly used TTS and local LLM packages; `requirements.lock.txt` pins every installed dependency for reproducing the validated environment. Both specify the official CPU PyTorch wheel index. To install from direct constraints instead, use `pip install -r requirements.txt`.

If PowerShell blocks activation, call the environment's Python directly; no execution-policy change is needed:

```powershell
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.lock.txt
```

If only Python 3.14 is installed, these optional bootstrap commands install Python 3.12 entirely inside the project:

```powershell
python -m pip install --target backend/.bootstrap uv==0.12.19
backend/.bootstrap/bin/uv.exe python install 3.12.14 --install-dir backend/.python --no-registry --no-bin
backend/.bootstrap/bin/uv.exe venv backend/.venv --python backend/.python/cpython-3.12.14-windows-x86_64-none/python.exe --seed --link-mode=copy
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.lock.txt
```

Download the pinned Kokoro v1.0 model and voices once (about 354 MB total). SHA-256 checksums are verified before use:

```powershell
backend/.venv/Scripts/python.exe backend/scripts/download_models.py
cd renderer
npm install
cd ..
```

On this machine, setup and downloads have already been completed. Use `npm.cmd` / `npx.cmd` instead of `npm` / `npx` if PowerShell blocks their `.ps1` shims.


## History

How the studio was built, milestone by milestone, is in [docs/HISTORY.md](docs/HISTORY.md).
