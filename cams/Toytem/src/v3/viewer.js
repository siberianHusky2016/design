'use strict';
(async () => {
  const T = THREE, $ = q => document.querySelector(q), stage = $('#stage');
  const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  function decode(text) {
    if (Uint8Array.fromBase64) return Uint8Array.fromBase64(text);
    return Uint8Array.from(atob(text), c => c.charCodeAt(0));
  }
  const stream = new Blob([decode($('#assets').textContent)]).stream();
  const data = await new Response(stream.pipeThrough(new DecompressionStream('gzip'))).json();
  $('#assets').remove();
  const shapes = new Map();
  const textiles = data.textures.map(url => new T.TextureLoader().load(url, tex => {
    tex.colorSpace = T.SRGBColorSpace;
    tex.wrapS = tex.wrapT = T.RepeatWrapping;
    tex.anisotropy = 4;
    tex.needsUpdate = true;
    update();
  }));
  function geometry(id) {
    if (shapes.has(id)) return shapes.get(id);
    const [count, uv, raw] = data.shapes[id];
    const bytes = decode(raw), shape = new T.BufferGeometry();
    const points = new Int16Array(bytes.buffer, 0, count * 3);
    const Index = count < 65536 ? Uint16Array : Uint32Array;
    shape.setAttribute('position', new T.BufferAttribute(Float32Array.from(points, x => x / 100), 3));
    if (uv) {
      const coords = bytes.slice(6*count,14*count);
      shape.setAttribute('uv',new T.BufferAttribute(new Float32Array(coords.buffer),2));
    }
    const offset = count * (uv ? 14 : 6);
    shape.setIndex(new T.BufferAttribute(new Index(bytes.slice(offset).buffer), 1));
    shape.computeVertexNormals();
    shape.computeBoundingBox();
    shapes.set(id, shape);
    data.shapes[id] = null;
    return shape;
  }

  // A small procedural studio environment keeps the offline reference's metal legible.
  const env = document.createElement('canvas');
  env.width = 512; env.height = 256;
  const ctx = env.getContext('2d'), gradient = ctx.createLinearGradient(0, 0, 0, 256);
  for (const [stop, tint] of [[0,'#f8fafc'],[.4,'#9ca3ac'],[.55,'#38414a'],[1,'#bcc4c7']])
    gradient.addColorStop(stop, tint);
  ctx.fillStyle = gradient; ctx.fillRect(0, 0, 512, 256);
  for (const x of [24, 165, 290, 420]) {
    ctx.fillStyle = '#ffffff'; ctx.fillRect(x, 52, 41, 81);
    ctx.fillStyle = '#171c20'; ctx.fillRect(x + 44, 72, 17, 93);
  }
  const studio = new T.CanvasTexture(env);
  studio.mapping = T.EquirectangularReflectionMapping;
  studio.colorSpace = T.SRGBColorSpace;

  function pane(id) {
    const host = $(id), scene = new T.Scene(), pivot = new T.Group(), model = new T.Group();
    const renderer = new T.WebGLRenderer({antialias:true, alpha:true});
    host.prepend(renderer.domElement);
    const camera = new T.OrthographicCamera(-1,1,1,-1,1,2400);
    camera.position.z = 1000;
    scene.environment = studio;
    scene.add(pivot, new T.HemisphereLight(0xfffcf7, 0xcad4df, .62));
    pivot.add(model);
    function lamp(x, y, z, strength, tint) {
      const light = new T.DirectionalLight(tint, strength);
      light.position.set(x, y, z);
      scene.add(light);
      return light;
    }
    const key = lamp(-330, 475, 540, 1.95, 0xfffcf7);
    lamp(415, 80, 170, .7, 0xe5efff);
    lamp(140, 300, -400, 1.65, 0xffffff);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    key.castShadow = true;
    key.shadow.mapSize.set(1536, 1536);
    key.shadow.normalBias = .18;
    key.shadow.bias = -.00009;
    Object.assign(key.shadow.camera, {top:150, bottom:-150, left:-150, right:150, near:390, far:1250});
    key.shadow.camera.updateProjectionMatrix();
    return {host, scene, pivot, model, renderer, camera, key};
  }
  const ref = pane('#left'), kit = pane('#right');
  function add(panel, id, name, color, metalness, roughness) {
    const mat = new T.MeshStandardMaterial({color, metalness, roughness, side:T.DoubleSide});
    const obj = new T.Mesh(typeof id === "number" ? geometry(id) : id, mat);
    obj.name = name;
    obj.castShadow = obj.receiveShadow = true;
    panel.model.add(obj);
    return obj;
  }
  const refFabric = [];
  for (const [name, id, matrix, [hex, metalness, roughness, tex]] of data.reference) {
    const color = new T.Color().setHex(parseInt(hex.slice(1), 16), T.LinearSRGBColorSpace);
    const obj = add(ref, id, name, color, metalness, roughness);
    obj.applyMatrix4(new T.Matrix4().fromArray(matrix).transpose());
    if (name.startsWith('Sling')) {
      refFabric.push(obj);
      obj.userData.ribbon = true;
      if (tex != null) obj.material.map = textiles[tex];
    }
  }
  const ribbon = add(kit,data.ribbon,'Decorative ribbon · 8 mm',0xffffff,0,.91);
  ribbon.material.map = refFabric.find(obj=>obj.material.map).material.map;
  ribbon.userData.ribbon = true;
  for (const part of data.parts) {
    const metal = part.metal;
    const obj = add(kit, part.shapes[0], part.name, new T.Color(part.color).multiplyScalar(/lobe/i.test(part.name) ? .76 : 1), metal ? .58 : .01, metal ? .37 : .62);
    obj.userData = part;
    if (part.mirror) obj.scale.z = -1;
    if (part.paint != null) {
      const ink = add(kit, part.paint, 'Optional white paint · ' + part.name, 0xf2f1e9, 0, .65);
      ink.userData = {...part, shapes:[part.paint], ink:true};
      ink.castShadow = false;
      Object.assign(ink.material, {polygonOffset:true, polygonOffsetFactor:-1, polygonOffsetUnits:-1});
    }
  }

  // The close-up reuses the printed geometry in the assembly. Only this
  // inspection view can separate the volumes of the same printed part.
  for (const p of [ref,kit]) {
    p.logo = new T.Group();
    p.pivot.add(p.logo);
    for (const name of ['Trigger logo cover','Trigger logo inlay']) {
      const part = data.parts.find(item => item.name === name);
      const obj = add({model:p.logo},part.shapes[0],name,part.color,.01,.56);
      if (name.endsWith('inlay')) p.inlay = obj;
    }
    p.logoCenter = new T.Box3().setFromObject(p.logo,true).getCenter(new T.Vector3());
  }

  // Both spring views share the same rotating hub and millimeter scale.
  // Section colors reveal the keys on opposite faces of the printed spring.
  for (const p of [ref,kit]) {
    p.section = new T.Group();
    p.pivot.add(p.section);
  }
  const spring = data.spring;
  const working = data.parts.find(p => p.name.startsWith('Spring ') && /front/i.test(p.name));
  const red = '#ca2437';
  function detail(p, id, label, color, rotation) {
    const obj = add({model:p.section}, id, label, color, .02, .59);
    obj.userData = {rotation};
    return obj;
  }
  detail(ref, spring.free, 'As-printed spring', '#41474e', 1);
  const installed = detail(kit, working.shapes[0], working.name, red, 0);
  detail(kit, spring.drivers.outer, 'Outer lobe key', '#207087', 1);
  detail(kit, spring.drivers.sleeve, 'Axle sleeve', '#949da1', 0);
  const tip = detail(kit, spring.drivers.inner, 'Spring tab in inner lobe', '#ce801b', -1);
  // In the screw-side view the tip is behind its rim. Show its footprint through it.
  tip.material.depthTest = false;
  tip.material.side = T.FrontSide;
  tip.renderOrder = 5;
  const ghost = new T.Group();
  ghost.name = 'Free outline';
  ghost.userData = {rotation:1};
  for (const loop of spring.contours) {
    const points = loop.concat([loop[0]]).map(([x,y]) => new T.Vector3(x,y,spring.z));
    const mat = new T.LineDashedMaterial({color:0x233c4b,dashSize:.48,gapSize:.32,
      transparent:true,opacity:.8,depthTest:false,depthWrite:false});
    const trace = new T.Line(new T.BufferGeometry().setFromPoints(points), mat);
    trace.computeLineDistances();
    trace.renderOrder = 10;
    ghost.add(trace);
  }
  kit.section.add(ghost);
  // The two sliders index admissible CAD states. For the nut side, reverse the
  // slider order and reflect the left-hand centerline through the XY plane.
  const steps = data.turns.length - 1;
  const maxDiff = Math.max(...Object.keys(data.states).map(key => {
    const [l,r] = key.split('/').map(Number);
    return l-r;
  }));
  const pair = (l,r) => {
    // During cycling, interpolate between neighbors at the same tilt.
    const mix = Math.min(l,r) % 1;
    const il = Math.round(l - mix), ir = Math.round(r - mix);
    const first = data.states[il+'/'+ir];
    const next = mix ? data.states[(il+1)+'/'+(ir+1)] : first;
    const [, center, tilt, inner, outer, lo, hi, travel] = first.map((v,i) => v + (next[i]-v)*mix);
    const row = first[0], nextRow = next[0];
    // The spring bank stores the full run of CAD shapes at equal pulls.
    // Use the nearest unwinding angle, then align the keyed hub exactly.
    let index = il;
    const error = i => Math.abs(data.turns[i][0] + data.turns[i][1] - inner - outer);
    while (index > 0 && error(index-1) < error(index)) index--;
    while (index < steps && error(index+1) < error(index)) index++;
    return {row,nextRow,mix,center,tilt,inner,outer,lo,hi,travel,index,span:hi-lo,correct:outer-data.turns[index][1]};
  };
  const xyz = new Int16Array(decode(data.paths).buffer);
  const colors = ['#b82134','#056e81'];
  const frameColor = data.parts.find(p => p.name === 'Frame').color;
  const guidePiece = add(kit,data.guideShape,'Cable guide · frame detail',frameColor,.01,.62);
  guidePiece.userData.guide = true;
  const wireMeshes = [];
  // Sweep the same ten-sided circular section as the CAD along a sampled
  // centerline. Parallel transport avoids a twist at the two U-turns.
  function makeTube(label, offset, count, diameter, side) {
    const n = 10, geo = new T.BufferGeometry(), indices = [];
    const pos = new T.BufferAttribute(new Float32Array(3*count*n),3);
    const normals = new T.BufferAttribute(new Float32Array(3*count*n),3);
    geo.setAttribute('position',pos);
    geo.setAttribute('normal',normals);
    for (let k=0; k<count-1; k++) for (let j=0; j<n; j++) {
      const a=k*n+j, b=k*n+(j+1)%n;
      indices.push(a,b,a+n,a+n,b,b+n);
    }
    const end=(count-1)*n;
    for (let j=1; j<n-1; j++) indices.push(0,j+1,j,end,end+j,end+j+1);
    geo.setIndex(indices);
    const name = 'Line · ' + (side ? 'Rear ' : 'Front ') + label;
    const obj = add(kit,geo,name,label.endsWith('wire') ? '#b3b7ba' : '#999ea3',.56,.37);
    obj.userData = {wire:true};
    const pts = Array.from({length:count},()=>new T.Vector3());
    const tangent = pts.map(()=>new T.Vector3());
    const u = new T.Vector3(), v = new T.Vector3(), s = new T.Vector3(), r = new T.Vector3();
    let last = -1;
    return (pose, tint) => {
      obj.material.color.set(tint || (label.endsWith('wire') ? '#b3b7ba' : '#999ea3'));
      obj.visible = mode !== 'explode';
      const key = pose.row + pose.mix;
      if (!obj.visible || key === last) return;
      last = key;
      let start = (pose.row * data.stride + offset) * 3;
      const distance = (pose.nextRow - pose.row) * data.stride * 3;
      const coord = i => (xyz[i] + pose.mix * (xyz[i+distance]-xyz[i])) / 100;
      for (let i=0; i<count; i++) {
        pts[i].set(coord(start),coord(start+1),coord(start+2));
        start += 3;
      }
      for (let i=0; i<count-1; i++) tangent[i].subVectors(pts[i+1],pts[i]).normalize();
      tangent[count-1].copy(tangent[count-2]);
      for (let i=count-2; i>0; i--) tangent[i].add(tangent[i-1]).normalize();
      for (let i=0; i<count; i++) {
        const t=tangent[i];
        if (!i) {
          u.set(Math.abs(t.x)<.9?1:0, Math.abs(t.x)<.9?0:1, 0);
          u.cross(t).normalize();
        } else {
          s.addVectors(t,tangent[i-1]);
          u.addScaledVector(s,-u.dot(t)/(1+t.dot(tangent[i-1]))).normalize();
        }
        v.crossVectors(t,u);
        for (let j=0; j<n; j++) {
          const a = 2*Math.PI*j/n;
          r.copy(u).multiplyScalar(Math.cos(a)).addScaledVector(v,Math.sin(a));
          normals.setXYZ(i*n+j,r.x,r.y,r.z);
          r.multiplyScalar(diameter/2).add(pts[i]);
          pos.setXYZ(i*n+j,r.x,r.y,r.z);
        }
      }
      pos.needsUpdate = normals.needsUpdate = true;
      geo.computeBoundingSphere();
      obj.scale.z = side ? -1 : 1;
    };
  }
  for (const side of [0,1]) wireMeshes.push(data.wires.map(w => makeTube(...w,side)));
  // The second prototype shares geometry and material buffers with the first.
  // A half-turn separates the two cameras. Neither side is a mirrored image.
  const opposite = kit.model.clone();
  ref.pivot.add(opposite);
  function syncOpposite() {
    kit.model.children.forEach((source,i) => {
      const mirror = opposite.children[i];
      mirror.geometry = source.geometry;
      mirror.visible = source.visible;
      mirror.position.copy(source.position);
      mirror.quaternion.copy(source.quaternion);
      mirror.scale.copy(source.scale);
      mirror.castShadow = source.castShadow;
    });
    const edge = view === 'pivot' || Math.abs(Math.sin(yaw)) < .08;
    const labels = edge ? ['Screw end','Nut end'] :
      view === 'trigger' ? (capped ? ['Logo cover','Nut cover'] : ['Trigger screws','Trigger nuts']) :
      ['Grip face','Reverse'];
    if (edge ? Math.cos(yaw) < 0 : Math.sin(yaw) > 0) labels.reverse();
    $('#source').textContent = labels[0];
    $('#target').textContent = labels[1];
  }

  // Both end diagrams use actual sections and a common scale. The vertical
  // witness lines sit on the swept extrema of that pair's two lobes.
  function diagram(node) {
    const contours = data.contours.map(polys => polys.map(pts => 'M'+pts.map(p=>p.join(',')).join('L')+'Z').join(''));
    node.innerHTML = '<g transform="scale(1 -1)" stroke="currentColor" stroke-width=".32" fill="currentColor" fill-rule="evenodd">' +
      '<path fill-opacity=".11" d="'+contours[0]+'"/><path fill-opacity=".29" d="'+contours[1]+'"/>' +
      '<circle r="2.5" fill="#f1f3f3"/><circle r=".76" stroke="none"/></g>' +
      '<path class="gauge" stroke="currentColor" fill="none" stroke-width=".35"/>';
    const [inner,outer] = node.querySelectorAll('g path'), gauge = node.querySelector('.gauge');
    return p => {
      inner.setAttribute('transform','rotate('+(-p.inner)+')');
      outer.setAttribute('transform','rotate('+p.outer+')');
      gauge.setAttribute('d','M'+p.lo+' -17 V30 M'+p.hi+' -17 V30 M'+p.lo+' 27 H'+p.hi+
        ' M'+p.lo+' 27 l2.1 -1.2 m-2.1 1.2 l2.1 1.2 M'+p.hi+' 27 l-2.1 -1.2 m2.1 1.2 l-2.1 1.2');
    };
  }
  const diagrams = Array.from(document.querySelectorAll('.pairCard svg'),diagram);

  const springSize = Math.max(26, spring.radius * 2.40);
  const views = {
    springFace: [0,0,0,springSize,springSize], springAngle: [-.65,.32,0,springSize,springSize],
    offset: [-Math.PI/2, .075, -80, 208, 175],
    angle: [-.91, .17, -80, 209, 79], lobes: [0, 0, -80, 208, 66],
    side: [Math.PI, 0, -80, 208, 66], stem: [Math.PI, 0, -127, 108, 52],
    grip: [-Math.PI/2, 0, -80, 208, 72], back: [Math.PI/2, 0, -80, 208, 72],
    front: [-Math.PI/2, 0, -120.8, 130, 77],
    logo: [-1.26,.25,0,20,27],
    rails: [-Math.PI/2, 0, -65, 80, 74],
    trigger: [-1.035, Math.PI/10, -85.6, 43, 73],
    ledge: [-Math.PI/2, .61, data.pivot+3.3, 44, 73], pivot: [-.17,.12,-1.5,46,64],
    head: [-.66, .32, -11, 80, 90],
    guide: [-1.28, .91, -34.5, 36, 63], eyes: [-.70, -.25, -156, 53, 66],
    routes: [-1.29, .05, -50, 142, 84], thumb: [-.96, -35*Math.PI/180, -154.5, 59, 69],
    crown: [-Math.PI/2, 1.18, -144, 31, 53]
  };
  let mode = 'compare', view = 'angle', yaw, pitch, center, height, width, zoom, dx, dy;
  const hasPaint = data.parts.some(p=>p.paint != null);
  let separation = 1;
  let capped = true, accented = true, painted = false, withRibbon = false, context = false, routes = false, playing = false, lastStart = 0, scheduled = false, refDirty = true;
  let linked = true, left = 0, right = 0, cycleDelta = 0, tiltCenter = null;
  const tag = $('#name'), inputs = [$('#pull'),$('#pullRight')];
  for (const el of inputs) el.max = steps;
  $('#tilt').min = -maxDiff; $('#tilt').max = maxDiff;
  function dimensions(panel) {
    const boxes = {body:new T.Box3(), trigger:new T.Box3(), head:new T.Box3(), lobes:new T.Box3()};
    for (const part of panel.model.children) {
      if (part.userData.wire || part.userData.ribbon) continue;
      const box = new T.Box3().setFromObject(part, true);
      boxes.body.union(box);
      if (/trigger/i.test(part.name)) boxes.trigger.union(box);
      if (box.max.y >= 0 && box.min.y >= -35) boxes.head.union(box);
      if (/lobe/i.test(part.name)) boxes.lobes.union(box);
    }
    return Object.values(boxes).map(box => box.getSize(new T.Vector3()));
  }
  const [a,b] = [dimensions(ref),dimensions(kit)];
  const refGuide = ref.model.children.find(obj=>obj.name==='Wire guide');
  const refSize = new T.Box3().setFromObject(refGuide,true).getSize(new T.Vector3());
  a.push(refSize);
  b.push(new T.Vector3().fromArray(data.guide));
  for (const [label,i,axis] of [['Lobe span',3,'x'],['Head width',2,'z'],['Guide width',4,'z'],['Guide height',4,'y'],['Trigger width',1,'z'],['Body height',0,'y']]) {
    const row = $('#metrics').insertRow(), cell = document.createElement('th');
    cell.scope = 'row'; cell.textContent = label; row.append(cell);
    for (const vals of [a,b]) row.insertCell().textContent = vals[i][axis].toFixed(1);
  }
  $('#summary').textContent = 'Pulling the trigger ' + data.stroke.toFixed(1) + ' mm narrows the prototype from ' +
    pair(0,0).span.toFixed(1) + ' to ' + pair(steps,steps).span.toFixed(1) +
    ' mm. Four 0.61 mm Beadalon wires retract the lobes. Two printed springs reopen them, one per pair.';

  $('#limits').textContent = 'Left and right follow the logo side. Left is the screw end. Off-axis shows both pairs at one scale. The rocker can tilt up to ' + data.limit + '° either way. At that limit, pulling one side moves the other too.';
  function draw() {
    scheduled = false;
    const section = mode === 'springs', both = mode === 'both-sides', logo = view === 'logo';
    const split = both || section || mode === 'compare' || mode === 'photo';
    const exploded = mode === 'explode';
    const w = kit.host.clientWidth, h = kit.host.clientHeight;
    const stacked = h < stage.clientHeight;
    if (!w || !h) return;
    const small = window.innerWidth <= 640;
    const top = stacked ? 62 : section ? (small ? 96 : 108) : (small ? 60 : 78);
    const lowerControls = window.innerWidth <= 1140 && $('#finishes').offsetHeight > 0;
    const bottom = stacked ? 4 : section ? 95 : lowerControls ? 98 : 69;
    const usable = Math.max(76, h - top - bottom);
    const offset = view === 'offset';
    const isolated = view === 'guide' && !context;
    const fabric = withRibbon && !logo && !section && !exploded && !routes && !offset && !isolated && view !== 'crown';
    for (const obj of ref.model.children) obj.visible = !isolated || obj === refGuide;
    const wide = fabric && !['head','guide','eyes','thumb','trigger','ledge','pivot','stem','front'].includes(view);
    const unit = zoom * Math.min((w - (small ? 14 : 36)) / (wide ? Math.max(101,width) : width), usable / height);
    const poses = [pair(left,right),pair(right,left)], a = poses[0];
    for (const obj of refFabric) obj.visible = fabric;
    ribbon.visible = fabric;
    if (offset) $('#targetTitle').textContent = left === right ? 'Equal lobe spans' : 'Unequal lobe spans';
    if (logo) {
      kit.inlay.position.x = 16 * separation;
    } else if (section) {
      installed.geometry = geometry(working.shapes[a.index]);
      const twist = a.inner + a.outer;
      $('#targetTitle').textContent = 'Unwound ' + (spring.preload + twist).toFixed(1) + '°';
      $('#wind').textContent = spring.preload + '° preload + ' + twist.toFixed(1) + '° from pull';
      for (const p of [ref,kit]) for (const obj of p.section.children) {
        const spin = obj === installed ? a.correct : obj.userData.rotation * (obj === tip ? a.inner : a.outer);
        obj.rotation.z = spin * Math.PI / 180;
      }
    } else {
      for (const side of [0,1]) for (const sweep of wireMeshes[side])
        sweep(poses[side],offset ? colors[side] : routes ? '#626e7c' : null);
      for (const obj of kit.model.children) {
        const p = obj.userData;
        if (p.guide) { obj.visible = isolated; continue; }
        if (isolated) { obj.visible = false; continue; }
        if (p.wire || p.ribbon) continue;
        const coil = p.name.startsWith('Spring '), side = Number(p.reversed), pose = poses[side];
        obj.visible = (!p.ink || (painted && !routes)) && (!p.cover || capped);
        if (coil) obj.material.color.set(routes || exploded ? red : p.color);
        if (p.accent) obj.material.color.set(accented && !routes && !offset && !exploded ? p.color : frameColor);
        if (p.rotation) obj.material.color.set(offset ? colors[side] : p.color).multiplyScalar(offset ? 1 : .76);
        const fade = routes && !coil;
        if (obj.material.transparent !== fade) {
          obj.material.transparent = fade;
          obj.material.opacity = fade ? .16 : 1;
          obj.material.depthWrite = obj.castShadow = !fade && !p.ink;
          obj.material.needsUpdate = true;
        }
        if (!obj.visible) continue;
        obj.geometry = geometry(coil ? p.shapes[pose.index] : p.shapes[0]);
        const spin = coil ? pose.correct : p.rotation * (p.rotation < 0 ? pose.inner : pose.outer);
        obj.rotation.z = spin * Math.PI / 180;
        obj.position.fromArray(p.explode).multiplyScalar(exploded ? 1 : 0);
        if (p.wing) {
          const theta = a.tilt * Math.PI / 180;
          obj.rotation.x = theta;
          obj.position.y += data.pivot * (1-Math.cos(theta)) - a.center;
          obj.position.z -= data.pivot * Math.sin(theta);
        }
      }
    }
    opposite.visible = both;
    if (both) syncOpposite();
    for (const p of [ref,kit]) {
      if (p === ref && (!split || (!refDirty && !section && !both))) continue;
      const {host,renderer,camera,pivot,scene,key} = p;
      // The two filament volumes receive the same light in every view.
      const detailLight = view === 'trigger' || logo;
      if (key.userData.detail !== detailLight) {
        key.userData.detail = detailLight;
        const radius = detailLight ? 57 : 150;
        key.position.set(...(detailLight ? [320,495,195] : [-330,475,540]));
        key.intensity = detailLight ? 6.4 : 1.95;
        key.shadow.normalBias = detailLight ? .056 : .18;
        key.shadow.bias = detailLight ? -.000036 : -.00009;
        Object.assign(key.shadow.camera,{top:radius,bottom:-radius,left:-radius,right:radius});
        key.shadow.camera.updateProjectionMatrix();
      }
      p.section.visible = section;
      p.logo.visible = logo;
      p.model.visible = !section && !logo && !(both && p === ref);
      const model = logo ? p.logo : section ? p.section : (both && p === ref ? opposite : p.model);
      const pw = host.clientWidth, dpr = Math.min(devicePixelRatio || 1, 2);
      const scale = host.querySelector('.scale');
      const off = (top - bottom) / 2;
      if (p === ref && mode === 'photo') {
        const img = $('#photo img');
        const size = Math.min(pw * 1.55, usable * .91);
        img.style.width = img.style.height = size + 'px';
        const crop = {head:2.3,thumb:2.8,guide:2.9,eyes:2.8,trigger:Math.min(pw*2.95,usable*4.4)/size,
          ledge:2.8,pivot:3.1,stem:1.9,front:1.65,rails:2.45}[view] || 1;
        const offset = {head:.39,thumb:-.38,guide:.24,eyes:-.40,trigger:.019,ledge:.02,pivot:.44,stem:-.27,front:-.22,rails:.095}[view] || 0;
        const adjustX = view === 'trigger' ? -.012*size*crop*zoom : 0;
        img.style.transform = 'translate(' + (dx + adjustX) + 'px,' + (dy + off + offset * size * crop * zoom) +
          'px) scale(' + zoom * crop + ') rotate(39deg)';
        scale.textContent = 'Photo · unscaled';
        continue;
      }
      const followBar = view === 'trigger' || view === 'ledge';
      const mm = [50,20,10,5,2,1].find(x => x*unit < Math.min(followBar ? 54 : 86,pw*.34)) || 1;
      scale.style.setProperty('--scale', mm*unit+'px');
      scale.innerHTML = '<i></i>' + mm + ' mm';
      // Follow the bar center while the two cable pairs move separately.
      const follow = followBar && (p === kit || both) ? a.center : 0;
      if (logo) {
        model.position.copy(p.logoCenter).negate();
        if (p === kit) model.position.x -= 5.6*separation;
      } else model.position.set(0,follow-center,section ? -spring.z : 0);
      const turn = p === kit ? (both ? Math.PI : logo ? .46 : 0) : 0;
      pivot.rotation.set(pitch, yaw + turn, 0, 'XYZ');
      if (renderer.domElement.width !== Math.floor(pw*dpr) || renderer.domElement.height !== Math.floor(h*dpr)) {
        renderer.setPixelRatio(dpr);
        renderer.setSize(pw, h, false);
      }
      camera.left = (-pw/2 - dx)/unit;
      camera.right = (pw/2 - dx)/unit;
      camera.top = (h/2 + off + dy)/unit;
      camera.bottom = (-h/2 + off + dy)/unit;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    }
    refDirty = false;
    for (const i of [0,1]) {
      const pose = poses[i], input = inputs[i], step = i ? right : left;
      const travel = Math.max(0,pose.travel).toFixed(1), span = pose.span.toFixed(1);
      $(i ? '#strokeRight' : '#stroke').textContent = travel;
      $(i ? '#spanRight' : '#span').textContent = span;
      $(i ? '#rightGap' : '#leftGap').textContent = span;
      if (offset) diagrams[i](pose);
      input.value = step;
      input.setAttribute('aria-valuetext', travel+' mm');
      input.style.setProperty('--pct',100*step/steps+'%');
    }
    $('#tilt').value = right-left;
    const label = Math.abs(a.tilt).toFixed(1)+'°'+(a.tilt>0 ? ' left' : a.tilt<0 ? ' right' : '');
    $('#angleReadout').textContent = label;
    $('#tilt').setAttribute('aria-valuetext',label);
    $('#loading').hidden = true;
  }
  function update(camera=true) {
    tag.hidden = true;
    if (camera) refDirty = true;
    if (!scheduled) requestAnimationFrame(draw);
    scheduled = true;
  }
  const railLabel = () => view === 'back' ? 'Reverse' : accented ? 'Red upper rails' : 'Black upper rails';
  function press() {
    const guide = view === 'guide', trigger = view === 'trigger', pivot = view === 'pivot';
    const side = view === 'side' || view === 'stem';
    const pad = view === 'thumb' || view === 'crown';
    const logo = view === 'logo';
    const detail = logo || guide || trigger || pivot || view === 'ledge';
    $('#logoControls').hidden = !logo;
    $('.controls').hidden = logo;
    $('#turnPad').hidden = !pad;
    $('#turnPad span').textContent = view === 'thumb' ? 'Lettering' : 'Thumb rest';
    $('#stemFocus').hidden = !side;
    $('#stemFocus').setAttribute('aria-pressed',view === 'stem');
    $('#stemFocus span').textContent = view === 'stem' ? 'Whole cam' : 'Lower stem';
    stage.dataset.detail = view;
    stage.dataset.focus = ['head','thumb','eyes','guide','routes','trigger','pivot','stem','front','ledge','rails','crown'].includes(view) ? 'close' : 'whole';
    $('#context').hidden = !guide;
    $('#otherEnd').hidden = !pivot;
    $('#otherEnd span').textContent = Math.cos(yaw) < 0 ? 'Screw end' : 'Nut end';
    $('#caps').hidden = logo || pad || side || guide || pivot || routes || mode === 'springs' || ['eyes','thumb','head','lobes'].includes(view);
    $('#ribbon').hidden = view === 'crown' || detail || routes || view === 'offset' || mode === 'springs' || mode === 'explode';
    $('#paint').hidden = !hasPaint || view === 'rails' || side || detail || routes || mode === 'springs';
    $('#camera').value = Object.hasOwn(views,view) ? view : '';
    $('#accent').hidden = pad || detail || routes || view === 'offset' || mode === 'springs' || mode === 'explode';
    $('#pairCards').hidden = view !== 'offset';
    $('#offset').setAttribute('aria-pressed',view === 'offset');
    for (const id of ['springAngle','springFace']) $('#'+id).setAttribute('aria-pressed', view === id);
    for (const el of document.querySelectorAll('[data-view]'))
      el.setAttribute('aria-pressed', el.dataset.view === view || (el.dataset.view === 'side' && view === 'stem'));
    for (const el of document.querySelectorAll('button[data-mode]'))
      el.setAttribute('aria-pressed', el.dataset.mode === mode);
  }
  function detailLabels() {
    if (mode === 'springs' || mode === 'both-sides' || mode === 'explode' || routes || view === 'offset') return;
    if (view === 'logo') {
      $('#source').textContent = 'Finished cover';
      $('#target').textContent = separation ? 'Colors separated' : 'Colors aligned';
      $('#sourceTitle').textContent = 'Toytem Red V3.10';
      $('#targetTitle').textContent = data.inlayDepth.toFixed(2)+' mm PETG inlay';
      return;
    }
    const guide = view === 'guide', eyes = view === 'eyes';
    if (view === 'crown') {
      if (mode !== 'photo') $('#source').textContent = 'Thumb bridge';
      $('#target').textContent = 'Inside lettering';
      return;
    }
    if (view === 'rails' || view === 'thumb') {
      if (mode !== 'photo') $('#source').textContent = view === 'rails' ? 'Reference cables' : 'Thumb bridge';
      $('#target').textContent = view === 'rails' ? railLabel() : 'Thumb rest';
      return;
    }
    if (view === 'front' || view === 'ledge') {
      if (mode !== 'photo') $('#source').textContent = view === 'front' ? 'Reference stem' : 'Reference ledges';
      $('#target').textContent = view === 'front' ? 'Front stem' : 'Finger ledges';
      return;
    }
    if (view === 'side' || view === 'stem') {
      if (mode !== 'photo') $('#source').textContent = 'Reference profile';
      $('#target').textContent = view === 'stem' ? 'Lower stem' : 'Nut-side profile';
      return;
    }
    if (view === 'trigger' || view === 'pivot') {
      if (mode !== 'photo') $('#source').textContent = view === 'trigger' ? 'Reference trigger' : 'Reference pivot';
      $('#target').textContent = view === 'pivot' ? (Math.cos(yaw) < 0 ? 'Nut end' : 'Screw end') :
        capped ? 'Flush white logo' : 'Covers removed';
      return;
    }
    const measure = (w,h) => w.toFixed(1) + ' × ' + h.toFixed(1) + ' mm';
    if (mode !== 'photo') {
      $('#source').textContent = guide ? measure(refSize.z,refSize.y) : eyes ?
        (withRibbon ? 'Reference sling' : 'Lower eyes') : withRibbon ? 'With sling' : 'Fixed reference';
    }
    $('#target').textContent = guide ? measure(data.guide[2],data.guide[1]) : eyes ?
      (withRibbon ? '8 mm ribbon' : 'Lower eyes') : withRibbon ? '8 mm ribbon' : railLabel();
  }
  function look(name) {
    if (name === 'logo') {
      play(false);
      mode = 'compare';
      stage.dataset.mode = mode;
      $('#photo').hidden = true;
      ref.renderer.domElement.hidden = false;
    }
    if (['routes','guide','eyes','trigger','pivot','side','stem','front','ledge','rails','thumb','crown'].includes(name) && mode === 'explode') {
      mode = 'solo';
      stage.dataset.mode = mode;
    }
    view = name;
    routes = name === 'routes';
    const springs = mode === 'springs';
    $('#camera').hidden = springs;
    $('#paint').hidden = routes || springs;
    $('#springTools').hidden = !springs;
    $('#views').hidden = springs;
    $('#target').textContent = springs ? 'Left · Screw side' : name === 'offset' ? 'Off-axis · Grip view' :
      mode === 'explode' ? 'Springs in red · Wires hidden' :
      routes ? 'Wires and springs' : railLabel();
    $('#sourceTitle').textContent = springs ? 'Free spring' : mode === 'both-sides' ? 'Toytem Red V3.10' : 'Totem Cam 1.50';
    if (!springs) $('#targetTitle').textContent = name === 'offset' ? 'Unequal lobe spans' : 'Toytem Red V3.10';
    if (name === 'trigger' && mode === 'photo') {
      // Match the catalog image's rising wing. Keep the CAD comparison at 18°.
      [yaw,pitch,center,height,width] = [-48*Math.PI/180,23*Math.PI/180,-87.65,47,72];
    } else {
      [yaw, pitch, center, height, width] = name === 'guide' && context ?
        [-1.23, .32, -35, 49, 69] : views[name];
    }
    detailLabels();
    if (mode === 'explode') {
      const depth = Math.max(...data.parts.map(p => Math.abs(p.explode[2]))) + 29;
      const x = Math.max(...data.parts.map(p => Math.abs(p.explode[0]))) + 32;
      width = Math.max(width, (Math.abs(Math.sin(yaw))*depth + Math.abs(Math.cos(yaw))*x)*2);
      if (view === 'head') height = 110;
      else if (['angle','grip','lobes'].includes(view)) height = 245;
    }
    zoom = 1; dx = dy = 0;
    press(); update();
  }
  function display(next) {
    mode = next;
    stage.dataset.mode = mode;
    const photo = mode === 'photo';
    $('#photo').hidden = !photo;
    ref.renderer.domElement.hidden = photo;
    $('#source').textContent = photo ? 'Photo · Totem MT' : mode === 'springs' ? 'As printed' : 'Fixed reference';
    if (mode === 'springs') look('springFace');
    else if (mode === 'both-sides') look('grip');
    else look(['explode','photo'].includes(mode) || view==='offset' || view==='logo' || view.startsWith('spring') || !views[view] ? 'angle' : view);
  }
  // Linked pulls reproduce the original symmetric stroke. Separate pulls
  // retain the opposite setting up to the rocker's real angular stop.
  function setLinked(on) {
    linked = on;
    $('#link').setAttribute('aria-pressed',on);
    $('#link').title = on ? 'Unlock for independent pulls' : 'Link both pulls at the average position';
    if (on) {
      const mean = Math.round((left + right)/2);
      setPair(mean,mean);
    }
  }
  function setPair(l,r) {
    tiltCenter = null;
    left = clamp(Math.round(l),0,steps); right = clamp(Math.round(r),0,steps);
    update(false);
  }
  function changePull(side,n) {
    play(false);
    if (linked) setPair(n,n);
    else if (!side) setPair(n,clamp(right,n-maxDiff,n+maxDiff));
    else setPair(clamp(left,n-maxDiff,n+maxDiff),n);
  }
  function adjustTilt(delta) {
    play(false); setLinked(false);
    const anchor = tiltCenter ?? (left+right)/2;
    const high = clamp(Math.round(anchor+Math.abs(delta)/2),Math.abs(delta),steps);
    if (delta > 0) setPair(high,high-delta);
    else setPair(high+delta,high);
    tiltCenter = anchor;
  }
  function demo() {
    const reverse = view === 'offset' && left > right;
    play(false); setLinked(false);
    const low = Math.floor((steps-maxDiff)/2), high = low+maxDiff;
    setPair(reverse?low:high, reverse?high:low);
    display('solo'); look('offset');
  }
  function animate(now) {
    if (!playing) return;
    const n = (steps-Math.abs(cycleDelta)) * (1-Math.cos((now-lastStart)/720))/2;
    left = n+Math.max(0,cycleDelta); right = n+Math.max(0,-cycleDelta);
    update(false);
    requestAnimationFrame(animate);
  }
  function play(run) {
    if (run === playing) return;
    playing = run;
    $('#cycle').setAttribute('aria-pressed',run);
    $('#cycle span').textContent = run ? 'Pause' : 'Cycle';
    if (run) {
      tiltCenter = null;
      cycleDelta = Math.round(left-right);
      lastStart = performance.now() - Math.acos(1 - 2*Math.min(left,right)/(steps-Math.abs(cycleDelta))) * 720;
      requestAnimationFrame(animate);
    }
  }
  for (const b of document.querySelectorAll('button[data-mode]')) b.onclick = () => display(b.dataset.mode);
  for (const b of document.querySelectorAll('[data-view]')) b.onclick = () => look(b.dataset.view);
  function home() { look(view === 'logo' ? 'logo' : mode === 'springs' ? 'springFace' : mode === 'both-sides' ? 'grip' : 'angle'); }
  $('#reset').onclick = home;
  $('#springFace').onclick = () => look('springFace');
  $('#springAngle').onclick = () => look('springAngle');
  $('#ghost').onclick = () => {
    ghost.visible = !ghost.visible;
    $('#ghost').setAttribute('aria-pressed', ghost.visible);
    update(false);
  };
  $('#camera').onchange = e => look(e.target.value);
  function showCaps(on) {
    capped = on;
    $('#caps').setAttribute('aria-pressed', on);
    detailLabels();
    update();
  }
  function turnAxle() {
    yaw += Math.PI;
    detailLabels();
    press(); update();
  }
  function separateInlay(percent) {
    separation = percent / 100;
    const slider = $('#separate');
    slider.value = percent;
    slider.style.setProperty('--pct',percent+'%');
    slider.setAttribute('aria-valuetext',percent+'% separated');
    detailLabels(); update();
  }
  $('#separate').style.setProperty('--pct','100%');
  $('#separate').oninput = e => separateInlay(Number(e.target.value));
  $('#flush').onclick = () => separateInlay(0);
  $('#apart').onclick = () => separateInlay(100);
  $('#onTrigger').onclick = () => { showCaps(true); look('trigger'); };
  $('#caps').onclick = () => showCaps(!capped);
  $('#otherEnd').onclick = turnAxle;
  $('#turnPad').onclick = () => look(view === 'thumb' ? 'crown' : 'thumb');
  $('#stemFocus').onclick = () => look(view === 'stem' ? 'side' : 'stem');
  $('#context').onclick = () => {
    context = !context;
    $('#context').setAttribute('aria-pressed', context);
    look('guide');
  };
  function showRibbon(on) {
    withRibbon = on;
    $('#ribbon').setAttribute('aria-pressed', on);
    detailLabels();
    update();
  }
  $('#ribbon').onclick = () => showRibbon(!withRibbon);
  $('#accent').onclick = () => {
    accented = !accented;
    $('#accent').setAttribute('aria-pressed', accented);
    detailLabels();
    update(false);
  };
  $('#paint').onclick = () => {
    painted = !painted;
    $('#paint').setAttribute('aria-pressed', painted);
    if (painted && view === 'thumb') look('crown');
    else update(false);
  };
  $('#cycle').onclick = () => play(!playing);
  $('#opened').onclick = () => { play(false); setPair(0,0); };
  $('#pulled').onclick = () => { play(false); setPair(steps,steps); };
  $('#link').onclick = () => { play(false); setLinked(!linked); };
  $('#offset').onclick = demo;
  $('#level').onclick = () => { play(false); setLinked(true); };
  $('#tilt').oninput = e => adjustTilt(-Number(e.target.value));
  inputs.forEach((el,i) => el.oninput = () => changePull(i,Number(el.value)));
  $('#info').onclick = () => { play(false); $('#notes').showModal(); };
  $('#close').onclick = () => $('#notes').close();
  function magnify(factor) {
    zoom = clamp(zoom*factor, .35, 10); update();
  }
  $('#minus').onclick = () => magnify(1/1.2);
  $('#plus').onclick = () => magnify(1.2);
  stage.onwheel = e => {
    e.preventDefault();
    magnify(Math.exp(clamp(-e.deltaY*.0017, -.28, .28)));
  };
  function orbit(x,y) {
    yaw += x; pitch = clamp(pitch + y, -Math.PI/2, Math.PI/2);
    if (view === 'offset') $('#targetTitle').textContent = 'Toytem Red V3.10';
    if (!routes && !['logo','guide','eyes','trigger','pivot','stem','front','ledge','rails','crown'].includes(view)) view = 'custom';
    detailLabels();
    press(); update();
  }
  function identify(x,y) {
    const bounds = kit.host.getBoundingClientRect();
    const panel = x < bounds.left || y < bounds.top ? ref : kit;
    const r = panel.host.getBoundingClientRect(), area = stage.getBoundingClientRect();
    if (panel === ref && mode === 'photo') return;
    const ray = new T.Raycaster();
    ray.setFromCamera({x:(x-r.left)/r.width*2-1, y:1-(y-r.top)/r.height*2}, panel.camera);
    const root = view === 'logo' ? panel.logo : mode === 'springs' ? panel.section :
      (mode === 'both-sides' && panel === ref ? opposite : panel.model);
    const hits = ray.intersectObjects(root.children.filter(o => o.visible && o !== ghost));
    tag.hidden = !hits.length;
    if (!hits.length) return;
    const lead = routes && hits.find(hit => hit.object.userData.wire || hit.object.userData.shapes?.length > 1);
    const part = (lead || hits[0]).object;
    tag.textContent = panel === kit || mode === 'both-sides' ? part.name.replace(/\bFront\b/, 'Left').replace(/\bRear\b/, 'Right') : part.name;
    tag.style.left = clamp(x-area.left+10,4,area.width-tag.offsetWidth-4)+'px';
    tag.style.top = clamp(y-area.top-38,4,area.height-tag.offsetHeight-4)+'px';
  }
  const pointers = new Map();
  stage.onpointerdown = e => {
    if (e.target.closest('button,nav,.group,select')) return;
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId,{x:e.clientX,y:e.clientY,pan:e.shiftKey || e.button!==0,drag:false});
    if (pointers.size>1) for (const ptr of pointers.values()) ptr.drag = true;
  };
  stage.onpointermove = e => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const x = e.clientX - p.x, y = e.clientY - p.y;
    if (!p.drag && Math.hypot(x,y)<3) return;
    p.drag = true;
    if (pointers.size===2) {
      const q = [...pointers.values()].find(v=>v!==p);
      magnify(Math.hypot(e.clientX-q.x,e.clientY-q.y)/Math.max(1,Math.hypot(p.x-q.x,p.y-q.y)));
    } else if (p.pan) {
      dx += x; dy += y; update();
    } else orbit(x*.009,y*.009);
    p.x = e.clientX; p.y = e.clientY;
  };
  stage.onpointerup = e => {
    const p = pointers.get(e.pointerId);
    if (p && !p.drag) identify(e.clientX,e.clientY);
    pointers.delete(e.pointerId);
  };
  stage.onlostpointercapture = stage.onpointercancel = e => pointers.delete(e.pointerId);
  stage.oncontextmenu = e => e.preventDefault();
  stage.onkeydown = e => {
    if (e.target !== stage) return;
    const keys = {ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,-.12],ArrowDown:[0,.12]};
    if (keys[e.key]) { e.preventDefault(); orbit(...keys[e.key]); }
    if (e.key === 'Escape') home();
    if (e.key === '+' || e.key === '=') magnify(1.2);
    if (e.key === '-') magnify(1/1.2);
  };
  new ResizeObserver(() => update()).observe(stage);
  function restoreView() {
    const key = location.hash.slice(1);
    display(['photo','solo','explode','springs','both-sides'].includes(key) ? key : 'compare');
    if (key === 'offset') demo();
    else if (key === 'logo') look('logo');
    else if (key === 'rails') {
      play(false); setPair(steps/2,steps/2);
      display('both-sides'); look('rails');
    }
    else if (key === 'trigger-photo') { display('photo'); look('trigger'); }
    else if (key === 'caps' || key === 'uncovered') {
      display('both-sides'); look('trigger'); showCaps(key === 'caps');
    } else if (key === 'nut') { look('pivot'); turnAxle(); }
    else if (key === 'ribbon') { look('angle'); showRibbon(true); }
    else if (key === 'threaded') { look('eyes'); showRibbon(true); }
    else if (Object.hasOwn(views, key) && !key.startsWith('spring')) look(key);
  }
  window.addEventListener('hashchange', restoreView);
  restoreView();
})().catch(error => {
  document.querySelector('#loading').textContent = 'Open this file in a recent browser with WebGL enabled. ' + error.message;
  console.error(error);
});
