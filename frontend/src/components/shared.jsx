import React,{useEffect,useState} from 'react';
import {request} from '../api';
export function useData(endpoint,date,version=0,enabled=true){const [state,set]=useState({loading:true});useEffect(()=>{let alive=true;if(!enabled){set({loading:false});return()=>{alive=false}}set({loading:true});request(endpoint,date).then(data=>alive&&set({data})).catch(error=>alive&&set({error:error.message,status:error.status}));return()=>{alive=false}},[endpoint,date,version,enabled]);return enabled?state:{loading:false};}
export function State({state,children}){if(state.loading)return <div className="panel" role="status">Loading...</div>;if(state.error)return <div className="panel error" role="alert">{state.error}</div>;if(!state.data)return <div className="panel">No data available.</div>;return children(state.data);}
export const fmt=(v,unit='')=>v==null?'Not available':`${Number(v).toLocaleString('en-GB',{maximumFractionDigits:1,minimumFractionDigits:1})} ${unit}`.trim();
export const palette={solar:'#C77C02',battery:'#0F766E',coal:'#4B5563',demand:'#1F2933',critical:'#B42318',grid:'#64748B'};
export function Metrics({metrics,unit="kW"}){return <div className="metrics">{[['MAE',metrics.mae,unit],['RMSE',metrics.rmse,unit],['P10 pinball',metrics.pinball?.p10,unit],['P50 pinball',metrics.pinball?.p50,unit],['P90 pinball',metrics.pinball?.p90,unit],['Coverage',metrics.coverage,'%'],['Yesterday MAE',metrics.baseline_mae,unit]].map(([name,value,unit])=><div key={name} className="metric"><span>{name}</span><strong>{fmt(value,unit)}</strong></div>)}</div>}
export function Card({title,children}){return <section className="panel"><h2>{title}</h2>{children}</section>}



// In-page section navigation never changes the application's page URL.
export function SectionNav({label,items}) {
 const [active,setActive]=useState(items[0]?.id);
 function go(id){const target=document.getElementById(id);if(!target)return;setActive(id);target.scrollIntoView({block:'start'});if(!target.hasAttribute('tabindex'))target.setAttribute('tabindex','-1');target.focus({preventScroll:true})}
 return <nav className="section-nav" aria-label={label}><div className="section-nav-title">{label}</div>{items.map(item=><button type="button" key={item.id} className={'section-nav-item'+(active===item.id?' is-current':'')} aria-current={active===item.id?'location':undefined} onClick={()=>go(item.id)}><span>{item.label}</span><span className="section-nav-arrow" aria-hidden="true">›</span></button>)}</nav>
}

// Do not request campus calculations until the settings endpoint confirms configuration.
export function useCampusData(endpoint,date,version=0){
 const settings=useData('settings',null,version);
 const configured=Boolean(settings.data?.settings);
 const result=useData(endpoint,date,version,configured);
 if(settings.loading||settings.error)return settings;
 if(!configured)return {requiresSetup:true};
 return result;
}
export function CampusState({state,onSetup,children}){
 if(state.requiresSetup)return <section className="panel plan-empty"><div><h2>Complete site setup first</h2><p>Enter your actual site capacity, demand, battery and backup settings before running an energy calculation. Forecasts and building monitoring remain available.</p><button onClick={onSetup}>Open site setup</button></div></section>;
 return <State state={state}>{children}</State>;
}
