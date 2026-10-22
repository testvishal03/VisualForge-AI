import type {Scene} from './types.ts';

/**
 * A hand-designed scene visual: elements on a 1920x1080 frame, each revealed at a measured
 * time `t` (seconds into the scene), optionally hidden again at `tOut` and pulsed at `tPulse`.
 */
export type CanvasPoint = string | [number, number];
export type CanvasElement = {
  type: 'box'|'arrow'|'bubble'|'pill'|'check'|'cross'|'stamp'|'text'|'headline'|'bracket'|'ring'|'bar'|'icon'|'mover'|'line'
    |'plot'|'points'|'curve'|'dot'|'segments'|'region'|'table'|'network'|'counter'|'tree'|'clusters'|'folds'|'grid'|'neuron'|'descent'|'rnn'|'attention'|'denoise'|'compare';
  id?: string; t: number; tOut?: number; tPulse?: number;
  /** Moments the narration names this element: it glows so viewers know what is being talked about. */
  tSpoken?: number[];
  x?: number; y?: number; w?: number; h?: number; r?: number; x1?: number; x2?: number;
  text?: string; sub?: string; label?: string; name?: string; icon?: string;
  color?: string; fill?: 'panel'|'tint'|'solid'|'none'; size?: string|number; align?: 'left'|'center'|'right'; side?: 'left'|'right';
  mono?: boolean; dashed?: boolean; curve?: number; dur?: number;
  from?: CanvasPoint; to?: CanvasPoint; points?: [number, number][];
  // Machine-learning visuals: plotted elements use their plot's data coordinates.
  plot?: string; xRange?: [number, number]; yRange?: [number, number]; xLabel?: string; yLabel?: string; grid?: boolean;
  data?: number[][]; start?: number[][]; path?: number[][]; segments?: number[][]; polygon?: number[][]; classes?: string[]; stagger?: number;
  rows?: string[][]; colWidth?: number; rowHeight?: number; header?: boolean; highlight?: [number, number, string][];
  layers?: number[]; labels?: string[]; value?: number; begin?: number; prefix?: string; suffix?: string; decimals?: number;
  /** Decision tree, K-means run (computed by the backend) and cross-validation folds. */
  root?: TreeNode; trace?: {t: number; path: number[]};
  steps?: {centroids: [number, number][]; labels: number[]}[]; k?: number; scores?: number[];
  /** Grid (matrix / heatmap) with a sliding window and cell-by-cell fill; signal flow through a network. */
  cell?: number; heat?: boolean; rowLabels?: string[]; colLabels?: string[];
  window?: {t: number; step: number; size: [number, number]; path: [number, number][]}; reveal?: {t: number; step: number};
  flow?: {t: number; repeat: number; direction?: 'forward'|'backward'}; weights?: boolean|number[];
  /** Neuron, gradient descent, unrolled RNN, attention arcs and denoising (results computed by the backend). */
  inputs?: number[]; bias?: number; activation?: string; products?: number[]; sum?: number; output?: number;
  center?: [number, number]; origin?: [number, number]; scale?: [number, number]; rate?: number; moves?: number;
  /** Compare: two labelled panels, and a verdict marking one wrong and one right. */
  left?: {title: string; sub?: string; color?: string}; right?: {title: string; sub?: string; color?: string};
  verdict?: {t: number; winner: 'left'|'right'; left?: string; right?: string};
  tokens?: string[]; unit?: string; outputs?: string[]; focus?: number; image?: number[][]; stages?: number; step?: number;
  /** Later movement, a fade into the background, and typed-out text. */
  move?: {t: number; x: number; y: number; dur: number}; tDim?: number; typing?: boolean;
};
/** A grid's cells: the backend sends them as "rows" (shared with tables, which hold text). */
export const gridRows = (e: CanvasElement) => (e.rows ?? []) as unknown as (number|string)[][];

export type TreeNode ={text: string; edge?: string; color?: string; children?: TreeNode[]};
/** A laid-out tree node: its centre, level, parent (index into the list) and child-index path from the root. */
export type PlacedNode = {node: TreeNode; x: number; y: number; depth: number; parent: number; path: number[]; w: number};

