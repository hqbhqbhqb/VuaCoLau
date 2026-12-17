import {reportNotes, value} from "./guide.js";

const $ = id => document.getElementById(id);
const esc = x => String(x).replaceAll("&","&amp;").replaceAll("<","&lt;")
  .replaceAll(">","&gt;").replaceAll('"',"&quot;");
const sections = {
  cash:"Dòng tiền trên sao kê",
  age:"Tuổi nợ",
  channels:"Đối soát theo kênh",
  fees:"Phí và khấu trừ",
};
const labels = {
  order_count:"Số đơn", match_rate:"Tỷ lệ khớp", settled_sales_vnd:"Doanh số quyết toán",
  fees_vnd:"Phí và hoa hồng", effective_fee_pct:"Phí hiệu dụng", deductions_vnd:"Khấu trừ theo đơn",
  deduction_pct:"Tỷ lệ khấu trừ", settlement_speed_days:"Thời gian về tiền",
  unresolved_cases:"Ca chưa xử lý", open_exposure_positive_vnd:"Chênh lệch dương",
  open_exposure_negative_vnd:"Chênh lệch âm", penalty_count:"Số dòng phạt", penalties_vnd:"Phạt trong khấu trừ",
  adjustment_count:"Điều chỉnh không gắn đơn", period_adjustments_vnd:"Giá trị điều chỉnh theo kỳ",
  sales_credits_vnd:"Báo có khớp quyết toán",owner_capital_vnd:"Vốn góp",interest_vnd:"Lãi tiền gửi",
  account_fees_vnd:"Phí tài khoản",unapplied_credit_vnd:"Báo có chưa gắn đơn",aml_flags:"Cảnh báo AML",
};
function metric(m){
  if (!m) return "<small>Thiếu dữ liệu</small>";
  const info = [m.formula, m.numerator != null ? "Tử số "+m.numerator : "",
    m.denominator != null ? "Mẫu số "+m.denominator : "",m.reason].filter(Boolean).join(" · ");
  return `<details><summary title="${esc(info)}">${esc(value(m))}</summary><small>${esc(info)}</small></details>`;
}
function balances(source,keys){
  return `<div class="balances">${keys.map(key=>
    `<div>${labels[key]}${metric(source[key])}</div>`).join("")}</div>`;
}
function ageChart(ages){
  const items = [["trong_han","Trong hạn"],["1-7","1–7 ngày"],["8-30","8–30 ngày"],
    [">30","Trên 30 ngày"],["-","Chưa có hạn"]];
  const max = Math.max(1,...Object.values(ages).map(m=>m.value ?? 0));
  return `<div class="ages">${items.map(([key,label])=>
    `<div><span>${label}</span><meter aria-hidden="true" min="0" max="${max}" value="${Number(ages[key]?.value ?? 0)}"></meter>${metric(ages[key])}</div>`
  ).join("")}</div>`;
}
function table(groups,fields,title){
  const rows = fields.map(key=>
    `<tr><th scope="row">${labels[key]}</th>${groups.map(([,g])=>`<td>${metric(g[key])}</td>`).join("")}</tr>`).join("");
  return `<small class="slide-hint">Cuộn ngang để xem thêm kênh bán hàng.</small>
    <div class="scroll" tabindex="0"><table aria-label="${title}"><thead><tr><th>Chỉ số</th>${groups.map(([name])=>
    `<th scope="col">${esc(name)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

function render({overall,bank,by_channel}){
  const groups = [["Toàn cửa hàng",overall],...Object.entries(by_channel)];
  const bodies = {
    cash: `<p>Vốn góp và lãi tiền gửi được tách khỏi doanh thu bán hàng.</p>
      ${balances(bank,["sales_credits_vnd","owner_capital_vnd","interest_vnd","account_fees_vnd","unapplied_credit_vnd","aml_flags"])}
      <small>Chọn số có gạch chân để xem cách tính hoặc lý do thiếu dữ liệu.</small>`,
    age: `<p>Các ca chưa khớp, tính từ ngày hết ân hạn. Tiền đang về vẫn còn trong hạn.</p>
      ${ageChart(overall.ageing)}`,
    channels: `<p>Tỷ lệ khớp chỉ tính trên các đơn đã đến hạn nhận tiền.</p>
      ${table(groups,["order_count","match_rate","settled_sales_vnd","settlement_speed_days",
        "unresolved_cases","open_exposure_positive_vnd","open_exposure_negative_vnd"],sections.channels)}`,
    fees: `<p>Phí, hoa hồng và tiền phạt theo đơn đã nằm trong tổng khấu trừ.</p>
      ${table(groups,["fees_vnd","effective_fee_pct","deductions_vnd","deduction_pct","penalty_count","penalties_vnd"],sections.fees)}
      ${balances(overall,["adjustment_count","period_adjustments_vnd"])}
      <small>Điều chỉnh theo kỳ được giữ riêng, không phân bổ cho từng kênh.</small>`,
  };
  $("finance").innerHTML = Object.entries(sections).map(([key,title],i)=>
    `<section class="panel" data-section="${key}" tabindex="-1"><h2><span>0${i+1}</span>${title}</h2>${bodies[key]}</section>`
  ).join("");
  $("contents").innerHTML = Object.values(sections).map((title,i)=>
    `<button><span>0${i+1}</span>${title}</button>`).join("");
}

// Reuse the same canvas, WebGL context, pause control and fallback image.
export function showReport(active, kpis){
  const reader = $("reader"), hero = $("hero"), dock = $("dock");
  const model = document.querySelector(".model");
  if (active) {
    dock.append(model, $("motion"));
    render(kpis);
  } else {
    hero.prepend(model);
    hero.append($("motion"));
  }
  for (const id of ["hero","tiles","note","work"]) $(id).hidden = active;
  $("finance").hidden = $("companion").hidden = !active;
  document.body.classList.toggle("reporting",active);
  $("pageTitle").textContent = active ? "Báo cáo" : "Tổng quan";
  if (navigator.userActivation?.isActive) $("pageTitle").focus({preventScroll:true});
  window.scrollTo(0,0);
  reader.scrollTop = 0;
  if (!active) return;

  const notes = reportNotes(kpis);
  const panels = [...$("finance").children];
  const buttons = [...$("contents").children];
  let current, frame;
  function highlight(panel) {
    if (panel === current) return;
    current = panel;
    const key = panel.dataset.section;
    $("topic").textContent = "Lộc · " + sections[key];
    $("comment").textContent = notes[key];
    buttons.forEach((button,i)=>{
      if (panels[i] === panel) button.setAttribute("aria-current","location");
      else button.removeAttribute("aria-current");
    });
  }
  function update(){
    frame = null;
    const line = reader.getBoundingClientRect().top + reader.clientHeight * .32;
    const bottom = reader.scrollTop > 0 && reader.scrollTop + reader.clientHeight >= reader.scrollHeight - 2;
    const panel = bottom ? panels.at(-1) : panels.filter(p=>p.getBoundingClientRect().top <= line).at(-1);
    highlight(panel || panels[0]);
  }
  function schedule(){
    frame ??= requestAnimationFrame(update);
  }
  buttons.forEach((button,i)=>{
    button.onclick=()=>{
      panels[i].scrollIntoView({block:"start"});
      panels[i].focus({preventScroll:true});
      highlight(panels[i]);
    };
  });
  function fold(collapsed){
    $("companion").classList.toggle("folded",collapsed);
    $("fold").setAttribute("aria-expanded",String(!collapsed));
    $("fold").title = collapsed ? "Hiện lời của Lộc" : "Thu gọn lời của Lộc";
    $("fold").setAttribute("aria-label",$("fold").title);
  }
  $("fold").onclick=()=>fold(!$("companion").classList.contains("folded"));
  fold(false);
  reader.addEventListener("scroll",schedule,{passive:true});
  const resize = new ResizeObserver(()=>{
    for (const scroller of $("finance").querySelectorAll(".scroll")){
      scroller.parentElement.classList.toggle("overflowing",scroller.scrollWidth>scroller.clientWidth);
    }
    schedule();
  });
  for(const el of [reader,...panels]) resize.observe(el);
  update();
  return ()=>{
    reader.removeEventListener("scroll",schedule);
    resize.disconnect();
    cancelAnimationFrame(frame);
  };
}
