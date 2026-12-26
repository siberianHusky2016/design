'use strict';
(async () => {
  const T = THREE, $ = q => document.querySelector(q), all = q => document.querySelectorAll(q);
  const stage = $('#stage'), poster = document.documentElement.classList.contains('poster');
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x)), rad = Math.PI / 180;
  const decode = text => Uint8Array.fromBase64 ? Uint8Array.fromBase64(text) : Uint8Array.from(atob(text), c => c.charCodeAt(0));
  const stream = new Blob([decode($('#assets').textContent)]).stream();
  const data = await new Response(stream.pipeThrough(new DecompressionStream('gzip'))).json();
  $('#assets').remove();
  const review = !!data.comparison;
  const modes = review ? ['lineup','springs','seat','heads','trigger','neck'] : ['lineup','heads','frames','parts'];
  if (review) {
    document.documentElement.classList.add('review');
    for (const b of all('[data-mode]')) {
      b.hidden = !modes.includes(b.dataset.mode);
      b.style.order = modes.indexOf(b.dataset.mode);
    }
    $('[data-mode="lineup"]').textContent='Whole cam';
    $('[data-mode="heads"]').textContent='Axle';
    $('#changePanel').hidden=false;
  }
  const shapes = new Map();
  function geometry(id) {
    if (!shapes.has(id)) {
      const [xyz, faces] = data.shapes[id];
      const shape = new T.BufferGeometry(), points = new Int16Array(decode(xyz).buffer);
      const Index = points.length < 3*65536 ? Uint16Array : Uint32Array;
      shape.setAttribute('position',new T.BufferAttribute(Float32Array.from(points, p=>p/100),3));
      shape.setIndex(new T.BufferAttribute(new Index(decode(faces).buffer),1));
      shape.computeVertexNormals();
      shape.computeBoundingSphere();
      shapes.set(id,shape);
      data.shapes[id] = null;
    }
    return shapes.get(id);
  }

  // A single WebGL context and one orthographic camera for every size. Each
  // viewport clips to its own column, even during close inspection.
  const renderer = new T.WebGLRenderer({antialias:true,alpha:true});
  renderer.autoClear = false;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  renderer.domElement.setAttribute('aria-hidden','true');
  stage.insertBefore(renderer.domElement,$('#ruler'));
  const camera = new T.OrthographicCamera(-1,1,1,-1,1,1800);
  camera.position.z = 700;
  const env = document.createElement('canvas');
  env.width = 512; env.height = 256;
  const ctx = env.getContext('2d'), grad = ctx.createLinearGradient(0,0,0,256);
  for (const [n,tint] of [[0,'#fbfdf8'],[.4,'#a0acaf'],[.55,'#454c54'],[1,'#b1bec0']]) grad.addColorStop(n,tint);
  ctx.fillStyle = grad; ctx.fillRect(0,0,512,256);
  for (const x of [24,165,290,420]) {
    ctx.fillStyle='#ffffff'; ctx.fillRect(x,52,41,81);
    ctx.fillStyle='#171c20'; ctx.fillRect(x+44,72,17,93);
  }
  const studio = new T.CanvasTexture(env);
  studio.mapping = T.EquirectangularReflectionMapping;
  studio.colorSpace = T.SRGBColorSpace;
  const blank = new T.BufferGeometry();
  function part(model, source, g) {
    const {number, name} = source;
    const metal = !number;
    const color = new T.Color(source.color).multiplyScalar(name.endsWith(' lobe') ? .69 : 1);
    const mat = new T.MeshStandardMaterial({color,metalness:metal ? .59 : .01, roughness:metal ? .36 : .61});
    const obj = new T.Mesh(g,mat);
    obj.userData = {name, number, color, group:metal?'metal':data.shared.includes(number)?'shared':'sized'};
    obj.castShadow = obj.receiveShadow = true;
    model.add(obj);
    return obj;
  }

  // Each wire and crimp follows its sampled CAD centerline. The same fixed
  // profile sweeps with a transported frame so both U-bends remain round.
  function tube(model, [name,offset,count,diameter], side) {
    const n = 10, shape = new T.BufferGeometry(), indices = [];
    const pos = new T.BufferAttribute(new Float32Array(3*n*count),3);
    const normals = new T.BufferAttribute(new Float32Array(3*n*count),3);
    shape.setAttribute('position',pos);
    shape.setAttribute('normal',normals);
    for (let k=0;k<count-1;k++) for (let j=0;j<n;j++) {
      const a=k*n+j, b=k*n+(j+1)%n;
      indices.push(a,b,a+n,a+n,b,b+n);
    }
    const end=(count-1)*n;
    for (let j=1;j<n-1;j++) indices.push(0,j+1,j,end,end+j,end+j+1);
    shape.setIndex(indices);
    const wire = name.endsWith('wire'), radius = diameter/2;
    const obj = part(model,{name:(side?'Rear ':'Front ')+name,number:0,color:wire?'#adb4b9':'#90999f'},shape);
    obj.scale.z = side ? -1 : 1;
    obj.frustumCulled = false;
    const pts = Array.from({length:count},()=>new T.Vector3());
    const tangent = pts.map(()=>new T.Vector3());
    const u = new T.Vector3(), v = new T.Vector3(), s = new T.Vector3(), r = new T.Vector3();
    const profile = Array.from({length:n},(_,i)=>[Math.cos(2*Math.PI*i/n),Math.sin(2*Math.PI*i/n)]);
    return row => {
      for (let i=0;i<count;i++) pts[i].fromArray(row,offset+3*i);
      for (let i=0;i<count-1;i++) tangent[i].subVectors(pts[i+1],pts[i]).normalize();
      tangent[count-1].copy(tangent[count-2]);
      for (let i=count-2;i>0;i--) tangent[i].add(tangent[i-1]).normalize();
      for (let i=0;i<count;i++) {
        const t=tangent[i];
        if (!i) {
          u.set(Math.abs(t.x)<.9?1:0, Math.abs(t.x)<.9?0:1, 0).cross(t).normalize();
        } else {
          s.addVectors(t,tangent[i-1]);
          u.addScaledVector(s,-u.dot(t)/(1+t.dot(tangent[i-1]))).normalize();
        }
        v.crossVectors(t,u);
        for (let j=0;j<n;j++) {
          r.copy(u).multiplyScalar(profile[j][0]).addScaledVector(v,profile[j][1]);
          normals.setXYZ(i*n+j,r.x,r.y,r.z);
          r.multiplyScalar(radius).add(pts[i]);
          pos.setXYZ(i*n+j,r.x,r.y,r.z);
        }
      }
      pos.needsUpdate = normals.needsUpdate = true;
      shape.boundingSphere = null;
    };
  }

  let explode=0, pull=0, tilt=0, playing=false, requested=false, start=0, drag=null;
  let mode='lineup', filter='all', zoom=1, yaw, pitch, view, panX=0, panY=0;
  const delta = () => Math.abs(Math.sin(tilt*rad)*data.radius);
  const progress = () => clamp((pull-delta())/(data.stroke-2*delta()),0,1);
  // The rectangular motion bank spans the admissible pull interval at each
  // tilt. Interpolation happens in fractions of that interval, never past it.
  const bank = data.motion;
  bank.poses = new Int16Array(decode(bank.poses).buffer);
  bank.samples = [new Float32Array(bank.stride),new Float32Array(bank.stride)];
  function sample(side) {
    const x = progress()*data.steps, y = (1+(side?-1:1)*tilt/data.limit)*data.tilts;
    const i = Math.min(data.steps-1,Math.floor(x)), j = Math.min(2*data.tilts-1,Math.floor(y));
    const u=x-i, v=y-j, d = bank.stride, a = (j*(data.steps+1)+i)*d, b = a+(data.steps+1)*d;
    const row = bank.samples[side], p = bank.poses;
    for (let k=0;k<d;k++) {
      row[k] = ((p[a+k]*(1-u)+p[a+d+k]*u)*(1-v)+(p[b+k]*(1-u)+p[b+d+k]*u)*v)/100;
    }
    return row;
  }
  // The removable cover and all color regions travel with their parent.
  const isGrip = (n,name)=>[2,3,14,15,16,17].includes(n) || /trigger (screw|nut)$/i.test(name);
  function init(kit, index) {
    const scene = new T.Scene(), pivot = new T.Group(), model = new T.Group();
    scene.environment = studio;
    scene.add(pivot,new T.HemisphereLight(0xfffcf7,0xcad5df,.65));
    pivot.add(model);
    function lamp(x,y,z,strength,tint) {
      const light = new T.DirectionalLight(tint,strength);
      light.position.set(x,y,z);
      scene.add(light);
      return light;
    }
    const key = lamp(-330,475,540,1.95,0xfffcf7);
    lamp(415,80,170,.7,0xe5efff);
    lamp(140,300,-400,1.65,0xffffff);
    key.castShadow=true;
    key.shadow.mapSize.set(1024,1024);
    key.shadow.normalBias=.18;
    key.shadow.bias=-.00009;
    Object.assign(key.shadow.camera,{top:123,bottom:-123,left:-123,right:123,near:400,far:1200});
    key.shadow.camera.updateProjectionMatrix();
    const live = [];
    for (const p of kit.parts) {
      const obj = part(model,p,p.shape==null?blank:geometry(p.shape));
      const back = p.name.includes('Rear')?1:0;
      if (p.mirror) obj.scale.z=-1;
      if (p.name.endsWith(' lobe')) {
        const inner = p.name.includes('inner');
        live.push(rows=>{obj.rotation.z = (inner?-rows[back][0]:rows[back][1])*rad;});
      } else if (p.name.startsWith('Spring ')) {
        obj.scale.z = back?-1:1;
        live.push(rows=>{
          // Match the sampled spring by total unwinding; align its hub with
          // the outer lobe. The views are a motion study, not a fit check.
          const [inner,outer] = rows[back], angle = inner+outer;
          const state = (kit.springs || data.springs).reduce((a,b)=>Math.abs(b[0]-angle)<Math.abs(a[0]-angle)?b:a);
          obj.geometry=geometry(state[2]);
          obj.rotation.z=(kit.clock+outer-state[1])*rad;
        });
      } else if (isGrip(p.number,p.name)) {
        live.push(()=>{
          const theta = tilt*rad;
          obj.rotation.x = theta;
          obj.position.y = data.pivot*(1-Math.cos(theta))-pull;
          obj.position.z = -data.pivot*Math.sin(theta);
        });
      }
    }
    const leads = [0,1].map(side=>bank.wires.map(w=>tube(model,w,side)));
    const cell = document.createElement('div');
    cell.className='slot';
    cell.title=kit.title;
    cell.style.setProperty('--tone',kit.color);
    cell.innerHTML='<div class="id"><strong></strong><span></span></div><div class="reading"><small></small><b></b></div>';
    cell.querySelector('strong').textContent=review?(index?'After':'Before'):kit.size;
    cell.querySelector('span').textContent=review?kit.version:kit.name;
    const label=cell.querySelector('small'), value=cell.querySelector('b');
    $('#grid').append(cell);
    const stripe=document.createElement('i');
    stripe.style.setProperty('--tone',kit.color);
    $('.mark').append(stripe);
    const strip = document.createElement('div');
    strip.className='strip';
    const guide=document.createElement('div');
    guide.className='guide';
    guide.append(document.createElement('span'));
    strip.append(guide);
    $('#field').append(strip);
    // Measure the actual outline at the displayed angles. Interpolating a
    // span directly would miss the switch between adjacent ribs on a lobe.
    function edge(angle) {
      const c=Math.cos(angle*rad), s=Math.sin(angle*rad);
      let x=Infinity;
      for (const [px,py] of kit.profile) x=Math.min(x,c*px-s*py);
      return x;
    }
    const front = {lo:0,span:0};
    function update(rows) {
      for (const change of live) change(rows);
      if (review) {
        for (const obj of model.children) {
          const {name,number:n} = obj.userData;
          if (mode==='trigger') {
            // Components separate in their actual removal directions.
            const amount = {2:13,3:-11,14:0,15:0,16:34,17:-34}[n] || 0;
            obj.position.x=explode*(name.endsWith('screw')?24:name.endsWith('nut')?(index?-11:-24):amount);
            if (index && name.endsWith('nut')) obj.position.y-=explode*13;
          } else obj.position.x=0;
          if (n>=4 && n<=11 && mode==='heads') {
            obj.position.z=explode*({4:20,5:-20,6:10,7:-10,8:5,9:15,10:-5,11:-15}[n]);
          } else if (n>=4 && n<=11) obj.position.z=0;
          if (name.startsWith('Axle ')) obj.position.z=mode==='heads'?explode*(name.endsWith('screw')?30:-30):0;
          if (mode==='seat' && n===6) obj.position.z=explode*14;
        }
      }
      leads.forEach((group,side)=>group.forEach(change=>change(rows[side])));
      const dual = Math.abs(tilt)>.02;
      front.lo=edge(rows[0][1]);
      front.span=-front.lo-edge(rows[0][0]);
      const rear=dual?-edge(rows[1][1])-edge(rows[1][0]):front.span;
      const fixed=!dual&&(pull===0||pull===data.stroke);
      const span=fixed?kit.span[pull===0?1:0].toFixed(2):front.span.toFixed(1);
      guide.querySelector('span').textContent=span+' mm';
      label.parentElement.classList.toggle('dual',dual);
      if (review) {
        const readings={
          lineup:['Installed',kit.installed+' printed parts'],
          heads:['Assembled width',kit.axle.span.toFixed(2)+' mm'],
          springs:[kit.section.map(v=>v.toFixed(2)).join(' × ')+' mm',kit.forces[Math.round(pull*10)].toFixed(2)+' N'],
          seat:['Wall at pocket',kit.wall.toFixed(2)+' mm'],
          neck:['Shoulder',kit.shoulder.toFixed(1)+' mm'],
          trigger:['Trigger',kit.screws+' screw'+(kit.screws>1?'s':'')+' · '+kit.screws+' cap'+(kit.screws>1?'s':'')]
        };
        [label.textContent,value.textContent]=readings[mode];
      } else if (mode==='frames') {
        label.textContent='Shared';
        value.textContent='01';
      } else if (poster) {
        label.textContent='Span';
        value.textContent=kit.span.map(n=>n.toFixed(2)).join('–')+' mm';
      } else {
        label.textContent = dual?'Left / right':'Span';
        value.textContent=span+(dual?' / '+rear.toFixed(1):'')+' mm';
      }
    }
    return {scene,pivot,model,strip,update,guide,front};
  }

  const kits = data.kits.map(init);
  $('#colorNote').hidden=!data.kits.some(k=>k.size==='1.25' && k.name==='Blue');
  document.documentElement.style.setProperty('--count',kits.length);
  $('#pull').max=data.stroke;
  $('#tilt').min=-data.limit;
  $('#tilt').max=data.limit;
  const shared = data.shared.filter(n=>![12,13].includes(n));
  const sized = data.sized.filter(n=>![12,13].includes(n));
  $('#stamp').textContent = 'Same scale   /   '+shared.length+' shared printed pieces and '+sized.length+' matching lobes per assembly';
  const caption=$('#caption').textContent;
  const colors={shared:'#23827b',sized:'#e68c20',metal:'#9ca7af'};
  const describe = {
    all:shared.length+' fitted parts share geometry. Only the '+sized.length+' lobes change shape. The plain cover matches the stripes in complete kits. Choose Rear in Lineup to see the white mark.',
    shared:'The shared batch includes a black cover and two spare springs. Full kits match the cover to the stripes. The frame fits every size.',
    sized:'Only lobes 08–11 change shape. The five-piece size set also includes frame 01 with its matching stripes.',
    metal:'Two screws, two nuts and four cables with two crimps each. The printed axle sleeve and pins are in Shared.'
  };
  const angles = {angle:[-.89,.17],grip:[-Math.PI/2,0],rear:[Math.PI/2,0],side:[0,0]};
  const press = (selector,key,value) => all(selector).forEach(b=>b.setAttribute('aria-pressed',b.dataset[key]===value));
  // In a revision review the live models use the same camera and wire
  // solver, but each gets its own spring bank, hardware and colored cap.
  const focus = {
    lineup:  {center:[0,-79,0],   extent:[88,214],  angle:[-1.04,.18],show:()=>true},
    springs: {center:[0,0,12.8],  extent:[33,33],   angle:[2.63,-.32],show:n=>n===6},
    seat:    {center:[2,1,14],    extent:[57,42],   angle:[-.74,.37],show:n=>n===8||n===6},
    heads:   {center:[0,1,0],    extent:[76,58],   angle:[-1.27,.25],show:(n,name)=>(n>=4&&n<=11)||name.startsWith('Axle ')||n===1},
    trigger: {center:[0,-86,0],   extent:[96,57],   angle:[-.62,.55],show:isGrip},
    neck:    {center:[0,-112,0],  extent:[54,55],   angle:[-1.04,.08],show:n=>n===1}
  };
  function reviewStyle() {
    const [a,b]=data.kits, pct=((b.forces.at(-1)/a.forces.at(-1)-1)*100).toFixed(1);
    const axle=mode==='heads';
    const views=axle?{
      grip:['Profile','Compare the two rims in profile'],
      side:['Screw','Inspect the round screw head'],
      rear:['Nut','Inspect the hex nut and thread end']
    }:{
      grip:['Grip','Look at the trigger screw side'],
      side:['Side','Look along the axle'],
      rear:['Rear','Look at the white logo on the rear body']
    };
    for (const [key,[text,title]] of Object.entries(views)) {
      const button=$('[data-angle="'+key+'"]');
      button.textContent=text;
      button.title=title;
    }
    const depth=(name)=>a.axle[name].toFixed(2)+' → '+b.axle[name].toFixed(2)+' mm';
    const descriptions={
      lineup:'<b>Red 1.50 · Same scale.</b> The new grip uses one fewer screw, one fewer nut and a single front cover. Both designs keep 18 mm travel and independent spring pairs.',
      springs:'<b>+'+pct+'% at full pull.</b> The wider, deeper strip uses a larger spiral. Readings show the ideal force of both springs at center pull, assuming 1.7 GPa PETG. Actual rebound needs a bench test.',
      seat:'<b>Hand-fit the tab.</b> The original rim cracked during hammering. The new tab has a tapered lead and a thicker wall around its pocket. Separate the spring to see the seat.',
      heads:'<b>Flush ends · '+(a.axle.span-b.axle.span).toFixed(2)+' mm narrower.</b> The teal rims now match the hardware in CAD. Screw recess '+depth('headDepth')+'. Nut recess '+depth('nutDepth')+'. V4.1 and V5.1 shared the original axle.',
      trigger:'<b>One-piece tips.</b> Two shoulder keys hold the short plate (teal) against the main body. Choose Rear to see the '+b.depth.toFixed(2)+' mm white inlay in the solid body. The red screw cover is plain.',
      neck:'<b>More plastic below each stop.</b> A wider shoulder blends into the fork. The shorter first window leaves more solid material on the thumb side. Pin travel stays the same.'
    };
    $('#details').innerHTML=descriptions[mode];
    const explodable=['seat','trigger','heads'].includes(mode);
    $('#explodeControl').hidden=!explodable;
    $('footer').hidden=!['lineup','springs'].includes(mode);
    $('.tools').hidden=mode!=='lineup';
    $('#tilt').parentElement.hidden=mode!=='lineup';
    $('#caption').textContent=axle?'Rim diameters · screw '+depth('headDiameter')+' · nut '+depth('nutDiameter'):
      explodable?'Exploded views illustrate assembly order.':'Dimensions are from CAD.';
    for (const kit of kits) for (const obj of kit.model.children) {
      const {number:n,name,color}=obj.userData;
      obj.visible=focus[mode].show(n,name);
      if ((mode==='trigger' && n===2) || (axle && (n===4 || n===5))) obj.material.color.set('#437775');
      else if (mode==='trigger' && (n===14||n===15)) obj.material.color.set('#e1a45a');
      else obj.material.color.copy(color);
    }
  }
  function style() {
    for (const kit of kits) for (const obj of kit.model.children) {
      const {color,group} = obj.userData;
      obj.visible = mode==='frames' ? obj.userData.number===1 :
        mode!=='parts' || filter==='all' || group===filter;
      obj.material.color.set(mode==='parts'?colors[group]:color);
    }
    $('#partsPanel').hidden=mode!=='parts';
    $('#frameNote').hidden=mode!=='frames';
    $('footer').hidden=mode==='frames';
    $('#caption').textContent=mode==='frames'?'Two stripes on each face.':
      poster?'Modeled span across one pair, fully pulled to open.':caption;
    $('#explain').textContent=describe[filter];
    if (review) reviewStyle();
    press('[data-mode]','mode',mode);
    press('[data-show]','show',filter);
    $('#readout').hidden=true;
  }
  function look(direction) {
    view=direction;
    [yaw,pitch]=review && direction==='angle'?focus[mode].angle:angles[view];
    if (review && mode==='heads' && (view==='rear' || view==='side')) {
      yaw = view==='rear'?Math.PI-.35:-.35;
      pitch = .18;
    }
    zoom=1;panX=panY=0;
    press('[data-angle]','angle',view);
    const suffix=direction==='rear'?'/rear':'';
    history.replaceState(null,'','#'+(mode==='lineup' && suffix?'rear':mode+suffix));
    request();
  }
  function choose(next,group='all',direction=null) {
    if (next==='frames'||review) run(false);
    if (review) {
      if (next!=='lineup') tilt=0;
      if (!['lineup','springs'].includes(next)) pull=0;
      explode=({trigger:.85,seat:.9})[next]||0;
      if (next==='trigger' && direction==='rear') explode=0;
    }
    mode=next;
    filter=group;
    style();
    look(direction || (review?'angle':mode==='heads'?'side':mode==='frames'?'grip':'angle'));
    move();
  }
  function slider(el,n) {
    el.value=n;
    const pct=(n-Number(el.min))/(el.max-el.min)*100, zero=el.min<0?50:0;
    el.style.setProperty('--from',Math.min(zero,pct)+'%');
    el.style.setProperty('--to',Math.max(zero,pct)+'%');
  }
  function move() {
    slider($('#pull'),pull);
    slider($('#tilt'),tilt);
    $('#mm').textContent=pull.toFixed(1)+' mm';
    $('#degrees').textContent=(tilt>0?'+':'')+tilt.toFixed(1)+'°';
    $('#help').textContent=mode==='frames'?'Identical frame geometry at the same scale.':
      tilt?'Left and right follow the grip view.':'All sizes move together at the same scale.';
    if (review) {
      slider($('#explode'),Math.round(explode*100));
      $('#separation').textContent=Math.round(explode*100)+'%';
      $('#help').textContent='Drag either model to rotate both · Scroll to zoom · Shift-drag to pan';
    }
    const rows=[sample(0),sample(1)];
    for (const kit of kits) kit.update(rows);
    request();
  }

  let width=0,height=0,scale=1;
  function draw() {
    requested=false;
    if (playing) {
      const p=(1-Math.cos((performance.now()-start)/750))/2;
      pull = delta()+(data.stroke-2*delta())*p;
      move();
    }
    const w=stage.clientWidth, h=stage.clientHeight;
    if (!w || !h) return;
    const moving=playing||drag?.moved;
    const dpr=Math.min(devicePixelRatio,moving?1:2);
    if (width!==w || height!==h || renderer.getPixelRatio()!==dpr) {
      width=w;height=h;
      renderer.setPixelRatio(dpr);
      renderer.setSize(w,h,false);
    }
    const bounds=$('#field').getBoundingClientRect(), col=bounds.width/kits.length;
    const edge=(w-bounds.width)/2;
    const detail=mode==='heads'||(mode==='parts'&&filter==='sized');
    const center=detail?(mode==='parts'?0:-7):-79;
    scale=zoom*Math.min(col/(detail?83:78), h/(detail?76:216));
    if (review) {
      const faceOn=mode==='trigger' && (view==='grip' || view==='rear');
      const [dx,dy]=faceOn?[77,26]:focus[mode].extent;
      // Reserve room for the hardware only as the assembled axle separates.
      const extra=mode==='heads'?explode*54:0;
      scale=zoom*Math.min(col/(dx+extra),h/(dy+extra*.32));
    }
    camera.left=-col/(2*scale);camera.right=-camera.left;
    camera.top=h/(2*scale);camera.bottom=-camera.top;
    camera.updateProjectionMatrix();
    const bar=scale*20>col*.43?10:20;
    $('#hint').hidden=review||zoom>1.05||!!panY||!!panX||col<420;
    $('#ruler').hidden=zoom>2.0;
    $('#ruler').style.width=bar*scale+'px';
    $('#ruler').textContent=bar+' mm';
    const floor = h/2-98*scale;
    $('#field').style.setProperty('--floor',(floor-13)+'px');
    $('#field').style.setProperty('--shadow',((!review||mode==='lineup')&&!detail&&Math.abs(pitch)<.46&&zoom<=1.04&&!panY?56*scale:0)+'px');
    renderer.shadowMap.enabled=!moving;
    renderer.setScissorTest(false);
    renderer.clear();
    renderer.setScissorTest(true);
    kits.forEach((kit,i)=>{
      kit.guide.hidden=review||!(detail && view==='side' && !tilt && !panX && !panY && zoom<=1.04 && col>=160);
      if (!kit.guide.hidden) {
        kit.guide.style.left=(col/2+kit.front.lo*scale)+'px';
        kit.guide.style.width=(kit.front.span*scale)+'px';
        kit.guide.style.top=(h/2-(24-center)*scale)+'px';
        kit.guide.style.height=24*scale+'px';
      }
      if (review) kit.model.position.fromArray(focus[mode].center).multiplyScalar(-1);
      else kit.model.position.set(0,-center,0);
      kit.pivot.position.set(panX,panY,0);
      kit.pivot.rotation.set(pitch,yaw,0,'XYZ');
      renderer.setViewport(edge+i*col,0,col,h);
      renderer.setScissor(edge+i*col,0,col,h);
      renderer.render(kit.scene,camera);
    });
    $('#loading').hidden=true;
  }
  function request() {
    if (!requested) { requested=true; requestAnimationFrame(draw); }
  }
  function run(on) {
    playing=on;
    $('#cycle').setAttribute('aria-pressed',on);
    $('#cycle span').textContent=on?'Pause':'Cycle';
    if (on) start=performance.now()-750*Math.acos(1-2*progress());
    request();
  }
  function home() {
    run(false);pull=0;tilt=0;choose('lineup');
  }
  function turn(dx,dy) {
    view=null;
    yaw+=dx;
    pitch=clamp(pitch+dy,-Math.PI/2,Math.PI/2);
    press('[data-angle]','angle',null);
    request();
  }
  function magnify(factor) {zoom=clamp(zoom*factor,.55,5);request();}
  $('#explode').oninput=e=>{explode=Number(e.target.value)/100;move()};
  $('#pull').oninput=e=>{
    run(false);
    pull=+e.target.value;
    const max=Math.asin(Math.min(1,pull/data.radius,(data.stroke-pull)/data.radius))/rad;
    tilt=clamp(tilt,-max,max);
    move();
  };
  $('#tilt').oninput=e=>{
    run(false);
    tilt=+e.target.value;
    pull=clamp(pull,delta(),data.stroke-delta());
    move();
  };
  $('#cycle').onclick=()=>run(!playing);
  $('#level').onclick=()=>{run(false);tilt=0;move();};
  $('#uneven').onclick=()=>{
    run(false);tilt=tilt>0?-data.limit:data.limit;pull=data.stroke/2;
    if (mode==='parts'&&filter==='sized') {filter='all';style();}
    look('grip');move();
  };
  $('#zoomIn').onclick=()=>magnify(1.25);
  $('#zoomOut').onclick=()=>magnify(.8);
  $('#reset').onclick=home;
  for (const b of all('[data-angle]')) b.onclick=()=>look(b.dataset.angle);
  for (const b of all('[data-mode]')) b.onclick=()=>choose(b.dataset.mode);
  for (const b of all('[data-show]')) b.onclick=()=>choose('parts',b.dataset.show);
  const ray=new T.Raycaster(), pointer=new T.Vector2();
  function identify(e) {
    const tip=$('#readout'), rect=stage.getBoundingClientRect();
    tip.hidden=true;
    if (mode!=='parts') return;
    for (const kit of kits) {
      const b=kit.strip.getBoundingClientRect();
      if (e.clientX<b.left||e.clientX>b.right) continue;
      pointer.set((e.clientX-b.left)*2/b.width-1,1-(e.clientY-b.top)*2/b.height);
      ray.setFromCamera(pointer,camera);
      const hit=ray.intersectObjects(kit.model.children.filter(obj=>obj.visible),false)[0];
      if (!hit) break;
      const {name,number,group}=hit.object.userData;
      tip.textContent=(number?String(number).padStart(2,'0')+' · ':'')+name+' · '+({shared:'Shared',sized:'Size-specific',metal:'Hardware'})[group];
      tip.hidden=false;
      tip.style.left=clamp(e.clientX-rect.left+16,8,rect.width-tip.offsetWidth-8)+'px';
      tip.style.top=clamp(e.clientY-rect.top+14,8,rect.height-tip.offsetHeight-8)+'px';
      break;
    }
  }
  const touches=new Map();
  const distance=()=>{
    const [a,b]=touches.values();
    return Math.hypot(a.x-b.x,a.y-b.y);
  };
  stage.onpointerdown=e=>{
    stage.setPointerCapture(e.pointerId);
    touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
    drag={x:e.clientX,y:e.clientY,pan:e.shiftKey||e.button===1,moved:false};
    $('#readout').hidden=true;
  };
  stage.onpointermove=e=>{
    if (touches.has(e.pointerId)) {
      const before=touches.size===2?distance():0;
      touches.set(e.pointerId,{x:e.clientX,y:e.clientY});
      if (before>0) {magnify(distance()/before);drag=null;return;}
    }
    if (!drag) { if(e.pointerType==='mouse')identify(e);return; }
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if (!drag.moved&&Math.hypot(dx,dy)<3)return;
    if (drag.pan) {panX+=dx/scale;panY-=dy/scale;request();}
    else turn(dx*.012,dy*.012);
    drag.x=e.clientX;drag.y=e.clientY;drag.moved=true;
  };
  stage.onpointerup=e=>{touches.delete(e.pointerId);if (drag&&!drag.moved)identify(e);drag=null;request();};
  stage.onpointercancel=e=>{touches.delete(e.pointerId);drag=null;request();};
  stage.onpointerleave=()=>{$('#readout').hidden=true;};
  stage.addEventListener('wheel',e=>{e.preventDefault();magnify(Math.exp(-e.deltaY*.0012));},{passive:false});
  stage.onkeydown=e=>{
    const d={ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,-.12],ArrowDown:[0,.12]}[e.key];
    if (d) turn(...d);
    else if (e.key==='+'||e.key==='=') magnify(1.25);
    else if (e.key==='-') magnify(.8);
    else if (e.key==='Home') home();
    else return;
    e.preventDefault();
  };
  new ResizeObserver(request).observe(stage);
  const [preset,cameraPreset]=location.hash.slice(1).split('/');
  const direction=(preset==='rear'||cameraPreset==='rear')?'rear':null;
  choose(modes.includes(preset)?preset:'lineup','all',direction);
})().catch(err=>{
  document.getElementById('loading').textContent='This offline viewer needs WebGL and gzip support. Open it in a current desktop browser. '+err.message;
  console.error(err);
});
