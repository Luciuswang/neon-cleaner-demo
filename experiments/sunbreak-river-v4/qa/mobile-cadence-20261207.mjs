import assert from 'node:assert/strict';
import {cadenceStep,SHOT_INTERVAL_MS as I} from '../combat-controls.js';
import {createMatch} from '../squads-sim.js';
const rows=[];
for(const frame of [16.67,33.33,50,80,120]){
 let oldDue=0,old=0,nowCount=0;const c={next:0};
 for(let t=1000;t<3100;t+=frame){
  if(t>=oldDue){old++;oldDue=t+I}
  nowCount+=cadenceStep(c,t,true,true);
 }
 assert.ok(Math.abs(20-nowCount)<=1);
 rows.push({frameMs:frame,old,new:nowCount});
}
const c={next:0};
assert.equal(cadenceStep(c,1000,true,true),1);
assert.equal(cadenceStep(c,1020,false,true),0);
assert.equal(cadenceStep(c,1030,true,true),0);
assert.equal(cadenceStep(c,2000,true,true),1);
assert.equal(cadenceStep(c,2150,true,false),0);
assert.equal(cadenceStep(c,6000,true,true),1);
const m=createMatch();for(let i=0;i<8;i++)m.join();
for(let i=0;i<200&&m.snapshot().phase!=='live';i++)m.step(.05);
assert.equal(m.snapshot().phase,'live');
const input={dx:0,dz:0,yaw:0,pitch:1,fire:true,reload:false,sprint:false};
for(let i=0;i<42;i++){m.input(0,input);m.step(.05)}
let p=m.snapshot().players[0];assert.equal(p.shots,20);assert.equal(p.mag,10);
m.input(0,{...input,fire:false});m.step(.2);assert.equal(m.snapshot().players[0].shots,20);
console.log(JSON.stringify({solo:rows,squadsShotsIn2100ms:p.shots,released:true}));