/** Tree layout in a w x h area whose top centre is (x, y): leaves share the width, parents sit over their children. */
export function treeLayout(e: CanvasElement): PlacedNode[] {
  const root = e.root!, w = e.w ?? 1200, h = e.h ?? 560, x = e.x ?? 960, y = e.y ?? 140;
  const leaves = (n: TreeNode): number => n.children?.length ? n.children.reduce((s, c) => s + leaves(c), 0) : 1;
  const depth = (n: TreeNode): number => 1 + Math.max(0, ...(n.children ?? []).map(depth));
  const levels = depth(root), slot = w/leaves(root), out: PlacedNode[] = [];
  const place = (n: TreeNode, left: number, level: number, parent: number, path: number[]) => {
    const index = out.length, cx = left + leaves(n)*slot/2;
    out.push({node: n, x: cx, y: y + 32 + (levels === 1 ? 0 : level*(h - 64)/(levels - 1)), depth: level, parent, path,
      w: Math.min(Math.max(140, slot - 24), textWidth(n.text, 28) + 56)});
    let at = left;
    (n.children ?? []).forEach((c, i) => {place(c, at, level + 1, index, [...path, i]); at += leaves(c)*slot;});
  };
  place(root, x - w/2, 0, -1, []);
  return out;
}

/** Camera moves: from time t, glide over dur seconds to centre (x, y) at the given zoom (1 = whole stage). */
export type CameraMove = {t: number; x: number; y: number; zoom: number; dur: number};
/** One line of the series colour key: shown from `t` until `until` (seconds into the scene). */
export type ColorKeyEntry = {color: string; label: string; t: number; until: number};
export type Canvas = {elements: CanvasElement[]; camera?: CameraMove[]; key?: ColorKeyEntry[]};

export const COLORS: Record<string, string> = {
  yellow: '#ffd23f', cyan: '#3ddcff', pink: '#ff5c8a', green: '#5be49b', red: '#ff5c5c',
  muted: '#a9b4d0', white: '#ffffff', line: '#2a3558', purple: '#a78bfa', orange: '#ff9f43',
};
export const BG = '#0b1020', PANEL = '#151d36';
export const SIZES: Record<string, [number, number]> = {title: [140, 900], h2: [64, 750], body: [34, 600], small: [28, 600]};
const TYPES = ['box','arrow','bubble','pill','check','cross','stamp','text','headline','bracket','ring','bar','icon','mover','line',
  'plot','points','curve','dot','segments','region','table','network','counter','tree','clusters','folds','grid','neuron','descent','rnn','attention','denoise','compare'];

export function validateCanvas(scene: Scene) {
  const c = scene.canvas;
  if (!c) return;
  const fail = (why: string) => {throw new Error(`Invalid scene canvas: ${why}`);};
  if (!Array.isArray(c.elements) || c.elements.length < 1 || c.elements.length > 40) fail('1-40 elements');
  const ids = new Set(c.elements.map(e => e.id).filter(Boolean));
  const finite = (v: unknown, lo: number, hi: number) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
  for (const e of c.elements) {
    if (!TYPES.includes(e.type) || !finite(e.t, 0, scene.duration + 2)) fail(`${e.type} timing`);
    // Plotted elements use data coordinates; everything else must sit on the 1920x1080 frame.
    for (const k of ['x', 'x1', 'x2', 'w'] as const) if (e[k] !== undefined && !(e.plot && k === 'x') && !finite(e[k], 0, 1920)) fail(`${k} off frame`);
    for (const k of ['y', 'h', 'r'] as const) if (e[k] !== undefined && !(e.plot && k === 'y') && !finite(e[k], 0, 1080)) fail(`${k} off frame`);
    if (e.plot !== undefined && c.elements.find(p => p.id === e.plot)?.type !== 'plot') fail('plot reference');
    if (e.color !== undefined && !COLORS[e.color]) fail('colour');
    for (const p of [e.from, e.to]) if (p !== undefined && !(typeof p === 'string' ? ids.has(p) : Array.isArray(p) && finite(p[0], 0, 1920) && finite(p[1], 0, 1080))) fail('arrow end');
  }
}

/** Approximate rendered width of bold UI text. */
export const textWidth = (text: string, size: number) => text.length * size * .56;

