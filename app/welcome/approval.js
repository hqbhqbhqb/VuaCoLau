import {$,esc,go,icon,icons,nav,setup} from "./workspace.js";
import {date,reason} from "./guide.js";
import {advice,counts,due,filters,selectCases,steps,tabs} from "./approval-model.js";

// Keep a short, complete title on phones rather than truncating the cause.
const shortTitles = {
  COD_NOT_REMITTED:"Đã thu COD, chưa chuyển về",
  CANCEL_NOT_REFUNDED:"Đơn hủy chưa hoàn tiền",
  FALSE_PAYMENT_SUCCESS:"POS báo nhận, tiền chưa về",
  PAYOUT_NETTING:"Giao đúng hạn vẫn bị phạt",
  REFUND_NOT_SYNCED:"Hoàn tiền chưa đảo sổ",
  TRANSFER_UNMATCHED:"Báo có chưa gắn đơn",
  STALE_FEE_SCHEDULE:"Đang dùng biểu phí cũ",
  COMMISSION_NOT_ACCRUED:"Chưa ghi hoa hồng sàn",
};

function proposal(a) {
  const label = a.eligible ? "Xem và duyệt" : "Xem đề xuất";
  const bars = Array.from({length:a.required},(_,i) =>
    `<span class="${i<a.done ? "done" : ""}"></span>`).join("");
  return `<div class="proposal">
    <div class="task">
      <strong class="${esc(a.type)}">${a.type==="refund" ? "Hoàn tiền<span> cho khách</span>" : esc(a.label)}</strong>
      <small>${esc(a.recipient).replace(/ \(acquirer\)$/, "<span> (acquirer)</span>")}</small>
    </div>
    <div class="money"><b>${esc(a.amount)}</b><small>${a.books ? "Đổi sổ" : "Không đổi sổ"}</small></div>
    <div class="progress">
      <div><span class="steps" aria-hidden="true">${bars}</span>${a.done}/${a.required} đã duyệt</div>
      <small>${esc(a.team)}</small>
    </div>
    <button class="inspect ${a.eligible ? "primary" : ""}" data-proposal="${esc(a.action_id)}">
      ${label}${icon("arrow-right")}
    </button>
  </div>`;
}

function follow(row,asOf) {
  const closed = row.state === "da_dong";
  return `<div class="follow">
    <div>${closed ? "Đã đối soát xong" : "Đủ người duyệt"}
      <small>${esc(row.team)}</small>
    </div>
    ${closed ? "<small>Không còn chênh lệch</small>" : `
      <div class="money">${esc(row.exposure)}<small>Chênh lệch còn chờ</small></div>
      <div class="recheck ${due(row,asOf) ? "due" : ""}">${date(row.recheck)}<small>Ngày kiểm lại</small></div>`}
    <button class="inspect">Xem ca${icon("arrow-right")}</button>
  </div>`;
}

function group(row,open,asOf) {
  const pending = row.state === "pending";
  const title = esc(reason(row));
  const short = shortTitles[row.primary_code];
  const mine = row.actions.some(a => a.eligible);
  const second = row.actions.some(a => a.done);
  const state = pending ? (mine ? "Đến lượt bạn" : second ? "Chờ người thứ hai" : "Chờ bước đầu")
    : row.state === "da_dong" ? "Đã đóng" : due(row,asOf) ? "Đến hạn kiểm lại" : "Đang theo dõi";
  return `<details data-order="${esc(row.order_id)}" ${open ? "open" : ""}>
    <summary>
      <span class="badge ${esc(row.priority)}">${esc(row.priority)}</span>
      <strong>${short ? `<span class="full">${title}</span><span class="brief">${short}</span>` : title}</strong>
      <span class="order"><code>${esc(row.order_id)}</code>${pending ? ` · ${row.actions.length} đề xuất` : ""}</span>
      <span class="stage ${mine ? "ready" : due(row,asOf) ? "due" : ""}">${state}</span>
      ${icon("chevron-down")}
      ${row.deadline ? `<span class="limit ${row.urgent ? "due" : ""}">${icon("clock-3")}${esc(row.deadline)}</span>` : ""}
    </summary>
    ${pending ? row.actions.map(proposal).join("") : follow(row,asOf)}
  </details>`;
}

