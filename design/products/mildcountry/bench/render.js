// Run inside the generated family viewer. All sizes share one camera per view.
() => {
  if (!renderer) throw new Error("The family viewer needs WebGL.");
  const [model] = columns;
  const {label, accent} = model.kit;
  function shot(full, pulled) {
    const slider = document.querySelector("#squeeze");
    slider.value = pulled ? slider.max : slider.min;
    motion();
    scene.updateMatrixWorld(true);

    // Fixed image sizes and physical widths in mm keep the axle centers aligned.
    const [w, h, width, focusY, direction] = full
      ? [1170, 2070, 134, -76, [-1, .235, -.78]]
      : [1392, 1250, 114, -5, [-.12, .03, -1]];
    const lens = new T.OrthographicCamera(-1, 1, 1, -1, .01, 2500);
    lens.position.set(...direction).normalize().multiplyScalar(700);
    lens.lookAt(0, 0, 0);
    lens.updateMatrixWorld();
    const mid = new V(0, focusY, 0).applyMatrix4(lens.matrixWorldInverse);
    const height = width * h / w;
    lens.left = mid.x - width / 2;
    lens.right = mid.x + width / 2;
    lens.top = mid.y + height / 2;
    lens.bottom = mid.y - height / 2;
    lens.updateProjectionMatrix();

    const studio = new T.Scene();
    studio.add(new T.HemisphereLight(0xfffcf7, 0xb9cce4, full ? .91 : .74));
    const lights = [
      [-4, 6, 5, 2.1, 0xfff9f2], [6, .8, 3, .58, 0xebf6ff],
      [1, 2, -4, 2.02, 0xe5f3ff], [-3, -3, -2, .55, 0xc6d3df]
    ];
    for (const [index, [x, y, z, power, tint]] of lights.entries()) {
      const light = new T.DirectionalLight(tint, power);
      light.target.position.set(0, -62, 0);
      light.position.set(x, y, z).normalize().multiplyScalar(390)
        .applyQuaternion(lens.quaternion).add(light.target.position);
      studio.add(light, light.target);
      if (index) continue;
      light.castShadow = true;
      light.shadow.mapSize.set(2048, 2048);
      Object.assign(light.shadow.camera, {left:-122, right:122, top:122, bottom:-122, near:25, far:900});
      light.shadow.camera.updateProjectionMatrix();
      Object.assign(light.shadow, {radius:3, bias:-.0002, normalBias:.12});
    }

    for (const item of model.items) {
      const mesh = item.object.clone(true);
      mesh.matrix.copy(item.object.matrixWorld);
      mesh.matrixAutoUpdate = false;
      mesh.material = mesh.material.clone();
      // Lift black and shade white for the light background. Keep each lobe's CAD color.
      if (item.plate && item.color !== accent) {
        const white = mesh.material.color.r > .5;
        mesh.material.color.set(white ? "#e4e8e7" : full ? "#2a3037" : "#262c32");
      }
      mesh.material.specular.set(item.plate ? "#373f44" : "#7f8c98");
      mesh.material.shininess = item.plate ? 34 : 48;
      mesh.castShadow = mesh.receiveShadow = true;
      studio.add(mesh);
    }
    renderer.setPixelRatio(1);
    renderer.setSize(w, h, false);
    renderer.setClearColor(0, 0);
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = T.PCFSoftShadowMap;
    renderer.render(studio, lens);
    const image = renderer.domElement.toDataURL();
    for (const object of studio.children) {
      if (object.isMesh) object.material.dispose();
      object.shadow?.dispose();
    }
    return image;
  }

  const lineup = shot(true, false);
  const open = shot(false, false);
  const pulled = shot(false, true);
  const travel = model.travel.split(" / ")[0];
  return {label, accent, travel, lineup, open, pulled};
}