/** Greedy word wrap to a pixel width. */
export function wrap(text: string, size: number, width: number) {
  const lines: string[] = [];
  let line = '';
  for (const word of text.split(/\s+/)) {
    const next = line ? `${line} ${word}` : word;
    if (line && textWidth(next, size) > width) {lines.push(line); line = word;} else line = next;
  }
  if (line) lines.push(line);
  return lines;
}

export const BOX_TITLE = 40, BOX_SUB = 28, BUBBLE = 34, PILL = 34;

/** Default box size: wide enough for its title, taller with a subtitle or icon. */
export function boxSize(e: CanvasElement) {
  const w = e.w ?? Math.min(760, Math.max(240, textWidth(e.text ?? '', BOX_TITLE) + 90));
  const lines = wrap(e.text ?? '', BOX_TITLE, w - 50).length, subs = e.sub ? wrap(e.sub, BOX_SUB, w - 50).length : 0;
  // A given height is a minimum: the box always grows to fit its text and icon.
  const needed = lines * BOX_TITLE * 1.2 + (subs ? subs * BOX_SUB * 1.3 + 10 : 0) + (e.icon ? 70 : 0) + 56;
  const h = Math.max(e.h ?? 120, needed);
  return {w, h};
}

export function bubbleSize(e: CanvasElement) {
  const w = e.w ?? 900, size = e.mono ? 32 : BUBBLE;
  return {w, h: wrap(e.text ?? '', size, w - 70).length * size * 1.35 + 60};
}

/** Bounds of an element, for arrows that connect to it by id. */
export function bounds(e: CanvasElement): {x0: number; y0: number; x1: number; y1: number} {
  const x = e.x ?? 960, y = e.y ?? 540;
  if (e.type === 'box') {const {w, h} = boxSize(e); return {x0: x - w/2, y0: y - h/2, x1: x + w/2, y1: y + h/2};}
  if (e.type === 'bubble') {const {w, h} = bubbleSize(e); return {x0: x, y0: y, x1: x + w, y1: y + h};}
  if (e.type === 'pill' || e.type === 'stamp') {const s = e.type === 'pill' ? PILL : 64, w = textWidth(e.text ?? '', s) + (e.type === 'pill' ? 60 : 70), h = e.type === 'pill' ? s + 34 : 110; return {x0: x - w/2, y0: y - h/2, x1: x + w/2, y1: y + h/2};}
  const r = e.type === 'ring' ? e.r ?? 100 : e.type === 'icon' ? Number(e.size ?? 96)/2 : e.type === 'check' || e.type === 'cross' ? e.r ?? 36 : 20;
  if (e.type === 'bar') return {x0: x, y0: y, x1: x + (e.w ?? 100), y1: y + (e.h ?? 30)};
  if (e.type === 'plot' || e.type === 'network') return {x0: x - (e.w ?? 800)/2, y0: y - (e.h ?? 500)/2, x1: x + (e.w ?? 800)/2, y1: y + (e.h ?? 500)/2};
  if (e.type === 'table') {const {w, h} = tableSize(e); return {x0: x, y0: y, x1: x + w, y1: y + h};}
  if (e.type === 'compare') return {x0: e.x ?? 80, y0: e.y ?? 150, x1: (e.x ?? 80) + (e.w ?? 1760), y1: (e.y ?? 150) + (e.h ?? 770)};
  if (e.type === 'neuron') return {x0: x - 520, y0: y - 230, x1: x + 520, y1: y + 230};
  if (e.type === 'rnn') return {x0: x, y0: y - 250, x1: x + (e.w ?? 1200), y1: y + 190};
  if (e.type === 'attention') return {x0: x, y0: y - 230, x1: x + (e.w ?? 1200), y1: y + 120};
  if (e.type === 'denoise') {const c = e.cell ?? 40, img = e.image ?? [[0]]; return {x0: x, y0: y, x1: x + img[0].length*c, y1: y + img.length*c + 50};}
  if (e.type === 'grid') {
    const rows = gridRows(e), cell = e.cell ?? 72;
    return {x0: x - (e.rowLabels ? 90 : 0), y0: y - (e.colLabels ? 44 : 0), x1: x + (rows[0]?.length ?? 1)*cell, y1: y + rows.length*cell};
  }
  if (e.type === 'tree') return {x0: x - (e.w ?? 1200)/2, y0: y, x1: x + (e.w ?? 1200)/2, y1: y + (e.h ?? 560)};
  if (e.type === 'folds') return {x0: x, y0: y, x1: x + (e.w ?? 1400), y1: y + (e.h ?? (e.k ?? 5)*74) + (e.scores ? 70 : 0)};
  return {x0: x - r, y0: y - r, x1: x + r, y1: y + r};
}

