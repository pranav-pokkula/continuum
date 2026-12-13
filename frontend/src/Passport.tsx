import React, { useEffect, useState } from 'react'
import { ArrowRight, BookOpen, CheckCircle2, ChevronRight, CircleAlert, Download, ExternalLink, FileCheck2, FileSearch, GitBranch, ListChecks } from 'lucide-react'
import { recorded, request, save } from './data'

type ObjectMap = Record<string, unknown>
type PassportDocument = {
  schema_version: string, passport_id: string, kind: string, release_id: string, model_sha256: string,
  source_revision: unknown, verdict: string, approved: boolean,
  evidence: ObjectMap, recovery: ObjectMap, certificate: ObjectMap,
  conditions: {verified: unknown, unresolved: unknown, limitations: unknown}
}
type Observations = {metadata: ObjectMap|null, events: ObjectMap[]}
const cases = [
  ['industrial', 'Industrial release'], ['counter', 'Counter with inspection'],
  ['industrial-pair', 'Industrial schema inspection'], ['git-pick', 'Git conflict recovery'],
  ['counter-blind', 'Counter without intervention'], ['industrial-unobserved', 'Industrial release without evidence']
] as const
export const validPassport = (value:string|null) => cases.find(([key])=>key===value)?.[0] ?? 'industrial'
const base = (key:string) => (recorded ? './data/passports/' : '/api/passports/') + key + '/'
const text = (value: unknown) => typeof value === 'string' ? value : JSON.stringify(value, null, 2)
const readable = (value: unknown) => String(value ?? '').replaceAll('_', ' ')
type Section = 'Conditions' | 'Recovery policy' | 'Evidence'

function Structured({value, empty}: {value:unknown,empty:string}) {
  if (value == null || (typeof value === 'object' && !Object.keys(value).length)) return <p className="empty">{empty}</p>
  if (Array.isArray(value) && value.every(x => typeof x === 'string')) return <ul className="verifications">{value.map((item,i)=><li key={i}>{item}</li>)}</ul>
  if (typeof value === 'string') return <p>{value}</p>
  return <pre className="passport-code">{text(value)}</pre>
}

function Findings({findings, inspect}: {findings:unknown, inspect:(line:number)=>void}) {
  if (!Array.isArray(findings) || !findings.length) return <p>No counterexample recorded under this model.</p>
  return <div className="passport-findings">{findings.map((entry,i)=>{
    if (entry.shared_observation) return <article key={i}><strong>Observation-equivalent histories</strong>
      <p>{entry.members.join(' / ')} share <code>{entry.shared_observation}</code>.</p>
      {entry.available_actions.map((action:{action:string,proof:{verdict:string,check:string,lines:number[]}[]})=>{
        const failed=action.proof.find(x=>x.verdict==='FAIL')
        return failed?<button key={action.action} className="text-button" onClick={()=>inspect(failed.lines[0])}>{action.action} fails at {failed.check} <ArrowRight size={13}/></button>:null
      })}</article>
    const ref = entry.evidence?.[0] as string|undefined
    const line=Number(ref?.split('#').pop())
    return <article key={i}><strong>{readable(entry.action)} · {readable(entry.observed)}</strong>
      <p>{entry.expected}</p>{line>0&&<button className="text-button" onClick={()=>inspect(line)}>Inspect recorded event {line} <ArrowRight size={13}/></button>}</article>
  })}</div>
}

function Policy({policy}:{policy:unknown}){
  if (!policy || typeof policy!=='object' || !Object.keys(policy).length) return <p>No policy was approved for this case.</p>
  return <div className="table-scroll"><table><thead><tr><th>State or belief</th><th>Choice</th><th>Continuation</th></tr></thead><tbody>
    {Object.entries(policy).map(([name, step])=>{
      const branches=Array.isArray(step.branches)?step.branches.map((b:{outcome:string,to:string})=>[b.outcome,b.to]):Object.entries(step.branches)
      return <tr key={name}><td>{readable(name)}</td><td>{step.action?readable(step.action):'Goal reached'}</td><td>{branches.map(([out,to]:string[])=>readable(out)+' → '+readable(to)).join(' / ')||'—'}</td></tr>
    })}</tbody></table></div>
}

