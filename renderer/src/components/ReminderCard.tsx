import {useCurrentFrame, useVideoConfig} from 'remotion';
import type {Reminder} from '../types';

const FONT = "'Segoe UI', Selawik, Arial, sans-serif";

/**
 * Where learning aids sit: top left on hand-designed scenes (between the title line and the stage), and
 * low on the left, just above the caption, on the other layouts, whose headline fills the top left.
 */
export const aidPlace = (low?: boolean) => low ? {left: 80, bottom: 128} : {left: 80, top: 92};

/**
 * A term an earlier episode taught, recalled as this one first says it: "Feature = the clues going in
 * · Ep 6: Features and Labels". Top left, between the title line and the scene, on every scene type.
 */
export function ReminderCard({reminder, low}: {reminder: Reminder; low?: boolean}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const shown = Math.min(1, Math.max(0, (t - reminder.t)/.35), Math.max(0, (reminder.until - t)/.4));
  if (shown <= 0) return null;
  return <div style={{position: 'absolute', ...aidPlace(low), maxWidth: 1180, opacity: shown, transform: `translateY(${(1 - shown)*-12}px)`,
    display: 'flex', alignItems: 'center', gap: 14, padding: '9px 20px 9px 12px', borderRadius: 14, background: '#0d1530f2',
    border: '2px solid #3ddcff', boxShadow: '0 6px 24px #0008', fontFamily: FONT, color: '#ffffff', fontSize: 25, lineHeight: 1.2, zIndex: 20}}>
    <span style={{background: '#3ddcff', color: '#081022', fontWeight: 800, fontSize: 17, letterSpacing: 1.5, padding: '5px 10px', borderRadius: 8}}>REMINDER</span>
    <span><b>{reminder.term}</b> = {reminder.meaning}</span>
    <span style={{color: '#a9b4d0', fontSize: 19, whiteSpace: 'nowrap'}}>· {reminder.source}</span>
  </div>;
}

/** "Pause and think" in the silence after a question: three dots run out as the answer approaches. */
export function ThinkPause({think, low}: {think: {t: number; until: number}; low?: boolean}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const shown = Math.min(1, Math.max(0, (t - think.t)/.25), Math.max(0, (think.until + .3 - t)/.3));
  if (shown <= 0) return null;
  const left = Math.max(0, Math.min(1, (think.until - t)/(think.until - think.t)));
  return <div style={{position: 'absolute', ...aidPlace(low), opacity: shown, transform: `scale(${.92 + .08*shown})`, transformOrigin: 'left center',
    display: 'flex', alignItems: 'center', gap: 16, padding: '10px 22px 10px 14px', borderRadius: 14, background: '#0d1530f2',
    border: '2px solid #ffd23f', boxShadow: '0 6px 24px #0008', fontFamily: FONT, color: '#ffffff', fontSize: 27, fontWeight: 700, zIndex: 20}}>
    <span style={{display: 'flex', gap: 6}}>{[0, 1].map(i => <span key={i} style={{width: 8, height: 26, borderRadius: 3, background: '#ffd23f'}}/>)}</span>
    <span>Pause and think</span>
    <span style={{display: 'flex', gap: 8}}>{[0, 1, 2].map(i => <span key={i} style={{width: 12, height: 12, borderRadius: 6,
      background: '#ffd23f', opacity: left > i/3 ? 1 : .2}}/>)}</span>
  </div>;
}
