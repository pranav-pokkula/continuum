// All diagrams are original explanatory drawings. t is the film clock in seconds.
window.drawFrame = function(t,story,logs) {
 const cue=story.find(([start,end])=>t>=start&&t<end);
 const caption=cue[2];
 const $=selector=>document.querySelector(selector);
 const app=(t>=40&&t<95)||(t>=132&&t<145);
 const cli=t>=95&&t<115;
 const stage=$('#stage'), graphics=$('#graphics');
 const mode=app?'workstation':cli?'checker':'diagram';
 if(stage.dataset.scene!==mode) {
  graphics.replaceChildren();
  $('#terminal h1').textContent='';
  $('.terminal-text').textContent='';
  $('#terminal small').textContent='';
  stage.dataset.scene=mode;
 }
 $('.caption').textContent=caption;
 $('.source').textContent=app?'WORKSTATION  /  RECORDED QNX EVIDENCE':cli?'OFFLINE REPLAY  /  ACTUAL CHECKER OUTPUT':'EXPLANATORY ANIMATION  /  RECORDED RESULTS';
 $('#progress').style.width=(100*t/169)+'%';

 if(cli) {
  const good=t<104;
  $('#terminal h1').textContent=good?'Check every diagnostic branch':'Remove the applied branch';
  $('.terminal-text').textContent=good?logs.good:logs.bad;
  $('#terminal small').textContent=good?'Native counter evidence · inspection policy':'Same model and acquisition · edited witness';
 }
 if(app||cli)return;

 const mint='#c8ee9b', tan='#fac3a0', cream='#fff7df';
 const txt=(x,y,sz,str,c=cream)=>'<text x="'+x+'" y="'+y+'" font-size="'+sz+'" font-family="PT Sans, sans-serif" font-weight="600" fill="'+c+'">'+str+'</text>';
 const box=(x,y,w,h)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="15" fill="#183e40" stroke="#71938a" stroke-width="2"/>';
 const line=(x,y,w)=>'<path d="M'+x+' '+y+'h'+w+'" stroke="#739a8e" fill="none" stroke-width="3"/><circle cx="'+(x+w*((t*.3)%1))+'" cy="'+y+'" r="9" fill="'+mint+'"/>';
 let svg='';
 if(t<15 || (t>=115&&t<132)){
  const rollback=t>=115,failed=t>=7&&t<15||rollback&&t<123;
  if(!rollback) svg+=txt(83,66,31,'CONTINUUM  /  RECOVERY TESTING FOR EMBEDDED RELEASE ENGINEERS',mint);
  svg+=txt(78,151,76,rollback?'Can the old reader recover?':'The update works. Can it roll back?');
  const nodes=rollback?['Sensor v2','Controller v2','Config v1']:['Sensor','Controller','Config writer'];
  nodes.forEach((v,k)=>{const x=85+k*500;svg+=box(x,244,408,217)+txt(x+30,308,34,v,mint)+txt(x+30,395,44,k===0?'42 °C':k===1?'read threshold':failed?'schema 2':'schema 1',k===2&&failed?tan:cream);if(k<2)svg+=line(x+408,353,92);});
  svg+=txt(87,572,44,rollback?(failed?'Rollback → schema_unsupported':'Restore snapshot → 45 °C threshold readable'):failed?'Format change committed • writer exits before reply':'Sensor reading and stored threshold are compatible',failed?tan:mint);
 } else if(t<40) {
  svg+=txt(75,110,78,'One error. Two possible histories.');
  ['Before the write','After the write'].forEach((v,k)=>{const x=80+k*770;
   svg+=box(x,175,700,370)+txt(x+32,237,40,v,mint)+txt(x+32,305,34,'MsgSend → −1   /   errno 3');
   const count=t<27?k:t<35?k+1:k;
   svg+=txt(x+32,414,88,String(count),count===1?mint:tan)+txt(x+150,407,32,'persisted effect'+(count===1?'':'s'))+line(x+32,487,610);
  });svg+=txt(82,626,40,t<27?'Writer exits before acknowledging the request':t<35?'Blind retry  /  exactly one required':'Skip  /  exactly one required');
 } else if(t<158) {
  svg+=txt(75,118,78,'What the evidence covers');
  [['24','native counter trials'],['324','finite decision tables'],['6 / 7','C mutations detected']].forEach(([n,s],k)=>{const x=75+k*510;svg+=box(x,225,458,265)+txt(x+30,356,95,n,mint)+txt(x+30,437,35,s);});
  svg+=txt(82,557,36,'Three separately collected QNX acquisitions × eight outcomes',mint);
  svg+=txt(82,613,35,'Removing fsync survived the host mutation tests.',tan);
 } else {
  svg+=txt(80,176,42,'CONTINUUM   /   RELEASE PASSPORT',mint)+txt(75,314,88,'Rehearse the way back.')+line(80,402,1400)+txt(80,524,45,'python3 -m engine.passport')+txt(80,606,31,'Recorded QNX evidence   ·   Standard-library CLI   ·   Offline verification',mint);
 }
 $('#graphics').innerHTML=svg;
}
