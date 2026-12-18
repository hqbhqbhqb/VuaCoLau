import {$,esc,go,icon,icons,nav,setup} from "./workspace.js";
import {motion} from "./mascot.js";
import {date,value} from "./guide.js";
import {columns,actions,nameOf,sortedRows,explain} from "./channel-model.js";

const prompts = [
  ["table","chart-no-axes-combined","Xem bảng hiệu quả"],
  ["fees","wallet","Phí thế nào?"],
  ["ideas","sparkles","Xem gợi ý"],
  ["bank","landmark","Xem VPBank"],
];

function mount() {
  const host = document.createElement("div");
  host.id = "consult";
  host.innerHTML = `
    <section id="advisor" aria-label="Lộc tư vấn">
      <div id="speech" aria-live="polite" aria-atomic="true"></div>
      <div id="flight"><div class="ripples"></div></div>
      <button id="begin" aria-label="OK, bắt đầu xem báo cáo">OK</button>
      <div id="replies" role="group" aria-label="Hỏi Lộc" hidden>
        ${prompts.map(([id,image,label])=>`<button data-topic="${id}">${icon(image)}${label}</button>`).join("")}
      </div>
    </section>
    <div id="findings" hidden>
      <section id="performance" class="panel" tabindex="-1" aria-labelledby="performance-title">
        <h2 id="performance-title">Hiệu quả từng kênh</h2>
        <p>Chọn tiêu đề cột để sắp xếp, chọn tên kênh để xem cách tính.</p>
        <div id="matrix"></div>
      </section>
      <section id="suggestions" class="panel" tabindex="-1" aria-labelledby="ideas-title">
        <div class="suggest-head"><h2 id="ideas-title">Gợi ý thanh toán</h2><span id="example">Minh họa</span></div>
        <div id="cards"></div>
      </section>
    </div>`;
  $("hero").before(host);
  $("flight").append(document.querySelector(".model"));
  $("advisor").append($("motion"));
  for(const id of ["hero","tiles","note","work","finance","companion"]) $(id).remove();
  $("pageTitle").textContent="Kênh thanh toán";
  $("home").onclick=()=>go("overview");
  $("all").onclick=()=>go("queue");
  $("report").onclick=()=>go("report");
  nav("channels");
}

function details(metrics) {
  const format = n=>n.toLocaleString("vi-VN");
  return Object.entries(columns).map(([key,label])=>{
    const m=metrics[key];
    const base = m.denominator == null ? "" : m.numerator == null ?
      ` · ${format(m.denominator)} quan sát` : ` · ${format(m.numerator)} / ${format(m.denominator)}`;
    return `<div><b>${label}</b> — ${esc(m.formula)}${esc(base)}
      ${m.reason?`<small>${esc(m.reason)}</small>`:""}</div>`;
  }).join("");
}

function cell(key,m) {
  const share=key==="order_share" && m.value!=null;
  const speed=key==="settlement_speed_days" && m.value!=null;
  const text=speed?value(m).replace(" ngày làm việc"," ngày"):value(m);
  return `<td data-label="${columns[key]}" class="${m.value==null?"missing":""}">
    ${esc(text.replace(" đơn",""))}
    ${share?`<meter min="0" max="100" value="${Number(m.value)}" aria-hidden="true"></meter>`:""}
    </td>`;
}

function table(channels, ask) {
  const keys=Object.keys(columns);
  let sorted="order_count", desc=true;
  const box=$("matrix");
  if(!Object.keys(channels).length){
    box.textContent="Chưa có đơn nào để so sánh.";
    return;
  }
  function draw() {
    const entries=sortedRows(channels,sorted,desc);
    box.innerHTML=`<table aria-label="Hiệu quả theo kênh"><thead><tr><th scope="col">Kênh</th>
      ${keys.map(k=>`<th scope="col" aria-sort="${sorted!==k?"none":desc?"descending":"ascending"}">
        <button data-sort="${k}">${columns[k]} ${sorted===k?(desc?"↓":"↑"):""}</button></th>`).join("")}
      </tr></thead><tbody>
      ${entries.map(([code,m],i)=>`<tr>
        <th scope="row"><button data-expand="${i}" aria-expanded="false" aria-controls="calcs-${i}">
          ${esc(nameOf(code))} ${icon("chevron-down")}</button></th>
        ${keys.map(k=>cell(k,m[k])).join("")}</tr>
        <tr hidden id="calcs-${i}"><td colspan="6">${details(m)}</td></tr>`).join("")}
      </tbody></table>
      <small>Thời gian về tiền tính theo ngày làm việc. Tỷ lệ lỗi chỉ tính đơn có ngoại lệ.</small>`;
    box.querySelectorAll("[data-sort]").forEach(btn=>btn.onclick=()=>{
      const key=btn.dataset.sort;
      desc=sorted===key?!desc:true;
      sorted=key;
      draw();
      box.querySelector(`[data-sort="${key}"]`).focus({preventScroll:true});
      ask(key==="effective_fee_pct"?"fees":"table",false);
    });
    box.querySelectorAll("[data-expand]").forEach(btn=>btn.onclick=()=>{
      const detail=$("calcs-"+btn.dataset.expand);
      detail.hidden=!detail.hidden;
      btn.setAttribute("aria-expanded",!detail.hidden);
    });
    icons();
  }
  draw();
}

