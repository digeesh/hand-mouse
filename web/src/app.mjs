import { FilesetResolver, HandLandmarker } from './vendor/vision_bundle.mjs';
import { GestureEngine, fitBounds, validBounds } from './gestures.mjs';

const $=id=>document.getElementById(id);
const video=$('video'), canvas=$('canvas'), ctx=canvas.getContext('2d');
const engine=new GestureEngine();
const connections=[[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],
  [5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],
  [13,17],[0,17],[17,18],[18,19],[19,20]];
let stream=null, landmarker=null, running=false, starting=false, generation=0;
let enabled=false, armed=false, lastVideoTime=-1, lastFrame=0, fps=0;
let latest=null, bounds=null, calibration=null, samples=[], held=null, contextTimer=0;
let count=0, palette=0;
const tiles=[...document.querySelectorAll('[data-action]')];
const corners=['top left','top right','bottom right','bottom left'];

function message(text){$('message').textContent=text}
function navigate(page){
  document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
  document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.id===page));
}
document.querySelectorAll('nav button').forEach(b=>b.addEventListener('click',()=>navigate(b.dataset.page)));
document.querySelector('.brand').addEventListener('click',e=>{e.preventDefault();navigate('home')});

function load(){
  try{
    const p=JSON.parse(localStorage.getItem('gesturemouse-settings')||'{}');
    if(p.profile==='classic'||p.profile==='palm')$('profile').value=p.profile;
    if(Number.isFinite(p.smooth))$('smooth').value=Math.max(10,Math.min(88,p.smooth));
    if(Number.isFinite(p.edge))$('edge').value=Math.max(4,Math.min(30,p.edge));
    if(typeof p.adaptive==='boolean')$('adaptive').checked=p.adaptive;
    if(typeof p.dwell==='boolean')$('dwell').checked=p.dwell;
    if(validBounds(p.bounds))bounds=p.bounds;
  }catch{}
}
function save(){
  try{localStorage.setItem('gesturemouse-settings',JSON.stringify({
    profile:$('profile').value,smooth:+$('smooth').value,edge:+$('edge').value,
    adaptive:$('adaptive').checked,dwell:$('dwell').checked,bounds
  }))}catch{}
}
function options(){return {profile:$('profile').value,smoothing:+$('smooth').value/100,
  margin:+$('edge').value/100,adaptive:$('adaptive').checked,dwell:$('dwell').checked&&enabled,bounds}}
