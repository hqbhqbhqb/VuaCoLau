const $ = selector => document.querySelector(selector);
const motion = {active: !matchMedia("(prefers-reduced-motion: reduce)").matches};
function syncMotion(){
  const label = motion.active ? "Tạm dừng chuyển động" : "Bật chuyển động";
  $("#motion").title = label;
  $("#motion").setAttribute("aria-label",label);
  document.body.classList.toggle("paused", !motion.active);
  motion.onchange?.();
}
$("#motion").onclick = () => {motion.active = !motion.active; syncMotion();};
syncMotion();

// Static bands of refracted light. Render at half resolution once, not per frame.
function water(canvas){
  const ctx=canvas.getContext("2d");
  const w=canvas.width=900, h=canvas.height=255;
  const light=ctx.createImageData(w,h);
  for(let y=0; y<h; y++){
    const z=1+y/h, b=26*Math.log(z)*2.1;
    for(let x=0; x<w; x++){
      const a=(x-w/2)/23/z;
      const u=a+.56*Math.sin(1.4*b)+Math.sin(.66*b-a);
      const v=b+.73*Math.sin(a+b*.54)+.38*Math.sin(a*2.3-b*.41);
      const wave=Math.sin(u*2+v)+Math.cos(v*2-u)+.62*Math.cos(u+v*4);
      const i=(y*w+x)*4;
      light.data[i]=light.data[i+1]=light.data[i+2]=255;
      light.data[i+3]=56/(1+8*wave*wave);
    }
  }
  ctx.putImageData(light,0,0);
}
water($("#water"));

// Load the 3D scene separately so selection also works without WebGL.
import("./cat.js").then(({mountCat}) => mountCat($("#cat"), motion))
  .catch(()=>{$("#cat").hidden=true; $(".model").classList.add("still");});
$("#cat").addEventListener("webglcontextlost",()=>$(".model").classList.add("still"));
$("#cat").addEventListener("webglcontextrestored",()=>$(".model").classList.remove("still"));

const form = $("#merchant"), shop = $("#shop"), choices = $("#choices");
const team = $("#team"), start = $("#start"), roles = $("#roles");
const speech = $(".speech"), steps = [...document.querySelectorAll("li")];
let currentRole, shops, labels, matches, index, busy = false;

function send(type, data = {}){
  parent.postMessage({isStreamlitMessage:true, type:"streamlit:"+type, ...data}, "*");
}

function step(next) {
  const second = next !== null;
  busy = false;
  if(second) currentRole=next;
  document.body.classList.toggle("second",second);
  form.hidden=!second;
  roles.hidden=second;
  steps[+second].setAttribute("aria-current","step");
  steps[+!second].removeAttribute("aria-current");
  speech.querySelector("strong").textContent=second?"Còn một bước nữa!":"Chào bạn, mình là Lộc!";
  speech.querySelector("h1").textContent=second?"Bạn muốn xem cửa hàng nào?":"Bạn muốn làm việc với vai trò nào?";
  if (!second) {
    roles.querySelector("."+currentRole).focus({preventScroll:true});
    return;
  }
  form.reset();
  form.className=currentRole;
  $("h2 span").textContent=labels[currentRole];
  $("#teams").hidden=currentRole!=="approver";
  team.required=!$("#teams").hidden;
  $("#hint").textContent=currentRole==="bank_rm"
    ?"Bạn chỉ xem được số liệu tổng hợp khi cửa hàng đồng ý chia sẻ."
    :"Hệ thống chỉ đề xuất. Mọi hành động đều cần người duyệt.";
  update();
  $("#back").focus({preventScroll:true});
}
$("#back").onclick=()=>step(null);

