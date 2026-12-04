export type WorkedSpec = {input:string;label:string;steps:{action:'tokens'|'ids'|'process'|'generate';sentence:number}[]};
export type WorkedData = {input:string;tokens:{id:number;piece:string|number[]}[];continuation:string;prefixes:string[];generated_ids:number[];model:{model:string};mode:'raw_completion'};
export type Visual = {
  demo?: import('./code-example').DemoSpec | {kind:'off'};
  worked?: WorkedSpec;
  workedData?: WorkedData;
  kind:
    | "title"
    | "explanation"
    | "process"
    | "comparison"
    | "example"
    | "takeaway"
    | "relationship"
    | "cycle"
    | "timeline"
    | "components"
    | "water_cycle"
    | "chart"
    | "neural_net"
    | "code"
    | "stat_card"
    | "quote"
    | "analogy";
  items: string[];
  directed?: boolean;
  planned?: boolean;
  layout?:
    | "auto"
    | "pipeline"
    | "branching"
    | "layers"
    | "contrast"
    | "timeline"
    | "detail";
  motion?: "flow" | "assemble" | "focus" | "reveal";
  icon?: string;
  icons?: string[];
  variant?: number;
  values?: number[];
  statValues?: number[];
  codeLines?: string[];
  cues?: number[];
  revealAt?: number[];
  transition?: "fade" | "slide" | "wipe" | "zoom";
  shotOverrides?: Record<string,"wide"|"follow"|"detail">;
};

export type Scene = {
  choreography?: import('./choreography').Choreography;
  explainer?: import('./explainer').Explainer;
  /** A hand-designed scene visual from the script, drawn instead of the automatic visuals. */
  canvas?: import('./canvas').Canvas;
  /** A term an earlier episode of the series taught, recalled as this scene first uses it. */
  reminder?: Reminder;
  /** The silence after a question the next sentence answers, shown as "Pause and think". */
  think?: {t: number; until: number};
  actions?: import('./visual-actions').VisualActions;
  shots?: {sentence:number;text:string;mode:'wide'|'follow'|'detail';focus:number|null;label:string|null;start:number;end:number}[];
  visualPlan?: {kind:string;title:string;view:'overview'|'detail';carry:string|null;
    objects:string[];steps:{sentence:number;action:string;text:string}[];at:number[];transition:string};
  demonstration?: import('./code-example').CodeExample;
  teaching?: import('./teaching-plan').TeachingPlan;
  id: number;
  /** Actual WAV duration in seconds, before scene end padding. */
  duration: number;
  headline: string;
  body: string;
  narration: string;
  /** Relative to renderer/public. */
  audio: string;
  visual?: Visual;
  beats?: Beat[];
};

/** Scene-relative seconds for one spoken whitespace word. */
export type WordTiming = { text: string; start: number; end: number };

export type Beat = {
  text: string;
  start: number;
  end: number;
  /** "model" comes from Kokoro phoneme durations; "estimated" is letter-weighted. */
  wordTiming?: 'model' | 'estimated';
  words?: WordTiming[];
};

/** A recorded bookend line: its text, WAV (relative to public/), length and measured sentence beats. */
export type Bookend = {text: string; audio: string; duration: number; beats: Beat[]; title?: string;
  /** Cold open before the welcome: the hook line and the scene (1-based) shown behind it. */
  hook?: {line: string; scene: number};
  /** Measured local intro cues; the topic illustration stays visible throughout. */
  opening?: {channel: string; welcomeAt: number; promiseAt: number; outcomes: string[]};
  /** Outro quick check: shown from the start, question spoken at `ask`, answer at `reveal`, gone at `end`. */
  quiz?: {question: string; options: string[]; answer: number; ask: number; reveal: number; end: number}};

export type VideoData = {
  title: string;
  previewTotal?: number;
  style?: {
    theme: "ocean" | "forest" | "sunset";
    brand: string;
    showIntro?: boolean;
    showOutro?: boolean;
    /** Topic rail and "Up next" bridge between scenes; on unless false. */
    topicMap?: boolean;
    /** A quiet generated music bed under the narration, mixed when the audio track is assembled. */
    music?: boolean;
    /** Narration voice; part of the style so a voice change invalidates renders. */
    voice?: string;
    /** Next lesson in a series playlist, shown on the outro. */
    nextTopic?: string;
    /** Quiet pops, whooshes and stamps timed to reveals: one WAV for the whole video (relative to public/). */
    effects?: string;
    /** Spoken channel welcome (intro) and sign-off (outro), with measured words. */
    intro?: Bookend;
    outro?: Bookend;
    /** A 20-second end screen after the outro, with zones for YouTube end-screen elements. */
    endScreen?: boolean;
    /** Channel logo as a PNG, JPEG or SVG data URI; without it the brand monogram is drawn. */
    logo?: string;
    /** Lesson topics for the intro and outro when they differ from this video's scenes (chapters). */
    agenda?: string[];
    /** The episode's parts (scene numbers, inclusive), used for the YouTube chapters (not drawn on the video). */
    sections?: Section[];
  };
  scenes: Scene[];
  /** A designed cover: 2-4 big words (one highlighted) beside the episode's most striking scene. */
  thumbnail?: {text: string; highlight?: string; scene: number; badge?: string};
};

export type VideoProps = { videoData: VideoData };

export type Reminder = {term: string; meaning: string; source: string; t: number; until: number};

export type Section = {title: string; from: number; to: number};
