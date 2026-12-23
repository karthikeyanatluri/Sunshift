export class ApiError extends Error {
 constructor(message,status){super(message);this.name='ApiError';this.status=status}
}
let dataMode='historical';
export function selectDataMode(mode){dataMode=mode}
export function replayStorageKey(date){return 'sunshift-replay-'+(dataMode==='historical'?'':dataMode+':')+date}
export function replayHour(date){return dataMode==='current'?-1:Number(sessionStorage.getItem(replayStorageKey(date))??-1)}
export async function request(endpoint,date,payload,method='POST',revision){
 const url=new URL('/api/'+endpoint,window.location.origin);
 if(date)url.searchParams.set('date',date);
 if(dataMode!=='historical')url.searchParams.set('mode',dataMode);
 let response;
 try{response=await fetch(url,payload!==undefined&&payload!==null?{method,headers:{'Content-Type':'application/json',...(revision?{'If-Match':revision}:{})},body:JSON.stringify(payload),keepalive:endpoint==='replay/progress'}:{});}
 catch{throw new ApiError('Cannot reach the SunShift backend. Ensure the local FastAPI server is running.',0)}
 if(!response.ok){
  const raw=await response.text();let detail=raw;
  try{const parsed=JSON.parse(raw);if(typeof parsed.detail==='string')detail=parsed.detail}catch{}
  if(response.status===404)throw new ApiError('The SunShift API is not available at this address. Open the site served by the current FastAPI server, not an older frontend-only service.',404);
  throw new ApiError(detail||'Request failed. Please retry.',response.status);
 }
 try{return await response.json()}catch{throw new ApiError('Received a web page instead of API data. Check that the current SunShift backend is serving this address.',response.status)}
}
