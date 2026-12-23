import {esc,go,icon} from "./workspace.js";
import {money} from "./detail-model.js";

// Keep short identifiers, dates and amounts together on narrow screens.
export const readable = text => esc(text).replace(
  /\b[A-Z]+(?:-[A-Z0-9]+)+\b|\d{2}\/\d{2}\/\d{4}|[+-]?[\d.]+[  ]đ(?!\p{L})/gu,
  '<span class="unit">$&</span>'
);
const label = a => a.type==="refund" ? "Hoàn tiền cho khách" : a.label;

function decision(a) {
  if (a.status==="ready_manual") return '<p class="notice good">Đủ người duyệt. Đội phụ trách sẽ thực hiện thủ công ngoài hệ thống.</p>';
  if (!["proposed","approved_1"].includes(a.status)) return "";
  const step=a.done+1;
  const rule=step===1 ? "Đội "+a.team : "Chủ shop, kế toán trưởng hoặc kế toán dịch vụ. Người duyệt phải khác người thứ nhất và người sửa nháp.";
  if (!a.names.length) return `<div class="readOnly">${icon("users")}
    <div><b>Chờ duyệt bước ${step}/${a.required_approvals}</b><small>${esc(rule)}</small>
    <small>Phiên này chỉ được xem ở bước này.</small></div></div>`;
  return `<form class="decision">
    <label>Người duyệt ${step}/${a.required_approvals}
      <select required><option value="">Chọn người duyệt</option>
        ${a.names.map(n=>`<option>${esc(n)}</option>`).join("")}
      </select>
    </label>
    <small>${esc(rule)}</small>
    <label>Ghi chú <span>· Bắt buộc khi từ chối</span>
      <textarea rows="2" placeholder="Nhập lý do hoặc ghi chú…"></textarea>
    </label>
    <div class="pair">
      <button type="submit" value="reject" class="negative">Từ chối</button>
      <button type="submit" value="approve" class="primary">${icon("check")}Duyệt</button>
    </div>
  </form>`;
}

function proposal(a,i,selected) {
  const journal = a.journal_lines.map(([account,debit,credit]) =>
    `<li><span>${debit ? "Nợ" : "Có"} ${esc(account)}</span><b>${money(debit || credit)}</b></li>`).join("");
  const step = a.required_approvals ? `<div class="approvalSteps">
    <span>Đã duyệt <b>${a.done}/${a.required_approvals}</b></span>
    <span>${a.changes_books ? "Đổi sổ" : "Không đổi sổ"}</span>
  </div>` : "";
  return `<details class="proposal" name="actions" data-index="${i}" ${i===0 ? "open" : ""}>
    <summary>
      <span class="actionTitle">${esc(label(a))}</span>${icon("chevron-down")}
      <b class="actionAmount">${money(a.amount_vnd)}</b>
      <small>${esc(a.status_label)}${selected ? " · Đã chọn" : ""}</small>
    </summary>
    <div class="actionBody">
      <p class="recipient">${readable(a.recipient)}</p>
      ${step}
      ${journal ? `<ul class="journal">${journal}</ul>` : ""}
      ${a.draft_text ? `<details class="draft"><summary>${icon("book-open")}Nháp (chưa gửi)${icon("chevron-down")}</summary>
        <p class="prose">${readable(a.draft_text)}</p></details>` : ""}
      ${a.makers.length ? `<small>Người sửa nháp không được duyệt · ${esc(a.makers.join(", "))}</small>` : ""}
      ${a.history.map(t=>`<small class="vote">${esc(t)}</small>`).join("")}
      ${decision(a)}
    </div>
  </details>`;
}

export function proposals(view) {
  const {actions,selected}=view;
  return `<section id="proposals" class="panel block" tabindex="-1">
    <h2>Đề xuất <span class="counter">${actions.length}</span></h2>
    ${actions.map((a,i)=>proposal(a,i,a.action_id===selected)).join("") ||
      '<p class="muted">Chưa có đề xuất cần xử lý.</p>'}
    ${actions.length ? '<small class="manual">Duyệt chỉ ghi nhận quyết định. MRA không tự chuyển tiền hay sửa sổ.</small>' : ""}
    <dialog id="confirmCase" aria-labelledby="confirmTitle">
      <h2 id="confirmTitle"></h2><p id="confirmText"></p>
      <p class="muted">Quyết định sẽ được lưu vào nhật ký.</p>
      <div class="pair"><button id="cancelCase">Quay lại</button><button id="submitCase">Xác nhận</button></div>
    </dialog>
  </section>`;
}

export function bindDecisions(view,ticket) {
  const dialog=document.getElementById("confirmCase");
  const submit=document.getElementById("submitCase");
  const cancel=document.getElementById("cancelCase");
  cancel.onclick=()=>dialog.close();
  dialog.oncancel=e=>{if(submit.disabled) e.preventDefault()};
  // Opening one proposal closes the one above it, which can push the new one off the screen.
  for (const el of document.querySelectorAll(".proposal")) el.ontoggle=()=>{
    if (el.open && el.getBoundingClientRect().top<60) el.scrollIntoView({block:"start"});
  };
  for (const form of document.querySelectorAll(".decision")) {
    const item=view.actions[form.closest(".proposal").dataset.index];
    const note=form.querySelector("textarea");
    form.onsubmit=e=>{
      e.preventDefault();
      const decision=e.submitter?.value;
      if (!decision) return;
      const reject=decision==="reject";
      const comment=note.value.trim();
      if (reject && !comment) {
        note.setCustomValidity("Bạn cần ghi lý do từ chối.");
        note.reportValidity();
        note.setCustomValidity("");
        return;
      }
      const name=form.querySelector("select").value;
      document.getElementById("confirmTitle").textContent=reject ? "Từ chối đề xuất?" : "Duyệt đề xuất?";
      document.getElementById("confirmText").textContent=[
        view.case.order_id+" · "+label(item),money(item.amount_vnd)+" · "+item.recipient,
        "Người duyệt: "+name,comment
      ].filter(Boolean).join("\n");
      submit.className=reject ? "negative" : "primary";
      submit.onclick=()=>{
        submit.disabled=cancel.disabled=true;
        submit.textContent="Đang lưu…";
        go("decision",{ticket,proposal:item.action_id,name,decision,comment});
      };
      dialog.showModal();
    };
  }
}
