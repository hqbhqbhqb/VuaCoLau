import {$, esc, go, icon, icons, nav, setup, titled, unbroken} from "./workspace.js";
import {amount,reason} from "./guide.js";
import {ages,deadline,filters,groups,late,locAdvice,orderFor,overdue,rowMoney,selectCases,suggestedCase,transit} from "./queue-model.js";

const controls = `
  <button id="filterButton" aria-controls="groups choices" aria-expanded="false">${icon("list-filter")}Bộ lọc <b></b></button>
  <div id="groups" role="group" aria-label="Nhóm ưu tiên"></div>
  <div id="filters">
    <label class="lookup">${icon("search")}
      <input id="search" type="search" maxlength="80" placeholder="Tìm mã đơn…" aria-label="Tìm mã đơn" autocomplete="off">
    </label>
    <div id="choices">
      <label>${icon("list-filter")}<select id="code" aria-label="Loại ngoại lệ"></select></label>
      <label>${icon("users")}<select id="team" aria-label="Bộ phận xử lý"></select></label>
      <label>${icon("clock-3")}<select id="age" aria-label="Tuổi nợ"></select></label>
    </div>
    <button id="reset">${icon("rotate-ccw")}Đặt lại</button>
  </div>
  <div id="results">
    <strong id="total" role="status"></strong>
    <label class="toggle">
      <input type="checkbox" id="transit" role="switch" aria-label="Hiện tiền đang về">
      <span>Hiện tiền đang về <small id="pending"></small></span>
    </label>
  </div>
  <div id="columns" class="line" aria-hidden="true">
    <span>Ưu tiên</span><span>Việc cần xem</span><span>Số tiền</span><span>Thời hạn</span><span>Phụ trách</span>
  </div>
  <div id="rows"></div>`;

function options(id,placeholder,entries) {
  const select = $(id);
  select.replaceChildren(new Option(placeholder,""));
  for (const [key,label] of entries) select.add(new Option(label,key));
}

function renderRow(r,index,teams) {
  const orders = r.order_ids.join(" · ");
  const team = teams[r.owner_team] || r.owner_team || "Đang theo dõi";
  const meta = [orders, r.needs_review ? "Cần xác minh" : "",
    r.action_count ? `${r.action_count} đề xuất` : ""].filter(Boolean).join(" · ");
  return `<button class="line item" data-index="${index}" title="Xem chi tiết ${esc(orders)}">
    <span class="badge ${esc(r.priority)}" aria-label="${esc(r.priority+" · "+groups[r.priority])}">${esc(r.priority)}</span>
    <span class="issue">${titled(r)}<small>${esc(meta)}</small></span>
    <span class="money">${rowMoney(r)}</span>
    <span class="due ${late(r)?"late":transit(r)?"ontime":""}">${esc(deadline(r))}</span>
    <span class="owner">${esc(team)}</span>
    ${icon("chevron-right")}
  </button>`;
}

