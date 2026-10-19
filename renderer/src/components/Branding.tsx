import {AbsoluteFill, Img, useCurrentFrame, useVideoConfig} from 'remotion';
import type {VideoData} from '../types';
import {palette} from '../presentation';
import {clamp01, easeOut} from '../transitions';
import {fitLabel} from '../labels';
import {END_SCREEN_SECONDS} from '../timeline';

const font = "'Segoe UI', Selawik, Arial, sans-serif";

/** Initials of the channel label, for channels without a logo image: "VISUALFORGE / LEARN" -> "VL". */
export function monogram(brand: string) {
  const words = brand.split(/[^A-Za-z0-9]+/).filter(Boolean);
  return (words.length > 1 ? words[0][0] + words[1][0] : (words[0] ?? 'V').slice(0, 2)).toUpperCase();
}

/** The channel's logo, or its monogram in a ring, popping in at time `t` (seconds from `start`). */
export function BrandMark({data, size, t, start = 0, accent, ink}: {data: VideoData; size: number; t: number; start?: number; accent: string; ink: string}) {
  const pop = easeOut((t - start)/.45), settle = 1 + .12*Math.sin(clamp01((t - start)/.6)*Math.PI);
  const brand = data.style?.brand ?? 'VISUALFORGE / LEARN', logo = data.style?.logo;
  return <div style={{width: size, height: size, borderRadius: size/2, flex: 'none', overflow: 'hidden', opacity: pop,
    transform: `scale(${(.6 + .4*pop)*settle}) rotate(${(1 - pop)*-25}deg)`, boxShadow: `0 0 ${size*.35}px ${accent}55`,
    border: logo ? 'none' : `${Math.max(3, size*.05)}px solid ${accent}`, display: 'flex', alignItems: 'center', justifyContent: 'center',
    background: logo ? 'transparent' : `${accent}1f`}}>
    {logo ? <Img src={logo} style={{width: '100%', height: '100%', objectFit: 'cover'}}/>
      : <span style={{fontFamily: font, fontWeight: 900, fontSize: size*.38, color: ink, letterSpacing: -1}}>{monogram(brand)}</span>}
  </div>;
}

/** YouTube end-screen element zones on the 1920x1080 frame (videos are 16:9; subscribe is a circle). */
export const END_ZONES = {
  left: {x: 150, y: 300, w: 760, h: 428},
  right: {x: 1010, y: 300, w: 760, h: 428},
  subscribe: {x: 960, y: 880, r: 110},
};

/**
 * 20-second end screen for YouTube end cards: two framed 16:9 zones where the creator places
 * "next video" and "playlist" elements in YouTube Studio, and a subscribe circle with the brand.
 */
export function EndScreen({data}: {data: VideoData}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const p = palette(data.style?.theme), next = data.style?.nextTopic;
  const enter = easeOut(t/.6), boxes = easeOut((t - .4)/.6), sub = easeOut((t - .9)/.5);
  const zone = (z: {x: number; y: number; w: number; h: number}, label: string, title: string, delay: number) => {
    const q = easeOut((t - .4 - delay)/.6), fit = fitLabel(title, z.w - 80, 40, 26);
    return <div style={{position: 'absolute', left: z.x, top: z.y, width: z.w, height: z.h, borderRadius: 22, opacity: q,
      transform: `translateY(${(1 - q)*30}px)`, border: `3px dashed ${p.accent}88`, background: `${p.panel}cc`,
      display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: 40, boxSizing: 'border-box'}}>
      <div style={{fontSize: 22, letterSpacing: 5, fontWeight: 800, color: p.accent}}>{label}</div>
      <div style={{fontSize: fit.fontSize, fontWeight: 750, color: '#f4f3e9', marginTop: 14, lineHeight: 1.15}}>{fit.lines.map((l, i) => <div key={i}>{l}</div>)}</div>
    </div>;
  };
  const s = END_ZONES.subscribe;
  return <AbsoluteFill style={{background: `radial-gradient(circle at 50% 40%, ${p.panel} 0%, ${p.base} 70%)`, fontFamily: font, color: '#f4f3e9', overflow: 'hidden'}}>
    <div style={{position: 'absolute', left: 0, right: 0, top: 110, textAlign: 'center', opacity: enter, transform: `translateY(${(1 - enter)*-20}px)`}}>
      <div style={{fontSize: 76, fontWeight: 800, letterSpacing: -2}}>Keep learning</div>
      <div style={{fontSize: 26, letterSpacing: 6, fontWeight: 700, color: p.accent, marginTop: 10}}>{data.style?.brand ?? 'VISUALFORGE / LEARN'}</div>
    </div>
    {boxes > 0 && zone(END_ZONES.left, next ? 'UP NEXT' : 'WATCH NEXT', next ?? 'Another lesson from this channel', 0)}
    {boxes > 0 && zone(END_ZONES.right, 'THE FULL PLAYLIST', 'Every lesson, in order', .15)}
    <div style={{position: 'absolute', left: s.x - s.r, top: s.y - s.r, width: s.r*2, height: s.r*2, display: 'flex', alignItems: 'center', justifyContent: 'center', opacity: sub}}>
      <BrandMark data={data} size={s.r*2} t={t} start={.9} accent={p.accent} ink="#f4f3e9"/>
    </div>
    <div style={{position: 'absolute', left: s.x + s.r + 30, top: s.y - 24, fontSize: 32, fontWeight: 800, letterSpacing: 4, color: p.accent, opacity: sub}}>SUBSCRIBE</div>
    <div style={{position: 'absolute', left: 0, bottom: 0, height: 7, width: `${clamp01(t/END_SCREEN_SECONDS)*100}%`, background: p.accent, opacity: .5}}/>
  </AbsoluteFill>;
}
