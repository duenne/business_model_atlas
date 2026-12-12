'use strict';

const assert = require('node:assert/strict');
const AtlasUnit = require('../unit');
const {calculateFiscal, compatible} = require('../impact');
const {fiscal_scenario: {contributions}} = require('../data/impact-metrics.json');

const calculate = values => calculateFiscal(values, contributions, AtlasUnit.evaluate);
const rates = Object.fromEntries(contributions.map(key => [key, 2]));
const scenario = {payroll: 100, wage_tax: 10, ...rates};
const total = calculate(scenario);
assert.equal(total.wage_tax, 10);
assert.equal(total.employer_total, 8);
assert.equal(total.employee_total, 8);
assert.equal(total.total, 26);
assert.equal(total.employee_care, 2);
assert.equal(calculate({...scenario, payroll: 0}).total, 0);
assert.equal(calculate({...scenario, wage_tax: 0}).total, 16);
assert.equal(calculate({...scenario, employee_care: null}).total, null);
assert.equal(calculate({...scenario, employee_care: null}).employer_total, 8);
assert.equal(calculate({...scenario, payroll: undefined}).wage_tax, null);
assert.equal(calculate({...scenario, payroll: -1}).wage_tax, null);
assert.equal(calculate({...scenario, wage_tax: 101}).wage_tax, null);

const profile = {geography:'Deutschland', comparison:'esa2010', concept:'employment', unit:'Personen', kind:'annual_average', price_basis:'none'};
assert.equal(compatible(profile, {...profile}), true);
assert.equal(compatible(profile, {...profile, geography:'Deutsches Kaiserreich'}), false);
assert.equal(compatible(profile, {...profile, kind:'point'}), false);
assert.equal(compatible(profile, {...profile, price_basis:'current'}), false);
assert.equal(compatible(profile, {...profile, comparison:'zew'}), false);
console.log('PASS: fiscal scenario, explicit missing/zero inputs and comparison guard');
