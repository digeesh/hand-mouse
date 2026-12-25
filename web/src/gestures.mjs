const distance = (a,b) => Math.hypot(a.x-b.x,a.y-b.y);
const clamp = n => Math.max(0,Math.min(1,n));
export function validBounds(b) {
  return Array.isArray(b) && b.length===4 && b.every(Number.isFinite) &&
    b[0]>=0 && b[1]>=0 && b[2]<=1 && b[3]<=1 && b[2]-b[0]>=.18 && b[3]-b[1]>=.18;
}
export function fitBounds([a,b,c,d]) {
  if(!a||!b||!c||!d) return null;
  const result=[(a.x+d.x)/2,(a.y+b.y)/2,(b.x+c.x)/2,(c.y+d.y)/2];
  return validBounds(result)?result:null;
}
export class GestureEngine {
  constructor(){this.reset()}
  reset(){this.left=false;this.right=false;this.fistSince=null;this.rightSince=null;
    this.last=null;this.filtered=null;this.lastTime=null;this.scrollY=null;
    this.anchor=null;this.dwellStart=0;this.fired=false}
  update(p, opts={}, now=performance.now()/1000){
    if(!p){this.reset();return {mode:'No hand'}}
    const scale=Math.max(.025,distance(p[0],p[9]));
    const ratio=distance(p[4],p[8])/scale;
    const pinch=ratio<(this.left?.42:.30);
    let right=false,scroll=false,pending=false;
    if(opts.profile!=='classic'){
      const ext=[8,12,16,20].map(i=>distance(p[i],p[0])>1.12*distance(p[i-2],p[0]));
      const fist=!ext.some(Boolean);
      if(fist){this.fistSince??=now}else{this.fistSince=null}
      this.left=pinch||(fist&&now-this.fistSince>=.18);
      const two=ext[0]&&ext[1]&&!ext[2]&&!ext[3]&&!this.left;
      if(two){this.rightSince??=now}else{this.rightSince=null}
      right=two&&now-this.rightSince>=.15;
      pending=(fist&&!this.left)||(two&&!right);
      scroll=ext[0]&&ext[1]&&ext[2]&&!ext[3]&&!this.left;
    }else{
      this.left=pinch;
      right=distance(p[4],p[12])/scale<(this.right?.42:.30)&&!this.left;
      scroll=p[8].y<p[6].y&&p[12].y<p[10].y&&!this.left&&!right;
    }
    const rightClick=right&&!this.right;this.right=right;
    const mode=this.left?'Click / drag':right?'Right click':scroll?'Scroll':pending?'Hold gesture':'Move';
    const result={mode,left:this.left,rightClick,ratio,scroll:0,dwellClick:false,progress:0};
    if(scroll){
      const y=(p[8].y+p[12].y)/2;
      result.scroll=this.scrollY===null?0:(this.scrollY-y)*900;
      this.scrollY=y;this.filtered=this.last=this.lastTime=null;this.anchor=null;
      return result;
    }
    this.scrollY=null;
    const anchor=opts.profile==='classic'?p[8]:p[9];
    const m=opts.margin??.12;
    const [l,t,r,b]=validBounds(opts.bounds)?opts.bounds:[m,m,1-m,1-m];
    const target={x:clamp((anchor.x-l)/(r-l)),y:clamp((anchor.y-t)/(b-t))};
    if(!this.filtered){this.filtered=target}else{
      const dt=Math.max(.008,Math.min(.1,now-this.lastTime));
      let base=Math.max(.12,Math.min(1,1-(opts.smoothing??.65)));
      if(opts.adaptive!==false&&this.last)base=Math.min(.9,base+Math.min(.48,distance(target,this.last)/dt*.24));
      const alpha=1-Math.pow(1-base,dt*30);
      this.filtered={x:this.filtered.x+alpha*(target.x-this.filtered.x),y:this.filtered.y+alpha*(target.y-this.filtered.y)};
    }
    this.last=target;this.lastTime=now;result.point=this.filtered;
    if(opts.dwell&&mode==='Move'){
      if(!this.anchor||distance(this.filtered,this.anchor)>.018){
        this.anchor=this.filtered;this.dwellStart=now;this.fired=false;
      }
      result.progress=clamp((now-this.dwellStart)/1.2);
      if(result.progress>=1&&!this.fired){result.dwellClick=true;this.fired=true}
    }else{this.anchor=null;this.fired=false}
    return result;
  }
}
