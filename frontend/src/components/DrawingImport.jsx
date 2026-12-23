import React,{useEffect,useRef,useState} from 'react';
import {request} from '../api';

const MAX_BYTES=10*1024*1024;
function encodeBase64(bytes){let result='';for(let i=0;i<bytes.length;i+=8192)result+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(result)}
export function DrawingImport({buildings,onMerge}){
 const [fileName,setFileName]=useState(''),[preview,setPreview]=useState(''),[labels,setLabels]=useState([]),[selected,setSelected]=useState([]),[building,setBuilding]=useState(''),[floor,setFloor]=useState(''),[manual,setManual]=useState(''),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
 const seq=useRef(0);
 useEffect(()=>()=>{if(preview)URL.revokeObjectURL(preview)},[preview]);
 useEffect(()=>()=>{seq.current++},[]);
 async function load(file){
  if(!file)return;const token=++seq.current;setFileName(file.name);setLabels([]);setSelected([]);setManual('');setMessage('');setPreview('');setBusy(true);
  try{
   if(file.size>MAX_BYTES)throw new Error('Choose a file no larger than 10 MB.');
   const ext=file.name.toLowerCase().split('.').pop();let candidates=[],note='';
   if(ext==='svg'){
    const raw=await file.text();if(/<!DOCTYPE|<!ENTITY/i.test(raw))throw new Error('SVG document types and entities are not supported.');
    const doc=new DOMParser().parseFromString(raw,'image/svg+xml');if(doc.querySelector('parsererror')||doc.documentElement.localName!=='svg')throw new Error('Invalid SVG drawing.');
    const nodes=[...doc.getElementsByTagNameNS('http://www.w3.org/2000/svg','text')];candidates=nodes.map(n=>n.textContent.trim()).filter(t=>t&&t.length<=200).slice(0,300).map(text=>({text}));note=nodes.length>300?'Only the first 300 text labels are shown. ':'';
   }else if(ext==='pdf'){
    const pdf_base64=encodeBase64(new Uint8Array(await file.arrayBuffer()));const data=await request('building/drawing/extract',null,{pdf_base64});candidates=data.labels;note=(data.truncated?'Preview is limited to 30 pages and 300 short text labels. ':'')+(data.ocr_note||'')+' ';
   }else if(['png','jpg','jpeg','webp'].includes(ext)&&['image/png','image/jpeg','image/webp'].includes(file.type)){
    if(token!==seq.current)return;setPreview(URL.createObjectURL(file));const image_base64=encodeBase64(new Uint8Array(await file.arrayBuffer()));const data=await request('building/drawing/extract',null,{image_base64});candidates=data.labels;note=(data.ocr_note||'')+' ';
   }else throw new Error('Choose a PDF, SVG, PNG, JPG or WebP drawing.');
   if(token!==seq.current)return;setLabels(candidates);setMessage(note+(candidates.length?`${candidates.length} text labels found. Select only room names; verify spelling and floor yourself.`:'No selectable text found. Enter zone names manually if text is unavailable.'));
  }catch(e){if(token===seq.current)setMessage(e.status===405?'The running SunShift server is an older version. Restart it with start-sunshift.cmd and open the URL shown in its terminal. You can still enter room labels manually.':e.message)}finally{if(token===seq.current)setBusy(false)}
 }
 function toggle(i){setSelected(v=>v.includes(i)?v.filter(n=>n!==i):[...v,i])}
 function stage(){try{onMerge(building,floor,[...selected.map(i=>labels[i].text),...manual.split(/\r?\n/)]);setMessage('Selected zone labels added to the form. Review building records and save building settings.');setSelected([]);setManual('')}catch(e){setMessage(e.message)}}
 return <div className="panel drawing-import"><h2>Import a building drawing</h2><p>Local text extraction from PDF and SVG, and optional local OCR for images and scanned PDFs. Images are sent to the SunShift server for OCR. No drawings are saved or sent to third parties. Extracted text is unverified; no area, floor count, equipment or power is inferred.</p><label className="file-label">Choose drawing (PDF, SVG, PNG, JPG or WebP)<input type="file" accept=".pdf,.svg,.png,.jpg,.jpeg,.webp" onChange={e=>{load(e.target.files[0]);e.target.value=''}}/></label>{fileName&&<p className="subtle">Selected file: {fileName}</p>}{busy&&<p role="status">Reading drawing text...</p>}{preview&&<img className="drawing-preview" src={preview} alt="Uploaded building drawing for manual review"/>}{message&&<p role="status">{message}</p>}{labels.length>0&&<div className="drawing-labels" role="group" aria-label="Extracted text labels"><p>Select zone labels (unverified)</p>{labels.map((l,i)=><label className="drawing-label" key={i}><input type="checkbox" checked={selected.includes(i)} onChange={()=>toggle(i)}/><span>{l.text}{l.page&&<small> Page {l.page}</small>}</span></label>)}</div>}<div className="setup-grid"><label>Building name (existing or new)<input list="drawing-buildings" value={building} onChange={e=>setBuilding(e.target.value)} placeholder="e.g. Academic block"/><datalist id="drawing-buildings">{buildings.filter(b=>b.name).map(b=><option key={b.name} value={b.name}/>)}</datalist></label><label>Floor for these zones<input value={floor} onChange={e=>setFloor(e.target.value)} placeholder="e.g. Ground"/></label></div><label className="drawing-manual">Additional or corrected zone names (one per line)<textarea value={manual} onChange={e=>setManual(e.target.value)} rows={4} placeholder="e.g. Classroom 101"/></label><button disabled={busy||!building.trim()||!floor.trim()||(!selected.length&&!manual.trim())} onClick={stage}>Add reviewed zones</button></div>
}
