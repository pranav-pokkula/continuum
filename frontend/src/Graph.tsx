import React,{useEffect,useMemo,useState} from 'react'
import {ReactFlow,Background,Controls,Handle,Position,MarkerType,type Node,type Edge as FlowEdge} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Database, Boxes, GitBranch } from 'lucide-react'
import {type Bundle,pretty} from './data'
function GraphNode({data}:{data:{label:string;detail:string;tone:string}}){
 return <div className={'graph-node '+data.tone}><Handle type="target" position={Position.Left}/><strong>{pretty(data.label)}</strong><small>{data.detail}</small><Handle type="source" position={Position.Right}/></div>
}
const nodeTypes={step:GraphNode}
export function Graph({b,architecture=false}:{b:Bundle,architecture?:boolean}){
 const [selected,select]=useState(architecture?Object.keys(b.scenario.services)[0]:b.scenario.initial)
 useEffect(()=>select(architecture?Object.keys(b.scenario.services)[0]:b.scenario.initial),[b,architecture])
 const {nodes,edges}=useMemo(()=>{
   const nodes:Node[]=[], edges:FlowEdge[]=[]; const r=b.report
   if(architecture){
     const names=Object.keys(b.scenario.services),level:Record<string,number>={}
     const depth=(n:string,trail:string[]):number=>trail.includes(n)?0:Math.max(0,...b.scenario.services[n].depends_on.map(d=>1+depth(d,[...trail,n])))
     for(const n of names)level[n]=depth(n,[])
     const count:Record<number,number>={}
     for(const n of names){const entry=b.scenario.services[n],x=level[n],y=count[x]||0;count[x]=y+1
       nodes.push({id:n,type:'step',position:{x:x*250,y:y*110},data:{label:n,detail:'Versions '+Object.keys(entry.versions).join(' / '),tone:'active'}})
       for(const d of entry.depends_on)edges.push({id:n+'-'+d,source:d,target:n,label:'provides data',markerEnd:{type:MarkerType.ArrowClosed}})
     }
   }else{
     const start=b.scenario.initial,levels:Record<string,number>={[start]:0},queue=[start]
     for(let i=0;i<queue.length;i++){const n=queue[i];for(const e of r.edges.filter(e=>e.from===n)){if(e.to in r.states&&levels[e.to]===undefined){levels[e.to]=levels[n]+1;queue.push(e.to)}}}
     const used:Record<number,number>={}
     for(const [id,state] of Object.entries(r.states)){
       const x=levels[id]??0,y=used[x]||0;used[x]=y+1
       const winning=id in r.policy||id===b.scenario.desired||r.approved_recovery.includes(id)
       nodes.push({id,type:'step',position:{x:x*197,y:y*101},data:{label:id,detail:Object.values(state.versions).join(' / ')+' · '+(state.persistent.schema?'schema '+state.persistent.schema:'state '+state.identity.slice(0,5)),tone:winning?'active':'neutral'}})
     }
     for(const [i,e] of r.edges.entries()){
       if(!r.states[e.to])continue
       const color=e.verdict==='FAIL'?'#b64e35':r.policy[e.from]?.action===e.action?'#178273':'#8e9797'
       edges.push({id:String(i),source:e.from,target:e.to,type:'smoothstep',style:{stroke:color,strokeWidth:2,strokeDasharray:e.outcome==='normal'?undefined:'6 4'},markerEnd:{type:MarkerType.ArrowClosed,color}})
     }
   }
   return {nodes,edges}
 },[b,architecture])
 const state=b.report.states[selected],service=b.scenario.services[selected]
 return <><div className="graph-board"><ReactFlow key={b.scenario.id+architecture} nodes={nodes.map(n=>({...n,selected:n.id===selected}))} edges={edges} nodeTypes={nodeTypes} fitView fitViewOptions={{padding:.1,maxZoom:1.1}} minZoom={.18} nodesDraggable={false} nodesConnectable={false} onNodeClick={(_,n)=>select(n.id)}><Background gap={16}/><Controls showInteractive={false}/></ReactFlow></div>
 <div className="graph-detail"><label>{architecture?'Inspect service':'Inspect state'}<select value={selected} onChange={e=>select(e.target.value)}>{nodes.map(n=><option key={n.id} value={n.id}>{pretty(n.id)}</option>)}</select></label>
 {architecture&&service?<div><h3><Boxes size={16}/> {service.role}</h3><p>Artifacts · {Object.values(service.versions).join(', ')}</p><p>Depends on · {service.depends_on.join(', ')||'Independent provider'}</p></div>:state&&<div><h3><Database size={16}/> Persistent record</h3><p>{Object.entries(state.persistent).map(([k,v])=>pretty(k)+' = '+v).join(' · ')}</p><p><GitBranch size={14}/> {state.history.join(' → ')||'Initial state'} · Fault budget {state.fault_budget}</p><code>{state.identity}</code></div>}</div>
 {!architecture&&<div className="table-scroll"><table><thead><tr><th>Action</th><th>Outcome</th><th>Destination</th><th>Check</th></tr></thead><tbody>{b.report.edges.filter(e=>e.from===selected).map(e=><tr key={e.action+e.outcome}><td>{pretty(e.action)}</td><td>{pretty(e.outcome)}</td><td>{pretty(e.to||'unexplored')}</td><td>{e.verdict}</td></tr>)}</tbody></table></div>}</>
}
