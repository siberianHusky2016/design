// Study 12 adaptation of references/cams/BlackDiamond/compare.js.
// GLBs share +Y toward the head and the axle midpoint as world origin.
'use strict';
(async () => {
  const T = THREE, $ = selector => document.querySelector(selector);
  const stage = $('#stage'), mix = $('#mix');
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const pressed = (el, flag) => el.setAttribute('aria-pressed', String(flag));

  // Each assembly has one packed binary chunk. Preserve linear reference colors,
  // and convert the B4 generator's sRGB filament swatches before shading.
  async function read(id, print) {
    const tag = $(id);
    const bytes = Uint8Array.fromBase64 ? Uint8Array.fromBase64(tag.textContent)
      : Uint8Array.from(atob(tag.textContent), c => c.charCodeAt(0));
    tag.remove();
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const buffer = await new Response(stream).arrayBuffer();
    const size = new DataView(buffer).getUint32(12, true), base = 28 + size;
    const file = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, size)));
    function attribute(i) {
      const a = file.accessors[i], view = file.bufferViews[a.bufferView];
      const width = {SCALAR:1, VEC2:2, VEC3:3}[a.type];
      const Type = {5121:Uint8Array, 5123:Uint16Array, 5125:Uint32Array, 5126:Float32Array}[a.componentType];
      const offset = base + (view.byteOffset || 0) + (a.byteOffset || 0);
      return new T.BufferAttribute(new Type(buffer, offset, width * a.count), width);
    }
    const maps = await Promise.all((file.textures || []).map(async ({source}) => {
      const image = file.images[source], view = file.bufferViews[image.bufferView];
      const pixels = new Uint8Array(buffer, base + (view.byteOffset || 0), view.byteLength);
      const bitmap = await createImageBitmap(new Blob([pixels], {type:image.mimeType}));
      const map = new T.Texture(bitmap);
      map.flipY = false;
      map.wrapS = map.wrapT = T.RepeatWrapping;
      map.colorSpace = T.SRGBColorSpace;
      map.needsUpdate = true;
      return map;
    }));
    const root = new T.Group();
    const bounds = {body:new T.Box3(), all:new T.Box3(), lobes:new T.Box3(),
      head:new T.Box3(), grip:new T.Box3(), sleeve:new T.Box3()};
    const tint = new T.Color(print ? 0xc95420 : 0x155fc4);
    for (const index of file.scenes[file.scene].nodes) {
      const {name, mesh} = file.nodes[index];
      const sling = /^Sling/i.test(name);
      const lobe = print ? /^0[67]_/.test(name) : /\blobe/i.test(name);
      const head = lobe || (print ? /^(11|12|14|15)_/.test(name) : /\baxle/i.test(name));
      const grip = print ? /^05_/.test(name) : /^Trigger(?! wire)/i.test(name);
      for (const primitive of file.meshes[mesh].primitives) {
        const attrs = primitive.attributes, g = new T.BufferGeometry();
        g.setAttribute('position', attribute(attrs.POSITION));
        g.setIndex(attribute(primitive.indices));
        if (attrs.NORMAL !== undefined) g.setAttribute('normal', attribute(attrs.NORMAL));
        if (attrs.TEXCOORD_0 !== undefined) g.setAttribute('uv', attribute(attrs.TEXCOORD_0));
        g.computeBoundingBox();
        const box = g.boundingBox.clone();
        box.min.multiplyScalar(1000);
        box.max.multiplyScalar(1000);
        bounds.all.union(box);
        if (!sling) bounds.body.union(box);
        if (lobe) bounds.lobes.union(box);
        if (head) bounds.head.union(box);
        if (grip) bounds.grip.union(box);
        if (/sleeve/i.test(name)) bounds.sleeve.union(box);
        const surface = file.materials[primitive.material], p = surface.pbrMetallicRoughness;
        const color = new T.Color().fromArray(p.baseColorFactor || [1,1,1]);
        if (print) color.convertSRGBToLinear();
        const common = {side:surface.doubleSided ? T.DoubleSide : T.FrontSide,
          flatShading:attrs.NORMAL === undefined};
        const finish = new T.MeshStandardMaterial({...common, color, metalness:p.metallicFactor,
          roughness:p.roughnessFactor, transparent:surface.alphaMode === 'BLEND',
          depthWrite:surface.alphaMode !== 'BLEND', opacity:p.baseColorFactor?.[3] ?? 1,
          map:maps[p.baseColorTexture?.index] || null});
        const highlight = new T.MeshStandardMaterial({...common, color:tint, roughness:.6});
        const part = new T.Mesh(g, finish);
        part.name = name;
        part.userData = {sling, box, finish, highlight};
        part.castShadow = !finish.transparent && !/^18_/.test(name);
        part.receiveShadow = true;
        root.add(part);
      }
    }
    root.scale.setScalar(1000);
    for (const [key, box] of Object.entries(bounds))
      if (box.isEmpty()) throw Error('Missing geometry for ' + key);
    return {root, bounds};
  }

  // Rectangular light sources in the reflection map reveal the edges of the
  // metal parts without external lighting assets.
  function environment() {
    const c = document.createElement('canvas');
    c.width = 512; c.height = 256;
    const ctx = c.getContext('2d'), grad = ctx.createLinearGradient(0, 0, 0, 256);
    for (const [y, color] of [[0,'#fffef7'],[.31,'#c9d3db'],[.55,'#364347'],[1,'#9c9c96']])
      grad.addColorStop(y, color);
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 256);
    for (const x of [12, 122, 280, 418]) {
      ctx.fillStyle = '#ffffff'; ctx.fillRect(x, 44, 56, 74);
      ctx.fillStyle = '#121924'; ctx.fillRect(x+56, 40, 16, 106);
    }
    const t = new T.CanvasTexture(c);
    t.mapping = T.EquirectangularReflectionMapping;
    t.colorSpace = T.SRGBColorSpace;
    return t;
  }

  function pane(canvas, model) {
    const renderer = new T.WebGLRenderer({canvas, alpha:true, antialias:true});
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    const scene = new T.Scene(), camera = new T.OrthographicCamera(-1,1,1,-1,1,2400);
    camera.position.z = 1000;
    scene.environment = environment();
    scene.add(model.root, new T.HemisphereLight(0xfffefa, 0xd4ddea, .74));
    function lamp(position, tint, power) {
      const light = new T.DirectionalLight(tint, power);
      light.position.fromArray(position);
      scene.add(light);
      return light;
    }
    const key = lamp([-240,440,530], 0xfffbf6, 1.81);
    lamp([345,70,180], 0xe4efff, .78);
    lamp([160,150,-330], 0xffffff, 1.45);
    key.castShadow = true;
    key.shadow.mapSize.set(1536, 2048);
    key.shadow.normalBias = .095;
    key.shadow.bias = -.00008;
    Object.assign(key.shadow.camera, {top:100,bottom:-307,left:-152,right:152,near:220,far:1220});
    key.shadow.camera.updateProjectionMatrix();
    return {canvas, renderer, scene, camera, ...model};
  }

  const [ref, design] = await Promise.all([read('#reference',false),read('#design',true)]);
  const pair = [pane($('#a'),ref),pane($('#b'),design)];
  function metrics(model) {
    const {body, lobes, head, grip} = model.bounds;
    return [lobes.max.x-lobes.min.x, head.max.z-head.min.z, grip.max.z-grip.min.z,
      -(grip.max.y+grip.min.y)/2, -body.min.y, body.max.y-body.min.y];
  }
  const a = metrics(ref), b = metrics(design);
  // Ignore float32 noise at half-tenths when formatting nominal CAD sizes.
  const decimal = n => (Math.sign(n) * Math.round(Math.abs(n)*10 + .0001) / 10).toFixed(1);
  const labels = ['Open lobe span', 'Head width', 'Trigger width', 'Axles to trigger center',
    'Axles to loop bottom', 'Body height'];
  labels.forEach((label, i) => {
    const row = $('tbody').insertRow();
    const button = document.createElement('button');
    button.textContent = label;
    row.appendChild(document.createElement('th')).appendChild(button);
    row.onclick = () => measure(i);
    row.style.cursor = 'pointer';
    row.insertCell().textContent = decimal(a[i]);
    row.insertCell().textContent = decimal(b[i]);
    const delta = b[i] - a[i];
    row.insertCell().textContent = (delta >= .05 ? '+' : '') + decimal(delta);
  });

  const angles = {angle:[1.04,.105], lobe:[0,0], front:[Math.PI/2,0], top:[0,Math.PI/2]};
  const initial = {orbit:false, dimension:-1, mode:'split', view:'angle', focus:'whole', sling:false, measure:false,
    yaw:angles.angle[0], pitch:angles.angle[1], zoom:1, x:0, y:0};
  const state = {...initial};
  let pending = false, frame = null;
  function redraw(refit = false) {
    if (refit) frame = null;
    if (pending) return;
    pending = true;
    requestAnimationFrame(() => {pending = false; draw();});
  }
  function fit() {
    state.zoom = 1; state.x = state.y = 0;
    redraw(true);
  }
  function zoom(scale, x = 0, y = 0) {
    const next = clamp(state.zoom * scale, .3, 12), ratio = next / state.zoom;
    state.x = x + (state.x - x) * ratio;
    state.y = y + (state.y - y) * ratio;
    state.zoom = next;
    redraw();
  }
  function blend() {
    const t = Number(mix.value) / 100;
    $('#a').style.opacity = state.mode === 'ghost' ? Math.min(1, 1.45*(1-t)) : 1;
    $('#b').style.opacity = state.mode === 'ghost' ? Math.min(1, 1.45*t) : 1;
  }
  function update() {
    const overlay = state.mode === 'ghost', solo = state.mode === 'solo';
    pressed($('#pan'),!state.orbit);
    pressed($('#orbit'),state.orbit);
    stage.style.cursor = state.orbit ? 'grab' : 'move';
    stage.className = state.mode;
    stage.classList.toggle('detail', state.focus !== 'whole');
    $('#right').hidden = $('#b').hidden = solo;
    $('#blend').hidden = !overlay;
    $('#alignment').textContent = solo ? 'Z4 reconstruction' : 'Axle midpoints aligned · Same scale';
    $('#metrics').hidden = !state.measure;
    for (const key of ['mode', 'view', 'focus'])
      for (const button of document.querySelectorAll('[data-' + key + ']'))
        pressed(button, state[key] === button.dataset[key]);
    pressed($('#sling'), state.sling);
    pressed($('#measure'), state.measure || state.dimension >= 0);
    document.querySelectorAll('tbody button').forEach((button,i) => pressed(button, state.dimension === i));
    for (const pane of pair) for (const part of pane.root.children) {
      const {sling, finish, highlight} = part.userData;
      part.visible = !sling || state.sling;
      part.material = overlay ? highlight : finish;
    }
    blend();
    redraw(true);
  }

  // Use the union of the two projected envelopes for one shared orthographic
  // camera. Changing the focus never scales or shifts either model separately.
  function framing(items, rotation, w, h) {
    const region = new T.Box3();
    for (const item of items) {
      const {body, head, grip, sleeve} = item.bounds;
      for (const part of item.root.children) {
        if (!part.visible) continue;
        const box = part.userData.box.clone();
        if (state.focus === 'head') box.min.y = Math.max(box.min.y, head.min.y - 9);
        if (state.focus === 'stem') {
          // Fit the guard, both cuffs and a short section of the finger bar.
          box.min.y = Math.max(box.min.y, sleeve.min.y - 12.5);
          box.max.y = Math.min(box.max.y, sleeve.max.y + 12);
          const half = w < 300 ? 9.5 : 16;
          for (const axis of ['x','z']) {
            box.min[axis] = Math.max(box.min[axis], -half);
            box.max[axis] = Math.min(box.max[axis], half);
          }
        }
        if (state.focus === 'trigger') {
          box.max.y = Math.min(box.max.y, grip.max.y + 9);
          box.min.y = Math.max(box.min.y, grip.min.y - 11);
        }
        if (state.focus === 'loop') {
          box.max.y = Math.min(box.max.y, grip.min.y - 6);
          box.min.y = Math.max(box.min.y, body.min.y);
        }
        if (!box.isEmpty()) region.union(box.applyMatrix4(rotation));
      }
    }
    const size = region.getSize(new T.Vector3()), center = region.getCenter(new T.Vector3());
    const top = Math.max(42, $('#left').offsetHeight + $('#left').offsetTop + 7)
      + (state.focus === 'stem' ? 8 : 0)
      + (state.dimension >= 0 && state.dimension < 3 ? 28 : 0);
    const bottom = state.mode === 'ghost' ? 64 : 39;
    const margin = state.dimension >= 3 ? Math.min(88, w*.35) : Math.min(55, w*.16);
    const unit = Math.min((w - margin) / size.x,
      Math.max(h - top - bottom, 60) / size.y);
    center.applyMatrix4(rotation.clone().invert());
    return {unit, center, dy:(top-bottom)/2};
  }
  function draw() {
    // On a tall phone, two head details fit better above one another.
    const stack = state.mode === 'split' && ['head','trigger'].includes(state.focus) &&
      stage.clientWidth < 640 && stage.clientHeight > stage.clientWidth;
    stage.classList.toggle('stacked', stack);
    const w = stage.clientWidth / (state.mode === 'split' && !stack ? 2 : 1);
    const h = stage.clientHeight / (stack ? 2 : 1);
    if (!w || !h) return;
    const items = state.mode === 'solo' ? pair.slice(0,1) : pair;
    // Positive yaw points the camera toward +X, the marked side of the grip.
    const rotation = new T.Matrix4().makeRotationFromEuler(new T.Euler(state.pitch, -state.yaw, 0));
    if (!frame) frame = framing(items, rotation, w, h);
    const unit = frame.unit * state.zoom;
    const pivot = frame.center.clone().applyMatrix4(rotation);
    const ratio = Math.min(devicePixelRatio || 1, 2);
    for (const {canvas,renderer,root,camera,scene} of items) {
      if (canvas.width !== Math.floor(w*ratio) || canvas.height !== Math.floor(h*ratio)) {
        renderer.setPixelRatio(ratio);
        renderer.setSize(w, h, false);
      }
      root.rotation.set(state.pitch, -state.yaw, 0);
      const x = pivot.x - state.x/unit, y = pivot.y + (state.y + frame.dy)/unit;
      camera.left = x - w/(2*unit); camera.right = x + w/(2*unit);
      camera.bottom = y - h/(2*unit); camera.top = y + h/(2*unit);
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    }
    drawDimensions(w, h, pivot, unit, stack);
    const length = [100,50,20,10,5,2,1,.5].find(n => n*unit < Math.min(100,w*.42)) || .1;
    $('#bar i').style.width = length * unit + 'px';
    $('#bar span').textContent = length + ' mm';
    $('#percent').textContent = Math.round(100 * state.zoom) + '%';
    $('#status').hidden = true;
    window.ready = true;
  }

  function measure(i) {
    state.dimension = state.dimension === i ? -1 : i;
    state.mode = 'split';
    state.sling = false;
    state.focus = ['head','head','trigger','whole','whole','whole'][i];
    state.view = i === 0 ? 'lobe' : 'front';
    [state.yaw, state.pitch] = angles[state.view];
    if (matchMedia('(max-width:750px), (max-height:590px)').matches) state.measure = false;
    update(); fit();
  }
  function drawDimensions(w, h, pivot, unit, stack) {
    const i = state.dimension;
    for (const [j, item] of pair.entries()) {
      const line = $(j ? '#toyDim' : '#refDim');
      line.hidden = i < 0;
      if (line.hidden) continue;
      const {head, lobes, grip, body} = item.bounds;
      const value = (j ? b : a)[i], vertical = i >= 3;
      // The front camera looks down +X, with increasing Z to screen left.
      const box = [lobes, head, grip][i];
      const x = vertical ? -body.min.z :
        (i === 0 ? box.max.x+box.min.x : -box.max.z-box.min.z)/2;
      const y = vertical ? (i === 5 ? body.max.y : 0) - value/2 : box.max.y;
      line.classList.toggle('vertical', vertical);
      line.style.width = value * unit + 'px';
      line.style.left = ((stack ? .5 : j+.5)*w + state.x + (x-pivot.x)*unit + (vertical ? 20 : 0)) + 'px';
      line.style.top = ((stack ? j+.5 : .5)*h + state.y + frame.dy + (pivot.y-y)*unit - (vertical ? 0 : 18)) + 'px';
      line.firstElementChild.textContent = decimal(value) + ' mm';
    }
  }
  function reset() {
    Object.assign(state, initial);
    mix.value = '50';
    update(); fit();
  }
  for (const button of document.querySelectorAll('[data-mode],[data-view],[data-focus]')) {
    button.onclick = () => {
      const [key, value] = Object.entries(button.dataset)[0];
      state.dimension = -1;
      if (key === 'mode') {
        if (value === 'solo') {state.sling = true; state.focus = 'whole';}
        else if (state.mode === 'solo') state.sling = false;
      }
      state[key] = value;
      if (key === 'focus' && (state.view === 'top' || !state.view)) state.view = 'angle';
      if (key === 'view' || key === 'focus') [state.yaw, state.pitch] = angles[state.view];
      update(); fit();
    };
  }
  $('#pan').onclick = () => {state.orbit=false;update()};
  $('#orbit').onclick = () => {state.orbit=true;update()};
  $('#measure').onclick = () => {
    state.measure = !state.measure;
    if (!state.measure) state.dimension = -1;
    update();
  };
  $('#sling').onclick = () => {state.sling = !state.sling; update(); fit();};
  $('#reset').onclick = reset;
  $('#percent').onclick = fit;
  $('#plus').onclick = () => zoom(1.25);
  $('#minus').onclick = () => zoom(.8);
  mix.oninput = blend;
  $('#blend').onpointerdown = event => event.stopPropagation();
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !photos.open) {
      if (state.measure || state.dimension >= 0) {state.measure = false; state.dimension = -1; update();}
      else reset();
    }
  });
  const points = new Map();
  function gesture() {
    const [p,q] = points.values();
    if (!q) return {x:p.x, y:p.y, distance:0};
    return {x:(p.x+q.x)/2, y:(p.y+q.y)/2, distance:Math.hypot(p.x-q.x,p.y-q.y)};
  }
  function relative(x,y) {
    const {width, height, top, left} = $('#a').getBoundingClientRect();
    return [(x-left)%width - width/2, (y-top)%height - height/2 - (frame?.dy || 0)];
  }
  stage.onpointerdown = event => {
    if (points.size >= 2) return;
    stage.setPointerCapture(event.pointerId);
    points.set(event.pointerId, {x:event.clientX, y:event.clientY,
      orbit:event.button===2 || (state.orbit !== event.shiftKey)});
  };
  stage.onpointermove = event => {
    if (!points.has(event.pointerId)) return;
    const previous = gesture();
    const pointer = points.get(event.pointerId);
    Object.assign(pointer,{x:event.clientX,y:event.clientY});
    const current = gesture(), dx = current.x - previous.x, dy = current.y - previous.y;
    if (previous.distance || !pointer.orbit) {
      if (previous.distance) zoom(current.distance/previous.distance, ...relative(previous.x,previous.y));
      state.x += dx; state.y += dy;
    } else {
      state.yaw -= dx*.011;
      state.pitch = clamp(state.pitch+dy*.008, -Math.PI/2, Math.PI/2);
      state.view = '';
      if (state.dimension >= 0) {state.dimension = -1; update();}
      for (const button of document.querySelectorAll('[data-view]')) pressed(button, false);
    }
    redraw();
  };
  stage.onlostpointercapture = stage.onpointercancel = stage.onpointerup =
    event => points.delete(event.pointerId);
  stage.oncontextmenu = event => event.preventDefault();
  stage.ondblclick = event => {if (!event.target.closest('#blend')) fit();};
  stage.addEventListener('wheel', event => {
    event.preventDefault();
    zoom(Math.exp(-event.deltaY * (event.deltaMode ? .03 : .0015)), ...relative(event.clientX,event.clientY));
  }, {passive:false});
  stage.onkeydown = event => {
    if (event.target !== stage) return;
    const step = {ArrowRight:[1,0],ArrowLeft:[-1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[event.key];
    if (event.key === 'Home') {event.preventDefault();reset();return}
    if (!step) return;
    event.preventDefault();
    if (state.orbit !== event.shiftKey) {
      state.yaw -= step[0]*.12;
      state.pitch = clamp(state.pitch+step[1]*.12, -Math.PI/2, Math.PI/2);
      state.view = '';state.dimension = -1;update();
    } else {state.x+=step[0]*24;state.y+=step[1]*24;redraw()}
  };
  new ResizeObserver(() => redraw(true)).observe(stage);
  // The photographs are cropped in CSS. These two fixed camera fits use one
  // uniform scale per photo and leave any silhouette differences visible.
  const photos = $('#photos'), images = $('#photopair'), fade = $('#fade');
  const projections = new Map();
  let photoB4 = false;
  function photoView(detail) {
    const key = Number(detail) + 2 * Number(photoB4);
    if (!projections.has(key)) {
      const {renderer, root, scene, canvas} = pair[Number(photoB4)];
      const [w, h, scale, yaw, pitch, cy] = detail
        ? [470, 476, 9.44, Math.PI+.185, -.04, -6.75]
        : [250, 861, 2.865, 1.226, -.059, -125.7];
      for (const part of root.children) {
        part.visible = true;
        part.material = part.userData.finish;
      }
      root.rotation.set(pitch, -yaw, 0);
      const k = .5/scale, y = cy * Math.cos(pitch);
      const cam = new T.OrthographicCamera(-w*k,w*k,y+h*k,y-h*k,1,2400);
      cam.position.z = 1000;
      renderer.setPixelRatio(3);
      renderer.setSize(w,h,false);
      renderer.render(scene,cam);
      projections.set(key,canvas.toDataURL());
      update();
      draw();
    }
    $('#projection').src = projections.get(key);
    $('#renderCaption').textContent = photoB4 ? 'B4 · Study 12' : 'Z4 reconstruction';
    $('#projection').alt = (photoB4 ? 'BlockDiamond B4 Blue .3' : 'Black Diamond Z4 .3 reconstruction') + ' at the approximate photo angle';
    pressed($('#photoZ4'),!photoB4);
    pressed($('#photoB4'),photoB4);
    $('#product').hidden = detail;
    $('#macro').hidden = !detail;
    images.classList.toggle('detail',detail);
    pressed($('#headPhoto'),detail);
    pressed($('#fullPhoto'),!detail);
    const credit = detail ? 'Blue Sheep · BD11213' : 'Black Diamond Equipment · 262244';
    $('#credit').textContent = credit + ' · Approximate camera match · ' +
      (photoB4 ? 'B4 uses the same scale and axle origin as the Z4 reconstruction' : 'Z4 reconstructed from measurements and photos');
    if (!photos.open) photos.showModal();
  }
  $('#showPhotos').onclick = () => photoView(state.focus==='head');
  $('#photoZ4').onclick = $('#photoB4').onclick = e => {
    photoB4 = e.currentTarget.id==='photoB4';
    photoView(images.classList.contains('detail'));
  };
  $('#fullPhoto').onclick = () => photoView(false);
  $('#headPhoto').onclick = () => photoView(true);
  $('#dismiss').onclick = () => photos.close();
  fade.oninput = () => {
    $('#photopair figure+figure').style.opacity = images.classList.contains('merged') ? fade.value/100 : 1;
  };
  $('#merger').onclick = () => {
    const merged = images.classList.toggle('merged');
    pressed($('#merger'),merged);
    $('#opacities').hidden = !merged;
    fade.oninput();
  };

  // Share a preset with a file URL, for example #overlay/head/lobe.
  function fromHash() {
    Object.assign(state, initial);
    for (const key of location.hash.slice(1).split('/')) {
      if (key === 'z4') {state.mode = 'solo'; state.sling = true;}
      if (key === 'sling') state.sling = true;
      if (key === 'overlay') state.mode = 'ghost';
      if (key === 'dimensions') state.measure = true;
      if (['head','stem','trigger','loop'].includes(key)) state.focus = key;
      if (key==='grip') state.focus='trigger';
      if (Object.hasOwn(angles, key)) state.view = key;
    }
    [state.yaw, state.pitch] = angles[state.view];
    update(); fit();
    const path = location.hash.slice(1).split('/');
    photoB4 = path.includes('b4');
    if (path.includes('photos')) photoView(path.includes('head'));
    else photos.close();
  }
  window.addEventListener('hashchange', fromHash);
  fromHash();
})().catch(error => {
  document.querySelector('#status').textContent = 'Could not display the models. ' + error.message;
  console.error(error);
});
