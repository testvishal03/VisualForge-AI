import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Bookend, Scene, VideoData} from '../types';
import {openingMentions} from '../opening';
import {along, arrowEnds, BG, BOX_SUB, BOX_TITLE, boxSize, BUBBLE, bubbleSize, canvasCamera, COLORS, fitText, PANEL, PILL, placed, plotMapper, reveal, SIZES, tableSize, gridRows, textWidth, treeLayout, wrap, type CanvasElement, type ColorKeyEntry, type PlacedNode} from '../canvas';
import {Caption} from './Caption';
import {ConceptIcon, conceptIcon} from './ConceptIcon';
import {exitProgress, sceneSeconds} from '../transitions';

const FONT = "'Segoe UI', Selawik, Arial, sans-serif", MONO = "Consolas, 'DejaVu Sans Mono', monospace";
const color = (name?: string, fallback = 'cyan') => COLORS[name ?? fallback] ?? COLORS[fallback];
// A concept word ("cart") or a Lucide name ("shopping-cart"); null when neither exists.
const iconName = (name?: string) => name ? conceptIcon(name) : null;

/** One element at reveal progress `p` (0 hidden → 1 in place): fades in while rising 30 px. */
function Element({e, p, t, byId}: {e: CanvasElement; p: number; t: number; byId: Map<string, CanvasElement>}) {
  const x = e.x ?? 960, y = e.y ?? 540, rise = (1 - p)*30, c = color(e.color);
  if (e.type === 'box') {
    const {w, h} = boxSize(e), fill = e.fill ?? 'panel', solid = fill === 'solid';
    const lines = wrap(e.text ?? '', BOX_TITLE, w - 50), subs = e.sub ? wrap(e.sub, BOX_SUB, w - 50) : [];
    const icon = iconName(e.icon), total = lines.length*BOX_TITLE*1.2 + (subs.length ? subs.length*BOX_SUB*1.3 + 10 : 0) + (icon ? 70 : 0);
    const top = y - total/2, cy = top + (icon ? 70 : 0);
    return <g opacity={p} transform={`translate(0 ${rise})`}>
      <rect x={x - w/2} y={y - h/2} width={w} height={h} rx={24} fill={solid ? c : fill === 'tint' ? `${c}26` : fill === 'none' ? 'none' : PANEL} stroke={c} strokeWidth={5}/>
      {icon && <g transform={`translate(${x} ${top + 30})`}><ConceptIcon name={icon} size={56} color={solid ? BG : c} draw={Math.min(1, p*1.4)}/></g>}
      {lines.map((line, i) => <text key={i} x={x} y={cy + (i + .5)*BOX_TITLE*1.2} textAnchor="middle" dominantBaseline="central" fontSize={BOX_TITLE} fontWeight={700} fill={solid ? BG : '#ffffff'}>{line}</text>)}
      {subs.map((line, i) => <text key={`s${i}`} x={x} y={cy + lines.length*BOX_TITLE*1.2 + 10 + (i + .5)*BOX_SUB*1.3} textAnchor="middle" dominantBaseline="central" fontSize={BOX_SUB} fontWeight={600} fill={solid ? BG : COLORS.muted}>{line}</text>)}
    </g>;
  }
  if (e.type === 'arrow' || e.type === 'line') {
    const points = e.type === 'line' ? e.points! : arrowEnds(e, byId);
    const [a, b] = [points[0], points[points.length - 1]], bend = e.curve ?? 0;
    const mx = (a[0] + b[0])/2, my = (a[1] + b[1])/2, len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const ctrl: [number, number] = [mx - (b[1] - a[1])/len*bend, my + (b[0] - a[0])/len*bend];
    const d = e.type === 'line' ? `M${points.map(q => q.join(' ')).join('L')}` : bend ? `M${a[0]} ${a[1]}Q${ctrl[0]} ${ctrl[1]} ${b[0]} ${b[1]}` : `M${a[0]} ${a[1]}L${b[0]} ${b[1]}`;
    const tail = e.type === 'line' ? points[points.length - 2] : bend ? ctrl : a, angle = Math.atan2(b[1] - tail[1], b[0] - tail[0]), L = 26;
    const stroke = color(e.color, 'muted');
    return <g opacity={p > 0 ? 1 : 0}>
      <path d={d} fill="none" stroke={stroke} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" pathLength={1}
        strokeDasharray={e.dashed ? '0.02 0.025' : '1'} strokeDashoffset={e.dashed ? 0 : 1 - p} opacity={e.dashed ? p : 1}/>
      {e.type === 'arrow' && p > .9 && <polygon fill={stroke} opacity={(p - .9)*10}
        points={`${b[0]},${b[1]} ${b[0] - L*Math.cos(angle - .45)},${b[1] - L*Math.sin(angle - .45)} ${b[0] - L*Math.cos(angle + .45)},${b[1] - L*Math.sin(angle + .45)}`}/>}
      {e.label && <text x={bend ? ctrl[0] : mx} y={(bend ? ctrl[1] : my) - 22} textAnchor="middle" fontSize={28} fontWeight={600} fill={COLORS.muted} opacity={p}>{e.label}</text>}
    </g>;
  }
  if (e.type === 'bubble') {
    const {w, h} = bubbleSize(e), size = e.mono ? 32 : BUBBLE, lines = wrap(e.text ?? '', size, w - 70);
    let left = typed(e, t);
    return <g opacity={p} transform={`translate(0 ${rise})`}>
      <rect x={x} y={y} width={w} height={h} rx={28} fill={PANEL} stroke={c} strokeWidth={5}/>
      {lines.map((line, i) => {const shown = line.slice(0, Math.max(0, left)); left -= line.length + 1;
        return <text key={i} x={x + 35} y={y + 30 + (i + .5)*size*1.35} dominantBaseline="central" fontSize={size} fontWeight={600} fontFamily={e.mono ? MONO : FONT} fill="#ffffff">{shown}</text>;})}
    </g>;
  }
  if (e.type === 'pill') {
    const w = textWidth(e.text ?? '', PILL) + 60, h = PILL + 34;
    return <g opacity={p} transform={`translate(0 ${rise})`}>
      <rect x={x - w/2} y={y - h/2} width={w} height={h} rx={h/2} fill={c}/>
      <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fontSize={PILL} fontWeight={700} fill={['red', 'purple', 'line'].includes(e.color ?? '') ? '#ffffff' : BG}>{e.text}</text>
    </g>;
  }
  if (e.type === 'check' || e.type === 'cross') {
    const r = e.r ?? 36, k = r*.38, ink = color(e.color, e.type === 'check' ? 'green' : 'red');
    return <g opacity={p} transform={`translate(${x} ${y}) scale(${.6 + .4*p})`}>
      <circle r={r} fill={ink}/>
      {e.type === 'check'
        ? <path d={`M${-r*.45} 0L${-r*.1} ${r*.35}L${r*.5} ${-r*.35}`} fill="none" stroke={BG} strokeWidth={r*.22} strokeLinecap="round" strokeLinejoin="round"/>
        : <path d={`M${-k} ${-k}L${k} ${k}M${-k} ${k}L${k} ${-k}`} stroke={BG} strokeWidth={r*.22} strokeLinecap="round"/>}
    </g>;
  }
  if (e.type === 'stamp') {
    const ink = color(e.color, 'red'), scale = 1 + (1 - p)*.6, w = textWidth(e.text ?? '', 64) + 70;
    return <g opacity={p} transform={`translate(${x} ${y}) scale(${scale}) rotate(-4)`}>
      <rect x={-w/2} y={-55} width={w} height={110} rx={16} fill={BG} stroke={ink} strokeWidth={9}/>
      <text textAnchor="middle" dominantBaseline="central" fontSize={64} fontWeight={800} fill={ink}>{e.text}</text>
    </g>;
  }
  if (e.type === 'text' || e.type === 'headline') {
    const [wanted, weight] = SIZES[e.type === 'headline' ? 'h2' : String(e.size ?? 'body')] ?? SIZES.body;
    const anchor = e.align === 'left' ? 'start' : e.align === 'right' ? 'end' : 'middle', at = e.type === 'headline' ? 960 : x;
    const size = fitText(e.text ?? '', wanted, at, e.align);
    return <text x={at} y={(e.type === 'headline' ? e.y ?? 210 : y) + rise} textAnchor={anchor} dominantBaseline="central"
      fontSize={size} fontWeight={weight} letterSpacing={size > 100 ? -3 : 0} fill={color(e.color, 'white')} opacity={p}>{(e.text ?? '').slice(0, typed(e, t))}</text>;
  }
  if (e.type === 'bracket') {
    const ink = color(e.color, 'yellow'), x1 = e.x1!, x2 = e.x2!;
    return <g opacity={p}>
      <path d={`M${x1} ${y - 50}V${y}H${x2}V${y - 50}`} fill="none" stroke={ink} strokeWidth={6} pathLength={1} strokeDasharray="1" strokeDashoffset={1 - p}/>
      {e.label && <text x={(x1 + x2)/2} y={y + 80} textAnchor="middle" dominantBaseline="central" fontSize={64} fontWeight={750} fill={ink}>{e.label}</text>}
    </g>;
  }
  if (e.type === 'ring') {
    return <g opacity={p}>
      <circle cx={x} cy={y} r={(e.r ?? 100)*(.85 + .15*p)} fill="none" stroke={c} strokeWidth={6}/>
      {e.text && <text x={x} y={y} textAnchor="middle" dominantBaseline="central" fontSize={64} fontWeight={750} fill={c}>{e.text}</text>}
    </g>;
  }
  if (e.type === 'bar') {
    const w = e.w ?? 100, h = e.h ?? 30;
    return <g opacity={p}>
      <rect x={x} y={y + h*(1 - p)} width={w} height={h*p} rx={Math.min(8, h/2)} fill={c}/>
      {e.text && <text x={x + w/2} y={y + h/2} textAnchor="middle" dominantBaseline="central" fontSize={28} fontWeight={700} fill={BG}>{e.text}</text>}
    </g>;
  }
  if (e.type === 'icon') {
    const name = iconName(e.name);
    return name ? <g opacity={p} transform={`translate(${x} ${y + rise})`}><ConceptIcon name={name} size={Number(e.size ?? 96)} color={c} draw={p}/></g> : null;
  }
  if (e.type === 'mover') {
    const [a, b] = arrowEnds(e, byId), m = reveal(t, e.t, e.dur ?? 1.2), px = a[0] + (b[0] - a[0])*m, py = a[1] + (b[1] - a[1])*m;
    const w = e.text ? textWidth(e.text, 30) + 50 : 0;
    // It delivers its message: a moment after arriving it fades, leaving the destination readable.
    const arrived = e.t + (e.dur ?? 1.2), gone = reveal(t, arrived + .35, .4);
    return <g opacity={Math.min(1, p*2)*(1 - gone)}>
      {e.text ? <><rect x={px - w/2} y={py - 26} width={w} height={52} rx={26} fill={c}/><text x={px} y={py} textAnchor="middle" dominantBaseline="central" fontSize={30} fontWeight={700} fill={BG}>{e.text}</text></>
        : <circle cx={px} cy={py} r={18} fill={c}/>}
    </g>;
  }
  // ---- Machine-learning visuals ----
  const plot = e.plot ? byId.get(e.plot) : undefined, map = plot ? plotMapper(plot) : (dx: number, dy: number): [number, number] => [dx, dy];
  const toPath = (pts: [number, number][]) => pts.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)} ${q[1].toFixed(1)}`).join('');
  const clip = plot ? `url(#plot-${plot.id})` : undefined;
  if (e.type === 'plot') {
    const w = e.w ?? 800, h = e.h ?? 500, x0 = x - w/2, y0 = y - h/2, ink = color(e.color, 'muted');
    const grid = e.grid !== false ? [1, 2, 3, 4].map(k => k/5) : [];
    // Gridded plots also show their scale: six tick values along each axis.
    const ticks = e.grid !== false ? [0, 1, 2, 3, 4, 5].map(k => k/5) : [];
    const [ax, bx] = e.xRange ?? [0, 10], [ay, by] = e.yRange ?? [0, 10];
    const value = (low: number, high: number, f: number) => {const v = low + (high - low)*f; return Math.abs(high - low) >= 5 ? String(Math.round(v)) : String(Math.round(v*10)/10);};
    const below = ticks.length ? 30 : 0;
    return <g opacity={p}>
      {grid.map(f => <path key={`g${f}`} d={`M${x0 + f*w} ${y0}V${y0 + h}M${x0} ${y0 + f*h}H${x0 + w}`} stroke={COLORS.line} strokeWidth={2} opacity={.7}/>)}
      <path d={`M${x0} ${y0 - 10}V${y0 + h}H${x0 + w + 10}`} fill="none" stroke={ink} strokeWidth={5} strokeLinecap="round" pathLength={1} strokeDasharray="1" strokeDashoffset={1 - p}/>
      {ticks.map(f => <text key={`x${f}`} x={x0 + f*w} y={y0 + h + 30} textAnchor="middle" fontSize={22} fontWeight={600} fill={COLORS.muted} opacity={.85}>{value(ax, bx, f)}</text>)}
      {ticks.map(f => <text key={`y${f}`} x={x0 - 14} y={y0 + h - f*h} textAnchor="end" dominantBaseline="central" fontSize={22} fontWeight={600} fill={COLORS.muted} opacity={.85}>{value(ay, by, f)}</text>)}
      {e.xLabel && <text x={x0 + w/2} y={y0 + h + 48 + below} textAnchor="middle" fontSize={30} fontWeight={600} fill={COLORS.muted}>{e.xLabel}</text>}
      {e.yLabel && <text x={x0 - 40 - below*1.5} y={y0 + h/2} textAnchor="middle" fontSize={30} fontWeight={600} fill={COLORS.muted} transform={`rotate(-90 ${x0 - 40 - below*1.5} ${y0 + h/2})`}>{e.yLabel}</text>}
    </g>;
  }
  if (e.type === 'points') {
    const data = e.data ?? [], gap = e.stagger ?? Math.min(.08, 1.2/Math.max(1, data.length)), r = e.r ?? 13;
    return <g clipPath={clip}>{data.map((d, i) => {
      const q = reveal(t, e.t + i*gap, .35), [px, py] = map(d[0], d[1]);
      return q > 0 ? <circle key={i} cx={px} cy={py} r={r*(.4 + .6*q)} fill={color(e.classes?.[d[2] ?? 0] ?? e.color, 'cyan')} opacity={q} stroke={BG} strokeWidth={3}/> : null;
    })}</g>;
  }
  if (e.type === 'curve') {
    const data = e.data ?? [];
    const morph = e.start ? reveal(t, e.t + .5, e.dur ?? 1.4) : 1;
    const pts = data.map((d, i) => map(e.start ? e.start[i][0] + (d[0] - e.start[i][0])*morph : d[0], e.start ? e.start[i][1] + (d[1] - e.start[i][1])*morph : d[1]));
    const drawn = e.start ? 1 : reveal(t, e.t, e.dur ?? 1);
    return <g clipPath={clip} opacity={e.start ? p : 1}>
      <path d={toPath(pts)} fill="none" stroke={color(e.color, 'yellow')} strokeWidth={7} strokeLinecap="round" strokeLinejoin="round"
        pathLength={1} strokeDasharray={e.dashed ? '0.015 0.02' : '1'} strokeDashoffset={e.dashed ? 0 : 1 - drawn} opacity={e.dashed ? drawn : 1}/>
    </g>;
  }
  if (e.type === 'dot') {
    const route = e.path ? e.path.map(d => map(d[0], d[1])) : [map(e.x ?? 960, e.y ?? 540)];
    const [px, py] = along(route, reveal(t, e.t + .3, e.dur ?? 2.2)), ink = color(e.color, 'red'), r = e.r ?? 18;
    return <g opacity={p}>
      <circle cx={px} cy={py} r={r} fill={ink} stroke={BG} strokeWidth={4}/>
      <circle cx={px} cy={py} r={r + 12} fill="none" stroke={ink} strokeWidth={3} opacity={.45}/>
      {e.label && <text x={px} y={py - r - 26} textAnchor="middle" fontSize={28} fontWeight={700} fill={ink}>{e.label}</text>}
    </g>;
  }
  if (e.type === 'segments') {
    const rows = e.segments ?? [], gap = Math.min(.08, 1/Math.max(1, rows.length));
    return <g clipPath={clip}>{rows.map((seg, i) => {
      const q = reveal(t, e.t + i*gap, .4), [ax, ay] = map(seg[0], seg[1]), [bx, by] = map(seg[2], seg[3]);
      return q > 0 ? <path key={i} d={`M${ax} ${ay}L${ax + (bx - ax)*q} ${ay + (by - ay)*q}`} stroke={color(e.color, 'red')} strokeWidth={4}
        strokeDasharray={e.dashed === false ? undefined : '10 8'}/> : null;
    })}</g>;
  }
  if (e.type === 'region') {
    const pts = (e.polygon ?? []).map(d => map(d[0], d[1]));
    return <g clipPath={clip}><polygon points={pts.map(q => q.join(',')).join(' ')} fill={color(e.color, 'cyan')} opacity={.18*p}/></g>;
  }
  if (e.type === 'table') {
    const rows = e.rows ?? [], cw = e.colWidth ?? 220, rh = e.rowHeight ?? 72, gap = e.stagger ?? .15, {w} = tableSize(e);
    const marks = new Map((e.highlight ?? []).map(([r, c, col]) => [`${r},${c}`, color(col)]));
    return <g>{rows.map((row, r) => {
      const q = reveal(t, e.t + r*gap, .4), head = e.header && r === 0;
      return q > 0 ? <g key={r} opacity={q} transform={`translate(0 ${(1 - q)*20})`}>
        {head && <rect x={x} y={y} width={w} height={rh} rx={12} fill={color(e.color, 'line')} opacity={.9}/>}
        {row.map((cell, c) => {
          const mark = marks.get(`${r},${c}`);
          return <g key={c}>
            <rect x={x + c*cw + 3} y={y + r*rh + 3} width={cw - 6} height={rh - 6} rx={10} fill={mark ? `${mark}33` : head ? 'none' : PANEL} stroke={mark ?? COLORS.line} strokeWidth={mark ? 4 : 2}/>
            <text x={x + c*cw + cw/2} y={y + r*rh + rh/2} textAnchor="middle" dominantBaseline="central" fontSize={Math.min(32, rh*.42)}
              fontWeight={head || c === 0 ? 700 : 600} fill={mark ?? (head ? '#ffffff' : c === 0 ? COLORS.muted : '#ffffff')}>{cell}</text>
          </g>;
        })}
      </g> : null;
    })}</g>;
  }
  if (e.type === 'network') {
    const layers = e.layers ?? [2, 2], w = e.w ?? 800, h = e.h ?? 400, x0 = x - w/2, y0 = y - h/2, ink = color(e.color, 'cyan');
    const pos = layers.map((n, l) => Array.from({length: n}, (_, k) => [x0 + (layers.length === 1 ? w/2 : l*w/(layers.length - 1)), y0 + (k + .5)*h/n] as [number, number]));
    const layerP = (l: number) => reveal(t, e.t + l*.45, .45);
    // A fixed pseudo-random weight per edge: thickness shows strength, colour shows sign.
    const weight = (l: number, k: number, j: number) => {const v = Math.sin(l*12.9898 + k*78.233 + j*37.719)*43758.5453; return (v - Math.floor(v))*2 - 1;};
    // Signal flow: a pulse leaves each layer in turn (0.5 s per layer), repeated if asked.
    const HOP = .5, pass = layers.length*HOP + .3, back = e.flow?.direction === 'backward';
    // Backward flow (backpropagation): red gradient pulses leave the output layer first and travel toward the input.
    const order = (l: number) => back ? layers.length - 2 - l : l, litOrder = (l: number) => back ? layers.length - 1 - l : l;
    const hop = (l: number) => {
      if (!e.flow) return -1;
      for (let r = e.flow.repeat - 1; r >= 0; r--) {const q = (t - e.flow.t - r*pass - order(l)*HOP)/HOP; if (q >= 0 && q <= 1) return back ? 1 - q : q;}
      return -1;
    };
    const lit = (l: number) => e.flow ? Math.max(0, ...Array.from({length: e.flow.repeat}, (_, r) => 1 - Math.abs(t - e.flow!.t - r*pass - litOrder(l)*HOP)/.35)) : 0;
    const pulse = back ? COLORS.red : COLORS.yellow;
    return <g>
      {pos.slice(1).map((col, l) => col.map((b, k) => pos[l].map((a, j) => {
        const q = reveal(t, e.t + (l + 1)*.45 - .2, .4), w = weight(l, k, j);
        return q > 0 ? <path key={`${l}-${k}-${j}`} d={`M${a[0]} ${a[1]}L${a[0] + (b[0] - a[0])*q} ${a[1] + (b[1] - a[1])*q}`}
          stroke={e.weights ? (w > 0 ? COLORS.cyan : COLORS.pink) : COLORS.line} strokeWidth={e.weights ? 1 + 5*Math.abs(w) : 3} opacity={e.weights ? .35 + .5*Math.abs(w) : 1}/> : null;
      })))}
      {pos.slice(1).map((col, l) => {
        const q = hop(l);
        return q < 0 ? null : col.map((b, k) => pos[l].map((a, j) => <circle key={`f${l}-${k}-${j}`} cx={a[0] + (b[0] - a[0])*q} cy={a[1] + (b[1] - a[1])*q} r={7}
          fill={pulse} opacity={.9*Math.sin(q*Math.PI) + .1}/>));
      })}
      {pos.map((col, l) => col.map(([cx, cy], k) => {
        const q = layerP(l), glow = lit(l);
        return q > 0 ? <circle key={`${l}-${k}`} cx={cx} cy={cy} r={24*(.5 + .5*q)*(1 + .15*glow)} fill={glow > 0 ? `${pulse}${Math.round(glow*160).toString(16).padStart(2, '0')}` : PANEL}
          stroke={glow > .3 ? pulse : l === 0 ? COLORS.cyan : l === layers.length - 1 ? COLORS.pink : ink} strokeWidth={5} opacity={q}/> : null;
      }))}
      {(e.labels ?? []).map((label, l) => pos[l] && <text key={`t${l}`} x={pos[l][0][0]} y={y0 + h + 50} textAnchor="middle" fontSize={28} fontWeight={600} fill={COLORS.muted} opacity={layerP(l)}>{label}</text>)}
    </g>;
  }
  if (e.type === 'compare') {
    // Two panels with titles and a "vs" divider; the verdict marks the loser with a cross and the winner with a tick.
    const X = e.x ?? 80, Y = e.y ?? 150, W = e.w ?? 1760, H = e.h ?? 770, half = (W - 40)/2, v = e.verdict;
    const shown = v ? reveal(t, v.t, .45) : 0;
    const panel = (side: 'left'|'right', px: number) => {
      const spec = side === 'left' ? e.left : e.right, ink = color(spec?.color, side === 'left' ? 'pink' : 'cyan');
      const won = v ? v.winner === side : false, label = v?.[side];
      return <g key={side}>
        <rect x={px} y={Y} width={half} height={H} rx={22} fill={`${ink}0f`} stroke={shown > 0 ? (won ? COLORS.green : COLORS.red) : `${ink}66`}
          strokeWidth={shown > 0 ? 3 + 3*shown : 3} opacity={v && !won ? 1 - .35*shown : 1}/>
        <rect x={px} y={Y} width={half} height={74} rx={22} fill={`${ink}26`}/>
        <text x={px + half/2} y={Y + (spec?.sub ? 30 : 38)} textAnchor="middle" dominantBaseline="central" fontSize={34} fontWeight={800} fill={ink}>{spec?.title}</text>
        {spec?.sub && <text x={px + half/2} y={Y + 58} textAnchor="middle" dominantBaseline="central" fontSize={20} fontWeight={600} fill={COLORS.muted}>{spec.sub}</text>}
        {shown > 0 && <g opacity={shown} transform={`translate(${px + half/2} ${Y + H - 52}) scale(${.8 + .2*shown})`}>
          <rect x={-170} y={-30} width={340} height={60} rx={30} fill={won ? COLORS.green : COLORS.red}/>
          <circle cx={-140} cy={0} r={18} fill={BG}/>
          <path d={won ? 'M-149 0l7 7 12-14' : 'M-147 -7l14 14M-133 -7l-14 14'} stroke={won ? COLORS.green : COLORS.red} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" fill="none"/>
          <text x={14} y={0} textAnchor="middle" dominantBaseline="central" fontSize={26} fontWeight={800} fill={BG}>{label ?? (won ? 'Better' : 'Worse')}</text>
        </g>}
      </g>;
    };
    return <g opacity={p}>
      {panel('left', X)}
      {panel('right', X + half + 40)}
      <circle cx={X + half + 20} cy={Y + H/2} r={30} fill={BG} stroke={COLORS.line} strokeWidth={3}/>
      <text x={X + half + 20} y={Y + H/2} textAnchor="middle" dominantBaseline="central" fontSize={22} fontWeight={800} fill={COLORS.muted}>vs</text>
    </g>;
  }
  if (e.type === 'neuron') {
    // Inputs, then each input x weight in turn, then the sum with bias, the activation and the output.
    const inputs = e.inputs ?? [], weights = (e.weights as number[]) ?? [], n = inputs.length, S = e.step ?? .7;
    const num = (v: number) => (Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2)).replace(/\.?0+$/, '') || '0';
    const ix = x - 430, sx = x - 40, ax = x + 190, ox = x + 430, gap = Math.min(150, 400/Math.max(1, n - 1));
    const iy = (i: number) => y + (i - (n - 1)/2)*gap;
    const at = (k: number) => e.t + S*k, sumAt = at(n + 1), actAt = at(n + 2), outAt = at(n + 3);
    const ink = color(e.color, 'yellow'), q0 = reveal(t, e.t, .4);
    const product = (i: number) => reveal(t, at(1 + i), .35);
    const curve = (kind?: string) => {
      const pts = Array.from({length: 21}, (_, k) => {const z = -2 + k*.2;
        const v = kind === 'sigmoid' ? 1/(1 + Math.exp(-3*z)) : kind === 'tanh' ? (Math.tanh(z) + 1)/2 : kind === 'step' ? (z >= 0 ? 1 : 0) : kind === 'linear' ? (z + 2)/4 : Math.max(0, z)/2;
        return `${k ? 'L' : 'M'}${ax - 50 + k*5} ${y + 22 - v*44}`;});
      return pts.join('');
    };
    return <g>
      {inputs.map((v, i) => {
        // Labels sit near the input end of each arrow, where the arrows are still apart (they converge on the sum).
        const q = product(i), [x1, y1] = [ix + 40, iy(i)], [x2, y2] = [sx - 80, y], mx = x1 + (x2 - x1)*.36, my = y1 + (y2 - y1)*.36;
        return <g key={`i${i}`} opacity={q0}>
          <path d={`M${x1} ${y1}L${x2} ${y2}`} stroke={q > 0 ? COLORS.purple : COLORS.line} strokeWidth={2 + 6*Math.min(1, Math.abs(weights[i] ?? 0))} opacity={.5 + .5*q}/>
          <circle cx={ix} cy={iy(i)} r={36} fill={PANEL} stroke={COLORS.cyan} strokeWidth={5}/>
          <text x={ix} y={iy(i)} textAnchor="middle" dominantBaseline="central" fontSize={26} fontWeight={800} fill="#ffffff">{num(v)}</text>
          {e.labels?.[i] && <text x={ix - 50} y={iy(i)} textAnchor="end" dominantBaseline="central" fontSize={24} fontWeight={600} fill={COLORS.muted}>{e.labels[i]}</text>}
          {/* One label per arrow: the weight, replaced by the product once it is computed. */}
          <text x={mx} y={my - 14} textAnchor="middle" fontSize={24} fontWeight={700} fill={q > .5 ? ink : COLORS.purple}>
            {q > .5 ? `${num(v)} × ${num(weights[i] ?? 0)} = ${num(e.products?.[i] ?? 0)}` : `w = ${num(weights[i] ?? 0)}`}
          </text>
        </g>;
      })}
      {reveal(t, e.t + .3, .4) > 0 && <g opacity={reveal(t, e.t + .3, .4)}>
        <rect x={sx - 80} y={y - 60} width={160} height={120} rx={18} fill={PANEL} stroke={reveal(t, sumAt, .3) > 0 ? ink : COLORS.line} strokeWidth={5}/>
        <text x={sx} y={y - 22} textAnchor="middle" fontSize={34} fontWeight={800} fill="#ffffff">Σ</text>
        <text x={sx} y={y + 24} textAnchor="middle" fontSize={26} fontWeight={800} fill={ink} opacity={reveal(t, sumAt, .3)}>{num((e.sum ?? 0)*reveal(t, sumAt, .6))}</text>
        <text x={sx} y={y + 92} textAnchor="middle" fontSize={22} fontWeight={600} fill={COLORS.muted}>{`+ bias ${num(e.bias ?? 0)}`}</text>
        <path d={`M${sx + 84} ${y}L${ax - 88} ${y}`} stroke={reveal(t, actAt, .3) > 0 ? ink : COLORS.line} strokeWidth={4}/>
        <rect x={ax - 84} y={y - 60} width={168} height={120} rx={18} fill={PANEL} stroke={reveal(t, actAt, .3) > 0 ? COLORS.pink : COLORS.line} strokeWidth={5}/>
        <path d={curve(e.activation)} fill="none" stroke={COLORS.pink} strokeWidth={4} strokeLinecap="round"/>
        <text x={ax} y={y + 92} textAnchor="middle" fontSize={22} fontWeight={600} fill={COLORS.muted}>{e.activation ?? 'relu'}</text>
        <path d={`M${ax + 88} ${y}L${ox - 50} ${y}`} stroke={reveal(t, outAt, .3) > 0 ? COLORS.pink : COLORS.line} strokeWidth={4}/>
        <circle cx={ox} cy={y} r={46} fill={PANEL} stroke={COLORS.pink} strokeWidth={6}/>
        <text x={ox} y={y} textAnchor="middle" dominantBaseline="central" fontSize={28} fontWeight={800} fill="#ffffff" opacity={reveal(t, outAt, .3)}>{num(e.output ?? 0)}</text>
        <text x={ox} y={y + 80} textAnchor="middle" fontSize={22} fontWeight={600} fill={COLORS.muted}>output</text>
      </g>}
    </g>;
  }
  if (e.type === 'descent' && plot) {
    // Contour rings of the loss bowl a(x-cx)^2 + b(y-cy)^2, and the ball stepping along the computed path.
    const [cx, cy] = e.center ?? [0, 0], [a, b] = e.scale ?? [1, 1], path = e.path ?? [], S = e.step ?? .5;
    const [px0, py0] = map(cx, cy), levels = [36, 25, 16, 9, 4, 1];
    const done = Math.max(0, Math.min(path.length - 1, (t - e.t - .5)/S)), i = Math.floor(done), f = done - i;
    const here = path[i] && path[Math.min(path.length - 1, i + 1)] ? [path[i][0] + (path[Math.min(path.length - 1, i + 1)][0] - path[i][0])*f, path[i][1] + (path[Math.min(path.length - 1, i + 1)][1] - path[i][1])*f] : [cx, cy];
    const [hx, hy] = map(here[0], here[1]), ink = color(e.color, 'yellow');
    return <g clipPath={clip} opacity={p}>
      {levels.map((L, k) => {
        const [rx] = map(cx + Math.sqrt(L/a), cy), [, ry] = map(cx, cy + Math.sqrt(L/b));
        return <ellipse key={k} cx={px0} cy={py0} rx={Math.abs(rx - px0)} ry={Math.abs(ry - py0)} fill={COLORS.red} fillOpacity={.05 + k*.035} stroke={COLORS.red} strokeOpacity={.35} strokeWidth={2}/>;
      })}
      <circle cx={px0} cy={py0} r={8} fill={COLORS.green}/>
      {path.slice(0, i + 1).map((s, k) => {const [qx, qy] = map(s[0], s[1]); return <circle key={k} cx={qx} cy={qy} r={7} fill={ink} opacity={.6}/>;})}
      <path d={path.slice(0, i + 1).map((s, k) => {const [qx, qy] = map(s[0], s[1]); return `${k ? 'L' : 'M'}${qx} ${qy}`;}).join('') + `L${hx} ${hy}`} fill="none" stroke={ink} strokeWidth={4} strokeDasharray="10 8"/>
      <circle cx={hx} cy={hy} r={20} fill={ink} stroke={BG} strokeWidth={4}/>
      {path[i] && <text x={hx + 30} y={hy - 28} fontSize={26} fontWeight={800} fill={ink}>{`loss ${(a*(here[0] - cx)**2 + b*(here[1] - cy)**2).toFixed(1)}`}</text>}
    </g>;
  }
  if (e.type === 'rnn') {
    // The same cell repeated over the sequence; each step reads a token and passes the hidden state right.
    const tokens = e.tokens ?? [], n = tokens.length, w = e.w ?? 1200, slot = w/n, S = e.step ?? .8, ink = color(e.color, 'yellow');
    const cellAt = (i: number) => e.t + .4 + i*S;
    return <g opacity={p}>
      {tokens.map((tok, i) => {
        const cx = x + slot*(i + .5), on = reveal(t, cellAt(i), .35), next = reveal(t, cellAt(i) + S*.45, S*.5);
        return <g key={i}>
          <rect x={cx - 70} y={y + 110} width={140} height={56} rx={28} fill={on > 0 ? `${COLORS.cyan}33` : PANEL} stroke={COLORS.cyan} strokeWidth={3}/>
          <text x={cx} y={y + 138} textAnchor="middle" dominantBaseline="central" fontSize={26} fontWeight={700} fill="#ffffff">{tok}</text>
          <path d={`M${cx} ${y + 106}L${cx} ${y + 56}`} stroke={on > 0 ? COLORS.cyan : COLORS.line} strokeWidth={4}/>
          <rect x={cx - 80} y={y - 50} width={160} height={100} rx={16} fill={on > 0 ? `${ink}22` : PANEL} stroke={on > 0 ? ink : COLORS.line} strokeWidth={5}/>
          <text x={cx} y={y} textAnchor="middle" dominantBaseline="central" fontSize={28} fontWeight={800} fill={on > 0 ? ink : COLORS.muted}>{e.unit ?? 'RNN'}</text>
          {i < n - 1 && <g>
            <path d={`M${cx + 82} ${y}L${cx + slot - 84} ${y}`} stroke={next > 0 ? COLORS.purple : COLORS.line} strokeWidth={4}/>
            {next > 0 && next < 1 && <g transform={`translate(${cx + 82 + (slot - 166)*next} ${y})`}><circle r={20} fill={COLORS.purple}/><text textAnchor="middle" dominantBaseline="central" fontSize={20} fontWeight={800} fill={BG}>h</text></g>}
          </g>}
          {e.outputs?.[i] && <g opacity={reveal(t, cellAt(i) + .25, .35)}>
            <path d={`M${cx} ${y - 54}L${cx} ${y - 120}`} stroke={COLORS.pink} strokeWidth={4}/>
            <rect x={cx - 70} y={y - 186} width={140} height={56} rx={28} fill={`${COLORS.pink}33`} stroke={COLORS.pink} strokeWidth={3}/>
            <text x={cx} y={y - 158} textAnchor="middle" dominantBaseline="central" fontSize={26} fontWeight={700} fill="#ffffff">{e.outputs[i]}</text>
          </g>}
        </g>;
      })}
    </g>;
  }
  if (e.type === 'attention') {
    // One token looks at every token; arc thickness and label are its attention weight.
    const tokens = e.tokens ?? [], n = tokens.length, w = e.w ?? 1200, slot = w/n, S = e.step ?? .3, focus = e.focus ?? 0;
    const weights = (e.weights as number[]) ?? [], top = Math.max(...weights, 1e-9), ink = color(e.color, 'yellow');
    const cx = (i: number) => x + slot*(i + .5);
    const order = weights.map((_, i) => i).sort((i, j) => weights[i] - weights[j]);
    return <g opacity={p}>
      {order.map((i, k) => {
        const q = reveal(t, e.t + .5 + k*S, .5), share = weights[i]/top, x1 = cx(focus), x2 = cx(i);
        // Other tokens get an arc; the token's attention to itself is a small loop underneath, clear of the arcs.
        const self = i === focus, lift = 60 + Math.abs(x2 - x1)*.35, mid = (x1 + x2)/2;
        const d = self ? `M${x1 - 34} ${y + 32}C${x1 - 60} ${y + 110} ${x1 + 60} ${y + 110} ${x1 + 34} ${y + 32}` : `M${x1} ${y - 34}Q${mid} ${y - 34 - lift*2} ${x2} ${y - 34}`;
        return q > 0 ? <g key={i}>
          <path d={d} fill="none" stroke={ink} strokeWidth={2 + 14*share} strokeLinecap="round" opacity={(.25 + .75*share)*q} pathLength={1} strokeDasharray="1" strokeDashoffset={1 - q}/>
          <text x={self ? x1 + 70 : mid} y={self ? y + 104 : y - 34 - lift - 12} textAnchor={self ? 'start' : 'middle'} fontSize={24} fontWeight={800} fill={ink} opacity={q}>{weights[i].toFixed(2)}</text>
        </g> : null;
      })}
      {tokens.map((tok, i) => <g key={`t${i}`}>
        <rect x={cx(i) - 80} y={y - 30} width={160} height={60} rx={30} fill={i === focus ? COLORS.pink : PANEL} stroke={i === focus ? COLORS.pink : COLORS.cyan} strokeWidth={3}/>
        <text x={cx(i)} y={y} textAnchor="middle" dominantBaseline="central" fontSize={28} fontWeight={800} fill={i === focus ? BG : '#ffffff'}>{tok}</text>
      </g>)}
    </g>;
  }
  if (e.type === 'denoise') {
    // Each stage mixes less noise into the picture; a fixed per-cell noise keeps renders identical.
    const img = e.image ?? [[0]], c = e.cell ?? 40, stages = e.stages ?? 5, S = e.step ?? .8, ink = color(e.color, 'cyan');
    const noise = (r: number, k: number, s: number) => {const v = Math.sin(r*91.7 + k*47.3 + s*13.1)*43758.5453; return v - Math.floor(v);};
    const progress = Math.max(0, Math.min(stages - 1, (t - e.t - .3)/S)), s0 = Math.floor(progress), f = progress - s0;
    const level = (r: number, k: number, s: number) => {const mix = s/(stages - 1); return img[r][k]*mix + noise(r, k, s)*(1 - mix);};
    return <g opacity={p}>
      {img.map((row, r) => row.map((_, k) => {
        const v = level(r, k, s0) + (level(r, k, Math.min(stages - 1, s0 + 1)) - level(r, k, s0))*f;
        return <rect key={`${r}-${k}`} x={x + k*c + 1} y={y + r*c + 1} width={c - 2} height={c - 2} rx={Math.min(6, c*.15)} fill={ink} fillOpacity={.06 + .9*v}/>;
      }))}
      <text x={x + img[0].length*c/2} y={y + img.length*c + 36} textAnchor="middle" fontSize={26} fontWeight={700} fill={COLORS.muted}>
        {progress >= stages - 1 ? 'Denoised' : `Denoising: step ${s0 + 1} of ${stages - 1}`}
      </text>
    </g>;
  }
  if (e.type === 'grid') {
    // A matrix or heatmap; a window slides across it (convolution) and "reveal" shows cells in step with it.
    const rows = gridRows(e), cell = e.cell ?? 72, cols = rows[0]?.length ?? 0, ink = color(e.color, 'cyan');
    const nums = rows.flat().filter((v): v is number => typeof v === 'number');
    const lo = Math.min(...nums), hi = Math.max(...nums);
    const level = (v: number|string) => typeof v === 'number' && hi > lo ? (v - lo)/(hi - lo) : typeof v === 'number' ? .5 : 0;
    const shown = (v: number|string) => typeof v === 'number' ? (e.decimals !== undefined ? v.toFixed(e.decimals) : Number.isInteger(v) ? String(v) : v.toFixed(1)) : v;
    const marks = new Map((e.highlight ?? []).map(([r, c, col]) => [`${r},${c}`, color(col)]));
    const win = e.window, size = win?.size ?? [1, 1];
    // The window's place at time t: it glides to each path position at the start of its step.
    let wq = 0, wr = 0, wc = 0, inWindow = (_r: number, _c: number) => false;
    if (win && t >= win.t) {
      const i = Math.min(win.path.length - 1, Math.floor((t - win.t)/win.step)), m = i ? Math.min(1, ((t - win.t) - i*win.step)/.22) : 1;
      const [pr, pc] = win.path[Math.max(0, i - 1)], [nr, nc] = win.path[i];
      wr = pr + (nr - pr)*m; wc = pc + (nc - pc)*m;
      wq = reveal(t, win.t, .3)*(1 - reveal(t, win.t + win.path.length*win.step + .4, .4));
      inWindow = (r, c) => wq > .5 && r >= nr && r < nr + size[0] && c >= nc && c < nc + size[1];
    }
    const fontSize = Math.min(30, cell*.42);
    return <g opacity={p}>
      {(e.colLabels ?? []).map((label, c) => <text key={`c${c}`} x={x + c*cell + cell/2} y={y - 22} textAnchor="middle" fontSize={22} fontWeight={700} fill={COLORS.muted}>{label}</text>)}
      {(e.rowLabels ?? []).map((label, r) => <text key={`r${r}`} x={x - 14} y={y + r*cell + cell/2} textAnchor="end" dominantBaseline="central" fontSize={22} fontWeight={700} fill={COLORS.muted}>{label}</text>)}
      {rows.map((row, r) => row.map((v, c) => {
        const q = e.reveal ? reveal(t, e.reveal.t + (r*cols + c)*e.reveal.step, .25) : 1, mark = marks.get(`${r},${c}`), under = inWindow(r, c);
        return <g key={`${r}-${c}`}>
          <rect x={x + c*cell + 2} y={y + r*cell + 2} width={cell - 4} height={cell - 4} rx={Math.min(10, cell*.15)}
            fill={e.heat ? ink : PANEL} fillOpacity={e.heat ? (.08 + .8*level(v))*q : q} stroke={mark ?? (under ? COLORS.yellow : COLORS.line)} strokeWidth={mark || under ? 4 : 2}/>
          {q > 0 && cell >= 40 && <text x={x + c*cell + cell/2} y={y + r*cell + cell/2} textAnchor="middle" dominantBaseline="central" fontSize={fontSize} fontWeight={700}
            fill={e.heat ? (level(v) > .55 ? BG : '#ffffff') : mark ?? '#ffffff'} opacity={q}>{shown(v)}</text>}
        </g>;
      }))}
      {wq > 0 && <rect x={x + wc*cell - 3} y={y + wr*cell - 3} width={size[1]*cell + 6} height={size[0]*cell + 6} rx={12} fill={`${COLORS.yellow}22`}
        stroke={COLORS.yellow} strokeWidth={6} opacity={wq} style={{filter: `drop-shadow(0 0 14px ${COLORS.yellow})`}}/>}
    </g>;
  }
  if (e.type === 'tree') {
    // Grows level by level; a trace then lights up one decision path from the root.
    const nodes = treeLayout(e), gap = e.stagger ?? .5, ink = color(e.color, 'cyan');
    const appear = nodes.map((n, i) => reveal(t, e.t + n.depth*gap + nodes.filter((m, j) => j < i && m.depth === n.depth).length*.1, .4));
    const traced = (n: PlacedNode) => {
      if (!e.trace) return 0;
      const path = e.trace.path;
      if (n.path.length > path.length || n.path.some((step, i) => step !== path[i])) return 0;
      return reveal(t, e.trace.t + n.path.length*.45, .35);
    };
    return <g>
      {nodes.map((n, i) => {
        if (n.parent < 0 || appear[i] <= 0) return null;
        const p = nodes[n.parent], q = appear[i], lit = traced(n);
        const x1 = p.x, y1 = p.y + 32, x2 = p.x + (n.x - p.x)*q, y2 = y1 + (n.y - 32 - y1)*q;
        return <g key={`e${i}`}>
          <path d={`M${x1} ${y1}L${x2} ${y2}`} stroke={lit ? COLORS.yellow : COLORS.line} strokeWidth={lit ? 7 : 4} strokeLinecap="round"/>
          {n.node.edge && <text x={(p.x + n.x)/2 + (n.x < p.x ? -14 : 14)} y={(y1 + n.y - 32)/2} textAnchor={n.x < p.x ? 'end' : 'start'} dominantBaseline="central"
            fontSize={24} fontWeight={700} fill={lit ? COLORS.yellow : COLORS.muted} opacity={q}>{n.node.edge}</text>}
        </g>;
      })}
      {nodes.map((n, i) => {
        const q = appear[i];
        if (q <= 0) return null;
        const leaf = !n.node.children?.length, lit = traced(n), c = n.node.color ? color(n.node.color) : leaf ? COLORS.green : ink;
        const fit = Math.max(16, Math.min(28, (n.w - 30)/Math.max(1, textWidth(n.node.text, 1))));
        return <g key={`n${i}`} opacity={q} transform={`translate(${n.x} ${n.y}) scale(${.8 + .2*q + .08*Math.sin(lit*Math.PI)})`}>
          <rect x={-n.w/2} y={-32} width={n.w} height={64} rx={leaf ? 32 : 14} fill={leaf ? `${c}33` : PANEL} stroke={lit ? COLORS.yellow : c} strokeWidth={lit ? 6 : 4}/>
          <text textAnchor="middle" dominantBaseline="central" fontSize={fit} fontWeight={700} fill={lit ? COLORS.yellow : '#ffffff'}>{n.node.text}</text>
        </g>;
      })}
    </g>;
  }
  if (e.type === 'clusters' && plot) {
    // K-means: grey points; centroids appear; each step colours points by their nearest centroid, then the centroids move to their cluster's mean.
    const data = e.data ?? [], steps = e.steps ?? [], stepDur = e.dur ?? 1.6, r = e.r ?? 13;
    const palette = (e.classes?.length ? e.classes : ['cyan', 'pink', 'yellow', 'green', 'purple', 'orange']).map(c => color(c));
    const start = e.t + .4 + data.length*Math.min(.05, 1/Math.max(1, data.length)) + .3;
    const stepAt = (i: number) => start + .6 + i*stepDur;
    const done = steps.filter((_, i) => t >= stepAt(i)).length;  // steps whose assignment has happened
    const labels = done ? steps[done - 1].labels : null;
    // Centroids sit at the current step's position, gliding to the next step's once its points are coloured.
    const centroid = (j: number): [number, number] => {
      const i = Math.max(0, done - 1), from = steps[i]?.centroids[j], to = steps[i + 1]?.centroids[j];
      if (!from) return [0, 0];
      const m = done && to ? reveal(t, stepAt(i) + .5, stepDur*.5) : 0;
      return [from[0] + ((to ?? from)[0] - from[0])*m, from[1] + ((to ?? from)[1] - from[1])*m];
    };
    const centroids = (steps[0]?.centroids ?? []).map((_, j) => centroid(j));
    const shown = reveal(t, start, .4);
    return <g clipPath={clip}>
      {data.map((d, i) => {
        const q = reveal(t, e.t + i*Math.min(.05, 1/Math.max(1, data.length)), .35), [px, py] = map(d[0], d[1]);
        const label = labels?.[i], fresh = label !== undefined ? 1 - reveal(t, stepAt(done - 1), .4) : 0;
        return q > 0 ? <circle key={i} cx={px} cy={py} r={r*(.4 + .6*q)*(1 + .35*fresh)} fill={label === undefined ? COLORS.muted : palette[label % palette.length]}
          opacity={q*(label === undefined ? .7 : 1)} stroke={BG} strokeWidth={3}/> : null;
      })}
      {shown > 0 && centroids.map((c, j) => {
        // The path each centroid has travelled, so the convergence stays visible.
        const trail = steps.slice(0, Math.max(1, done)).map(s => map(s.centroids[j][0], s.centroids[j][1]));
        const [cx, cy] = map(c[0], c[1]), ink = palette[j % palette.length];
        return <g key={`c${j}`} opacity={shown}>
          {trail.length > 0 && <path d={[...trail, [cx, cy]].map((q, i) => `${i ? 'L' : 'M'}${q[0]} ${q[1]}`).join('')} fill="none" stroke={ink} strokeWidth={3} strokeDasharray="8 8" opacity={.6}/>}
          <circle cx={cx} cy={cy} r={24*(.6 + .4*shown)} fill={BG} stroke={ink} strokeWidth={6}/>
          <path d={`M${cx - 11} ${cy}H${cx + 11}M${cx} ${cy - 11}V${cy + 11}`} stroke={ink} strokeWidth={5} strokeLinecap="round"/>
        </g>;
      })}
    </g>;
  }
  if (e.type === 'folds') {
    // Cross-validation: every round trains on k-1 folds and tests on a different one.
    const k = e.k ?? 5, w = e.w ?? 1400, rh = (e.h ?? k*74)/k, gap = e.stagger ?? .35, label = 170, score = e.scores ? 150 : 0;
    const seg = (w - label - score)/k, test = color(e.color, 'pink'), scores = e.scores ?? [];
    const pct = scores.some(s => s > 1), shownScore = (s: number) => pct ? `${s.toFixed(0)}%` : s.toFixed(2);
    const mean = scores.length ? scores.reduce((a, b) => a + b, 0)/scores.length : 0, meanIn = reveal(t, e.t + k*gap + .3, .5);
    return <g>
      {Array.from({length: k}, (_, i) => {
        const q = reveal(t, e.t + i*gap, .4), ry = y + i*rh;
        return q > 0 ? <g key={i} opacity={q} transform={`translate(${(1 - q)*-30} 0)`}>
          <text x={x} y={ry + rh/2} dominantBaseline="central" fontSize={26} fontWeight={700} fill={COLORS.muted}>Round {i + 1}</text>
          {Array.from({length: k}, (_, j) => <g key={j}>
            <rect x={x + label + j*seg + 3} y={ry + 6} width={seg - 6} height={rh - 12} rx={10}
              fill={j === i ? `${test}cc` : `${COLORS.cyan}2e`} stroke={j === i ? test : `${COLORS.cyan}88`} strokeWidth={j === i ? 4 : 2}/>
            {(j === i || i === 0) && <text x={x + label + j*seg + seg/2} y={ry + rh/2} textAnchor="middle" dominantBaseline="central"
              fontSize={Math.min(24, rh*.36)} fontWeight={800} fill={j === i ? BG : COLORS.cyan}>{j === i ? 'TEST' : 'train'}</text>}
          </g>)}
          {scores[i] !== undefined && <text x={x + w - score + 30} y={ry + rh/2} dominantBaseline="central" fontSize={32} fontWeight={800} fill="#ffffff">{shownScore(scores[i])}</text>}
        </g> : null;
      })}
      {scores.length > 0 && meanIn > 0 && <text x={x + w - score + 30} y={y + k*rh + 40} dominantBaseline="central" fontSize={34} fontWeight={800}
        fill={COLORS.yellow} opacity={meanIn}>{`Mean ${shownScore(mean)}`}</text>}
    </g>;
  }
  if (e.type === 'counter') {
    const [size, weight] = SIZES[String(e.size ?? 'h2')] ?? SIZES.h2, from = e.begin ?? 0;
    const value = from + ((e.value ?? 0) - from)*reveal(t, e.t, e.dur ?? 1.5);
    return <text x={x} y={y + rise} textAnchor="middle" dominantBaseline="central" fontSize={size} fontWeight={weight} fill={color(e.color, 'yellow')} opacity={p}>
      {`${e.prefix ?? ''}${value.toFixed(e.decimals ?? 0)}${e.suffix ?? ''}`}
    </text>;
  }
  return null;
}

