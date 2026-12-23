import React,{useEffect,useState} from 'react';
import {Card,fmt,State,useData} from '../components/shared';
import {request} from '../api';import {SupplyChart,Comparison} from './EnergyPlan';
export default function Sandbox({date,onSetup}){
 const settings=useData('settings');
 return <><h1>Sandbox</h1><State state={settings}>{data=>data.settings?<Simulation date={date} settings={data.settings}/>:<section className="panel"><p>Complete site setup before running a site energy simulation.</p><button onClick={onSetup}>Open site setup</button></section>}</State></>
}
function Simulation({date,settings:s}){
 const localHours=Array.from({length:24},(_,i)=>Number(new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Berlin',hour:'2-digit',hourCycle:'h23'}).format(new Date(date+'T'+String(i).padStart(2,'0')+':00:00Z'))));
 const matching=localHours.map((h,i)=>h===s.cloud_start?i:null).filter(i=>i!==null);
 const defaults={cloud:s.cloud/100,cloudStartUtcHour:matching.length===1?matching[0]:null,demandChange:s.demand_change,batteryStart:s.battery_start,coalRamp:s.ramp_up,gridEnabled:s.grid_enabled,weatherMissing:false,coalFailed:false,gridFailed:false};
 const presets=[['Sunny day',{cloud:0}],['Sudden cloud',{cloud:s.cloud/100}],['Low battery',{batteryStart:s.battery_min}],['Missing weather',{weatherMissing:true}],['Coal failure',{coalFailed:true}],['Grid failure',{gridFailed:true}]];
 const [params,setParams]=useState(defaults),[result,setResult]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(false);
 useEffect(()=>{setParams(defaults);setResult(null);setError('')},[date]);
 const set=(k,v)=>setParams(p=>({...p,[k]:v}));
 async function run(p=params){setLoading(true);setResult(null);setError('');try{if(Object.values(p).some(v=>v==null))throw new Error('Complete all simulation controls, including UTC start hour.');setResult(await request('simulate',null,{date,...p}))}catch(e){setError(e.message)}finally{setLoading(false)}}
 function preset(changes){const next={...defaults,...changes};setParams(next);run(next)}
 return <><p className="notice">The original day-ahead schedule stays fixed. Controls change the replay conditions from the selected start hour, except initial battery level and weather-model selection.</p><div className="grid-two sandbox"><Card title="Simulation controls"><div className="row">{presets.map(([title,changes])=><button className="secondary" key={title} disabled={loading} onClick={()=>preset(changes)}>{title}</button>)}</div><div className="controls">
 {[[ 'Cloud cover','cloud',100,'%'],['Start hour (UTC)','cloudStartUtcHour',1,'h'],['Demand change','demandChange',1,'%'],['Battery start','batteryStart',1,'%'],['Coal ramp','coalRamp',1,'kW/h']].map(([label,k,mult,u])=><label key={k}>{label} ({u})<input type="number" step="any" value={params[k]==null?'':params[k]*mult} onChange={e=>set(k,e.target.value===''?null:Number(e.target.value)/mult)}/></label>)}
 {[['Grid import enabled','gridEnabled'],['Missing weather','weatherMissing'],['Coal failed','coalFailed'],['Grid failed','gridFailed']].map(([label,k])=><label key={k} className="checkbox"><input type="checkbox" checked={params[k]} onChange={e=>set(k,e.target.checked)}/>{label}</label>)}
 <div className="row"><button disabled={loading} onClick={()=>run()}>Run</button><button className="secondary" disabled={loading} onClick={()=>{setParams(defaults);setResult(null);setError('')}}>Reset</button></div></div></Card><div>{loading?<p role="status">Running simulation...</p>:error?<p className="error" role="alert">{error}</p>:result?<><Card title="Before and after"><Comparison hours={result.before} baseline={result.after} first="Before" second="After"/></Card><Card title="Before"><SupplyChart hours={result.before}/></Card><Card title="After"><SupplyChart hours={result.after}/></Card><Card title="Simulation alerts">{result.alerts.length?result.alerts.map(a=><div className="alert" key={a.cause+a.start_hour}><strong className={'severity-'+a.severity}>{a.severity} - {a.cause}</strong><p>{a.time} - {a.end_time}</p><p>{a.action}</p></div>):<p>No alerts.</p>}</Card></>:<p>Choose a preset or adjust the controls and run.</p>}</div></div></>
}
