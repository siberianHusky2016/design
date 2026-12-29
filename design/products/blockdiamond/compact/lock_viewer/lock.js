(()=>{
'use strict'
const $=id=>document.getElementById(id),root=$('stage'),canvas=$('model'),tags=$('tags'),slider=$('progress')
const geom=JSON.parse($('geometry').textContent), P=geom.params
const {station,seat,length,nutHeight,headHeight,tip,engagement}=P
const offset=P.offset??P.z, withdraw=P.withdraw??P.railOffset, pull=P.pull
const grip=seat*2, threadEnd=length-seat, past=length-grip-nutHeight
const nutCenter=seat+nutHeight/2,headCenter=-seat-headHeight/2, threadTravel=length-grip
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), lerp=(a,b,u)=>a+(b-a)*u
const mm=(a,n=2)=>a.toFixed(n)+' mm'
const color={body:[.19,.28,.36],rail:[.55,.78,.94],screw:[.04,.57,.53],nut:[.83,.59,.17]}
for(const [key,m] of Object.entries(geom)){
 if(key==='params')continue
 m.v=new Float32Array(m.v);m.f=new Uint32Array(m.f);m.out=new Float32Array(m.v.length)
}
let W,H,partCut=false
/*RENDER*/
const steps=[
 [0,1.9,'Seat the stem','Slide the notched end into the thumb loop. Keep the screw out until the stem reaches the stop.','notch'],
 [3.65,4.8,'Seat the nut','Press the plain nut into the hexagonal pocket on the marked face. Keep it seated while you insert the screw.','explode'],
 [6.15,7.65,'Insert the screw','Feed the screw from the round pocket on the back. The shank crosses the shallow notch along one edge of the stem.','bolt'],
 [8.7,10.85,'Tighten by hand','Start the threads by hand. Stop as soon as the head seats. The hexagonal pocket holds the nut against rotation.','driver'],
 [11.2,13.45,'Check the lock','A gentle pull takes up the clearance. The stem shoulder then meets the screw. This contact stops the stem from sliding out.','notch'],
 [14.55,17.05,'Remove the screw','Hold the nut. Back the screw out until its tip clears the socket. Keep the stem seated while you remove the screw.','bolt'],
 [18.45,20.75,'Withdraw the stem','With the screw clear, pull the stem straight out. Keep the nut with the screw for the next assembly.','notch']
]
const tips={
 notch:'<b>How it locks</b><br>The screw sits in a notch along one edge of the stem. The screw overlaps that edge by '+mm(engagement)+'. No spring or pin is needed at this joint.',
 bolt:'<b>Hardware fit</b><br>'+mm(length,3)+' under the head &nbsp;·&nbsp; '+mm(grip)+' between seats &nbsp;·&nbsp; '+mm(past,3)+' of thread past the nut.',
 explode:'<b>Four parts</b><br>A matching stem and thumb loop, one round-head machine screw and one plain hex nut. The screw enters from the back.',
 driver:'<b>Driver side</b><br>Turn clockwise to tighten. Each turn advances the screw '+mm(25.4/32,3)+'. Stop when the head seats to avoid crushing the plastic.',
 whole:'<b>Service</b><br>Remove the screw to separate the two parts. The printed cam axles remain unchanged.'
}
const views=[...$('views').children],menu=$('stepSelect')
$('steps').innerHTML=steps.map((v,i)=>'<button data-step="'+i+'"><span>0'+(i+1)+'</span>'+v[2]+'</button>').join('')
menu.innerHTML=steps.map((v,i)=>'<option value="'+i+'">'+(i+1)+' · '+v[2]+'</option>').join('')
const chapters=[...$('steps').children]
let t=13.45,mode='notch',auto=false,playing=false,paused=false,until=21,frame=0,prev=0,spin=0,tilt=0,zoom=1,drag=null,active=-1,lastMode=''
function chapter(){return steps.findLastIndex(s=>s[0]<=t)}
function ease(a,b){const x=clamp((t-a)/(b-a));return x*x*(3-2*x)}
function state(){
 const test=ease(11.65,12.8)*(1-ease(13.85,14.50))
 const separation=1-ease(.27,3.53)+ease(18.65,20.78)
 const nut=21*(1-ease(3.94,5.8)+ease(17.1,18.35))
 const run=threadTravel*(1-ease(8.8,10.82)+ease(14.83,16.18))
 const screw=-((22-threadTravel)*(1-ease(6.46,8.65)+ease(16.2,17.9))+run)
 // A right-handed screw advances along +X. Its rotation appears clockwise
 // looking toward +X from the driver's end. Reverse the turn for removal.
 const turn=(threadTravel-run)*2*Math.PI/(25.4/32)
 return {nut,screw,turn,rail:withdraw*separation+test*pull,test,separation}
}
function draw(){
 if(!W||!H)return
 const p=state(),k=chapter()
 if(auto)mode=steps[k][4]
 const cut=mode==='notch', cross=mode==='bolt', explode=mode==='explode', whole=mode==='whole', driver=mode==='driver', small=W<530
 partCut=cut||cross
 const travel=Math.max(-p.screw,p.nut)
 const center=whole?133:driver?station:cross?station:explode?station-4-10*p.separation:lerp(station-1,station-10,p.separation)
 const yaw=(explode?-.66:whole?.17:driver?-.48:0)+spin,pitch=(explode?-.16:whole?.18:driver?.13:0)+tilt
 const roll=explode?-.11:0
 const field=whole?122:driver?29:cross?Math.max(24,2*(travel+7.8)):explode?43+travel*1.05:lerp(32,51,p.separation)
 const height=whole?55:driver?19:cross?24:explode?45+13*p.separation:lerp(15.5,27,p.separation)
 const fh=Math.max(field*H/W,height)*1.05/zoom,fw=fh*W/H
 const ca=Math.cos(yaw),sa=Math.sin(yaw),cb=Math.cos(pitch),sb=Math.sin(pitch),cr=Math.cos(roll),sr=Math.sin(roll)
 const a0=cross?-1:explode?1:0, b0=cut||whole||driver?-1:0
 // The section faces the back (-X). Along the other cut, the driver is
 // on the right and the nut is on the left.
 function project(x,y,z){
   const a=a0*x+b0*(y+center),b=explode?y+center:z-(driver?offset:cut?1.9:0),c=cross?y+center:explode?z:-x
   const u=a*ca+c*sa,v=b*cb-(c*ca-a*sa)*sb
   return [W*(.5+(u*cr-v*sr)/fw),H*(.5-(u*sr+v*cr)/fh)]
 }
 const draws=[]
 function add(key,kind,dx=0,dy=0,rotation=0){
  const m=geom[key],v=m.v,out=m.out,co=Math.cos(rotation),si=Math.sin(rotation)
  for(let i=0;i<v.length;i+=3){
   let x=v[i]+dx,y=v[i+1]+dy,z=v[i+2]
   if(key==='sectionScrew')x=v[i]*clamp(1+p.screw/threadEnd)
   if(rotation){const Y=y+station,Z=z-offset;y=-station+Y*co-Z*si;z=offset+Y*si+Z*co}
   const a=a0*x+b0*(y+center),b=explode?y+center:z-(driver?offset:cut?1.9:0),c=cross?y+center:explode?z:-x
   const u=a*ca+c*sa,d=c*ca-a*sa,vv=b*cb-d*sb
   out[i]=2*(u*cr-vv*sr)/fw;out[i+1]=2*(u*sr+vv*cr)/fh;out[i+2]=d*cb+b*sb
  }
  draws.push({v:out,f:m.f,color:color[kind],alpha:1})
 }
 if(cut){
   add('sectionBody','body');add('sectionRail','rail',0,p.rail)
   if(p.screw+threadEnd>0)add('sectionScrew','screw')
 }else if(cross){
   add('crossBody','body')
   if(p.separation===0)add('crossRail','rail')
   add('crossNut','nut',p.nut);add('crossScrew','screw',p.screw)
 }else{
   add('body','body');add('rail','rail',0,p.rail);add('nut','nut',p.nut);add('screw','screw',p.screw,0,p.turn)
 }
 renderCPU(canvas,draws,canvas.width,canvas.height,fh)
 let marks=[],lines=''
 const screw=[headCenter+p.screw,-station,offset],nut=[nutCenter+p.nut,-station,offset]
 if(cut){
  if(p.separation>.035){
    marks=[['Notch',[0,-station+p.rail,offset-1.96],0],['Screw path',[0,-station,offset],1],['Stem',[0,-station+9+p.rail,0],2],['Socket stop',[0,-tip,0],3]]
  }else{
    marks=[[p.screw+threadEnd>0?'Screw shank':'Screw path',[0,-station,offset],0],
     ['Shoulder',[0,-station-1.82+p.rail,offset-1.15],1],
     ['Stem',[0,-station+7+p.rail,-1.45],2],['Socket stop',[0,-tip,-1.5],3]]
    if(k===4&&Math.abs(spin)+Math.abs(tilt)<.05){
      const [x,y]=project(0,-station+3.4+p.rail,.04),[xx]=project(0,-station+9.3+p.rail,.04)
      if(xx>9&&x<W-9)lines+='<path class="motion" d="M'+x+' '+y+' H'+xx+' l7 -5 m-7 5 l7 5"/>'
    }
  }
 }else if(cross){
  marks=[['Hex nut',[nut[0],nut[1],nut[2]+3],0],['Screw head',[screw[0],screw[1],screw[2]+2],1],['Stem',[-.45,-station,-1.5],2],['Thumb loop',[-3.4,-station,-3.2],3]]
  if(Math.abs(spin)+Math.abs(tilt)<.05&&travel<.01&&zoom<=1.15){
   const l=project(seat,-station,offset)[0],r=project(-seat,-station,offset)[0],y=project(0,-station,offset+4.8)[1]-17
   if(l>10&&r<W-10&&y>27&&r-l>48){
    lines+='<path class="measure" d="M'+l+' '+(y+7)+'v-12M'+r+' '+(y+7)+'v-12M'+l+' '+y+'H'+r+'m-5 -3l5 3-5 3M'+l+' '+y+'l5 -3m-5 3l5 3"/><text class="dim" x="'+((l+r)/2)+'" y="'+(y-8)+'" text-anchor="middle">'+mm(grip)+'</text>'
   }
  }
 }else if(explode){
   marks=[['Hex nut',[nut[0],nut[1],nut[2]-2.8],3],['⅜ in screw',screw,2],['Notched stem',[0,-station+(p.separation>.5?p.rail:26),0],1],['Thumb loop',[-3,-station+7,2],0]]
   if(travel>10){
    const [x,y]=project(threadEnd+p.screw,-station,offset),[u,v]=project(nutCenter+p.nut,-station,offset)
    lines+='<path class="axis" d="M'+x+' '+y+' L'+u+' '+v+'"/>'
   }
 }else if(driver){
   marks=[['Driver recess',[-seat-headHeight+p.screw,-station,offset],0],['Thumb loop',[-6,-station-8,offset],1]]
   if(Math.abs(spin)+Math.abs(tilt)<.05){
    const [x,y]=project(-seat-headHeight+p.screw,-station,offset),r=5.1*H/fh
    lines+='<path class="motion" style="stroke:#e7f4ff" d="M'+(x-r)+' '+y+'a'+r+' '+r+' 0 0 1 '+(r*2)+' 0l-5 -7m5 7l5 -7"/>'
   }
 }else{
   marks=[['Stem',[0,-86,0],0],['Thumb loop',[-1.5,-163,16],1],['Recessed screw',screw,2],['Fork',[-3,-133,-9],3]]
 }
 tags.setAttribute('viewBox','0 0 '+W+' '+H)
 tags.innerHTML=lines+marks.map(([title,P,j])=>{
  const [x,y]=project(...P)
  if(x<0||x>W||y<0||y>H)return ''
  const right=j%2,low=j>1,tx=right?W-14:14,ty=low?H-15:23
  const bx=tx+(right?-1:1)*Math.min(W*.18,title.length*(small?3:3.6)),by=ty+(low?-14:7)
  return '<g><path class="leader" d="M'+bx+' '+by+' L'+x+' '+y+'"/><circle class="target" cx="'+x+'" cy="'+y+'" r="3.1"/><text x="'+tx+'" y="'+ty+'" text-anchor="'+(right?'end':'start')+'">'+title+'</text></g>'
 }).join('')
 if(k!==active){
   active=k;$('chapter').textContent='STEP 0'+(k+1)+' / 07'
   $('heading').textContent=steps[k][2];$('detail').textContent=steps[k][3]
   menu.value=k;chapters.forEach((el,i)=>el.setAttribute('aria-pressed',i===k))
 }
 if(mode!==lastMode){lastMode=mode;$('tip').innerHTML=tips[mode];views.forEach(el=>el.setAttribute('aria-pressed',el.dataset.view===mode))}
 const status=k===0?'Insert stem':k===1?'Hex pocket':k===2?'Round pocket':k===3?'Clockwise · '+(p.turn/(2*Math.PI)).toFixed(1)+' turns':k===4?(p.test>.99?'Near stop · '+mm(pull):'Screw seated'):k===5?'Back out the screw':'Stem free'
 if($('readout').textContent!==status)$('readout').textContent=status
 slider.value=Math.round(t*100);slider.setAttribute('aria-valuetext',steps[k][2])
}
function reset(){spin=tilt=0;zoom=1}
function resize(){
 W=root.clientWidth;H=root.clientHeight
 const scale=Math.min(2,Math.sqrt(1080000/(W*H)))
 canvas.width=Math.round(W*scale);canvas.height=Math.round(H*scale);draw()
}
function stop(resume=false){
 playing=false;paused=resume;cancelAnimationFrame(frame);$('play').textContent=resume?'Resume':'Play assembly'
}
function tick(now){
 if(!playing)return
 t=Math.min(until,t+(prev?Math.min(.12,(now-prev)/1000):0));prev=now
 if(t>=until)stop()
 draw()
 if(playing)frame=requestAnimationFrame(tick)
}
function play(a,b,view='auto'){
 stop();t=a;until=b;auto=view==='auto';mode=auto?steps[chapter()][4]:view;reset()
 if(matchMedia('(prefers-reduced-motion:reduce)').matches){t=b;draw();return}
 prev=0;playing=true;$('play').textContent='Pause';draw();frame=requestAnimationFrame(tick)
}
function seek(i){stop(true);auto=true;reset();t=steps[i][1];until=i<=4?13.8:21;draw()}
$('play').onclick=()=>{if(playing)return stop(true);if(paused&&t<until)return play(t,until,auto?'auto':mode);play(0,13.8)}
$('pull').onclick=()=>play(11.25,13.80,'notch')
$('release').onclick=()=>play(14.52,21)
const moments={notch:13.45,bolt:10.9,whole:11.0,explode:0,driver:9.63}
views.forEach(b=>b.onclick=()=>{stop();auto=false;reset();mode=b.dataset.view;t=moments[mode];draw()})
chapters.forEach((b,i)=>b.onclick=()=>seek(i))
menu.onchange=e=>seek(+e.target.value)
slider.oninput=e=>{stop(true);auto=true;t=+e.target.value/100;until=t<13.8?13.8:21;reset();draw()}
$('home').onclick=()=>{reset();draw()}
for(const id of ['in','out'])$(id).onclick=()=>{zoom=clamp(zoom*(id==='in'?1.25:.8),.55,3.5);draw()}
canvas.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.0012),.55,3.5);draw()}
canvas.onpointerdown=e=>{if(e.button!==0)return;canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,spin,tilt]}
canvas.onpointermove=e=>{
 if(!drag)return
 const dx=e.clientX-drag[0],dy=e.clientY-drag[1]
 if(playing&&Math.hypot(dx,dy)>4)stop(true)
 spin=drag[2]+dx*.009;tilt=drag[3]+dy*.009;draw()
}
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null}
document.addEventListener('keydown',e=>{
 if(['INPUT','BUTTON','SELECT'].includes(e.target.tagName))return
 if(e.code==='Space'){e.preventDefault();$('play').click()}
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(clamp(active+(e.code==='ArrowRight'?1:-1),0,steps.length-1))}
})
const hash=location.hash.slice(1)
if(views.some(b=>b.dataset.view===hash)){mode=hash;t=moments[mode]}
resize();new ResizeObserver(resize).observe(root)
window.ready=true
})()
