import "./mascot.js";
import {send} from "./bridge.js";
import {date} from "./guide.js";

export const $ = id => document.getElementById(id);
export const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;")
  .replaceAll(">","&gt;").replaceAll('"',"&quot;");
export const icon = name => `<i data-icon="${name}" aria-hidden="true"></i>`;
export function icons(){
  document.querySelectorAll("[data-icon]").forEach(i=>{
    i.style.setProperty("--icon",`url("assets/${i.dataset.icon}.svg")`);
  });
}
export function go(action,props={}){
  send("setComponentValue",{dataType:"json",value:{action,...props}});
}

export function nav(id){
  document.querySelectorAll("nav button").forEach(btn=>{
    if(btn.id===id) btn.setAttribute("aria-current","page");
    else btn.removeAttribute("aria-current");
  });
}

export function setup({summary,role,queue,screen}){
  $("shop").textContent = summary.merchant_id;
  $("role").textContent = role;
  $("date").textContent = "Ngày chốt " + date(summary.as_of);
  $("count").textContent = "exception_count" in summary
    ? summary.exception_count ?? "–" : queue.filter(r=>r.is_exception).length;
  $("exit").onclick = ()=>go("home");
  $("approval").onclick = ()=>go("approval");
  $("channels").onclick = ()=>go("channels");
  for(const id of ["audit","consent"]){
    $(id).onclick = ()=>id===screen ? $("reader").scrollTo(0,0) : go(id);
  }
}
