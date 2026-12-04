import type {Bookend, Scene} from './types.ts';
import {mentionTimes} from './emphasis.ts';
import {BOOKEND_LEAD_FRAMES} from './timeline.ts';

/** Labels follow measured words; missing mentions never receive invented cues. */
export function openingMentions(voice:Bookend, label:string) {
  return mentionTimes({beats:voice.beats} as Scene,label).map(at=>at+BOOKEND_LEAD_FRAMES/30);
}

export function openingStage(voice:Bookend,t:number):'hook'|'channel'|'promise' {
  if(!voice.opening || t<voice.opening.welcomeAt)return 'hook';
  return t<voice.opening.promiseAt?'channel':'promise';
}
