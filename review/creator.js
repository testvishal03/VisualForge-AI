"use strict";
let creatorMode='prompt';
const progressByJob=new Map();
const creatorDraftKey='visualforge.creationDraft';
function rememberCreator(){
  try{localStorage.setItem(creatorDraftKey,JSON.stringify({mode:creatorMode,prompt:$('studio-topic').value,script:$('studio-script').value,title:$('studio-title').value,profile:$('studio-profile').value}));}catch{}
}
function updateCreatorInput(){
  const script=creatorMode==='script',text=$('studio-script').value.trim(),words=text?text.split(/\s+/).length:0;
  $('studio-prompt-group').hidden=script;$('studio-script-group').hidden=!script;
  document.querySelectorAll('.mode-tab').forEach(b=>{const active=b.dataset.mode===creatorMode;b.classList.toggle('active',active);b.setAttribute('aria-pressed',String(active));});
  $('prompt-char-count').textContent=$('studio-topic').value.length;
  $('script-stats').textContent=`${words.toLocaleString()} words | Duration follows your narration`;
  $('auto-length-note').textContent=script?(words?`About ${Math.max(1,Math.round(words/135*60))} seconds of speech, plus pauses. Final length is measured from the narration.`:'Video length follows your script. Paste it to see an estimate.'):'AI drafts to the scope of your idea. Final duration follows the script and recorded narration.';
  rememberCreator();
  scheduleScriptCheck();
}
/** Check the pasted script as the user types: same scene rules as Prepare, plus pronunciation checks. */
let scriptCheckTimer=null,scriptCheckSeq=0;
function scheduleScriptCheck(){
  clearTimeout(scriptCheckTimer);
  const text=$('studio-script').value;
  if(creatorMode!=='script'||!text.trim()){$('script-check').hidden=true;return;}
  scriptCheckTimer=setTimeout(async()=>{
    const seq=++scriptCheckSeq;
    try{const result=await api('/api/check-script',{text,title:$('studio-title').value.trim()||null,workspace:state.spaceId||null});if(seq===scriptCheckSeq)renderScriptCheck(result);}
    catch{if(seq===scriptCheckSeq)$('script-check').hidden=true;}
  },700);
}
/**
 * Join an AI's "continue" reply to an answer that was cut off. The reply may repeat the end of the answer,
 * restart the unfinished block, or carry on mid-line; each is joined without duplicating anything.
 */
