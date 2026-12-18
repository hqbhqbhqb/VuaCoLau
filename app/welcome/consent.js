import {$,esc,go,icon,icons,nav,setup} from "./workspace.js";
import {answers,guidance} from "./privacy-model.js";
import {amount,date} from "./guide.js";

const stamp=iso=>esc(iso.slice(11,19)+" · "+date(iso.slice(0,10)));

function mount(){
  const host=document.createElement("div");
  host.id="consult";
  host.className="started";
  host.innerHTML=`
    <section id="advisor" aria-label="Lộc giải thích quyền chia sẻ">
      <div id="speech" aria-live="polite"></div>
      <div id="flight"><div class="ripples"></div></div>
      <div id="replies" role="group" aria-label="Hỏi Lộc">
        ${answers.map(([image,label],i)=>`<button data-ask="${i}" aria-pressed="false">${icon(image)}${label}</button>`).join("")}
      </div>
    </section>
    <div id="findings"></div>`;
  $("hero").before(host);
  $("flight").append(document.querySelector(".model"));
  $("advisor").append($("motion"));
  for(const id of ["hero","tiles","note","work","finance","companion"]) $(id).remove();
  $("pageTitle").textContent="Quyền chia sẻ";
  $("home").onclick=()=>go("overview");
  $("all").onclick=()=>go("queue");
  $("report").onclick=()=>go("report");
  nav("consent");
}

function form(p){
  if(!p.owner) return `<p class="read-only">${icon("users")}Bạn đang xem với quyền kế toán. Chỉ chủ shop có thể thay đổi quyền hoặc tạo gói chia sẻ.</p>`;
  if(p.current?.active) return `<button id="revoke">Thu hồi quyền</button>
    <div id="confirm" hidden>
      <strong>Thu hồi quyền của cửa hàng này?</strong>
      <p>Yêu cầu xem và tải mới sẽ bị chặn. Tệp đã tải xuống vẫn còn trên thiết bị của người tải.</p>
      <button id="cancel">Giữ quyền</button><button id="confirmRevoke">Xác nhận thu hồi</button>
    </div>`;
  return `<form id="grantForm">
    <label for="grantor">Người đồng ý</label>
    <select id="grantor" required><option value="">Chọn tên chủ cửa hàng</option>
      ${p.names.map(name=>`<option>${esc(name)}</option>`).join("")}</select>
    <label class="consent-check"><input id="agreed" type="checkbox" required>
      <span>Tôi đồng ý chia sẻ doanh thu đã xác minh của cửa hàng này với ngân hàng để đánh giá hạn mức.</span></label>
    <button class="primary" id="grant" disabled>${icon("badge-check")}Ghi nhận đồng ý</button>
    <small>Bạn có thể thu hồi bất cứ lúc nào.</small>
  </form>`;
}

function packageView(p){
  const summary=p.package;
  if(!summary) return `<p>${!p.owner?"Chỉ chủ shop có thể chuẩn bị gói.":p.current?.active?
    "Tạo bản tóm tắt để xem và tải về thiết bị của bạn.":"Cần có sự đồng ý của chủ shop trước khi tạo bản tóm tắt."}</p>
    <button id="prepare" class="primary" ${p.owner && p.current?.active?"":"disabled"}>
      ${icon("book-open")}Chuẩn bị gói chia sẻ (mô phỏng)</button>`;
  return `<div class="revenue">
      <strong>${amount(summary.verified_net_vnd)}</strong>
      <span>${summary.verified_orders} đơn đã khớp · Đến ${date(summary.as_of)}</span>
    </div>
    <details class="months"><summary>Xem tổng hợp theo tháng dự kiến thanh toán</summary>
      ${Object.entries(summary.by_month).map(([month,row])=>`<div><span>${esc(month)} · ${row.orders} đơn</span><b>${amount(row.net_vnd)}</b></div>`).join("")}
    </details>
    <button class="primary" id="save">${icon("arrow-right")}Tải bản tóm tắt JSON</button>`;
}