/** Where a line from `toward` to the centre of a box leaves its border, with a small gap. */
export function edgePoint(b: ReturnType<typeof bounds>, toward: [number, number], gap = 12): [number, number] {
  const cx = (b.x0 + b.x1)/2, cy = (b.y0 + b.y1)/2, dx = toward[0] - cx, dy = toward[1] - cy;
  if (!dx && !dy) return [cx, cy];
  const sx = dx ? ((dx > 0 ? b.x1 : b.x0) - cx)/dx : Infinity, sy = dy ? ((dy > 0 ? b.y1 : b.y0) - cy)/dy : Infinity;
  const s = Math.min(sx, sy), len = Math.hypot(dx, dy);
  return [cx + dx*s + dx/len*gap, cy + dy*s + dy/len*gap];
}

/** Resolve an arrow's two ends: ids connect border to border, coordinates are used as given. */
export function arrowEnds(e: CanvasElement, byId: Map<string, CanvasElement>): [[number, number], [number, number]] {
  const centre = (p: CanvasPoint): [number, number] => {
    if (typeof p !== 'string') return p;
    const b = bounds(byId.get(p)!);
    return [(b.x0 + b.x1)/2, (b.y0 + b.y1)/2];
  };
  const a = centre(e.from!), b = centre(e.to!);
  const start = typeof e.from === 'string' ? edgePoint(bounds(byId.get(e.from)!), b) : a;
  const end = typeof e.to === 'string' ? edgePoint(bounds(byId.get(e.to)!), a) : b;
  return [start, end];
}

const smooth = (x: number) => {const p = Math.max(0, Math.min(1, x)); return p < .5 ? 4*p**3 : 1 - (-2*p + 2)**3/2;};
const mix = (a: number | undefined, b: number | undefined, m: number) => a === undefined || b === undefined ? b : a + (b - a)*m;

/** Where an element moved from the previous scene to at the start of this one (same id and type). */
export const CARRY_SECONDS = .8;

/**
 * An element's geometry at time t: gliding in from the previous scene (when carried), then along its
 * own later move. Elements without x and y (arrows, plotted data) are returned unchanged.
 */
export function placed(e: CanvasElement, t: number, before?: CanvasElement): CanvasElement {
  let {x, y, w, h} = e;
  if (before) {
    const m = smooth(t/CARRY_SECONDS);
    x = mix(before.move?.x ?? before.x, x, m); y = mix(before.move?.y ?? before.y, y, m); w = mix(before.w, w, m); h = mix(before.h, h, m);
  }
  if (e.move && x !== undefined && y !== undefined) {
    const m = smooth((t - e.move.t)/e.move.dur);
    x = x + (e.move.x - x)*m; y = y + (e.move.y - y)*m;
  }
  return {...e, x, y, w, h};
}

/** The camera at time t: each move glides from wherever the previous one left it. */
export function canvasCamera(moves: CameraMove[] | undefined, t: number) {
  let state = {x: 960, y: 540, zoom: 1};
  for (const m of [...(moves ?? [])].sort((a, b) => a.t - b.t)) {
    if (t < m.t) break;
    const k = smooth((t - m.t)/m.dur);
    state = {x: state.x + (m.x - state.x)*k, y: state.y + (m.y - state.y)*k, zoom: state.zoom + (m.zoom - state.zoom)*k};
  }
  // Keep the view inside the stage.
  const halfW = 960/state.zoom, halfH = 540/state.zoom;
  return {zoom: state.zoom, x: Math.min(1920 - halfW, Math.max(halfW, state.x)), y: Math.min(1080 - halfH, Math.max(halfH, state.y))};
}

