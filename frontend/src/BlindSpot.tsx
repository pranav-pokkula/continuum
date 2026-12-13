import React, {useEffect, useState} from 'react'
import {Download, GitBranch, ShieldCheck} from 'lucide-react'
import {recorded, request, save} from './data'

type Check = {result: string, detail: string}
type Mode = {id: string, name: string, explanation: string, cost: number, verdict: string,
  policy: string[], certificate?: Record<string, unknown>, checks?: {original: Check, damaged: Check}}
type Trial = {check: string, boundary: string, action: string, client_errno: number, hidden_count: number,
  final_count: number, verdict: string, diagnostic: string}
type Lab = {modes: Mode[], native: null | {target: string, trials: Trial[], sha256: string, shared: boolean},
  scope: string, search: string, checker: string}

const labels: Record<string, string> = {before: 'Before the increment', after: 'After the increment'}
const actions: Record<string, string> = {retry: 'Retry', skip: 'Skip', diagnose: 'Inspect then act', receipt: 'Replay operation ID'}

export function BlindSpot(){
  const [lab, setLab] = useState<Lab|null>(null), [mode, setMode] = useState('base')
  const [error, setError] = useState(''), [result, setResult] = useState<Check|null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(()=>{
    let active = true
    request<Lab>(recorded?'./data/research/counter.json':'/api/research/counter')
      .then(data=>{if(active)setLab(data)}).catch(e=>{if(active)setError(String(e))})
    return ()=>{active=false}
  },[])
  if(error) return <div role="alert" className="error">{error}</div>
  if(!lab) return <p role="status">Loading the counter experiment…</p>
  const selected = lab.modes.find(m=>m.id===mode)!
  const native = lab.native
  async function check(damaged: boolean){
    if(!selected.checks) return
    setBusy(true)
    try {
      const key = damaged?'damaged':'original'
      const answer = recorded ? selected.checks[key] : await request<Check>('/api/research/counter/check/'+mode+'/'+key,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(selected.certificate)})
      setResult(answer)
    } catch(e){setResult({result:'INCONCLUSIVE',detail:String(e)})}
    finally {setBusy(false)}
  }
  return <div className="sections">
    <section className="panel blind-hero">
      <div className="panel-head"><div className="eyebrow"><GitBranch size={15}/>Counter experiment</div><span className="source">{native?'Recorded '+native.target:'Model only'}</span></div>
      <h2>Did the increment happen?</h2>
      <p>The caller asks for one increment. The writer exits before replying. Recovery has to leave the counter at exactly one.</p>
      <div className="history-pair">{Object.entries(labels).map(([key,name])=>{
        const row=native?.trials.find(t=>t.boundary===key && t.action==='retry')
        return <article key={key}><h3>{name}</h3><div><span>Caller observation</span><strong>{row?'MsgSend failed · errno '+row.client_errno:'Reply missing (modeled)'}</strong></div>
          <div><span>Hidden counter</span><strong>{row?row.hidden_count:key==='before'?0:1}</strong></div></article>
      })}</div>
      {native && <p className="observation">{native.shared?'Both histories returned the same error.':'The client observations differed in this acquisition.'}</p>}
    </section>
    <section className="panel" id="intervention"><div className="panel-head"><h2>Choose a recovery policy</h2>
      <span className={'badge '+selected.verdict.toLowerCase()}>{selected.verdict}</span></div>
      <div className="buttons mode-buttons" role="group" aria-label="Intervention">{lab.modes.map(m=><button key={m.id} disabled={busy}
        aria-pressed={mode===m.id} onClick={()=>{setMode(m.id);setResult(null)}}>{m.name}</button>)}</div>
      <p>{selected.explanation}</p><div className="metric-line"><span>Catalog cost</span><b>{selected.cost} units</b></div>
      {selected.policy.length>0&&<ol className="policy-lines">{selected.policy.map(text=><li key={text}>{text}</li>)}</ol>}
      <small>{lab.search}</small>
    </section>
    <section className="panel" id="counter-trials"><h2>Native retest</h2>
      {native?<><div className="table-scroll"><table><thead><tr><th>Recovery action</th><th>Interruption</th><th>Readout</th><th>Final count</th><th>Contract</th></tr></thead>
        <tbody>{native.trials.filter(t=>mode==='base'?['skip','retry'].includes(t.action):t.action===(mode==='diagnosis'?'diagnose':'receipt')).map(r=>
          <tr key={r.check}><td>{actions[r.action]}</td><td>{labels[r.boundary]}</td><td>{r.diagnostic}</td><td>{r.final_count}</td><td><span className={'badge '+r.verdict.toLowerCase()}>{r.verdict}</span></td></tr>)}</tbody></table></div>
        <details><summary>Acquisition identity and raw trials</summary><p>Manifest SHA-256</p><code>{native.sha256}</code><pre>{JSON.stringify(native.trials,null,2)}</pre></details></>
        :<p>Awaiting a complete, verified QNX counter acquisition.</p>}
    </section>
    {selected.certificate && <section className="panel" id="proof"><div className="panel-head"><h2><ShieldCheck size={19}/> Independent checker</h2>
      <button onClick={()=>save('counter-'+selected.id+'-certificate.json',selected.certificate)}><Download size={14}/>Export certificate</button></div>
      <p>Check the supplied policy, then remove a required witness entry and inspect the rejection.</p>
      <div className="buttons"><button disabled={busy} onClick={()=>check(false)}>{recorded?'Show recorded check':'Verify policy'}</button>
      <button disabled={busy} onClick={()=>check(true)}>{recorded?'Show recorded rejection':'Check damaged certificate'}</button></div>
      {result&&<p role="status"><strong>{result.result}</strong> · {result.detail}</p>}
      <details><summary>Reproduce the check</summary><pre>{lab.checker.replace('{mode}',mode)}</pre></details>
    </section>}
    <p>{lab.scope}</p>
  </div>
}
