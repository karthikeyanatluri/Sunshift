import React,{useLayoutEffect,useRef,useState,useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import './styles.css';
import Setup from './pages/Setup';
import Forecast from './pages/Forecast';
import EnergyPlan from './pages/EnergyPlan';
import Sandbox from './pages/Sandbox';
import Overview from './pages/Overview';
import DailySummary from './pages/DailySummary';
import {Buildings,BuildingSetup,BuildingSandbox,BuildingAlerts,Legal} from './pages/Buildings';
import {useData} from './components/shared';
import {selectDataMode} from './api';
import CurrentData,{today} from './pages/CurrentData';
import {steps,pageDescriptions} from './tourContent';
import {pageFromLocation,pageUrl} from './navigation';
window.React=React;
function load(src){return new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=reject;document.head.append(s)})}
const pages={'Overview':Overview,'Forecast':Forecast,'Energy plan':EnergyPlan,'Buildings':Buildings,'Sandbox':Sandbox,'Alerts':BuildingAlerts,'Daily summary':DailySummary,'Setup':Setup};
function Welcome({start,skip}){
 return <main className="welcome-screen"><section className="welcome-card">
  <div className="welcome-brand">SunShift<span>Green building energy planner</span></div>
  <h1>Welcome to SunShift</h1><p>Learn how solar energy forecasting, battery storage and backup power work together to meet site electricity demand.</p>
  <div className="welcome-flow"><div>Homes, offices, industry and more</div><span aria-hidden="true">→</span><div>Learn the forecast</div><span aria-hidden="true">→</span><div>Monitor buildings</div></div>
  <p>Take the guided tour to understand each page, how data flows through the system, and how to use the controls before entering.</p>
  <div className="welcome-choices"><button onClick={start}>Start guided tour</button><button className="secondary" onClick={skip}>Skip tour  -  open dashboard</button></div>
  <small>You can reopen the tour any time from the dashboard.</small>
 </section></main>
}
function FullTour({index,setIndex,back,finish}){
 const step=steps[index],body=useRef(null),heading=useRef(null);
 useLayoutEffect(()=>{if(body.current)body.current.scrollTop=0;heading.current?.focus()},[index]);
 return <main className="welcome-screen"><section className="welcome-card welcome-tour" aria-labelledby="tour-title">
 <div className="tour-top"><strong>SunShift guide</strong><button className="secondary" onClick={finish}>Skip tour</button></div><div className="tour-progress welcome-progress" aria-label={`Step ${index+1} of ${steps.length}`}>{steps.map((s,i)=><button key={s.title} className={i<=index?'complete':''} title={s.title} aria-label={`Step ${i+1}: ${s.title}`} aria-current={i===index?'step':undefined} onClick={()=>setIndex(i)}/>)}</div>
 <div className="welcome-tour-body" ref={body}><div className="tour-page">Step {index+1} of {steps.length} · {step.page}</div><h1 id="tour-title" ref={heading} tabIndex={-1}>{step.title}</h1><p>{step.description}</p>
 {step.flow&&<div className="tour-flow">{step.flow.map((name,i)=><React.Fragment key={name}>{i>0&&<span aria-hidden="true">→</span>}<div>{name}</div></React.Fragment>)}</div>}
 <h2>What everything means</h2><dl className="tour-items">{step.items.map(([label,description])=><div key={label}><dt>{label}</dt><dd>{description}</dd></div>)}</dl>
 <div className="tour-action"><strong>What to try in the dashboard</strong><p>{step.action}</p></div></div>
 <div className="tour-bottom"><button className="secondary" onClick={()=>index===0?back():setIndex(index-1)}>Back</button><button onClick={()=>index===steps.length-1?finish():setIndex(index+1)}>{index===steps.length-1?'Open dashboard':'Next'}</button></div>
 </section></main>
}
function App(){
 const [mode,setMode]=useState('welcome'),[tour,setTour]=useState(0),[date,setDate]=useState('2019-06-21'),[page,setPage]=useState(()=>pageFromLocation(window.location));
 const Page=pages[page];
 const [dataMode,setDataMode]=useState('historical'),[dataRevision,setDataRevision]=useState(0);
 const provenance=useData('date-context',date,dataMode+dataRevision,mode==='dashboard');
 function switchDataMode(next){selectDataMode(next);setDataMode(next);setDate(next==='historical'?'2019-06-21':date.startsWith('2019')?today():date)}
 const [building,setBuilding]=useState(''),[drawer,setDrawer]=useState(false),[buildingFocus,setBuildingFocus]=useState(false),[buildingRevision,setBuildingRevision]=useState(0);
 const main=useRef(null),setupReturn=useRef(null);
 useEffect(()=>{const sync=()=>{setPage(pageFromLocation(window.location));setDrawer(false);setupReturn.current=null;window.scrollTo(0,0)};window.addEventListener('popstate',sync);window.addEventListener('hashchange',sync);return()=>{window.removeEventListener('popstate',sync);window.removeEventListener('hashchange',sync)}},[]);
 useEffect(()=>{if(mode==='dashboard')main.current?.focus()},[page,mode]);
 useEffect(()=>{const close=e=>{if(e.key==='Escape')setDrawer(false)};window.addEventListener('keydown',close);return()=>window.removeEventListener('keydown',close)},[]);
 const buildingSettings=useData('building/settings',null,page+':'+buildingRevision);
 function start(){setTour(0);setMode('tour')}
 function openDashboard(){history.replaceState(null,'',pageUrl(page));setMode('dashboard');window.scrollTo(0,0)}
 function navigate(name,returnTo=null){if(!Object.hasOwn(pages,name))return;setBuildingFocus(false);setupReturn.current=name==='Setup'?returnTo:null;const url=pageUrl(name);if(location.pathname+location.hash!==url)history.pushState(null,'',url);setPage(name);setDrawer(false);window.scrollTo(0,0)}
 function openSetup(){navigate('Setup',page==='Energy plan'?'Energy plan':null)}
 function saved(){navigate(setupReturn.current||'Overview')}
 function openBuildingSetup(){navigate('Setup');setBuildingFocus(true)}
 useEffect(()=>{if(buildingSettings.data&&!buildingSettings.data.settings.buildings.some(b=>b.name===building))setBuilding('')},[buildingSettings.data,building]);
 if(mode==='welcome')return <Welcome start={start} skip={openDashboard}/>;
 if(mode==='tour')return <FullTour index={tour} setIndex={setTour} back={()=>setMode('welcome')} finish={openDashboard}/>;
 return <div className="shell"><a className="skip-link" href="#main-content" onClick={e=>{e.preventDefault();main.current?.focus()}}>Skip to main content</a><aside className={drawer?'drawer-open':''} id="main-menu"><div className="brand">SunShift<span>Green building energy planner</span></div><nav aria-label="Main navigation">{Object.keys(pages).map(name=><button key={name} className={page===name?'active':''} aria-current={page===name?'page':undefined} onClick={()=>navigate(name)}>{name}</button>)}</nav><div className="sidebar-note">Simulation and historical data<br/>Not connected to live equipment.<br/>{buildingSettings.data?.public_demo?"Public read-only demo. Example site assumptions; no data is saved.":"Network viewers are read-only. Edit on the server computer."}</div></aside><div className="content"><header><button className="secondary mobile-menu" aria-expanded={drawer} aria-controls="main-menu" onClick={()=>setDrawer(x=>!x)}>Menu</button><div><span>{page==='Buildings'&&building?building:'Simulated site'}</span><small>{dataMode==="historical"?"Historical replay: 2019":dataMode==="future"?"Future simulation":"Imported day-ahead data"}</small></div><div className="header-actions"><label>{page==='Buildings'?'Building':'Building monitor filter'} <select value={building} onChange={e=>setBuilding(e.target.value)}><option value="">All buildings</option>{buildingSettings.data?.settings.buildings.map(b=><option key={b.name}>{b.name}</option>)}</select></label><label>Data mode <select value={dataMode} onChange={e=>switchDataMode(e.target.value)}><option value="historical">Historical 2019</option><option value="future">Future simulation</option><option value="current">Imported data</option></select></label><label>UTC date <input type="date" min={dataMode==="historical"?"2019-01-01":"2020-01-01"} max={dataMode==="historical"?"2019-12-31":"2099-12-31"} value={date} onChange={e=>{if(e.target.value&&e.target.validity.valid)setDate(e.target.value)}}/></label><button className="secondary" onClick={start}>Quick tour</button></div></header><main ref={main} id="main-content" tabIndex={-1}>{buildingSettings.data?.public_demo&&<p className="notice">Public read-only demonstration. Site settings are illustrative, not measured building values. Run simulations without saving changes.</p>}<p className="page-description">{pageDescriptions[page]}</p><div className="notice" role="status">{provenance.data?.notice||provenance.error||"Checking selected date and source..."}{dataMode==="current"&&<><br/><button className="secondary" onClick={()=>navigate("Setup")}>Manage imported data in Setup</button></>}</div><Page key={dataMode+dataRevision} date={date} building={building} setBuilding={setBuilding} onSetup={openSetup} onBuildingSetup={openBuildingSetup} onSaved={saved}/>{page==="Setup"&&<CurrentData date={date} onImported={()=>setDataRevision(v=>v+1)}/>} {page==="Setup"&&<BuildingSetup focusOnMount={buildingFocus} onSaved={()=>setBuildingRevision(v=>v+1)} onOpenBuildings={()=>navigate('Buildings')}/>}{page==="Sandbox"&&<BuildingSandbox key={dataMode+dataRevision} date={date}/>}</main><footer>Data: Open Power System Data, Time series 2020-10-06 and Weather data 2020-09-16. German national data scaled to a simulated site. <div className="row"><a href="/privacy">Privacy Policy</a><a href="/terms">Terms and Conditions</a></div></footer></div></div>
}
const baseUrl=import.meta.env?.BASE_URL||'/';
const legalPath=location.pathname.endsWith('/privacy')?'privacy':location.pathname.endsWith('/terms')?'terms':null;
const root=createRoot(document.getElementById('root'));if(legalPath){root.render(<Legal privacy={legalPath==='privacy'}/>)}else load(`${baseUrl}vendor/prop-types.min.js`).then(()=>load(`${baseUrl}vendor/Recharts.js`)).then(()=>root.render(<App/>)).catch(()=>root.render(<p role="alert">Chart library could not be loaded. Please reload SunShift.</p>));