/** 0→1 cubic ease-out over `seconds` from `start`. */
export const reveal = (t: number, start: number, seconds = .5) => {
  const p = Math.max(0, Math.min(1, (t - start)/seconds));
  return 1 - (1 - p)**3;
};

/** Size of a table from its rows and cell size. */
export function tableSize(e: CanvasElement) {
  const columns = Math.max(...(e.rows ?? [[]]).map(r => r.length), 1);
  return {w: columns * (e.colWidth ?? 220), h: (e.rows?.length ?? 1) * (e.rowHeight ?? 72)};
}

/** Data → pixel mapping for a plot element (centre x, y; size w × h). */
export function plotMapper(plot: CanvasElement) {
  const w = plot.w ?? 800, h = plot.h ?? 500, x0 = (plot.x ?? 960) - w/2, y1 = (plot.y ?? 540) + h/2;
  const [ax, bx] = plot.xRange ?? [0, 10], [ay, by] = plot.yRange ?? [0, 10];
  return (dx: number, dy: number): [number, number] => [x0 + (dx - ax)/(bx - ax)*w, y1 - (dy - ay)/(by - ay)*h];
}

/** A point along a polyline at fraction `m` of its length. */
export function along(points: [number, number][], m: number): [number, number] {
  if (points.length < 2) return points[0];
  const lengths = points.slice(1).map((q, i) => Math.hypot(q[0] - points[i][0], q[1] - points[i][1]));
  let target = Math.max(0, Math.min(1, m)) * lengths.reduce((a, b) => a + b, 0);
  for (let i = 0; i < lengths.length; i++) {
    if (target <= lengths[i] || i === lengths.length - 1) {
      const f = lengths[i] ? Math.min(1, target/lengths[i]) : 0;
      return [points[i][0] + (points[i + 1][0] - points[i][0])*f, points[i][1] + (points[i + 1][1] - points[i][1])*f];
    }
    target -= lengths[i];
  }
  return points[points.length - 1];
}

/** Font size that keeps a line of text inside the frame (40 px margins), never larger than wanted. */
export function fitText(text: string, wanted: number, x: number, align?: string) {
  const room = align === 'left' ? 1880 - x : align === 'right' ? x - 40 : 2*Math.min(x - 40, 1880 - x);
  return Math.max(16, Math.min(wanted, room/Math.max(1, textWidth(text, 1))));
}

/**
 * The part of the 1920x1080 stage a scene actually uses (padded), so vertical Shorts can zoom in on
 * it instead of showing the whole stage small. Connectors and plotted data lie inside other elements.
 */
export function contentBox(elements: CanvasElement[], pad = 50) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const e of elements) {
    if (['arrow', 'mover', 'line', 'points', 'curve', 'segments', 'region'].includes(e.type) || e.plot) continue;
    let b = bounds(e);
    if (e.type === 'text' || e.type === 'headline' || e.type === 'counter') {
      const size = SIZES[e.type === 'headline' ? 'h2' : String(e.size ?? (e.type === 'counter' ? 'h2' : 'body'))]?.[0] ?? 34;
      const x = e.type === 'headline' ? 960 : e.x ?? 960, y = e.type === 'headline' ? e.y ?? 210 : e.y ?? 540;
      const w = Math.min(1840, textWidth(e.text ?? `${e.prefix ?? ''}${e.value ?? ''}${e.suffix ?? ''}`, size));
      const left = e.align === 'left' ? x : e.align === 'right' ? x - w : x - w/2;
      b = {x0: left, y0: y - size/2, x1: left + w, y1: y + size/2};
    }
    if (e.type === 'plot') b = {x0: b.x0 - 90, y0: b.y0 - 20, x1: b.x1 + 20, y1: b.y1 + 90};  // axis labels
    x0 = Math.min(x0, b.x0); y0 = Math.min(y0, b.y0); x1 = Math.max(x1, b.x1); y1 = Math.max(y1, b.y1);
  }
  if (!Number.isFinite(x0)) return {x: 0, y: 0, w: 1920, h: 1080};
  x0 = Math.max(0, x0 - pad); y0 = Math.max(0, y0 - pad); x1 = Math.min(1920, x1 + pad); y1 = Math.min(1080, y1 + pad);
  return {x: x0, y: y0, w: x1 - x0, h: y1 - y0};
}
