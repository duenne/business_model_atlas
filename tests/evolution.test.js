'use strict';

const assert=require('node:assert/strict');
const {canvasDifference,comparable,coordinates}=require('../evolution');

const block=(summary,status='documented')=>({summary:[summary],status});
assert.equal(canvasDifference(block('A'),block('B')),'different');
assert.equal(canvasDifference(block('A   Test'),block('A Test')),'similar');
assert.equal(canvasDifference(block('A','unknown'),block('B')),'open');

const scope={year:2019,geography:'DE',basis:'C29',product:'mixed',price_basis:'current',unit:'%',status:'documented'};
const x={...scope,value:55,measure:'export-quota'};
const pos=(a,b)=>coordinates({'export-quota':a,'imported-intermediate-share':b});
assert.deepEqual(pos(x,{...scope,value:0}),{x:55,y:0,status:'Berechnet'});
assert.equal(pos(x,{...scope,value:25,status:'estimated'}).status,'Geschätzt');
assert.equal(pos({...x,value:null},{...scope,value:0}),null);
assert.equal(pos(x,{...scope,value:25,basis:'company'}),null);
assert.equal(pos(x,{...scope,value:25,year:2020}),null);
assert.equal(pos({...x,status:'hypothetical'},{...scope,value:25}),null);
assert.equal(comparable(x,{...x,year:2020}),true);
assert.equal(comparable(x,{...x,geography:'Früheres Bundesgebiet'}),false);
assert.equal(comparable(x,{...x,unit:'USD'}),false);
assert.equal(comparable(x,{...x,price_basis:'real'}),false);
console.log('PASS: Canvas comparison, eligibility of orientation points and historical scope checks');
