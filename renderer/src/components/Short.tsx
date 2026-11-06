import {AbsoluteFill, Sequence, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Scene, VideoData} from '../types';
import {CanvasArt, StageBackground} from './CanvasScene';
import {Caption} from './Caption';
import {SceneAudio} from './SceneAudio';
import {BG, COLORS, contentBox, reveal, textWidth} from '../canvas';

export type ShortSpec = {hook: string; topic?: string; title?: string};
export type ShortProps = {videoData: VideoData; short: ShortSpec};

/** A short's scenes back to back: each scene's narration plus a small breath. */
export const shortFrames = (scene: Scene, fps: number) => Math.ceil((scene.duration + .35)*fps);
export const shortLength = (scenes: Scene[], fps: number) => scenes.reduce((sum, s) => sum + shortFrames(s, fps), 0) + Math.ceil(1.5*fps);

function ShortScene({scene, previous, first}: {scene: Scene; previous?: Scene; first: boolean}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const enter = first ? 1 : Math.min(1, t/.25);
  // Zoom to the part of the stage this scene uses, filling the phone screen's width.
  const box = contentBox(scene.canvas!.elements);
  return <AbsoluteFill style={{opacity: enter}}>
    <svg viewBox={`${box.x} ${box.y} ${box.w} ${box.h}`} preserveAspectRatio="xMidYMid meet"
      style={{position: 'absolute', left: 30, top: 540, width: 1020, height: 820}}>
      <CanvasArt elements={scene.canvas!.elements} t={t} previous={previous?.canvas?.elements}/>
    </svg>
    <Caption scene={scene} t={t} highlight={COLORS.yellow}
      style={{position: 'absolute', left: 60, right: 60, top: 1420, textAlign: 'center', fontSize: 64, lineHeight: 1.25, fontWeight: 800, color: '#ffffff'}}
      boxStyle={{background: '#050812', padding: '10px 22px', borderRadius: 18}}/>
    <SceneAudio src={scene.audio}/>
  </AbsoluteFill>;
}

/**
 * 1080×1920 Short from one to three scenes of an episode: a big hook at the top, the real scene
 * animation in the middle, large captions below, and a closing card pointing to the full video.
 */
export function Short({videoData, short}: ShortProps) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const scenes = videoData.scenes;
  const starts: number[] = [];
  scenes.reduce((at, s) => {starts.push(at); return at + shortFrames(s, fps);}, 0);
  const end = starts[starts.length - 1] + shortFrames(scenes[scenes.length - 1], fps);
  const hook = reveal(t, 0, .4), card = reveal(frame/fps, end/fps, .4);
  return <AbsoluteFill style={{background: BG, fontFamily: "'Segoe UI', Selawik, Arial, sans-serif", overflow: 'hidden'}}>
    {/* The dot grid is SVG like the scene art: a CSS gradient background came out darker behind the art. */}
    <svg width={1080} height={1920} style={{position: 'absolute', left: 0, top: 0}}>
      <StageBackground id="short-dots" dot={1.8} tile={45} width={1080} height={1920}/>
    </svg>
    {/* Name the clip's specific idea before the curiosity hook; the episode title can be too broad. */}
    <div style={{position: 'absolute', left: 40, right: 40, top: 105, height: 455, display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', alignItems: 'center', gap: 24}}>
      <div style={{padding: '12px 24px', border: `2px solid ${COLORS.cyan}`, borderRadius: 28, background: '#071522', textAlign: 'center', color: COLORS.cyan,
        fontSize: Math.min(46, 960/Math.max(1, textWidth((short.topic ?? scenes[0]?.headline ?? videoData.title ?? '').toUpperCase(), 1)*1.1)),
        fontWeight: 900, lineHeight: 1.08, letterSpacing: 1, maxWidth: 980}}>
        {(short.topic ?? scenes[0]?.headline ?? videoData.title ?? 'Today’s idea').toUpperCase()}
      </div>
      <div style={{padding: '0 30px', textAlign: 'center', color: '#ffffff', fontSize: short.hook.length > 40 ? 72 : 84,
        fontWeight: 900, lineHeight: 1.08, letterSpacing: -2, opacity: hook, transform: `translateY(${(1 - hook)*30}px)`, textShadow: '0 6px 24px #000c'}}>
        {short.hook}
      </div>
    </div>
    {scenes.map((scene, i) => <Sequence key={scene.id} from={starts[i]} durationInFrames={shortFrames(scene, fps)}>
      <ShortScene scene={scene} previous={scenes[i - 1]} first={i === 0}/>
    </Sequence>)}
    {card > 0 && <AbsoluteFill style={{background: `rgba(11,16,32,${.92*card})`, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
      <div style={{textAlign: 'center', opacity: card}}>
        <div style={{color: COLORS.yellow, fontSize: 84, fontWeight: 900, lineHeight: 1.1}}>Full video</div>
        <div style={{color: '#ffffff', fontSize: 52, fontWeight: 700, marginTop: 24, padding: '0 80px'}}>{short.title ?? videoData.title}</div>
      </div>
    </AbsoluteFill>}
  </AbsoluteFill>;
}
