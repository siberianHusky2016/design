// Orthographic fallback. Draw opaque parts first, then translucent parts back to front.
// The nearest surface of each transparent mesh contributes once per pixel.
function renderCPU(canvas, draws, w, h, heightMM=100) {
  if (!(w>0 && h>0 && heightMM>0)) return
  const n=w*h, S=h/heightMM, hx=.5*w, hy=.5*h
  let mem=canvas._b4CPU
  if (!mem || mem.w!==w || mem.h!==h) {
    const ctx=canvas.getContext("2d",{alpha:true}), image=ctx.createImageData(w,h)
    mem=canvas._b4CPU={ctx,image,w,h,z:new Float32Array(n),pixels:new Uint32Array(image.data.buffer)}
  }
  const {ctx,image,z,pixels}=mem
  z.fill(-Infinity)
  pixels.fill(0)
  for (const part of draws) {
    const {v,f,color}=part, a=part.alpha??1
    if (a<.002 || !f.length) continue
    const ghost=a<.999
    if (ghost && !mem.zz) {
      mem.zz=new Float32Array(n).fill(-Infinity)
      mem.layer=new Uint32Array(n)
      mem.visited=new Uint32Array(n)
    }
    const zz=ghost?mem.zz:z, layer=ghost?mem.layer:pixels, visited=mem.visited
    let count=0
    const R=color[0]*255,G=color[1]*255,B=color[2]*255
    for(let j=0;j<f.length;j+=3) {
      const i=3*f[j], m=3*f[j+1], k=3*f[j+2]
      const x=(1+v[i])*hx-.5, y=(1-v[i+1])*hy-.5
      const X=(1+v[m])*hx-.5, Y=(1-v[m+1])*hy-.5
      const U=(1+v[k])*hx-.5, V=(1-v[k+1])*hy-.5
      const left=Math.max(0,Math.ceil(Math.min(x,X,U))),right=Math.min(w-1,Math.floor(Math.max(x,X,U)))
      if(right<left)continue
      const top=Math.max(0,Math.ceil(Math.min(y,Y,V))),bottom=Math.min(h-1,Math.floor(Math.max(y,Y,V)))
      if(bottom<top)continue
      const ax=X-x, ay=Y-y, bx=U-x, by=V-y, det=ax*by-ay*bx
      if(Math.abs(det)<1e-7)continue
      const dx=by/det, dy=-bx/det, ex=-ay/det, ey=ax/det
      const d=v[i+2], da=v[m+2]-d, db=v[k+2]-d
      const sx=(da*dx+db*ex)*S, sy=(da*dy+db*ey)*S
      const nz=1/Math.sqrt(1+sx*sx+sy*sy), nx=-sx*nz, ny=-sy*nz
      const key=Math.max(0,-.44*nx-.62*ny+.65*nz)
      const rim=Math.max(0,.78*nx-.46*ny-.42*nz)
      let shine=Math.max(0,-.248*nx-.34*ny+.906*nz)
      shine*=shine;shine*=shine;shine*=shine;shine*=shine
      // Shade the intact bore wall behind the section plane. The material
      // at Z=0 stays light blue so the reader can see the hole and shoulder.
      const inside=part.railCut && Math.min(part.railCut[i+2],part.railCut[m+2],part.railCut[k+2])<-.0001
      const light=(.62+.43*key-.085*ny+.1*rim)*(inside ? .30 : 1)
      const glint=2+18*shine+34*rim+3*nz
      const rgb=(255<<24) | Math.min(255,R*light+glint) |
         (Math.min(255,G*light+glint*1.04)<<8) | (Math.min(255,B*light+glint*1.12)<<16)
      const baseD=dx*(left-x),baseE=ex*(left-x)
      for(let py=top;py<=bottom;py++) {
        let u=baseD+dy*(py-y), t=baseE+ey*(py-y), at=py*w+left
        for(let px=left;px<=right;px++,at++,u+=dx,t+=ex) {
          if(u< -1e-7 || t< -1e-7 || u+t>1.0000001) continue
          const depth=d+da*u+db*t
          if (depth<=z[at]) continue
          if(ghost) {
            if(depth<=zz[at]) continue
            if(zz[at]===-Infinity)visited[count++]=at
          }
          zz[at]=depth
          layer[at]=rgb
        }
      }
    }
    if(ghost)for(let t=0;t<count;t++) {
      const at=visited[t], over=layer[at], under=pixels[at], remain=(under>>>24)*(1-a)/255
      const oa=a+remain, mix=a/oa, rev=1-mix
      pixels[at]=(Math.round(oa*255)<<24) |
        Math.round((over&255)*mix+(under&255)*rev) |
        (Math.round(((over>>>8)&255)*mix+((under>>>8)&255)*rev)<<8) |
        (Math.round(((over>>>16)&255)*mix+((under>>>16)&255)*rev)<<16)
      zz[at]=-Infinity
    }
  }
  const step=Math.max(1,Math.round(.51*S))
  const reach=[-1,1,w,-w,step,-step,step*w,-step*w]
  for(let at=0;at<n;at++){
    if(!Number.isFinite(z[at]))continue
    let k=0
    for(let a=0;a<8;a++){
      let dz=z[at+reach[a]]-z[at]
      if(dz>.24)k+=Math.min(1,(dz-.24)*1.6)
    }
    const shade=(partCut && z[at]<-.55 ? .84 : 1)*(1-.074*k),rgb=pixels[at]
    pixels[at]=(255<<24)|Math.round((rgb&255)*shade)|(Math.round((rgb>>>8&255)*shade)<<8)|(Math.round((rgb>>>16&255)*shade)<<16)
  }
  ctx.putImageData(image,0,0)
}
