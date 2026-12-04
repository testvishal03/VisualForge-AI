const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('review/creator.js','utf8');
const start=source.indexOf("$('script-approve').onclick");
const end=source.indexOf("$('script-expand').onclick",start);

function studio(project){
  const nodes={},requests=[];
  const context=vm.createContext({
    $:id=>nodes[id]??=( {value:'',querySelector(){return null}} ),
    state:{project,dirty:false,reviewDirty:false},
    guarded:fn=>fn(),saveReviewedScript:async()=>{},poll:async()=>{},
    api:async(url,body)=>{
      requests.push({url,body});
      if(url.endsWith('/approve-opening'))return {...project,revision:project.revision+1,opening_review:{...project.opening_review,approved:true}};
      return project;
    }
  });
  vm.runInContext(source.slice(start,end),context);
  return {context,nodes,requests};
}

test('approved script starts opening preview before a full render',async()=>{
  const app=studio({id:'episode',revision:2,source:{profile:'final'},opening_review:{required:true,approved:false}});
  await app.nodes['script-approve'].onclick();
  assert.equal(app.requests[0].url,'/api/projects/episode/approve');
  assert.equal(app.requests.at(-1).body.action,'opening_preview');
  assert.equal(app.context.state.busy,true);
});

test('approval identifies the exact preview and starts the correct full export',async()=>{
  for(const long of [false,true])for(const profile of ['draft','final']){
    const app=studio({id:'episode',revision:2,long_video:long?{}:undefined,source:{profile},opening_review:{required:true,key:'current-preview',url:'/opening'}});
    await app.nodes['opening-approve'].onclick();
    assert.equal(app.requests[0].body.preview_key,'current-preview');
    assert.equal(app.requests[0].body.revision,2);
    assert.equal(app.requests[1].body.revision,3);
    assert.equal(app.requests[1].body.action,`${long?'long_':''}render${profile==='draft'?'_draft':''}`);
  }
});

test('unsaved changes cannot approve a stale preview',async()=>{
  const app=studio({id:'episode',opening_review:{key:'old'}});
  app.context.state.reviewDirty=true;
  await assert.rejects(app.nodes['opening-approve'].onclick(),/updated opening/);
  assert.equal(app.requests.length,0);
});

test('first-scene revision uses the existing reviewable proposal flow',async()=>{
  const app=studio({id:'episode',revision:3,visual_plan:{scenes:[{uid:'first-scene'}]}});
  app.context.$('opening-feedback').value='Show a question entering the model';
  await app.nodes['opening-revise'].onclick();
  assert.equal(app.requests[0].body.action,'propose_visual');
  assert.equal(app.requests[0].body.uid,'first-scene');
  assert.equal(app.requests[0].body.instructions,'Show a question entering the model');
});

test('all opening controls have unique matching HTML elements',()=>{
  const html=fs.readFileSync('review/index.html','utf8');
  for(const id of ['opening-review','opening-player','opening-status','opening-notes','opening-feedback','opening-revision','opening-revise','opening-edit','opening-approve']){
    assert.equal(html.split(`id="${id}"`).length-1,1,id);
  }
});
