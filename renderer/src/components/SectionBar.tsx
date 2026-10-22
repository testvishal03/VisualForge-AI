import {useCurrentFrame} from 'remotion';
import type {Scene, Section} from '../types';
import {aidPlace} from './ReminderCard';

const FONT = "'Segoe UI', Selawik, Arial, sans-serif";
const ACCENT = '#3ddcff';
const CHIP_SECONDS = 2.8;

type Span = {from: number; durationInFrames: number; scene: Scene};

/**
 * "You are here": the episode's parts as one segmented bar along the top edge, each segment as long as
 * its part runs. Done parts are full, the current one fills as it plays. When a new part begins, a chip
 * names it ("Part 2 of 4 · Gradient descent"), unless a reminder card is about to use that corner.
 */
export function SectionBar({sections, scenes, fps}: {sections: Section[]; scenes: Span[]; fps: number}) {
  const frame = useCurrentFrame();
  const parts = sections.map(s => {
    const rows = scenes.filter(r => r.scene.id >= s.from && r.scene.id <= s.to);
    return rows.length ? {...s, start: rows[0].from, end: rows[rows.length - 1].from + rows[rows.length - 1].durationInFrames, first: rows[0].scene} : null;
  }).filter(p => p !== null);
  if (parts.length < 2 || frame < parts[0].start || frame >= parts[parts.length - 1].end) return null;
  const total = parts.reduce((sum, p) => sum + p.end - p.start, 0);
  const current = parts.findIndex(p => frame >= p.start && frame < p.end);
  const part = parts[current];
  const since = (frame - part.start)/fps;
  const reminder = part.first.reminder;
  const chip = current > 0 && since < CHIP_SECONDS && !(reminder && reminder.t < CHIP_SECONDS + .5);
  const shown = chip ? Math.min(1, since/.3, (CHIP_SECONDS - since)/.4) : 0;
  return <>
    <div style={{position: 'absolute', top: 14, left: 80, right: 80, height: 8, display: 'flex', gap: 8, zIndex: 15}}>
      {parts.map((p, i) => {
        const fill = i < current ? 1 : i > current ? 0 : (frame - p.start)/(p.end - p.start);
        return <div key={i} style={{flex: `${(p.end - p.start)/total} 0 0`, height: '100%', borderRadius: 4, overflow: 'hidden',
          background: 'rgba(150, 165, 190, 0.28)', boxShadow: i === current ? `0 0 10px ${ACCENT}88` : undefined}}>
          <div style={{width: `${fill*100}%`, height: '100%', background: ACCENT, opacity: i === current ? 1 : .75}}/>
        </div>;
      })}
    </div>
    {shown > 0 && <div style={{position: 'absolute', ...aidPlace(!part.first.canvas), opacity: shown, transform: `translateX(${(1 - shown)*-24}px)`,
      display: 'flex', alignItems: 'center', gap: 14, padding: '9px 22px 9px 12px', borderRadius: 14, background: '#0d1530f2',
      border: `2px solid ${ACCENT}`, boxShadow: '0 6px 24px #0008', fontFamily: FONT, color: '#ffffff', zIndex: 20}}>
      <span style={{background: ACCENT, color: '#081022', fontWeight: 800, fontSize: 17, letterSpacing: 1.5, padding: '5px 10px', borderRadius: 8}}>
        PART {current + 1} OF {parts.length}</span>
      <span style={{fontSize: 27, fontWeight: 700}}>{part.title}</span>
    </div>}
  </>;
}
