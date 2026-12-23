import test from 'node:test';
import assert from 'node:assert/strict';
import {addExampleLayout,exampleSectors,filterOptions,matchesEquipment,structureIssue,mergeDrawingZones} from '../src/buildingLayout.js';

test('example structure is explicitly labelled, idempotent, and never creates equipment or measurements',()=>{
 const initial={buildings:[],zones:[],equipment:[],stale_minutes:null,team_name:'Existing team'};
 const types=['Academic / classrooms','Library / learning centre'];
 const result=addExampleLayout(initial,types);
 assert.equal(result.buildings.length,2);
 assert.ok(result.buildings.every(x=>x.name.startsWith('Example: ')&&x.floor_area===null));
 assert.ok(result.zones.every(z=>Object.keys(z).sort().join(',')==='building,floor,name'));
 assert.deepEqual(result.equipment,[]);
 assert.equal(result.team_name,'Existing team');
 assert.deepEqual(initial.buildings,[]);
 assert.deepEqual(addExampleLayout(result,types),result);
 assert.deepEqual(filterOptions(result,'Example: Academic block','First'),{floors:['Ground','First'],zones:['Lecture room']});
 assert.deepEqual(filterOptions(result,'Example: Library','Ground').zones,['Reading room']);
 assert.equal(matchesEquipment({building:'Example: Library',floor:'Ground',zone:'Reading room'},'Example: Library','Ground','Reading room'),true);
 assert.equal(matchesEquipment({building:'Example: Library',floor:'First',zone:'Study area'},'Example: Library','Ground','Reading room'),false);
});

 test('restore example building without duplicating orphan zones',()=>{
 const initial={buildings:[],zones:[{building:'Example: Academic block',floor:'Ground',name:'Classroom'}],equipment:[]};
 const result=addExampleLayout(initial,['Academic / classrooms']);
 assert.equal(result.zones.length,2);assert.equal(structureIssue(result),null);
 });

test('domain-specific example layouts remain optional and do not invent readings',()=>{
 const existing={buildings:[],zones:[],equipment:[],stale_minutes:null};
 const types=['Hospital / clinic','Industrial / manufacturing','Warehouse / logistics'];
 assert.ok(exampleSectors.includes('Healthcare')&&exampleSectors.includes('Industrial / logistics'));
 const hospital=addExampleLayout(existing,types,'Healthcare');
 assert.equal(hospital.buildings.length,1);
 assert.equal(hospital.buildings[0].category,'Hospital / clinic');
 assert.equal(hospital.buildings[0].floor_area,null);
 assert.deepEqual(hospital.equipment,[]);
 const combined=addExampleLayout(hospital,types,'Industrial / logistics');
 assert.equal(combined.buildings.length,3);
 assert.equal(structureIssue(combined),null);
 assert.deepEqual(addExampleLayout(combined,types,'Industrial / logistics'),combined);
 assert.deepEqual(existing.buildings,[]);
});
 test('duplicate errors identify the exact record and imports preserve existing fields',()=>{
 const initial={buildings:[{name:'A',floor_area:14}],zones:[{building:'A',floor:'Ground',name:'Room',co2_limit:800}],equipment:[]};
 const result=mergeDrawingZones(initial,' A ','Ground',['Room','Room',' Lab ']);
 assert.equal(result.buildings.length,1);assert.equal(result.buildings[0].floor_area,14);assert.equal(result.zones.length,2);assert.equal(result.zones[0].co2_limit,800);assert.equal(structureIssue(result),null);
 assert.match(structureIssue({...result,zones:[...result.zones,result.zones[0]]}),/Duplicate zone: A \/ Ground \/ Room/);
 assert.match(structureIssue({...result,buildings:[...result.buildings,result.buildings[0]]}),/Duplicate building: A/);
 });