// Streamlit resends the same data on resize (including the phone keyboard).
// Leave the controls, expanded cases and scroll position intact in that case.
let previous;
export function init(data) {
  const snapshot = JSON.stringify(data);
  if (snapshot === previous) return;
  const {queue,team,summary,filters:saved} = data;
  const f = filters(saved);
  const totals = counts(queue);
  const asOf = summary.as_of;
  setup(data);
  nav("approval");
  $("approval").onclick = () => $("reader").scrollTo(0,0);
  if (team) {
    document.querySelectorAll("nav button:not(#approval)").forEach(b => b.hidden = true);
  } else {
    $("home").onclick = () => go("overview");
    $("all").onclick = () => go("queue");
    $("report").onclick = () => go("report");
  }
  $("pageTitle").textContent = "Phê duyệt";
  $("tiles").hidden = $("note").hidden = $("author").hidden = true;
  document.querySelector(".hello").innerHTML = icon("sparkles")+"Lộc gợi ý";
  if (team) {
    $("author").hidden = false;
    $("author").textContent = "Đội " + team;
  }
  document.querySelector(".questions").innerHTML = `
    <button id="suggest"></button>
    <button id="track">Theo dõi ca</button>`;
  document.querySelector("footer").textContent =
    "Đủ người duyệt, đội phụ trách sẽ xử lý thủ công. MRA không tự chuyển tiền hay sửa sổ.";
  $("work").setAttribute("aria-label","Danh sách phê duyệt");
  $("work").innerHTML = `
    <div id="states" role="group" aria-label="Trạng thái">
      ${Object.entries(tabs).map(([id,label]) => `<button data-tab="${id}"
        aria-label="${label}, ${totals[id]} ${id==="pending" ? "đề xuất" : "ca"}">
        ${label} <span>${totals[id]}</span></button>`).join("")}
    </div>
    <div class="tools">
      <label>${icon("search")}<input id="search" type="search" aria-label="Tìm mã đơn" placeholder="Tìm mã đơn…" maxlength="80" autocomplete="off"></label>
      <select id="step" aria-label="Bước duyệt"></select>
      <button id="reset">${icon("rotate-ccw")}Đặt lại</button>
      <span id="total" role="status"></span>
    </div>
    <div id="cases"></div>`;
  for (const [value,label] of Object.entries(steps)) {
    if (!team || !["first","second"].includes(value)) $("step").add(new Option(label,value));
  }
  if (team && !["mine","all"].includes(f.step)) f.step = "all";
  function reveal(id,focus = true) {
    const target = Array.from($("cases").children).find(el => el.dataset.order===id);
    if (!target) return;
    target.open = true;
    if (focus) target.querySelector("summary").focus({preventScroll:true});
    target.scrollIntoView({block:"start"});
  }
  function draw(restore) {
    $("search").value = f.search;
    $("step").value = f.step;
    const pending = f.tab==="pending";
    $("step").hidden = !pending;
    for (const button of $("states").children) {
      button.setAttribute("aria-pressed",String(f.tab===button.dataset.tab));
    }
    const rows = selectCases(queue,f);
    const [title,text,target] = advice(rows,f,asOf,team);
    $("headline").textContent = title;
    $("advice").innerHTML = esc(text).replace(/ORD-\d+|[\d.]+ đ/g,'<span class="unit">$&</span>');
    const mine = pending && !target?.urgent && f.step!=="mine" && rows.some(r => r.actions.some(a => a.eligible));
    $("suggest").hidden = !target;
    $("suggest").textContent = mine ? "Đến lượt tôi" : "Xem "+(target?.order_id || "");
    $("suggest").onclick = () => {
      if (mine) {
        f.step = "mine";
        draw();
        reveal(target.order_id);
      } else if (target) reveal(target.order_id);
    };
    $("track").hidden = f.tab==="dang_theo_doi" || !totals.dang_theo_doi;
    document.querySelector(".questions").hidden = $("suggest").hidden && $("track").hidden;
    $("total").textContent = (pending ? counts(rows).pending+" đề xuất · " : "")+rows.length+" ca";
    const current = rows.find(r => r.order_id===restore) ?? rows[0];
    $("cases").innerHTML = rows.map(row => group(row,row===current,asOf)).join("");
    $("cases").hidden = !rows.length;
    icons();
  }
  function changeTab(tab) {
    Object.assign(f,filters({tab}));
    draw();
  }
  $("states").onclick = e => {
    const b = e.target.closest("[data-tab]");
    if (b && b.dataset.tab !== f.tab) changeTab(b.dataset.tab);
  };
  $("track").onclick = () => {
    changeTab("dang_theo_doi");
    $("states").querySelector('[aria-pressed="true"]').focus();
  };
  $("reset").onclick = () => changeTab(f.tab);
  $("search").oninput = e => { f.search=e.target.value; draw(); };
  $("step").onchange = e => { f.step=e.target.value; draw(); };
  $("cases").onclick = e => {
    const button = e.target.closest(".inspect");
    if (!button) return;
    const order = button.closest("details").dataset.order;
    go("case",{order,proposal:button.dataset.proposal,filters:{...f,order}});
  };
  draw(saved.order);
  if (saved.order) reveal(saved.order,false);
  previous = snapshot;
}
