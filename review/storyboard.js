"use strict";
const MOTIONS = {
  flow: "Flow along connections",
  assemble: "Assemble concepts",
  focus: "Focus on relationships",
  reveal: "Reveal step by step",
};
const motionDescriptions = {
  flow: "Keep concepts visible as the explanation progresses.",
  assemble: "Concepts move into position as the explanation builds.",
  focus: "Related concepts remain visible while emphasis moves between them.",
  reveal: "Concepts appear progressively and remain for comparison.",
};
function boardChange(card) {
  document.querySelectorAll(".style-sample").forEach((v) => {
    v.pause();
    v.remove();
  });
  state.dirty = true;
  card.querySelectorAll("video").forEach((v) => {
    v.pause();
    v.remove();
  });
  const note = $("storyboard-approval-note");
  if (note) note.textContent = "Changes need review";
  lockControls();
  if (state.doc) {
    renderPreview();
    renderMedia();
  }
}
const KIND_COLORS = {
  process: "#4a9eff",
  comparison: "#ff9a4a",
  cycle: "#4aff9a",
  timeline: "#c084fc",
  relationship: "#f472b6",
  components: "#fb923c",
  chart: "#34d399",
  neural_net: "#818cf8",
  code: "#a3e635",
  stat_card: "#f59e0b",
  water_cycle: "#67e8f9",
  explanation: "#94a3b8",
  example: "#fbbf24",
  takeaway: "#4ade80",
  title: "#f8fafc",
  quote: "#e879f9",
  analogy: "#f87171",
};
let storyboardViewMode = localStorage.getItem('vf-storyboard-view') || 'grid';
let storyboardSearchQuery = '';
let storyboardKindFilter = '';
let storyboardAudioFilter = '';
let draggedSceneUid = null;

function filterStoryboardCards() {
  const grid = document.querySelector('.storyboard-grid');
  if (!grid) return;
  const cards = grid.querySelectorAll('.storyboard-card');
  const q = storyboardSearchQuery.trim().toLowerCase();
  let visibleCount = 0;

  cards.forEach(card => {
    const text = card.dataset.searchContent || '';
    const kind = card.dataset.kind || '';
    const hasAudio = card.dataset.hasAudio === 'true';

    const matchText = !q || text.includes(q);
    const matchKind = !storyboardKindFilter || kind === storyboardKindFilter;
    const matchAudio = !storyboardAudioFilter || (storyboardAudioFilter === 'cached' ? hasAudio : !hasAudio);

    const show = matchText && matchKind && matchAudio;
    card.classList.toggle('card-hidden', !show);
    if (show) visibleCount++;
  });

  const statsPill = $('storyboard-stats-pill');
  if (statsPill) {
    const total = cards.length;
    statsPill.textContent = q || storyboardKindFilter || storyboardAudioFilter
      ? `Showing ${visibleCount} of ${total} scenes`
      : `${total} scenes total`;
  }
}

function moveSceneInDoc(fromIndex, toIndex, chapterId) {
  if (fromIndex === toIndex || fromIndex < 0 || toIndex < 0) return;
  if (chapterId) {
    const doc = state.longDraft?.documents?.[chapterId];
    if (!doc || !doc.scenes) return;
    const item = doc.scenes.splice(fromIndex, 1)[0];
    doc.scenes.splice(toIndex, 0, item);
    dirtyLong(chapterId);
    if (typeof renderLongWorkspace === 'function') renderLongWorkspace();
  } else {
    if (!state.doc || !state.doc.scenes) return;
    const item = state.doc.scenes.splice(fromIndex, 1)[0];
    state.doc.scenes.splice(toIndex, 0, item);
    dirty();
    renderStoryboardReview();
  }
  if (typeof showToast === 'function') {
    showToast(`Moved Scene ${fromIndex + 1} to position ${toIndex + 1}`, "success", 2000);
  }
}