function bankOption(opt) {
  const src=opt.fee_source;
  const source=src==="ASSUMPTION" ? "[GIẢ ĐỊNH] Chưa có báo giá cho cửa hàng." :
    `<a href="${esc(src.url)}" target="_blank" rel="noopener noreferrer">[Nguồn biểu phí · ${esc(date(src.date))}] ${icon("arrow-up-right")}</a>`;
  return `<details class="bankOption">
    <summary>${icon("landmark")}<span>VPBank · ${esc(opt.service)}</span>${icon("chevron-down")}</summary>
    <div>${opt.option_rank?`<strong>Phương án VPBank xếp thứ ${opt.option_rank}</strong>`:""}
      <h4>Khác gì với hiện tại?</h4><p>${esc(opt.comparison)}</p>
      <h4>Khi nào VPBank phù hợp hơn?</h4><p>${esc(opt.condition)}</p>
      <small>${source}</small>
    </div></details>`;
}

function cards({state,items}) {
  $("example").hidden=state!=="sample" || !items.length;
  const note=state==="error"?"Chưa tải được đề xuất. Vui lòng thử lại sau.":
    !items.length?"Hiện chưa có đề xuất cho cửa hàng này.":
    state==="sample"?"Các ví dụ dưới đây chưa phải tư vấn riêng cho cửa hàng của bạn.":"";
  $("cards").innerHTML=(note?`<p>${note}</p>`:"")+items.map((r,i)=>`<article>
    <div class="card-title"><span>${actions[r.action]}</span><h3>${esc(r.channel)}</h3>
      <small>${state==="sample"?"Ví dụ "+(i+1):"Ưu tiên "+r.option_rank}</small></div>
    <p>${esc(r.reason_vi)}</p>${r.vpbank_option?bankOption(r.vpbank_option):""}
    </article>`).join("");
}

let started=false;
export function init(data) {
  if(!$("consult")) mount();
  setup(data);
  $("channels").onclick=()=>$("reader").scrollTo(0,0);
  const {channels,advice}=data;
  const options=()=>document.querySelectorAll(".bankOption");
  function ask(topic,move=true,selected) {
    $("speech").textContent=explain(topic,channels,advice,selected);
    for(const b of $("replies").children) b.setAttribute("aria-pressed",b.dataset.topic===topic);
    $("matrix").classList.toggle("fees",topic==="fees");
    if(!move) return;
    let target=$(topic==="fees"||topic==="table"?"performance":"suggestions");
    if(topic==="bank" && options().length){
      options()[0].open=true;
      target=options()[0];
    }
    if(matchMedia("(min-width: 821px)").matches){
      target.scrollIntoView({block:"nearest",behavior:motion.active?"smooth":"instant"});
    } else {
      // Keep Lộc's answer visible alongside the chosen section on phones.
      $("findings").classList.toggle("ideas-first",target.closest("section").id==="suggestions");
      $("advisor").scrollIntoView({block:"start"});
    }
  }
  table(channels,ask);
  cards(advice);
  for(const b of $("replies").children) b.onclick=()=>ask(b.dataset.topic);
  const banks=advice.items.filter(r=>r.vpbank_option);
  options().forEach((el,i)=>el.ontoggle=()=>{if(el.open) ask("bank",false,banks[i]);});
  icons();
  if(started) {ask("table",false); return;}
  $("speech").innerHTML=`<strong>Xin chào ${data.role==="Chủ shop"?"chủ shop":"bạn"}!</strong>
    Mình đã xem qua các kênh thanh toán của bạn rồi. Cùng xem kênh nào đang hoạt động tốt và chỗ nào còn có thể tiết kiệm nhé!`;
  $("begin").onclick=()=>{
    started=true;
    const cat=$("flight"), before=cat.getBoundingClientRect();
    $("begin").hidden=true;
    $("consult").classList.add("started");
    $("findings").hidden=$("replies").hidden=false;
    ask("table",false);
    $("replies").firstElementChild.focus({preventScroll:true});
    const after=cat.getBoundingClientRect();
    if(motion.active){
      const x=before.left-after.left,y=before.top-after.top,s=before.width/after.width;
      cat.animate([
        {transform:`translate(${x}px,${y}px) scale(${s})`},
        {transform:`translate(${x*.46}px,${y*.5-42}px) scale(${1+(s-1)*.5}) rotate(7deg)`,offset:.45},
        {transform:"translateY(6px) rotate(-2deg)",offset:.85},
        {transform:"none"}
      ],{duration:850,easing:"cubic-bezier(.23,.68,.33,1)"});
      for(const id of ["findings","speech","replies"]){
        $(id).animate([{opacity:0,transform:"translateY(14px)"},{opacity:1,transform:"none"}],
          {duration:370,delay:id==="findings"?450:575,fill:"backwards",easing:"ease-out"});
      }
    }
  };
}
