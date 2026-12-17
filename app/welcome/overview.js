import "./mascot.js";
import {showReport} from "./report.js";
import {send} from "./bridge.js";
import {amount, value, tiles, guidance, reason, date} from "./guide.js";

const $ = id => document.getElementById(id);
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;")
  .replaceAll(">","&gt;").replaceAll('"',"&quot;");
const icon = name => `<i data-icon="${name}" aria-hidden="true"></i>`;
function icons(){
  document.querySelectorAll("[data-icon]").forEach(i=>{
    i.style.setProperty("--icon",`url("assets/${i.dataset.icon}.svg")`);
  });
}
function go(action,order){
  send("setComponentValue",{dataType:"json",value:{action,order}});
}

let closeReport;
export function init(data){
  const {summary:s,queue,kpis:k} = data;
  const exceptions = queue.filter(r=>r.is_exception);
  const initial = exceptions.length ? "today" : "money";
  let filter = "top";
  $("shop").textContent = s.merchant_id;
  $("role").textContent = data.role;
  $("date").textContent = "Ngày chốt " + date(s.as_of);
  $("count").textContent = exceptions.length;
  $("exit").onclick = ()=>go("home");
  $("approval").onclick = ()=>go("approval");
  const nonSales = [
    k.bank.owner_capital_vnd.value && value(k.bank.owner_capital_vnd)+" vốn góp",
    k.bank.interest_vnd.value && value(k.bank.interest_vnd)+" lãi tiền gửi",
  ].filter(Boolean);
  $("note").textContent = nonSales.length ?
    "Đã tách " + nonSales.join(" và ") + " khỏi doanh thu bán hàng." :
    k.bank.sales_credits_vnd.status==="missing_data" ? "Thiếu sao kê để phân loại dòng tiền." :
    "Vốn góp và lãi tiền gửi được tách khỏi doanh thu bán hàng.";

  function nav(id){
    document.querySelectorAll("nav button").forEach(btn=>{
      if(btn.id===id) btn.setAttribute("aria-current","page");
      else btn.removeAttribute("aria-current");
    });
  }
  function list(key,jump=false){
    filter = key;
    const tile = tiles.find(t=>t.id===key);
    const rows = tile ? queue.filter(tile.match) : key==="top" ? s.top_actions : exceptions;
    nav(key==="all"?"all":"home");
    $("title").textContent = tile ? tile.label + " · " + rows.length + " ca" :
      key==="top" ? "Việc ưu tiên hôm nay" : "Tất cả ngoại lệ";
    $("more").innerHTML = (key==="all" || tile ? "Về việc ưu tiên" : `Xem tất cả (${exceptions.length})`) + icon("arrow-right");
    $("more").onclick = ()=>list(key==="top"?"all":"top",true);
    $("more").hidden = key==="top" && exceptions.length<=3;
    for(const t of tiles) $(t.id).setAttribute("aria-pressed",key===t.id);
    $("rows").innerHTML = rows.map((r,i)=>{
      const transit = r.primary_code==="IN_TRANSIT";
      const when = r.days_overdue>0 ? `Quá hạn ${r.days_overdue} ngày` :
        transit && r.next_check_date ? "Kiểm tra lại " + date(r.next_check_date) :
        transit ? "Trong hạn" : r.needs_review ? "Cần xác minh" : "";
      const money = transit ? amount(r.in_transit_vnd) : r.exposure_vnd === 0 ? "Không lệch tiền" :
        (r.exposure_vnd>0?"+":"") + amount(r.exposure_vnd);
      return `<button class="row" data-index="${i}">
        <span class="badge ${esc(r.priority)}">${esc(r.priority)}</span>
        <span class="reason">${esc(reason(r))}<small>${esc(r.order_ids.join(" · "))}</small></span>
        <span class="when">${esc(when)}</span>
        <span class="sum">${money}<small>${transit?"Đang về":"Chênh lệch"}</small></span>
        ${icon("chevron-right")}</button>`;
    }).join("") || `<p>${tile?"Không có ca thuộc nhóm này.":"Chưa ghi nhận ngoại lệ tại ngày chốt."}</p>`;
    $("rows").querySelectorAll("button").forEach(btn=>{
      btn.onclick=()=>go("case",rows[btn.dataset.index].order_id);
    });
    icons();
    if(jump){
      $("work").focus({preventScroll:true});
      $("work").scrollIntoView({block:"start"});
    }
  }
  $("tiles").innerHTML = tiles.map(t=>{
    const count = s[t.id+"_count"];
    const books = t.id==="books_to_fix";
    return `<button class="tile" id="${t.id}">
      <span>${icon(t.icon)}${t.label}${icon("arrow-up-right")}</span>
      <strong>${books?count+" ca":amount(s[t.id+"_vnd"])}</strong>
      <small>${!count?"Không có ca nào":(books?"":count+" ca · ")+t.hint}</small></button>`;
  }).join("");
  for(const t of tiles) $(t.id).onclick=()=>list(filter===t.id?"top":t.id,true);

  function ask(id){
    const [title,description]=guidance(data,id);
    $("headline").textContent=title;
    $("advice").textContent=description;
    for(const question of ["today","risk","money"]){
      $(question).setAttribute("aria-pressed",question===id);
    }
    list(id==="risk" && s.at_risk_count ? "at_risk" : "top");
  }
  for(const id of ["today","risk","money"]) $(id).onclick=()=>ask(id);
  function open(screen){
    closeReport?.();
    closeReport = showReport(screen==="report", k);
    if (screen==="report") nav("report");
    else if (screen==="all") list("all",true);
    else ask(initial);
  }
  for(const id of ["all","home","report"]) $(id).onclick=()=>open(id);
  if (closeReport) open("report");
  else ask(initial);
}
