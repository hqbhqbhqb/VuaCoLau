import {$,esc,go,icon,icons,nav,setup} from "./workspace.js";
import {reason} from "./guide.js";
import {day,guidance,money,stages,summary} from "./detail-model.js";
import {proposals,bindDecisions,readable as words} from "./detail-actions.js";

const origins={approval:"Phê duyệt",queue:"Ngoại lệ",audit:"Nhật ký",overview:"Tổng quan"};
const refs = ids => `<div class="refs">${ids.map(id=>`<code>${esc(id)}</code>`).join("")}</div>`;
const notice = (text,kind="") => `<p class="notice ${kind}">${esc(text)}</p>`;

function alerts(view) {
  const c=view.case;
  if (!c) return "";
  const follow=c.follow_up;
  return [
    c.needs_review && notice("Cần xem lại · "+(c.missing_evidence.join(", ") || "Còn thiếu chứng từ."),"warn"),
    view.deadline && notice(view.deadline+". Hạn giả định "+view.deadline_days+" ngày kể từ ngày ghi nợ, chờ tổ chức thẻ xác minh.",
      view.deadline_level==="passed" ? "danger" : "warn"),
    follow && (follow.state==="da_dong" ? notice("Đã đóng · Không còn chênh lệch.","good")
      : notice("Đang theo dõi · Kiểm lại ngày "+day(follow.recheck_date)+". Đủ người duyệt, vẫn cần kiểm tra tiền về.")),
    view.duplicate_warning && notice("Đã có yêu cầu hỗ trợ đang mở. Hãy cập nhật yêu cầu đó để tránh đòi tiền trùng.","warn")
  ].filter(Boolean).join("");
}

function journey({path,case:c}) {
  const [caption,value,tone]=c ? summary(c) : ["Chênh lệch","—","neutral"];
  const metrics=[["Net kỳ vọng",money(path.expected_net_vnd)],["Đã về",money(path.received_vnd)],[caption,value,tone]];
  const flow=stages(path,c?.primary_code).map(s=>{
    const content=`<span class="marker">${icon(s.icon)}</span>
      <strong>${s.title}</strong><b>${s.value}</b>
      <small>${s.note}${s.attention ? " · Cần xem" : ""}</small>`;
    if (!s.records.length) return `<div class="node static ${s.attention?"attention":""}">${content}</div>`;
    return `<details class="node ${s.attention?"attention":""}" ${s.attention?"open":""}>
      <summary>${content}${icon("chevron-down")}</summary>
      <div class="records">${s.records.map(([title,number,...notes])=>`<div>
        <div class="record"><span>${esc(title)}</span><b>${esc(number)}</b></div>
        <small>${notes.filter(Boolean).map(n=>words(n)).join(" · ")}</small></div>`).join("")}
      </div></details>`;
  }).join("");
  return `<section class="panel block" id="journey" tabindex="-1">
    <h2>Đường đi của tiền</h2>
    <div class="figures">${metrics.map(([title,num,group])=>`<div><small>${title}</small><strong class="${group||""}">${num}</strong></div>`).join("")}</div>
    ${c?.exposure_vnd<0 ? '<small class="explain">Chênh lệch trên đơn có thể khác số cần hoàn cho khách. Xem số tiền ở từng đề xuất.</small>' : ""}
    <div class="path">${flow}</div>
    <div class="payout"><span>Dự kiến về <b>${day(path.expected_payout_date)}</b></span><span>Hết ân hạn <b>${day(path.grace_end_date)}</b></span></div>
  </section>`;
}

function panel(id,title,body,count,open=false) {
  return `<details id="${id}" tabindex="-1" class="panel block fold" ${open?"open":""}>
    <summary>${title}${count!=null?`<span class="counter">${count}</span>`:""}${icon("chevron-down")}</summary>
    <div class="body">${body}</div></details>`;
}

function evidence(c) {
  return panel("evidence","Bằng chứng",`<small>Phân loại của hệ thống</small>
    ${refs([c.primary_code,...c.secondary_codes])}
    ${c.primary_code==="IN_TRANSIT" ? "" : `<div class="record"><span>Chênh lệch</span><b>${c.exposure_vnd>0?"+":""}${money(c.exposure_vnd)}</b></div>`}
    <small>Mã chứng từ</small>${refs(c.evidence_ids)}`,c.evidence_ids.length);
}

