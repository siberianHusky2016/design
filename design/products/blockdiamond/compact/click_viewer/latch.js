(()=>{
'use strict'
const $=id=>document.getElementById(id), canvas=$('model'), stage=$('stage'), tags=$('tags'), range=$('progress')
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), lerp=(a,b,t)=>a+t*(b-a)
const geometry=JSON.parse($('geometry').textContent), trajectories=JSON.parse($('trajectory').textContent)
const maxLift=Math.max(...trajectories.release.map(q=>q[1]))
for(const m of Object.values(geometry)){
  m.v=new Float32Array(m.v)
  m.f=new Uint32Array(m.f||[])
  m.out=new Float32Array(m.v.length)
}
/*RENDER*/
const steps=[
 [0,.3,'Seat the spring','Place the orange spring in the groove on the back of the loop. Put the thick heel in the deep pocket. Keep the lift tab toward the open end.'],
 [2.85,3.85,'Slide the key through','Insert the narrow end from the screw side. Point the shorter edge toward the stem. Stop when both ends sit inside the outline and the heel stays seated.'],
 [6.25,7.05,'Slide the stem in','The stem slides along the keyed socket. Watch its tip meet the sloping face of the orange tooth.'],
 [8.58,9.65,'Follow the ramp','The stem pushes the tooth outward. The spring bends while the green key holds its heel in the pocket.'],
 [11.45,12.55,'Check the catch','The tooth drops into the existing hole as the stem reaches the stop. Its square shoulder keeps the stem in place.'],
 [13.55,15.25,'Lift the tab','Lift the free end just far enough for the tooth to clear the stem. Excess travel can bend the spring permanently.'],
 [15.37,17.5,'Slide the parts apart','Hold the tab clear and withdraw the stem. Release the tab after the stem tip clears the tooth.']
]
$('steps').innerHTML=steps.map((s,i)=>'<button data-index="'+i+'"><span>0'+(i+1)+'</span>'+s[2]+'</button>').join('')
$('stepSelect').innerHTML=steps.map((s,i)=>'<option value="'+i+'">'+(i+1)+' · '+s[2]+'</option>').join('')
const chapters=[...$('steps').children], views=[...$('views').children]
const colors={rail:[.57,.77,.93],body:[.19,.28,.36],spring:[.99,.48,.12],key:[.04,.62,.53]}
let t=12.55, view='cut', spin=0, tilt=0, zoom=1, req=0, running=false, end=20, last=0, active=-1, pausedAt=false, drag
let W=0,H=0,partCut=false
const ease=(a,b)=>{const q=clamp((t-a)/(b-a));return q*q*(3-2*q)}
const chapter=()=>steps.findLastIndex(s=>s[0]<=t)
function interpolate(samples,q){
  const x=clamp(q)*(samples.length-1),i=Math.min(samples.length-2,Math.floor(x))
  return samples[i].map((v,j)=>lerp(v,samples[i+1][j],x-i))
}
function phase(samples,times) {
 const peak=Math.max(...samples.map(q=>q[1]))
 const high=samples.findIndex(s=>s[1]>=peak-.001),last=samples.findLastIndex(s=>s[1]>=peak-.001)
 const start=samples.findIndex(s=>s[1]>.001)-1,down=samples.findLastIndex(s=>s[1]>.001)+1
 const indices=start>0?[0,start,high,last,down,samples.length-1]:[0,high,last,down,samples.length-1]
 const i=clamp(times.findIndex(a=>a>t)-1,0,times.length-2)
 return t>=times.at(-1)?1:lerp(indices[i],indices[i+1],ease(times[i],times[i+1]))/(samples.length-1)
}
function state(){
 const springTravel=8.5*(1-ease(.38,2.56))
 const keyTravel=29*(1-ease(3.25,5.9))
 let rail=18,lift=0
 if(t>=6.65&&t<=11.95)[rail,lift]=interpolate(trajectories.insert,phase(trajectories.insert,[6.65,8.58,9.49,11.14,11.49,11.95]))
 else if(t>11.95&&t<13.65)rail=0
 else if(t>=13.65)[rail,lift]=interpolate(trajectories.release,phase(trajectories.release,[13.65,15.26,17.90,18.4,19.7]))
 return {springTravel,keyTravel,rail,lift}
}
function draw(){
 if(!W||!H)return
 const k=chapter(), p=state(), selected=view==='whole', rear=view==='rear', showcase=view==='cut'&&k<2
 const cut=view==='cut'&&!showcase;partCut=cut
 const keyOn=k>0
 let center=selected?133:cut?113.3:119.4
 let zcenter=0,up=0,field=selected?119:cut?43:54,span=selected?57:cut?19:32
 let yaw=cut?0:rear?.24:-.15,pitch=cut?0:selected?1.17:rear?1.29:1.04
 if(!selected&&k<=1){
   const frame=ease(2.22,3.22)*(1-ease(5.35,6.25))
   up=3*(1-ease(1.3,2.8));zcenter=13.7*frame
   span=lerp(35,63,frame)
   field=lerp(56,68,frame)
 }
 if(selected&&k===1)span+=29*(1-ease(4.7,6.25))
 yaw+=spin;pitch+=tilt
 const ca=Math.cos(yaw),sa=Math.sin(yaw),cb=Math.cos(pitch),sb=Math.sin(pitch)
 const fh=Math.max(field*H/W,span)*1.04/zoom,fw=fh*W/H
 function point(x,y,z){
  const a=y+center,b=-x-up,c=z-zcenter
  return [(1+(a*ca+c*sa)*2/fw)*W/2,(1-(b*cb-(c*ca-a*sa)*sb)*2/fh)*H/2]
 }
 const draws=[]
 function add(name,color,dx=0,dy=0,dz=0,deflection=0){
  const m=geometry[name],v=m.v,u=m.out,high=geometry[name+'Up']?.v
  for(let i=0;i<v.length;i+=3){
   const a=v[i+1]+center+dy+(high?deflection*(high[i+1]-v[i+1]):0)
   const b=-v[i]-up-dx-(high?deflection*(high[i]-v[i]):0)
   const c=v[i+2]-zcenter+dz
   const d=c*ca-a*sa
   u[i]=2*(a*ca+c*sa)/fw;u[i+1]=2*(b*cb-d*sb)/fh;u[i+2]=b*sb+d*cb
  }
  draws.push({v:u,f:m.f,color,alpha:1,railCut:name==='sectionRail'?v:null})
 }
 add(cut?'section':'body',colors.body)
 add(cut?'sectionRail':'rail',colors.rail,0,p.rail)
 add(cut?'sectionSpring':'spring',colors.spring,-p.springTravel,0,0,p.lift/maxLift)
 if(keyOn)add(cut?'sectionKey':'key',colors.key,0,0,p.keyTravel)
 renderCPU(canvas,draws,canvas.width,canvas.height,fh)
 const small=W<550, tab=[-4.21-p.springTravel-1.58*p.lift,-105,0]
 let marks=[]
 if(selected){
  marks=[['Thumb loop',[-2,-171,17.6],0],['Stem',[0,-92,0],1],['Spring',[-4.3-p.springTravel,-116,0],3]]
 }else if(k===0){
  marks=[['Spring heel',[-4-p.springTravel,-127,0],0],['Lift tab',tab,1],['Heel pocket',[1.5,-126,0],2]]
 }else if(k===1){
  marks=[['Spring heel',[-4.5,-127.35,0],0],['Tapered key',[-.83,-127.4,9+p.keyTravel],2],['Lift tab',tab,1]]
 }else if(cut){
  const hole=[.68,-109.6+p.rail,0]
  const tooth=[-1.48-p.lift,-109.94+.22*p.lift,.01]
  marks=[['Cross key',[-1.2,-127.4,0],0],[k===5?'Lift here':'Lift tab',tab,1]]
  if(p.rail>9.5)marks.push(['Ramped tooth',tooth,2],['Stem tip',[.8,-116.65+p.rail,0],3])
  else marks.push([k===4?'Tooth seated':'Tooth',tooth,2],[small?'Stem hole':'Stem cross-hole',hole,3])
 }else{
  marks=[['Heel',[-4.4,-126.2,1.3],0],['Lift tab',tab,1],['Key',[-.76,-127.4,10.6],2],['Socket',[-2,-102,1],3]]
 }
 tags.setAttribute('viewBox','0 0 '+W+' '+H)
 tags.innerHTML=marks.map(([text,P,at])=>{
  const [x,y]=point(...P)
  if(x<1||x>W-1||y<2||y>H-2)return ''
  const right=at%2,low=at>1,tx=right?W-16:16,ty=low?H-16:25
  const bx=tx+(right?-1:1)*Math.min(W*.19,text.length*(small?3.15:3.75)),by=ty+(low?-15:8)
  return '<g><path class="leader" d="M'+bx+' '+by+' L'+x+' '+y+'"/><circle class="target" cx="'+x+'" cy="'+y+'" r="3.3"/><text x="'+tx+'" y="'+ty+'" text-anchor="'+(right?'end':'start')+'">'+text+'</text></g>'
 }).join('')
 if(k!==active){
  active=k
  $('chapter').textContent='STEP 0'+(k+1)+' / 07'
  $('heading').textContent=steps[k][2];$('detail').textContent=steps[k][3]
  chapters.forEach((el,i)=>el.setAttribute('aria-pressed',i===k))
  $('stepSelect').value=k
 }
 views.forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===(showcase?'rear':view)))
 $('readout').textContent=k===0?'Spring installation':k===1?'Narrow end first':k===4?'Latched':t>=19.63?'Separated':'Spring lift '+p.lift.toFixed(2)+' mm'
 range.value=Math.round(t*100);range.setAttribute('aria-valuetext',steps[k][2])
}
function camera(){spin=tilt=0;zoom=1}
function resize(){
 W=stage.clientWidth;H=stage.clientHeight
 const scale=Math.min(2,Math.sqrt(1024000/(W*H)))
 canvas.width=Math.round(W*scale);canvas.height=Math.round(H*scale)
 draw()
}
function stop(resume=false){
 running=false;pausedAt=resume;cancelAnimationFrame(req)
 $('play').textContent=resume?'Resume':'Play assembly'
}
function tick(now){
 if(!running)return
 const dt=last?Math.min(.105,(now-last)/1000):0;last=now;t=Math.min(end,t+dt)
 draw()
 if(t>=end)stop()
 else req=requestAnimationFrame(tick)
}
function play(from,to){
 stop();t=from;end=to;running=true;last=0;$('play').textContent='Pause';draw();req=requestAnimationFrame(tick)
}
function seek(k){
 stop(true);camera();t=steps[k][1];end=20
 if(view!=='whole')view='cut'
 draw()
}
$('play').onclick=()=>{if(running)return stop(true);if(pausedAt&&t<end)return play(t,end);camera();view='cut';play(0,20)}
$('insert').onclick=()=>{camera();if(view!=='whole')view='cut';play(6.4,12.55)}
$('release').onclick=()=>{camera();if(view!=='whole')view='cut';play(13.35,20)}
chapters.forEach((el,i)=>el.onclick=()=>seek(i))
$('stepSelect').onchange=e=>seek(+e.target.value)
for(const b of views)b.onclick=()=>{
 if(b.dataset.view==='cut'&&chapter()<2){stop();t=12.55}
 view=b.dataset.view;camera();draw()
}
range.oninput=e=>{t=+e.target.value/100;end=20;stop(t<end);draw()}
$('home').onclick=()=>{camera();draw()}
for(const id of ['in','out'])$(id).onclick=()=>{zoom=clamp(zoom*(id==='in'?1.25:.8),.55,3.5);draw()}
canvas.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.0012),.55,3.5);draw()}
canvas.onpointerdown=e=>{if(e.button!==0)return;canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,spin,tilt]}
canvas.onpointermove=e=>{
 if(!drag)return
 const dx=e.clientX-drag[0],dy=e.clientY-drag[1]
 if(running&&Math.hypot(dx,dy)>4)stop(true)
 spin=drag[2]+dx*.009;tilt=drag[3]+dy*.009;draw()
}
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null}
document.addEventListener('keydown',e=>{
 if(['INPUT','BUTTON','SELECT'].includes(e.target.tagName))return
 if(e.code==='Space'){e.preventDefault();$('play').click()}
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(clamp(active+(e.code==='ArrowLeft'?-1:1),0,steps.length-1))}
})
resize();new ResizeObserver(resize).observe(stage)
window.ready=true
})()
