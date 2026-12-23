import {amount, date, reason} from "./guide.js";

export const groups = {
  P1:"Tiền của khách", P2:"Tiền có rủi ro", P3:"Chưa xác định",
  P4:"Sổ cần sửa", P5:"Đang về",
};
export const ages = {
  overdue:"Đã quá hạn", "1-7":"Trễ 1–7 ngày", "8-30":"Trễ 8–30 ngày",
  ">30":"Trễ trên 30 ngày", trong_han:"Trong hạn", "-":"Chưa có hạn",
};
export const transit = row => row.primary_code === "IN_TRANSIT";

export function filters(saved={}) {
  const show = saved.transit === true;
  const text = key => typeof saved[key] === "string" ? saved[key] : "";
  const group = text("group");
  return {
    group:Object.hasOwn(groups,group) && (show || group!=="P5") ? group : "",
    transit:show,
    search:text("search").slice(0,80),
    code:!show && saved.code==="IN_TRANSIT" ? "" : text("code"),
    team:text("team"),
    age:Object.hasOwn(ages,text("age")) ? text("age") : "",
  };
}

export function orderFor(row,search){
  const key = search.trim().toUpperCase();
  return row.order_ids.find(id=>id.includes(key)) ?? row.order_id;
}

// The shortcut can point at the next payment to check without reordering the list.
export function suggestedCase(rows){
  if (!rows.length || !rows.every(transit)) return rows[0];
  return rows.reduce((next,r)=>r.next_check_date &&
    (!next.next_check_date || r.next_check_date<next.next_check_date) ? r : next);
}

// Keep the scoped API order and one result per case, even when a case groups two orders.
export function selectCases(queue,f){
  const key = f.search.trim().toUpperCase();
  const matches = queue.filter(row=>
    (transit(row) ? f.transit : row.is_exception) &&
    (!key || row.order_ids.some(id=>id.includes(key))) &&
    (!f.code || row.primary_code===f.code) &&
    (!f.team || row.owner_team===f.team) &&
    (!f.age || (f.age==="overdue" ? overdue(row) : row.aging_bucket===f.age))
  );
  const counts = {"":matches.length};
  for(const r of matches) counts[r.priority] = (counts[r.priority] || 0) + 1;
  return {counts, rows:f.group ? matches.filter(r=>r.priority===f.group) : matches};
}

export function rowMoney(row){
  if (transit(row)) return amount(row.in_transit_vnd);
  if (!row.exposure_vnd) return "Không lệch tiền";
  return (row.exposure_vnd>0?"+":"") + amount(row.exposure_vnd);
}

// EXT-04: chargeback cases show the dispute response deadline counted from the data cut-off date.
export function deadline(row){
  const cb = row.chargeback_deadline;
  if(cb) return cb.days_left<0 ? `Quá hạn khiếu nại ${-cb.days_left} ngày` :
    cb.days_left===0 ? "Hạn khiếu nại hôm nay" : `Còn ${cb.days_left} ngày khiếu nại`;
  if(transit(row)) return row.next_check_date ? "Kiểm tra lại "+date(row.next_check_date) : "Trong hạn";
  if(row.days_overdue>0) return `Trễ ${row.days_overdue} ngày`;
  return row.days_overdue===0 ? "Trong hạn" : "Chưa có hạn";
}

export const overdue = row => row.days_overdue>0 || row.chargeback_deadline?.level==="passed";
export const late = row => overdue(row) || row.chargeback_deadline?.level==="soon";

export function locAdvice(rows,f,summary){
  if (!rows.length) {
    if(f.search.trim() || f.group || f.code || f.age || f.team) {
      return ["Lộc chưa tìm thấy ca phù hợp", "Bạn thử đổi mã đơn hoặc bỏ bớt bộ lọc nhé."];
    }
    if (summary.unclassified_count) {
      return ["Chưa có ngoại lệ trong danh sách",`Còn ${summary.unclassified_count} đơn chưa phân loại. Mình xem lại trước khi chốt nhé.`];
    }
    return ["Hôm nay chưa có việc cần xử lý",summary.in_transit_count ?
      "Vẫn còn tiền đang về đúng hẹn. Bạn có thể xem ngày cần kiểm tra lại từng khoản nhé." :
      "Mình cùng xem báo cáo để biết tiền đã về thế nào nhé."];
  }
  const pending = rows.filter(transit);
  const tasks = rows.filter(r=>!transit(r));
  const first = rows[0];
  if (!tasks.length) {
    const next = suggestedCase(rows);
    return [`Có ${pending.length} khoản đang về đúng hẹn`,
      next?.next_check_date ? `Mình kiểm tra lại đơn ${next.order_id} vào ngày ${date(next.next_check_date)} nhé.` :
      "Mình cứ theo dõi đến ngày hẹn thanh toán nhé."];
  }
  if (f.search.trim() || f.code || f.team || f.group || f.age) {
    const id = orderFor(first,f.search);
    const hint = first.needs_review ? "Mình xem bằng chứng còn thiếu trước nhé." :
      first.priority==="P1" ? "Mình kiểm tra giao dịch trước khi đề xuất hoàn nhé." :
      first.priority==="P4" ? "Mình đối chiếu chứng từ với sổ nhé." : "Mình xem đơn này trước nhé.";
    return [`Lộc tìm thấy ${rows.length} ca phù hợp`,`${id} · ${reason(first)}. ${hint}`];
  }
  if (pending.length) {
    return [`${tasks.length} việc cần xử lý, ${pending.length} khoản đang về`,
      "Lộc để các khoản còn trong hạn ở cuối danh sách. Bạn xem ngày kiểm tra lại ở từng dòng nhé."];
  }
  const customers = tasks.filter(r=>r.priority==="P1");
  if (customers.length) {
    return [`Mình xem ${customers.length} khoản của khách trước nhé`,
      `Lộc đã xếp ${tasks.length} việc theo mức ưu tiên. Đơn ${first.order_id} cần kiểm tra trước vì shop đang giữ thừa tiền của khách.`];
  }
  const tip = first.days_overdue>0 ?
    `Đơn ${first.order_id} đã trễ ${first.days_overdue} ngày. Mình kiểm tra khoản này trước nhé.` :
    `Lộc đã xếp theo mức ưu tiên. Mình bắt đầu từ đơn ${first.order_id} nhé.`;
  return [`Hôm nay mình có ${tasks.length} việc cần xem`,tip];
}
