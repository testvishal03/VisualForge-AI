# VisualForge AI: owner's guide

How to make episodes, what each clarity feature does, how to keep YouTube working, and what to do
when something breaks. Everything runs on this computer; no paid service is needed to make videos.

## 1. Making an episode

1. Start the studio:
   ```powershell
   cd "D:\Personal Project\VisualForge AI"
   backend\.venv\Scripts\python.exe backend\scripts\review_app.py
   ```
   Open **http://127.0.0.1:8765/**.
2. Pick the series (for example *Machine Learning*) in the sidebar.
3. Click **Copy Claude prompt**. The **Episode** picker chooses the topic; it defaults to the first
   topic without a video.
4. Paste the prompt into an AI chat and copy its whole answer. The prompt is plain text, so it works
   with Claude, ChatGPT, Gemini or Perplexity (free plans are fine). Paste the whole answer as it
   comes: the studio removes what chat apps add around a script (an opening line, headings like
   "Scene 1", separator lines, citation numbers like [1], a Sources list, "Let me know if…") and
   finds the visual blocks whether they appear as ```visual, ```json or under "Code snippet".
   If the answer is cut off, ask it to "continue the script and the publish block".
5. In the studio: **New video → Paste a script**, paste the answer.
6. Read the **Script check** before you generate (see section 2). Click **Copy fix prompt for AI**,
   paste it into the same AI chat, and paste its answer back into the script box. Repeat until the
   check is clean (one or two rounds is usual). The **clarity score** (0-100) at the top lets you
   compare answers from different AI chats for the same episode: keep the higher one.
7. Generate. Watch the **two-minute preview**, read **Review your episode**, then **Approve & render**.
8. Check the **SEO check** list in the publish kit, then upload from **Upload to YouTube**
   (section 4). The description already has the series playlist, previous episode and subscribe
   links, and the previous episode's "Next in this series" line gets this video's link.
9. **Mark finished** to unlock the next topic.

Tip: add real viewer questions in **Workspace settings → Viewer questions**; every prompt then asks
the AI to answer them.

## 2. The clarity features (what viewers get)

All are on by default. Switch them in **Workspace settings**.

| Feature | What viewers see | Setting |
|---|---|---|
| Clarity check | Nothing directly: warns *you* about terms used before they are explained, acronyms never spelled out, too many new terms in a scene, scenes with no example, scenes starting with "It/This", and sentences too long to follow | always on |
| Visual check | Nothing directly: warns *you* when a scene's visual has too many labelled items at once, items appearing too fast, labels the narration never mentions, labels too long to read, or spoken numbers not shown | always on |
| Breathing room | Items set to arrive almost together come in a moment apart, so the eye can follow | always on |
| Spoken highlights | A box glows the moment the narrator says its label | always on (hand-designed scenes) |
| Series colours | One colour per idea in every episode, and a small colour key at the top | Colour key |
| Reminder cards | "Feature = the clues going in · Ep 6" when an episode uses a term an earlier episode taught | Reminder cards |
| Definition pauses | The voice waits a moment after a definition | always on |
| Pause and think | After a real question, a 1.6 s pause with a countdown; the answer follows | always on |
| Quick check | The outro opens with one question built from the episode's own definitions | Quick check |
| Key terms | The YouTube description lists each defined term with its time | always on |

How to get the most out of them when writing (the prompt already asks for all of this):
- Define each term in the sentence where it is first spoken: "A label is the right answer for one
  example." Clean definitions feed the reminder cards, the quiz, the key terms and the parts' names.
- Label things on screen with the words the narration uses ("Learning rate"), so they glow when said.
- Ask two or three real questions and answer them in the next sentence.
- Keep the AI's `"parts"` list in the publish block; it names the YouTube chapters.

## 3. Learning from real viewers

- **Comments**: under each uploaded video, **Comments** shows the newest; reply as the channel, or
  **Add to viewer questions** so the next prompt answers it.
- **Viewer retention**: shows where viewers *leave* (red scenes) and where they *rewind* (amber
  scenes, often a confusing moment). It appears once a video has enough views (about 100).
  **Copy fix prompt for these scenes** copies a prompt with the video's whole script that asks an AI
  chat to rewrite only those scenes. Paste its answer as a new video in the same series, then
  replace the old one on YouTube (upload the new one, set the old one to Unlisted).

## 4. YouTube

One-time setup is in the studio (Upload to YouTube → setup steps). Things to remember:
- In Google Cloud, enable **YouTube Data API v3** *and* **YouTube Analytics API** (for retention).
- After enabling a new API or when the studio asks for "one more permission": **Disconnect**, then
  **Connect YouTube channel**.
