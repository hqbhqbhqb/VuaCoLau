const number = new Intl.NumberFormat("vi-VN",{maximumFractionDigits:2});
export const amount = n => number.format(n) + " đ";
export const date = iso => iso.split("-").reverse().join("/");
export function value(metric) {
  if (!metric || metric.status === "missing_data" || metric.value == null) return "Thiếu dữ liệu";
  return number.format(metric.value) + (metric.unit === "%" ? "" : " ") + metric.unit;
}

export const tiles = [
  {id:"customer_money", group:"P1", label:"Tiền của khách", icon:"wallet", hint:"Cần đối chiếu",
    match:r => r.priority === "P1"},
  {id:"at_risk", group:"P2", label:"Tiền có rủi ro", icon:"shield-alert", hint:"Cần theo dõi",
    match:r => r.priority === "P2" && r.exposure_vnd > 0},
  {id:"books_to_fix", group:"P4", label:"Sổ cần sửa", icon:"book-open", hint:"Cần điều chỉnh sổ",
    match:r => r.priority === "P4"},
  {id:"in_transit", group:"P5", label:"Đang về", icon:"clock-3", hint:"Trong hạn",
    match:r => r.primary_code === "IN_TRANSIT"},
];

const friendlyNames = {
  COD_NOT_REMITTED:"Hãng vận chuyển chưa chuyển tiền thu hộ",
  DUPLICATE_CAPTURE:"Khách bị trừ tiền hai lần",
  CANCEL_NOT_REFUNDED:"Đơn đã hủy, khách chưa được hoàn tiền",
  SETTLEMENT_LATE:"Tiền về trễ hẹn",
  SHIPPING_OMITTED:"Thiếu tiền vận chuyển",
  PAYOUT_NETTING:"Bị trừ tiền phạt dù giao đúng hạn",
  WITHHOLDING_NOT_ACCRUED:"Sổ chưa ghi khoản khấu trừ",
  IN_TRANSIT:"Đang chờ tiền về",
};

// Keep a short, complete title on phones rather than truncating the cause.
export const shortTitles = {
  COD_NOT_REMITTED:"Đã thu COD, chưa chuyển về",
  CANCEL_NOT_REFUNDED:"Đơn hủy chưa hoàn tiền",
  FALSE_PAYMENT_SUCCESS:"POS báo nhận, tiền chưa về",
  PAYOUT_NETTING:"Giao đúng hạn vẫn bị phạt",
  REFUND_NOT_SYNCED:"Hoàn tiền chưa đảo sổ",
  TRANSFER_UNMATCHED:"Báo có chưa gắn đơn",
  STALE_FEE_SCHEDULE:"Đang dùng biểu phí cũ",
  COMMISSION_NOT_ACCRUED:"Chưa ghi hoa hồng sàn",
};
export const reason = row => friendlyNames[row.primary_code] ?? row.primary_name;

function firstTask(row) {
  const id = row.order_id;
  if (row.needs_review) return `Đơn ${id} còn thiếu bằng chứng. Bạn mở đơn xem mình cần bổ sung gì nhé.`;
  switch (row.primary_code) {
    case "COD_NOT_REMITTED":
      return `Mình xem đơn ${id} trước nhé. Hãng đã thu hộ nhưng chưa chuyển tiền về cho bạn.`;
    case "DUPLICATE_CAPTURE":
      return `Khách của đơn ${id} bị trừ tiền hai lần. Mình cùng kiểm tra hai giao dịch trước khi đề xuất hoàn tiền nhé.`;
    case "CANCEL_NOT_REFUNDED":
      return `Đơn ${id} đã hủy mà khách vẫn chưa nhận tiền. Bạn kiểm tra lịch sử hoàn tiền giúp Lộc nhé.`;
    default:
      return `Lộc gợi ý bạn xem đơn ${id} trước. ${reason(row)}.`;
  }
}
const available = m => m?.value != null && m.status !== "missing_data";
const warning = bank => bank.aml_flags.value ?
  ` Có ${value(bank.aml_flags)} sao kê là tiền chủ shop tự nạp, Lộc không tính vào doanh thu nhé.` : "";

export function guidance({summary:s,kpis:k,queue},topic) {
  const first = s.top_actions[0];
  const unknown = s.unclassified_count ? ` Còn ${s.unclassified_count} đơn chưa phân loại.` : "";
  const exceptions = queue.filter(r=>r.is_exception);
  if (topic === "risk") {
    const title = s.at_risk_count ? `Có ${amount(s.at_risk_vnd)} cần theo dõi` :
      s.customer_money_count ? "Mình kiểm tra tiền của khách trước nhé" : "Lộc chưa thấy khoản nào có nguy cơ hụt";
    const excess = s.customer_money_count ? `Shop đang giữ thừa ${amount(s.customer_money_vnd)} của khách. ` : "";
    const worst = exceptions.filter(r=>r.days_overdue>0)
      .reduce((a,b)=>!a || b.days_overdue>a.days_overdue ? b : a,null);
    return [title,excess + (worst ? `Đơn chờ lâu nhất là ${worst.order_id}, đã quá hạn ${worst.days_overdue} ngày.` :
      "Lộc chưa thấy đơn nào quá hạn.") + warning(k.bank) + unknown];
  }
  if (topic === "money" || !first) {
    const title = !s.order_count ? "Chưa có đơn nào để mình đối soát" :
      !first && s.unclassified_count ? `Còn ${s.unclassified_count} đơn chưa phân loại` :
      !first ? "Hôm nay chưa có đơn nào cần bạn xử lý" : "Cùng Lộc xem tiền về nhé!";
    const sales = k.overall.settled_sales_vnd, credits = k.bank.sales_credits_vnd;
    const text = [
      available(sales) ? `Doanh số đã quyết toán là ${value(sales)}.` : "Lộc chưa có số liệu quyết toán.",
      available(credits) ? `Lộc đã khớp được ${value(credits)} trên sao kê.` : "Lộc chưa có sao kê để kiểm tra tiền về.",
      s.in_transit_vnd ? `Còn ${amount(s.in_transit_vnd)} đang về.` : "",
    ].filter(Boolean).join(" ");
    return [title, text + warning(k.bank) + (first ? unknown : "")];
  }
  return [`Hôm nay mình có ${exceptions.length} việc cần xem`, firstTask(first) + unknown];
}

