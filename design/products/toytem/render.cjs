// Render the README figures from a built, offline family viewer.
// node render.cjs path/to/family.html path/to/output
// Requires playwright-core and a Chromium executable set in CHROMIUM.
const {chromium} = require('playwright-core');
const {readFileSync,mkdirSync} = require('node:fs');
const {resolve,join} = require('node:path');
const {pathToFileURL} = require('node:url');
const {gunzipSync} = require('node:zlib');
const assert = require('node:assert/strict');

if (!process.argv[2] || !process.argv[3]) throw new Error('Supply the family HTML file and the image directory.');
const source = resolve(process.argv[2]), output = resolve(process.argv[3]);
const html = readFileSync(source,'utf8');
const packed = html.match(/<script id="assets"[^>]*>([^<]+)<\/script>/)[1];
const data = JSON.parse(gunzipSync(Buffer.from(packed,'base64')));
const {kits}=data;
assert.equal(kits.length,3,'Build the full family before rendering.');
assert.deepEqual(data.shared,[1,2,3,4,5,6,7,14,15,16]);
assert.deepEqual(data.sized,[8,9,10,11]);
for (const kit of kits) {
  assert.equal(kit.installed,14);
  assert.deepEqual(new Set(kit.parts.map(p=>p.number).filter(Boolean)),new Set([...data.shared,...data.sized]));
  assert.equal(kit.logoPart,3,'The solid rear body must carry the logo.');
  const carrier=kit.parts.filter(p=>p.number===3), cap=kit.parts.filter(p=>p.number===16);
  assert.equal(carrier.length,2);
  assert.equal(cap.length,1);
  assert.equal(cap[0].name,'Plain screw cover');
  assert.equal(cap[0].color,kit.parts.find(p=>p.number===2).color);
  assert.notEqual(cap[0].color,kit.color);
  assert.notEqual(carrier[0].color,carrier[1].color);
}
const version = html.match(/<title>Toytem (V[\d.]+)/)[1];
const width=1080;
const density=Number(process.env.DPR||2);
mkdirSync(output,{recursive:true});

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM,
    args:['--disable-dev-shm-usage','--enable-unsafe-swiftshader','--use-gl=angle','--use-angle=swiftshader']});
  try {
    const page=await browser.newPage({viewport:{width,height:640},deviceScaleFactor:density});
    const sheet=await browser.newPage({viewport:{width,height:900},deviceScaleFactor:density});
    const errors=[];
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(pathToFileURL(source).href);
    await page.waitForFunction(()=>document.querySelector('#loading')?.hidden,null,{timeout:45000});
    await page.addStyleTag({content:`
      html,body,#stage,#field{background:none!important}
      main{height:100vh!important;min-height:0!important}
      main>:not(#stage),#hint,#ruler,#readout{display:none!important}
      #field{inset:0!important}.strip{border:0!important}
      .guide span{font-size:20px;top:-19px}
    `});
    async function capture(mode,w,h,{pull=0,show='all',clip,angle}={}) {
      await page.setViewportSize({width:w,height:h});
      await page.evaluate(({mode,pull,show,angle})=>{
        document.querySelector('[data-mode="'+mode+'"]').click();
        if (mode==='parts') document.querySelector('[data-show="'+show+'"]').click();
        if (angle) document.querySelector('[data-angle="'+angle+'"]').click();
        const slider=document.querySelector('#pull');
        slider.value=pull;
        slider.dispatchEvent(new Event('input'));
        return new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
      },{mode,pull,show,angle});
      assert.deepEqual(errors,[]);
      const bounds=await page.locator('#stage').boundingBox();
      assert.equal(bounds.height,h);
      const png=await page.screenshot({omitBackground:true,clip});
      return 'data:image/png;base64,'+png.toString('base64');
    }
    const mark=kits.map(kit=>'<i style="background:'+kit.color+'"></i>').join('');
    const name=kit=>`<div class="name"><i style="background:${kit.color}"></i>${kit.name} <b>${kit.size}</b></div>`;
    async function save(file,title,body,footer,style='') {
      await sheet.setContent(`<!doctype html><meta charset="utf-8"><style>
        *{box-sizing:border-box}body{margin:0;font:18px/1.35 Arial,sans-serif;color:#172931;background:white;font-variant-numeric:tabular-nums}
        main{width:${width}px;overflow:hidden;--line:#ced9de;--slate:#495d66}
        header,footer,.name,.brand,.mark{display:flex;align-items:center}
        header,footer{justify-content:space-between;padding:0 29px}
        header{height:74px;border-bottom:1px solid var(--line)}
        .brand{font-size:34px;font-weight:700;letter-spacing:-1.3px;gap:14px}
        .mark{gap:3px;transform:skew(-21deg);margin:0 5px}.mark i{width:8px;height:26px;border-radius:2px}
        .version{color:var(--slate);font-weight:400;font-size:21px;letter-spacing:0;margin-left:-5px}
        .topic{border-left:1px solid #a7b7bd;padding-left:19px;margin-left:5px;font-size:23px;letter-spacing:-.4px;font-weight:500}
        .safe{font-size:16px;font-weight:bold;letter-spacing:.55px;color:#435762}
        footer{padding-block:16px;border-top:1px solid var(--line);color:var(--slate);font-size:18px}
        .name{font-size:26px;font-weight:600;letter-spacing:-.45px;gap:9px;justify-content:center}
        .name b{font-weight:500;color:#41555f}.name i{width:16px;height:16px;border-radius:50%}
        .cols{display:grid;grid-template-columns:repeat(3,1fr)}
        .cols>div+div{border-left:1px solid var(--line)}
        .plate{background:radial-gradient(ellipse at 50% 60%,#f9fbfa 0%,#f2f5f6 58%,#e8edf1 100%);position:relative}
        .plate:before{content:'';position:absolute;inset:0;pointer-events:none;background:radial-gradient(#b3c5cd66 .7px,transparent .9px) center/20px 20px}
        img{display:block;position:relative}
        ${style}</style><main><header><div class="brand"><span class="mark">${mark}</span>Toytem<span class="version">${version}</span><span class="topic">${title}</span></div>
        <span class="safe">TABLETOP TOYS ONLY &nbsp;·&nbsp; NEVER CLIMB ON THEM</span></header>${body}<footer>${footer}</footer></main>`);
      await sheet.evaluate(()=>Promise.all([...document.images].map(img=>img.decode())));
      const height=await sheet.locator('main').evaluate(el=>Math.ceil(el.getBoundingClientRect().height));
      await sheet.setViewportSize({width,height});
      await sheet.screenshot({path:join(output,file+'.png')});
      console.log(file,width*density,height*density);
    }

    // Use the assembled CAD, actual size colors and dimensions from this build.
    const family=await capture('lineup',width,637,{angle:'rear'});
    const labels=kits.map(kit=>`<div>${name(kit)}<div class="range">${kit.span.map(n=>n.toFixed(2)).join('–')} mm</div></div>`).join('');
    await save('lineup','Size comparison',`
      <section class="plate"><div class="cols">${labels}</div><img src="${family}" width="1080"></section>`,
      '<span><b>Same scale</b> &nbsp;·&nbsp; CAD span from full pull to open</span><span>Blue is a custom accent for the 1.25.</span>',
      `.cols{position:absolute;inset:0;text-align:center}.cols>div{padding-top:19px}
      .name{font-size:30px}.range{font-size:21px;margin-top:2px;color:#445763}
      .plate{padding-top:82px}`);

    // Isolate Red's common assembly once. Keep a common scale across the
    // three head crops. The common assembly has its own magnification.
    const shared=await capture('parts',1080,520,{show:'shared',clip:{x:360,y:0,width:360,height:520}});
    const lobes=await capture('parts',900,280,{show:'sized',clip:{x:0,y:55,width:900,height:170}});
    const rows=kits.map((kit,i)=>`<div class="row">${name(kit)}<div class="crop"><img src="${lobes}" width="900" style="left:${-i*300}px"></div></div>`).join('');
    await save('sharing','Shared geometry',`
      <div class="split"><section><h2><em></em>10 shared parts</h2><div class="base">
        <img src="${shared}" width="360">
        <div class="note" style="top:48px"><b>4 head parts</b>Sleeve, nut cap and<br>two springs</div>
        <div class="note" style="top:164px"><b>1 frame</b>Matching stripes<br>on both faces.</div>
        <div class="note" style="top:265px"><b>5 trigger parts</b>Body, keeper, two pins<br>and a black plug</div>
      </div></section>
      <section><h2><em></em>4 matching lobes per size</h2>${rows}</section></div>`,
      '<span><b>Print sets</b> &nbsp;·&nbsp; 9 shared pieces, including springs 06 and 07</span><b>+</b><span>1 striped frame and 4 lobes</span>',
      `.split{display:grid;grid-template-columns:530px 550px}
       section:first-child{background:#eff6f5}section+section{background:#faf7ef;border-left:1px solid var(--line)}
       h2{height:70px;margin:0;padding-left:32px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:11px;font-size:27px;letter-spacing:-.7px}
       em{width:18px;height:18px;background:#227e77;border-radius:4px}section+section em{background:#e38a1f}
       .row{display:flex;height:174px;align-items:center;justify-content:space-between;padding:0 28px 0 34px}
       .row+.row{border-top:1px solid #e4e0d3}.crop{width:300px;overflow:hidden}
       .base{position:relative;overflow:hidden}.base img{margin-left:-37px}
       .note{position:absolute;left:295px;font-size:19px;color:#40565a;line-height:1.34}
       .note b{display:block;color:#172931;font-size:22px;line-height:1.45}
       .note:before{content:'';position:absolute;right:calc(100% + 10px);top:15px;width:71px;border-top:1.5px solid #468680}
       .note:nth-of-type(2):before{width:107px}
      `);

    const pull=data.stroke;
    const open=await capture('heads',936,330);
    const closed=await capture('heads',936,330,{pull});
    const dims=await page.locator('.guide span').allTextContents();
    assert.deepEqual(dims,kits.map(kit=>kit.span[0].toFixed(2)+' mm'));
    await save('heads','Lobe travel',`
      <div class="cols">${kits.map(kit=>'<div>'+name(kit)+'</div>').join('')}</div>
      <div class="heads plate"><b>Open<small>0 mm pull</small></b><img width="936" src="${open}"></div>
      <div class="heads plate"><b>Closed<small>${pull} mm pull</small></b><img width="936" src="${closed}"></div>`,
      '<span>All six views use the same scale.</span><span>Dimensions show unloaded CAD spans.</span>',
      `.cols{margin-left:144px}.cols>div{padding-block:14px}
      .heads{display:flex;align-items:center;border-top:1px solid var(--line)}
      .heads b{width:144px;line-height:1.4;text-align:center;font-size:24px;letter-spacing:-.5px}
      .heads small{display:block;font-weight:400;color:var(--slate);font-size:18px}
      .heads:after{content:'';position:absolute;left:144px;top:0;bottom:0;border-left:1px solid var(--line);box-shadow:312px 0 var(--line),624px 0 var(--line)}`);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
