import test from 'node:test';
import assert from 'node:assert/strict';
import {PAGE_PATHS,pageFromLocation,pageUrl} from '../src/navigation.js';
import {request,selectDataMode,replayStorageKey} from '../src/api.js';

test('all menu routes round trip and support direct links',()=>{
 for(const [page,path] of Object.entries(PAGE_PATHS)){
  const url=new URL(pageUrl(page),'http://localhost');
  assert.equal(pageFromLocation(url),page);
  assert.equal(pageFromLocation(new URL('/'+path,'http://localhost')),page);
 }
});
test('legacy setup anchors and unknown routes remain safe',()=>{
 assert.equal(pageFromLocation(new URL('/#campus-Campus-and-demand','http://localhost')),'Setup');
 assert.equal(pageFromLocation(new URL('/','http://localhost')),'Setup');
 assert.throws(()=>pageUrl('constructor'));
});
test('API handles missing server, real setup error, and JSON',async()=>{
 globalThis.window={location:{origin:'http://localhost'}};
 globalThis.fetch=async()=>new Response('{"detail":"Not Found"}',{status:404});
 await assert.rejects(request('settings'),e=>e.status===404&&e.message.includes('API is not available'));
 globalThis.fetch=async()=>new Response('Setup required',{status:400});
 await assert.rejects(request('plan','2019-06-21'),e=>e.status===400&&e.message==='Setup required');
 globalThis.fetch=async(url,init)=>{assert.equal(url.pathname,'/api/plan');assert.equal(url.searchParams.get('date'),'2019-06-21');return Response.json({hours:[]})};
 assert.deepEqual(await request('plan','2019-06-21'),{hours:[]});
});
test('date modes reach the API and keep separate replay keys',async()=>{
 globalThis.window={location:{origin:'http://localhost'}};
 try{
  for(const mode of ['future','current','historical']){
   selectDataMode(mode);
   globalThis.fetch=async url=>{
    assert.equal(url.searchParams.get('mode'),mode==='historical'?null:mode);
    assert.equal(url.searchParams.get('date'),'2026-06-21');
    return Response.json({ok:true});
   };
   assert.deepEqual(await request('forecast','2026-06-21'),{ok:true});
   assert.equal(replayStorageKey('2026-06-21'),mode==='historical'?'sunshift-replay-2026-06-21':'sunshift-replay-'+mode+':2026-06-21');
  }
 }finally{selectDataMode('historical')}
});
