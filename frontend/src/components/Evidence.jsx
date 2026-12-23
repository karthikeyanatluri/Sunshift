import React from 'react';
import {Card,State,useData,fmt} from './shared';
import {impactRows} from '../evidence';

const signed=(n,unit)=>n==null?'Not available':(n>0?'+':'')+fmt(n,unit);
export function ForecastEvidence(){
 const state=useData('metrics/evidence');
 return <Card title="Forecast benchmark"><State state={state}>{d=><>
 <p>Training: {d.training_start} to before {d.test_start}. Held-out evaluation: {d.test_start} to before {d.test_end_exclusive}. All methods use the same {d.hours.toLocaleString()} observed daylight hours; missing observations are excluded.</p>
 <div className="metrics"><div className="metric"><span>MAE reduction vs yesterday</span><strong>{signed(d.mae_reduction_pct,'%')}</strong></div><div className="metric"><span>Matched hours</span><strong>{d.hours.toLocaleString()}</strong></div><div className="metric"><span>P10 to P90 observed coverage</span><strong>{fmt(d.methods.primary.coverage,'%')}</strong></div></div>
 <div className="table-wrap"><table><thead><tr><th>Method</th><th>MAE ({d.unit})</th><th>RMSE ({d.unit})</th><th>Interval coverage</th></tr></thead><tbody>
 {['primary','fallback','yesterday'].map((key,i)=><tr key={key}><td>{['Weather + solar history (automatic fallback)','Solar history only','Yesterday at the same UTC hour'][i]}</td><td>{fmt(d.methods[key].mae,d.unit)}</td><td>{fmt(d.methods[key].rmse,d.unit)}</td><td>{fmt(d.methods[key].coverage,'%')}</td></tr>)}
 </tbody></table></div><p>Lower MAE and RMSE are better. P10 to P90 is a nominal 80% prediction interval, not a guarantee. {d.fallback_hours_in_primary.toLocaleString()} matched hours used automatic fallback. {d.notice} The interval calibration uses only observations available at least 24 hours earlier.</p>
 </>}</State></Card>
}

export function EnergyEvidence({data}){
 const rows=impactRows(data.energy,data.baseline);
 return <Card title="Simulated energy impact"><p>Comparison with the existing no-battery scenario for this selected day. Positive change means more energy; negative means less.</p>
 <div className="table-wrap"><table><thead><tr><th>Measure</th><th>With battery</th><th>No battery</th><th>Change (kWh)</th></tr></thead><tbody>{rows.map(r=><tr key={r.label}><td>{r.label}</td><td>{fmt(r.withBattery,'kWh')}</td><td>{fmt(r.withoutBattery,'kWh')}</td><td>{signed(r.delta,'kWh')}</td></tr>)}</tbody></table></div>
 <p>Both plans use the selected demand and energy settings; scheduling may differ, and the battery may begin the day already charged. This is a simulated comparison, not a measured savings, emissions or financial-return claim.</p>
 </Card>
}
