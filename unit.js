/* Data-driven formulas, no eval; missing inputs propagate, never silently zero. */
(function(root){
'use strict';
function evaluate(expr, values){
 if(typeof expr==='number')return Number.isFinite(expr)?expr:null;
 if(typeof expr==='string')return Number.isFinite(values[expr])?values[expr]:null;
 if(!Array.isArray(expr)||expr.length<3)return null;
 const [op,...args]=expr, v=args.map(x=>evaluate(x,values));
 if(v.some(x=>x===null))return null;
 let n;switch(op){case 'add':n=v.reduce((a,b)=>a+b,0);break;case 'mul':n=v.reduce((a,b)=>a*b,1);break;case 'sub':n=v.length===2?v[0]-v[1]:NaN;break;case 'div':n=v.length===2&&v[1]!==0?v[0]/v[1]:NaN;break;default:return null;}return Number.isFinite(n)?n:null;
}
function calculate(spec,values){const e=x=>evaluate(x,values),f=spec.formulas, revenue=e(f.revenue), variable=e(f.variable), quantity=e(f.quantity),fixed=e(f.fixed), allocated=e(['div',f.fixed,f.quantity]),contribution=e(['sub',f.revenue,f.variable]),full=e(['add',f.variable,['div',f.fixed,f.quantity]]);return {revenue,variable,quantity,fixed,allocated,contribution,full,result:e(['sub',f.revenue,['add',f.variable,['div',f.fixed,f.quantity]]]),break_even:contribution>0&&fixed!==null?fixed/contribution:null};}
const api={evaluate,calculate};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.AtlasUnit=api;
})(typeof globalThis!=='undefined'?globalThis:this);
