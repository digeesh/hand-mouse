import test from 'node:test';
import assert from 'node:assert/strict';
import { GestureEngine, fitBounds, validBounds } from '../src/gestures.mjs';

function palm(){
  const p=Array.from({length:21},()=>({x:.5,y:.8}));
  p[0]={x:.5,y:.9};p[9]={x:.5,y:.6};p[4]={x:.1,y:.65};
  for(const i of [8,12,16,20]){p[i-2]={x:.5,y:.55};p[i]={x:.5,y:.2}}
  return p;
}
test('palm, right click edge and fist drag',()=>{
  const e=new GestureEngine(),p=palm();
  assert.equal(e.update(p,{},1).mode,'Move');
  p[16]=p[20]={x:.5,y:.75};
  assert.equal(e.update(p,{},2).mode,'Hold gesture');
  assert.equal(e.update(p,{},2.2).rightClick,true);
  assert.equal(e.update(p,{},2.4).rightClick,false);
  p[8]=p[12]={x:.5,y:.75};
  e.update(p,{},3);
  assert.equal(e.update(p,{},3.2).left,true);
  assert.equal(e.update(null).mode,'No hand');
});
test('calibration validates reach and maps corners',()=>{
  const b=fitBounds([{x:.2,y:.2},{x:.8,y:.2},{x:.8,y:.8},{x:.2,y:.8}]);
  assert.equal(validBounds(b),true);
  assert.equal(validBounds([0,0,.1,1]),false);
  assert.equal(fitBounds([]),null);
  const p=palm();p[9]={x:.2,y:.2};
  assert.deepEqual(new GestureEngine().update(p,{bounds:b},1).point,{x:0,y:0});
});
test('dwell fires once until movement or tracking loss',()=>{
  const e=new GestureEngine(),p=palm(),opts={dwell:true};
  assert.equal(e.update(p,opts,1).dwellClick,false);
  assert.equal(e.update(p,opts,2.3).dwellClick,true);
  assert.equal(e.update(p,opts,3).dwellClick,false);
  e.update(null,opts,4);
  assert.equal(e.update(p,opts,5).dwellClick,false);
});