function storyboardCard(s, index, chapter, clip) {
  const card = element("article", undefined, "storyboard-card");
  card.setAttribute("draggable", "true");
  card.dataset.sceneIndex = index;
  card.dataset.uid = s.uid;
  card.dataset.kind = s.visual.kind;
  const hasAudio = !!(s.audio || s.duration);
  card.dataset.hasAudio = String(hasAudio);
  
  // Search content cache for fast instant filtering
  const searchContent = [
    `scene ${index + 1}`,
    s.headline || '',
    s.body || '',
    s.narration || '',
    s.visual?.kind || '',
    s.visual?.icon || '',
    ...(s.visual?.items || [])
  ].join(' ').toLowerCase();
  card.dataset.searchContent = searchContent;

  const kind = s.visual.kind;
  const color = KIND_COLORS[kind] || "#94a3b8";

  // Drag-and-drop event handlers
  card.ondragstart = (e) => {
    draggedSceneUid = s.uid;
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", s.uid);
    card.classList.add("is-dragging");
  };
  card.ondragend = () => {
    draggedSceneUid = null;
    card.classList.remove("is-dragging");
    document.querySelectorAll(".storyboard-card").forEach(c => c.classList.remove("drag-over-top", "drag-over-bottom"));
  };
  card.ondragover = (e) => {
    e.preventDefault();
    if (!draggedSceneUid || draggedSceneUid === s.uid) return;
    const rect = card.getBoundingClientRect();
    const midY = rect.top + rect.height / 2;
    if (e.clientY < midY) {
      card.classList.add("drag-over-top");
      card.classList.remove("drag-over-bottom");
    } else {
      card.classList.add("drag-over-bottom");
      card.classList.remove("drag-over-top");
    }
  };
  card.ondragleave = () => {
    card.classList.remove("drag-over-top", "drag-over-bottom");
  };
  card.ondrop = (e) => {
    e.preventDefault();
    card.classList.remove("drag-over-top", "drag-over-bottom");
    if (!draggedSceneUid || draggedSceneUid === s.uid) return;
    const scenes = chapter ? state.longDraft?.documents?.[chapter]?.scenes : state.doc?.scenes;
    if (!scenes) return;
    const fromIndex = scenes.findIndex(item => item.uid === draggedSceneUid);
    const toIndex = index;
    moveSceneInDoc(fromIndex, toIndex, chapter);
  };

  // Header with Drag Handle, Scene Number, Duration Badge, Kind Badge
  const header = element("div", undefined, "card-header");

  const leftMeta = element("div", undefined, "card-meta-left");
  const dragHandle = element("span", "⋮⋮", "card-drag-handle");
  dragHandle.setAttribute("title", "Drag to reorder scene");
  const sceneNum = element("span", `SCENE ${index + 1}`, "scene-number-pill");
  leftMeta.append(dragHandle, sceneNum);

  const rightMeta = element("div", undefined, "card-meta-right");
  const wordCount = s.narration ? s.narration.trim().split(/\s+/).filter(w => w.length > 0).length : 0;
  const durationSec = s.duration ? `${s.duration}s` : `~${(wordCount / 2.5).toFixed(1)}s`;
  const paceClass = wordCount > 50 ? "pace-alert" : wordCount > 40 ? "pace-warn" : "pace-good";
  const durationBadge = element("span", `⏱ ${durationSec}`, `duration-pill ${paceClass}`);
  durationBadge.title = `${wordCount} words (${wordCount > 45 ? "Long narration - consider trimming" : "Optimal narration length"})`;

  const badge = element("span", kind.replaceAll("_", " "), "kind-badge");
  badge.style.backgroundColor = color + "25";
  badge.style.borderColor = color + "88";
  badge.style.color = color;

  rightMeta.append(durationBadge, badge);
  header.append(leftMeta, rightMeta);
  card.append(header);

  // Headline
  const h3 = element("h3", s.headline, "card-headline");
  card.append(h3);

  // Teaching plan
  const teaching = !chapter && !state.dirty && state.project.teaching_plan?.find(plan=>plan.uid===s.uid);
  if (teaching) {
    const details=element('details', undefined, 'card-teaching-details');
    details.append(element('summary',`Teaching plan: ${teaching.component.replaceAll('_',' ')}`));
    details.append(element('p',teaching.question),element('p',teaching.objective));
    const steps=element('ol');
    for(const step of teaching.steps)steps.append(element('li',`Sentence ${step.sentence+1}: ${step.action} — ${step.label}`));
    details.append(steps,element('p',`Takeaway: ${teaching.takeaway}`),element('p',teaching.evidence==='illustrative'?'Uses explicitly labeled toy vectors; these are not model embeddings.':'Visual steps are linked to your narration.','helper'));
    card.append(details);
  }

  // Visual Sketch Preview Box
  const sketch = element("div", undefined, "storyboard-sketch");
  const sketchTag = element("div", undefined, "sketch-layout-tag");
  const dot = element("span", undefined, "sketch-dot");
  dot.style.background = color;
  sketchTag.append(dot, document.createTextNode(` ${kind.toUpperCase()}${s.visual?.icon ? ` · ${s.visual.icon}` : ''}`));
  sketch.append(sketchTag);

  const sketchItems = element("div", undefined, "sketch-items");
  for (const label of s.visual.worked ? [s.visual.worked.input, ...s.visual.worked.steps.map(step=>`${step.action} / sentence ${step.sentence+1}`)] : s.visual.items.length ? s.visual.items : [s.body]) {
    const chip = element("span", label, "sketch-chip");
    sketchItems.append(chip);
  }
  sketch.append(sketchItems);
  card.append(sketch);

  // Narration Box
  const label = element("div", undefined, "narration-label-bar");
  const titleSpan = element("span", "Spoken Narration", "narration-title");
  const wordPill = element("span", `${wordCount} words`, `word-pill ${paceClass}`);
  label.append(titleSpan, wordPill);

  const narration = element("textarea", undefined, "card-narration-textarea");
  narration.rows = 4;
  narration.maxLength = 600;
  narration.value = s.narration;
  narration.setAttribute("aria-label", `Scene ${index + 1} narration`);
  narration.oninput = () => {
    s.narration = narration.value;
    const nw = s.narration ? s.narration.trim().split(/\s+/).filter(w => w.length > 0).length : 0;
    const nd = s.duration ? `${s.duration}s` : `~${(nw / 2.5).toFixed(1)}s`;
    const npClass = nw > 50 ? "pace-alert" : nw > 40 ? "pace-warn" : "pace-good";
    wordPill.textContent = `${nw} words`;
    wordPill.className = `word-pill ${npClass}`;
    durationBadge.textContent = `⏱ ${nd}`;
    durationBadge.className = `duration-pill ${npClass}`;
    boardChange(card);
  };

  const copyBtn = element("button", "📋 Copy script", "copy-script-btn");
  copyBtn.type = "button";
  copyBtn.onclick = async () => {
    try {
      await navigator.clipboard.writeText(s.narration);
      copyBtn.textContent = "✓ Copied!";
      if (typeof showToast === 'function') showToast(`Scene ${index + 1} narration copied`, "info", 1800);
      setTimeout(() => (copyBtn.textContent = "📋 Copy script"), 2000);
    } catch (err) {}
  };

  card.append(label, narration, copyBtn);
  const demoControls=element('details');
  demoControls.append(element('summary','Python / SQL worked example'));
  const suggested=!chapter?state.project.demonstration_specs?.[s.uid]:null;
  const configured=s.visual.demo?.kind!=='off'?s.visual.demo:null;
  const spec=configured||suggested;
  const demoKind=element('select');
  for(const [value,title] of [['auto','Automatic from narration'],['off','No computed example'],['python_variables','Python variables'],['python_condition','Python condition'],['python_loop','Python loop'],['sql_filter','SQL WHERE filter'],['sql_join','SQL INNER JOIN']]){
    const option=element('option',title);option.value=value;demoKind.append(option);
  }
  demoKind.value=s.visual.demo?.kind||'auto';demoKind.setAttribute('aria-label','Worked example type');
  const values=element('input');values.value=(spec?.values||[12,25,8]).join(', ');values.setAttribute('aria-label','Example values');
  const threshold=element('input');threshold.type='number';threshold.min=-100;threshold.max=100;threshold.value=spec?.threshold??15;threshold.setAttribute('aria-label','Example threshold');
  const cue=element('input');cue.type='number';cue.min=1;cue.max=60;cue.value=(spec?.sentence??0)+1;cue.setAttribute('aria-label','Example starting sentence');
  const applyDemo=()=>{
    const kind=demoKind.value==='auto'?spec?.kind:demoKind.value;
    if(!kind){message('Choose a demonstration type before editing its inputs.');return;}
    if(kind==='off'){s.visual.demo={kind:'off'};boardChange(card);return;}
    const numbers=values.value.split(',').map(v=>v.trim()).filter(Boolean).map(Number);
    if(numbers.length<2||numbers.length>5||numbers.some(v=>!Number.isInteger(v)||Math.abs(v)>100)||!Number.isInteger(Number(threshold.value))||Math.abs(Number(threshold.value))>100||!Number.isInteger(Number(cue.value))||Number(cue.value)<1){message('Use 2–5 integers between -100 and 100, an integer threshold, and a valid sentence number.');return;}
    demoKind.value=kind;s.visual.demo={kind,values:numbers,threshold:Number(threshold.value),sentence:Number(cue.value)-1};boardChange(card);
  };
  demoKind.onchange=()=>{if(demoKind.value==='auto'){delete s.visual.demo;boardChange(card);}else applyDemo();};
  for(const input of [values,threshold,cue])input.onchange=applyDemo;
  const carry=element('button','Use previous scene’s example values','secondary');carry.type='button';
  carry.onclick=()=>{const previous=chapter?.document?.scenes?.[index-1]||(!chapter?state.doc.scenes[index-1]:null);const old=previous?.visual.demo||state.project.demonstration_specs?.[previous?.uid];if(!old?.values){message('The previous scene has no example inputs to copy.');return;}values.value=old.values.join(', ');threshold.value=old.threshold;applyDemo();};
  demoControls.append(demoKind,element('p','Values (2–5 integers):'),values,element('p','Condition / WHERE threshold:'),threshold,element('p','Start at narration sentence:'),cue,carry,element('p','These are computed teaching examples. SQL examples reuse the same customers and orders. Check the scene preview after changing inputs.','helper'));
  card.append(demoControls);
  const layouts = {
    auto: "AI composition",
    pipeline: "Process demonstration",
    branching: "Branching relationships",
    layers: "System layers",
    contrast: "Side-by-side comparison",
    timeline: "Timeline",
    detail: "Zoom into details",
  };
  const allowed = {
    process: ["pipeline", "detail"],
    relationship: ["branching", "detail"],
    components: ["layers", "detail"],
    comparison: ["contrast", "detail"],
    timeline: ["timeline", "detail"],
  };
  const ll = element("label", "Scene composition");
  const ls = element("select");
  ls.setAttribute("aria-label", `Scene ${index + 1} composition`);
  for (const value of ["auto", ...(allowed[s.visual.kind] || [])]) {
    const o = element("option", layouts[value]);
    o.value = value;
    ls.append(o);
  }
  ls.value = s.visual.layout || "auto";
  ls.onchange = () => {
    s.visual.layout = ls.value;
    select.dataset.blocked = String(!supported || ls.value === "detail");
    note.textContent =
      ls.value === "detail"
        ? "Close-up view follows one concept at a time."
        : supported
          ? motionDescriptions[select.value]
          : "This layout uses its built-in animation.";
    boardChange(card);
  };
  ll.append(ls);
  card.append(ll);
  const ml = element("label", "Animation treatment");
  const select = element("select");
  select.setAttribute("aria-label", `Scene ${index + 1} animation`);
  for (const [value, text] of Object.entries(MOTIONS)) {
    const option = element("option", text);
    option.value = value;
    select.append(option);
  }
  select.value = s.visual.motion || "flow";
  const supported =
    s.visual.items.length >= 2 &&
    [
      "process",
      "relationship",
      "components",
      "comparison",
      "timeline",
    ].includes(s.visual.kind);
  select.dataset.blocked = String(!supported || s.visual.layout === "detail");
  const note = element(
    "p",
    s.visual.layout === "detail"
      ? "Close-up view follows one concept at a time."
      : supported
        ? motionDescriptions[select.value]
        : "This layout uses its built-in animation. Replan visuals to choose a different layout.",
    "helper",
  );
  select.onchange = () => {
    s.visual.motion = select.value;
    note.textContent = motionDescriptions[select.value];
    boardChange(card);
  };
  ml.append(select);
  card.append(ml, note);
  appendWorkedEditor(card,s,index,chapter);
  const instruction = element("input");
  instruction.placeholder = "Optional: what should improve?";
  instruction.maxLength = 1000;
  instruction.setAttribute(
    "aria-label",
    `Scene ${index + 1} improvement instruction`,
  );
  card.append(instruction);
  const actions = element("div", undefined, "storyboard-actions");
  for (const [action, text] of [
    ["motion", "Play scene"],
    ["replan", "Replan visuals"],
    ["regenerate", "Rewrite scene"],
    ["audio", "Prepare audio"],
    ...(s.visual.worked ? [["prepare_example", "Prepare example"]] : []),
  ]) {
    const b = element("button", text, "secondary");
    b.onclick = () =>
      guarded(async () => {
        state.boardInstructions =
          instruction.value || "Make the explanation concrete and concise.";
        if (chapter) await longTask("long_scene_" + action, s.uid);
        else {
          await save();
          await api(`/api/projects/${state.project.id}/task`, {
            revision: state.project.revision,
            action,
            uid: s.uid,
            instructions: state.boardInstructions,
          });
          state.busy = true;
          await poll();
        }
      });
    actions.append(b);
  }
  card.append(actions);
  if (clip) {
    const v = element("video");
    v.controls = true;
    v.preload = "metadata";
    v.src = clip;
    v.setAttribute("aria-label", `Scene ${index + 1} rendered animation`);
    card.append(v);
  }
  return card;
}
function renderStoryboardReview() {
  const box = $("storyboard-review");
  box.replaceChildren();
  box.hidden = !state.doc;
  if (!state.doc) return;

  const totalScenes = state.doc.scenes.length;
  let totalWords = 0;
  let measuredTotal = 0;
  state.doc.scenes.forEach(sc => {
    const wc = sc.narration ? sc.narration.trim().split(/\s+/).filter(w => w.length > 0).length : 0;
    totalWords += wc;
    measuredTotal += sc.duration || (wc / 2.5);
  });
  const totalMin = (measuredTotal / 60).toFixed(1);

  // Section Header
  const headerWrap = element("div", undefined, "storyboard-review-header");
  const headingText = element("div");
  headingText.append(
    element("h2", "Review Storyboard & Visual Composition"),
    element("p", "Drag cards to reorder scenes. Adjust animations and layouts, or preview voice narration before rendering.", "helper")
  );
  headerWrap.append(headingText);

  // Approval Bar
  const approval = element("div", undefined, "storyboard-actions storyboard-primary-approval");
  const approve = element("button", "🎬 Approve & Render Video Now", "primary approve-btn-large");
  approve.id = "approve-storyboard";
  approve.onclick = () =>
    guarded(async () => {
      await save();
      state.project = await api(`/api/projects/${state.project.id}/approve`, {
        revision: state.project.revision,
      });
      const profile = state.project.source?.profile || "final";
      const renderAction = profile === "draft" ? "render_draft" : "render";
      await api(`/api/projects/${state.project.id}/task`, {
        revision: state.project.revision,
        action: renderAction,
        instructions: $("instructions")?.value || "",
      });
      state.busy = true;
      window.scrollTo({ top: 0, behavior: "smooth" });
      await poll();
    });

  const approvalNote = element("span", state.project.storyboard_approved && !state.dirty
    ? "✓ Approved for export"
    : "Approve storyboard and immediately generate video", "helper");
  approvalNote.id = "storyboard-approval-note";
  approval.append(approve, approvalNote);
  headerWrap.append(approval);
  box.append(headerWrap);

  appendStylePreview(box, state.project);
  appendVisualWarnings(box, state.project.quality);

  // Modern Storyboard Toolbar (Search, Filter, View Mode, Quick Jump)
  const toolbar = element("div", undefined, "storyboard-toolbar");

  const leftTools = element("div", undefined, "toolbar-left");
  const searchWrap = element("div", undefined, "toolbar-search-wrap");
  const searchInput = element("input", undefined, "toolbar-search-input");
  searchInput.id = "storyboard-search";
  searchInput.type = "search";
  searchInput.placeholder = "🔍 Search scenes, topics, words...";
  searchInput.value = storyboardSearchQuery;
  searchInput.oninput = () => {
    storyboardSearchQuery = searchInput.value;
    filterStoryboardCards();
  };
  searchWrap.append(searchInput);

  const kindFilter = element("select", undefined, "toolbar-select");
  kindFilter.id = "storyboard-kind-filter";
  kindFilter.append(element("option", "All Visual Layouts"));
  kindFilter.options[0].value = "";
  for (const [k, title] of [
    ["process", "Processes"],
    ["comparison", "Comparisons"],
    ["explanation", "Showcase Cards"],
    ["components", "Components"],
    ["cycle", "Cycles"],
    ["relationship", "Relationships"],
    ["neural_net", "Neural Networks"],
    ["code", "Code Blocks"],
    ["stat_card", "Stat Cards"],
    ["timeline", "Timelines"],
    ["takeaway", "Takeaways"],
    ["quote", "Quotes"]
  ]) {
    const opt = element("option", title);
    opt.value = k;
    kindFilter.append(opt);
  }
  kindFilter.value = storyboardKindFilter;
  kindFilter.onchange = () => {
    storyboardKindFilter = kindFilter.value;
    filterStoryboardCards();
  };

  const audioFilter = element("select", undefined, "toolbar-select");
  audioFilter.id = "storyboard-audio-filter";
  const optAll = element("option", "All Audio Status"); optAll.value = "";
  const optCached = element("option", "✓ Audio Generated"); optCached.value = "cached";
  const optMissing = element("option", "⏱ Audio Pending"); optMissing.value = "missing";
  audioFilter.append(optAll, optCached, optMissing);
  audioFilter.value = storyboardAudioFilter;
  audioFilter.onchange = () => {
    storyboardAudioFilter = audioFilter.value;
    filterStoryboardCards();
  };

  leftTools.append(searchWrap, kindFilter, audioFilter);

  const rightTools = element("div", undefined, "toolbar-right");
  const viewToggle = element("div", undefined, "view-toggle-group");
  const btnGrid = element("button", "⊞ Grid", `view-toggle-btn ${storyboardViewMode === 'grid' ? 'active' : ''}`);
  const btnCompact = element("button", "☰ Compact", `view-toggle-btn ${storyboardViewMode === 'compact' ? 'active' : ''}`);
  btnGrid.type = "button";
  btnCompact.type = "button";
  btnGrid.onclick = () => {
    storyboardViewMode = 'grid';
    localStorage.setItem('vf-storyboard-view', 'grid');
    btnGrid.classList.add('active');
    btnCompact.classList.remove('active');
    grid.classList.remove('compact-view');
  };
  btnCompact.onclick = () => {
    storyboardViewMode = 'compact';
    localStorage.setItem('vf-storyboard-view', 'compact');
    btnCompact.classList.add('active');
    btnGrid.classList.remove('active');
    grid.classList.add('compact-view');
  };
  viewToggle.append(btnGrid, btnCompact);

  const statsPill = element("span", `${totalScenes} scenes · ~${totalMin} min`, "storyboard-stats-pill");
  statsPill.id = "storyboard-stats-pill";

  const jumpSelect = element("select", undefined, "toolbar-select jump-select");
  jumpSelect.id = "storyboard-jump-select";
  const jumpDefault = element("option", "Jump to scene...");
  jumpDefault.value = "";
  jumpSelect.append(jumpDefault);
  state.doc.scenes.forEach((sc, i) => {
    const opt = element("option", `Scene ${i + 1}: ${(sc.headline || '').slice(0, 32)}...`);
    opt.value = sc.uid;
    jumpSelect.append(opt);
  });
  jumpSelect.onchange = () => {
    if (!jumpSelect.value) return;
    const targetCard = grid.querySelector(`[data-uid="${jumpSelect.value}"]`);
    if (targetCard) {
      targetCard.scrollIntoView({ behavior: 'smooth', block: 'center' });
      targetCard.classList.add('scene-card-highlight');
      setTimeout(() => targetCard.classList.remove('scene-card-highlight'), 1600);
    }
    jumpSelect.value = "";
  };

  rightTools.append(viewToggle, statsPill, jumpSelect);
  toolbar.append(leftTools, rightTools);
  box.append(toolbar);

  // Storyboard Grid
  const grid = element("div", undefined, `storyboard-grid ${storyboardViewMode === 'compact' ? 'compact-view' : ''}`);
  state.doc.scenes.forEach((s, i) =>
    grid.append(storyboardCard(s, i, null, state.project.motion_urls?.[s.uid]))
  );
  box.append(grid);

  // Floating Action Dock at bottom of viewport
  // The dock lives inside the storyboard section, so it disappears whenever the storyboard is hidden
  // (another project, a new video, the simple view) instead of staying on every page.
  $("storyboard-floating-dock")?.remove();
  const floatingBar = element("div", undefined, "storyboard-floating-dock");
  floatingBar.id = "storyboard-floating-dock";
  box.append(floatingBar);

  const dockInfo = element("div", undefined, "floating-dock-info");
  dockInfo.append(element("strong", state.doc.title || state.project.topic), element("span", `${totalScenes} scenes · ~${totalMin}m`),
    element("span", state.dirty ? '● Unsaved edits' : '✓ Saved', `dock-status-dot ${state.dirty ? 'is-dirty' : 'is-saved'}`));

  const dockActions = element("div", undefined, "floating-dock-actions");
  const dockSave = element("button", "Save", "secondary");
  dockSave.type = "button";
  dockSave.disabled = !state.dirty;
  dockSave.onclick = () => $("save").click();

  const dockApprove = element("button", "🎬 Approve & Render Now", "primary");
  dockApprove.type = "button";
  dockApprove.onclick = () => approve.click();

  dockActions.append(dockSave, dockApprove);
  floatingBar.append(dockInfo, dockActions);
  floatingBar.hidden = false;

  filterStoryboardCards();
}
function renderChapterStoryboard(box, p) {
  box.append(
    element(
      "p",
      "Review each chapter scene before approving the storyboard. Play scene renders just that scene; full-video exports remain behind approval.",
      "helper",
    ),
  );
  p.chapter_details.forEach((c, i) => {
    const chapter = element("details");
    chapter.open = i === 0;
    chapter.append(element("summary", c.title));
    box.append(chapter);
    const doc = state.longDraft.documents[c.id];
    if (!doc) {
      chapter.append(element("p", "Generate the chapter script first."));
      return;
    }
    appendStylePreview(chapter, c, doc.scenes[0]?.uid);
    appendVisualWarnings(chapter, c.quality);
    const grid = element("div", undefined, "storyboard-grid");
    doc.scenes.forEach((s, i) =>
      grid.append(storyboardCard(s, i, c.id, c.motion_urls?.[s.uid])),
    );
    chapter.append(grid);
  });
  lockControls();
}
const originalWorkspaceRender = renderWorkspace;
renderWorkspace = function () {
  originalWorkspaceRender();
  if (!state.project?.long_video) renderStoryboardReview();
  lockControls();
};
const originalLockControls = lockControls;
lockControls = function () {
  originalLockControls();
  document
    .querySelectorAll(
      ".storyboard-card button,.storyboard-card input,.storyboard-card select,.storyboard-card textarea,#approve-storyboard,.style-preview-button",
    )
    .forEach(
      (e) =>
        (e.disabled =
          state.busy || state.pending || e.dataset.blocked === "true"),
    );
  if (
    state.project?.review_required &&
    (!state.project.storyboard_approved || state.dirty)
  ) {
    $("render").disabled = true;
    $("draft-render").disabled = true;
  }
};
const originalDirty = dirty;
dirty = function () {
  originalDirty();
  if (!state.project?.long_video) renderStoryboardReview();
  lockControls();
};
const originalInputModeChange = $("input-mode").onchange;
$("input-mode").onchange = () => {
  originalInputModeChange();
  if ($("input-mode").value !== "long") {
    $("create-submit").textContent = "Create storyboard";
    $("input-help").textContent +=
      " You will review the storyboard before narration and full rendering.";
  }
};
$("create-submit").textContent = "Create storyboard";
$("input-help").textContent =
  "The local model prepares your script and visual plan. Review the storyboard, preview individual scenes, then approve and export.";