/** Characters of a typing element shown at time t (about 30 per second); everything otherwise. */
const typed = (e: CanvasElement, t: number) => e.typing ? Math.floor((e.text ?? '').length*Math.max(0, Math.min(1, (t - e.t)/Math.max(.6, (e.text ?? '').length*.033)))) : Infinity;

/** Elements usable for drawing: an icon that does not exist is dropped, so its box keeps no gap. */
export const drawable = (elements: CanvasElement[]) => elements.map(e => e.icon && !iconName(e.icon) ? {...e, icon: undefined} : e);

/** A canvas's elements as they stand at time `t` (seconds into the scene), in 1920x1080 SVG units. */
export function CanvasArt({elements: given, t, previous, intro}: {elements: CanvasElement[]; t: number; previous?: CanvasElement[]; intro?: {voice:Bookend;t:number}}) {
  // An element shown at the end of the previous scene with the same id and type continues: it is on
  // screen from the first frame and glides to its new place, so the two scenes read as one story.
  const before = new Map((previous ?? []).filter(e => e.id && e.tOut === undefined).map(e => [`${e.id}:${e.type}`, e]));
  const carried = (e: CanvasElement) => e.id ? before.get(`${e.id}:${e.type}`) : undefined;
  // A compare frame is the backdrop for what is drawn inside its panels, so it always goes first.
  const elements = drawable(given).map(e => placed(e, t, carried(e))).sort((a, b) => Number(b.type === 'compare') - Number(a.type === 'compare'));
  const byId = new Map(elements.filter(e => e.id).map(e => [e.id!, e]));
  return <>
    <defs>{elements.filter(e => e.type === 'plot' && e.id).map(e => {
      const w = e.w ?? 800, h = e.h ?? 500;
      return <clipPath key={e.id} id={`plot-${e.id}`}><rect x={(e.x ?? 960) - w/2 - 20} y={(e.y ?? 540) - h/2 - 20} width={w + 40} height={h + 40}/></clipPath>;
    })}</defs>
    {elements.map((e, i) => {
      const p = carried(e) ? 1 : reveal(t, e.t, e.type === 'stamp' ? .4 : e.type === 'arrow' || e.type === 'line' ? .6 : .5);
      const out = (e.tOut === undefined ? 1 : 1 - reveal(t, e.tOut, .4))*(e.tDim === undefined ? 1 : 1 - .65*reveal(t, e.tDim, .5));
      if (p <= 0 || out <= 0) return null;
      const mentions = intro ? openingMentions(intro.voice,e.text || e.label || e.name || '') : [e.tPulse, ...(e.tSpoken ?? [])].filter(m => m !== undefined) as number[];
      const glow = Math.max(0, ...mentions.map(m => 1 - Math.abs((intro?.t ?? t) - m - .4)/.6));
      // A glow plus a small pop around the element's own centre: readable on a phone, not just on a monitor.
      return <g key={i} opacity={out} style={glow ? {filter: `drop-shadow(0 0 ${26*glow}px ${color(e.color)})`, transform: `scale(${1 + .06*glow})`,
        transformBox: 'fill-box', transformOrigin: 'center'} : undefined}>
        <Element e={e} p={p} t={t} byId={byId}/>
      </g>;
    })}
  </>;
}

