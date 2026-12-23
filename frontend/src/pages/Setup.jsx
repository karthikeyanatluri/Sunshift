import React,{useEffect,useState} from 'react';
import {request} from '../api';
import {Card,fmt,SectionNav} from '../components/shared';
const groups=[
 ['Site and demand',[['solar_capacity','Solar capacity','kW'],['peak_demand','Peak demand','kW'],['critical','Critical share','%'],['essential','Essential share','%'],['flexible','Flexible share','%']]],
 ['Battery',[['battery_capacity','Capacity','kWh'],['charge_power','Charge power','kW'],['discharge_power','Discharge power','kW'],['battery_min','Minimum charge','%'],['battery_max','Maximum charge','%'],['battery_start','Starting charge','%'],['charge_eff','Charging efficiency','%'],['discharge_eff','Discharge efficiency','%']]],
 ['Backup and grid',[['coal_min','Coal minimum','kW'],['coal_max','Coal maximum','kW'],['ramp_up','Ramp up','kW/h'],['ramp_down','Ramp down','kW/h'],['grid_enabled','Grid enabled','boolean'],['grid_limit','Grid import limit','kW']]],
 ['Emergency reserves',[['reserve_winter','Winter (Nov - Feb)','kWh'],['reserve_summer','Summer (May - Aug)','kWh'],['reserve_other','Other months','kWh']]],
 ['Alert thresholds',[['low_battery','Low battery','%'],['forecast_shortfall','Forecast shortfall','%'],['deadline_warning','Deadline warning','h']]],
 ['Sandbox settings',[['cloud','Cloud cover','%'],['cloud_loss','Solar loss at full cloud','%'],['demand_change','Demand change','%'],['cloud_start','Start hour (Berlin)','h']]]
];
// Illustrative placeholders only; they are never copied into form state or saved.
const examples={
 solar_capacity:500,peak_demand:600,critical:20,essential:50,flexible:30,
 battery_capacity:1000,charge_power:250,discharge_power:250,battery_min:20,battery_max:90,battery_start:50,charge_eff:95,discharge_eff:95,
 coal_min:100,coal_max:600,ramp_up:100,ramp_down:100,grid_limit:200,
 reserve_winter:100,reserve_summer:100,reserve_other:100,
 low_battery:30,forecast_shortfall:25,deadline_warning:2,
 cloud:100,cloud_loss:75,demand_change:0,cloud_start:12
};
const jobExamples={name:'Water pumping',power:10,duration:2,usual:12,earliest:10,deadline:16};
const jobFields=[['name','Name'],['kind','Job category (optional, required for linked simulations)'],['power','Power (kW)'],['duration','Duration (h)'],['usual','Usual start (h)'],['earliest','Earliest start (h)'],['deadline','Deadline (h)'],['season','Season']];
export default function Setup({onSaved}){
 const [value,setValue]=useState({jobs:[]}),[profile,setProfile]=useState(null),[error,setError]=useState(''),[status,setStatus]=useState(''),[loading,setLoading]=useState(true),[revision,setRevision]=useState(null);
 useEffect(()=>{request('settings').then(r=>{setValue(r.settings||{jobs:[]});setRevision(r.revision)}).catch(e=>setError(e.message)).finally(()=>setLoading(false));request('data-profile').then(setProfile).catch(e=>setError(e.message))},[]);
 const fields=groups.flatMap(g=>g[1]);
 const update=(key,x)=>setValue(v=>({...v,[key]:x}));
 function job(i,k,x){setValue(v=>({...v,jobs:v.jobs.map((j,n)=>n===i?{...j,[k]:x}:j)}))}
 async function save(e){e.preventDefault();setStatus('');setError('');try{
  const missing=fields.filter(([k])=>value[k]===undefined||value[k]==='').map(([,label])=>label);
  for(const [i,j] of value.jobs.entries())for(const [k,label] of jobFields)if(k!=='kind'&&(j[k]===undefined||j[k]===''))missing.push('Job '+(i+1)+' '+label);
  if(missing.length)throw new Error('Missing: '+missing.join(', '));
  const result=await request('settings',null,value,'PUT',revision);setRevision(result.revision);setValue(result.settings);setStatus('Settings saved. Planning is enabled.');onSaved?.();
 }catch(e){setError(e.message)}}
 function download(){const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:'application/json'}));let a=document.createElement('a');a.href=url;a.download='campus-settings.json';a.click();URL.revokeObjectURL(url)}
 async function importFile(e){try{const file=e.target.files[0];if(!file)return;const v=JSON.parse(await file.text());if(!v||typeof v!=='object'||!Array.isArray(v.jobs))throw new Error('Expected settings object with jobs array');setValue(v);setStatus('Imported. Review and save to apply.')}catch(e){setError(e.message)}}
 if(loading)return <p>Loading setup...</p>;
 return <><h1>Site setup</h1><p>Enter actual assumptions for your building or site, whether residential, commercial, industrial, public or educational. All energy calculations cover the whole configured site. Light-grey examples show the expected input format only. They are not defaults and will not be saved.</p>
 <div className="setup-toolbar"><button className="secondary" onClick={download}>Export settings</button><label className="file-button"><span>Import settings</span><input type="file" accept=".json,application/json" aria-label="Import settings JSON" onChange={importFile}/></label></div>
 <div className="setup-sections"><SectionNav label="Site sections" items={[...groups.map(([title])=>({id:"campus-"+title.replaceAll(" ","-"),label:title})),{id:"campus-jobs",label:"Flexible jobs"},{id:"building-setup",label:"Building setup"}]}/><form onSubmit={save}>{groups.map(([title,items])=><div key={title} id={"campus-"+title.replaceAll(" ","-")} className="setup-target"><Card title={title}><div className="setup-grid">{items.map(([k,label,unit])=><label key={k}>{label}{unit!=='boolean'?' ('+unit+')':''}{unit==='boolean'?<select value={value[k]===undefined?'':String(value[k])} onChange={e=>update(k,e.target.value===''?undefined:e.target.value==='true')}><option value="">Choose</option><option value="true">On</option><option value="false">Off</option></select>:<input type="number" step="any" placeholder={examples[k]===undefined?undefined:`e.g. ${examples[k]}`} value={value[k]??''} onChange={e=>update(k,e.target.value===''?'':Number(e.target.value))}/>}</label>)}</div>{title==='Emergency reserves'&&profile?.suggested_reserve_fraction&&value.solar_capacity>0&&<div className="row">{Object.entries(profile.suggested_reserve_fraction).map(([season,f])=><button type="button" className="secondary" key={season} onClick={()=>update('reserve_'+season,f*value.solar_capacity)}>Accept {season} suggestion: {fmt(f*value.solar_capacity,'kWh')}</button>)}</div>}</Card></div>)}
 <div id="campus-jobs" className="setup-target"><Card title="Flexible jobs"><p>Enter required jobs as continuous blocks. Times use Berlin local hours.</p>{value.jobs.map((j,i)=><div className="job-edit" key={i}><div className="setup-grid">{jobFields.map(([k,label])=><label key={k}>{label}{k==='kind'?<select value={j[k]??''} onChange={e=>job(i,k,e.target.value||null)}><option value=''>Unclassified</option>{['other','EV charging','water pump','pre-cooling'].map(v=><option key={v}>{v}</option>)}</select>:k==='season'?<select value={j[k]??''} onChange={e=>job(i,k,e.target.value)}><option value="">Choose</option>{['all','winter','summer','other'].map(v=><option key={v}>{v}</option>)}</select>:<input type={k==='name'?'text':'number'} step="any" placeholder={jobExamples[k]===undefined?undefined:`e.g. ${jobExamples[k]}`} value={j[k]??''} onChange={e=>job(i,k,k==='name'||e.target.value===''?e.target.value:Number(e.target.value))}/>}</label>)}</div><button type="button" className="secondary" onClick={()=>setValue(v=>({...v,jobs:v.jobs.filter((_,n)=>n!==i)}))}>Remove job</button></div>)}<button type="button" className="secondary" onClick={()=>setValue(v=>({...v,jobs:[...v.jobs,{}]}))}>Add flexible job</button></Card></div>
 <div className="save-bar">{error&&<p className="error" role="alert">{error}</p>}{status&&<p role="status">{status}</p>}<button type="submit">Save site settings</button></div></form></div>
 {profile&&<Card title="Calculated data profile"><p>From dataset: {profile.date_range.join(' to ')}. National solar maximum: {fmt(profile.scaling.solar_mw,'MW')}; demand maximum: {fmt(profile.scaling.demand_mw,'MW')}.</p>{Object.entries(profile.seasons).map(([k,x])=><p key={k}>{k}: solar hours {x.solar_hours.join(', ')}; peak {x.peak_hours.join(', ')}; low demand {x.low_hours.join(', ')} (Berlin hours).</p>)}</Card>}</>
}
