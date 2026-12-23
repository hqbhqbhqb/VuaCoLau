import {showReport} from "./report.js";
import {amount, value, tiles, guidance, date, bankCard} from "./guide.js";
import {$,esc,go,icon,icons,nav,setup,titled,unbroken} from "./workspace.js";

let closeReport;
export function init(data){
  const {summary:s,queue,kpis:k} = data;
  const exceptions = queue.filter(r=>r.is_exception);
  const ai = data.ownerSummary;
  const initial = ai ? "ai" : exceptions.length ? "today" : "money";
  const topics = ai ? ["ai","today","risk","money"] : ["today","risk","money"];
  $("ai").hidden = !ai;
  setup(data);
  const nonSales = [
    k.bank.owner_capital_vnd.value && value(k.bank.owner_capital_vnd)+" vốn góp",
    k.bank.interest_vnd.value && value(k.bank.interest_vnd)+" lãi tiền gửi",
  ].filter(Boolean);
  $("note").textContent = nonSales.length ?
    "Đã tách " + nonSales.join(" và ") + " khỏi doanh thu bán hàng." :
    k.bank.sales_credits_vnd.status==="missing_data" ? "Thiếu sao kê để phân loại dòng tiền." :
    "Vốn góp và lãi tiền gửi được tách khỏi doanh thu bán hàng.";

  function list(key){
    const tile = tiles.find(t=>t.id===key);
    const rows = tile ? queue.filter(tile.match) : s.top_actions;
    nav("home");
    $("title").textContent = tile ? tile.label + " · " + rows.length + " ca" : "Việc ưu tiên hôm nay";
    $("more").innerHTML = `Xem tất cả (${exceptions.length})` + icon("arrow-right");
    $("more").onclick = ()=>go("queue");
    $("more").hidden = !exceptions.length;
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
        <span class="reason">${titled(r)}<small>${esc(r.order_ids.join(" · "))}</small></span>
        <span class="when">${esc(when)}</span>
        <span class="sum">${money}<small>${transit?"Đang về":"Chênh lệch"}</small></span>
        ${icon("chevron-right")}</button>`;
    }).join("") || `<p>${tile?"Không có ca thuộc nhóm này.":"Chưa ghi nhận ngoại lệ tại ngày chốt."}</p>`;
    $("rows").querySelectorAll("button").forEach(btn=>{
      btn.onclick=()=>go("case",{order:rows[btn.dataset.index].order_id});
    });
    icons();
  }
  $("tiles").innerHTML = tiles.map(t=>{
    const count = s[t.id+"_count"];
    const books = t.id==="books_to_fix";
    return `<button class="tile" id="${t.id}">
      <span>${icon(t.icon)}${t.label}${icon("arrow-up-right")}</span>
      <strong>${books?count+" ca":amount(s[t.id+"_vnd"])}</strong>
      <small>${!count?"Không có ca nào":(books?"":count+" ca · ")+t.hint}</small></button>`;
  }).join("");
  for(const t of tiles) $(t.id).onclick=()=>go("queue",{group:t.group});

  function ask(id){
    // EXT-06: chữ của AI chỉ hiện khi đã qua kiểm số; các nút khác là mẫu soạn sẵn.
    const [title,description]= id==="ai" ? [ai.title_vi, ai.summary_vi+" "+ai.first_step_vi] :
      guidance(data,id);
    $("headline").innerHTML=unbroken(title);
    $("advice").innerHTML=unbroken(description);
    // The AI summary is long: phones show the first lines and a button for the rest.
    $("advice").classList.toggle("clamp",id==="ai");
    $("unfold").hidden = id!=="ai";
    $("author").textContent = id==="ai" ?
      "Claude viết từ số liệu của cửa hàng · đã kiểm số tiền, mã đơn và từ ngữ trước khi hiện" :
      "Lộc soạn theo mẫu từ số liệu hệ thống";
    for(const question of topics){
      $(question).setAttribute("aria-pressed",question===id);
    }
    list(id==="risk" && s.at_risk_count ? "at_risk" : "top");
  }
  for(const id of topics) $(id).onclick=()=>ask(id);
  $("unfold").onclick=()=>{
    $("advice").classList.remove("clamp");
    $("unfold").hidden = true;
  };
  function open(screen){
    closeReport?.();
    closeReport = showReport(screen==="report", k);
    if (screen==="report") {
      nav("report");
      // Mở thẳng Báo cáo từ trang khác sẽ bỏ qua list() của Tổng quan.
      icons();
    } else ask(initial);
  }
  const bank = bankCard(data.bankSignals);
  const card = document.createElement("section");
  card.id = "bank";
  card.className = "panel";
  card.setAttribute("aria-labelledby","bankTitle");
  card.innerHTML = `<div class="heading"><h2 id="bankTitle">Tín hiệu cho ngân hàng</h2>
    <button id="bankConsent">Quyền chia sẻ${icon("arrow-right")}</button></div>
    <p>${esc(bank.consent)} Bản demo không gửi dữ liệu đi đâu.</p>
    <div class="balances">${bank.lines.map(l=>`<div>${esc(l.label)}${l.review?'<span class="badge P2">Cần xem</span>':""}
      <strong title="${esc(l.formula)}">${esc(l.value)}</strong><small>${esc(l.note)}</small><small>${esc(l.source)}</small></div>`).join("")}</div>`;
  $("bank")?.remove();
  $("work").after(card);
  $("bankConsent").onclick = ()=>go("consent");
  $("all").onclick=()=>go("queue");
  for(const id of ["home","report"]) $(id).onclick=()=>open(id);
  if (closeReport || data.openReport) open("report");
  else ask(initial);
}
