import {$,esc,go,icon,icons,nav,setup} from "./workspace.js";
import {activities,isSharing,selectEvents,transition} from "./privacy-model.js";
import {date} from "./guide.js";

const pageSize=20;
const fields=["query","actor","event","from","to"];
const controls=`
  <div id="auditFilters">
    <label>Mã ca hoặc đơn<input id="query" type="search" maxlength="90" placeholder="Tìm mã ca hoặc đơn…"></label>
    <label>Người thực hiện<select id="actor"></select></label>
    <label>Hoạt động<select id="event"></select></label>
    <label>Từ ngày<input type="date" id="from"></label>
    <label>Đến ngày<input type="date" id="to"></label>
  </div>
  <div class="heading"><h2 id="total" role="status"></h2>
    <button id="clearFilters">${icon("rotate-ccw")}Đặt lại</button>
  </div>
  <div id="timeline"></div>
  <button id="nextEvents">Xem thêm hoạt động ${icon("chevron-down")}</button>`;

function line(r){
  const sources=r.sources.map(x=>`<code>${esc(x)}</code>`);
  const badge=isSharing(r)?"badge-check":r.event==="approve"?"check":r.event==="reject"?"shield-alert":"clipboard-check";
  const title=r.event==="verified_revenue_shared" && r.role==="RM ngân hàng"?
    "RM đã xem doanh thu tổng hợp":activities[r.event]||r.event;
  return `<details class="log-line ${isSharing(r)?"sharing":""} ${["reject","consent_revoked"].includes(r.event)?"withdrawal":""}">
    <summary>
      <time datetime="${esc(r.ts)}">${esc(r.ts.slice(11,16))}</time>
      <span class="log-dot">${icon(badge)}</span>
      <span class="log-description"><b>${esc(title)}</b>
        <small>${esc(r.actor)} · ${esc(r.role)}${r.case?" · "+esc(r.case):""}</small>
        <span class="source">Nguồn ${sources[0]||"chưa có mã"} ${sources.length>1?"+"+(sources.length-1):""}</span>
      </span>${icon("chevron-down")}
    </summary>
    <div class="log-info">
      <small>Hoạt động #${r.id} · ${esc(r.ts.slice(11,19))}${r.action?" · "+esc(r.action):""}</small>
      <strong>${esc(transition(r))}</strong>
      ${r.comment?`<p>${esc(r.comment)}</p>`:""}
      ${sources.length?`<div class="all-sources">Bản ghi nguồn ${sources.join(" ")}</div>`:""}
      ${r.issues.length?`<p>Thông tin cần bổ sung · ${esc(r.issues.join(", "))}</p>`:""}
      ${r.order?`<button data-order="${esc(r.order)}">Xem chi tiết ca ${icon("arrow-right")}</button>`:""}
    </div>
  </details>`;
}

export function init(data){
  const {events}=data;
  setup(data);
  nav("audit");
  $("pageTitle").textContent="Nhật ký hoạt động";
  // Ngày chốt đối soát khác ngày thực hiện hành động.
  $("date").textContent="Giờ Việt Nam (UTC+7)";
  document.querySelector(".date i").dataset.icon="clock-3";
  $("home").onclick=()=>go("overview");
  $("all").onclick=()=>go("queue");
  $("report").onclick=()=>go("report");
  $("tiles").hidden=$("note").hidden=true;
  $("hero").querySelector(".hello").innerHTML=icon("sparkles")+"Lộc giúp bạn tra cứu";
  $("hero").querySelector(".questions").innerHTML=`
    <button data-group="all">${icon("book-open")}Tất cả</button>
    <button data-group="approvals">${icon("clipboard-check")}Phê duyệt</button>
    <button data-group="sharing">${icon("badge-check")}Chia sẻ dữ liệu</button>`;
  $("work").innerHTML=controls;
  const groups=[...document.querySelectorAll("[data-group]")];
  for(const key of ["actor","event"]){
    $(key).add(new Option("Tất cả",""));
    const values=[...new Set(events.map(r=>r[key]))].sort((a,b)=>a.localeCompare(b,"vi"));
    for(const k of values) $(key).add(new Option(key==="event"?activities[k]||k:k,k));
  }
  let group="all",limit=pageSize;
  function render(){
    const filters=Object.fromEntries(fields.map(k=>[k,$(k).value]));
    const invalid=filters.to && filters.from>filters.to;
    const rows=selectEvents(events,{...filters,group});
    const filtered=group!=="all" || fields.some(k=>filters[k]);
    const n=rows.length;
    for(const btn of groups) btn.setAttribute("aria-pressed",btn.dataset.group===group);
    $("clearFilters").disabled=!filtered;
    $("total").textContent=invalid?"Khoảng ngày chưa hợp lệ":n+" hoạt động";
    $("headline").textContent=!filtered?"Bạn muốn kiểm tra việc gì?":
      n?`Mình tìm thấy ${n} hoạt động.`:"Mình chưa tìm thấy kết quả.";
    $("advice").textContent=invalid?"Bạn chọn ngày bắt đầu trước hoặc trùng ngày kết thúc nhé.":
      !events.length?"Khi có hoạt động mới, bạn sẽ xem được thời điểm, người thực hiện và bằng chứng ngay tại đây.":
      !n?"Bạn thử mở rộng khoảng ngày hoặc đặt lại bộ lọc nhé!":
      group==="sharing"?"Mỗi lần cấp quyền, xem bản tóm tắt hay thu hồi đều có mã đồng ý để đối chiếu.":
      "Bạn có thể tìm theo mã ca hoặc người thực hiện. Mở từng dòng để xem thay đổi và bằng chứng nhé!";
    let day="";
    $("timeline").innerHTML=rows.slice(0,limit).map(r=>{
      const key=r.ts.slice(0,10);
      const header=day!==key?`<h3>${icon("calendar-days")}${esc(date(key))}</h3>`:"";
      day=key;
      return header+line(r);
    }).join("") || `<div class="empty-log">${icon("book-open")}
      <b>${invalid?"Ngày bắt đầu sau ngày kết thúc":filtered?"Không có hoạt động phù hợp":"Chưa có hoạt động nào"}</b>
      <p>${invalid||filtered?"Hãy kiểm tra lại bộ lọc.":"Các thay đổi sẽ được ghi lại theo thời gian, mới nhất ở trên."}</p></div>`;
    $("timeline").querySelectorAll("[data-order]").forEach(b=>b.onclick=()=>go("case",{order:b.dataset.order}));
    $("nextEvents").hidden=n<=limit;
    icons();
  }
  function reset(next){
    group=next;
    for(const id of fields) $(id).value="";
    limit=pageSize;
    render();
  }
  for(const b of groups) b.onclick=()=>reset(b.dataset.group);
  for(const key of fields) $(key).oninput=()=>{limit=pageSize;render();};
  $("clearFilters").onclick=()=>reset("all");
  $("nextEvents").onclick=()=>{limit+=pageSize;render();};
  render();
}
