import React,{useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {Activity,ArrowDownRight,ArrowRight,BookOpen,Boxes,Check,ChevronRight,CircleCheck,ClipboardList,Database,Download,FileJson,FlaskConical,GitBranch,Layers3,LayoutDashboard,ListChecks,Menu,Network,PanelLeftClose,Route,Rows3,ScanLine,Server,ShieldCheck,SquareTerminal,Workflow,X} from 'lucide-react'
import {analysis,catalog,originName,pretty,recorded,request,save,type Bundle,type Catalog,type Doctor,type Job} from './data'
import {Badge,Empty,Evidence,JobsView,Laboratory,Matrix,Studio} from './Inspect'
import {Graph} from './Graph'
import {BlindSpot} from './BlindSpot'
import {Guide,Passport,guideSteps,validPassport} from './Passport'
import './style.css'

const nav = [
 ['Mission control', LayoutDashboard], ['Architecture', Network], ['Compatibility', Rows3], ['Evolution', GitBranch],
 ['Recovery blind spot', ScanLine], ['Recovery lab', FlaskConical], ['Experiments', SquareTerminal], ['Evidence', Database], ['Scenario studio', FileJson], ['Release report', ClipboardList], ['Release Passport', ShieldCheck], ['Guided review', BookOpen],
] as const
type Tab=typeof nav[number][0]
const descriptions:Record<Tab,string>={
 'Guided review':'First-time walkthrough', 'Release Passport':'Portable verification record', 'Mission control':'Release overview',Architecture:'Service topology',Compatibility:'Version matrix',Evolution:'State and transition explorer',
 'Recovery blind spot':'Recovery under partial observation','Recovery lab':'Interruption and recovery',Experiments:'Experiment console',Evidence:'Acquisition records','Scenario studio':'Declarative workloads','Release report':'Decision and supporting observations',
}
function Brand(){return <div className="brand"><span className="brand-mark"><Workflow size={24} strokeWidth={2.1}/></span><div>CONTINUUM<small>Release workstation</small></div></div>}
function Mission({b,go}:{b:Bundle,go:(t:Tab)=>void}){
 const r=b.report,c=r.coverage,winning=r.verdict==='PASS',fails=b.events.filter(e=>e.verdict==='FAIL')
 const fault=r.edges.find(e=>e.outcome!=='normal'&&r.policy[e.from]?.action===e.action)
 const verdictText=winning?'Recoverable route found':r.verdict==='FAIL'?'No acceptable route':'More evidence required'
 const sequence=r.normal_sequence
 return <><div className="mission-grid">
 <section className="decision"><div className="panel-head"><span className="eyebrow"><Route size={15}/>Release decision</span><span className="hero-badge">{r.verdict}</span></div>
 <h2>{verdictText}</h2><p>{winning?'The normal path reaches the desired release. Each required interruption has an accepted continuation in this model.':r.blockers[0]||'Attach matching observations to evaluate the declared release branches.'}</p>
 <div className="decision-path"><div><small>Initial release</small><strong>{Object.values(r.states[b.scenario.initial].versions).map(x=>'v'+x).join(' · ')}</strong></div><span className="path-rule"/><ArrowRight size={17}/><div><small>Desired release</small><strong>{Object.values(r.states[b.scenario.desired].versions).map(x=>'v'+x).join(' · ')}</strong></div></div>
 <div className="buttons"><button className="hero-button" onClick={()=>go('Evolution')}>Explore policy <ArrowRight size={16}/></button><button className="hero-guide" onClick={()=>go('Guided review')}>Guided review</button></div> <button className="hero-button" onClick={()=>go('Recovery blind spot')}>Investigate a lost reply <ArrowRight size={16}/></button></section>
 <section className="panel coverage"><div className="eyebrow"><ScanLine size={15}/>Model coverage</div><h2>{c.evidenced_edges}<small> / {c.total_edges}</small></h2><p>transitions with conclusive observations</p>
 <div className="segments" aria-hidden>{Array.from({length:Math.min(c.total_edges,32)},(_,i)=><i key={i} className={i<c.evidenced_edges?'filled':''}/>)}</div>
 <div className="metric-line"><span>States explored</span><b>{c.explored_states} / {c.declared_states}</b></div><div className="metric-line"><span>Observed contract failures</span><b>{fails.length}</b></div><button className="text-button" onClick={()=>go('Evidence')}>Inspect evidence <ChevronRight size={15}/></button></section></div>
 <section className="panel"><div className="panel-head"><div><div className="eyebrow"><GitBranch size={14}/>Verified policy</div><h2>Upgrade sequence</h2></div><button onClick={()=>go('Release report')}>View report <ArrowRight size={15}/></button></div>
 {sequence.length?<ol className="sequence">{sequence.map((id,i)=><li key={id+i}><span className="step-symbol">{id.includes('snapshot')?<Database size={16}/>:id.includes('migrat')?<Layers3 size={16}/>:<Boxes size={16}/>}</span><span className="step-number">{String(i+1).padStart(2,'0')}</span><strong>{pretty(id)}</strong></li>)}</ol>:<Empty>No verified normal sequence is available.</Empty>}
 {fault&&<div className="branch-banner"><ArrowDownRight size={18}/><span>On <b>{pretty(fault.outcome)}</b>, continue from <b>{pretty(fault.to)}</b>.</span><button className="text-button" onClick={()=>go('Recovery lab')}>Inspect recovery <ArrowRight size={14}/></button></div>}</section>
 <div className="lower-grid"><section className="panel"><div className="panel-head"><div><div className="eyebrow"><Activity size={14}/>Contract observations</div><h2>Failure counterexamples</h2></div></div>
 {r.counterexamples.length?r.counterexamples.slice(0,3).map((v,i)=>{const q=v as Record<string,unknown>;return <button key={i} className="finding" onClick={()=>go('Release report')}><span className="failure-icon">!</span><span><strong>{pretty(String(q.check||q.action||'Required branch'))}</strong><small>{String(q.observed||q.reason||'Inspect the observed action sequence')}</small></span><ChevronRight size={16}/></button>}):<Empty>No counterexamples in this evidence set.</Empty>}</section>
 <section className="panel"><div className="eyebrow"><Server size={14}/>Execution record</div><h2>{originName[r.classification]||r.classification}</h2><div className="metric-line"><span>Observations</span><b>{b.events.length}</b></div><div className="metric-line"><span>Artifact integrity</span><b>{b.integrity}</b></div><div className="metric-line"><span>Acquisition ID</span><b className="mono">{b.metadata?.id.slice(0,15)||'Unavailable'}</b></div></section></div></>
}
function DecisionReport({b}:{b:Bundle}){
 const r=b.report
 return <><section className="panel"><div className="panel-head"><div><div className="eyebrow">Release decision</div><h2>{b.scenario.title}</h2></div><button onClick={()=>save(b.scenario.id+'-release.json',r)}><Download size={15}/>Export report</button></div><Badge>{r.verdict}</Badge> <span className="muted">{originName[r.classification]}</span><h3>Normal sequence</h3><p>{r.normal_sequence.map(pretty).join(' → ')||'No verified route'}</p><h3>Conditional policy</h3><div className="table-scroll"><table><thead><tr><th>State</th><th>Action</th><th>Continuations</th></tr></thead><tbody>{Object.entries(r.policy).map(([id,v])=><tr key={id}><td>{pretty(id)}</td><td>{pretty(v.action)}</td><td>{v.branches.map(x=>pretty(x.outcome)+' → '+pretty(x.to)).join(' / ')}</td></tr>)}</tbody></table></div>
 <h3>Model assumptions</h3><ul>{r.assumptions.map(s=><li key={s}>{s}</li>)}</ul></section><section className="panel"><h2>Rejected choices and counterexamples</h2>{r.blockers.map(x=><p key={x}>{x}</p>)}<details><summary>Inspect evidence references and reproduction steps</summary><pre>{JSON.stringify(r.counterexamples,null,2)}</pre></details><h3>Baseline decisions</h3>{Object.entries(r.baselines).map(([k,v])=><div key={k} className="metric-line"><span>{pretty(k)}</span><Badge>{v}</Badge></div>)}</section></>
}
function App(){
 const params=new URLSearchParams(window.location.search)
 const [caseKey,setCaseKey]=useState<string>(validPassport(params.get('case')))
 const [guideStep,setGuideStep]=useState<number|null>(null)
 const [tab,setTab]=useState<Tab>(params.get('view')==='passport'?'Release Passport':params.get('view')==='mission'?'Mission control':'Guided review'),[collapsed,setCollapsed]=useState(false),[catalogue,setCatalogue]=useState<Catalog|null>(null)
 const [sid,setSid]=useState(''),[key,setKey]=useState(''),[b,setB]=useState<Bundle|null>(null),[error,setError]=useState(''),[doctor,setDoctor]=useState<Doctor|null>(null),[jobs,setJobs]=useState<Job[]>([])
 const row=catalogue?.scenarios.find(s=>s.id===sid)
 useEffect(()=>{catalog().then(c=>{setCatalogue(c);setSid(c.scenarios[0].id);setKey(c.scenarios[0].default_bundle)}).catch(e=>setError(String(e)))},[])
 useEffect(()=>{if(!sid||!key)return;let active=true;setB(null);setError('');analysis(sid,key).then(v=>{if(active)setB(v)}).catch(e=>{if(active)setError(String(e))});return()=>{active=false}},[sid,key])
 const refresh=()=>{if(!recorded)request<Job[]>('/api/experiments').then(setJobs).catch(e=>setError(String(e)))}
 useEffect(()=>{if(recorded)return;let active=true
   const probe=()=>request<Doctor>('/api/doctor').then(s=>{if(active)setDoctor(s)}).catch(()=>{if(active)setDoctor({build_ready:false,target_ready:false,artifacts_ready:false,detail:'Readiness service unavailable'})})
   probe();const timer=setInterval(probe,30000);return()=>{active=false;clearInterval(timer)}},[])
 useEffect(()=>{if(!recorded){refresh();if(tab==='Experiments'){const timer=setInterval(refresh,2500);return()=>clearInterval(timer)}}},[tab])
 const open=(t:Tab)=>{setTab(t);setGuideStep(null);setError('');window.scrollTo(0,0)}
 const guide=(view:string,step:number)=>{
   if(view==='Recovery lab'||view==='Evidence'){setSid('industrial');setKey('qnx-industrial')}
   if(view==='Release Passport')setCaseKey('industrial')
   open(view as Tab);setGuideStep(step)
 }
 const standalone = tab==='Recovery blind spot'||tab==='Release Passport'||tab==='Guided review'
 const run=async()=>{try{await request('/api/experiments',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scenario:sid})});open('Experiments');refresh()}catch(e){setError(String(e))}}
 const choices=[...(row?.bundles||[]),...jobs.filter(j=>j.status==='completed'&&j.scenario===sid).map(j=>({id:j.id,label:'Recorded QNX · '+j.id.slice(4,12)}))]
 return <div className={'workspace '+(collapsed?'compact':'')}><aside><Brand/><div className="side-inner">{nav.map(([name,Icon],i)=><React.Fragment key={name}>{(i===0||i===4)&&<div className="nav-label">{i===0?'Workspace':'Verification'}</div>}<button className={'nav-link '+(tab===name?'current':'')} aria-label={name} aria-current={tab===name?'page':undefined} onClick={()=>open(name)}><Icon size={17}/><span>{name}</span></button></React.Fragment>)}</div>
 <a className="tutorial-link" href={recorded?"./docs/codelab/":"/docs/codelab/"}><BookOpen size={16}/><span>Codelab</span></a><div className="side-foot"><span className={'lamp '+(doctor?.target_ready?'on':'')}/><div>{recorded?'Recorded explorer':doctor?.target_ready?'QNX target connected':'QNX target offline'}<small>{recorded?'Read-only package':'Local workstation'}</small></div></div></aside><main>
 <header><div className="crumb"><button aria-label="Toggle sidebar" onClick={()=>setCollapsed(!collapsed)}><Menu size={17}/></button><span>Workspace</span><ChevronRight size={14}/><strong>{tab}</strong></div><span className="mode"><span className="lamp on"/>{recorded?'Read-only':'Local session'}</span></header>
 <div className="body"><div className="context"><div><div className="eyebrow">{descriptions[tab]}</div><h1>{tab}</h1></div>{!standalone&&<div className="pickers"><label>Workload<select aria-label="Workload" value={sid} onChange={e=>{const s=catalogue!.scenarios.find(x=>x.id===e.target.value)!;setSid(s.id);setKey(s.default_bundle)}}>{catalogue?.scenarios.map(s=><option key={s.id} value={s.id}>{s.title}</option>)}</select></label><label>Evidence source<select aria-label="Evidence source" value={key} onChange={e=>setKey(e.target.value)}>{choices.map(s=><option key={s.id} value={s.id}>{s.label}</option>)}</select></label></div>}</div>
 {guideStep!==null&&<div className="guide-rail"><span>Guided review · {guideStep+1} of {guideSteps.length}</span><div className="buttons"><button onClick={()=>open('Guided review')}>All steps</button><button onClick={()=>guideStep+1<guideSteps.length?guide(guideSteps[guideStep+1][2],guideStep+1):open('Guided review')}>{guideStep+1<guideSteps.length?'Next step':'Finish review'} <ArrowRight size={14}/></button></div></div>}
 {tab==='Guided review'&&<Guide go={guide}/>}
 {tab==='Release Passport'&&<Passport selected={caseKey} change={setCaseKey}/>}
 {error&&<div role="alert" className="error">{error}</div>}{tab==='Recovery blind spot'&&<BlindSpot/>}{!standalone&&!b&&!error&&<p role="status">Loading release observations…</p>}
 {!standalone&&b&&<div className="sections" key={sid+key}>{tab==='Mission control'&&<Mission b={b} go={open}/>}
 {(tab==='Architecture'||tab==='Evolution')&&<section className="panel"><div className="panel-head"><div><div className="eyebrow">{b.scenario.title}</div><h2>{tab==='Architecture'?'Service relationships':'Release state graph'}</h2></div><span className="source">{originName[b.report.classification]}</span></div><Graph key={tab} b={b} architecture={tab==='Architecture'}/></section>}
 {tab==='Compatibility'&&<Matrix b={b}/>} {tab==='Recovery lab'&&<Laboratory b={b} doctor={doctor} onRun={run}/>}
 {tab==='Evidence'&&<Evidence b={b}/>} {tab==='Scenario studio'&&<Studio b={b}/>} {tab==='Release report'&&<DecisionReport b={b}/>}
 {tab==='Experiments'&&<JobsView jobs={jobs} refresh={refresh} inspect={(s,id)=>{setSid(s);setKey(id);open('Evidence')}}/>}</div>}
 </div></main></div>
}
createRoot(document.getElementById('root')!).render(<App/>)