function joinContinuation(first,more){
  let a=first.replace(/\s+$/,''),b=more.replace(/^\s+/,'');
  b=b.replace(/^(?:sure|okay|ok|certainly|of course|here(?:'s| is)|continuing|continued)\b[^\n]*\n+/i,'').replace(/^\s+/,'');
  // 1. The reply repeats the answer's last lines: join where the end of the answer is the start of the reply.
  for(let i=Math.max(0,a.length-3000);i<=a.length-20;i++){
    if(b.startsWith(a.slice(i)))return a.slice(0,i)+b;
  }
  // 2. The reply starts with text the answer already has: cut the answer where that text last begins.
  const probe=b.slice(0,80).trim();
  if(probe.length>=20){const at=a.lastIndexOf(probe);if(at>=0)return a.slice(0,at)+b;}
  // 3. The reply starts a block again while the answer ends inside one: the unfinished block goes.
  if(/^(?:```|code snippet|json\b|\{)/i.test(b)){
    const at=Math.max(...['```visual','```json','Code snippet','{"elements"','{\n  "elements"'].map(s=>a.lastIndexOf(s)));
    if(at>=0)return `${a.slice(0,at).replace(/\s+$/,'')}\n\n${b}`;
  }
  // 4. The reply carries on where the answer stopped (mid-word or mid-line).
  return /[.!?}\]`]$/.test(a)?`${a}\n\n${b}`:a+b;
}
/** Problems an AI chat should fix: errors, warnings and clarity notes, minus those fixed here with one click. */
function fixableIssues(r){
  return r.issues.filter(i=>!i.fix&&(i.level==='error'||i.level==='warning'||/^(Clarity|Visual): /.test(i.message)));
}
/** A follow-up prompt that fixes only the listed problems and returns the whole script in the same format. */
function fixPrompt(issues,script){
  const byScene=new Map();
  for(const i of issues){const key=i.scene||0;if(!byScene.has(key))byScene.set(key,[]);byScene.get(key).push(i);}
  const lines=['Revise the video script below. Fix ONLY the problems listed here and keep everything else exactly as it is:',
    'the same paragraphs in the same order, every ```visual block, and the ```publish block (unless a problem below is about them).',''];
  for(const [scene,list] of [...byScene].sort((a,b)=>a[0]-b[0])){
    // With visual blocks every paragraph is one scene; plain scripts may join short paragraphs.
    lines.push(!scene?'Whole script:':script.includes('```visual')?`Scene ${scene} (paragraph ${scene}):`:`Scene ${scene}:`);
    for(const i of list){
      lines.push(`- ${i.message.replace(/^(Clarity|Visual): /,'')}`);
      if(i.path)lines.push(`  Validation location: ${i.path}`);
      if(i.excerpt)lines.push(`  The sentence: "${i.excerpt}"`);
    }
    lines.push('');
  }
  lines.push('How to fix clarity problems: explain a term in the sentence where it is first spoken ("A label is the right answer for one example."),',
    'give new ideas a concrete example with real numbers or an everyday comparison, keep sentences under 25 words, start each paragraph by',
    'naming its subject, and give every new term a label in that scene\'s visual block. Keep the narration natural and the same length.',
    'How to fix visual problems: at most 9 labelled items on screen at once (give earlier ones an "out" when the scene moves on),',
    'at least 0.6 seconds ("delay") between items appearing, labels of 1-5 words in the narration\'s own words, numbers that are spoken shown on screen.','',
    'Output the whole revised script in the same format (each paragraph followed by its ```visual block, then the ```publish block),',
    'with no comments before or after it.','','Current script:','',script.trim());
  return lines.join('\n');
}
function renderScriptCheck(r){
  const box=$('script-check');box.replaceChildren();box.hidden=false;
  const counts=['error','warning'].map(l=>r.issues.filter(i=>i.level===l).length);
  const minutes=r.minutes>=1?`about ${r.minutes} min`:`about ${Math.round(r.minutes*60)} s`;
  box.append(element('h3',r.scenes?`Script check · ${r.scenes} scene${r.scenes===1?'':'s'} · ${minutes} of narration`:`Script check · ${minutes} of narration`));
  if(r.score&&r.scenes){
    // One number to compare drafts of the same episode from different AI chats.
    const s=r.score,tone=s.value>=85?'clear':s.value>=70?'good':s.value>=50?'work':'poor';
    const line=element('div',undefined,`clarity-score ${tone}`);
    line.append(element('strong',`Clarity score ${s.value}/100 · ${s.label}`),
      element('span',` ${[s.errors&&`${s.errors} error${s.errors===1?'':'s'}`,s.warnings&&`${s.warnings} warning${s.warnings===1?'':'s'}`,
        s.notes&&`${s.notes} clarity note${s.notes===1?'':'s'}`,s.unexplained&&'terms left unexplained'].filter(Boolean).join(' · ')||'nothing to fix'}. Compare drafts from different AI chats: keep the higher score.`,'helper'));
    box.append(line);
  }
  if(r.estimate){
    const e=r.estimate,m=Math.max(1,Math.round(e.seconds/60)),p=e.parts,mins=s=>s<90?`${Math.round(s)} s`:`${Math.round(s/60)} min`;
    box.append(element('p',`Generating takes about ${m} min on this computer (visual planning ${mins(p.planning)}, voice ${mins(p.voice)}, rendering ${mins(p.render)}). Edits later re-render only the scenes that change.`,'check-estimate'));
  }
  if(r.clarity&&(r.clarity.terms||r.clarity.series_terms))box.append(clarityLine(r.clarity));
  if(!r.issues.length)box.append(element('p','No problems found. Every word will be narrated as written.','check-good'));
  const list=element('ul');
  for(const issue of r.issues){
    const li=element('li',undefined,issue.level);
    if(issue.scene)li.append(element('span',`Scene ${issue.scene}`,'check-scene'));
    li.append(document.createTextNode(issue.message));
    if(issue.excerpt)li.append(element('q',issue.excerpt));
    if(issue.fix){
      const button=element('button',issue.fix.replace?`Apply: “${issue.fix.replace}”`:'Remove it','secondary check-fix');
      button.type='button';button.onclick=()=>applyScriptFixes([issue.fix]);
      li.append(button);
    }
    list.append(li);
  }
  if(r.issues.length)box.append(list);
  if(r.layout_fixes?.length){
    // Overlaps the studio moves apart by itself when the video is made: listed so nothing surprises.
    const fixed=element('ul',undefined,'check-layout-fixes');
    for(const f of r.layout_fixes){const li=element('li');li.append(element('span',`Scene ${f.scene}`,'check-scene'),document.createTextNode(f.message));fixed.append(li);}
    box.append(element('p','Layout fixed automatically:','check-highlights'),fixed);
  }
  if(r.color_fixes?.length){
    // Colours matched to the rest of the series when the video is made, so one idea keeps one colour.
    const fixed=element('ul',undefined,'check-layout-fixes');
    for(const f of r.color_fixes){const li=element('li');li.append(element('span',`Scene ${f.scene}`,'check-scene'),document.createTextNode(f.message));fixed.append(li);}
    box.append(element('p','Colours matched to your series:','check-highlights'),fixed);
  }
  const fixes=r.issues.filter(i=>i.fix).map(i=>i.fix);
  if(fixes.length>1){
    const all=element('button',`Apply all ${fixes.length} fixes`,'secondary check-fix');
    all.type='button';all.onclick=()=>applyScriptFixes(fixes);
    box.append(all);
  }
  if(r.issues.some(i=>/cut off/.test(i.message))){
    // The AI stopped mid-answer: paste its "continue" reply here instead of re-copying the whole chat.
    const more=element('div',undefined,'check-continue');
    const label=element('label','Paste the continuation');label.htmlFor='check-continue-text';
    const text=element('textarea');text.id='check-continue-text';text.rows=4;
    text.placeholder='In the same chat, ask: continue the script and the publish block. Paste its reply here.';
    const join=element('button','Join to the script','primary');join.type='button';
    join.onclick=()=>{
      if(!text.value.trim())return;
      $('studio-script').value=joinContinuation($('studio-script').value,text.value);
      rememberCreator();updateCreatorInput();scheduleScriptCheck();
    };
    more.append(label,text,join);box.append(more);
  }
  const askable=fixableIssues(r);
  if(askable.length){
    // One click: a follow-up prompt for any AI chat that fixes exactly these problems and nothing else.
    const row=element('div',undefined,'check-ai-fix');
    const copy=element('button',`Copy fix prompt for AI (${askable.length} problem${askable.length===1?'':'s'})`,'primary check-fix');copy.type='button';
    const note=element('span','Paste it into Claude, ChatGPT or Gemini, then paste the answer back here.','helper');note.setAttribute('role','status');
    copy.onclick=async()=>{
      try{await navigator.clipboard.writeText(fixPrompt(askable,$('studio-script').value));note.textContent='Copied. Paste it into your AI chat, then paste its answer into the script box.';}
      catch{note.textContent='Could not copy. Allow clipboard access for this page and try again.';}
    };
    row.append(copy,note);box.append(row);
  }
  const drawn=(r.highlights||[]).filter(h=>h.kind==='canvas'),others=(r.highlights||[]).filter(h=>h.kind!=='canvas');
  if(others.length)box.append(element('p','Animations: '+others.map(h=>`scene ${h.scene} ${h.label.toLowerCase()} (${h.note})`).join(' · '),'check-highlights'));
  if(drawn.length){
    // Hand-designed scenes: preview any one in seconds, edit its block above, preview again.
    const row=element('div',undefined,'check-previews');row.append(element('span','Preview a scene: ','helper'));
    for(const h of drawn){const b=element('button',String(h.scene),'secondary check-fix');b.type='button';b.title=`Preview scene ${h.scene}`;b.onclick=()=>previewScene(h.scene,b);row.append(b);}
    box.append(row);
    const player=element('div',undefined,'check-player');player.id='scene-preview-player';player.hidden=true;box.append(player);
  }
  if(counts[0])box.append(element('p',`Fix the ${counts[0]===1?'error':'errors'} above before preparing.`,'helper'));
}
/** Render one hand-designed scene quickly (estimated timing, no voice) and play it inline. */
async function previewScene(number,button){
  const player=$('scene-preview-player');if(!player)return;
  const label=button.textContent;button.disabled=true;button.textContent='…';
  player.hidden=false;player.replaceChildren(element('p',`Rendering a preview of scene ${number}…`,'helper'));
  try{
    const result=await api('/api/scene-preview',{text:$('studio-script').value,scene:number,title:$('studio-title').value.trim()||'Preview'});
    const video=element('video');video.src=result.url;video.controls=true;video.autoplay=true;video.muted=true;
    player.replaceChildren(element('p',`Scene ${number} preview: timing is estimated from the words; the real video follows the voice.`,'helper'),video);
  }catch(error){player.replaceChildren(element('p',error.message,'helper'));}
  finally{button.disabled=false;button.textContent=label;}
}
/** Apply checker fixes to the script box, then check again. */
function applyScriptFixes(fixes){
  const box=$('studio-script'),result=applyFixes(box.value,fixes);
  if(!result.applied)message('The script changed since it was checked. The check will refresh.');
  else box.value=result.text;
  updateCreatorInput();
}
function newCreator(){
  if(state.busy||state.pending)return;
  if((state.dirty||state.reviewDirty)&&!confirm('Discard unsaved video edits?'))return;
  state.reviewDirty=false;
  state.project=null;state.doc=null;state.dirty=false;state.selected=null;
  localStorage.removeItem('visualforge.active');document.body.classList.add('simple-mode');
  creatorMode='prompt';
  for(const id of ['studio-topic','studio-script','studio-title'])$(id).value='';
  updateCreatorInput();
  workspaceOptions();renderWorkspace();renderCreator();window.scrollTo({top:0,behavior:'smooth'});$('studio-topic').focus();
}
function renderCreator(){
  const project=state.project,live=state.job?.project===project?.id?state.job:null;
  const job=live&&live.status!=='idle'?live:project?.last_job;
  const running=job?.status==='running',previewing=running&&['opening_preview','visual_preview','propose_visual','motion','long_scene_motion','story_preview'].includes(job?.action),currentUrl=!state.dirty&&(project?.video_url||project?.draft_url);
  const previous=!currentUrl&&!running&&project?.previous_export_url;
  const url=currentUrl||previous;
  $('creator-result').hidden=!project;
  $('creator-current').hidden=!(state.job?.status==='running'&&state.job.project!==project?.id);
  renderScriptReview(project,running);
  renderPlaylistSuggestion();
  if(!project)return;
  $('creator-finish').hidden=!currentUrl||!!project.accepted;
  $('creator-revise').hidden=!url;
  $('creator-player-shell').hidden=previewing||!url&&!running;
  $('creator-title').textContent=state.doc?.title||project.topic;
  const measured=project.duration?.measured_seconds??project.long_duration?.measured_seconds;
  const runtime=Math.round(measured||0);
  const planned=project.source?.length_plan;
  const target=live?.target_minutes||planned?.minutes||(project.source?.mode==='script'?project.source.minutes:null);
  $('creator-duration').textContent=measured?`${Math.floor(runtime/60)}:${String(runtime%60).padStart(2,'0')} · ${currentUrl?(project.video_url?'1080p video':'720p video'):'measured narration and pauses'}`:target?`${project.source?.mode==='script'?'Estimated from your script: about':'AI planned about'} ${Number(target).toFixed(1)} minutes${planned?.reason?' · '+planned.reason:''}`:'Length will follow your content and narration.';
  $('creator-eyebrow').textContent=previewing?'CREATING A VISUAL PREVIEW':project.accepted?'FINISHED':project.source?.approval_required&&!url&&!running?'REVIEW YOUR LESSON':previous?'PREVIOUS EXPORT - GENERATE TO APPLY UPDATES':url?'100% COMPLETE - READY TO WATCH':running?'CREATING YOUR VIDEO':'YOUR VIDEO';
  $('creator-progress').hidden=!running;
  if(running){
    const progress=generationProgress(job,progressByJob.get(job.id)||0);progressByJob.set(job.id,progress.pct);
    $('creator-phase').textContent=state.offline?'Reconnecting to the local engine':previewing?'Preparing your visual preview':progress.label;
    $('creator-detail').textContent=state.offline?'Your job may still be running. Keep the local server open.':'You can return to this page. Keep the laptop awake and the local engine running.';
    $('creator-percent').textContent=`${progress.pct}%`;$('creator-fill').style.width=`${progress.pct}%`;
    $('creator-meter').setAttribute('aria-valuenow',progress.pct);
    $('creator-elapsed').textContent=`Estimated progress · ${Math.floor((job.elapsed_seconds||0)/60)}m ${(job.elapsed_seconds||0)%60}s elapsed`;
    [...$('creator-stages').children].forEach((e,i)=>{e.classList.toggle('done',i<progress.stage);e.classList.toggle('current',i===progress.stage);});
  }
  const player=$('creator-player');player.hidden=!url;
  $('creator-placeholder').hidden=!!url;
  if(url&&player.getAttribute('src')!==url)player.src=url;
  // The cover shows before playback; otherwise the first frame (often dark) would.
  const poster=project.publish?.thumbnail_url;
  if(poster&&player.getAttribute('poster')!==poster)player.poster=poster;else if(!poster)player.removeAttribute('poster');
  if(!url&&player.hasAttribute('src')){player.pause();player.removeAttribute('src');player.load();}
  const failed=job?.status==='failed',cancelled=job?.status==='cancelled';
  $('creator-placeholder-title').textContent=running?'Your video is taking shape':failed?'Let’s get your video finished':cancelled?'Generation cancelled':'Ready for the next step';
  $('creator-placeholder-note').textContent=running?'The finished video will appear here automatically.':cancelled?'Completed stages are saved. Retry to continue.':project.source?.approval_required?'Review the script above, then approve it to generate your video.':'Generate the video, or open the editor to adjust your content.';
  $('creator-error').hidden=!failed;$('creator-error-detail').textContent=failed?job.error||'Generation failed. Retry or open the editor to review your content.':'';
  $('creator-download').hidden=!url;if(url){$('creator-download').href=url;$('creator-download').download=fileStem(state.doc?.title||project.topic)+'.mp4';}
  renderPublishKit(project,!!url&&!running);
  $('creator-retry').hidden=running||!!currentUrl||!!(project.source?.approval_required&&!(failed&&job?.action==='auto_generate')&&(!project.long_video&&project.document||project.chapter_details?.length&&project.chapter_details.every(c=>c.script)));
  $('creator-retry').textContent=project.source?.approval_required&&failed&&job?.action==='auto_generate'?'Retry script preparation':previous?'Generate updated video':failed||cancelled?'Retry generation':'Generate video';
  $('creator-edit').hidden=!document.body.classList.contains('simple-mode');
  $('creator-back').hidden=document.body.classList.contains('simple-mode');
  for(const id of ['creator-new','creator-edit','creator-retry','creator-finish','creator-revise','creator-delete','creator-settings','visual-preview-btn'])$(id).disabled=state.busy||state.pending;
  $('creator-cancel').disabled=!!state.cancelling;
  $('creator-cancel').textContent=state.cancelling?'Cancelling…':'Cancel generation';
}
const creatorOriginalRender=renderWorkspace;
renderWorkspace=function(){creatorOriginalRender();renderCreator();};
const creatorOriginalLock=lockControls;
lockControls=function(){creatorOriginalLock();document.querySelectorAll('#welcome input,#welcome textarea,#welcome select,#welcome button,#script-review button,#script-review textarea').forEach(e=>e.disabled=state.busy||state.pending);};
document.querySelectorAll('.mode-tab').forEach(b=>b.onclick=()=>{creatorMode=b.dataset.mode;updateCreatorInput();});
document.querySelectorAll('.prompt-chip').forEach(b=>b.onclick=()=>{$('studio-topic').value=b.dataset.prompt;updateCreatorInput();$('studio-topic').focus();});
for(const id of ['studio-topic','studio-script','studio-title','studio-profile'])$(id).oninput=updateCreatorInput;
$('studio-script-file').onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  if(file.size>1500000){message('Upload up to 1.5 MB of script text at a time. Long scripts become chapters automatically.');return;}
  try{const text=await file.text();$('studio-script').value=text;updateCreatorInput();}catch(error){message(error.message);}
};
$('studio-generate-btn').onclick=()=>guarded(async()=>{
  const text=$(creatorMode==='script'?'studio-script':'studio-topic').value.trim();
  if(!text){message('Enter your idea or paste a script first.');return;}
  const words=text.split(/\s+/).length;

  const project=await api('/api/projects',{mode:creatorMode,text,title:$('studio-title').value.trim()||undefined,profile:$('studio-profile').value,workspace_id:$('studio-workspace').value||undefined,automatic:true,approval_required:true});
  state.busy=true;state.cancelling=false;await openProject(project.id);await poll();
});
for(const id of ['new-project','creator-new'])$(id).onclick=newCreator;
$('creator-edit').onclick=()=>{document.body.classList.remove('simple-mode');renderCreator();};
$('creator-back').onclick=()=>{document.body.classList.add('simple-mode');renderCreator();};
$('creator-cancel').onclick=async()=>{if(state.cancelling)return;state.cancelling=true;renderCreator();try{await api('/api/cancel',{});}catch(e){state.cancelling=false;message(e.message);}await poll();};
$('creator-retry').onclick=()=>guarded(async()=>{
  await save();
  const p=state.project;
  if(!p.source?.automatic&&p.long_video){document.body.classList.remove('simple-mode');renderCreator();message('Use the chapter editor to continue this existing chapter project.');return;}
  if(!p.source?.automatic&&p.document){state.project=await api(`/api/projects/${p.id}/approve`,{revision:p.revision});}
  await api(`/api/projects/${p.id}/task`,{revision:state.project.revision,action:p.source?.automatic?'auto_generate':p.document?(p.source?.profile==='final'?'render':'render_draft'):'generate'});
  state.busy=true;state.cancelling=false;await poll();
});
try{const draft=JSON.parse(localStorage.getItem(creatorDraftKey)||'null');if(draft){creatorMode=draft.mode==='script'?'script':'prompt';$('studio-topic').value=draft.prompt||'';$('studio-script').value=draft.script||'';$('studio-title').value=draft.title||'';$('studio-profile').value=draft.profile==='final'?'final':'draft';}}catch{}
updateCreatorInput();
lockControls();

$('creator-current').onclick=()=>guarded(()=>openProject(state.job.project));

function renderPlaylistSuggestion(){
  const w=state.spaces.find(w=>w.id===$('studio-workspace').value);
  $('playlist-suggestion').hidden=!w?.next_topic&&!w?.active_project&&!w?.upcoming_topic;
  // Which episode the copied prompt is for: the next topic with no video yet, or any topic chosen here.
  const picker=$('playlist-prompt-topic'),made=new Set((w?.made_topics||[]).map(t=>t.trim().toLowerCase()));
  const topics=w?.topics||[];
  picker.parentElement.hidden=!topics.length;
  if(picker.dataset.space!==(w?.id||'')||picker.options.length!==topics.length){
    picker.replaceChildren(...topics.map((t,i)=>{const o=element('option',`${i+1}. ${t}${made.has(t.trim().toLowerCase())?'  ✓ made':''}`);o.value=t;return o;}));
    picker.value=w?.next_topic||w?.upcoming_topic||topics[0]||'';picker.dataset.space=w?.id||'';
  }
  $('playlist-next-label').textContent=w?.active_project?'Your current video is still in review. Refine it before moving on.':w?.next_topic?`Next lesson: ${w.next_topic}`:'';
  $('playlist-use-next').textContent=w?.active_project?'Continue current video':'Use suggested topic';
  loadQueue().catch(()=>{});
}
$('studio-workspace').addEventListener('change',renderPlaylistSuggestion);

/** Episode queue: scripts for a playlist made one after another, each ending in its publish kit. */
const QUEUE_LABELS={waiting:'Waiting',running:'Generating',done:'Ready for review',failed:'Failed'};
let queueTimer=null;
async function loadQueue(){
  const w=state.spaces?.find(w=>w.id===$('studio-workspace').value),box=$('episode-queue');
  box.hidden=w?.kind!=='series';
  if(box.hidden){clearTimeout(queueTimer);return;}
  renderQueue((await api('/api/queue')).filter(row=>row.workspace_id===w.id));
}
function renderQueue(rows){
  const list=$('queue-list');list.replaceChildren();
  rows.forEach((row,i)=>{
    const item=element('li',null,`queue-item ${row.status}`);
    item.append(element('span',row.title||row.name||`Pasted script (${row.words} words)`,'queue-name'),element('span',QUEUE_LABELS[row.status]||row.status,'queue-status'));
    if(row.error)item.append(element('span',row.error,'queue-error helper'));
    const actions=element('span',null,'queue-actions');
    const act=(label,action)=>{const b=element('button',label,'text-button');b.type='button';b.onclick=()=>guarded(async()=>{await api(`/api/queue/${row.id}/${action}`,{});await loadQueue();});actions.append(b);};
    if(row.status==='done'&&row.project){const b=element('button','Open','text-button');b.type='button';b.onclick=()=>guarded(()=>openProject(row.project));actions.append(b);}
    if(row.status==='failed'){act('Retry','retry');if(row.project){const b=element('button','Open','text-button');b.type='button';b.onclick=()=>guarded(()=>openProject(row.project));actions.append(b);}}
    if(row.status==='waiting'&&i>0)act('Move up','up');
    if(row.status!=='running')act('Remove','remove');
    item.append(actions);list.append(item);
  });
  const left=rows.filter(r=>r.status==='waiting'||r.status==='running').length;
  $('queue-note').textContent=rows.length?`${left} to make, ${rows.filter(r=>r.status==='done').length} ready`:'Nothing queued yet.';
  clearTimeout(queueTimer);
  if(left)queueTimer=setTimeout(()=>guarded(loadQueue),10000);
}
async function queueScripts(scripts){
  const w=$('studio-workspace').value;
  const rows=await api('/api/queue',{workspace_id:w,scripts,profile:$('studio-profile').value});
  renderQueue(rows.filter(row=>row.workspace_id===w));
  $('queue-note').textContent=`Queued ${scripts.length} episode${scripts.length>1?'s':''}. `+$('queue-note').textContent;
}
$('queue-add-script').onclick=()=>guarded(async()=>{
  const text=$('studio-script').value.trim();
  if(!text){creatorMode='script';updateCreatorInput();throw new Error('Paste your AI-generated script into the script box first, then queue it.');}
  await queueScripts([{text,title:$('studio-title').value.trim()||undefined}]);
  $('studio-script').value='';$('studio-title').value='';updateCreatorInput();
});
$('queue-files').onchange=e=>guarded(async()=>{
  const files=[...e.target.files].sort((a,b)=>a.name.localeCompare(b.name,undefined,{numeric:true}));e.target.value='';
  if(files.length)await queueScripts(await Promise.all(files.map(async f=>({text:await f.text(),name:f.name}))));
});
$('queue-update-all').onclick=()=>guarded(async()=>{
  const w=$('studio-workspace').value;
  if(!confirm('Make every outdated video in this playlist again, one after another? Each keeps its script; only the video, thumbnail and Shorts are remade.'))return;
  const rows=await api(`/api/workspaces/${w}/update-all`,{});
  renderQueue(rows.filter(row=>row.workspace_id===w));
});
$('queue-clear').onclick=()=>guarded(async()=>{await api('/api/queue/clear',{});await loadQueue();});
/** Both assistants use the same production contract and playlist context. */
async function copyEpisodePrompt(assistant){
  const w=state.spaces.find(w=>w.id===$('studio-workspace').value);if(!w)return;
  const chosen=$('playlist-prompt-topic').value;
  const minutes=Number($('playlist-prompt-minutes').value)||7;
  // Keep the existing endpoint: its prompt is provider-independent.
  const result=await api(`/api/workspaces/${w.id}/claude-prompt`,{...(chosen?{topic:chosen}:{}),minutes});
  let copied=true;try{await navigator.clipboard.writeText(result.prompt);}catch{copied=false;}
  creatorMode='script';$('studio-title').value=result.topic;updateCreatorInput();
  const fallback=$('playlist-prompt-copy');fallback.hidden=copied;fallback.value=copied?'':result.prompt;
  if(!copied){fallback.focus();fallback.select();}
  $('playlist-prompt-note').textContent=copied?`Prompt for episode ${result.episode??''} "${result.topic}" (${minutes} minutes) copied for ${assistant}. Paste it into ${assistant}, then paste the complete answer into the script box.`:`Copy blocked by the browser. Press Ctrl+C to copy the selected prompt below into ${assistant}, then paste the complete answer into the script box.`;
}
$('playlist-claude-prompt').onclick=()=>guarded(()=>copyEpisodePrompt('Claude'));
$('playlist-chatgpt-prompt').onclick=()=>guarded(()=>copyEpisodePrompt('ChatGPT'));
$('playlist-use-next').onclick=()=>guarded(async()=>{const w=state.spaces.find(w=>w.id===$('studio-workspace').value);if(w?.active_project){await openProject(w.active_project);return;}if(w?.next_topic){creatorMode='prompt';$('studio-topic').value=w.next_topic;updateCreatorInput();}});
let scriptReviewKey='';
function renderScriptReview(p,running){
  const rows=p?.long_video?(p.chapter_details||[]).filter(c=>c.script).map(c=>({id:c.id,title:c.title,script:c.script,visual:c.visual_goal})):p?.document?[{id:'single',title:p.document.title,script:p.document.scenes.map(s=>s.narration).join('\n\n'),visual:p.document.scenes.map(s=>s.headline+' ('+s.visual.kind+')').join(' / ')}]:[];
  const show=rows.length>0;
  $('script-review').hidden=!show;
  if(!show){scriptReviewKey='';return;}
  const words=rows.reduce((sum,r)=>sum+r.script.trim().split(/\s+/).length,0);
  $('script-review-summary').textContent=`${words.toLocaleString()} words | About ${(words/135).toFixed(1)} minutes of speech (estimate). ${(p.long_video?p.script_approved:p.storyboard_approved)?'Current script approved.':'Waiting for your approval.'}`;
  const key=p.id+':'+p.revision;
  if(key!==scriptReviewKey){
    $('script-review').open=!(p.video_url||p.draft_url||p.previous_export_url);
    const box=$('script-review-fields');box.replaceChildren();
    for(const row of rows){const label=element('label',row.title),input=element('textarea');input.rows=10;input.value=row.script;input.oninput=()=>{state.reviewDirty=true;$('creator-finish').disabled=true;};input.dataset.chapter=row.id;input.setAttribute('aria-label',row.title+' narration');label.append(input);box.append(label);}
    renderVisualPlan(p);
    scriptReviewKey=key;
  }
  const preview=p.style_url||(p.chapter_details||[]).find(c=>c.style_url)?.style_url;
  $('visual-preview-area').hidden=!preview;
  if(preview&&$('visual-preview-player').getAttribute('src')!==preview){$('visual-preview-player').src=preview;$('script-review').open=true;}
  if(!preview)$('visual-preview-player').removeAttribute('src');
  renderOpeningReview(p);
  $('script-review').querySelectorAll('button,textarea,input').forEach(e=>e.disabled=!!running||state.busy||state.pending);
  $('opening-approve').disabled=!!running||state.busy||state.pending||!p.opening_review?.url||!!state.reviewDirty||!!state.dirty;
  $('visual-preview-btn').hidden=!!p.opening_review?.required;
  $('script-approve').textContent=p.opening_review?.required&&!p.opening_review.approved?'Approve script & preview opening':'Approve script & render video';
}
function renderOpeningReview(p){
  const opening=p.opening_review||{},player=$('opening-player');
  $('opening-review').hidden=!opening.required&&!opening.url;
  $('opening-status').textContent=opening.url?`${Math.round(opening.seconds)} seconds with measured narration. ${opening.approved?'Opening approved.':'Watch the opening before approving the full video.'}`:'Approve your script to preview roughly the first minute, with complete scenes and synchronized narration.';
  player.hidden=!opening.url;
  if(opening.url&&player.getAttribute('src')!==opening.url){player.src=opening.url;$('script-review').open=true;}
  if(!opening.url&&player.hasAttribute('src')){player.pause();player.removeAttribute('src');player.load();}
  $('opening-approve').hidden=!opening.url;
  $('opening-revision').hidden=!opening.url;
  const notes=$('opening-notes');notes.replaceChildren(...(opening.notes||[]).map(note=>element('li',note)));
}
async function saveReviewedScript(){
  await save();
  let p=state.project;const fields=[...$('script-review-fields').querySelectorAll('textarea')];
  if(p.long_video){state.project=await api(`/api/projects/${p.id}/long-save`,{revision:p.revision,scripts:Object.fromEntries(fields.map(e=>[e.dataset.chapter,e.value]))});}
  else {
    // Preserve scene boundaries and authored visuals through the existing editor.
    const paragraphs=fields[0].value.trim().split(/\n\s*\n/);
    if(paragraphs.length!==p.document.scenes.length)throw new Error('Keep one paragraph per existing scene, or use Edit video to change scene structure.');
    const doc=structuredClone(p.document);doc.scenes.forEach((s,i)=>s.narration=paragraphs[i].trim());
    state.project=await api(`/api/projects/${p.id}/save`,{revision:p.revision,document:doc});state.doc=structuredClone(state.project.document);
  }
  state.dirty=false;state.reviewDirty=false;
}
$('script-save').onclick=()=>guarded(async()=>{await saveReviewedScript();await openProject(state.project.id);});
$('script-approve').onclick=()=>guarded(async()=>{
  await saveReviewedScript();let p=state.project;
  p=await api(`/api/projects/${p.id}/${p.long_video?'long-save':'approve'}`,{revision:p.revision,...(p.long_video?{approve_script:true}:{})});state.project=p;
  const action=p.opening_review?.required&&!p.opening_review.approved?'opening_preview':p.long_video?(p.source.profile==='draft'?'long_render_draft':'long_render'):(p.source.profile==='draft'?'render_draft':'render');
  await api(`/api/projects/${p.id}/task`,{revision:p.revision,action});state.busy=true;await poll();
});
$('opening-approve').onclick=()=>guarded(async()=>{
  if(state.reviewDirty||state.dirty)throw new Error('Save your edits and preview the updated opening before approving.');
  let p=state.project;
  p=await api(`/api/projects/${p.id}/approve-opening`,{revision:p.revision,preview_key:p.opening_review.key});state.project=p;
  await api(`/api/projects/${p.id}/task`,{revision:p.revision,action:p.long_video?(p.source.profile==='draft'?'long_render_draft':'long_render'):(p.source.profile==='draft'?'render_draft':'render')});state.busy=true;await poll();
});
$('opening-edit').onclick=()=>{$('script-review-fields').querySelector('textarea')?.focus();};
$('opening-revise').onclick=()=>guarded(async()=>{
  if(state.reviewDirty||state.dirty)throw new Error('Save narration edits before revising a visual.');
  const p=state.project,uid=p.visual_plan?.scenes?.[0]?.uid;
  const instructions=$('opening-feedback').value.trim();
  if(!instructions)throw new Error('Describe what should change in the first scene.');
  if(!uid)throw new Error('Prepare the visual plan before revising the opening.');
  await api(`/api/projects/${p.id}/task`,{revision:p.revision,action:'propose_visual',uid,instructions});state.busy=true;await poll();
});
$('script-expand').onclick=()=>guarded(async()=>{await saveReviewedScript();const p=state.project;await api(`/api/projects/${p.id}/task`,{revision:p.revision,action:'expand_script'});state.busy=true;await poll();});

const EXPLAINER_NAMES={next_token:'Next-token animation',denoise:'Noise-to-image animation',contrast:'Judge vs. create animation',steps:'Learning steps animation',caveats:'Limitations animation'};
function renderVisualPlan(p){
  const box=$('visual-plan-list');box.replaceChildren();
  const plan=p.visual_plan;if(!plan){box.append(element('p','Prepare your script to see the visual plan.'));return;}
  for(const [i,row] of plan.scenes.entries()){
    const card=element('details',undefined,'visual-plan-row');card.append(element('summary',`${i+1}. ${row.title} - ${row.explainer?EXPLAINER_NAMES[row.explainer]||'Explainer animation':row.kind==='fallback'?'Review fallback':row.kind==='authored'?'Existing demonstration':row.kind.replaceAll('-',' ')}`));
    card.append(element('p',row.question),element('p',`Objects: ${(row.choreography?.objects.map(o=>o.label)||row.objects).join(', ')||'Source text'} | View: ${row.choreography?.layout||row.view} | Transition: ${row.transition}`,'helper'));
    if(row.carry)card.append(element('p',`Continue the example: ${row.carry}`,'helper'));
    for(const step of row.steps)card.append(element('p',`Sentence ${step.sentence+1}: ${step.action} - ${step.text}`));
    if(row.choreography)for(const step of row.choreography.steps)card.append(element('p',`At sentence ${step.sentence+1}: ${step.action} ${step.targets.map(i=>row.choreography.objects[i].label).join(' + ')}`,'helper'));
    const request=element('input');request.type='text';request.maxLength=1000;request.placeholder='For example: focus on the comparison';request.setAttribute('aria-label',`Visual revision for scene ${i+1}`);
    const revise=element('button','Change this visual');revise.type='button';revise.onclick=()=>guarded(async()=>{
      if(state.reviewDirty||state.dirty)throw new Error('Save your script edits before changing a visual.');
      const current=state.project;await api(`/api/projects/${current.id}/task`,{revision:current.revision,action:'propose_visual',uid:row.uid,instructions:request.value||'Use a clear demonstration with objects revealed at the matching narration sentence.'});state.busy=true;await poll();
    });card.append(request,revise);
    box.append(card);
  }
  if(plan.warnings?.length){const notes=element('details');notes.append(element('summary',`${plan.warnings.length} visual review notes`));for(const warning of plan.warnings)notes.append(element('p',`Scene ${warning.scene}: ${warning.message}`,'helper'));box.prepend(notes);}
}
$('visual-preview-btn').onclick=()=>guarded(async()=>{await saveReviewedScript();const p=state.project;await api(`/api/projects/${p.id}/task`,{revision:p.revision,action:'opening_preview'});state.busy=true;await poll();});
$('creator-revise').onclick=()=>guarded(async()=>{if(state.project.accepted){const p=state.project;state.project=await api(`/api/projects/${p.id}/reopen`,{revision:p.revision});await loadSpaces();renderCreator();}$('script-review').open=true;$('script-review').scrollIntoView({behavior:'smooth',block:'start'});});
$('creator-finish').onclick=()=>guarded(async()=>{if(state.dirty||state.reviewDirty)throw new Error('Save edits and render the updated video before marking it finished.');const p=state.project;state.project=await api(`/api/projects/${p.id}/accept`,{revision:p.revision});await openProject(p.id);message('Video marked finished. Your next playlist topic is now available from New video.');});
$('creator-settings').onclick=()=>spaceDialog(state.spaces.find(w=>w.id===state.spaceId));
$('creator-delete').onclick=()=>guarded(async()=>{
  const p=state.project;if(prompt(`Permanently delete "${p.topic}"? This removes its script, edits, chapter files and exported videos. Shared models and narration caches are retained. This cannot be undone. Type DELETE to confirm.`)!=='DELETE')return;
  await api(`/api/projects/${p.id}/delete`,{revision:p.revision,confirmation:'DELETE'});localStorage.removeItem('visualforge.active');state.project=null;state.doc=null;state.dirty=false;await loadSpaces();renderWorkspace();
});
$('creator-result').insertBefore($('creator-player-shell'),$('script-review'));

window.addEventListener("beforeunload",event=>{if(state.reviewDirty){event.preventDefault();event.returnValue="";}});

$("creator-edit").textContent="Advanced scene editor";document.querySelector(".creator-more").append($("creator-edit"),$("trash-space"));

/** A safe, readable file name from the lesson title. */
function fileStem(title){return (title||'visualforge').normalize('NFKD').replace(/[^\w\s-]/g,'').trim().replace(/\s+/g,'-').slice(0,80)||'visualforge';}
function renderPublishKit(project,show){
  const kit=project.publish;
  $('publish-kit').hidden=!(show&&kit);
  if(!show||!kit)return;
  const stem=fileStem(state.doc?.title||project.topic);
  if($('publish-thumb').getAttribute('src')!==kit.thumbnail_url)$('publish-thumb').src=kit.thumbnail_url;
  $('publish-thumb-download').href=kit.thumbnail_url;$('publish-thumb-download').download=stem+'-thumbnail.png';
  $('publish-description-download').href=kit.description_url;$('publish-description-download').download=stem+'-description.txt';
  if($('publish-description').value!==kit.description)$('publish-description').value=kit.description;
  $('publish-captions-download').hidden=!kit.captions_url;
  if(kit.captions_url){$('publish-captions-download').href=kit.captions_url;$('publish-captions-download').download=stem+'.en.srt';}
  renderSeo(kit);
  renderYouTube(project,kit);
  renderShorts(kit,project);
  const chapters=kit.chapters?`Includes ${kit.chapters} chapter markers timed from the finished video.`:(kit.chapters_note||'');
  // A kit from before an update or a settings change still works; say what generating again would add.
  $('publish-note').textContent=kit.outdated?`From your last finished render. Generate updated video to apply the latest improvements; this version can still be downloaded and uploaded. ${chapters}`:chapters;
}
/** Vertical Shorts made from the episode's scenes, each playable and downloadable. */
function renderShorts(kit,project){
  const box=$('publish-shorts'),list=$('publish-shorts-list'),shorts=kit.shorts||[];
  box.hidden=!shorts.length;if(box.hidden)return;
  list.replaceChildren();
  const stem=(project.topic||'video').replace(/[^a-z0-9]+/gi,'-').toLowerCase().slice(0,40);
  shorts.forEach((short,i)=>{
    const item=element('figure');
    if(short.url){
      const video=element('video');video.src=short.url+'#t=0.8';video.controls=true;video.preload='metadata';item.append(video);
      const caption=element('figcaption');
      if(short.topic)caption.append(element('strong',short.topic));
      caption.append(element('span',short.hook,'helper'));
      const link=element('a','Download','secondary');link.href=short.url;link.download=`${stem}-short-${i+1}.mp4`;caption.append(link);
      item.append(caption);
    }else item.append(element('p',short.note||'Short not available','helper'));
    list.append(item);
  });
}

/** Title options and tags written with the script: each title copies with one click. */
/** Upload the full video and Shorts independently; then edit, schedule or delete each uploaded item. */
let youtubeProject=null,youtubeTimer=null,youtubePlaylists=null,youtubeEditing=null;
let youtubeHasFullVideo=false,youtubeUploadRunning=false;
function syncShortUploadControl(){
  const available=!$('yt-shorts-row').hidden;
  const selected=[...document.querySelectorAll('.yt-short-pick')].some(box=>box.checked);
  $('yt-short-upload').hidden=!available;
  $('yt-short-upload').disabled=!available||!youtubeHasFullVideo||youtubeUploadRunning||!selected;
  $('yt-short-upload-note').hidden=!available;
  $('yt-short-upload-note').textContent=!youtubeHasFullVideo?'Upload the full video first. Shorts are uploaded separately and link back to it.':'Shorts are separate uploads. Choose when to publish them above, then upload the selected Shorts here.';
}
/** "2026-10-24T18:30" in the viewer's time zone, as YouTube's UTC time; and back. */
const toUtc=local=>local?new Date(local).toISOString().replace(/\.\d{3}Z$/,'Z'):null;
const toLocal=utc=>{if(!utc)return '';const d=new Date(utc),pad=n=>String(n).padStart(2,'0');return `${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;};
const whenText=utc=>new Date(utc).toLocaleString(undefined,{weekday:'short',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});
/**
 * Visibility as in YouTube Studio: "Save or publish" (private, unlisted or public) or "Schedule" (private
 * until a date and time, then public). The two choices are separate cards; the inactive one is dimmed but stays usable.
 */
function visibilityPicker(prefix,onChange){
  const radios=name=>[...document.querySelectorAll(`input[name="${prefix}-${name}"]`)];
  const date=$(`${prefix}-date`),time=$(`${prefix}-time`);
  const scheduled=()=>radios('mode').find(r=>r.checked)?.value==='schedule';
  const zone=Intl.DateTimeFormat().resolvedOptions().timeZone||'your local time';
  for(const span of document.querySelectorAll(`.${prefix}-tz`))span.textContent=zone;
  const sync=()=>{
    const later=scheduled();
    $(`${prefix}-mode-now`).classList.toggle('is-active',!later);$(`${prefix}-mode-later`).classList.toggle('is-active',later);
    if(later&&!date.value){
      // Like YouTube Studio: tomorrow, on the next whole hour.
      const d=new Date(Date.now()+864e5);d.setMinutes(0,0,0);d.setHours(d.getHours()+1);
      [date.value,time.value]=toLocal(d.toISOString()).split('T');
    }
    onChange?.();
  };
  // Choosing a visibility selects "Save or publish"; touching the date or time selects "Schedule".
  const choose=index=>()=>{radios('mode')[index].checked=true;sync();};
  for(const r of radios('mode'))r.onchange=sync;
  for(const r of radios('vis'))r.onchange=choose(0);
  for(const input of [date,time])input.onfocus=input.onclick=input.oninput=input.onchange=choose(1);
  sync();
  return {
    scheduled,
    value(){
      if(!scheduled())return {privacy:radios('vis').find(r=>r.checked)?.value||'public',publish_at:null};
      if(!date.value||!time.value)throw new Error('Choose the date and time to publish.');
      const when=new Date(`${date.value}T${time.value}`);
      if(when.getTime()<Date.now()+15*60*1000)throw new Error('Schedule the video at least 15 minutes from now.');
      return {privacy:'private',publish_at:toUtc(`${date.value}T${time.value}`)};
    },
    set(privacy,publishAt){
      const later=privacy==='private'&&!!publishAt;
      radios('mode')[later?1:0].checked=true;
      for(const r of radios('vis'))r.checked=r.value===(later?'public':privacy);
      [date.value,time.value]=later?toLocal(publishAt).split('T'):['',''];
      sync();
    },
    text(){
      if(scheduled())return date.value&&time.value?`Scheduled: public on ${whenText(toUtc(`${date.value}T${time.value}`))}`:'Scheduled: choose a date and time';
      const v=radios('vis').find(r=>r.checked)?.value||'public';
      return {public:'Public: everyone can watch',unlisted:'Unlisted: anyone with the link',private:'Private: only you'}[v];
    },
  };
}
let uploadVisibility=null;
uploadVisibility=visibilityPicker('yt',()=>{
  // The API-audit caveat matters whenever the video is meant to end up public.
  $('yt-public-note').hidden=!(uploadVisibility?.scheduled()||document.querySelector('input[name="yt-vis"]:checked')?.value==='public');
  $('yt-summary-visibility').textContent=uploadVisibility?uploadVisibility.text():'';
});
uploadVisibility.set('public',null);
const editVisibility=visibilityPicker('yt-edit');

/** Playlist choice: the workspace's own playlist if it exists, any existing playlist, a new one, or none. */
async function loadPlaylists(project){
  const choice=$('yt-playlist-choice'),w=state.spaces?.find(w=>w.id===project.workspace?.id);
  if(!youtubePlaylists){try{youtubePlaylists=(await api('/api/youtube/playlists')).playlists;}catch{youtubePlaylists=[];}}
  const options=[['',"Don't add to a playlist"],...youtubePlaylists.map(pl=>[pl.id,`${pl.title} (${pl.count} video${pl.count===1?'':'s'})`]),['new','+ New playlist…']];
  choice.replaceChildren(...options.map(([value,label])=>{const o=element('option',label);o.value=value;return o;}));
  const own=w?.kind==='series'&&youtubePlaylists.find(pl=>pl.title.trim().toLowerCase()===w.name.trim().toLowerCase());
  choice.value=own?own.id:w?.kind==='series'?'new':'';
  $('yt-new-playlist').value=w?.kind==='series'?w.name:'';
  choice.onchange=()=>{$('yt-new-playlist-row').hidden=choice.value!=='new';};choice.onchange();
}
async function loadYouTube(project){
  youtubeProject=project;
  const yt=await api(`/api/youtube?project=${project.id}`);
  const running=yt.upload?.status==='running',mine=yt.upload?.project===project.id;
  youtubeHasFullVideo=!!(yt.uploaded?.video_id||(mine&&yt.upload.result?.video_id));youtubeUploadRunning=running;
  if(mine&&yt.upload?.status==='complete'&&yt.upload.upload_type==='shorts'){
    for(const box of document.querySelectorAll('.yt-short-pick'))box.checked=false;
  }
  $('yt-setup').hidden=yt.configured;
  $('yt-connect').hidden=!yt.configured||yt.connected;
  $('yt-ready').hidden=!yt.connected;
  $('yt-channel').textContent=yt.channel?.title||(yt.channel_error?'signed in, but the channel could not be read':'connected');
  $('yt-channel-error').hidden=!yt.channel_error;
  $('yt-channel-error').textContent=yt.channel_error?`${yt.channel_error} If it says the API is disabled or not used, enable "YouTube Data API v3" for your Google Cloud project, wait a minute, and reload.`:'';
  if(yt.connected&&!yt.channel_error&&!$('yt-playlist-choice').options.length)await loadPlaylists(project);
  youtubeCanComment=!!yt.can_comment;youtubeCanAnalyze=!!yt.can_analyze;
  renderUploaded(yt.uploaded||(mine&&yt.upload.result)||null);
  $('yt-upload').disabled=running;
  syncShortUploadControl();
  $('yt-upload').textContent=yt.uploaded?.video_id?'Upload full video again':'Upload full video';
  $('yt-progress').textContent=running?`${mine?'':'Another video: '}${yt.upload.step} ${yt.upload.percent}%`:mine&&yt.upload.status==='failed'?`Upload failed: ${yt.upload.error}`:'';
  $('yt-progress-wrap').hidden=!(running&&mine);$('yt-progress-fill').style.width=`${running?yt.upload.percent||0:0}%`;
  clearTimeout(youtubeTimer);
  if(running)youtubeTimer=setTimeout(()=>loadYouTube(youtubeProject).catch(e=>message(e.message)),3000);
}
/** The episode and its Shorts as they are on YouTube, each with Edit and Delete. */
let youtubeCanComment=false,youtubeCanAnalyze=false;
/**
 * Viewer retention by scene: the curve with scene boundaries, the scenes viewers leave fastest (red)
 * and the scenes they rewind to watch again (amber), each named so you know which scene to fix.
 */
/** A prompt for any AI chat: real viewers leave or rewind these scenes; rewrite only them, keep the rest. */
function retentionPrompt(r,byScene,script){
  const pct=v=>`${Math.round(v*100)}%`,lines=['Real viewers of this YouTube video struggle with some scenes. Rewrite ONLY the scenes listed here so they are',
    'clearer for beginners, and keep every other paragraph, its ```visual block, and the ```publish block exactly as they are.',''];
  for(const n of [...new Set([...r.leaves,...r.rewinds])].sort((a,b)=>a-b)){
    const s=byScene.get(n),why=[];
    if(r.leaves.includes(n))why.push(`viewers leave here (${pct(s.lost)} of them during this scene): it may be slow, unclear, or use a term without explaining it`);
    if(r.rewinds.includes(n))why.push(`${pct(s.rewind)} of views jump back to watch it again: it is probably confusing or too fast`);
    lines.push(`Scene ${n} (paragraph ${n}) "${s.title}": ${why.join('; ')}.`);
  }
  lines.push('','How to make a scene clearer: explain each term in the sentence where it is first spoken, give one concrete example with real',
    'numbers or an everyday comparison, keep sentences under 25 words, ask one question and answer it in the next sentence, and redesign',
    'that scene\'s visual so it shows one idea at a time (at most 9 labelled items, labels in the narration\'s words, spoken numbers on screen).',
    'You may split a struggling scene into two paragraphs, each with its own visual block.','',
    'Output the whole revised script in the same format (each paragraph followed by its ```visual block, then the ```publish block),',
    'with no comments before or after it.','','Current script:','',script.trim());
  return lines.join('\n');
}
async function loadRetention(item,box){
  box.replaceChildren(element('p','Loading viewer retention…','helper'));
  if(!youtubeCanAnalyze){box.replaceChildren(element('p','To see where viewers leave or rewind, enable "YouTube Analytics API" for your Google Cloud project (same place as YouTube Data API v3), then click Disconnect above and Connect YouTube channel again.','yt-error'));return;}
  const r=await api(`/api/projects/${youtubeProject.id}/youtube/${item.video_id}/retention`,{});
  box.replaceChildren();
  if(!r.ready){box.append(element('p',r.message,'helper'));return;}
  const pct=v=>`${Math.round(v*100)}%`,byScene=new Map(r.scenes.map(s=>[s.scene,s]));
  box.append(element('p',`On average viewers watch ${pct(Math.min(1,r.average))} of the video. Red: scenes that lose viewers fastest. Amber: scenes viewers rewind to watch again (often a confusing moment).`,'helper'));
  // The curve: 100 points across the video, scene boundaries as thin lines, flagged scenes shaded.
  const W=640,H=150,ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('class','yt-retention-chart');svg.setAttribute('role','img');svg.setAttribute('aria-label','Audience retention across the video');
  const top=Math.max(1,...r.curve.map(p=>p[1])),x=s=>s/r.seconds*W,y=v=>H-6-(v/top)*(H-16);
  const add=(tag,attrs)=>{const e=document.createElementNS(ns,tag);for(const[k,v]of Object.entries(attrs))e.setAttribute(k,v);svg.append(e);return e;};
  for(const s of r.scenes){
    const tone=r.leaves.includes(s.scene)?'leave':r.rewinds.includes(s.scene)?'rewind':null;
    if(tone)add('rect',{x:x(s.start),y:0,width:Math.max(2,x(s.end)-x(s.start)),height:H,class:`yt-band ${tone}`});
    add('line',{x1:x(s.start),x2:x(s.start),y1:0,y2:H,class:'yt-scene-line'});
  }
  add('polyline',{points:r.curve.map(([at,v])=>`${(at*W).toFixed(1)},${y(v).toFixed(1)}`).join(' '),class:'yt-curve'});
  box.append(svg);
  const list=(title,scenes,line)=>{
    if(!scenes.length)return;
    const ul=element('ul',undefined,'yt-retention-list');
    for(const n of scenes){const s=byScene.get(n);const li=element('li');li.append(element('strong',`Scene ${n}: ${s.title}`),document.createTextNode(` · ${line(s)}`));ul.append(li);}
    box.append(element('h5',title),ul);
  };
  list('Where viewers leave',r.leaves,s=>`loses ${pct(s.lost)} of viewers (${pct(s.lost_per_minute)} per minute). Check for an unexplained term or a slow passage.`);
  list('Where viewers rewind',r.rewinds,s=>`${pct(s.rewind)} of views jump back here. It may need a clearer explanation or a slower pace.`);
  if(!r.leaves.length&&!r.rewinds.length){box.append(element('p','No scene stands out: viewers stay evenly through the video.','helper'));return;}
  // From real viewers to a better script: a prompt that rewrites only the scenes they struggle with.
  const row=element('div',undefined,'check-ai-fix');
  const copy=element('button','Copy fix prompt for these scenes','primary');copy.type='button';
  const note=element('span','Paste the answer as a new video in this series (Paste a script), then replace the old one on YouTube.','helper');
  copy.onclick=()=>guarded(async()=>{
    const {text}=await api(`/api/projects/${youtubeProject.id}/script`);
    try{await navigator.clipboard.writeText(retentionPrompt(r,byScene,text));note.textContent='Copied. Paste it into your AI chat, then paste its answer as a new video in this series.';}
    catch{note.textContent='Could not copy. Allow clipboard access for this page and try again.';}
  });
  row.append(copy,note);box.append(row);
}
/** The newest comments on one uploaded video: reply as the channel, or keep a question for the next script. */
async function loadComments(item,box){
  box.replaceChildren(element('p','Loading comments…','helper'));
  if(!youtubeCanComment){box.replaceChildren(element('p','To read and answer comments, VisualForge needs one more permission: click Disconnect above, then Connect YouTube channel again.','yt-error'));return;}
  const {comments}=await api(`/api/projects/${youtubeProject.id}/youtube/${item.video_id}/comments`,{});
  box.replaceChildren();
  if(!comments.length){box.append(element('p','No comments yet.','helper'));return;}
  const puzzled=comments.filter(c=>c.confused&&!c.answered).length;
  if(puzzled)box.append(element('p',`${puzzled} comment${puzzled===1?' looks':'s look'} confused (shown first). Reply, or add ${puzzled===1?'it':'them'} to the viewer questions so the next episode answers ${puzzled===1?'it':'them'}.`,'yt-note'));
  for(const c of comments){
    const row=element('div',undefined,'yt-comment');
    const head=element('div',undefined,'yt-comment-head');
    head.append(element('strong',c.author),element('span',` ${new Date(c.published).toLocaleDateString()} · ${c.likes} likes${c.replies?` · ${c.replies} replies`:''}`,'helper'));
    if(c.answered)head.append(element('span','answered','yt-badge public'));
    if(c.confused)head.append(element('span','confused','yt-badge confused'));
    row.append(head,element('p',c.text,'yt-comment-text'));
    const actions=element('div',undefined,'result-actions');
    const reply=element('button','Reply','text-button');reply.type='button';
    const keep=element('button','Add to viewer questions','text-button');keep.type='button';
    keep.onclick=()=>guarded(async()=>{
      const w=state.spaces?.find(w=>w.id===youtubeProject.workspace?.id);if(!w)throw new Error('This video is not in a workspace.');
      // Kept for this episode's playlist topic; a video outside the playlist's topics gets a line for every episode.
      const topic=(w.topics||[]).find(t=>t.trim().toLowerCase()===(youtubeProject.topic||'').trim().toLowerCase())||null;
      try{await api(`/api/workspaces/${w.id}/viewer-question`,{text:c.text,topic});}
      catch(e){if(!/already in/i.test(e.message))throw e;keep.textContent='Already in viewer questions';keep.disabled=true;return;}
      keep.textContent='Added to viewer questions';keep.disabled=true;await loadSpaces();
    });
    reply.onclick=()=>{
      if(row.querySelector('form'))return;
      const form=element('form',undefined,'yt-reply');const text=element('textarea');text.rows=2;text.maxLength=2000;text.placeholder=`Reply to ${c.author}…`;
      const send=element('button','Send reply','primary');send.type='submit';
      form.append(text,send);
      form.onsubmit=e=>{e.preventDefault();guarded(async()=>{
        if(!text.value.trim())throw new Error('Write the reply first.');
        await api(`/api/projects/${youtubeProject.id}/youtube/${item.video_id}/reply`,{comment:c.id,text:text.value});
        form.replaceWith(element('p','Reply posted.','helper'));
      });};
      row.append(form);text.focus();
    };
    actions.append(reply,keep);row.append(actions);box.append(row);
  }
}
function renderUploaded(done){
  const items=done?[...(done.video_id?[{...done,kind:'Video'}]:[]),...(done.shorts||[]).map(s=>({...s,kind:'Short'}))]:[];
  $('yt-done').hidden=!items.length&&!done?.notes?.length;
  const links=$('yt-links');links.replaceChildren();
  for(const item of items){
    const li=element('li',null,'yt-item');
    const a=element('a',`${item.kind}: ${item.title}`);a.href=item.url;a.target='_blank';a.rel='noopener';
    const badge=item.missing?'deleted in YouTube Studio':item.publish_at&&item.privacy==='private'?`scheduled · ${whenText(item.publish_at)}`:item.privacy;
    li.append(a,element('span',badge,`yt-badge ${item.missing?'missing':item.publish_at&&item.privacy==='private'?'scheduled':item.privacy}`));
    if(item.views!==undefined)li.append(element('span',`${item.views} views · ${item.likes??0} likes · ${item.comments??0} comments`,'helper'));
    if(!item.missing){
      const toggle=element('button','Comments','text-button');toggle.type='button';
      const box=element('div',undefined,'yt-comments');box.hidden=true;
      toggle.onclick=()=>guarded(async()=>{box.hidden=!box.hidden;if(!box.hidden)await loadComments(item,box);});
      li.append(toggle,box);
      if(item.kind==='Video'){
        const watch=element('button','Viewer retention','text-button');watch.type='button';
        const panel=element('div',undefined,'yt-retention');panel.hidden=true;
        watch.onclick=()=>guarded(async()=>{panel.hidden=!panel.hidden;if(!panel.hidden)await loadRetention(item,panel);});
        li.append(watch,panel);
      }
    }
    if(!item.missing){
      const edit=element('button','Edit','text-button');edit.type='button';edit.onclick=()=>guarded(()=>openEdit(item));
      const del=element('button','Delete','text-button danger-text');del.type='button';
      del.onclick=()=>guarded(async()=>{
        if(prompt(`Delete "${item.title}" from YouTube? This cannot be undone. Type DELETE to confirm.`)!=='DELETE')return;
        const r=await api(`/api/projects/${youtubeProject.id}/youtube/${item.video_id}/delete`,{});renderUploaded(r.uploaded);
      });
      const studio=element('a','YouTube Studio','text-button');studio.href=`https://studio.youtube.com/video/${item.video_id}/edit`;studio.target='_blank';studio.rel='noopener';
      li.append(edit,studio,del);
    }
    for(const opened of li.querySelectorAll('.yt-comments,.yt-retention'))li.append(opened);  // panels open below the row's buttons
    links.append(li);
  }
  $('yt-notes').replaceChildren(...(done?.notes||[]).map(n=>element('li',n)));
}
async function openEdit(item){
  const info=await api(`/api/projects/${youtubeProject.id}/youtube/${item.video_id}/details`,{});
  youtubeEditing=item.video_id;
  $('yt-edit-heading').textContent=`Edit ${item.kind.toLowerCase()} on YouTube`;
  $('yt-edit-title').value=info.title;$('yt-edit-description').value=info.description;$('yt-edit-tags').value=(info.tags||[]).join(', ');
  const scheduled=info.privacy==='private'&&info.publish_at;
  editVisibility.set(info.privacy,scheduled?info.publish_at:null);$('yt-edit-note').textContent='';
  $('yt-edit').hidden=false;$('yt-edit').scrollIntoView({behavior:'smooth',block:'center'});
}
$('yt-edit-cancel').onclick=()=>{$('yt-edit').hidden=true;youtubeEditing=null;};
$('yt-edit').onsubmit=e=>{e.preventDefault();guarded(async()=>{
  const tags=$('yt-edit-tags').value.split(',').map(t=>t.trim()).filter(Boolean);
  const r=await api(`/api/projects/${youtubeProject.id}/youtube/${youtubeEditing}/update`,{title:$('yt-edit-title').value,description:$('yt-edit-description').value,tags,...editVisibility.value()});
  renderUploaded(r.uploaded);$('yt-edit').hidden=true;youtubeEditing=null;
});};
$('yt-refresh').onclick=()=>guarded(async()=>{
  const id=(await api(`/api/youtube?project=${youtubeProject.id}`)).uploaded;
  const any=id?.video_id||id?.shorts?.[0]?.video_id;if(!any)return;
  const r=await api(`/api/projects/${youtubeProject.id}/youtube/${any}/refresh`,{});renderUploaded(r.uploaded);
});
/** Live character counts: YouTube allows 100 for titles and 5000 for descriptions. */
function youtubeCounts(){
  const t=$('yt-title').value.length,d=$('yt-description').value.length;
  $('yt-title-count').textContent=`${t}/100${t>60?' · may be cut off in search':''}`;$('yt-title-count').classList.toggle('warn',t>60);
  $('yt-description-count').textContent=`${d}/5000`;
}
$('yt-title').oninput=youtubeCounts;$('yt-description').oninput=youtubeCounts;
function renderYouTube(project,kit){
  $('publish-youtube').hidden=false;
  const titles=(kit.titles||[]).map(t=>t.text);if(!titles.length)titles.push(state.doc?.title||project.topic);
  const fresh=youtubeProject?.id!==project.id;
  $('yt-title-options').replaceChildren(...titles.map(t=>{const o=element('option');o.value=t;return o;}));
  // A project's first view fills the editable fields; later refreshes keep what the creator typed.
  if(fresh||!$('yt-title').value)$('yt-title').value=titles[0];
  if(fresh||!$('yt-description').value)$('yt-description').value=withLinks(kit.description||'',kit.links||[]);
  $('yt-link-previous-row').hidden=!kit.previous_video;
  youtubeCounts();
  // The main action uploads only the full video; Shorts have their own action.
  if($('yt-summary-thumb').getAttribute('src')!==kit.thumbnail_url)$('yt-summary-thumb').src=kit.thumbnail_url;
  const facts=[[kit.outdated?'Video: your last finished render (made before the latest updates)':`Video: ${project.video_url?'1080p final render':'720p draft render'}`,kit.outdated?'warn':''],
    ['Thumbnail: the cover shown above',''],[`Tags: ${(kit.tags||[]).length}${kit.tags_chars?` (${kit.tags_chars}/500 characters)`:''}`,''],
    ['Category: Education · Not made for kids · English','']];
  $('yt-summary-list').replaceChildren(...facts.map(([text,cls])=>element('li',text,cls)));
  $('yt-captions-row').hidden=!kit.captions_url;
  const shorts=(kit.shorts||[]).map((s,i)=>({...s,number:i+1})).filter(s=>s.url);
  $('yt-shorts-row').hidden=!shorts.length;
  if(fresh||$('yt-short-picks').children.length!==shorts.length)$('yt-short-picks').replaceChildren(...shorts.map(s=>{
    const label=element('label',undefined,'check');const box=element('input');box.type='checkbox';box.checked=false;box.value=String(s.number);box.className='yt-short-pick';
    box.onchange=syncShortUploadControl;
    label.append(box,element('span',`Short ${s.number}: ${s.hook}`));return label;}));
  syncShortUploadControl();
  if(fresh){
    // Loaded directly, not through guarded(): opening a project is itself guarded, which would skip this silently.
    youtubeProject=project;$('yt-playlist-choice').replaceChildren();loadYouTube(project).catch(e=>message(e.message));
  }
}
$('yt-client-save').onclick=()=>guarded(async()=>{await api('/api/youtube/client',{json:$('yt-client').value});$('yt-client').value='';await loadYouTube(youtubeProject);});
$('yt-client-reset').onclick=()=>{$('yt-setup').hidden=false;$('yt-connect').hidden=true;};
$('yt-connect-btn').onclick=()=>guarded(async()=>{
  const {url}=await api('/api/youtube/connect',{});window.open(url,'_blank','noopener');
  $('yt-connect').querySelector('p').textContent='Finish signing in on the Google tab, then come back: this updates by itself.';
  const until=Date.now()+10*60*1000;
  const check=async()=>{const yt=await api(`/api/youtube?project=${youtubeProject.id}`);if(yt.connected)await loadYouTube(youtubeProject);else if(Date.now()<until)setTimeout(()=>check().catch(()=>{}),3000);};
  setTimeout(()=>check().catch(()=>{}),3000);
});
$('yt-disconnect').onclick=()=>guarded(async()=>{if(!confirm('Disconnect this YouTube channel from VisualForge?'))return;await api('/api/youtube/disconnect',{});youtubePlaylists=null;await loadYouTube(youtubeProject);});
async function uploadToYouTube(kind){
  const p=youtubeProject,choice=$('yt-playlist-choice').value,v=uploadVisibility.value();
  const title=$('yt-title').value.trim(),description=$('yt-description').value.trim();
  const picks=[...document.querySelectorAll('.yt-short-pick')].filter(b=>b.checked).map(b=>Number(b.value));
  if(kind==='video'&&!title)throw new Error('Write a title for the video.');
  if(kind==='video'&&!description)throw new Error('The description is empty.');
  if(kind==='shorts'&&!picks.length)throw new Error('Select at least one Short to upload.');
  if(kind==='shorts'&&!youtubeHasFullVideo)throw new Error('Upload the full video first. Shorts will link back to it.');
  const shown=v.publish_at?`scheduled for ${whenText(v.publish_at)}`:v.privacy;
  const isShorts=kind==='shorts';
  const label=isShorts?`${picks.length} selected Short${picks.length===1?'':'s'} separately`:'full video only';
  if(!confirm(`Upload ${isShorts?label:`"${title}" (${label})`} to YouTube (${shown})${$('yt-notify').checked?'':', without notifying subscribers'}?`))return;
  const body=isShorts?{upload_type:'shorts',shorts:picks,...v,notify:$('yt-notify').checked}:
    {upload_type:'video',title,description,...v,notify:$('yt-notify').checked,
      ...(choice==='new'?{new_playlist:$('yt-new-playlist').value}:choice?{playlist_id:choice}:{}),
      captions:!$('yt-captions-row').hidden&&$('yt-captions').checked,
      link_previous:!$('yt-link-previous-row').hidden&&$('yt-link-previous').checked};
  await api(`/api/projects/${p.id}/youtube`,body);
  youtubePlaylists=null;  // the new video may have created a playlist
  await loadYouTube(p);
}
$('yt-upload').onclick=()=>guarded(()=>uploadToYouTube('video'));
$('yt-short-upload').onclick=()=>guarded(()=>uploadToYouTube('shorts'));

/** The description with the series links after its opening paragraph (the search hook stays first). */
function withLinks(text,links){
  const missing=links.filter(l=>!text.includes(l.split(' ').pop()));
  if(!missing.length)return text;
  const cut=text.indexOf('\n\n'),block=missing.join('\n');
  return cut<0?`${text.trim()}\n\n${block}\n`:`${text.slice(0,cut)}\n\n${block}${text.slice(cut)}`;
}
/** Plain checks of the YouTube basics: keyword early in title and description, length, chapters, tags, links. */
function seoChecks(kit,topic){
  const words=t=>(t||'').toLowerCase().match(/[a-z0-9]+/g)||[],stop=new Set(['a','an','the','and','of','vs','to','in','for','what','is','how']);
  const key=words(topic).filter(w=>!stop.has(w)),has=text=>{const found=new Set(words(text));return key.length>0&&key.every(w=>found.has(w)||found.has(w+'s')||found.has(w.replace(/s$/,'')));};
  const best=kit.titles?.[0]?.text||'',desc=kit.description||'',count=(desc.match(/\S+/g)||[]).length,tags=(desc.match(/(^|\s)#\w+/g)||[]).length;
  return [
    [has(best.slice(0,45)),`Best title has "${topic}" near the start${best?` (${best.length} characters${best.length>70?': long titles are cut off in search':''})`:''}`],
    [has(desc.slice(0,160)),"The description's first two lines (what search shows) include the topic"],
    [count>=200,`Description length: ${count} words${count<200?' (aim for 200+: say what viewers will learn)':''}`],
    [(kit.chapters||0)>=3,kit.chapters>=3?`${kit.chapters} chapters (shown in search and on the progress bar)`:'No chapters: YouTube needs 3+ chapters of 10 s or more'],
    [desc.includes('Key terms:'),desc.includes('Key terms:')?'Key terms with times are listed':'No key terms: define terms as "X is…" in the script to list them'],
    [tags>=1&&tags<=5,`${tags} hashtag${tags===1?'':'s'} (YouTube shows the first three above the title)`],
    [(kit.tags||[]).length>=10,`${(kit.tags||[]).length} tags, ${kit.tags_chars??0}/500 characters`],
    [(kit.links||[]).length>0,(kit.links||[]).length?`${kit.links.length} link${kit.links.length===1?'':'s'} added in the upload form (series, previous episode, subscribe)`:'No links yet: they appear once the channel is connected and earlier episodes are uploaded from the studio'],
  ];
}
function renderSeo(kit){
  const box=$('publish-seo');box.hidden=!kit.titles?.length;
  if(box.hidden)return;
  const list=$('publish-titles');list.replaceChildren();
  for(const title of kit.titles){
    const li=element('li');li.append(element('strong',title.text));
    li.append(element('span',` ${title.chars} characters`+(title.notes.length?` · ${title.notes.join('; ')}`:''),'helper'));
    const copy=element('button','Copy','secondary');copy.type='button';
    copy.onclick=()=>copyText(title.text,copy);
    li.append(copy);list.append(li);
  }
  $('publish-tags').value=(kit.tags||[]).join(', ');
  // YouTube's own count: commas between tags and quotes around tags with spaces.
  $('publish-tags-note').textContent=`${(kit.tags||[]).length} tags, ${kit.tags_chars??$('publish-tags').value.length}/500 characters as YouTube counts them`;
  const checks=seoChecks(kit,state.project?.topic||state.doc?.title||'');
  let panel=$('publish-seo-checks');
  if(!panel){panel=element('div',undefined,'seo-checks');panel.id='publish-seo-checks';box.append(panel);}
  const passed=checks.filter(c=>c[0]).length;
  panel.replaceChildren(element('h3',`SEO check · ${passed} of ${checks.length}`),
    element('ul',undefined,'seo-check-list'));
  for(const [ok,text] of checks)panel.lastChild.append(element('li',`${ok?'✓':'!'} ${text}`,ok?'is-ok':'is-todo'));
}
async function copyText(text,button){
  try{await navigator.clipboard.writeText(text);const label=button.textContent;button.textContent='Copied';setTimeout(()=>{button.textContent=label;},1500);}
  catch{message('Copy blocked by the browser; select the text and press Ctrl+C.');}
}
$('publish-tags-copy').onclick=()=>copyText($('publish-tags').value,$('publish-tags-copy'));
$('publish-copy').onclick=async()=>{
  const text=$('publish-description').value;
  try{await navigator.clipboard.writeText(text);$('publish-copied').textContent='Copied';}
  catch{$('publish-description').select();$('publish-copied').textContent='Selected. Press Ctrl+C to copy';}
  setTimeout(()=>{$('publish-copied').textContent='';},2500);
};

/** Turn pasted notes or a Markdown page into narration in the editor, for review before generating. */
$('studio-convert').onclick=()=>guarded(async()=>{
  const text=$('studio-script').value;
  if(!text.trim()){message('Paste your notes or page into the script box first.');return;}
  const result=await api('/api/page-to-script',{text});
  $('studio-script').value=result.script;
  if(result.title&&!$('studio-title').value.trim())$('studio-title').value=result.title;
  $('convert-notes').textContent=`Converted into ${result.scenes} scene${result.scenes===1?'':'s'}, ${result.words} words. ${result.notes.join(' ')}`;
  updateCreatorInput();$('studio-script').focus();
});