/** The stage's dot grid, as one CSS pattern rather than hundreds of SVG circles (which slowed rendering). */
export const GRID_BACKGROUND = `radial-gradient(circle, #1e2846 1.6px, transparent 2px) 10px 10px / 3.125% 5.556%, ${BG}`;

/**
 * The same dark stage and dot grid drawn inside an SVG (1920x1080 units by default). Scaled or rotated stages use
 * this instead of the CSS background, which Chrome rasterises in tiles that come out in slightly
 * different shades once the stage is transformed.
 */
export function StageBackground({id, dot = 1.6, tile = 60, width = 1920, height = 1080}: {id: string; dot?: number; tile?: number; width?: number; height?: number}) {
  return <>
    <defs><pattern id={id} width={tile} height={tile} patternUnits="userSpaceOnUse"><circle cx={tile*.67} cy={tile*.67} r={dot} fill="#1e2846"/></pattern></defs>
    <rect width={width} height={height} fill={BG}/>
    <rect width={width} height={height} fill={`url(#${id})`}/>
  </>;
}

/**
 * What the series' colours mean ("yellow: the model"), in the top band between the title tag and the
 * scene counter: each colour is introduced as the episode first uses it, then the key fades away.
 */
function ColorKey({entries, t}: {entries?: ColorKeyEntry[]; t: number}) {
  if (!entries?.length || t < entries[0].t) return null;
  const fade = Math.min(1, (entries[0].until - t)/.5);
  if (fade <= 0) return null;
  // Every entry has its place from the start, read left to right, so nothing shifts as colours arrive.
  const widths = entries.map(e => 48 + textWidth(e.label, 21));
  let x = 1840 - widths.reduce((a, b) => a + b, 0) - 18*(entries.length - 1);
  return <g opacity={fade}>{entries.map((e, i) => {
    const left = x;
    x += widths[i] + 18;
    return t < e.t ? null : <g key={e.color} opacity={reveal(t, e.t, .4)}>
      <rect x={left} y={45} width={widths[i]} height={38} rx={19} fill={PANEL} stroke={color(e.color)} strokeWidth={2}/>
      <circle cx={left + 19} cy={64} r={8} fill={color(e.color)}/>
      <text x={left + 34} y={65} dominantBaseline="central" fontSize={21} fontWeight={700} fill={COLORS.white}>{e.label}</text>
    </g>;
  })}</g>;
}

