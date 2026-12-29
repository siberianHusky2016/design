(()=>{
'use strict'
const $=id=>document.getElementById(id),root=$('stage'),canvas=$('model'),tags=$('tags'),slider=$('progress')
const geom=JSON.parse($('geometry').textContent), motion=JSON.parse($('motion').textContent)
const P=geom.params
const {station,x:axis,seat,length,nutHeight,headHeight}=P
const toe=P.toeSlide
const grip=2*seat, extra=length-grip-nutHeight
const nutCenter=-seat-nutHeight/2, headCenter=seat+headHeight/2, tip=seat-length, peak=Math.max(...motion.release.map(x=>x[1]))
const fmt=(v,n=2)=>v.toFixed(n)+' mm', clamp=(x,a=0,b=1)=>Math.max(a,Math.min(x,b)), mix=(a,b,q)=>a+q*(b-a)
const color={body:[.19,.28,.36],rail:[.57,.77,.93],spring:[.99,.48,.12],screw:[.08,.52,.65],nut:[.81,.61,.23]}
for(const [name,m] of Object.entries(geom)){
 if(name==='params')continue
 m.v=new Float32Array(m.v)
 m.f=new Uint32Array(m.f||[])
 m.out=new Float32Array(m.v.length)
}
let W,H,partCut=false
/*RENDER*/
const steps=[
 [0,.15,'Place the spring','Start with the thick heel at the loop end of the pocket. Lower it into the back of the loop. Point the small tooth into the stem socket.','explode'],
 [1.42,2.42,'Engage the ledge','Slide the heel '+fmt(toe)+' toward the stem. Its toe slips under the ledge and the screw holes line up. The ledge prevents the heel from rocking.','latch'],
 [2.6,3.6,'Seat the nut','Slide the nut into its hexagonal pocket. Align the flats and seat the nut fully before you insert the screw.','explode'],
 [4.95,5.5,'Insert the screw','Insert the round-head screw from the opposite side. The shank passes through the loop and the hole in the spring heel.','explode'],
 [7.6,9.95,'Secure the heel','Start the screw by hand. Stop as soon as the head seats. Excess torque can squeeze the printed cheeks. Check that the arm still lifts freely.','bolt'],
 [11,12.2,'Insert the stem','Slide the original stem into the socket. Its end lifts the ramped tooth as it moves past the spring.','latch'],
 [15.3,16.15,'Check the catch','At the stop, the tooth drops into the original stem hole. Pull gently to check retention. The screw remains in the spring heel.','latch'],
 [17,18.75,'Lift the tab','Lift the small tab just until the tooth clears the hole. Leave the screw in place. Excess travel can bend the spring permanently.','latch'],
 [19.15,21.75,'Withdraw the stem','With the tooth clear, slide the stem out. Release the tab after the stem tip passes the tooth.','latch']
]
const tips={
 toe:'<b>Hold the heel down</b><br>Slide the spring toward the stem before you fit the nut. Do not pry the toe over the ledge.',
 bolt:'<b>Hardware fit</b><br>Measure '+fmt(length,3)+' from under the head. The two seats are '+fmt(grip)+' apart. The model uses a '+fmt(nutHeight)+' nut.',
 explode:'<b>Assembly order</b><br>Seat the spring first. The hexagonal pocket holds the nut while the screw enters from the other side.',
 latch:'<b>Quick release</b><br>Only the spring tooth catches the stem. The screw holds the opposite end of the spring inside the loop.',
 whole:'<b>Spring replacement</b><br>Remove the stem. Hold the nut as you remove the screw. Slide the heel toward the loop to free the toe. Lift out the spring.'
}
const controls=[...$('views').children], menu=$('stepSelect')
$('steps').innerHTML=steps.map((s,i)=>'<button data-step="'+i+'"><span>0'+(i+1)+'</span>'+s[2]+'</button>').join('')
menu.innerHTML=steps.map((s,i)=>'<option value="'+i+'">'+(i+1)+' · '+s[2]+'</option>').join('')
const chapters=[...$('steps').children]
let t=9.95, mode='bolt', auto=false, req=0,playing=false,paused=false,until=23,prevTime=0,drag=null,spin=0,tilt=0,zoom=1,active=-1,lastView=''
const chapter=()=>steps.findLastIndex(step=>t>=step[0])
const ease=(a,b)=>{const q=clamp((t-a)/(b-a));return q*q*(3-2*q)}
function sample(points,seq){
 const u=seq.findIndex(v=>t<v)
 if(u===0)return points[0]
 if(u<0)return points.at(-1)
 // The CAD arrays contain equal sample counts for each motion segment.
 const progress=(u-1+ease(seq[u-1],seq[u]))/(seq.length-1)
 const x=clamp(progress)*(points.length-1),i=Math.min(points.length-2,Math.floor(x))
 return points[i].map((v,j)=>mix(v,points[i+1][j],x-i))
}
function state(){
 const leaf=12.6*(1-ease(.28,1.34)),back=toe*(1-ease(1.6,2.34)),nut=-17.5*(1-ease(2.85,4.76))
 const engage=length-grip,run=engage*(1-ease(7.6,9.65))
 const screw=(23.3-engage)*(1-ease(5.08,7.50))+run
 const turn=(run-engage)*2*Math.PI/(25.4/32)
 let rail=18,lift=0
 if(t>=11&&t<=16.4)[rail,lift]=sample(motion.insert,[11.15,12.95,13.76,15.02,15.34,15.87])
 else if(t>16.4&&t<17)rail=0
 else if(t>=17)[rail,lift]=sample(motion.release,[17.1,18.45,19.27,21.04,21.58,22.62])
 return {leaf,back,nut,screw,turn,rail,lift}
}
function draw(){
 if(!W||!H)return
 const p=state(),k=chapter(), small=W<540
 if(auto)mode=steps[k][4]
 const bolt=mode==='bolt', cut=mode==='latch', wide=mode==='whole', exploded=mode==='explode'
 partCut=cut||bolt
 const side=cut||wide,toeView=cut&&k===1
 // Local coordinates: Z is the bolt axis. The section looks down the Y
 // axis. The assembly faces the rear of the boot. Both are orthographic.
 let center=wide?133:toeView?125.6:cut?114:bolt?station:121.4
 let yaw=bolt?0:cut?0:wide?-.14:-.59
 let pitch=bolt?0:cut?0:wide?.405:.17
 let roll=exploded?-.19:0
 const travel=Math.max(p.screw,-p.nut)
 let width=wide?121:toeView?26:cut?46:bolt?31:48
 let height=wide?58:toeView?18:cut?20:bolt?18:40
 if(bolt){
  width=Math.max(width,2*Math.max(p.screw+headCenter+3.6,-p.nut-nutCenter+4))
  height+=p.leaf*1.65
 }else if(exploded){
  width+=travel*1.18
  height+=p.leaf*1.38
 }else if(wide){height+=travel*.91}
 const fh=1.045*Math.max(width*H/W,height)/zoom,fw=fh*W/H
 const ca=Math.cos(yaw+spin),sa=Math.sin(yaw+spin),cb=Math.cos(pitch+tilt),sb=Math.sin(pitch+tilt),cr=Math.cos(roll),sr=Math.sin(roll)
 function point(x,y,z){
  const a=side?y+center:z,b=bolt?x:side?-x:y+center,c=bolt?y+center:side?z:-x
  const A=a*ca+c*sa,B=b*cb-(c*ca-a*sa)*sb
  return [W*(.5+(cr*A-sr*B)/fw),H*(.5-(sr*A+cr*B)/fh)]
 }
 const draws=[]
 function add(key,kind,dx=0,dy=0,dz=0,rotation=0){
  const m=geom[key],v=m.v,out=m.out,other=geom[key+'Up']?.v,deflection=p.lift/peak
  const co=Math.cos(rotation),si=Math.sin(rotation)
  for(let i=0;i<v.length;i+=3){
   let x=v[i],y=v[i+1],z=v[i+2]+dz
   if(other){x+=deflection*(other[i]-x);y+=deflection*(other[i+1]-y)}
   if(rotation){const rx=x-axis,ry=y+station;x=axis+rx*co-ry*si;y=-station+rx*si+ry*co}
   x+=dx;y+=dy
   const a=side?y+center:z,b=bolt?x:side?-x:y+center,c=bolt?y+center:side?z:-x
   const A=a*ca+c*sa,D=c*ca-a*sa,B=b*cb-D*sb
   out[i]=2*(cr*A-sr*B)/fw;out[i+1]=2*(sr*A+cr*B)/fh;out[i+2]=D*cb+b*sb
  }
  draws.push({v:out,f:m.f,color:color[kind],alpha:1,railCut:key==='sectionRail'?v:null})
 }
 if(bolt){
  add('crossBody','body')
  add('crossSpring','spring',-p.leaf)
  add('crossNut','nut',0,0,p.nut)
  add('crossScrew','screw',0,0,p.screw)
 }else{
  add(cut?'sectionBody':'body','body')
  add(cut?'sectionRail':'rail','rail',0,p.rail)
  add(cut?'sectionSpring':'spring','spring',-p.leaf,-p.back)
  if(cut){
   if(p.screw+tip<=0)add('sectionScrew','screw',0,0,p.screw)
  }else{
   add('screw','screw',0,0,p.screw,p.turn)
  }
  if(!toeView)add('nut','nut',0,0,p.nut)
 }
 renderCPU(canvas,draws,canvas.width,canvas.height,fh)
 let marks=[],lines=''
 const start=[axis,-station,p.nut+nutCenter],end=[axis,-station,p.screw+headCenter]
 const heel=[-3.85-p.leaf,-station-p.back,0],tab=[-4.24-p.leaf-1.56*p.lift,-105-p.back,0]
 if(bolt){
  const aligned=Math.abs(spin)<.03&&Math.abs(tilt)<.03
  if(aligned&&p.screw<.01&&Math.abs(p.nut)<.01&&zoom<1.17){
   const y=point(6.4,-station,0)[1]-16,l=point(0,-station,-seat)[0],r=point(0,-station,seat)[0]
   if(l>12&&r<W-12&&y>27&&r-l>45){
    const cx=(l+r)/2
    lines+='<path class="measure" d="M'+l+' '+(y+9)+'v-15M'+r+' '+(y+9)+'v-15M'+l+' '+y+'H'+r+'m-5 -3l5 3-5 3M'+l+' '+y+'l5 -3m-5 3l5 3"/>'
    lines+='<text class="dim" x="'+cx+'" y="'+(y-8)+'" text-anchor="middle">'+fmt(grip)+'</text>'
   }
  }
  marks=[['Hex nut',[axis+2.85,-station,p.nut+nutCenter],0],['Screw head',[axis+1.32,-station,p.screw+headCenter],1],[p.screw<.02?fmt(extra,3)+' past nut':'Shank',[axis,-station,tip+p.screw+.11],2],['Spring heel',[-3.6-p.leaf,-station,.99],3]]
 }else if(exploded){
  marks=[['Hex nut',start,0],['⅜ in screw',end,1],['Spring heel',heel,2],['Thumb loop',[-1,-132,10],3]]
  if(travel>9){
   const [l,y]=point(axis,-station,p.nut+nutCenter+1.7),[r,z]=point(axis,-station,tip+p.screw-.2)
   const [d,h]=point(axis,-station,-12.6),[f,j]=point(axis,-station,12.6)
   if(p.nut< -10)lines+='<path class="axis" d="M'+l+' '+y+'L'+d+' '+h+'"/>'
   if(p.screw>19.5)lines+='<path class="axis" d="M'+r+' '+z+'L'+f+' '+j+'"/>'
  }
 }else if(wide){
  marks=[['Thumb loop',[-1.5,-169,15.4],0],['Stem',[0,-95,0],1],['Head recess',[.55,-station,11.6],2],['Lift tab',tab,3]]
 }else if(toeView){
  marks=[['Spring heel',[-3.7,-station-p.back,0],0],['Ledge',[-1.75,-121.33,0],1],['Screw hole',[axis,-station-p.back,0],2],['Heel toe',[.55,-122.05-p.back,0],3]]
 }else{
  marks=[['Screw through heel',[axis,-station,0],0],['Lift tab',tab,1],['Tooth',[-1.44-p.lift,-109.99+.22*p.lift,0],2],p.rail>9.5?['Stem tip',[.84,-116.68+p.rail,0],3]:[small?'Stem hole':'Original stem hole',[.64,-109.6+p.rail,0],3]]
 }
 tags.setAttribute('viewBox','0 0 '+W+' '+H)
 tags.innerHTML=lines+marks.map(([text,P,at])=>{
  const [x,y]=point(...P)
  if(x<0||x>W||y<0||y>H)return ''
  const right=at%2===1,low=at>1,tx=right?W-14:14,ty=low?H-15:23
  const bx=tx+(right?-1:1)*Math.min(W*.195,text.length*(small?3.0:3.65)),by=ty+(low?-14:7)
  return '<g><path class="leader" d="M'+bx+' '+by+' L'+x+' '+y+'"/><circle class="target" cx="'+x+'" cy="'+y+'" r="3.05"/><text x="'+tx+'" y="'+ty+'" text-anchor="'+(right?'end':'start')+'">'+text+'</text></g>'
 }).join('')
 if(active!==k){
  active=k
  $('chapter').textContent='STEP 0'+(k+1)+' / 09'
  $('heading').textContent=steps[k][2];$('detail').textContent=steps[k][3]
  menu.value=k;chapters.forEach((b,i)=>b.setAttribute('aria-pressed',i===k))
 }
 const hint=toeView?'toe':mode
 if(hint!==lastView){
  lastView=hint
  $('tip').innerHTML=tips[hint]
  controls.forEach(b=>b.setAttribute('aria-pressed',b.dataset.view===mode))
 }
 $('readout').textContent=bolt?(p.screw>.01?'Approach '+fmt(p.screw):'Seated · '+fmt(extra,3)+' past nut'):k===0?'Spring heel':k===1?'Slide '+fmt(toe)+' toward stem':k===2?'Nut first':k===3?'Align the screw':k===4?'Hand snug':k===6?'Latched':t>=22.6?'Released':'Spring lift '+fmt(p.lift)
 slider.value=Math.round(t*100);slider.setAttribute('aria-valuetext',steps[k][2])
}
function reset(){spin=tilt=0;zoom=1}
function resize(){
 W=root.clientWidth;H=root.clientHeight
 const scale=Math.min(2,Math.sqrt(1080000/(W*H)))
 canvas.width=Math.round(W*scale);canvas.height=Math.round(H*scale)
 draw()
}
function stop(resume=false){
 playing=false;paused=resume;cancelAnimationFrame(req);$('play').textContent=resume?'Resume':'Play assembly'
}
function tick(now){
 if(!playing)return
 t=Math.min(until,t+(t<2.6?.48:1)*(prevTime?Math.min(.12,(now-prevTime)/1000):0))
 prevTime=now;draw()
 if(t>=until)stop();else req=requestAnimationFrame(tick)
}
function play(a,b,view){
 stop();t=a;until=b;auto=view==='auto';mode=auto?steps[chapter()][4]:view;reset()
 if(matchMedia('(prefers-reduced-motion: reduce)').matches){t=b===23?9.95:b;draw();return}
 prevTime=0;playing=true;$('play').textContent='Pause';draw();req=requestAnimationFrame(tick)
}
function seek(i){
 stop(true);auto=true;reset();t=steps[i][1];until=23;draw()
}
$('play').onclick=()=>{if(playing)return stop(true);if(paused&&t<until)return play(t,until,auto?'auto':mode);play(0,23,'auto')}
$('fit').onclick=()=>play(2.7,10.65,'bolt')
$('insert').onclick=()=>play(10.88,16.45,mode==='whole'?'whole':'latch')
$('release').onclick=()=>play(16.7,23,mode==='whole'?'whole':'latch')
controls.forEach(b=>b.onclick=()=>{
 stop();auto=false;reset();mode=b.dataset.view
 if(mode==='explode')t=.12
 if(mode==='whole')t=16.15
 if(mode==='bolt')t=9.95
 if(mode==='latch')t=16.15
 draw()
})
chapters.forEach((b,i)=>b.onclick=()=>seek(i))
menu.onchange=e=>seek(+e.target.value)
slider.oninput=e=>{
 stop(true);t=+e.target.value/100;until=23
 if(mode!=='whole'){auto=true;reset()}
 draw()
}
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
if(controls.some(b=>b.dataset.view===hash)){mode=hash;t=mode==='explode'?.12:mode==='bolt'?9.95:16.15}
resize();new ResizeObserver(resize).observe(root)
window.ready=true
})()