document.querySelector('label[for="new-profile"]').textContent =
  "Export quality after review";

function appendVisualWarnings(box, quality) {
  for (const issue of quality?.issues || []) {
    if (
      ["repeated_layout", "visual_text_density", "static_explanation", "example_narration", "example_token_count", "example_unsupported_number"].includes(
        issue.code,
      )
    )
      box.append(
        element("p", `Scene ${issue.scene}: ${issue.message}`, "helper"),
      );
  }
}
function appendStylePreview(box, p, uid) {
  const b = element(
    "button",
    "Preview video style (30-60s)",
    "secondary style-preview-button",
  );
  b.onclick = () =>
    guarded(async () => {
      if (uid) await longTask("long_scene_style_preview", uid);
      else {
        await save();
        await api(`/api/projects/${state.project.id}/task`, {
          revision: state.project.revision,
          action: "style_preview",
        });
        state.busy = true;
        await poll();
      }
    });
  box.append(
    b,
    element(
      "p",
      "A varied sample of consecutive scenes, with complete narration. Short scripts produce shorter samples. Chapter previews sample this chapter.",
      "helper",
    ),
  );
  if (p.style_url && !state.dirty) {
    const video = element("video", undefined, "style-sample");
    video.controls = true;
    video.preload = "metadata";
    video.src = p.style_url;
    video.style.width = "100%";
    video.style.maxWidth = "800px";
    box.append(video);
  }
}


