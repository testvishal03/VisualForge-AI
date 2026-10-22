import {useCurrentFrame, useVideoConfig} from 'remotion';
import type {Reminder} from '../types';

const FONT = "'Segoe UI', Selawik, Arial, sans-serif";

/**
 * A term an earlier episode taught, recalled as this one first says it: "Feature = the clues going in
 * · Ep 6: Features and Labels". Top left, between the title line and the scene, on every scene type.
 */
export function ReminderCard({reminder}: {reminder: Reminder}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const shown = Math.min(1, Math.max(0, (t - reminder.t)/.35), Math.max(0, (reminder.until - t)/.4));
  if (shown <= 0) return null;
  return <div style={{position: 'absolute', left: 80, top: 92, maxWidth: 1180, opacity: shown, transform: `translateY(${(1 - shown)*-12}px)`,
    display: 'flex', alignItems: 'center', gap: 14, padding: '9px 20px 9px 12px', borderRadius: 14, background: '#0d1530f2',
    border: '2px solid #3ddcff', boxShadow: '0 6px 24px #0008', fontFamily: FONT, color: '#ffffff', fontSize: 25, lineHeight: 1.2, zIndex: 20}}>
    <span style={{background: '#3ddcff', color: '#081022', fontWeight: 800, fontSize: 17, letterSpacing: 1.5, padding: '5px 10px', borderRadius: 8}}>REMINDER</span>
    <span><b>{reminder.term}</b> = {reminder.meaning}</span>
    <span style={{color: '#a9b4d0', fontSize: 19, whiteSpace: 'nowrap'}}>· {reminder.source}</span>
  </div>;
}