function refreshSettings(){
  $('smoothValue').textContent=$('smooth').value+'%';
  $('edgeValue').textContent=$('edge').value+'%';
  const rows=$('profile').value==='classic'
    ? [['☝','Index finger','Move'],['◉','Thumb + index','Click / drag'],
       ['◌','Thumb + middle','Right click'],['↕','Two fingers','Scroll']]
    : [['✋','Open palm','Move'],['◉','Pinch','Click'],['✌','Two fingers','Right click'],
       ['✊','Fist','Drag'],['↕','Three fingers','Scroll']];
  $('gestureList').replaceChildren(...rows.map(([icon,name,action])=>{
    const li=document.createElement('li'),s=document.createElement('span'),b=document.createElement('b');
    s.textContent=icon;b.textContent=action;li.append(s,document.createTextNode(name),b);return li;
  }));
}
function release(){
  held=null;
  $('virtual').hidden=true;$('context').hidden=true;
  clearTimeout(contextTimer);
}
function setEnabled(value){
  enabled=Boolean(value&&running&&!calibration);
  armed=false;engine.reset();release();
  $('control').textContent=enabled?'Pause virtual pointer · F8':'Enable virtual pointer · F8';
  message(enabled?'Show a relaxed hand to arm the virtual pointer.':'Virtual pointer paused.');
}
function stopCamera(){
  generation++;running=false;starting=false;setEnabled(false);
  if(stream)stream.getTracks().forEach(t=>t.stop());
  stream=null;video.srcObject=null;
  if(landmarker){landmarker.close();landmarker=null}
  latest=null;samples=[];calibration=null;$('calibration').hidden=true;
  canvas.hidden=true;$('placeholder').hidden=false;$('stop').hidden=true;
  $('start').disabled=false;$('control').disabled=true;$('calibrate').disabled=true;
  $('cameraStatus').classList.remove('on');$('cameraStatus').lastChild.textContent='Camera off';
  $('feedState').classList.remove('on');$('feedState').textContent='Ready to start';
  $('tracking').textContent='Offline';$('fps').textContent='—';$('pinch').textContent='—';
  $('action').textContent='Waiting for camera';$('description').textContent='Start the camera to begin hand tracking.';
}
async function startCamera(){
  if(starting||running)return;
  if(!navigator.mediaDevices?.getUserMedia){message('Camera requires HTTPS or localhost and a supported browser.');return}
  const token=++generation;starting=true;$('start').disabled=true;$('stop').hidden=false;
  message('Requesting camera access…');
  try{
    const media=await navigator.mediaDevices.getUserMedia({video:{width:{ideal:960},height:{ideal:540},facingMode:'user'},audio:false});
    if(token!==generation){media.getTracks().forEach(t=>t.stop());return}
    stream=media;video.srcObject=stream;await video.play();
    message('Loading hand-tracking model…');
    const files=await FilesetResolver.forVisionTasks('./vendor/wasm');
    const tracker=await HandLandmarker.createFromOptions(files,{
      baseOptions:{modelAssetPath:'./vendor/hand_landmarker.task'},runningMode:'VIDEO',
      numHands:1,minHandDetectionConfidence:.6,minHandPresenceConfidence:.6,minTrackingConfidence:.6
    });
    if(token!==generation){tracker.close();return}
    landmarker=tracker;running=true;starting=false;lastVideoTime=-1;lastFrame=0;fps=0;
    canvas.hidden=false;$('placeholder').hidden=true;$('control').disabled=false;$('calibrate').disabled=false;
    $('cameraStatus').classList.add('on');$('cameraStatus').lastChild.textContent='Camera ready';
    $('feedState').classList.add('on');$('feedState').textContent='Live';
    message('Camera ready. Enable the virtual pointer to practice.');
    stream.getVideoTracks()[0].addEventListener('ended',()=>{stopCamera();message('Camera disconnected.')},{once:true});
    requestAnimationFrame(frame);
  }catch(err){
    if(token!==generation)return;
    stopCamera();
    message(err?.name==='NotAllowedError'?'Camera access was denied. Allow camera access in your browser to retry.':
      'Could not start tracking. Check the camera and reload to retry.');
    console.error(err);
  }
}
$('start').onclick=startCamera;$('stop').onclick=stopCamera;
$('control').onclick=()=>setEnabled(!enabled);
function draw(points){
  const w=video.videoWidth,h=video.videoHeight;
  if(!w||!h)return;
  if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
  ctx.setTransform(-1,0,0,1,w,0);ctx.drawImage(video,0,0,w,h);ctx.setTransform(1,0,0,1,0,0);
  if(points){
    const pixel=p=>[p.x*w,p.y*h];
    ctx.lineWidth=Math.max(2,w/400);ctx.strokeStyle='#3ff389';ctx.fillStyle='#a5ffab';
    ctx.beginPath();
    for(const [a,b] of connections){const [x,y]=pixel(points[a]),[xx,yy]=pixel(points[b]);ctx.moveTo(x,y);ctx.lineTo(xx,yy)}
    ctx.stroke();
    for(const p of points){const [x,y]=pixel(p);ctx.beginPath();ctx.arc(x,y,Math.max(3,w/260),0,Math.PI*2);ctx.fill()}
    const xs=points.map(p=>p.x*w),ys=points.map(p=>p.y*h),pad=10;
    const x=Math.max(0,Math.min(...xs)-pad),y=Math.max(0,Math.min(...ys)-pad);
    ctx.strokeRect(x,y,Math.min(w-x,Math.max(...xs)-x+pad),Math.min(h-y,Math.max(...ys)-y+pad));
  }
  if(calibration){
    const m=+$('edge').value/100;
    ctx.strokeStyle='#bb73ff';ctx.lineWidth=2;ctx.setLineDash([8,6]);
    ctx.strokeRect(w*m,h*m,w*(1-2*m),h*(1-2*m));ctx.setLineDash([]);
  }
}
function frame(timestamp){
  if(!running)return;
  try{
    if(video.readyState>=2&&video.currentTime!==lastVideoTime){
      lastVideoTime=video.currentTime;
      const result=landmarker.detectForVideo(video,timestamp);
      const raw=result.landmarks[0];
      const points=raw?raw.map(p=>({x:1-p.x,y:p.y})):null;
      if(lastFrame){const f=1000/Math.max(1,timestamp-lastFrame);fps=fps?.9*fps+.1*f:f}
      lastFrame=timestamp;$('fps').textContent=Math.round(fps)+' FPS';
      latest=points;
      if(points){
        const anchor=points[$('profile').value==='classic'?8:9];
        samples.push({t:timestamp,p:anchor});if(samples.length>20)samples.shift();
        $('tracking').textContent='Hand detected';
        if(!calibration){
          const r=engine.update(points,options(),timestamp/1000);
          $('pinch').textContent=r.ratio.toFixed(2);
          $('action').textContent=r.mode==='Move'?'Move Mouse':r.mode;
          $('description').textContent=({Move:'Move your hand to position the virtual pointer.',
            'Click / drag':'Hold the gesture to drag, then release to click.',
            'Right click':'A virtual right-click opens in the workspace.',
            Scroll:'Move your fingers vertically to scroll the workspace.',
            'Hold gesture':'Hold the gesture briefly to confirm.'})[r.mode]||'';
          if(enabled){
            if(!armed&&r.mode==='Move'){armed=true;message('Virtual pointer active. Scroll down to the workspace.')}
            if(armed)applyVirtual(r,timestamp);
          }
        }
      }else{
        engine.reset();samples=[];$('tracking').textContent='Searching';$('pinch').textContent='—';
        $('action').textContent='No hand';$('description').textContent='Keep one hand inside the camera view.';
        if(armed){armed=false;release();message('Hand lost. Show a relaxed hand to rearm.')}
      }
      draw(points);
    }
    requestAnimationFrame(frame);
  }catch(err){console.error(err);stopCamera();message('Tracking stopped unexpectedly. Restart the camera to retry.')}
}