function ai({case:c,analysis:a}) {
  if (!a) return panel("analysis","Phân tích AI","<p>Chưa có phân tích AI. Bạn vẫn có thể kiểm tra chứng từ và đề xuất của hệ thống.</p>");
  const request = a.requested.join(", ");
  const extra=a.round===2 ? `Lượt 2 · AI đã xem thêm ${a.added.length} bản ghi trong cửa hàng này. ${request}`
    : request ? `AI đề nghị kiểm tra thêm · ${request}. ${a.added.length ? "" : "Chưa có bản ghi khác, giữ kết luận lượt 1."}` : "";
  return panel("analysis","Phân tích AI",`
    <small>Câu trả lời của Claude đã lưu và qua kiểm tra. Mở trang này không gọi AI.</small>
    ${a.mismatch?notice(`AI và hệ thống chưa đồng thuận. AI nghĩ là: ${a.name}. Ưu tiên kết luận hệ thống: ${c.primary_name}.`,"warn")
      :a.review?"":notice(`AI đồng ý với hệ thống: ${a.name}`,"good")}
    ${a.review?notice("AI đề nghị người duyệt xem lại.","warn"):""}
    ${a.summary?`<p>${words(a.summary)}</p>`:""}
    ${a.approvers?`<small>Số người duyệt áp dụng, theo hệ thống: ${esc(a.approvers)}</small>`:""}
    ${a.hidden?"<small>Đã ẩn câu AI nêu số người duyệt không khớp, hoặc không rõ cho việc nào.</small>":""}
    ${extra?`<small>${esc(extra)}</small>${refs(a.added)}`:""}
    ${a.steps.map(s=>`<div class="entry"><p>${words(s.text_vi)}</p>${refs(s.evidence_ids)}</div>`).join("")}
    ${a.questions.map(q=>`<p>${words(q)}</p>`).join("")}
    ${a.draft?`<details class="draft"><summary>Nháp gợi ý từ AI${icon("chevron-down")}</summary><p class="prose">${words(a.draft)}</p></details>`:""}`,
    null,a.review||a.mismatch);
}

function support(view) {
  return panel("support","Yêu cầu hỗ trợ",view.tickets.map(t=>`<article class="entry">
    <div class="record"><b>${esc(t.ticket_id)}</b><span>${t.status==="closed"?"Đã đóng":"Đang mở"}</span></div>
    <small>${esc(t.order_id)} · ${esc(t.team)}</small>
    <p>${words(t.symptom||"—")}</p><p>Số tiền đề nghị · <b>${money(t.amount_claimed_vnd)}</b></p>
    <small>Mở ngày ${day(t.opened_at)} · Cập nhật ${day(t.updated_at)}</small>
    <p>${words(t.latest_note||"Chưa có ghi chú")}</p></article>`).join("") ||
      "<p>Chưa có yêu cầu hỗ trợ nào cho đơn của ca này.</p>",view.tickets.length,view.duplicate_warning);
}

function audit(view,first) {
  return panel("history","Nhật ký hoạt động",view.history.map(e=>`<article class="entry">
    <div class="record"><b>${esc(e.label)}</b><time>${esc(e.when)}</time></div>
    <small>${esc(e.actor)} · ${esc(e.role)}</small><p>${esc(e.change)}</p>
    ${refs([e.proposal,...e.sources].filter(Boolean))}</article>`).join("") ||
    "<p>Chưa có hoạt động nào trong phạm vi phiên này.</p>",view.history.length,first);
}

function focusSection(id) {
  const section=$(id);
  if (section.tagName==="DETAILS") section.open=true;
  section.focus({preventScroll:true});
  section.scrollIntoView({block:"start"});
}

function guide(view,source) {
  const c=view.case;
  const duplicate=c?.primary_code==="DUPLICATE_CAPTURE";
  const prompts=[
    ["journey","Dòng tiền"],["evidence","Bằng chứng"],["analysis","Phân tích AI"],
    source==="audit" || !view.actions?.length ? ["history","Nhật ký"] : ["proposals","Đề xuất"]
  ];
  $("author").hidden=true;
  document.querySelector(".hello").innerHTML=icon("sparkles")+"Lộc gợi ý";
  $("headline").textContent=source==="audit" ? "Mình xem lại lịch sử nhé"
    : duplicate && !c.needs_review && !c.follow_up ? "Vì sao số tiền khác nhau?" : "Cùng kiểm tra đơn này nhé";
  $("advice").innerHTML=words(guidance(view));
  const controls=document.querySelector(".questions");
  controls.innerHTML=prompts.filter(([id])=>$(id)).map(([id,name])=>
    `<button data-section="${id}">${name}</button>`).join("");
  controls.onclick=e=>{
    const button=e.target.closest("[data-section]");
    if (button) focusSection(button.dataset.section);
  };
}

