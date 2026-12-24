'use strict';
(async () => {
  const T = THREE, $ = s => document.querySelector(s), stage = $('#stage');
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const pressed = (el, on) => el.setAttribute('aria-pressed', String(on));
  function decode(value) {
    if (Uint8Array.fromBase64) return Uint8Array.fromBase64(value);
    const text = atob(value), bytes = new Uint8Array(text.length);
    for (let i = 0; i < text.length; i++) bytes[i] = text.charCodeAt(i);
    return bytes;
  }
  const stream = new Blob([decode($('#assets').textContent)]).stream();
  const data = await new Response(stream.pipeThrough(new DecompressionStream('gzip'))).json();
  $('#assets').remove();
  const shapes = new Map(), models = new Map();
  const textures = data.textures.map(url => new T.TextureLoader().load(url, map => {
    map.colorSpace = T.SRGBColorSpace;
    map.wrapS = map.wrapT = T.RepeatWrapping;
    map.needsUpdate = true;
    requestDraw();
  }));

  function geometry(id) {
    if (!shapes.has(id)) {
      const [n, uv, raw] = data.shapes[id];
      const bytes = decode(raw), geo = new T.BufferGeometry();
      const points = Float32Array.from(new Int16Array(bytes.buffer, 0, n * 3), x => x / 100);
      geo.setAttribute('position', new T.BufferAttribute(points, 3));
      let offset = 6 * n;
      if (uv) {
        const values = new Float32Array(bytes.slice(offset, offset + n * 8).buffer);
        geo.setAttribute('uv', new T.BufferAttribute(values, 2));
        offset += n * 8;
      }
      const Index = n < 65536 ? Uint16Array : Uint32Array;
      geo.setIndex(new T.BufferAttribute(new Index(bytes.slice(offset).buffer), 1));
      geo.computeVertexNormals();
      geo.computeBoundingBox();
      shapes.set(id, geo);
      data.shapes[id] = null;
    }
    return shapes.get(id);
  }

  function ribbon(color) {
    const [pos, idx, uv] = window.slingMesh.map(decode);
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.BufferAttribute(new Float32Array(pos.buffer), 3));
    geo.setAttribute('uv', new T.BufferAttribute(new Float32Array(uv.buffer), 2));
    geo.setIndex(new T.BufferAttribute(new Uint16Array(idx.buffer), 1));
    geo.computeVertexNormals();
    const cloth = document.createElement('canvas');
    cloth.width = 176; cloth.height = 150;
    const ctx = cloth.getContext('2d');
    ctx.fillStyle = color; ctx.fillRect(0, 0, 176, 150);
    ctx.fillStyle = '#fff'; ctx.fillRect(43, 0, 90, 150);
    ctx.strokeStyle = color; ctx.lineWidth = 24;
    for (let y = -75; y <= 210; y += 75) {
      ctx.beginPath(); ctx.moveTo(36, y); ctx.lineTo(88, y + 32); ctx.lineTo(140, y); ctx.stroke();
    }
    ctx.fillStyle = color; ctx.fillRect(83, 0, 10, 150);
    ctx.fillStyle = '#14151628';
    for (let y = 0; y < 150; y += 6) ctx.fillRect(0, y, 176, 2);
    const map = new T.CanvasTexture(cloth);
    map.wrapS = map.wrapT = T.RepeatWrapping;
    map.colorSpace = T.SRGBColorSpace;
    const mesh = new T.Mesh(geo, new T.MeshStandardMaterial({map, side:T.DoubleSide, roughness:0.93}));
    mesh.name = 'Sling · decorative ribbon';
    return mesh;
  }

  const clay = new T.MeshStandardMaterial({color:0xafb4b3, roughness:0.64, side:T.DoubleSide});
  function model(family, number) {
    const cord = family === 'friend' && number && state.edition === 'cord';
    const key = family + number + (cord ? '-cord' : '');
    if (models.has(key)) return models.get(key);
    const pair = data.pairs[family], root = new T.Group();
    const body = new T.Box3(), all = new T.Box3();
    const head = new T.Box3(), trigger = new T.Box3();
    const prints = cord ? pair.cordPrints : pair.prints;
    const parts = number ? prints[number] : pair.ref;
    for (const [name, id, matrix, [hex, metalness, roughness, tex]] of parts) {
      // glTF factors are linear. The two kit adapters give sRGB filament colors.
      const color = new T.Color(hex);
      if (!number) color.setHex(parseInt(hex.slice(1), 16), T.LinearSRGBColorSpace);
      else if (hex === '#171819') color.set('#292b2d');
      else if (hex.toLowerCase() === '#f7f7f2') color.set('#e2e2dd');
      const paint = name.startsWith('Paint ');
      const mat = new T.MeshStandardMaterial({
        color, metalness, roughness, map:textures[tex] || null, side:T.DoubleSide,
        polygonOffset:paint, polygonOffsetFactor:-1, polygonOffsetUnits:-1
      });
      const obj = new T.Mesh(geometry(id), mat);
      obj.name = name;
      obj.applyMatrix4(new T.Matrix4().fromArray(matrix).transpose());
      root.add(obj);
    }
    if (family === 'totem' && number) {
      root.add(ribbon(parts.find(p => p[0] === 'Front link left')[3][0]));
    }
    root.children.forEach(obj => {
      obj.castShadow = !obj.name.startsWith('Paint ');
      obj.receiveShadow = true;
      obj.userData = {finish:obj.material, sling:obj.name.startsWith('Sling')};
      const bounds = new T.Box3().setFromObject(obj, true);
      all.union(bounds);
      if (family === 'friend') {
        if (/lobe|axle|fork \/|end plate/i.test(obj.name)) head.union(bounds);
        if (obj.name.startsWith('Trigger')) trigger.union(bounds);
      }
      if (!obj.userData.sling) body.union(bounds);
    });
    const result = {root, body, all, head, trigger, height:body.max.y - body.min.y};
    models.set(key, result);
    return result;
  }

  // A synthetic studio reflection gives the milled surfaces readable highlights
  // without an external HDR file or a network request.
  function studio() {
    const env = document.createElement('canvas');
    env.width = 512; env.height = 256;
    const c = env.getContext('2d'), grad = c.createLinearGradient(0, 0, 0, 256);
    for (const [p, color] of [[0,'#f8fafc'],[0.4,'#9ba2ac'],[0.55,'#38414a'],[1,'#c7c6c1']])
      grad.addColorStop(p, color);
    c.fillStyle = grad; c.fillRect(0, 0, 512, 256);
    for (const x of [24, 165, 290, 420]) {
      c.fillStyle = '#ffffff'; c.fillRect(x, 52, 41, 81);
      c.fillStyle = '#171c20'; c.fillRect(x + 44, 72, 17, 93);
    }
    const map = new T.CanvasTexture(env);
    map.mapping = T.EquirectangularReflectionMapping;
    map.colorSpace = T.SRGBColorSpace;
    return map;
  }

  function pane(id) {
    const host = $(id), scene = new T.Scene(), pivot = new T.Group();
    const renderer = new T.WebGLRenderer({antialias:true, alpha:true, powerPreference:'high-performance'});
    host.prepend(renderer.domElement);
    const camera = new T.OrthographicCamera(-1, 1, 1, -1, 1, 2400);
    camera.position.z = 1000;
    scene.environment = studio();
    scene.add(pivot, new T.HemisphereLight(0xfffefa, 0xd1d8de, 0.75));
    function lamp(x, y, z, strength, color) {
      const light = new T.DirectionalLight(color, strength);
      light.position.set(x, y, z); scene.add(light);
      return light;
    }
    const key = lamp(-330, 475, 540, 2, 0xfffcf6);
    lamp(440, 110, 200, 0.8, 0xe6f2ff);
    lamp(140, 300, -400, 1.5, 0xffffff);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    key.castShadow = true;
    key.shadow.mapSize.set(1536, 1536);
    key.shadow.normalBias = 0.21;
    key.shadow.bias = -0.00012;
    Object.assign(key.shadow.camera, {top:165, bottom:-165, left:-165, right:165, near:400, far:1200});
    key.shadow.camera.updateProjectionMatrix();
    return {host, scene, pivot, renderer, camera};
  }

  const views = {angle:[-0.77, 0.195], front:[0, 0], side:[-Math.PI/2, 0],
                 back:[Math.PI, 0], top:[0, Math.PI/2]};
  const panels = [pane('#left'), pane('#right')];
  const getFamily = () => location.hash.slice(1).split('-')[0];
  const state = {family:getFamily() === 'totem' ? 'totem' : 'friend', size:2, mode:'split',
    scale:'match', focus:'whole', view:'angle', gray:false, slings:false, align:false,
    edition:location.hash.endsWith('-cord') ? 'cord' : 'wire', target:0, zoom:1, panX:0, panY:0, yaw:views.angle[0], pitch:views.angle[1]};
  const selectedSize = Number(location.hash.split('-')[1]);
  if ([1,2,3].includes(selectedSize)) state.size = selectedSize;
  let pending = false;
  function requestDraw() {
    if (!pending) requestAnimationFrame(() => { pending = false; draw(); });
    pending = true;
  }
  function frame() {
    state.zoom = 1; state.panX = state.panY = 0;
  }
  function setView(name) {
    state.view = name;
    const totemPhoto = state.mode === 'photo' && state.family === 'totem' && name === 'angle';
    [state.yaw, state.pitch] = totemPhoto ? [-0.88, 0.34] : views[name];
    frame();
  }
  function chooseFamily() {
    const pair = data.pairs[state.family];
    $('#size').replaceChildren(...pair.colors.map((color,i) => new Option('#' + (i+1) + ' ' + color, i+1)));
    $('#size').value = state.size;
    $('#edition').value = state.edition;
    $('#photoTarget').replaceChildren(new Option('Reference model', 0),
      ...pair.colors.map((c,i) => new Option(pair.kit + ' #' + (i+1) + ' ' + c, i+1)));
    $('#photoTarget').value = state.target;
    $('#photo img').src = pair.photo;
    $('#photo img').alt = pair.credit + ' product photograph of ' + pair.name;
  }
  function update() {
    const photo = state.mode === 'photo', overlay = state.mode === 'overlay';
    const pair = data.pairs[state.family], number = photo ? state.target : state.size;
    stage.dataset.mode = state.mode;
    $('#size').hidden = photo;
    $('#photoTarget').hidden = !photo;
    $('#left canvas').hidden = photo;
    $('#photo').hidden = !photo;
    const v2 = state.family === 'friend';
    $('#scaling').hidden = $('.sep').hidden = photo;
    $('#align').hidden = photo || v2;
    $('#edition').hidden = !v2 || !number;
    $('#roleA').textContent = photo ? 'Photo · ' + pair.credit : 'Reference model';
    $('#titleA').textContent = pair.name;
    const edition = state.edition === 'wire' ? 'Silver wire' : 'Cord kit';
    $('#roleB').textContent = number ? (v2 ? 'Print design · ' + edition : 'Print design') : 'Reference model';
    $('#titleB').textContent = number ? pair.kit + ' #' + number : pair.name;
    $('#blend').hidden = !overlay;
    $('#right').style.opacity = overlay ? $('#mix').value / 100 : 1;
    $('#fraction').textContent = $('#mix').value + '%';
    for (const group of ['family','scale','view','focus','mode']) {
      document.querySelectorAll('button[data-' + group + ']').forEach(el => pressed(el, el.dataset[group] === state[group]));
    }
    for (const name of ['slings','gray','align']) pressed($('#' + name), state[name]);
    $('#slings').disabled = photo && state.family === 'friend' && !!number;
    $('#slings').hidden = $('#slings').disabled;
    requestDraw();
  }

  function scaleBar(el, scale, width) {
    const mm = [100,50,20,10,5,2,1].find(n => n * scale <= Math.min(94, width * 0.37)) || 1;
    el.innerHTML = '<i class="ruler"></i>' + mm + ' mm';
    el.style.setProperty('--bar', (mm * scale) + 'px');
  }

  function draw() {
    const photo = state.mode === 'photo', overlay = state.mode === 'overlay';
    const ref = model(state.family, 0);
    const print = model(state.family, photo ? state.target : state.size);
    const models = [ref, print];
    const ratios = [1, state.scale === 'match' && !photo ? ref.height / print.height : 1];
    const w = $('#right').clientWidth, h = stage.clientHeight;
    if (!w || !h) return;
    const width = w - (w < 300 ? 18 : 45);
    const headerHeight = Math.max($('.caption.right').offsetHeight, $('.caption').offsetHeight);
    const top = Math.max(55, headerHeight - 5);
    const bottom = overlay ? 66 : 20;
    const height = Math.max(120, h - top - bottom);
    let maxY = -Infinity, minY = Infinity, diameter = 0;
    for (const [i, item] of models.entries()) {
      if (photo && i === 0) continue;
      const b = state.slings ? item.all : item.body;
      maxY = Math.max(maxY, b.max.y * ratios[i]);
      minY = Math.min(minY, b.min.y * ratios[i]);
      diameter = Math.max(diameter, Math.max(b.max.x, -b.min.x, b.max.z, -b.min.z) * 2 * ratios[i]);
    }
    if (state.focus === 'head') {
      maxY = Math.max(maxY, 32);
      minY = -Math.max(40, diameter * 0.54);
    }
    if (state.focus === 'grip') maxY = minY * 0.24;
    // Hold the head centers together. A common pivot preserves this in overlay
    // even if one assembly has a much shorter stem or extra webbing.
    const center = (maxY + minY) / 2;
    const upright = maxY - minY;
    const extent = state.view === 'top' ? diameter * 1.14 : upright + 8;
    const unit = state.zoom * Math.min(width / (diameter * 1.15), height / extent);
    const offset = (top - bottom) / 2;
    for (let i = 0; i < 2; i++) {
      const {pivot, scene, renderer, camera} = panels[i];
      if (photo && i === 0) {
        pivot.clear();
        const img = $('#photo img'), totem = state.family === 'totem';
        // The Totem image is diagonal in the catalog. Keep both upright
        // silhouettes comparable on narrow screens without calibrating the photo.
        const fit = Math.min(h - top - 22, w * (totem ? 1.87 : 2.72));
        const photoHeight = state.target === 0 && state.slings
          ? Math.min(fit, upright * unit / state.zoom) : fit;
        const px = photoHeight * (totem ? 0.91 : 1.08);
        const scale = state.focus === 'whole' ? 1 : state.focus === 'head' ? 2.4 : 1.65;
        const target = state.focus === 'head' ? (totem ? 0.39 : 0.37) : state.focus === 'grip' ? (totem ? -0.21 : -0.045) : 0;
        const y = offset + state.panY + px * scale * state.zoom * target;
        img.style.width = img.style.height = px + 'px';
        img.style.transform = 'translate(' + state.panX + 'px,' + y + 'px) scale(' +
          scale * state.zoom + ') rotate(' + (totem ? 39 : 0) + 'deg)';
        $('#refScale').textContent = 'Photo · unscaled';
        continue;
      }
      const item = models[i], root = item.root;
      if (root.parent !== pivot) {pivot.clear(); pivot.add(root);}
      root.position.y = -center;
      root.scale.setScalar(ratios[i]);
      root.children.forEach(obj => {
        obj.visible = (!obj.userData.sling || state.slings) && !(state.gray && obj.name.startsWith('Paint '));
        obj.material = state.gray ? clay : obj.userData.finish;
      });
      const quarter = state.family === 'totem' && state.align && !photo && i === 0 ? -Math.PI / 2 : 0;
      pivot.rotation.set(state.pitch, state.yaw + quarter, 0, 'XYZ');
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 2);
      if (renderer.domElement.width !== Math.floor(w * pixelRatio) || renderer.domElement.height !== Math.floor(h * pixelRatio)) {
        renderer.setPixelRatio(pixelRatio);
        renderer.setSize(w, h, false);
      }
      camera.left = (-w/2 - state.panX) / unit;
      camera.right = (w/2 - state.panX) / unit;
      camera.top = (h/2 + state.panY + offset) / unit;
      camera.bottom = (-h/2 + state.panY + offset) / unit;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
      scaleBar(i ? $('#printScale') : $('#refScale'), unit * ratios[i], w);
    }
    $('#zoom').textContent = Math.round(state.zoom * 100) + '%';
    $('#status').hidden = true;
  }

  function remember() {
    const suffix = state.family === 'friend' && state.edition === 'cord' ? '-cord' : '';
    history.replaceState(null, '', '#' + state.family + '-' + state.size + suffix);
  }
  for (const kind of ['family','mode','view','scale','focus']) {
    document.querySelectorAll('button[data-' + kind + ']').forEach(btn => btn.onclick = () => {
      const next = btn.dataset[kind];
      if (kind === 'mode' && state.mode === next) return;
      if (kind === 'view') setView(next);
      else {
        const leavingPhoto = kind === 'mode' && state.mode === 'photo' && next !== 'photo';
        state[kind] = next;
        if (leavingPhoto) {
          state.slings = state.previousSlings;
          if (state.view === 'angle') setView('angle');
        }
        frame();
        if (kind === 'family') {
          chooseFamily(); remember();
          if (state.view === 'angle') setView('angle');
        }
        if (kind === 'mode' && next === 'photo') {
          state.previousSlings = state.slings;
          state.slings = true; state.focus = 'whole'; setView('angle');
        }
      }
      update();
    });
  }
  $('#edition').onchange = event => {state.edition = event.target.value; remember(); update();};
  $('#size').onchange = event => {state.size = Number(event.target.value); remember(); frame(); update();};
  $('#photoTarget').onchange = event => {state.target = Number(event.target.value); frame(); update();};
  for (const key of ['gray','slings','align']) $('#' + key).onclick = () => {
    state[key] = !state[key]; update();
  };
  $('#mix').oninput = () => {
    $('#right').style.opacity = $('#mix').value / 100;
    $('#fraction').textContent = $('#mix').value + '%';
  };
  $('#sources').onclick = () => {
    const number = state.mode === 'photo' ? state.target : state.size;
    $('#measures').hidden = state.family !== 'friend' || !number;
    if (!$('#measures').hidden) {
      // Use unscaled geometry so the numbers are independent of the camera.
      const ref = model('friend', 0), kit = model('friend', number);
      $('#measures caption').textContent = 'MildCountry V2 · ' + $('#edition').selectedOptions[0].text;
      $('#kitHeading').textContent = 'V2 #' + number;
      const rows = [
        ['Lobe span', m => m.head.max.x - m.head.min.x],
        ['Head width', m => m.head.max.z - m.head.min.z],
        ['Trigger width', m => m.trigger.max.z - m.trigger.min.z],
        ['Body height', m => m.height]
      ];
      $('#measures tbody').replaceChildren(...rows.map(([name, measure]) => {
        const row = document.createElement('tr'), label = document.createElement('th');
        label.textContent = name;
        label.scope = 'row';
        row.append(label);
        const a = measure(ref), b = measure(kit), diff = b - a;
        for (const value of [a.toFixed(1), b.toFixed(1), (diff > 0 ? '+' : '') + diff.toFixed(1)]) {
          row.insertCell().textContent = value;
        }
        return row;
      }));
    }
    $('#notes').showModal();
  };
  $('#close').onclick = () => $('#notes').close();
  function reset() {
    state.focus = 'whole';
    setView('angle');
    update();
  }
  function zoom(factor) {
    state.zoom = clamp(state.zoom * factor, 0.5, 9);
    requestDraw();
  }
  $('#zoom').onclick = () => {frame(); requestDraw();};
  $('#reset').onclick = reset;
  $('#plus').onclick = () => zoom(1.2);
  $('#minus').onclick = () => zoom(1/1.2);
  function orbit(dx, dy) {
    state.yaw += dx; state.pitch = clamp(state.pitch + dy, -Math.PI/2, Math.PI/2);
    state.view = 'custom';
    update();
  }
  stage.onwheel = e => {
    if (e.target.closest('select,input')) return;
    e.preventDefault(); zoom(Math.exp(clamp(-e.deltaY * 0.0015, -0.28, 0.28)));
  };
  const pointers = new Map();
  stage.onpointerdown = e => {
    if (e.target.closest('select,label,input,button,option')) return;
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, {x:e.clientX, y:e.clientY, pan:e.shiftKey || e.button !== 0});
  };
  stage.onpointermove = e => {
    const p = pointers.get(e.pointerId);
    if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    if (pointers.size === 2) {
      const q = Array.from(pointers.values()).find(other => other !== p);
      const before = Math.hypot(p.x - q.x, p.y - q.y);
      const after = Math.hypot(e.clientX - q.x, e.clientY - q.y);
      if (before > 1 && after > 1) zoom(after / before);
      state.panX += dx / 2; state.panY += dy / 2;
    } else if (p.pan || e.shiftKey) {
      state.panX += dx; state.panY += dy; requestDraw();
    } else orbit(dx * 0.009, dy * 0.009);
    p.x = e.clientX; p.y = e.clientY;
  };
  stage.onpointerup = stage.onpointercancel = stage.onlostpointercapture = e => pointers.delete(e.pointerId);
  stage.oncontextmenu = e => {if (!e.target.closest('select,input')) e.preventDefault();};
  stage.ondblclick = e => {if (!e.target.closest('select,label,input')) reset();};
  document.addEventListener('keydown', e => {
    if ($('#notes').open || e.target.closest('select,input') || e.altKey || e.ctrlKey || e.metaKey) return;
    const moves = {ArrowLeft:[-0.12,0], ArrowRight:[0.12,0], ArrowUp:[0,-0.12], ArrowDown:[0,0.12]};
    if (e.key in moves) orbit(...moves[e.key]);
    else if (e.key === '+' || e.key === '=') zoom(1.2);
    else if (e.key === '-') zoom(1/1.2);
    else if (e.key.toLowerCase() === 'r') reset();
    else return;
    e.preventDefault();
  });
  chooseFamily();
  update();
  new ResizeObserver(requestDraw).observe(stage);
})().catch(error => {
  console.error(error);
  document.querySelector('#status').textContent = 'Cannot open the 3D view. Use a current browser with WebGL and hardware acceleration enabled.';
});
