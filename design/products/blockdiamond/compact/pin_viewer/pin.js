(()=>{
'use strict'
const root=document.getElementById('b4-guide-snap')
const svg=root.querySelector('svg'), slider=root.querySelector('[type="range"]')
const phase=root.querySelector('[data-step]'),value=root.querySelector('[data-value]')
const across=root.querySelector('[data-across]'),buttons=Array.from(root.querySelectorAll('[data-action]'))
const cad=JSON.parse(root.querySelector('[data-geometry]').textContent)
const c=(key)=>'var(--gs-'+key+')',clamp=(v,l=0,h=1)=>Math.max(l,Math.min(h,v))
const lerp=(a,b,t)=>a+(b-a)*t,ease=t=>(t=clamp(t),t*t*(3-2*t)),mm=(x,n=2)=>x.toFixed(n)+' mm'
const curves=(ps,fn=(x,y)=>[x,y])=>ps.map(loop=>'M'+loop.map(p=>fn(...p).map(n=>n.toFixed(4)).join(' ')).join('L')+'Z').join('')
const staticPaths={guide:curves(cad.guide),rail:curves(cad.rail)}
const transverse=Object.fromEntries(Object.entries(cad.across).map(([k,ps])=>[k,curves(ps)]))
const plateau=cad.profile.find(q=>q[1]===cad.nominal)
const entrance=cad.profile.findLast(q=>q[1]===cad.nominal)
const relaxed=cad.profile.find(q=>q[0]>entrance[0]&&q[1]===0)
const toolPush=.22, jawFront=cad.shoulder+.16, jawWidth=.26
function profile(d){
 for(let i=1;i<cad.profile.length;i++){
  const a=cad.profile[i-1],b=cad.profile[i]
  if(d<=b[0])return lerp(a[1],b[1],clamp((d-a[0])/(b[0]-a[0])))
 }
 return 0
}
function position(t){
 const q=(a,b)=>ease((t-a)/(b-a))
 const still=plateau[0],on=entrance[0],off=relaxed[0]
 let d=0,b=0,tools=0,back=0,ix=0,detail=''
 if(t<90){d=lerp(cad.move,off,q(0,90));ix=0}
 else if(t<154){d=lerp(off,on,q(90,154));ix=1}
 else if(t<352){d=lerp(on,still,q(154,352));ix=2}
 else if(t<416){d=lerp(still,0,q(352,416));ix=3}
 else if(t<500){ix=4}
 else if(t<=620){d=cad.play*q(500,556)*(1-q(585,620));ix=t<585?5:t<620?6:4}
 else if(t<747){tools=q(620,669);b=cad.bend*q(673,747);ix=t<673?7:8}
 else if(t<780){d=toolPush*q(747,780);tools=1;back=d;b=cad.bend;ix=9}
 else if(t<828){d=toolPush;tools=1-q(780,820);back=toolPush;b=cad.bend;ix=9}
 else if(t<955){d=lerp(toolPush,on,q(828,955));ix=10}
 else if(t<978){d=lerp(on,off,q(955,978));ix=10}
 else{d=lerp(off,cad.move,q(978,1000));ix=t===1000?11:10}
 if(t<620||t>=828)b=profile(d)
 else if(t>=780)b=lerp(cad.bend,profile(d),q(780,808))
 const state=['Align the pin','Tips flex inward','Through the stem','Tips spring open','Locked',t<556?'Pull the head':'Shoulders caught','Reseat the head','Tweezers at the tips','Pinch both arms',t<780?'Push the pin back':'Release the tips','Withdraw the pin','Pin removed'][ix]
 if(ix===4)detail=mm(cad.play)+' axial play'
 else if(ix===5||ix===6)detail=mm(d)+' axial travel'
 else if(ix===7||ix===8||ix===1||ix===3)detail=mm(b,3)+' flex per arm'
 else if(ix===9)detail=mm(d)+' push'
 else if(ix===11)detail='Guide free'
 else detail=mm(d)+(ix===10?' out':' to seat')
 return {d,b,ix,state,detail,tools,back,shoulder:cad.shoulder-d,tip:cad.tip-d}
}
function path(d,fill='none',stroke='none',width=1,other=''){
 return '<path d="'+d+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+width+'" '+other+'/>'
}
const line=(x,y,u,v,ink=c('secondary'),weight=1,extra='')=>path('M'+x+' '+y+' L'+u+' '+v,'none',ink,weight,extra)
const text=(x,y,s,a='start',style='')=>'<text class="'+style+'" x="'+x+'" y="'+y+'" text-anchor="'+a+'">'+s+'</text>'
const dot=(x,y,color=c('ink'),r=2.25)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+color+'"/>'
function arr(x,y,u,v,color=c('ink'),size=6){
 let a=Math.atan2(v-y,u-x)
 const side=d=>[u-size*Math.cos(a+d),v-size*Math.sin(a+d)].join(' ')
 return path('M'+x+' '+y+' L'+u+' '+v+' M'+side(.62)+' L'+u+' '+v+' L'+side(-.62),'none',color,1.55)
}
function rect(x,y,w,h,fill,rad=0,more=''){return '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+rad+'" fill="'+fill+'" '+more+'/>'}
function leader(x,y,label,u,v,anchor='start',above=true){
 const end=x+(anchor==='end'?-1:anchor==='middle'?0:1)*Math.min(24,label.length*3)
 const by=above?y+6:y-14
 return line(end,by,u,v,c('secondary'),.95)+dot(u,v,c('ink'),2)+text(x,y,label,anchor)
}
function plane(mx,my,k,x0,y0){
 const x=a=>mx+(a-x0)*k, y=a=>my-(a-y0)*k
 return {x,y,k,group:'<g transform="translate('+x(0)+' '+y(0)+') scale('+k+' '+(-k)+')">'}
}
function press(x){const t=Math.max(0,(x-cad.root)/(cad.shoulder-cad.root));return t<1?.5*t*t*(3-t):1+1.5*(t-1)}
function tweezers(p){
 if(p.tools<.0001)return []
 const dx=jawFront-p.back+(1-p.tools)*2.75
 const h=cad.lip-p.b*press(jawFront)+(1-p.tools)*.09
 const h2=cad.lip-p.b*press(jawFront+jawWidth)+(1-p.tools)*.09
 return [[dx,h],[dx+jawWidth,h2],[dx+jawWidth+.15,h+.045],[dx+2.06,h+.045],
   [dx+2.47,h+.17],[dx+4.8,h+.17],[dx+4.8,h+.64],[dx+2.41,h+.64],
   [dx+2.02,h+.425],[dx+.07,h+.425],[dx,h+.36]]
}
function section(v,p,pinD,wide=false){
 const base=wide?transverse:staticPaths
 let s=v.group+path(base.guide,c('guide'),c('edge'),1.1,'fill-rule="evenodd"')+
  path(base.rail,c('stem'),c('secondary'),1.05,'fill-rule="evenodd"')
 if(wide)s+=path(base.wires,c('wire'),'none',0)+path(base.pin,c('pin'),c('outline'),1.05,'transform="translate('+(-p.d)+' 0)"')
 else s+=path(pinD,c('pin'),c('outline'),1.12)
 if(!wide&&p.tools>.0001){
  const jaws=tweezers(p)
  for(const sign of [-1,1])s+=path(curves([jaws],(x,y)=>[x,sign*y]),c('stem'),c('secondary'),1.1)
 }
 return s+'</g>'
}
function arrows(v,p,small){
 const {x,y,k}=v
 let s=''
 const on=p.ix,mid=p.shoulder+cad.land*.44,tip=x(mid)
 if(on===0||on===2||on===5||on===6||on===9||on===10){
  const dir=[5,9,10].includes(on)?-1:1
  const end=x(cad.root-p.d)+5.2*k
  const start=end-Math.min(3.4*k,48)
  s+=arr(dir===1?start:end,y(0),dir===1?end:start,y(0),c('ink'),small?4.5:6)
 }
 if([1,3,7,8].includes(on)){
  for(const sign of [1,-1]){
   const z=cad.lip-p.b*press(cad.shoulder+.18)
   const a=y(sign*(z+.18)),b=y(sign*(z+1.05))
   s+=on===3?arr(tip,a,tip,b):arr(tip,b,tip,a)
  }
 }
 return s
}
function paint(){
 const W=root.clientWidth
 if(W<20)return
 const t=Number(slider.value),p=position(t)
 const stacked=W<552,small=W<412,space=stacked?11:16
 const left=stacked?W:Math.round((W-space)*.535),right=stacked?W:W-space-left
 const h1=stacked?clamp(left*.57+34,213,288):clamp(left*.60+62,236,338)
 const h2=stacked?clamp(right*.49+33,198,245):h1
 const H=stacked?h1+h2+space:h1,ax=stacked?0:left+space,ay=stacked?h1+space:0
 const k=Math.min((h1-58)/10.5,(left-18)/(Math.max(cad.front-cad.back,cad.front-cad.head+p.d)+1.20))
 const cx=(Math.min(cad.back,cad.head-p.d)+cad.front)*.5
 const v=plane(left/2,h1/2,k,cx,-.5)
 const {x,y}=v
 const pin=curves(cad.pin,(u,z,dx,dy)=>[u-p.d+dx*p.b/cad.bend,z+dy*p.b/cad.bend])
 const top=ay+35,bottom=ay+h2-32
 const lensX=p.shoulder+.30
 const lens=plane(ax+right/2,(top+bottom)/2,Math.min((right-12)/5.20,(bottom-top)/3.14),lensX,1.59)
 let s='<defs><clipPath id="b4gs_main"><rect x="2" y="24" width="'+(left-4)+'" height="'+(h1-46)+'"/></clipPath><clipPath id="b4gs_zoom"><rect x="'+(ax+5)+'" y="'+top+'" width="'+(right-10)+'" height="'+(bottom-top)+'" rx="3"/></clipPath></defs>'
 s+=rect(0,0,left,h1,c('lens'),10)+rect(ax,ay,right,h2,c('lens'),10)
 s+='<g clip-path="url(#b4gs_main)">'+section(v,p,pin)+arrows(v,p,small)+'</g>'
 s+=leader(10,16,'Pin head',x(cad.head+.56-p.d),y(1.64),'start')
 s+=leader(left-10,16,'Guide 03',x(5.16),y(3.2),'end')
 s+=leader(10,h1-7,'Split root',x(cad.root-.47-p.d),y(-.36),'start',false)
 s+=leader(left-10,h1-7,'Stem',x(1.02),y(-3.26),'end',false)
 if(across.checked){
  const z=plane(ax+right/2,(top+bottom)*.5,Math.min((bottom-top)/19.2,(right-48)/13.2),0,0)
  s+='<g clip-path="url(#b4gs_zoom)">'+section(z,p,pin,true)+'</g>'
  const pair=cad.across.wires.map(r=>r.reduce((a,q)=>[a[0]+q[0]/r.length,a[1]+q[1]/r.length],[0,0])).sort((a,b)=>b[1]-a[1]||a[0]-b[0])
  s+=leader(ax+10,ay+18,'Cables ×4',z.x(pair[0][0]),z.y(pair[0][1]),'start')
  s+=text(ax+right-10,ay+18,'END VIEW','end','gs-caption')
  if(p.tip>1.25)s+=leader(ax+right-9,ay+h2*.44,'Split',z.x(.9),z.y(0),'end',false)
  s+=leader(ax+right-10,ay+h2-9,'Wire passage',z.x(pair[3][0]+.5),z.y(pair[3][1]-.25),'end',false)
  s+=text(ax+10,ay+h2-9,'Ø0.61 mm wire','start','gs-note')
 }else{
  const q=lens.x,r=lens.y,sh=p.shoulder
  const gap=cad.lip-p.b
  const leftMark=x(sh-1.02),rightMark=x(sh+1.85),capY=y(2.99),baseY=y(.25)
  s+=rect(leftMark,capY,rightMark-leftMark,baseY-capY,'none',3,'stroke="'+c('secondary')+'" stroke-width="1" stroke-dasharray="3 3"')
  s+='<g clip-path="url(#b4gs_zoom)">'+section(lens,p,pin)
  if(r(0)<bottom)s+=rect(ax+4,r(0)+.65,right-8,bottom-r(0)+1,c('lens'))
  if(p.ix===4||p.ix===5||p.ix===6){
   s+=line(q(cad.ledge),r(cad.mouth),q(cad.ledge),r(cad.lip),c('contact'),2.7)
   s+=line(q(sh),r(cad.mouth),q(sh),r(cad.lip),c('contact'),2.7)
   const xx=q(sh-.64)
   s+=line(xx,r(cad.mouth),xx,r(cad.lip),c('ink'),1.1)
   for(const yy of [r(cad.mouth),r(cad.lip)])s+=line(xx-4,yy,xx+4,yy,c('ink'),1.1)
  }
  if(p.ix===1||p.ix===8||p.ix===3){
   const start=r(gap+.15),end=r(gap+.75)
   s+=p.ix===3?arr(q(sh+.21),start,q(sh+.21),end):arr(q(sh+.21),end,q(sh+.21),start)
  }
  if(p.ix===9||p.ix===10)s+=arr(q(sh+1.45),r(.95),q(sh+.4),r(.95))
  s+='</g>'
  const locked=[4,5,6].includes(p.ix)
  const dotX=q(sh+.12),dotY=r(gap-.10)
  const isTool=[7,8,9].includes(p.ix)&&p.tools>.75
  const inside=p.ix===2&&Math.abs(sh+.5)<1.86
  const title=isTool?'Tweezer jaw':locked?'Guide ledge':inside?'Stem bore':p.ix===1?'Entry':'Hook shoulder'
  const tx=isTool?q(cad.shoulder+.87-p.back):locked?q(cad.ledge-.08):p.ix===1?q(cad.seat+.15):inside?q(sh+.5):dotX
  const ty=isTool?r(gap+.15):locked?r(2.48):p.ix===1||inside?r(cad.mouth+.27):dotY
  s+=leader(ax+10,ay+20,title,tx,ty,'start')
  s+=text(ax+right-11,ay+20,'TIP DETAIL','end','gs-caption')
  const entry=locked?mm(cad.lip-cad.mouth)+' overlap':p.ix===3?'Opening':p.ix===8?'Pinched':p.ix===9?'Retaining tip':'Lead-in'
  s+=leader(ax+right-10,ay+h2-9,entry,locked?q(sh+.08):q(sh+1.04),locked?r((cad.mouth+cad.lip)/2):r(1.58-1.17*p.b),'end',false)
 }
 svg.setAttribute('viewBox','0 0 '+W+' '+H)
 svg.setAttribute('height',H)
 svg.innerHTML=s
 if(phase.textContent!==p.state)phase.textContent=p.state
 value.textContent=p.detail
 slider.setAttribute('aria-valuetext',p.state+' · '+p.detail)
}
let raf=0,mode='',paused=false
const labels={fit:'Insert pin',pull:'Pull test',remove:'Remove'}
const schedule={fit:[0,465,5500],pull:[465,620,2100],remove:[620,1000,4800]}
function controls(){
 for(const b of buttons)b.textContent=b.dataset.action===mode?(paused?'Resume':'Pause'):labels[b.dataset.action]
}
function stop(pause=false){
 cancelAnimationFrame(raf);raf=0
 paused=pause
 if(!pause)mode=''
 controls()
}
function save(){
 const p=position(Number(slider.value))
 window.openai?.setWidgetState?.({modelContent:{position:Number(slider.value),phase:p.state,view:across.checked?'Cable section':'Tip detail'},privateContent:null})?.catch(()=>{})
}
function play(key){
 if(mode===key&&!paused){stop(true);save();return}
 const resume=mode===key&&paused
 stop();mode=key;controls()
 const [a,b,dur]=schedule[key],start=resume?Number(slider.value):a
 const duration=dur*(b-start)/(b-a)
 let begin=0
 function tick(t){
  if(!begin)begin=t
  const u=duration===0?1:clamp((t-begin)/duration)
  slider.value=Math.round(lerp(start,b,u))
  paint()
  if(u<1)raf=requestAnimationFrame(tick)
  else{stop();save()}
 }
 if(matchMedia('(prefers-reduced-motion: reduce)').matches){slider.value=b;paint();stop();save()}
 else raf=requestAnimationFrame(tick)
}
for(const b of buttons)b.onclick=()=>play(b.dataset.action)
slider.oninput=()=>{stop();paint()}
slider.onchange=save
across.onchange=()=>{paint();save()}
function restore(saved){
 stop()
 const s=saved?.modelContent
 slider.value=Number.isFinite(s?.position)?clamp(s.position,0,1000):465
 across.checked=s?.view==='Cable section'
 paint()
}
restore(window.openai?.widgetState)
window.addEventListener('openai:set_globals',e=>{
 const g=e.detail?.globals
 if(!g||!('widgetState' in g)) return
 const next=g.widgetState?.modelContent
 // The host echoes local saves. Keep the current paused position resumable.
 if(next?.position===Number(slider.value)&&(next.view==='Cable section')===across.checked)return
 restore(g.widgetState)
})
new ResizeObserver(paint).observe(root)
})()
