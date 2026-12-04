import {AbsoluteFill, Freeze, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Bookend, Scene, VideoData} from '../types';
import {BOOKEND_LEAD_FRAMES} from '../timeline';
import {Caption} from './Caption';
import {ConceptIcon} from './ConceptIcon';
import {CanvasArt, StageBackground} from './CanvasScene';
import {BG, COLORS} from '../canvas';
import {palette} from '../presentation';
import {EXIT_SECONDS, clamp01, easeOut, isIllustrated, lightVideo} from '../transitions';
import {fitLabel} from '../labels';
import {BrandMark} from './Branding';
import {MotionScene} from './MotionScene';
import {openingMentions, openingStage} from '../opening';

type Look = {base:string;ink:string;muted:string;accent:string;panel:string;line:string};

/** Bookends match the stage they sit next to: the light board or the themed dark stage. */
function look(scene:Scene|undefined, theme?:string, light=false):Look {
  if (light || isIllustrated(scene)) return {base:'#fbfaf5', ink:'#173044', muted:'#54707b', accent:'#087e81', panel:'#ffffff', line:'#d7e3e0'};
  const p = palette(theme);
  return {base:p.base, ink:'#f4f3e9', muted:p.muted, accent:p.accent, panel:p.panel, line:`${p.accent}33`};
}

const MAX_TOPICS = 5;
const font = "'Segoe UI', Selawik, Arial, sans-serif";

/** A list of lesson topics, each entering in turn. `mark` draws a number or a check. */
function TopicList({titles, t, start, step, colors, mark}:{titles:string[];t:number;start:number;step:number;colors:Look;mark:'number'|'check'}) {
  const shown = titles.slice(0, MAX_TOPICS), more = titles.length - shown.length;
  return <div style={{display:'flex', flexDirection:'column', gap:16}}>
    {shown.map((title, i) => {
      const p = easeOut((t - start - i*step)/.4);
      const fit = fitLabel(title, 1100, 36, 24);
      return <div key={i} style={{display:'flex', alignItems:'center', gap:24, opacity:p, transform:`translateX(${(1-p)*-30}px)`}}>
        <div style={{width:46, height:46, borderRadius:23, flex:'none', display:'flex', alignItems:'center', justifyContent:'center',
          background:mark === 'check' ? colors.accent : 'transparent', border:`2px solid ${colors.accent}`, color:mark === 'check' ? colors.base : colors.accent, fontSize:21, fontWeight:700}}>
          {mark === 'check'
            ? <svg width="22" height="22" viewBox="0 0 22 22"><path d="M4 11.5l4.5 4.5L18 6.5" fill="none" stroke={colors.base} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/></svg>
            : i + 1}
        </div>
        <div style={{fontSize:fit.fontSize, fontWeight:600, color:colors.ink, lineHeight:1.2}}>{fit.lines.join(' ')}</div>
      </div>;
    })}
    {more > 0 && <div style={{fontSize:24, color:colors.muted, paddingLeft:70, opacity:easeOut((t - start - shown.length*step)/.4)}}>and {more} more</div>}
  </div>;
}

/** Topics of the whole lesson: chapter titles for chapter videos, otherwise scene headlines. */
// The opening scene often repeats the video title; listing it as a topic would be redundant.
const agendaOf = (data:VideoData) => (data.style?.agenda?.length ? data.style.agenda : data.scenes.map(s => s.headline))
  .filter(topic => topic.trim().toLowerCase() !== data.title.trim().toLowerCase());

const LEAD = BOOKEND_LEAD_FRAMES/30;

