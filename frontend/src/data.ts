export const recorded = document.querySelector('meta[name=continuum-mode]')?.getAttribute('content') === 'static'
export type Dict = Record<string,string>
export type State = {versions:Dict, availability:Dict, communication:Dict, persistent:Dict, workload:Dict, history:string[], recovery:string[], fault_budget:number, identity:string}
export type Spec = {id:string,title:string,services:Record<string,{versions:Dict,role:string,depends_on:string[]}>,initial:string,desired:string,checks:Record<string,{contract:string,expected:string}>,assumptions:string[]}
export type Obs = {check?:string,branch?:string,seq?:number,verdict?:string,observed?:string,expected?:string,versions?:Record<string,number>,schema?:number,pids?:Record<string,number>}
export type Edge = {from:string,to:string,action:string,kind:string,outcome:string,check:string,verdict:string,reason:string,evidence:string[]}
export type Report = {id:string,verdict:string,classification:string,states:Record<string,State>,edges:Edge[],policy:Record<string,{action:string,rank:number,branches:{outcome:string,to:string}[]}>,normal_sequence:string[],blockers:string[],coverage:{explored_states:number,declared_states:number,total_edges:number,evidenced_edges:number,unexplored_states:string[]},assumptions:string[],counterexamples:unknown[],rejected_actions:unknown[],baselines:Dict,approved_recovery:string[]}
export type Bundle = {scenario:Spec,report:Report,metadata:null|{id:string,classification:string,binary_sha256:Dict,reproduce:string,environment:Record<string,unknown>,complete:boolean},events:Obs[],integrity:string,bundle:string,manifest:null|{files:Dict}}
export type Catalog = {scenarios:{id:string,title:string,default_bundle:string,bundles:{id:string,label:string,classification:string}[]}[]}
export type Doctor = {build_ready:boolean,target_ready:boolean,artifacts_ready:boolean,detail:string}
export type Job = {id:string,scenario:string,status:string,detail:string,created:number,updated:number,events?:Obs[],bundle_available?:boolean}
export const originName:Dict = {actual_native_qnx:'Recorded QNX execution',recorded_native:'Recorded QNX execution',actual_host:'Recorded host execution',synthetic_fixture:'Synthetic fixture',unavailable:'No observations'}
export const pretty=(s:string)=>s.replace(/[_-]+/g,' ')
export async function request<T>(url:string,init?:RequestInit):Promise<T>{
 const r=await fetch(url,{cache:'no-store',...init}); if(!r.ok){let msg=r.statusText;try {const b=await r.json(); msg=typeof b.detail==='string'?b.detail:JSON.stringify(b.detail??b)}catch{}throw new Error(msg||'Request failed')}return r.json() as Promise<T>
}
export const catalog=()=>request<Catalog>(recorded?'./data/catalog.json':'/api/catalog')
export const analysis=(s:string,b:string)=>request<Bundle>(recorded?'./data/'+s+'/'+b+'.json':'/api/scenarios/'+encodeURIComponent(s)+'/analysis?bundle='+encodeURIComponent(b))
export function save(name:string,data:unknown){const u=URL.createObjectURL(new Blob([typeof data==='string'?data:JSON.stringify(data,null,2)+'\n'],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(u),500)}
export async function verify(b:Bundle){
 if(!b.manifest)throw new Error('Choose an evidence bundle first.')
 if(!recorded){const fresh=await analysis(b.scenario.id,b.bundle);if(fresh.integrity!=='verified')throw new Error('Bundle integrity unavailable.');return}
 const base='./data/'+b.scenario.id+'/bundles/'+b.bundle+'/'
 const {files}=await request<{files:Dict}>(base+'manifest.json')
 if(JSON.stringify(files)!==JSON.stringify(b.manifest.files))throw new Error('Manifest differs from the exported analysis.')
 for(const [file,want] of Object.entries(files)){if(!/^[a-zA-Z0-9][\w.-]*$/.test(file))throw new Error('Invalid artifact name')
   const r=await fetch(base+file,{cache:'no-store'});if(!r.ok)throw new Error('Missing '+file)
   const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',await r.arrayBuffer()))
   if([...digest].map(n=>n.toString(16).padStart(2,'0')).join('')!==want)throw new Error('SHA-256 mismatch for '+file)
 }
}