function update() {
  start.disabled=busy || !shops.includes(shop.value.trim().toUpperCase()) || (team.required&&!team.value);
}
function closeList(){
  choices.hidden=true;
  shop.setAttribute("aria-expanded","false");
  shop.removeAttribute("aria-activedescendant");
}
function choose(id) {
  shop.value=id;
  shop.focus();
  closeList();
  update();
}
function highlight(i) {
  index=i;
  for(const [j,item] of [...choices.children].entries()) item.setAttribute("aria-selected",i===j);
  if(i<0) return shop.removeAttribute("aria-activedescendant");
  const item=choices.children[i];
  shop.setAttribute("aria-activedescendant",item.id);
  item.scrollIntoView({block:"nearest"});
}
function openList(all=false) {
  const needle=all?"":shop.value.trim().toUpperCase().replaceAll("-","");
  matches=shops.filter(id=>id.replaceAll("-","").includes(needle));
  choices.replaceChildren();
  for(const [i,id] of matches.entries()){
    const option=document.createElement("li");
    option.id="shop-"+i;
    option.setAttribute("role","option");
    option.textContent=id;
    option.onclick=()=>choose(id);
    choices.append(option);
  }
  if (!matches.length){
    const message=document.createElement("li");
    message.setAttribute("role","status");
    message.textContent="Không có cửa hàng phù hợp";
    choices.append(message);
  }
  choices.hidden=false;
  shop.setAttribute("aria-expanded","true");
  highlight(matches.indexOf(shop.value.toUpperCase().trim()));
  const rect=shop.getBoundingClientRect();
  choices.classList.toggle("above",innerHeight-rect.bottom<210 && rect.top>215);
}
shop.oninput=()=>{openList(); update();};
shop.onclick=()=>openList(true);
shop.onfocus=()=>openList(true);
shop.onblur=closeList;
choices.onmousedown=e=>e.preventDefault();
$("#toggle").onmousedown=e=>e.preventDefault();
$("#toggle").onclick=()=>{
  if (choices.hidden){shop.focus(); openList(true);} else closeList();
};
shop.onkeydown=e=>{
  if (e.key==="Escape") {closeList();return;}
  if(e.key==="ArrowDown"||e.key==="ArrowUp"){
    e.preventDefault();
    if(choices.hidden) openList(true);
    if(!matches.length)return;
    const i=e.key==="ArrowDown"?index+1:(index<1?matches.length-1:index-1);
    highlight(i%matches.length);
  }else if (e.key==="Enter"&&!choices.hidden){
    e.preventDefault();
    if(index>=0||matches.length===1)choose(matches[Math.max(0,index)]);
  }
};
team.onchange=update;
form.onsubmit=e=>{
  e.preventDefault();
  if(start.disabled)return;
  busy=true;
  update();
  $("#start span").textContent="Đang mở phiên…";
  send("setComponentValue",{dataType:"json",value:{
    role:currentRole,merchant_id:shop.value.trim().toUpperCase(),team:team.required?team.value:null,
  }});
};

function init(args) {
  shops=args.merchants;
  labels=args.roles;
  $("#version").textContent=args.version;
  $("#cutoff").textContent=args.cutoff;
  if(roles.childElementCount)return;
  for(const [key,name] of Object.entries(args.teams)) team.add(new Option(name,key));
  for(const [role,label] of Object.entries(labels)) {
    const button=document.createElement("button");
    button.className="drop "+role;
    // Fixed hit area even while the glass surface floats.
    const surface=document.createElement("span");
    surface.className="glass";
    const icon=document.createElement("i");
    icon.className="icon";
    surface.append(icon,label);
    button.append(surface);
    button.onclick=()=>{
      if(busy)return;
      busy=true;
      button.classList.add("picked");
      setTimeout(()=>{button.classList.remove("picked");step(role);},motion.active?230:0);
    };
    roles.append(button);
  }
}
window.addEventListener("message",e=>{
  if(e.source===parent && e.data?.type==="streamlit:render") init(e.data.args);
});
send("componentReady",{apiVersion:1});
send("setFrameHeight",{height:720});