// Commentary only describes metrics from the scoped snapshot. Never infer a loss
// by subtracting bank credits from sales, or count an unavailable metric as zero.
export function reportNotes({overall:o,bank:b}) {
  const credits = b.sales_credits_vnd;
  const cash = !available(credits) ? "Lộc chưa có sao kê để xác nhận tiền về. Mình cần thêm sao kê của kỳ này nhé." :
    `Lộc đã khớp ${value(credits)} với các kỳ quyết toán.` +
    (b.owner_capital_vnd.value ? ` Khoản vốn góp ${value(b.owner_capital_vnd)} được tính riêng nhé.` :
      b.interest_vnd.value ? ` Lộc đã tách ${value(b.interest_vnd)} tiền lãi khỏi doanh thu bán hàng.` : warning(b));
  const buckets = [">30","8-30","1-7"];
  const overdue = buckets.find(key=>o.ageing[key]?.value>0);
  const ages = {">30":"hơn 30 ngày","8-30":"từ 8 đến 30 ngày","1-7":"từ 1 đến 7 ngày"};
  const age = overdue ? `Có ${value(o.ageing[overdue])} đã quá hạn ${ages[overdue]}. Mình xem nhóm này trước nhé.` :
    buckets.some(key=>!available(o.ageing[key])) ? "Lộc còn thiếu dữ liệu để biết đơn nào quá hạn." :
    o.ageing["-"]?.value ? `Chưa thấy ca nào trễ hạn. Mình còn ${value(o.ageing["-"])} chưa có ngày hẹn để kiểm tra.` :
    "Lộc chưa thấy ca nào quá hạn. Mình cứ theo dõi đến ngày hẹn nhé.";
  const rate = o.match_rate;
  const channels = available(rate) && rate.denominator>0 && rate.numerator!=null ?
    `Trong ${rate.denominator} đơn đến hạn, Lộc đã khớp được ${rate.numerator} đơn (${value(rate)}). Mình xem kênh nào còn đơn cần xử lý nhé.` :
    "Lộc chưa đủ dữ liệu để tính tỷ lệ khớp. Chọn ô thiếu dữ liệu để xem lý do nhé.";
  const fees = available(o.fees_vnd) ?
    `Phí và hoa hồng là ${value(o.fees_vnd)}.` +
      (o.penalty_count.value ? ` Khoản phạt ${value(o.penalties_vnd)} đã nằm trong khấu trừ, mình đừng cộng lần nữa nhé.` :
      available(o.effective_fee_pct) ? ` Khoản này chiếm ${value(o.effective_fee_pct)} doanh số đã quyết toán.` : "") :
    "Lộc chưa có đủ số liệu quyết toán để tính phí. Mình cần kiểm tra lại khi có bảng quyết toán nhé.";
  return {cash,age,channels,fees};
}

// EXT-05: each line explains one bank-facing signal. Review items ask for an explanation, never accuse.
const bankLines = [
  ["refunds","Tỷ lệ hoàn tiền","Số lần shop hoàn tiền cho khách so với số đơn đã thu tiền.","phiếu hoàn tiền"],
  ["chargebacks","Tiền bị trừ vì khách khiếu nại thẻ","Ngân hàng trừ lại tiền khi khách khiếu nại giao dịch thẻ.","dòng sao kê"],
  ["unmatched_payments","Thanh toán không khớp đơn","Tiền khách trả qua cổng thanh toán đang bị gắn sang đơn khác.","giao dịch"],
  ["owner_topups","Tiền chủ shop tự nạp","Tiền từ tài khoản của chính chủ shop, không tính là doanh thu bán hàng.","dòng sao kê"],
  ["unknown_credits","Tiền vào không rõ nguồn","Tiền vào chưa gắn được với đơn nào, cần chủ shop giải thích.","dòng sao kê"],
];
const reviewed = ["owner_topups","unknown_credits"];
export function bankCard({signals,consent_active}) {
  const lines = bankLines.map(([key,label,note,noun])=>{
    const m = signals[key];
    const money = m.amount_vnd && available(m) ? " · " + amount(m.amount_vnd) : "";
    return {key,label,note,value:value(m)+money,formula:m.formula,
      source:`Từ ${m.records} ${noun}`,review:reviewed.includes(key) && m.records>0};
  });
  const consent = consent_active ?
    "Bạn đã đồng ý chia sẻ doanh thu đã xác minh. Các số dưới đây không nằm trong gói đó." :
    "Ngân hàng chưa nhận các số này. Khi bạn đồng ý ở trang Quyền chia sẻ, ngân hàng chỉ thấy doanh thu đã xác minh.";
  return {lines,consent};
}
