// Presentation-only evidence, calculated from existing energy summary values.
const number = v => typeof v === 'number' && Number.isFinite(v);
export function impactRows(energy,baseline){
 const rows=[
  ['Backup energy', ['coal_kwh','grid_kwh']],
  ['Solar curtailment',['curtailed_kwh']],
  ['Unserved energy',['unserved_kwh']],
  ['Critical unserved energy',['critical_unserved_kwh']],
  ['Total demand',['demand_kwh']]
 ];
 const sum=(data,keys)=>keys.every(k=>number(data?.[k]))?keys.reduce((s,k)=>s+data[k],0):null;
 return rows.map(([label,keys])=>{
  const withBattery=sum(energy,keys),withoutBattery=sum(baseline,keys);
  return {label,withBattery,withoutBattery,delta:number(withBattery)&&number(withoutBattery)?withBattery-withoutBattery:null};
 });
}
