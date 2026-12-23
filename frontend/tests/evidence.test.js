import test from 'node:test';
import assert from 'node:assert/strict';
import {impactRows} from '../src/evidence.js';

test('energy evidence shows improvement, deterioration and missing data honestly',()=>{
 const withBattery={coal_kwh:20,grid_kwh:10,curtailed_kwh:2,unserved_kwh:5,critical_unserved_kwh:0,demand_kwh:100};
 const noBattery={coal_kwh:40,grid_kwh:0,curtailed_kwh:1,unserved_kwh:0,critical_unserved_kwh:0,demand_kwh:100};
 const rows=impactRows(withBattery,noBattery);
 assert.equal(rows[0].delta,-10);
 assert.equal(rows[1].delta,1);
 assert.equal(rows[2].delta,5);
 assert.equal(rows[3].delta,0);
 assert.equal(impactRows({...withBattery,coal_kwh:null},noBattery)[0].delta,null);
});