function lookup(source,view) {
  const bar=document.createElement("div");
  bar.id="caseBar";
  bar.innerHTML=`<button id="back">${icon("arrow-left")}${origins[source]}</button>
    <button id="lookupToggle" aria-expanded="false" aria-controls="lookup">${icon("search")}Tìm đơn</button>
    <form id="lookup" hidden>
      <input aria-label="Mã đơn" required maxlength="80" placeholder="Nhập mã đơn" autocomplete="off">
      <button class="primary">Xem đơn</button>
    </form>`;
  document.querySelector("main").prepend(bar);
  $("back").onclick=()=>go("back");
  const field=$("lookup").querySelector("input");
  $("lookupToggle").onclick=()=>{
    $("lookup").hidden=!$("lookup").hidden;
    $("lookupToggle").setAttribute("aria-expanded",String(!$("lookup").hidden));
    if (!$("lookup").hidden) field.focus();
  };
  $("lookup").onsubmit=e=>{
    e.preventDefault();
    if(field.value.trim()) go("lookup",{order:field.value.trim()});
  };
  if(view.error) {
    $("lookup").hidden=false;
    $("lookupToggle").setAttribute("aria-expanded","true");
  }
}

// Avoid rebuilding a partially completed form on keyboard or viewport changes.
let mounted=false;
export function init(data) {
  if (mounted) return;
  const {detail:view,source,restricted}=data;
  const c=view.case;
  setup(data);
  nav(source==="queue"?"all":source==="overview"?"home":source);
  if (restricted) document.querySelectorAll("nav button:not(#approval)").forEach(b=>b.hidden=true);
  else {
    $("home").onclick=()=>go("overview");
    $("all").onclick=()=>go("queue");
    $("report").onclick=()=>go("report");
  }
  $("tiles").hidden=$("note").hidden=true;
  const main=document.querySelector("main");
  main.classList.add("detail");
  lookup(source,view);
  if(view.error) {
    $("pageTitle").textContent="Chi tiết ca";
    $("hero").hidden=true;
    $("work").innerHTML=notice(view.error,"warn");
    icons();
    mounted=true;
    return;
  }
  $("pageTitle").textContent=c ? reason(c) : "Chưa phân loại";
  const meta=document.createElement("div");
  meta.id="caseMeta";
  meta.innerHTML=`<code>${esc(view.path.order.order_id)}</code>${c ? `
    <span class="badge ${esc(c.priority)}">${esc(c.priority)}</span>
    <span>${esc(view.team||"Chưa phân đội")}</span>
    ${c.days_overdue>0?`<span class="claim">Quá hạn ${c.days_overdue} ngày</span>`:""}
    ${c.next_check_date && !c.follow_up?`<span>Kiểm lại ${day(c.next_check_date)}</span>`:""}`:""}`;
  $("hero").before(meta);
  const messages=alerts(view)+(data.notice ? notice(data.notice.text,data.notice.error?"danger":"good"):"");
  if(messages) $("hero").insertAdjacentHTML("afterend",`<div id="alerts" role="status">${messages}</div>`);
  const work=$("work");
  work.className="caseGrid";
  const auditFirst=source==="audit";
  const actionFirst=source==="approval" && view.actions?.length;
  const left=journey(view)+(c ? evidence(c)+ai(view)+support(view):"");
  const history=c ? audit(view,auditFirst) : "";
  const right=c && view.actions.length ? proposals(view) : "";
  const sections=`<div id="documents">${auditFirst?history:""}${left}${!auditFirst?history:""}</div>`;
  work.innerHTML=actionFirst ? right+sections : sections+right;
  if (right) {
    bindDecisions(view,data.detail_key);
    const sticky=new ResizeObserver(()=>{
      $("proposals").classList.toggle("fits",$("proposals").offsetHeight+40<$("reader").clientHeight);
    });
    sticky.observe($("proposals"));
    sticky.observe($("reader"));
  } else {
    work.classList.add("single");
    $("documents").insertAdjacentHTML("beforeend",'<p class="notice">Chưa có đề xuất cần xử lý.</p>');
  }
  guide(view,source);
  document.querySelector("footer").textContent="Phiên demo · Quyết định được lưu trong nhật ký. MRA không tự chuyển tiền hay sửa sổ.";
  icons();
  mounted=true;
}
