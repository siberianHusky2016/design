(()=>{
'use strict'
const $=id=>document.getElementById(id)
const root=$('stage'),canvas=$('model'),tags=$('tags'),slider=$('progress')
const geom=JSON.parse($('geometry').textContent), P=geom.params
const {station,seat,length,nutHeight,headHeight,tip,offset,withdraw,slope,rampStart}=P
const travel=P.draw, gap0=travel/slope, pitch=25.4/32, threads=length-2*seat
const tipX=length-seat,nutCenter=seat+nutHeight/2,headCenter=-seat-headHeight/2
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x))
const mm=(a,n=2)=>a.toFixed(n)+' mm'
const color={body:[.19,.28,.36],rail:[.55,.78,.94],screw:[.04,.57,.53],nut:[.53,.46,.72],wedge:[1,.69,.13]}
for(const [key,m] of Object.entries(geom)){
 if(key==='params')continue
 m.v=new Float32Array(m.v);m.f=new Uint32Array(m.f);m.out=new Float32Array(m.v.length)
}
let W,H,partCut=false
/*RENDER*/
const A=12.8,B=16.8,END=27
const steps=[
 [0,1.6,'Insert the stem','Slide the stem into the loop with the ramp toward the marked face. The model leaves a small gap at the stop to show the draw.','explode'],
 [3.15,4.85,'Fit the wedge','Place the printed wedge in the pocket on the marked face. The slope faces the stem. The flat face supports the nut.','explode'],
 [6,7.1,'Add the hex nut','Set the plain hex nut against the flat face of the wedge. The walls of the pocket keep the nut from turning.','explode'],
 [8.15,9.55,'Insert the screw','Insert the round-head screw from the back. The shank passes through the wedge and meets the nut.','bolt'],
 [10.2,11.8,'Seat the screw head','Start the threads by hand. The screw advances until its head touches the seat. The nut and wedge still have room to move.','driver'],
 [A,A,'Draw the stem in','Tighten with a hand driver. The nut presses the wedge inward. The angled faces push the stem toward the stop.','ramp'],
 [B,17.45,'Stop at contact','Stop as soon as the stem feels snug. Extra torque can crush the plastic. The model shows contact at the stop, with no further turn.','ramp'],
 [18,19.8,'Back out the screw','Hold the nut and turn the screw counterclockwise. The wedge stays in its pocket until you lift it out.','bolt'],
 [22.1,23.85,'Remove the wedge','Lift the nut, then the wedge. Pull the stem straight out only after the wedge clears the ramp.','explode']
]
const tips={
 ramp:'<b>Watch the last half turn</b><br>Drag from Loose to Snug, or press Tighten. The colored strip marks the gap at actual model scale. Printed fit can vary.',
 bolt:'<b>Through the screw axis</b><br>The head stays against its seat during the final turn. The nut moves toward the head. The stem sits outside this section. Select Ramp section to see the contact.',
 explode:'<b>Five parts</b><br>Use the matching stem, loop and wedge with one #6-32 × ⅜ in round-head screw and a plain hex nut.',
 driver:'<b>Driver side</b><br>Each full turn advances the thread by '+mm(pitch,3)+'. The model shows the final '+(travel/pitch).toFixed(2)+' turn in slow motion. Stop as soon as the stem feels snug.',
 whole:'<b>Removal</b><br>Back out the screw. Remove the nut and wedge before you withdraw the stem. The printed axles stay in place.'
}
const views=[...$('views').children],menu=$('stepSelect')
$('steps').innerHTML=steps.map((v,i)=>'<button data-step="'+i+'"><span>0'+(i+1)+'</span>'+v[2]+'</button>').join('')
menu.innerHTML=steps.map((v,i)=>'<option value="'+i+'">0'+(i+1)+' · '+v[2]+'</option>').join('')
const chapters=[...$('steps').children]
let t=A,mode='ramp',auto=false,playing=false,paused=false,until=B,frame=0,prev=0
let spin=0,tilt=0,zoom=1,drag=null,active=-1,lastMode='',control='tighten'
function chapter(){return steps.findLastIndex(s=>s[0]<=t)}
function ease(a,b){const x=clamp((t-a)/(b-a));return x*x*(3-2*x)}
function state(){
 const progress=clamp((t-A)/(B-A))
 const gap=gap0*(1-progress),lift=travel*(1-progress)
 const separation=1-ease(.25,3.02)+ease(24.96,26.94)
 const rail=gap+(withdraw-gap)*separation
 const wedge=lift+16.0*(1-ease(3.35,5.82)+ease(23.62,24.86))
 const nut=lift+29.5*(1-ease(6.12,8)+ease(22.18,23.49))
 // The head first reaches its seat. The remaining relative screw travel
 // comes exclusively from the nut and wedge. Neither returns by itself.
 const threadRun=(threads-travel)*ease(10.2,12.62)+travel*progress-threads*ease(18.1,20.58)
 const screw=-29*(1-ease(8.24,10.14)+ease(20.68,22.03))-
    (threads-travel)*ease(8.24,10.14)*(1-ease(10.2,12.62))-
    threads*ease(18.1,20.58)*(1-ease(20.68,22.03))
 return {progress,gap,lift,separation,rail,wedge,nut,screw,turn:threadRun*2*Math.PI/pitch}
}
function draw(){
 if(!W||!H)return
 const p=state(),k=chapter()
 if(auto)mode=steps[k][4]
 const ramp=mode==='ramp', bolt=mode==='bolt', exploded=mode==='explode'
 const whole=mode==='whole',driver=mode==='driver',small=W<540
 partCut=ramp||bolt
 const unrotated=Math.abs(spin)+Math.abs(tilt)<.03
 // View the sliced parts from -Z. The draw direction is right, nut motion down.
 const middle=whole?135:exploded?station-4-10*p.separation:station-(ramp?.55:0)
 const spread=bolt?Math.max(0,-p.screw):0
 const normalCenter=bolt?-spread/2:0
 const field=ramp?23:bolt?22:exploded?53+Math.abs(p.screw)*.63:whole?121:31
 const height=ramp?17.8:bolt?18+spread:exploded?39+13*p.separation:whole?53:20
 const fh=Math.max(field*H/W,height)*1.035/zoom,fw=fh*W/H
 const yaw=(exploded?-.655:whole?.23:driver?-.45:0)+spin
 const pitchAngle=(exploded?-.18:whole?.22:driver?.12:0)+tilt
 const roll=exploded?-.08:0,ca=Math.cos(yaw),sa=Math.sin(yaw),cb=Math.cos(pitchAngle),sb=Math.sin(pitchAngle),cr=Math.cos(roll),sr=Math.sin(roll)
 const axisZ=bolt?offset:0, xo=driver?offset:0
 function transform(x,y,z,out,n){
   const a=exploded?x:-(y+middle),b=exploded?y+middle:partCut?x-normalCenter:z-xo
   const c=exploded?-z:partCut?axisZ-z:-x
   const u=a*ca+c*sa,d=c*ca-a*sa,v=b*cb-d*sb
   out[n]=2*(u*cr-v*sr)/fw;out[n+1]=2*(u*sr+v*cr)/fh;out[n+2]=d*cb+b*sb
 }
 function project(x,y,z){
   const out=[];transform(x,y,z,out,0)
   return [W*(.5+out[0]/2),H*(.5-out[1]/2)]
 }
 const draws=[]
 function add(kind,dx=0,dy=0,rotation=0){
   const key=partCut?(ramp?'section':'cross')+kind[0].toUpperCase()+kind.slice(1):kind
   const m=geom[key]
   if(!m)return
   const v=m.v,out=m.out,co=Math.cos(rotation),si=Math.sin(rotation)
   for(let i=0;i<v.length;i+=3){
     let x=v[i]+dx,y=v[i+1]+dy,z=v[i+2]
     if(rotation){const Y=y+station,Z=z-offset;y=-station+Y*co-Z*si;z=offset+Y*si+Z*co}
     transform(x,y,z,out,i)
   }
   draws.push({v:out,f:m.f,color:color[kind],alpha:1})
 }
 add('body');add('rail',0,p.rail);add('wedge',p.wedge);add('nut',p.nut)
 add('screw',p.screw,0,partCut?0:p.turn)
 renderCPU(canvas,draws,canvas.width,canvas.height,fh)
 let marks=[],lines=''
 const screw=[headCenter+p.screw,-station,offset],nut=[nutCenter+p.nut,-station,offset]
 function arrow(first,last,color){
   const [x,y]=project(...first),[xx,yy]=project(...last)
   if(x<0||y<0||x>=W||y>=H)return
   const angle=Math.atan2(yy-y,xx-x)*180/Math.PI,len=Math.hypot(xx-x,yy-y),w=small?4:6
   lines+='<path class="motion" style="stroke:'+color+'" transform="translate('+x+' '+y+') rotate('+angle+')" d="M0 0 H'+len+' l-'+w+' -'+w+' m'+w+' '+w+' l-'+w+' '+w+'"/>'
 }
 if(ramp){
   const s=station+rampStart+1.35/slope-p.rail
   marks=[['Printed wedge',[2.65+p.wedge,-station+2.35,0],0],
          ['Ramp',[1.35,-s,0],1],
          ['Stem',[-.60,-station+6.45+p.rail,0],2],
          ['Stop',[-1.3,-tip,0],3]]
   if(unrotated&&p.separation===0&&zoom<=1.6){
     const [x,y]=project(1.9,-tip+p.gap,0),[xx,yy]=project(-1.9,-tip,0)
     const seated=p.gap<.00005,raw=seated?'At stop':mm(p.gap)+' gap'
     if(seated)lines+='<path class="seat" d="M'+xx+' '+y+'V'+yy+'"/>'
     else lines+='<rect class="gap" x="'+x+'" y="'+y+'" width="'+(xx-x)+'" height="'+(yy-y)+'"/>'
     const tx=Math.min(W-63,xx+92),ty=(y+yy)/2-6
     if(tx-xx<64)marks[3][0]=raw
     else if(ty>40&&xx<W-8)lines+='<path class="tagline" style="stroke:#c6d8e3" d="M'+(xx+4)+' '+(ty-3)+'H'+(tx-53)+'"/><text class="tag '+(seated?'active':'')+'" x="'+tx+'" y="'+ty+'" text-anchor="middle">'+raw+'</text>'
     if(!seated){
       arrow([.15,-station+6.8,0],[.15,-station+3.2,0],'#135484')
       arrow([5.49+p.wedge,-station-.35,0],[3.52+p.wedge,-station-.35,0],'#fff')
     }
   }
 }else if(bolt){
   marks=[['Hex nut',[nut[0],-station+2.8,offset],0],['Wedge',[1.65+p.wedge,-station-2.9,offset],1],
     ['Screw head',[screw[0],-station+1.4,offset],2],['Thumb loop',[-4.8,-station-5.5,offset],3]]
   if(unrotated&&zoom<1.3&&p.screw>-.05&&p.lift>.01){
     arrow([seat+p.nut+2.35,-station-2.75,offset],[seat+p.nut+.42,-station-2.75,offset],'#f2f8ff')
   }
 }else if(exploded){
   marks=[['Stem',[.4,-station+Math.max(p.rail,26.5),0],0],['Wedge',[3+p.wedge,-station+.90,5.55],1],
          ['⅜ in screw',screw,2],['Hex nut',[nut[0],nut[1],nut[2]-2.8],3]]
   if(p.nut>9){
     const [x,y]=project(tipX+p.screw,-station,offset),[u,v]=project(nutCenter+p.nut,-station,offset)
     lines+='<path class="axis" d="M'+x+' '+y+' L'+u+' '+v+'"/>'
   }
 }else if(driver){
   marks=[['Driver recess',[-seat-headHeight+p.screw,-station,offset],0],['Thumb loop',[-6,-station-8,offset],1]]
   if(unrotated){
     const [x,y]=project(-seat-headHeight+p.screw,-station,offset),r=5.1*H/fh
     lines+='<path class="motion" style="stroke:#e7f4ff" d="M'+(x-r)+' '+y+'a'+r+' '+r+' 0 0 1 '+(r*2)+' 0l-5 -7m5 7l5 -7"/>'
   }
 }else{
   marks=[['Stem',[0,-91,0],0],['Thumb loop',[-1.5,-163,16],1],['Screw head',screw,2],['Socket',[-3,-133,-9],3]]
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
   active=k;$('chapter').textContent='STEP 0'+(k+1)+' / 0'+steps.length
   $('heading').textContent=steps[k][2];$('detail').textContent=steps[k][3]
   menu.value=k;chapters.forEach((el,i)=>el.setAttribute('aria-pressed',i===k))
 }
 if(mode!==lastMode){
   lastMode=mode;$('tip').innerHTML=tips[mode];views.forEach(el=>el.setAttribute('aria-pressed',el.dataset.view===mode))
 }
 const live=t>=A&&t<=18
 $('turns').textContent=live?(travel*p.progress/pitch).toFixed(2):'—'
 $('advance').textContent=live?mm(travel*p.progress):'—'
 $('gap').textContent=p.separation>.0001?'—':mm(p.gap)
 $('readout').textContent=live?(p.progress===1?'Stem at stop':p.progress===0?'Ready to tighten':'Drawing stem in'):k===0?'Align stem':k<3?'Marked face':k<=4?'Driver side':k===7?'Unthread screw':'Lift parts out'
 slider.value=Math.round(p.progress*1000)
 slider.setAttribute('aria-valuetext',live?(travel*p.progress/pitch).toFixed(2)+' turn, '+mm(p.gap)+' end gap':'Drag to tighten')
}
function reset(){spin=tilt=0;zoom=1}
function resize(){
 W=root.clientWidth;H=root.clientHeight
 const scale=Math.min(2,Math.sqrt(1024000/(W*H)))
 canvas.width=Math.round(W*scale);canvas.height=Math.round(H*scale);draw()
}
const labels={play:'Assembly',release:'Disassemble',tighten:'Tighten'}
function stop(resume=false){
 playing=false;paused=resume;cancelAnimationFrame(frame)
 for(const [id,label] of Object.entries(labels))$(id).textContent=resume&&control===id?'Resume':label
}
function tick(now){
 if(!playing)return
 t=Math.min(until,t+(prev?Math.min(.13,(now-prev)/1000):0));prev=now
 if(t>=until)stop()
 draw()
 if(playing)frame=requestAnimationFrame(tick)
}
function start(a,b,view='auto',resetCam=true){
 stop();t=a;until=b;auto=view==='auto'
 mode=auto?steps[chapter()][4]:view
 if(resetCam)reset()
 if(matchMedia('(prefers-reduced-motion:reduce)').matches){t=b;draw();return}
 prev=0;playing=true;$(control).textContent='Pause';draw();frame=requestAnimationFrame(tick)
}
function seek(i){
 stop();auto=true;reset();t=steps[i][1];draw()
}
for(const id of Object.keys(labels)){
 $(id).onclick=()=>{
   if(id===control&&playing)return stop(true)
   if(id===control&&paused)return start(t,until,auto?'auto':mode,false)
   control=id
   if(id==='play')return start(0,17.5)
   if(id==='release')return start(18,END)
   const keep=t>=A&&t<18&&mode!=='explode'
   start(keep&&t<B?t:A,B,keep?mode:'ramp',!keep)
 }
}
function scrubbing(q){
 stop()
 if(t<A||t>=18||mode==='explode'){reset();mode='ramp'}
 auto=false;t=A+q*(B-A);draw()
}
slider.oninput=e=>scrubbing(+e.target.value/1000)
$('loose').onclick=()=>scrubbing(0)
$('snug').onclick=()=>scrubbing(1)
views.forEach(b=>b.onclick=()=>{
 stop();auto=false;reset();mode=b.dataset.view
 if(mode==='explode')t=0
 else if(t<A||t>=18)t=A
 draw()
})
chapters.forEach((b,i)=>b.onclick=()=>seek(i))
menu.onchange=e=>seek(+e.target.value)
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
 if(e.code==='Space'){e.preventDefault();$(control).click()}
 if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();seek(clamp(active+(e.code==='ArrowRight'?1:-1),0,steps.length-1))}
})
const hash=location.hash.slice(1)
if(views.some(b=>b.dataset.view===hash)){mode=hash;t=mode==='explode'?0:A}
if(hash==='snug')t=B
resize();new ResizeObserver(resize).observe(root)
window.ready=true
})()
