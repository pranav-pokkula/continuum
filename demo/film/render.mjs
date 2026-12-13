// node demo/film/render.mjs <exported static explorer> <new output directory>
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import {createRequire} from 'node:module';
import {spawn,spawnSync} from 'node:child_process';
import {once} from 'node:events';
const require=createRequire(path.resolve('frontend/package.json'));
const {chromium}=require('playwright');
const [site,output]=process.argv.slice(2), dir=path.resolve(output);
fs.mkdirSync(dir);
const story=JSON.parse(fs.readFileSync('demo/film/story.json'));
const ts=t=>new Date(t*1000).toISOString().slice(11,23);
fs.writeFileSync(path.join(dir,'captions.vtt'),'WEBVTT\n\n'+story.map(([a,b,c])=>ts(a)+' --> '+ts(b)+'\n'+c+'\n').join('\n'));
const cert='evidence/certificates/counter-diagnosis.json', bad=path.join(dir,'omitted-branch.json');
const candidate=JSON.parse(fs.readFileSync(cert));
delete candidate.nodes['after+before'].branches.applied;
fs.writeFileSync(bad,JSON.stringify(candidate));
function verify(file,expected){
 const args=['-m','engine.challenges.check','challenges/counter.json','evidence/challenges/qnx-counter',file];
 const r=spawnSync('python3',args,{encoding:'utf8'});
 if(r.status!==expected) throw Error(r.stderr);
 const continuation=' '+String.fromCharCode(92)+'\n  ';
 const displayedFile=file===cert?cert:path.basename(file);
 const command=['python3 -m engine.challenges.check',args.slice(2,4).join(' '),displayedFile].join(continuation);
 return command+'\n'+(r.stdout+r.stderr).trim()+'\nExit '+r.status;
}
const logs={good:verify(cert,0),bad:verify(bad,3)};
fs.unlinkSync(bad);
const server=http.createServer((req,res)=>{
 const rel=new URL(req.url,'http://127.0.0.1').pathname;
 const base=path.resolve(site),f=path.resolve(base,'.'+(rel==='/'?'/index.html':rel));
 if(!f.startsWith(base+path.sep)||!fs.statSync(f,{throwIfNoEntry:false})?.isFile()){res.writeHead(404);res.end();return;}
 res.setHeader('Content-Type',({'.js':'application/javascript','.css':'text/css','.json':'application/json','.html':'text/html'})[path.extname(f)]||'application/octet-stream');
 fs.createReadStream(f).pipe(res);
});
server.listen(0,'127.0.0.1');await once(server,'listening');
const base='http://127.0.0.1:'+server.address().port;
const browser=await chromium.launch();
try {
 const page=await browser.newPage({viewport:{width:1600,height:900}});
 await page.goto(base);
 const stage=fs.readFileSync('demo/film/stage.html','utf8').replace('<script src="graphics.js"></script>','');
 await page.setContent(stage);await page.addScriptTag({path:'demo/film/graphics.js'});
 const f=page.frameLocator('iframe');await page.locator('iframe').evaluate((e,url)=>e.src=url,base);
 await page.evaluate(()=>document.querySelector('#stage').dataset.scene='workstation');
 await f.getByRole('button',{name:'Recovery blind spot',exact:true}).first().click();
 await f.getByText('Both histories returned the same error.').waitFor();
 // Keep the recorded interaction stable when a frame is captured.
 await page.locator('iframe').evaluate(frame=>{
   const style=frame.contentDocument.createElement('style');
   style.textContent='*,*::before,*::after{scroll-behavior:auto!important;animation:none!important;transition:none!important}';
   frame.contentDocument.head.append(style);
 });
 const fps=10;
 const child=spawn('ffmpeg',['-v','error','-f','image2pipe','-framerate',String(fps),'-c:v','mjpeg','-i','pipe:0','-i',path.join(dir,'captions.vtt'),'-map','0:v','-map','1:0','-c:v','libx264','-threads','2','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:s','mov_text','-metadata:s:s:0','language=eng','-movflags','+faststart',path.join(dir,'continuum.mp4')],{stdio:['pipe','ignore','inherit']});
 const completed=once(child,'close');
 const draw=t=>page.evaluate(([t,story,logs])=>drawFrame(t,story,logs),[t,story,logs]);
 const checkLayout=t=>page.evaluate(time=>{
     const ids=['visual','app','terminal'];
     const visible=ids.filter(id=>document.getElementById(id).getClientRects().length);
     if(visible.length!==1) throw Error('Expected one visible film scene');
     const caption=document.querySelector('.caption');
     if(caption.scrollHeight>caption.clientHeight) throw Error('Caption overflows');
     if(visible[0]==='terminal') {
       const terminal=document.querySelector('.console');
       if(terminal.querySelector('pre').scrollWidth>terminal.clientWidth ||
          terminal.getBoundingClientRect().bottom>caption.getBoundingClientRect().top) {
         throw Error('Checker output overflows the console at '+time+'s ('+[terminal.querySelector('pre').scrollWidth,terminal.clientWidth,terminal.getBoundingClientRect().bottom,caption.getBoundingClientRect().top]+')');
       }
     }
     if(visible[0]==='visual') {
       for(const node of document.querySelectorAll('#graphics text')) {
         const bounds=node.getBBox();
         if(bounds.x<0||bounds.y<0||bounds.x+bounds.width>1600||bounds.y+bounds.height>709) {
           throw Error('Diagram text overflows: '+node.textContent);
         }
       }
     }
 },t);
 for(const time of [95,104]){
   await draw(time);
   await checkLayout(time);
 }
 for(let n=0;n<169*fps;n++){
   const t=n/fps;
   await draw(t);
   if([57,73,89].includes(t)) await f.locator('#counter-trials').scrollIntoViewIfNeeded();
   if(t===65||t===81)await f.getByRole('button',{name:t===65?'Inspect the counter':'Replay with receipt',exact:true}).click();
   if(t===132){
     await f.getByRole('button',{name:'Release Passport',exact:true}).first().click();
     await f.getByRole('heading',{name:'Industrial release',exact:true}).waitFor();
   }
   if(t===139){
     await f.getByLabel('Passport case').selectOption('industrial-unobserved');
     await f.getByRole('heading',{name:'Industrial release without evidence',exact:true}).waitFor();
   }
   if(n%fps===0) await checkLayout(t);
   if([3,52,135].includes(t)) await page.screenshot({path:path.join(dir,({3:'cover',52:'workstation',135:'passport'})[t]+'.png')});
   const frame=await page.screenshot({type:'jpeg',quality:84});
   if(!child.stdin.write(frame))await once(child.stdin,'drain');
 }
 child.stdin.end();
 if((await completed)[0]!==0)throw Error('FFmpeg failed');
} finally {await browser.close();server.close();}