function appendWorkedEditor(card,scene,index,chapter) {
  const box=element('details');
  box.open=!!scene.visual.worked;
  box.append(element('summary','Animated LLM worked example'));
  box.append(element('p','Use real tokenizer output and one local-model continuation. Assign one action per narration sentence. Processing is schematic; reveal speed is illustrative.','helper'));
  const controls=element('div');
  const toggle=element('button',scene.visual.worked?'Remove example':'Add example','secondary');
  const draw=()=>{
    controls.replaceChildren();
    toggle.textContent=scene.visual.worked?'Remove example':'Add example';
    const spec=scene.visual.worked;
    if(!spec)return;
    for(const [key,title,max] of [['input','Example input',80],['label','Example label',40]]) {
      const label=element('label',title),input=element('input');
      input.value=spec[key];input.maxLength=max;input.setAttribute('aria-label',`Scene ${index+1} ${title}`);
      input.oninput=()=>{spec[key]=input.value;status.textContent='Save and prepare to check this example.';boardChange(card);};
      label.append(input);controls.append(label);
    }
    const doc=chapter?state.longDraft?.documents?.[chapter]:state.doc;
    const previous=doc?.scenes?.[index-1]?.visual?.worked;
    if(previous){const copy=element('button','Use previous scene input','secondary');copy.onclick=()=>{spec.input=previous.input;spec.label=previous.label;boardChange(card);draw();};controls.append(copy);}
    const parts=scene.narration.replace(/\b(?:Mr|Mrs|Ms|Dr|Prof|e\.g|i\.e|[A-Z])\./g,m=>m.replaceAll('.','\u2024')).split(/(?<=[.!?])\s+(?=[A-Z0-9"\u201c])/).filter(s=>s.trim()).map(s=>s.replaceAll('\u2024','.'));
    controls.append(element('p','Sentence cues: '+parts.map((s,i)=>`${i+1}. ${s}`).join(' '),'helper'));
    spec.steps.forEach((step,i)=>{
      const row=element('div',undefined,'storyboard-actions');
      const action=element('select');action.setAttribute('aria-label',`Example action ${i+1}`);
      for(const [value,title] of [['tokens','Show tokens'],['ids','Show token IDs'],['process','Schematic processing'],['generate','Reveal continuation']]){const option=element('option',title);option.value=value;action.append(option);}
      action.value=step.action;action.onchange=()=>{step.action=action.value;boardChange(card);};
      const cue=element('input');cue.type='number';cue.min='1';cue.max=String(parts.length);cue.value=String(step.sentence+1);cue.setAttribute('aria-label',`Narration sentence for action ${i+1}`);
      cue.onchange=()=>{step.sentence=Number(cue.value)-1;boardChange(card);};
      const remove=element('button','Remove step','secondary');remove.dataset.blocked=String(spec.steps.length===1);remove.disabled=spec.steps.length===1;remove.onclick=()=>{spec.steps.splice(i,1);boardChange(card);draw();};
      row.append(action,element('span','Sentence'),cue,remove);controls.append(row);
    });
    if(spec.steps.length<4&&(spec.steps.at(-1)?.sentence??-1)+1<parts.length){const add=element('button','Add step','secondary');add.onclick=()=>{spec.steps.push({action:['tokens','ids','process','generate'][spec.steps.length],sentence:(spec.steps.at(-1)?.sentence??-1)+1});boardChange(card);draw();};controls.append(add);}
    const info=chapter?state.project.chapter_details?.find(c=>c.id===chapter):state.project;
    const measured=info?.worked_examples?.[scene.uid];
    const status=element('p',measured?.ready&&measured.input===spec.input?`${measured.token_count} measured tokens from ${measured.model}. Continuation: ${measured.continuation}`:'Save, then use Prepare example or Play scene to measure this input.','helper');
    controls.append(status);
  };
  toggle.onclick=()=>{
    if(scene.visual.worked)delete scene.visual.worked;
    else scene.visual.worked={input:'The cat sat on the',label:'Sentence example',steps:[{action:'tokens',sentence:0}]};
    boardChange(card);
    // Rebuild the scene to update task buttons and example controls together.
    card.replaceWith(storyboardCard(scene,index,chapter,null));
  };
  box.append(toggle,controls);card.append(box);draw();
}