/** Seconds into the bookend at which a spoken word matching `pattern` starts (at or after `after`). */
function cue(voice:Bookend|undefined, pattern:RegExp, after = 0) {
  for (const beat of voice?.beats ?? [])
    for (const word of beat.words ?? [])
      if (word.start + LEAD >= after && pattern.test(word.text.replace(/[^\w']/g, ''))) return word.start + LEAD;
  return undefined;
}

/** Word-by-word captions for a spoken bookend, in the bookend's own colours. */
function BookendCaption({voice, t, colors}:{voice:Bookend; t:number; colors:Look}) {
  const scene = {id:0, headline:'', body:'', narration:voice.text, audio:voice.audio, duration:voice.duration, beats:voice.beats} as unknown as Scene;
  return <Caption scene={scene} t={t - LEAD} highlight={colors.accent}
    style={{position:'absolute', left:160, right:160, bottom:64, textAlign:'center', fontFamily:font, fontSize:42, lineHeight:1.35, fontWeight:700, color:colors.base}}
    boxStyle={{background:colors.ink, padding:'8px 20px', borderRadius:14}}/>;
}

/**
 * Cold open: the hook line, revealed word by word as it is spoken, over the chosen scene's finished
 * visual with a slow push-in, so the first seconds show the most striking moment of the episode.
 */
function HookOpen({data, voice, t, fade}:{data:VideoData; voice:Bookend; t:number; fade:number}) {
  const frame = useCurrentFrame();
  const hook = voice.hook!, scene = data.scenes[hook.scene - 1];
  const words = (voice.beats[0]?.words ?? []).slice(0, hook.line.split(/\s+/).length);
  const shown = words.length ? words.filter(w => t >= w.start + LEAD - .05).length : hook.line.split(/\s+/).length;
  const zoom = 1 + .06*clamp01(t/6), enter = easeOut(t/.4);
  return <AbsoluteFill style={{background:BG, opacity:fade}}>
    {scene?.canvas && <AbsoluteFill style={{transform:`scale(${zoom})`, opacity:.55*enter}}>
      <svg viewBox="0 0 1920 1080" style={{width:'100%', height:'100%'}}>
        <StageBackground id="hook-dots"/>
        <CanvasArt elements={scene.canvas.elements} t={scene.duration + 5}/>
      </svg>
    </AbsoluteFill>}
    {!scene?.canvas && scene?.visual && <AbsoluteFill style={{transform:`scale(${zoom})`, opacity:.58*enter}}>
      <MotionScene scene={scene} style={data.style} globalFrame={frame} first guide={false} light={lightVideo(data.scenes)}/>
    </AbsoluteFill>}
    <AbsoluteFill style={{background:'radial-gradient(ellipse at 50% 45%, #0b102099 0%, #0b1020ee 75%)'}}/>
    <AbsoluteFill style={{display:'flex', alignItems:'center', justifyContent:'center', padding:'0 160px'}}>
      <div style={{fontFamily:font, fontSize:fitLabel(hook.line, 1500, 96, 60).fontSize, fontWeight:900, lineHeight:1.12, letterSpacing:-2, textAlign:'center',
        color:'#ffffff', textShadow:'0 8px 30px #000c', transform:`scale(${.94 + .06*enter})`}}>
        {hook.line.split(/\s+/).map((word, i) => <span key={i} style={{opacity:i < shown ? 1 : .18, color:i === shown - 1 ? COLORS.yellow : undefined}}>{i ? ' ' : ''}{word}</span>)}
      </div>
    </AbsoluteFill>
  </AbsoluteFill>;
}

/** One topic illustration stays on screen through hook, channel identity, and learning promise. */
function ContinuousIntro({data,voice}:{data:VideoData;voice:Bookend}) {
  const frame=useCurrentFrame(),{fps,durationInFrames}=useVideoConfig(),t=frame/fps;
  const scene=data.scenes[(voice.hook?.scene ?? 1)-1] ?? data.scenes[0];
  const colors=look(scene,data.style?.theme,lightVideo(data.scenes));
  const stage=openingStage(voice,t),opening=voice.opening!;
  const outcomes=opening.outcomes.filter(label=>openingMentions(voice,label).some(at=>at<=t+.02));
  const brand=easeOut((t-opening.welcomeAt)/.35),promise=easeOut((t-opening.promiseAt)/.4);
  const fade=1-easeOut((t-(durationInFrames/fps-EXIT_SECONDS))/EXIT_SECONDS);
  const heading=stage==='hook'?voice.hook!.line:voice.title || data.title;
  const fit=fitLabel(heading,1660,52,40);
  return <AbsoluteFill style={{background:colors.base,fontFamily:font,color:colors.ink,opacity:fade}}>
    <div style={{position:'absolute',left:110,top:34,display:'flex',alignItems:'center',gap:16,opacity:brand}}>
      <BrandMark data={data} size={56} t={t} start={opening.welcomeAt} accent={colors.accent} ink={colors.ink}/>
      <span style={{fontSize:27,fontWeight:750,color:colors.accent}}>{opening.channel}</span>
    </div>
    <div style={{position:'absolute',left:110,right:110,top:112,fontSize:fit.fontSize,lineHeight:1.12,fontWeight:800,letterSpacing:-1}}>
      {fit.lines.join(' ')}
    </div>
    <div style={{position:'absolute',left:110,right:110,top:320,bottom:150,overflow:'hidden',transform:`scale(${1+.015*clamp01(t/Math.max(1,voice.duration))})`}}>
      {scene.canvas ? <svg viewBox="0 110 1920 840" style={{width:'100%',height:'100%'}}>
        <CanvasArt elements={scene.canvas.elements} t={scene.duration+5} intro={{voice,t}}/>
      </svg> : scene.visual ? <Freeze frame={Math.round((scene.duration+1)*fps)}>
        <div style={{position:'absolute',inset:0,transform:'scale(.76)',transformOrigin:'center'}}>
          <MotionScene scene={scene} style={{theme:'ocean',brand:'VISUALFORGE / LEARN',...data.style,topicMap:false}} globalFrame={frame} first guide={false} light={lightVideo(data.scenes)}/>
        </div>
      </Freeze> : <div style={{fontSize:46,lineHeight:1.4,textAlign:'center',padding:80}}>{scene.body}</div>}
    </div>
    {stage==='promise'&&outcomes.length>0&&<div style={{position:'absolute',left:110,right:110,top:244,color:colors.muted,fontSize:25,lineHeight:1.3,opacity:promise}}>
      {outcomes.join('  ·  ')}
    </div>}
    <BookendCaption voice={voice} t={t} colors={colors}/>
  </AbsoluteFill>;
}

/** Older/custom intros retain their original title treatment. */
export function IntroScene({data}:{data:VideoData}) {
  const frame = useCurrentFrame(), {fps, durationInFrames} = useVideoConfig(), t = frame/fps, total = durationInFrames/fps;
  const colors = look(data.scenes[0], data.style?.theme, lightVideo(data.scenes));
  const voice = data.style?.intro;
  if(voice?.opening)return <ContinuousIntro data={data} voice={voice}/>;
  const exit = easeOut((t - (total - EXIT_SECONDS))/EXIT_SECONDS);
  // A cold open (hook line over a striking scene) runs until "Welcome" is spoken.
  const hookEnd = voice?.hook ? (cue(voice, /^welcome$/i) ?? LEAD + (voice.beats[0]?.end ?? 0)) : 0;
  const welcome = hookEnd ? easeOut((t - hookEnd + .1)/.35) : 1;
  // Narrated: the logo greets with "Welcome to ...", and the title arrives when "Today" is said.
  const at = voice ? (cue(voice, /^today/i, hookEnd) ?? hookEnd + .8) : 0;
  const title = easeOut((t - at)/.55), rule = easeOut((t - at - .25)/.6);
  const fit = fitLabel(voice?.title || data.title, 1500, 84, 52);
  const topics = agendaOf(data), agenda = topics.length > 1;
  return <AbsoluteFill style={{background:colors.base, fontFamily:font, color:colors.ink}}>
    {voice?.hook && welcome < 1 && <HookOpen data={data} voice={voice} t={t} fade={1 - welcome}/>}
    <div style={{position:'absolute', inset:0, padding:'0 150px', display:'flex', flexDirection:'column', justifyContent:'center', opacity:(1 - exit)*welcome, transform:`translateY(${-exit*18}px)`}}>
      {/* Channel sting: the logo (or brand monogram) pops in beside the channel label. */}
      <div style={{display:'flex', alignItems:'center', gap:22}}>
        <BrandMark data={data} size={voice ? 110 : 86} t={t} start={hookEnd} accent={colors.accent} ink={colors.ink}/>
        <div style={{fontSize:24, letterSpacing:6, fontWeight:800, color:colors.accent, opacity:voice ? easeOut((t - hookEnd - .2)/.5) : title}}>{data.style?.brand ?? 'VISUALFORGE / LEARN'}</div>
      </div>
      <div style={{fontSize:fit.fontSize, lineHeight:1.08, fontWeight:750, letterSpacing:-2, marginTop:22, opacity:title, transform:`translateY(${(1-title)*30}px)`}}>
        {fit.lines.map((line, i) => <div key={i}>{line}</div>)}
      </div>
      <div style={{width:`${rule*260}px`, height:6, borderRadius:3, background:colors.accent, margin:'34px 0 40px'}}/>
      {agenda && <>
        <div style={{fontSize:20, letterSpacing:5, fontWeight:700, color:colors.muted, marginBottom:22, opacity:easeOut((t - at - .6)/.4)}}>IN THIS VIDEO</div>
        <TopicList titles={topics} t={t} start={at + .75} step={.22} colors={colors} mark="number"/>
      </>}
    </div>
    {/* The hook already shows its words large, so captions start with the welcome. */}
    {voice && t >= hookEnd - .1 && <BookendCaption voice={voice} t={t} colors={colors}/>}
  </AbsoluteFill>;
}

/** A call to action that pops in, with a bounce, as its word is spoken. */
function Action({icon, label, at, t, colors, strong}:{icon:string; label:string; at:number; t:number; colors:Look; strong?:boolean}) {
  const p = easeOut((t - at)/.35), bounce = 1 + .14*Math.sin(clamp01((t - at)/.5)*Math.PI);
  const ink = strong ? '#ffffff' : colors.accent;
  return <div style={{display:'flex', alignItems:'center', gap:14, padding:'16px 32px 16px 24px', borderRadius:44, opacity:p,
    background:strong ? '#e5312b' : colors.panel, border:`3px solid ${strong ? '#e5312b' : colors.accent}`, transform:`scale(${(.7 + .3*p)*bounce})`,
    boxShadow:strong ? '0 10px 30px #e5312b55' : 'none'}}>
    <svg width={48} height={48} viewBox="-24 -24 48 48"><ConceptIcon name={icon} size={42} color={ink} draw={clamp01((t - at)/.6)}/></svg>
    <span style={{fontSize:38, fontWeight:800, color:strong ? '#ffffff' : colors.ink}}>{label}</span>
  </div>;
}

/** Narrated sign-off: the recap, "Up next" when the next lesson is named, then thanks with Like, Share and Subscribe on their words. */
/** The outro's quick check: the question and two options, a countdown while viewers guess, then the answer. */
function QuizCard({quiz, t, colors}:{quiz:NonNullable<Bookend['quiz']>; t:number; colors:Look}) {
  const enter = easeOut(t/.4), leave = easeOut((t - quiz.end + .4)/.4), revealed = easeOut((t - quiz.reveal)/.35);
  const waiting = t >= quiz.ask && t < quiz.reveal, left = clamp01((quiz.reveal - t)/Math.max(.1, quiz.reveal - quiz.ask));
  const question = fitLabel(quiz.question, 1500, 58, 36);
  return <div style={{position:'absolute', inset:0, display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', paddingBottom:120,
    opacity:enter*(1 - leave), transform:`translateY(${(1 - enter)*20}px)`}}>
    <div style={{fontSize:24, letterSpacing:6, fontWeight:800, color:colors.accent}}>QUICK CHECK</div>
    <div style={{fontSize:question.fontSize, fontWeight:750, textAlign:'center', maxWidth:1500, marginTop:22, lineHeight:1.2}}>{question.lines.map((l, i) => <div key={i}>{l}</div>)}</div>
    <div style={{display:'flex', gap:40, marginTop:56}}>{quiz.options.map((option, i) => {
      const right = i === quiz.answer, tone = right ? '#5be49b' : '#ff5c5c';
      return <div key={i} style={{minWidth:380, padding:'26px 40px', borderRadius:22, background:colors.panel, display:'flex', alignItems:'center', gap:22,
        border:`3px solid ${revealed > 0 ? tone : colors.accent + '66'}`, opacity:right ? 1 : 1 - .5*revealed,
        transform:`scale(${right ? 1 + .06*revealed : 1 - .04*revealed})`, boxShadow:right && revealed > 0 ? `0 0 ${36*revealed}px ${tone}66` : undefined}}>
        <div style={{width:58, height:58, borderRadius:29, display:'flex', alignItems:'center', justifyContent:'center', fontSize:30, fontWeight:800,
          background:revealed > 0 ? tone : colors.accent, color:'#0b1220'}}>{revealed > 0 ? (right ? '✓' : '✕') : 'AB'[i]}</div>
        <div style={{fontSize:44, fontWeight:750}}>{option}</div>
      </div>;
    })}</div>
    <div style={{height:60, marginTop:40, display:'flex', alignItems:'center', gap:16, fontSize:28, fontWeight:700, color:colors.muted, opacity:waiting ? 1 : 0}}>
      Pause and think {[0, 1, 2].map(i => <span key={i} style={{width:14, height:14, borderRadius:7, background:colors.accent, opacity:left > i/3 ? 1 : .2}}/>)}
    </div>
  </div>;
}

function VoicedOutro({data, voice}:{data:VideoData; voice:Bookend}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const colors = look(data.scenes.at(-1), data.style?.theme, lightVideo(data.scenes));
  const topics = agendaOf(data), next = data.style?.nextTopic;
  const nextAt = next ? cue(voice, /^next$/i) : undefined, thanksAt = cue(voice, /^thanks$/i) ?? Math.max(1.5, voice.duration*.4);
  const likeAt = cue(voice, /^like$/i, thanksAt) ?? thanksAt + 1.2, shareAt = cue(voice, /^share$/i, thanksAt) ?? likeAt + .6, subscribeAt = cue(voice, /^subscribe$/i, thanksAt) ?? shareAt + .8;
  // With a quick check, the recap of what was learned follows it.
  const quiz = voice.quiz, after = quiz ? quiz.end : 0;
  const recapOut = easeOut((t - (nextAt ?? thanksAt) + .2)/.4), nextIn = nextAt === undefined ? 0 : easeOut((t - nextAt)/.45);
  const nextOut = easeOut((t - thanksAt + .2)/.4), thanks = easeOut((t - thanksAt)/.5);
  return <AbsoluteFill style={{background:colors.base, fontFamily:font, color:colors.ink}}>
    {quiz && t < quiz.end && <QuizCard quiz={quiz} t={t} colors={colors}/>}
    {t >= after && recapOut < 1 && topics.length > 1 && <div style={{position:'absolute', inset:0, padding:'0 150px', display:'flex', flexDirection:'column', justifyContent:'center', opacity:easeOut((t - after)/.4)*(1 - recapOut)}}>
      <div style={{fontSize:22, letterSpacing:6, fontWeight:700, color:colors.accent, marginBottom:30}}>WHAT YOU LEARNED</div>
      <TopicList titles={topics} t={t} start={after + .2} step={.18} colors={colors} mark="check"/>
    </div>}
    {next && nextIn > 0 && nextOut < 1 && <div style={{position:'absolute', inset:0, display:'flex', alignItems:'center', justifyContent:'center', opacity:nextIn*(1 - nextOut)}}>
      <div style={{padding:'44px 70px', borderRadius:28, background:colors.panel, border:`3px solid ${colors.accent}`, textAlign:'center', transform:`scale(${.9 + .1*nextIn})`}}>
        <div style={{fontSize:24, letterSpacing:6, fontWeight:800, color:colors.accent}}>UP NEXT</div>
        <div style={{fontSize:fitLabel(next, 1300, 68, 40).fontSize, fontWeight:800, marginTop:14, maxWidth:1300}}>{next}</div>
      </div>
    </div>}
    {thanks > 0 && <div style={{position:'absolute', inset:0, display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', opacity:thanks, paddingBottom:90}}>
      <BrandMark data={data} size={120} t={t} start={thanksAt} accent={colors.accent} ink={colors.ink}/>
      <div style={{fontSize:88, fontWeight:800, color:colors.accent, letterSpacing:-2, marginTop:26, transform:`translateY(${(1 - thanks)*20}px)`}}>Thanks for watching</div>
      <div style={{fontSize:30, fontWeight:600, marginTop:10, color:colors.muted}}>{data.style?.brand ?? 'VISUALFORGE / LEARN'}</div>
      <div style={{display:'flex', gap:28, marginTop:48}}>
        <Action icon="thumbs-up" label="Like" at={likeAt} t={t} colors={colors}/>
        <Action icon="share-2" label="Share" at={shareAt} t={t} colors={colors}/>
        <Action icon="bell" label="Subscribe" at={subscribeAt} t={t} colors={colors} strong/>
      </div>
    </div>}
    <BookendCaption voice={voice} t={t} colors={colors}/>
  </AbsoluteFill>;
}

/** Closing card: a recap of what was covered, then thanks and what comes next. */
export function OutroScene({data}:{data:VideoData}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  if (data.style?.outro) return <VoicedOutro data={data} voice={data.style.outro}/>;
  const colors = look(data.scenes.at(-1), data.style?.theme, lightVideo(data.scenes));
  const enter = easeOut(t/.4);
  // The recap holds for the first half, then yields to the sign-off.
  const recapOut = easeOut((t - 2.4)/.4), thanks = easeOut((t - 2.7)/.5), nextCard = easeOut((t - 3.2)/.5);
  const next = data.style?.nextTopic, topics = agendaOf(data), recap = topics.length > 1;
  return <AbsoluteFill style={{background:colors.base, fontFamily:font, color:colors.ink}}>
    {recap && recapOut < 1 && <div style={{position:'absolute', inset:0, padding:'0 150px', display:'flex', flexDirection:'column', justifyContent:'center', opacity:enter*(1 - recapOut), transform:`translateY(${-recapOut*20}px)`}}>
      <div style={{fontSize:22, letterSpacing:6, fontWeight:700, color:colors.accent, marginBottom:30}}>WHAT YOU LEARNED</div>
      <TopicList titles={topics} t={t} start={.2} step={.18} colors={colors} mark="check"/>
    </div>}
    <div style={{position:'absolute', inset:0, display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', opacity:recap ? thanks : enter}}>
      <div style={{fontSize:84, fontWeight:750, color:colors.accent, letterSpacing:-2, transform:`translateY(${(1-thanks)*20}px)`}}>Thanks for watching</div>
      <div style={{fontSize:34, fontWeight:600, marginTop:18}}>{data.style?.brand ?? 'VISUALFORGE / LEARN'}</div>
      {next
        ? <div style={{marginTop:46, padding:'22px 36px', borderRadius:18, background:colors.panel, border:`2px solid ${colors.accent}55`, opacity:nextCard, transform:`translateY(${(1-nextCard)*24}px)`, textAlign:'center'}}>
            <div style={{fontSize:18, letterSpacing:4, fontWeight:700, color:colors.accent}}>UP NEXT IN THIS SERIES</div>
            <div style={{fontSize:38, fontWeight:700, marginTop:8}}>{next}</div>
          </div>
        : <div style={{fontSize:28, color:colors.muted, marginTop:30, opacity:nextCard}}>Subscribe for more</div>}
    </div>
    <div style={{position:'absolute', left:0, bottom:0, height:7, width:`${clamp01(t/5)*100}%`, background:colors.accent, opacity:.6}}/>
  </AbsoluteFill>;
}
