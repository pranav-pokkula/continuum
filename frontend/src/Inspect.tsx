import React,{useEffect,useState} from 'react'
import {Check,Download,FileJson,Filter,Play,ShieldCheck,Upload} from 'lucide-react'
import {type Bundle,type Doctor,type Job,type Obs,originName,pretty,recorded,request,save,verify} from './data'

export function Badge({children}:{children:string}){return <span className={'badge '+children.toLowerCase().replace(/\W/g,'')}>{children}</span>}
export function Empty({children}:{children:React.ReactNode}){return <p className="empty">{children}</p>}
export function EventRows({events,onPick}:{events:Obs[],onPick:(e:Obs)=>void}){
 return events.length?<div className="table-scroll"><table><thead><tr><th>Check</th><th>Observation</th><th>Outcome</th></tr></thead><tbody>{events.map((e,i)=><tr key={i}><td><button className="text-button" onClick={()=>onPick(e)}>{e.check||'Event '+(i+1)}</button></td><td>{e.observed||'—'}</td><td><Badge>{e.verdict||'UNKNOWN'}</Badge></td></tr>)}</tbody></table></div>:<Empty>No observations match this selection.</Empty>
}
export function Raw({event}:{event:Obs|null}){return event?<section className="subpanel"><h3><FileJson size={17}/> Selected observation</h3><pre>{JSON.stringify(event,null,2)}</pre></section>:null}
export function Evidence({b}:{b:Bundle}){
 const [picked,pick]=useState<Obs|null>(null),[filter,setFilter]=useState('ALL'),[message,setMessage]=useState('')
 useEffect(()=>{pick(null);setMessage('')},[b])
 return <><div className="panel"><div className="panel-head"><div><div className="eyebrow">Acquisition</div><h2>{originName[b.report.classification]||b.report.classification}</h2></div>
 <button disabled={!b.manifest} onClick={async()=>{setMessage('Verifying…');try{await verify(b);setMessage('Verified all manifest entries.')}catch(e){setMessage(String(e))}}}><ShieldCheck size={16}/>Verify integrity</button></div>
 <p className="mono break">{b.metadata?.id||'No acquisition attached'}</p><p className="message" role="status">{message}</p>
 {b.metadata&&<><details><summary>Artifact hashes and environment</summary><pre>{JSON.stringify({environment:b.metadata.environment,binary_sha256:b.metadata.binary_sha256,manifest:b.manifest},null,2)}</pre></details>
 <h3>Reproduce</h3><pre>{b.metadata.reproduce}</pre></>}</div>
 <div className="panel"><div className="panel-head"><h2>Observation stream</h2><label className="inline"><Filter size={15}/><select aria-label="Filter observations" value={filter} onChange={e=>setFilter(e.target.value)}>{['ALL','PASS','FAIL','UNKNOWN'].map(x=><option key={x}>{x}</option>)}</select></label></div>
 <EventRows events={b.events.filter(e=>filter==='ALL'||e.verdict===filter)} onPick={pick}/><Raw event={picked}/></div></>
}
export function Matrix({b}:{b:Bundle}){
 const [outcome,setOutcome]=useState('ALL'),[component,setComponent]=useState('all'),[picked,pick]=useState<Obs|null>(null)
 const services=Object.keys(b.scenario.services)
 const product=services.reduce<Record<string,string>[]>((all,k)=>all.flatMap(v=>Object.keys(b.scenario.services[k].versions).map(x=>({...v,[k]:x}))),[{}])
 const rows=product.map(versions=>{
   const event=b.events.find(e=>e.check?.startsWith('matrix.')&&services.every(s=>String(e.versions?.[s])===versions[s]))
   return {versions,event,status:event?.verdict||'UNKNOWN'}
 })
 const shown=rows.filter(r=>(outcome==='ALL'||r.status===outcome)&&(component==='all'||services.some(s=>s+'='+r.versions[s]===component)))
 return <div className="panel"><div className="panel-head"><div><div className="eyebrow">Version combinations</div><h2>Communication contracts</h2></div><Badge>{rows.filter(r=>r.event).length+' / '+rows.length+' observed'}</Badge></div>
 <div className="filters"><label>Service version<select value={component} onChange={e=>setComponent(e.target.value)}><option value="all">All versions</option>{services.flatMap(s=>Object.keys(b.scenario.services[s].versions).map(v=><option key={s+v} value={s+'='+v}>{s} v{v}</option>))}</select></label><label>Outcome<select value={outcome} onChange={e=>setOutcome(e.target.value)}>{['ALL','PASS','FAIL','UNKNOWN'].map(x=><option key={x}>{x}</option>)}</select></label></div>
 <div className="table-scroll"><table><thead><tr>{services.map(s=><th key={s}>{s}</th>)}<th>Contract</th><th>Evidence</th></tr></thead><tbody>{shown.map((r,i)=><tr key={i}>{services.map(s=><td key={s}>v{r.versions[s]}</td>)}<td><Badge>{r.status}</Badge></td><td>{r.event?<button className="text-button" onClick={()=>pick(r.event!)}>{r.event.observed}</button>:'No measured combination'}</td></tr>)}</tbody></table></div><Raw event={picked}/></div>
}
export function Laboratory({b,doctor,onRun}:{b:Bundle,doctor:Doctor|null,onRun:()=>void}){
 const options=[...new Set(b.events.map(e=>e.branch).filter((s):s is string=>!!s))]
 const [branch,setBranch]=useState(options.includes('exposed_interruption')?'exposed_interruption':options[0]||''),[picked,pick]=useState<Obs|null>(null)
 const allowed=!recorded&&b.scenario.id==='industrial'&&doctor?.target_ready&&doctor.artifacts_ready
 const reason=recorded?'Static explorer · execution requires the local workstation.':b.scenario.id!=='industrial'?'This scenario has no native adapter.':!doctor?.target_ready?(doctor?.detail||'Checking target readiness…'):!doctor.artifacts_ready?'Build the versioned QNX executables first.':'The fixed suite runs all version and recovery branches.'
 return <><div className="panel"><div className="panel-head"><div><div className="eyebrow">Native adapter</div><h2>Industrial rehearsal suite</h2></div><button disabled={!allowed} onClick={onRun}><Play size={15}/>Run full suite</button></div><p>{reason}</p></div>
 <div className="panel"><div className="panel-head"><h2>Investigate a branch</h2>{options.length>0&&<label className="inline">Branch<select value={branch} onChange={e=>{setBranch(e.target.value);pick(null)}}>{options.map(x=><option key={x} value={x}>{pretty(x)}</option>)}</select></label>}</div>
 <EventRows events={b.events.filter(e=>branch?e.branch===branch:true)} onPick={pick}/><Raw event={picked}/></div></>
}
export function Studio({b}:{b:Bundle}){
 const [value,setValue]=useState(JSON.stringify(b.scenario,null,2)),[msg,setMsg]=useState('')
 async function validate(){try{const v=await request<{sha256:string}>('/api/validate',{method:'POST',headers:{'Content-Type':'application/json'},body:value});setMsg('Valid scenario · SHA-256 '+v.sha256)}catch(e){setMsg(String(e))}}
 return <div className="panel"><div className="panel-head"><h2>Scenario definition</h2><div className="buttons"><label className="file-button"><Upload size={15}/>Import JSON<input aria-label="Import scenario JSON" type="file" accept=".json,application/json" onChange={async e=>{const f=e.target.files?.[0];if(f){if(f.size>1048576){setMsg('Limit 1 MiB');return}setValue(await f.text());setMsg('Imported '+f.name)}}}/></label>
 <button onClick={()=>save('scenario.json',value)}><Download size={15}/>Export</button><button disabled={recorded} onClick={validate}><Check size={16}/>Validate</button></div></div>
 {recorded&&<p>Full schema validation is available in the local workstation.</p>}<textarea aria-label="Scenario JSON" spellCheck={false} value={value} onChange={e=>{setValue(e.target.value);setMsg('')}}/><p role="status" className="message break">{msg}</p></div>
}
export function JobsView({jobs,refresh,inspect}:{jobs:Job[],refresh:()=>void,inspect:(s:string,id:string)=>void}){
 const [selected,setSelected]=useState<Job|null>(null),[error,setError]=useState('')
 useEffect(()=>{if(!selected||recorded)return;let active=true;const read=()=>request<Job>('/api/experiments/'+selected.id).then(j=>{if(active)setSelected(j)}).catch(e=>{if(active)setError(String(e))});const id=setInterval(read,2000);return()=>{active=false;clearInterval(id)}},[selected?.id])
 return <div className="panel"><div className="panel-head"><h2>Native experiment history</h2>{!recorded&&<button onClick={refresh}>Refresh</button>}</div>
 {recorded?<Empty>Experiment execution and history are available in the local workstation.</Empty>:!jobs.length?<Empty>No native jobs have been started from this workstation.</Empty>:<div className="table-scroll"><table><thead><tr><th>Experiment</th><th>Scenario</th><th>Status</th><th>Control</th></tr></thead><tbody>{jobs.map(j=><tr key={j.id}><td><button className="text-button mono" onClick={()=>{request<Job>('/api/experiments/'+j.id).then(setSelected).catch(e=>setError(String(e)))}}>{j.id.slice(0,16)}</button></td><td>{j.scenario}</td><td>{j.status}</td><td>{j.status==='running'?<button onClick={()=>request('/api/experiments/'+j.id,{method:'DELETE'}).then(refresh).catch(e=>setError(String(e)))}>Cancel</button>:j.status==='completed'?<button onClick={()=>inspect(j.scenario,j.id)}>Open result</button>:'—'}</td></tr>)}</tbody></table></div>}
 {selected&&<div className="subpanel"><h3>Latest progress</h3><p>{selected.detail}</p><pre>{JSON.stringify(selected.events||[],null,2)}</pre></div>}<p role="status">{error}</p></div>
}
