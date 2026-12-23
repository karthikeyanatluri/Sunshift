// Optional illustrative structure, not measured campus data.
// No rated power, area, occupancy, readings or equipment are created.
const examples=[
 ['Academic block','Academic / classrooms',[['Ground','Classroom'],['First','Lecture room']]],
 ['Teaching lab','Teaching laboratory',[['Ground','Teaching lab']]],
 ['Research centre','Research laboratory',[['Ground','Research lab']]],
 ['Library','Library / learning centre',[['Ground','Reading room'],['First','Study area']]],
 ['Administration','Administration / offices',[['Ground','Offices']]],
 ['Hostel','Hostel / residence',[['Ground','Common room'],['First','Residence corridor']]],
 ['Cafeteria','Dining / cafeteria',[['Ground','Dining hall']]],
 ['Auditorium','Auditorium / event hall',[['Ground','Main hall']]],
 ['Sports centre','Sports / recreation',[['Ground','Indoor sports hall']]],
 ['Health centre','Health centre',[['Ground','Consultation area']]],
 ['Workshop','Workshop / makerspace',[['Ground','Workshop']]],
 ['IT centre','IT / data centre',[['Ground','IT room']]],
 ['Utility block','Utility / plant room',[['Ground','Plant room']]]
];
const sectorExamples={
 'Education / research':examples,
 'Commercial / retail':[
  ['Office building','Commercial office',[['Ground','Reception'],['First','Office area']]],
  ['Shopping centre','Retail / shopping centre',[['Ground','Retail floor'],['Ground','Common area']]]],
 'Residential':[
  ['Apartment building','Residential apartments',[['Ground','Common area'],['First','Residential floor']]],
  ['Independent home','Single-family residence',[['Ground','Living area'],['Ground','Utility room']]]],
 'Healthcare':[['Hospital','Hospital / clinic',[['Ground','Outpatient area'],['First','Patient ward']]]],
 'Hospitality':[['Hotel','Hotel / resort',[['Ground','Lobby'],['First','Guest floor']]]],
 'Industrial / logistics':[
  ['Manufacturing facility','Industrial / manufacturing',[['Ground','Production area'],['Ground','Workshop']]],
  ['Distribution centre','Warehouse / logistics',[['Ground','Storage area'],['Ground','Loading area']]]],
 'Public / community':[
  ['Public office','Public / government building',[['Ground','Service area']]],
  ['Community centre','Community / cultural centre',[['Ground','Event room']]]],
 'Transport':[['Transport terminal','Transport / terminal',[['Ground','Concourse'],['Ground','Waiting area']]]],
 'Agriculture':[['Greenhouse','Agriculture / greenhouse',[['Ground','Growing area'],['Ground','Utility area']]]],
 'Renewable energy / utilities':[['Energy facility','Renewable energy / utility facility',[['Ground','Operations room'],['Ground','Equipment area']]]],
 'Mixed-use / other':[['Mixed-use building','Mixed-use',[['Ground','Common area'],['First','Occupied floor']]]]
};
export const exampleSectors=Object.keys(sectorExamples);
export function addExampleLayout(settings,types,sector=exampleSectors[0]){
 const buildings=[...settings.buildings],zones=[...settings.zones];
 for(const [label,category,layout] of sectorExamples[sector]||[]){
  if(!types.includes(category))continue;
  const name='Example: '+label;
  // Never overwrite or extend an existing record of the same name.
  if(buildings.some(b=>b.name===name))continue;
  buildings.push({name,category,floor_area:null});
  for(const [floor,zone] of layout)if(!zones.some(z=>z.building===name&&z.floor===floor&&z.name===zone))zones.push({building:name,floor,name:zone});
 }
 return {...settings,buildings,zones};
}
export function filterOptions(settings,building='',floor=''){
 const zones=(settings?.zones||[]).filter(z=>!building||z.building===building);
 return {floors:[...new Set(zones.map(z=>z.floor))],zones:[...new Set(zones.filter(z=>!floor||z.floor===floor).map(z=>z.name))]};
}
export function matchesEquipment(e,building='',floor='',zone=''){
 return (!building||e.building===building)&&(!floor||e.floor===floor)&&(!zone||e.zone===zone);
}

export const isExampleName=name=>typeof name==='string'&&name.startsWith('Example: ');
export function structureIssue(s){
 for(const [label,items,fields] of [['Building',s.buildings,['name']],['Zone',s.zones,['building','floor','name']],['Equipment',s.equipment,['building','floor','zone','name']]]){
  const seen=new Map();
  for(let i=0;i<items.length;i++){
   const parts=fields.map(k=>items[i][k]);
   if(parts.some(v=>typeof v!=='string'||!v.trim()))return `${label} ${i+1}: complete ${fields.filter(k=>typeof items[i][k]!=='string'||!items[i][k].trim()).join(', ')} before saving.`;
   if(parts.some(v=>v!==v.trim()))return `${label} ${i+1}: remove leading or trailing spaces from names.`;
   const id=JSON.stringify(parts);
   if(seen.has(id))return `Duplicate ${label.toLowerCase()}: ${parts.join(' / ')} (records ${seen.get(id)+1} and ${i+1}). Rename or remove one of them.`;
   seen.set(id,i);
  }
 }
 const names=new Set(s.buildings.map(b=>b.name));
 const zones=new Set(s.zones.map(z=>JSON.stringify([z.building,z.floor,z.name])));
 for(const z of s.zones)if(!names.has(z.building))return `Zone ${z.name}: building ${z.building} is not registered. Select an existing building.`;
 for(const e of s.equipment)if(!zones.has(JSON.stringify([e.building,e.floor,e.zone])))return `Equipment ${e.name}: select an existing zone.`;
 return null;
}
export function mergeDrawingZones(s,building,floor,labels){
 const name=building.trim(),level=floor.trim();
 if(!name||!level||!labels.some(l=>l.trim()))throw new Error('Enter a building, floor and at least one zone label.');
 const buildings=[...s.buildings],zones=[...s.zones];
 if(!buildings.some(b=>b.name===name))buildings.push({name,category:null,floor_area:null});
 for(const raw of labels){const label=raw.trim();if(label&&!zones.some(z=>z.building===name&&z.floor===level&&z.name===label))zones.push({building:name,floor:level,name:label});}
 return {...s,buildings,zones};
}