export function init(data) {
  const {queue,summary,teams} = data;
  let state = filters(data.filters);
  setup(data);
  nav("all");
  $("home").onclick = ()=>go("overview");
  $("report").onclick = ()=>go("report");
  $("pageTitle").textContent = "Việc cần xử lý";
  $("tiles").hidden = $("note").hidden = true;
  document.querySelector(".hello").innerHTML = icon("sparkles")+"Lộc gợi ý";
  document.querySelector(".questions").innerHTML =
    '<button id="startCase"></button><button id="overdue"></button>';
  $("work").innerHTML = controls;
  $("work").setAttribute("aria-label","Hàng đợi ngoại lệ");
  $("pending").textContent = `${summary.in_transit_count} khoản · ${amount(summary.in_transit_vnd)}`;
  $("groups").innerHTML = [["","Tất cả"],...Object.entries(groups)].map(([key,label])=>
    `<button data-group="${key}">${key?`<span class="dot ${key}"></span>`:""}${label}<b></b></button>`
  ).join("");
  const buttons = [...$("groups").children];
  const codes = new Map(queue.map(r=>[r.primary_code,reason(r)]));
  const teamKeys = new Set(queue.map(r=>r.owner_team).filter(Boolean));
  options("code","Mọi loại",[...codes].map(([code,label])=>[code,label+" · "+code]));
  options("team","Mọi bộ phận",[...teamKeys].map(team=>[team,teams[team]||team]));
  options("age","Mọi tuổi nợ",Object.entries(ages));
  const lateCount = queue.filter(r=>r.is_exception && overdue(r)).length;

  function openCase(row) {
    go("case",{order:orderFor(row,state.search),filters:state});
  }

  function render(){
    const {rows,counts} = selectCases(queue,state);
    const first = suggestedCase(rows);
    const [title,advice] = locAdvice(rows,state,summary);
    $("headline").textContent = title;
    $("advice").innerHTML = unbroken(advice);
    const edited = Object.values(state).some(Boolean);
    const quick = $("startCase");
    quick.innerHTML = first ? icon("arrow-up-right")+"Xem "+esc(orderFor(first,state.search)) :
      edited ? icon("rotate-ccw")+"Xóa bộ lọc" : icon("chart-no-axes-combined")+"Xem báo cáo";
    quick.onclick = first ? ()=>openCase(first) : edited ? reset : ()=>go("report");
    const late = $("overdue");
    late.hidden = !lateCount;
    late.innerHTML = icon("clock-3") + (state.age==="overdue" ? "Xem tất cả" : `Xem ${lateCount} ca quá hạn`);
    late.onclick = ()=>apply(state.age==="overdue" ? {} : {age:"overdue"});
    $("total").textContent = `${rows.length} ca`;
    const activeFilters = [state.group,state.age,state.code,state.team].filter(Boolean).length;
    $("filterButton").querySelector("b").textContent = activeFilters || "";
    $("columns").hidden = !first;
    $("columns").children[2].textContent = state.transit ? "Số tiền" : "Chênh lệch";
    $("transit").checked = state.transit;
    $("reset").disabled = !edited;
    for (const el of buttons) {
      const key = el.dataset.group;
      el.hidden = key==="P5" && !state.transit;
      el.setAttribute("aria-pressed",String(key===state.group));
      el.querySelector("b").textContent = counts[key] || 0;
    }
    for (const el of $("code").options) el.hidden = !state.transit && el.value==="IN_TRANSIT";
    for(const id of ["age","code","team"]){
      $(id).value = state[id];
      $(id).title = $(id).selectedOptions[0]?.text || "";
    }
    if ($("search").value!==state.search) $("search").value=state.search;
    $("rows").innerHTML = rows.map((r,i)=>renderRow(r,i,teams)).join("");
    if(!first){
      $("rows").innerHTML = `<div class="empty">${icon("search")}<strong>${edited?
        "Không tìm thấy ca phù hợp":"Chưa có ngoại lệ cần xử lý"}</strong>${edited?
        '<button id="clear">Xóa bộ lọc</button>':""}</div>`;
      if(edited) $("clear").onclick = reset;
    }
    $("rows").onclick = event=>{
      const button = event.target.closest(".item");
      if (button) openCase(rows[button.dataset.index]);
    };
    icons();
  }

  function apply(next){
    state=filters(next);
    render();
  }
  function reset(){apply({});}
  function expandFilters(expanded){
    $("work").classList.toggle("expanded",expanded);
    $("filterButton").setAttribute("aria-expanded",String(expanded));
  }
  expandFilters(Boolean(state.group || state.age || state.code || state.team));
  $("filterButton").onclick = ()=>expandFilters(!$("work").classList.contains("expanded"));
  $("reset").onclick = $("all").onclick = reset;
  for(const el of buttons) el.onclick = ()=>apply({...state,group:el.dataset.group});
  $("search").oninput = event=>apply({...state,search:event.target.value});
  for(const id of ["code","team","age"]) $(id).onchange=()=>apply({...state,[id]:$(id).value});
  $("transit").onchange=event=>apply({...state,transit:event.target.checked});
  render();
}