export function Passport({selected, change}: {selected:string,change:(key:string)=>void}){
  const [document, setDocument] = useState<PassportDocument|null>(null)
  const [obs, setObs] = useState<Observations|null>(null)
  const [section,setSection] = useState<Section>('Conditions')
  const [failure,setFailure] = useState('')
  const [check,setCheck] = useState('')
  useEffect(()=>{
    let active=true
    setDocument(null);setObs(null);setFailure('');setCheck('')
    Promise.all([request<PassportDocument>(base(selected)+'passport.json'),
                 request<Observations>(base(selected)+'evidence.json')])
      .then(([doc,events])=>{if(active){setDocument(doc);setObs(events)}})
      .catch(e=>{if(active)setFailure(String(e))})
    return ()=>{active=false}
  },[selected])
  const d=document, mode = d?.evidence.origin
  const originLabels: Record<string,string> = {actual_native_qnx:'Recorded QNX execution',recorded_native:'Recorded QNX execution',actual_host:'Recorded host execution',synthetic_fixture:'Synthetic fixture',unavailable:'No observations'}
  return <div className="sections passport-view">
    <div className="passport-toolbar"><label>Review case<select aria-label="Passport case" value={selected}
      onChange={e=>change(e.target.value)}>{cases.map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label>
      {d&&<div className="buttons"><button onClick={()=>save(selected+'-passport.json',d)}><Download size={14}/>Download JSON</button>
        <a className="button-link" href={base(selected)+'index.html'} target="_blank" rel="noreferrer">Open report <ExternalLink size={13}/></a></div>}
    </div>
    {failure?<div role="alert" className="error">{failure}</div>:!d?<p role="status">Loading the release passport…</p>:<>
    <section className={'passport-summary '+(d.approved?'approved':'blocked')}>
      <div><span className="eyebrow"><FileCheck2 size={16}/>{d.kind==='challenge'?'Recovery challenge':'Release model'}</span>
        <h2>{cases.find(([key])=>key===selected)?.[1]}</h2>
        <p>{d.approved?'The gate approved the policy within the recorded conditions.':
          d.verdict==='FAIL'?'The declared model contains a failing recovery obligation.':'The gate needs additional verification before approval.'}</p>
        <code title={d.passport_id}>{d.passport_id}</code></div>
      <div className="passport-seal">{d.approved?<CheckCircle2 size={24}/>:<CircleAlert size={24}/>}<strong>{d.verdict}</strong><small>{d.approved?'Gate approved':'Gate blocked'}</small></div>
    </section>
    <div className="passport-facts"><div><small>Release identity</small><strong>{d.release_id}</strong></div>
      <div><small>Observation origin</small><strong>{originLabels[String(mode)]||'Unavailable'}</strong></div>
      <div><small>Certificate check</small><strong>{readable(d.certificate.status)||'Unavailable'}</strong></div>
      <div><small>Model SHA-256</small><strong className="mono" title={d.model_sha256}>{d.model_sha256.slice(0,14)}…</strong></div></div>
    <section className="panel"><div className="passport-tabs" role="group" aria-label="Passport details">
      {(['Conditions','Recovery policy','Evidence'] as Section[]).map((label,i)=>{
        const Icon=[ListChecks,GitBranch,FileSearch][i]
        return <button key={label} aria-pressed={section===label} onClick={()=>setSection(label)}><Icon size={15}/>{label}</button>
      })}</div>
      {section==='Conditions'?<div className="passport-body">
        <h3>Verified conditions</h3><Structured value={d.conditions.verified} empty="No conditions were verified for this case."/>
        <h3>Unresolved conditions</h3><Structured value={d.conditions.unresolved} empty="No unresolved conditions reported within this model."/>
        <h3>Limits of the decision</h3><Structured value={d.conditions.limitations} empty="See the declared failure model in the machine-readable passport."/>
        <details><summary>Model and source identity</summary><pre>{text({release:d.release_id,model_sha256:d.model_sha256,source_revision:d.source_revision,schema:d.schema_version})}</pre></details>
      </div>:section==='Recovery policy'?<div className="passport-body">
        <h3>Recovery findings</h3><Findings findings={d.recovery.findings} inspect={line=>{setCheck(String(line-1));setSection('Evidence')}}/>
        <h3>Selected policy</h3><Policy policy={d.recovery.policy}/>
        {d.kind==='challenge'&&<details><summary>Blind spot and interventions</summary><pre>{text({blind_spot:d.recovery.blind_spot,interventions:d.recovery.interventions})}</pre></details>}
        <details><summary>Independent certificate check</summary><pre>{text(d.certificate.check??d.certificate)}</pre></details>
      </div>:<div className="passport-body"><h3>Recorded observations</h3>
        {obs?.events.length?<><p>{obs.events.length} original events from the sealed acquisition. Select an event to read its measured fields.</p>
        <label>Event<select aria-label="Passport evidence event" value={check} onChange={e=>setCheck(e.target.value)}><option value="">Choose a check</option>
          {obs.events.map((e,i)=><option key={i} value={String(i)}>{i+1} · {String(e.check ?? 'Event')}</option>)}</select></label>
        {check!==''&&<pre aria-label="Raw observation">{text(obs.events[Number(check)])}</pre>}</>:<p>No observed events are attached. The evidence coverage is unresolved.</p>}
        <details><summary>Acquisition and binary identities</summary><pre>{text(obs?.metadata??d.evidence)}</pre></details></div>}
    </section></>}
  </div>
}

const steps = [
  ['Read the release gate','Inspect what passed, which evidence was used and where the model stops.','Release Passport'],
  ['Try a lost acknowledgment','Compare retry and skip across two QNX histories. Then inspect the counter or replay an operation ID.','Recovery blind spot'],
  ['Investigate a failed rollback','Compare the old reader with schema 2 against its restored legacy state.','Recovery lab'],
  ['Inspect a measured event','Filter the observations, open a failing row and verify the artifact manifest.','Evidence']
]

export function Guide({go}:{go:(view:string,step:number)=>void}){
  return <div className="sections"><section className="panel"><div className="eyebrow"><BookOpen size={15}/>Recorded QNX walkthrough</div>
    <h2>Follow a release decision</h2><p>Start with a checked release, inspect a decision that fails without more information, and follow the result back to its measurements.</p>
    <ol className="review-stops">{steps.map(([title,summary,view],i)=><li key={view}><span>{i+1}</span><button onClick={()=>go(view,i)}><strong>{title}</strong><small>{summary}</small><ChevronRight size={17}/></button></li>)}</ol>
    <p>In the Passport case selector, choose Industrial schema inspection to see how the observed schema determines which executable to activate. Choose Git conflict recovery for the external application experiment.</p>
    <a href="https://youtu.be/-sRhJjBfKG8" className="text-button">Watch the narrated demonstration (2:49) <ArrowRight size={14}/></a>
    <a href="https://youtu.be/Lz0pHefKGjU" className="text-button">Caption-only version <ArrowRight size={14}/></a>
    <p>Created by Pranav Pokkula. <a href="https://github.com/pranav-pokkula/continuum/blob/main/AI_ASSISTANCE.md">Project attribution</a></p>
    <a href="https://github.com/pranav-pokkula/continuum" className="text-button">Browse the source repository <ArrowRight size={14}/></a>
    <a href="./docs/codelab/index.html#contract" className="text-button">Run your first Recovery Contract gate <ArrowRight size={14}/></a>
    <a href="./docs/codelab/counter.html" className="text-button">Work through the interactive codelab <ArrowRight size={14}/></a></section></div>
}
export const guideSteps=steps
