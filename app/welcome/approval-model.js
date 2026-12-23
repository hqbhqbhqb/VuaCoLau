import {date} from "./guide.js";

export const tabs = {pending:"Chờ duyệt", dang_theo_doi:"Theo dõi", da_dong:"Đã đóng"};
export const steps = {all:"Mọi bước", mine:"Đến lượt tôi", first:"Chờ lần 1", second:"Chờ lần 2"};

export function filters(saved = {}) {
  return {
    tab: Object.hasOwn(tabs,saved.tab) ? saved.tab : "pending",
    step: Object.hasOwn(steps,saved.step) ? saved.step : "all",
    search: typeof saved.search === "string" ? saved.search.slice(0,80) : ""
  };
}

export function counts(queue) {
  const totals = {pending:0, dang_theo_doi:0, da_dong:0};
  for (const row of queue) {
    totals[row.state] += row.state === "pending" ? row.actions.length : 1;
  }
  return totals;
}

export function selectCases(queue, {tab,step,search}) {
  const query = search.trim().toUpperCase();
  const rows = queue.filter(r => r.state === tab && (r.order_ids ?? [r.order_id]).some(id => id.includes(query)));
  if (tab !== "pending" || step === "all") return rows;
  const matches = a => step === "mine" ? a.eligible : step === "second" ? a.done > 0 : a.done === 0;
  return rows.map(r => ({...r,actions:r.actions.filter(matches)})).filter(r => r.actions.length);
}

export const due = (row,asOf) => Boolean(row.recheck && row.recheck <= asOf);

export function advice(rows, f, asOf, team) {
  if (!rows.length) {
    if (f.search || (f.tab === "pending" && f.step !== "all")) {
      return ["Chưa có kết quả", "Thử xóa mã đơn hoặc đặt lại bộ lọc nhé."];
    }
    if (f.tab === "da_dong") return ["Chưa có ca đã đóng", "Khi đối soát lại và không còn chênh lệch, ca sẽ hiện ở đây."];
    if (f.tab === "dang_theo_doi") return ["Chưa có ca cần theo dõi", "Khi các đề xuất cần xử lý đã đủ người duyệt, mình sẽ nhắc bạn ngày kiểm lại."];
    return ["Đã hết việc chờ duyệt", team ? `Đội ${team} chưa có đề xuất mới trong phiên này.` : "Bạn có thể kiểm tra những ca đã duyệt ở mục Theo dõi."];
  }
  if (f.tab === "da_dong") return ["Đã đối soát xong", `Có ${rows.length} ca không còn chênh lệch. Mở từng ca để xem lại chứng từ nhé.`];
  const urgent = rows.find(r => r.urgent);
  if (urgent) return ["Chú ý hạn khiếu nại", `Đơn ${urgent.order_id} · ${urgent.deadline}.`,urgent];
  if (f.tab === "dang_theo_doi") {
    const first = rows.reduce((a,b) => a.recheck <= b.recheck ? a : b);
    const n = rows.filter(r => due(r,asOf)).length;
    return [n ? `${n} ca đến hạn kiểm lại` : "Mình theo dõi tiếp nhé",
      `Ngày kiểm lại gần nhất là ${date(first.recheck)} cho đơn ${first.order_id}. Duyệt xong vẫn cần đối chiếu xem tiền đã về chưa.`,first];
  }
  const next = rows.find(r => r.actions.some(a => a.eligible));
  if (next) {
    const item = next.actions.find(a => a.eligible);
    return [team ? "Đến lượt đội bạn" : "Đến lượt bạn duyệt",
      `Mình xem đơn ${next.order_id} trước nhé. ${item.label} ${item.amount} đang chờ ${item.done ? "người duyệt thứ hai" : "bước duyệt đầu tiên"}.`,next];
  }
  const row = rows[0];
  const first = row.actions[0];
  const waiting = first.done ? "người duyệt thứ hai" : `đội ${first.team}`;
  return ["Chưa đến lượt bạn", `Đơn ${row.order_id} đang chờ ${waiting}. Bạn có thể xem trước chứng từ của từng đề xuất nhé.`,row];
}