- "Access blocked": add your Google address as a test user on the OAuth consent screen.
- Until Google approves your project (the free YouTube API audit), uploads stay **private**; make
  them public in YouTube Studio.
- **Visibility**: *Save or publish* (Private / Unlisted / Public) or *Schedule* (date and time; the
  video is private until then).
- Your sign-in lives in `data/youtube/`. Never share that folder.

## 5. Keeping it healthy

- **Check everything still works** (run before and after any change):
  ```powershell
  backend\.venv\Scripts\python.exe backend\scripts\release_check.py
  ```
  "Release check passed" means backend tests, renderer checks, studio UI tests and every example
  script are fine.
- **Back up** `data/editor/` (your projects and series) and `data/youtube/` (sign-in) regularly,
  for example to an external drive. This copies new and changed files only and never deletes
  (change `E:\` to your drive):
  ```powershell
  robocopy data\editor E:\VisualForge-backup\editor /E
  robocopy data\youtube E:\VisualForge-backup\youtube /E
  ```
- **Free disk space**: `backend\.venv\Scripts\python.exe backend\scripts\prune_cache.py --dry-run`
  lists unused narration; run it without `--dry-run` to delete.
- **After a renderer change** every video re-renders all scenes once; **Update outdated videos**
  in the series does them all.
- **Go back to a release**: every feature is tagged (`git tag` lists them; this guide was last updated at
  v1.36). `git checkout v1.20` returns to an earlier version; `git checkout main` comes back.

## 6. When something goes wrong

| Problem | What to do |
|---|---|
| Script check shows an error in a visual block | Copy the error into the AI chat: "fix the visual block of scene N: <error>" |
| A scene's picture overlaps | The studio moves overlaps itself; remaining ones are listed as Layout warnings: ask the AI to move that element |
| A word is mispronounced | Workspace settings → Pronunciations: add the word and how it should sound (e.g. `LoRA = lora`). Common AI terms (ReLU, LoRA, RAG, FAISS…) are built in |
| "One sentence is too long" | A sentence has over 60 words: ask the AI to split it. Gemini sometimes joins a whole paragraph into one sentence |
| "Scene N has 64 words. Each scene needs 15 to 60 words" | Shorten that paragraph or split it into two (a blank line makes a new scene) |
| "This visual block is cut off" | The AI's answer stopped early: in the same chat ask "continue exactly where you stopped", then paste the rest in the continuation box |
| "On screen but never said" / "Too long to read in a glance" | Copy fix prompt for AI, paste into the chat, paste its answer back |
| A series' settings can't be opened | Click the series in the sidebar; the settings button is there even before its first video |
| Replacing an old YouTube video | Upload the new one (Schedule, same playlist), then in YouTube Studio set the old one to Unlisted and put "New version: link" first in its description |
| Generation fails | Open **Error details**; most often a model download or disk space. Retry generation |
| Studio is slow on the first open | Normal: the language parser loads for about 20 seconds after start |
| YouTube says "sign in again" | Disconnect, then Connect YouTube channel |
| Retention says "needs one more permission" | Enable YouTube Analytics API, then Disconnect and Connect |
| Something looks wrong after an update | Run the release check; if it fails, go back to the previous tag (section 5) |

## 7. Where things live (for future changes with any AI assistant)

| What | File |
|---|---|
| The prompt sent to the AI | `data/examples/claude-visual-prompt.md` |
| Series presets and common confusions | `backend/services/series.py` |
| Clarity check | `backend/services/clarity.py`, shown via `script_check.py` |
| Visual check, breathing room | `backend/services/visual_clarity.py`, `canvas.py` (`breathe`) |
| Spoken highlights | `backend/services/canvas.py` (`spoken_highlights`) |
| Series colours and key | `backend/services/color_key.py` |
| Reminder cards | `backend/services/reminders.py`, `renderer/src/components/ReminderCard.tsx` |
| Pauses | `backend/services/pacing.py`, `backend/services/incremental_audio.py` |
| Parts (YouTube chapters) | `backend/services/sections.py`, `backend/services/publishing.py` |
| Quick check | `backend/services/quiz.py`, `renderer/src/components/Bookends.tsx` |
| Description, key terms | `backend/services/publishing.py` |
| How the voice says words | `backend/services/pronunciation.py` (built-in list), `script_check.py` (warnings) |
| Series dashboard | `backend/services/series_overview.py`, `review/series-dashboard.js` |
| Script check messages | `backend/services/script_check.py` (`plain_error`) |
| YouTube and retention | `backend/services/youtube.py`, `backend/services/retention.py` |
| Studio pages | `review/` (`index.html`, `app.js`, `creator.js`, `storyboard.js`, CSS) |

When you change something, ask the assistant to keep the tests passing and run the release check.