/** A scene drawn from its hand-designed canvas: dark stage, dot grid, timed elements, word captions. */
export function CanvasScene({scene, data, index, total, first, previous}: {scene: Scene; data: VideoData; index: number; total: number; first: boolean; previous?: Scene}) {
  const frame = useCurrentFrame(), {fps} = useVideoConfig(), t = frame/fps;
  const camera = canvasCamera(scene.canvas!.camera, t);
  const enter = first ? 1 : Math.min(1, t/.3), exit = exitProgress(t, sceneSeconds(scene, fps));
  return <AbsoluteFill style={{background: GRID_BACKGROUND, fontFamily: FONT, opacity: enter}}>
    <svg viewBox="0 0 1920 1080" style={{position: 'absolute', inset: 0, width: '100%', height: '100%'}}>
      <text x={80} y={64} dominantBaseline="central" fontSize={26} fontWeight={800} letterSpacing={1} fill={COLORS.cyan}>{(data.title ?? '').toUpperCase().slice(0, 60)}</text>
      <ColorKey entries={scene.canvas!.key} t={t}/>
      <g opacity={1 - exit} transform={`translate(960 540) scale(${camera.zoom}) translate(${-camera.x} ${-camera.y})`}>
        <CanvasArt elements={scene.canvas!.elements} t={t} previous={previous?.canvas?.elements}/>
      </g>
    </svg>
    <div style={{opacity: 1 - exit}}>
      <Caption scene={scene} t={t} highlight={COLORS.yellow}
        style={{position: 'absolute', bottom: 35, left: 140, right: 140, textAlign: 'center', fontSize: 40, lineHeight: 1.35, fontWeight: 600, color: '#ffffff'}}
        boxStyle={{background: '#05081280', backgroundColor: '#050812', padding: '14px 30px', borderRadius: 20}}/>
    </div>
  </AbsoluteFill>;
}
