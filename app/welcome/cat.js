// Lộc — mô hình thủ tục, mọi chi tiết đều ở trong không gian 3D.
import * as T from "./assets/three.js";

const pi = Math.PI;
const css = key => getComputedStyle(document.documentElement).getPropertyValue(key).trim();

function studio() {
  const map = document.createElement("canvas");
  map.width = 512;
  map.height = 256;
  const g = map.getContext("2d");
  const fill = g.createLinearGradient(0, 0, 0, 256);
  for (const [stop, color] of [[0,"#fcfbff"],[.4,"#88a1c1"],[.51,"#465276"],
                             [.6,"#697492"],[.91,"#cde7fc"],[1,"#b5f4ff"]]) {
    fill.addColorStop(stop, color);
  }
  g.fillStyle = fill;
  g.fillRect(0, 0, 512, 256);
  g.fillStyle = "white";
  for (const box of [[0,30,180,53],[194,60,82,63],[334,31,88,41],[457,78,26,76],[310,162,90,10]]) {
    g.fillRect(...box);
  }
  const env = new T.CanvasTexture(map);
  env.mapping = T.EquirectangularReflectionMapping;
  env.colorSpace = T.SRGBColorSpace;
  return env;
}

export function mountCat(canvas, motion) {
  const context = canvas.getContext("webgl2",{alpha:true,antialias:true});
  if (!context) return;
  const renderer = new T.WebGLRenderer({canvas, context, alpha: true, antialias: true});
  const scene = new T.Scene();
  scene.environment = studio();
  const camera = new T.PerspectiveCamera(23.25, 1, .1, 50);
  camera.position.set(.1, 1.14, 12.7);
  camera.lookAt(.09, -.009, 0);

  function at(parent, part, x, y, z) {
    part.position.set(x,y,z);
    parent.add(part);
    return part;
  }
  const group = (parent, x=0, y=0, z=0) => at(parent, new T.Group(), x,y,z);
  const material = (color, roughness=.27, metalness=.06, intensity=.69) =>
    new T.MeshStandardMaterial({color, roughness, metalness, envMapIntensity:intensity});
  const lit = color => new T.MeshBasicMaterial({color});
  const porcelain = material(css("--fur"),.28,.08,.5);
  const ice = material("#c9dee9");
  const gold = material(css("--gold"), .22, .67, 1.5);
  const honey = material("#c36813", .3, .45);
  const cream = material("#ffe288", .2, .51);
  const rose = material(css("--paw-pads"));
  const red = material(css("--collar"), .23, .2);
  const rim = material("#52627c", .24, .72);
  const visor = material(css("--visor"), .21, .31, .30);
  const eyes = lit(css("--eyes"));
  const blush = lit(css("--blush"));
  const white = lit("#f6fffe");

  const sphere = new T.SphereGeometry(1, 44, 30);
  // Exponent < 1 gives a soft, squared silhouette. Taper rounds the ears.
  function shape(power, taper=0) {
    const geo = new T.SphereGeometry(1, 64, 48);
    const a = geo.attributes.position;
    const f = v => Math.sign(v) * Math.pow(Math.abs(v) < 1e-6 ? 0 : Math.abs(v), power);
    for (let i=0; i<a.count; i++) {
      const y = f(a.getY(i));
      a.setXYZ(i, f(a.getX(i))*(1-y*taper), y, f(a.getZ(i))*(1-y*taper));
    }
    geo.computeVertexNormals();
    return geo;
  }
  const soft = shape(.79);
  const ear = shape(.71,.59);
  function solid(parent, mat, x,y,z, w,h,d, geo=sphere) {
    const part = at(parent, new T.Mesh(geo, mat), x,y,z);
    part.scale.set(w,h,d);
    return part;
  }
  function ring(parent, mat, x,y,z, r,tube) {
    return at(parent, new T.Mesh(new T.TorusGeometry(r,tube,16,64),mat), x,y,z);
  }
  function stroke(parent, mat, points, r) {
    const path = new T.CatmullRomCurve3(points.map(p=>new T.Vector3(...p)));
    parent.add(new T.Mesh(new T.TubeGeometry(path,24,r,10),mat));
    for (const p of [points[0],points.at(-1)]) solid(parent,mat,...p,r,r,r);
  }

  scene.add(new T.HemisphereLight(0xfffcf7,0xb1ccff,.79));
  at(scene,new T.DirectionalLight(0xfff6e1,1.57),-4,6,4);
  at(scene,new T.DirectionalLight(0xfffbf1,2.21),3,4,-4);
  at(scene,new T.DirectionalLight(0xffdac5,.34),2,-1,4);

  const cat = group(scene);
  const head = group(cat, 0,.59,0);
  solid(head,porcelain,0,0,0,1.47,1.09,1.06,soft);
  for(const s of [-1,1]){
    const shell = group(head,s*.984,.946,-.02);
    shell.rotation.z = -s*.37;
    solid(shell,porcelain,0,0,0,.442,.713,.362,ear);
    solid(shell,gold,0,.034,.159,.375,.605,.26,ear);
    solid(shell,rose,0,.028,.209,.299,.494,.24,ear);
    solid(head,gold,s*1.4,-.054,0,.155,.436,.42);
    solid(head,cream,s*1.505,-.054,0,.083,.31,.295);
  }
  // A raised screen bezel wraps around the cheeks.
  solid(head,ice,0,-.08,.58,1.312,.897,.574,soft);
  solid(head,rim,0,-.08,.608,1.278,.852,.571,soft);
  solid(head,visor,0,-.08,.644,1.252,.83,.562,soft);
  const gaze = group(head,0,0,0);
  const lids = [];
  for(const s of [-1,1]) {
    const eye = group(gaze,s*.512,-.028,1.179);
    eye.rotation.y=s*.187;
    solid(eye,eyes,0,0,0,.119,.223,.053,soft);
    solid(eye,white,-.025,.09,.042,.052,.071,.017);
    lids.push(eye);
    const cheek = group(head,s*.785,-.293,1.1);
    cheek.rotation.y = s*.37;
    cheek.rotation.x = .15;
    solid(cheek,blush,0,0,0,.146,.07,.031);
    for (const y of [-.055,.055]) {
      solid(cheek,white,s*.223,y,-.013,.061,.014,.026).rotation.z=s*y*2;
    }
    stroke(head,eyes,[[0,-.238,1.205],[s*.06,-.302,1.202],
                      [s*.139,-.304,1.202],[s*.204,-.234,1.198]],.024);
  }
  solid(head,blush,0,-.185,1.219,.082,.051,.027,ear).rotation.z=pi;
  // Gold forehead ornament and collar bell.
  for (const s of [-1,0,1]){
    const mark = solid(head,gold,s*.188,.947-Math.abs(s)*.012,.737,
                       .062,s===0?.162:.119,.065,soft);
    mark.rotation.set(-.78,0,-s*.225);
  }
  solid(cat,ice,0,-1.103,0,1.016,1.07,.858);
  solid(cat,red,0,-.525,.03,1.032,.247,.895);
  solid(cat,honey,0,-.674,.82,.264,.278,.246);
  solid(cat,gold,0,-.669,.884,.253,.263,.245);
  ring(cat,cream,0,-.634,.891,.243,.025).rotation.x=pi/2;
  solid(cat,honey,0,-.717,1.122,.044,.043,.016);
  solid(cat,honey,0,-.785,1.095,.014,.068,.015);
  for (const s of [-1,1]){
    solid(cat,porcelain,s*.707,-1.797,.405,.501,.377,.56,soft);
    for(const offset of [-.105,.105]){
      solid(cat,ice,s*.72+offset,-1.837,.959,.014,.075,.018);
    }
  }
  // Koban with a raised square centre and ridged border.
  const coin = group(cat,-.366,-1.382,.969);
  coin.rotation.set(-.19,-.09,-.309);
  solid(coin,gold,0,0,0,.522,.687,.113,soft);
  solid(coin,honey,0,0,.056,.464,.604,.082,soft);
  solid(coin,gold,0,0,.069,.437,.578,.083,soft);
  ring(coin,cream,0,0,.154,.262,.03);
  solid(coin,honey,0,0,.162,.142,.142,.016,shape(.25));
  solid(coin,cream,0,0,.18,.092,.092,.019,shape(.25));
  for (const s of [-1,1]) {
    for (let i=0;i<2;i++) {
      solid(coin,cream,0,s*(.376+i*.09),.139-i*.011,.237-.045*i,.022,.021,soft);
    }
  }
  solid(cat,porcelain,-.966,-1.039,.731,.401,.514,.352,soft).rotation.z=.53;
  for(const offset of [-.1,.1]){
    solid(cat,ice,-.87+offset,-1.257,1.058,.014,.073,.015).rotation.z=.46;
  }
  solid(cat,porcelain,.91,-1.169,.42,.406,.674,.43).rotation.z=-.47;
  const arm = group(cat,1.211,-1.182,.59);
  solid(arm,porcelain,0,.431,0,.33,.654,.344,soft);
  ring(arm,gold,0,.631,0,.328,.064).rotation.x=pi/2;
  const paw = group(arm,0,1,.025);
  solid(paw,porcelain,0,0,0,.418,.432,.343,soft);
  solid(paw,rose,0,-.072,.33,.196,.141,.057);
  for(const s of [-1,0,1]){
    const x=s*.213, y=.199-Math.abs(s)*.067;
    solid(paw,porcelain,x,y+.077,0,.173,.211,.264);
    solid(paw,rose,x,y,.306,.075,.091,.052).rotation.z=-s*.33;
  }

  let tx=0, ty=0, yaw=0, pitch=0;
  document.addEventListener("pointermove",event=>{
    const box = canvas.getBoundingClientRect();
    tx = Math.tanh((event.clientX-box.x-box.width*.5)/box.width*1.3);
    ty = Math.tanh((event.clientY-box.y-box.height*.38)/box.height*1.4);
  });
  document.addEventListener("pointerleave",()=>{tx=ty=0;});

  const speed = Number(css("--cat-speed"));
  function draw(t) {
    const time = motion.active ? t*speed/1000 : 0;
    yaw += ((motion.active?tx:0)-yaw)*.135;
    pitch += ((motion.active?ty:0)-pitch)*.135;
    if (!motion.active) yaw=pitch=0;
    cat.position.y=.035*Math.sin(time*2);
    head.rotation.set(.034+pitch*.22,yaw*.355,.028*Math.sin(time*1.6)-yaw*.049);
    gaze.position.set(yaw*.06,-pitch*.047,0);
    const blink = Math.max(.08,Math.min(1,Math.abs(time%4.8-3.8)*9));
    lids.forEach(eye=>eye.scale.y=blink);
    arm.rotation.z=-.375+.104*Math.sin(time*3);
    paw.rotation.x=.1-.22*Math.cos(time*3);
    renderer.render(scene,camera);
  }
  const resize = new ResizeObserver(()=>{
    const size = Math.min(1080,Math.round(canvas.clientWidth*Math.max(1.65,devicePixelRatio)));
    if (!size) return;
    renderer.setSize(size,size,false);
    draw(performance.now());
    canvas.parentElement.classList.remove("still");
  });
  resize.observe(canvas);
  let last=-100, frame;
  function tick(t) {
    if (t-last>=32) {
      draw(t);
      last=t;
    }
    if(motion.active) frame=requestAnimationFrame(tick);
  }
  motion.onchange=()=>{
    cancelAnimationFrame(frame);
    if(motion.active) frame=requestAnimationFrame(tick);
    else draw(0);
  };
  motion.onchange();
  canvas.addEventListener("webglcontextlost",()=>{canvas.hidden=true;});
  canvas.addEventListener("webglcontextrestored",()=>{canvas.hidden=false; draw(0);});
}