function view(p){
  const c=p.current;
  const state=c?.active?"active":c?"revoked":"locked";
  const status={locked:"Chưa cấp quyền",active:"Đã cấp quyền",revoked:"Đã thu hồi"}[state];
  return `<section class="panel" id="access">
    <div class="access-head"><span class="service">${icon("landmark")}</span>
      <h2>Doanh thu đã xác minh</h2><span class="grant-status ${state}">${status}</span>
    </div>
    <p>Ngân hàng có thể xem số liệu tổng hợp để đánh giá hạn mức của cửa hàng. Đây là mô phỏng trên máy, không gửi dữ liệu ra ngoài.</p>
    <details id="included">
      <summary>${icon("book-open")}Dữ liệu nào sẽ được chia sẻ?${icon("chevron-down")}</summary>
      <p><b>Gồm</b> mã cửa hàng, ngày chốt, số đơn và tổng tiền theo hợp đồng của các đơn đã đối soát khớp, tổng hợp theo tháng. Tệp lưu thêm mục đích, mã đồng ý và mã nhật ký.</p>
      <p><b>Loại trừ</b> tiền chưa về, vốn góp và lãi tiền gửi. RM không xem được chi tiết đơn, tên khách hay số tài khoản.</p>
    </details>
    ${c?`<div class="grant-history"><strong>${esc(c.active?c.granted_by:c.revoked_by)}</strong>
      <span>${c.active?"Đã đồng ý":"Đã thu hồi"} lúc ${stamp(c.active?c.granted_at:c.revoked_at)}</span>
      <small>Mã đồng ý · consent:${c.consent_id}</small></div>`:""}
    ${form(p)}
    ${p.history?.length ? `<details class="months">
      <summary>Lịch sử đồng ý (${p.history.length})</summary>
      ${p.history.map(row=>`<div class="grant-history">
        <strong>Đánh giá hạn mức · consent:${row.consent_id}</strong>
        <span>${esc(row.granted_by)} đồng ý lúc ${stamp(row.granted_at)}</span>
        <small>${row.active?"Còn hiệu lực":esc(row.revoked_by)+" thu hồi lúc "+stamp(row.revoked_at)}</small>
      </div>`).join("")}
    </details>`:""}
  </section>
  <div id="message" role="status" ${p.notice?"":"hidden"}>${esc(p.notice)}</div>
  <section class="panel" id="localSummary">
    <div class="heading"><h2>Bản tóm tắt cục bộ</h2><button id="history">Nhật ký ${icon("arrow-right")}</button></div>
    ${packageView(p)}
  </section>`;
}

function saveFile(data){
  const file=new Blob([JSON.stringify(data,null,2)],{type:"application/json;charset=utf-8"});
  const a=document.createElement("a");
  a.href=URL.createObjectURL(file);
  a.download=`doanh-thu-${data.merchant_id}-${data.as_of}.json`;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}

let renderedVersion;
export function init(data){
  if(!$("consult")) mount();
  setup(data);
  const p=data.permission;
  const version=[p.ticket,p.current?.consent_id,p.current?.active,p.package?.audit_event_id].join("/");
  if(renderedVersion===version) return;
  renderedVersion=version;
  $("findings").innerHTML=view(p);
  icons();
  $("speech").textContent=guidance(p);
  for(const b of $("replies").children){
    b.setAttribute("aria-pressed","false");
    b.onclick=()=>{
      for(const other of $("replies").children) other.setAttribute("aria-pressed",other===b);
      $("speech").textContent=answers[b.dataset.ask][2];
    };
  }
  $("history").onclick=()=>go("audit");
  if(!p.owner) return;
  const submit=(op,fields={})=>{
    for(const el of $("findings").querySelectorAll("button,select,input")) el.disabled=true;
    $("message").hidden=false;
    $("message").textContent="Đang kiểm tra quyền của cửa hàng…";
    go("permission",{op,ticket:p.ticket,merchant:data.summary.merchant_id,
      consentId:p.current?.active?p.current.consent_id:null,...fields});
  };
  if($("grantForm")){
    $("grantForm").onchange=()=>{$("grant").disabled=!$("grantor").value || !$("agreed").checked;};
    $("grantForm").onsubmit=e=>{
      e.preventDefault();
      if(!$("grant").disabled) submit("grant",{by:$("grantor").value,checked:$("agreed").checked});
    };
  }
  if($("revoke")){
    $("revoke").onclick=()=>{
      $("confirm").hidden=false;
      $("revoke").hidden=true;
      $("cancel").focus();
    };
    $("cancel").onclick=()=>{
      $("confirm").hidden=true;
      $("revoke").hidden=false;
      $("revoke").focus();
    };
    $("confirmRevoke").onclick=()=>submit("revoke",{confirmed:true});
  }
  if($("prepare")) $("prepare").onclick=()=>submit("prepare");
  if($("save")) $("save").onclick=()=>submit("download");
  if(p.download && p.package) saveFile(p.package);
}