function tileAt(x,y){
  const el=document.elementFromPoint(x,y)?.closest('[data-action]');
  return el&&$('desk').contains(el)?el:null;
}
function applyVirtual(r,t){
  if(!r.point){held=null;$('virtual').hidden=true;if(r.scroll)$('deskInner').scrollTop+=r.scroll;return}
  const desk=$('desk'),rect=desk.getBoundingClientRect();
  const x=rect.left+r.point.x*rect.width,y=rect.top+r.point.y*rect.height;
  const cursor=$('virtual');cursor.hidden=false;
  cursor.style.left=r.point.x*100+'%';cursor.style.top=r.point.y*100+'%';
  cursor.style.background='conic-gradient(#c47cff '+(r.progress*360)+'deg,#a64cff88 0deg)';
  if(r.rightClick){
    const menu=$('context');menu.hidden=false;menu.style.left=Math.min(rect.width-125,r.point.x*rect.width)+'px';
    menu.style.top=Math.min(rect.height-30,r.point.y*rect.height)+'px';
    clearTimeout(contextTimer);contextTimer=setTimeout(()=>menu.hidden=true,1500);
  }
  if(r.left&&!held){
    const tile=tileAt(x,y);
    held={tile,x,y,dx:tile?+(tile.dataset.dx||0):0,dy:tile?+(tile.dataset.dy||0):0,moved:false};
  }
  if(r.left&&held?.tile){
    const dx=x-held.x,dy=y-held.y;
    if(Math.hypot(dx,dy)>7)held.moved=true;
    if(held.moved){
      const tile=held.tile,base=tile.getBoundingClientRect();
      const oldX=+(tile.dataset.dx||0),oldY=+(tile.dataset.dy||0);
      const nx=Math.max(oldX+rect.left-base.left,Math.min(oldX+rect.right-base.right,held.dx+dx));
      const ny=Math.max(oldY+rect.top-base.top,Math.min(oldY+rect.bottom-base.bottom,held.dy+dy));
      tile.dataset.dx=nx;tile.dataset.dy=ny;tile.style.transform='translate('+nx+'px,'+ny+'px)';
    }
  }
  if(!r.left&&held){const h=held;held=null;if(!h.moved&&h.tile&&tileAt(x,y)===h.tile)h.tile.click()}
  if(r.dwellClick&&!held)tileAt(x,y)?.click();
}
tiles[0].onclick=()=>{$('count').textContent=String(++count)};
tiles[1].onclick=()=>{palette=(palette+1)%4;$('deskInner').style.background=['transparent','#39214f','#153e50','#40301e'][palette]};
$('resetDesk').onclick=()=>{
  count=palette=0;$('count').textContent='0';$('deskInner').style.background='transparent';$('deskInner').scrollTop=0;
  tiles.forEach(tile=>{tile.dataset.dx=tile.dataset.dy=0;tile.style.transform=''});
};
function startCalibration(){
  if(!running)return;
  setEnabled(false);calibration=[];samples=[];$('calibration').hidden=false;
  $('calPrompt').textContent='Move to your comfortable '+corners[0]+' reach, then capture.';
  navigate('home');$('camera').scrollIntoView({block:'center',behavior:'smooth'});message('Calibration active.');
}
function capture(){
  if(!calibration)return;
  if(!samples.length||performance.now()-samples.at(-1).t>500){message('Show your hand before capturing.');return}
  const recent=samples.filter(s=>performance.now()-s.t<500).map(s=>s.p);
  const med=key=>recent.map(p=>p[key]).sort((a,b)=>a-b)[Math.floor(recent.length/2)];
  calibration.push({x:med('x'),y:med('y')});
  if(calibration.length===4){
    const fit=fitBounds(calibration);calibration=null;$('calibration').hidden=true;
    if(fit){bounds=fit;save();message('Calibration saved.')}else{message('Reach was too small or reversed. Please calibrate again.')}
  }else{$('calPrompt').textContent='Move to your comfortable '+corners[calibration.length]+' reach, then capture.'}
}
$('calibrate').onclick=startCalibration;$('capture').onclick=capture;
$('cancel').onclick=()=>{calibration=null;$('calibration').hidden=true;message('Calibration canceled.')};
$('clearCalibration').onclick=()=>{bounds=null;save();engine.reset();message('Calibration reset.')};
for(const id of ['smooth','edge','adaptive','dwell','profile']){
  $(id).addEventListener('input',()=>{
    if(id==='profile'){bounds=null;setEnabled(false)}
    engine.reset();refreshSettings();save();
  });
}
document.addEventListener('keydown',e=>{
  if(e.key==='F8'){e.preventDefault();if(!e.repeat)setEnabled(!enabled)}
  if(e.key==='Escape'){if(calibration)$('cancel').click();setEnabled(false)}
  if(e.key==='F9'&&calibration){e.preventDefault();if(!e.repeat)capture()}
});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&running)setEnabled(false)});
window.addEventListener('pagehide',stopCamera);
load();refreshSettings();
