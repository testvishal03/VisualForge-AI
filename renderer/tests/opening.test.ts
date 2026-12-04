import assert from 'node:assert/strict';
import {test} from 'node:test';
import {openingMentions, openingStage} from '../src/opening.ts';
import {buildTimeline, validateVideoData} from '../src/timeline.ts';
import type {Bookend, VideoData} from '../src/types.ts';

const voice:Bookend={text:'Why tokens? Welcome. See tokens.',audio:'audio/abc/scene-1.wav',duration:12,
  beats:[{text:'Why tokens? Welcome. See tokens.',start:0,end:12,words:[
    {text:'Why',start:0,end:1},{text:'tokens?',start:1,end:2},{text:'Welcome.',start:4,end:5},
    {text:'See',start:8,end:9},{text:'tokens.',start:9,end:10}]}],
  hook:{line:'Why tokens?',scene:1},opening:{channel:'VisualForge AI',welcomeAt:4.3,promiseAt:8.3,outcomes:['how tokens work']}};
const data:VideoData={title:'Tokens',style:{theme:'ocean',brand:'VF',showIntro:true,intro:voice},
  scenes:[{id:1,headline:'Tokens',body:'Text splits.',narration:'Text splits into tokens.',audio:'audio/abc/scene-2.wav',duration:3}]};

test('hook, channel and promise follow measured narration cues',()=>{
  assert.equal(openingStage(voice,2),'hook');
  assert.equal(openingStage(voice,4.3),'channel');
  assert.equal(openingStage(voice,8.3),'promise');
  assert.deepEqual(openingMentions(voice,'tokens'),[1.3,9.3]);
  assert.deepEqual(openingMentions(voice,'database'),[]);
});

test('opening metadata preserves the audio timeline and rejects invalid cues',()=>{
  validateVideoData(data);
  const legacy=structuredClone(data);delete legacy.style!.intro!.opening;
  assert.equal(buildTimeline(data,30).durationInFrames,buildTimeline(legacy,30).durationInFrames);
  for(const change of [{welcomeAt:-1},{promiseAt:3},{promiseAt:20},{channel:''},{outcomes:['']},{outcomes:['a','b','c','d']}]){
    const broken=structuredClone(data);Object.assign(broken.style!.intro!.opening!,change);
    assert.throws(()=>validateVideoData(broken),/Invalid intro narration/);
  }
});
