(()=>{
'use strict'
const $=id=>document.getElementById(id),canvas=$('model'),stage=$('stage'),tags=$('tags'),range=$('progress')
const D=JSON.parse($('geometry').textContent),P=D.params
const clamp=(v,a=0,b=1)=>Math.max(a,Math.min(b,v)),mix=(a,b,t)=>a+(b-a)*t
const ratio=(v,a,b)=>clamp((v-a)/(b-a)),smooth=(v,a,b)=>{const x=ratio(v,a,b);return x*x*(3-2*x)}
const colors={white:[.87,.92,.97],spacer:[.76,.84,.92],blue:[.095,.39,.78],ring:[.89,.37,.075],steel:[.64,.71,.79],bar:[.16,.223,.288],wire:[.39,.47,.55],pin:[.053,.625,.52]}
for(const arr of [D.common,D.old,D.pins,D.bars,D.detail,D.solid])for(const m of arr){
  m.v=new Float32Array(m.v);m.f=new Uint32Array(m.f)
  if(m.press)m.press=new Float32Array(m.press)
  m.out=new Float32Array(m.v.length)
}
let partCut=false
/*RENDER*/
const fmt=v=>v.toFixed(2)+' mm'
const opening=P.end-P.seat
const text={
 compare:[
  ['Width view','Compare the outside width','Both heads use the same bridge, lobes, bushings and O-rings. The printed version replaces two screws, two nuts and the original end plates.'],
  ['Three-quarter view','See the smaller plates','The two black plates each span both axles. Their outer faces sit '+fmt(P.plate)+' from the white bushing flanges. Green identifies the printed shafts.'],
  ['Screw side','Compare the two ends','The metal version uses round screw heads. The printed version has two split ends recessed into the plate. Each end has two hooks.'],
  ['Nut side','Inspect the reverse face','The hex nuts disappear. Both sides of the printed version now use the same plate and the same hook shape.']
 ],
 build:[
  ['Align','Align both axles','Point both bed flats toward the thumb loop. The original grooved bushings still guide the lobes. The orange O-rings stay on the bushings.'],
  ['Slide through','Center the two shafts','Slide the relaxed tips through the bores. Center both shafts so the tips project equally on each side of the head.'],
  ['Fit the plates','Face the pockets outward','Align both plate openings with the splits. Hold the far plate steady and press evenly across the two ends.'],
  ['Check the hooks','Check all four tips','Each pair of hooks must spring apart behind its ledge. Stop if a hook stays closed, a plate tilts or a lobe binds.']
 ],
 snap:[
  ['Approach','Align the tapered nose','This section passes through one axle and the center of its end plate. The narrow nose enters the opening first.'],
  ['Compress','The hooks close inward','The plate moves over the tapered nose. Each arm bends toward the center of the split. The model allows '+fmt(P.squeeze)+' of inward motion per hook at its shoulder.'],
  ['Pass the ledge','Both shoulders clear','The narrower throat holds the hooks together as their shoulders pass the ledge. The deep outer pocket gives them room to reopen.'],
  ['Seat','The shoulders catch','Both hooks spring outward. Each shoulder overlaps its ledge by '+fmt(P.radius-P.throat)+'. The tips sit '+fmt(P.seat+P.plate-P.end)+' below the outer surface when the plate is seated.']
 ]
}
const notes={
 compare:'<b>'+fmt(P.short-P.snap)+' narrower</b><br>The comparison uses 1½ in #6-32 through-screws. The released lobe span stays at 36.00 mm.',
 build:'<b>Check the dry fit by hand</b><br>The model holds the lobe stack in place to show the axle path. Do not force the tips or pry a seated plate off.',
 snap:'<b>Nominal motion only</b><br>Each seated plate has '+fmt(P.play)+' of travel before it bears on the hooks. Actual springback, friction and wear depend on the print.'
}
let mode='compare',amount=.29,spin=0,tilt=0,zoom=1,W=0,H=0,open=true,running=false,req=0,last=0,drag=null,step=-1
const buttons=[...$('views').children],pane=document.createElement('canvas')
const stops={compare:[.5,.29,0,1],build:[.03,.31,.64,1],snap:[.02,.34,.69,1]}
const legends={compare:[['bar','End plates'],['steel','Metal fasteners'],['pin','Printed axles']],build:[['pin','Printed axles'],['bar','End plates'],['ring','O-rings']],snap:[['pin','Split tip'],['bar','End plate']]}
function scaleTo(width,height,limitX,limitY){return Math.min(width/limitX,height/limitY)*zoom}
function startMode(name){
 mode=name;step=-1;reset()
 $('shell').className=name
 for(const b of buttons)b.setAttribute('aria-pressed',b.dataset.mode===mode)
 $('note').innerHTML=notes[mode]
 $('steps').innerHTML=text[mode].map((row,i)=>'<button type="button" data-step="'+i+'"><span>0'+(i+1)+'</span>'+row[0]+'</button>').join('')
 for(const b of $('steps').children)b.onclick=()=>{stop();reset();amount=stops[mode][+b.dataset.step];draw();setButton()}
 $('legend').innerHTML=legends[mode].map(([k,txt])=>'<span><i style="background:rgb('+colors[k].map(c=>Math.round(c*255)).join(',')+')"></i>'+txt+'</span>').join('')
 $('second').textContent=mode==='compare'?'Snap close-up':mode==='build'?'Show snap':'Show assembly'
 $('toggle').textContent=mode==='compare'?'Width view':mode==='build'?'Separate parts':open?'Show solid tip':'Show cutaway'
 range.setAttribute('aria-label',mode==='compare'?'Shared rotation from screw side to nut side':mode==='build'?'Insert both axles and fit the plates':'Move the end plate over one split tip')
 canvas.setAttribute('aria-label',mode==='compare'?'Screw and printed axle heads at one scale. Drag to turn both.':mode==='build'?'Two printed axles move through the head. Identical plates close over their ends.':'One split axle tip compresses and catches behind the plate.')
 setButton()
}
function copy(i){
 if(i===step)return
 step=i
 $('chapter').textContent=mode==='compare'?'SAME SCALE   /   BLUE .3':(mode==='build'?'ASSEMBLY':'SNAP DETAIL')+'    /    0'+(step+1)
 $('heading').textContent=text[mode][i][1];$('copy').textContent=text[mode][i][2]
 for(const b of $('steps').children)b.setAttribute('aria-pressed',+b.dataset.step===i)
}
function layout(){
 W=stage.clientWidth;H=stage.clientHeight
 const scale=Math.min(2,Math.sqrt(1150000/(W*H)))
 canvas.width=Math.round(W*scale);canvas.height=Math.round(H*scale)
}
function label(x,y,txt,c='text',anchor='middle'){
 return '<text x="'+x+'" y="'+y+'" class="'+c+'" text-anchor="'+anchor+'">'+txt+'</text>'
}
function leader([x,y],title,id){
 if(x<0||x>W||y<0||y>H)return ''
 const right=id%2,low=id>=2,tx=right?W-16:16,ty=low?H-16:25
 const a=tx+(right?-1:1)*Math.min(title.length*3.5,W*.21)
 return '<path class="marker" d="M'+a+' '+(ty+(low?-16:7))+' L'+x+' '+y+'"/><circle class="target" cx="'+x+'" cy="'+y+'" r="3.3"/>'+label(tx,ty,title,'text',right?'end':'start')
}
function projection(yaw,pitch,cx,cy,zMid,unit,detail=false){
 const c=Math.cos(yaw),s=Math.sin(yaw),f=Math.cos(pitch),g=Math.sin(pitch)
 const out=[]
 function place(x,y,z){
  const a=detail?z-zMid:x,b=detail?x:y,d=detail?y:z-zMid,xx=c*a+s*d,zz=c*d-s*a
  return [cx+unit*xx,cy-unit*(f*b-g*zz)]
 }
 function add(m,dx=0,dz=0,squeeze=0,color=m.color){
  const pos=m.v,v=m.out
  for(let i=0;i<pos.length;i+=3){
   const x=(squeeze?mix(pos[i],m.press[i],squeeze):pos[i])+dx,y=pos[i+1],z=pos[i+2]+dz-zMid
   const a=detail?z:x,b=detail?x:y,d=detail?y:z
   const xx=c*a+s*d,zz=c*d-s*a
   v[i]=2*(cx+unit*xx)/W-1
   v[i+1]=1-2*(cy-unit*(f*b-g*zz))/H
   v[i+2]=g*b+f*zz
  }
  out.push({v,f:m.f,color:colors[color],alpha:1})
 }
 return {place,add,out}
}
function squeeze(d){
 // The ramp leads the 3D tip through the throat. Keep both hooks inward
 // until their shoulders clear the ledge, then release over the plate play.
 return ratio(d,2.55,1.75)*ratio(d,.02,.11)
}
function approach(t){
 if(t<.24)return mix(4,2.55,smooth(t,0,.24))
 if(t<.44)return mix(2.55,1.75,smooth(t,.24,.44))
 if(t<.77)return mix(1.75,.11,smooth(t,.44,.77))
 return mix(.11,0,smooth(t,.77,.91))
}
function draw(){
 if(!W||!H)return
 const arr=[],mess=[],t=amount,small=W<500
 partCut=mode==='snap'&&open
 tags.setAttribute('viewBox','0 0 '+W+' '+H)
 if(mode==='compare'){
  const stack=small,tw=stack?W:W/2,th=stack?H/2:H,scale=scaleTo(tw,th-58,58,52)
  const yaw=t*Math.PI, pitch=.19*Math.sin(2*yaw)+tilt
  const margin=stack?17:22
  const cw=Math.ceil(canvas.width*(tw/W)),ch=Math.ceil(canvas.height*(th/H))
  if(pane.width!==cw||pane.height!==ch){pane.width=cw;pane.height=ch}
  const context=canvas.getContext('2d');context.clearRect(0,0,canvas.width,canvas.height)
  mess.push(stack?'<path class="divider" d="M12 '+th+'H'+(W-12)+'"/>':'<path class="divider" d="M'+tw+' 20V'+(H-20)+'"/>')
  for(const i of [0,1]){
   const cx=tw/2+(stack?0:tw*i),top=stack?th*i:0,cy=top+50+(th-58)*.32
   const a=projection(yaw,pitch,cx,cy,0,scale)
   for(const m of D.common)a.add(m)
   if(!i){for(const m of D.old)a.add(m)}
   else{for(const m of D.pins)a.add(m,m.x);for(const m of D.bars)a.add(m)}
   // Restrict the two canvases to their own columns even under large zoom.
   for(const q of a.out){
    const v=q.v,axis=stack?1:0,shift=stack?(i?1:-1):(i?-1:1)
    for(let j=axis;j<v.length;j+=3)v[j]=v[j]*2+shift
   }
   renderCPU(pane,a.out,cw,ch,th/scale)
   context.drawImage(pane,stack?0:i*cw,stack?i*ch:0)
   mess.push(label(cx,top+margin,i?'Printed axles':'1½ in screws'))
   const dim=i?P.snap:P.short
   const y=top+margin+(stack?17:21),edge=Math.min(tw/2-14,dim/2*scale),gap=stack?39:49
   if(edge>gap+9)mess.push('<path class="marker" d="M'+(cx-edge)+' '+(y-8)+'v10m0 -5H'+(cx-gap)+' M'+(cx+edge)+' '+(y-8)+'v10m0 -5H'+(cx+gap)+'"/>')
   mess.push(label(cx,y+2,fmt(dim),'measure'))
  }
  copy(t<.10?2:t>.90?3:Math.abs(t-.5)<.07?0:1)
  $('caption').textContent='Rotation '+Math.round(t*180)+'°'
 }else if(mode==='build'){
  const retreat=39*(1-smooth(t,.08,.48))
  const d=t<.68?mix(16,4,smooth(t,.54,.68)):approach(ratio(t,.68,.98))
  const scale=scaleTo(W,H,87-19*smooth(t,.65,1),50)
  const view=projection(1.19+.06*Math.sin(t*3)+spin,.23+tilt,W/2,H*.445,-retreat*.45,scale)
  for(const m of D.common)view.add(m)
  for(const m of D.pins)view.add(m,m.x,-retreat,squeeze(d))
  if(t>=.48)D.bars.forEach((m,i)=>view.add(m,0,i?-d:d))
  arr.push(...view.out)
  if(t<.48){
   mess.push(leader(view.place(P.half,0,-retreat-8),'24  Printed axles',0))
   mess.push(leader(view.place(-P.half,0,15.4),'10  Outer bushings',1))
   mess.push(leader(view.place(0,-16,0),'01  Bridge',3))
  }else{
   mess.push(leader(view.place(P.half,0,-P.seat-d-1.5),'25  End plate',0))
   mess.push(leader(view.place(-P.half,0,P.seat+d+1.5),'25  End plate',1))
   if(t<.87)mess.push(leader(view.place(-P.half,0,P.end),'Split tip',3))
  }
  copy(t<.13?0:t<.48?1:t<.93?2:3)
  $('caption').textContent=retreat>.01?'To center  '+fmt(retreat):'Plate gap  '+fmt(d)
 }else{
  const d=approach(t),q=squeeze(d),center=(P.root+P.seat+P.plate+d)/2
  const scale=scaleTo(W,H-60,19,10.5)
  const view=projection(spin,tilt,W/2,H*.50,center,scale,true)
  const [axle,cap]=open?D.detail:D.solid
  view.add(axle,0,0,q);view.add(cap,0,d)
  arr.push(...view.out)
  mess.push(leader(view.place(-.70,0,P.root+.4),'Split root',2))
  mess.push(leader(view.place(2.75,0,P.seat+d+.65),'Plate',1))
  mess.push(leader(view.place(P.radius-P.squeeze*q-.11,0,P.shoulder+.15),'Hook',0))
  mess.push(leader(view.place(-P.throat-.2,0,P.seat+P.floor+d),'Ledge',3))
  copy(t<.24?0:t<.44?1:t<.85?2:3)
  $('caption').textContent=fmt(P.squeeze*q)+' per hook'
 }
 if(mode!=='compare')renderCPU(canvas,arr,canvas.width,canvas.height,H/(mode==='build'?scaleTo(W,H,87-19*smooth(t,.65,1),50):scaleTo(W,H-60,19,10.5)))
 tags.innerHTML=mess.join('')
 range.value=Math.round(t*1000)
 range.setAttribute('aria-valuetext',$('caption').textContent)
}
function reset(){spin=0;tilt=0;zoom=1}
function stop(){cancelAnimationFrame(req);running=false;last=0;setButton()}
function setButton(){$('play').textContent=running?'Pause':mode==='compare'?'Play assembly':amount>=.999?'Replay':amount>0?'Resume':mode==='build'?'Insert axles':'Fit plate'}
function show(name,q){stop();startMode(name);amount=q;layout();draw();setButton()}
function tick(now){
 if(!running)return
 if(!last)last=now
 amount=clamp(amount+Math.min(110,now-last)/(mode==='build'?10500:7400));last=now
 draw();if(amount>=1)stop();else req=requestAnimationFrame(tick)
}
function play(){
 if(running){stop();return}
 if(mode==='compare')show('build',0)
 if(amount>=.999)amount=0
 if(matchMedia('(prefers-reduced-motion: reduce)').matches){amount=1;draw();setButton();return}
 running=true;setButton();req=requestAnimationFrame(tick)
}
$('play').onclick=play
$('second').onclick=()=>{show(mode==='snap'?'build':'snap',0);play()}
$('toggle').onclick=()=>{
 stop();reset()
 if(mode==='snap'){open=!open;if(!open){spin=.35;tilt=.27}$('toggle').textContent=open?'Show solid tip':'Show cutaway'}
 else amount=mode==='compare'?.5:0
 draw();setButton()
}
for(const b of buttons)b.onclick=()=>{open=true;show(b.dataset.mode,{compare:.29,build:.52,snap:.98}[b.dataset.mode])}
range.oninput=()=>{stop();amount=+range.value/1000;draw();setButton()}
$('in').onclick=()=>{zoom=clamp(zoom*1.18,.58,3);draw()}
$('out').onclick=()=>{zoom=clamp(zoom/1.18,.58,3);draw()}
$('home').onclick=()=>{reset();if(mode==='compare')amount=.29;draw()}
canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,spin,tilt,amount]}
canvas.onpointermove=e=>{if(!drag)return;const x=e.clientX-drag[0],y=e.clientY-drag[1];if(Math.abs(x)+Math.abs(y)>3)stop();if(mode==='compare')amount=clamp(drag[4]+x*.004);else spin=drag[2]+x*.011;tilt=drag[3]+y*.011;draw()}
canvas.onpointerup=canvas.onpointercancel=()=>{drag=null}
canvas.onwheel=e=>{e.preventDefault();zoom=clamp(zoom*Math.exp(-e.deltaY*.00135),.58,3);draw()}
document.addEventListener('keydown',e=>{if(['BUTTON','INPUT'].includes(e.target.tagName))return;if(e.code==='Space'){e.preventDefault();play()}if(e.code==='Home')$('home').click()})
new ResizeObserver(()=>{layout();draw()}).observe(stage)
const route=location.hash.slice(1);show(['snap','build'].includes(route)?route:'compare',route==='snap'?1:route==='build'?.52:.29);window.ready=true
})()
