import {send} from "./bridge.js";
import {date,reason,shortTitles} from "./guide.js";
import {readable} from "./detail-actions.js";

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

// Phones show the short title. CSS decides which of the two is visible.
export function titled(row){
  const full = esc(reason(row)), short = shortTitles[row.primary_code];
  return short ? `<span class="full">${full}</span><span class="brief">${short}</span>` : full;
}

export function nav(id){
  document.querySelectorAll("nav button").forEach(btn=>{
    if(btn.id===id) btn.setAttribute("aria-current","page");
    else btn.removeAttribute("aria-current");
  });
}

// Up to 620px the <aside> is a side panel. Everything behind it is inert while it is open.
const wide = globalThis.matchMedia?.("(min-width:621px)");
// On phones an amount or a code never breaks onto a second line.
export const unbroken = text => wide.matches ? esc(text) : readable(text);
function toggleMenu(open){
  if (open === $("drawer").classList.contains("open")) return;
  $("drawer").classList.toggle("open",open);
  $("reader").classList.toggle("locked",open);
  $("menu").setAttribute("aria-expanded",String(open));
  // Some pages remove #companion.
  for (const el of document.querySelectorAll(".topbar,main,#companion")) el.inert = open;
  $(open ? "menuClose" : "menu").focus({preventScroll:true});
}
function bindMenu(){
  $("menu").onclick = ()=>toggleMenu(true);
  $("menuClose").onclick = $("shade").onclick = ()=>toggleMenu(false);
  document.onkeydown = e=>{ if (e.key==="Escape") toggleMenu(false); };
  wide.onchange = ()=>toggleMenu(false);
  // Runs after the item's own handler.
  $("drawer").querySelector("nav").onclick = e=>{ if (e.target.closest("button")) toggleMenu(false); };
}

export function setup({summary,role,queue,screen}){
  bindMenu();
  $("shop").textContent = $("shopTop").textContent = summary.merchant_id;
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
