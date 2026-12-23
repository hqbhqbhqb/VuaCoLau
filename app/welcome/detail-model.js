import {amount, date} from "./guide.js";

export const money = n => n == null ? "—" : amount(n).replace(" đ"," đ");
export const day = iso => iso ? date(iso.slice(0,10)) : "—";
const time = iso => iso ? [day(iso),iso.slice(11,19)].filter(Boolean).join(" · ") : "—";
const status = {
  success:"Thành công",pending:"Đang chờ",failed:"Thất bại",cancelled:"Đã hủy",
  in_transit:"Đang giao",collected_by_carrier:"Hãng vận chuyển đã thu",held:"Đang bị giữ",partial:"Thu một phần",
  delivered:"Đã giao",refunded:"Đã hoàn",returned:"Đã trả hàng",completed:"Hoàn tất",
  sale:"Thu tiền",fee:"Phí",refund:"Hoàn tiền",commission:"Hoa hồng",
  payment_fee:"Phí thanh toán",shipping_fee:"Phí vận chuyển",platform_subsidy:"Sàn trợ giá",
  withholding:"Khấu trừ thuế",penalty:"Tiền phạt",adjustment:"Điều chỉnh"
};
const label = code => status[code] || code;
const sum = lines => money(lines.reduce((total,r)=>total+r.amount_vnd,0));
const issueStage = {
  DUPLICATE_CAPTURE:1, FALSE_PAYMENT_SUCCESS:1, PARTIAL_PAYMENT:1, CASH_DRAWER_SHORT:1,
  FEE_OVERCHARGE:2, SHIPPING_OMITTED:2, PAYOUT_NETTING:2, PROVIDER_HOLD:2,
  COD_NOT_REMITTED:1, SETTLEMENT_LATE:3, TRANSFER_UNMATCHED:3, CHARGEBACK:3,
  REFUND_NOT_SYNCED:4, ORDER_MAPPING_ERROR:4, COMMISSION_NOT_ACCRUED:4,
  FEE_NOT_ACCRUED:4, WITHHOLDING_NOT_ACCRUED:4, PLATFORM_SUBSIDY_MISSING:4
};

// A settlement may cover several orders. Show statement amounts separately
// from the net received for this order, without adding them to exposure.
export function stages(path,code) {
  const {order,payments,shipments,settlement_lines:lines,bank_lines:bank,
    bank_candidates:candidates,transfer_window:window,books} = path;
  const successful = payments.filter(p=>p.status==="success");
  const collection = shipments.length ? shipments.map(s=>[
    s.carrier, money(s.cod_amount_vnd), s.shipment_id,"Vận đơn "+s.tracking_no,
    s.delivered_at ? "Giao "+day(s.delivered_at) : "Chưa giao", "Phí hãng "+money(s.carrier_fee_vnd),
    s.expected_remit_date && "Hẹn chuyển "+day(s.expected_remit_date),
    s.remitted_at ? "Đã nộp "+day(s.remitted_at) : "Chưa ghi nhận tiền về"
  ]) : payments.map(p=>[
    p.provider+" · "+label(p.status), money(p.amount_vnd), p.payment_id, p.provider_txn_id,
    time(p.time), "Phí "+money(p.fee_vnd)
  ]);
  const stages = [
    ["store","Đơn hàng",money(order.customer_payable_vnd),"Khách phải trả",
      [[order.order_id,order.channel_code,"Đặt "+time(order.order_time),label(order.fulfillment_status)]]],
    ["wallet",shipments.length ? "Thu hộ COD" : "Thu tiền",
      shipments.length ? (shipments.length===1 ? money(shipments[0].cod_amount_vnd) : "") :
        (successful.length ? sum(successful) : ""),
      shipments.length ? shipments.length+" vận đơn" :
        payments.length ? successful.length+" / "+payments.length+" giao dịch thành công" : "Chưa có giao dịch",
      collection],
    ["calculator","Quyết toán",lines.length ? sum(lines) : "",
      lines.length ? lines.length+" dòng quyết toán" : "Chưa có quyết toán",
      lines.map(r=>[label(r.line_type),money(r.amount_vnd),r.settlement_id,r.line_id,day(r.settlement_date)])],
    ["landmark","Sao kê",bank.length ? money(path.received_vnd) : "",
      bank.length ? "Đã về theo đơn" : candidates.length ? candidates.length+" báo có cần đối chiếu" : "Chưa có báo có",
      bank.length ? bank.map(r=>["Báo có cả kỳ",money(r.amount_vnd),r.statement_line_id,r.settlement_id,day(r.booking_date)]) :
        candidates.map(r=>["Chưa gắn đơn",money(r.amount_vnd),r.statement_line_id,day(r.booking_date),
          r.shared && "Cũng khớp đơn khác",
          window && "Cùng cửa hàng, đúng số tiền, từ "+day(window.start)+" đến "+day(window.end)])],
    ["book-open","Sổ kế toán",books ? money(books.open_ar_vnd) : "",
      books ? "Công nợ còn mở" : "Chưa có sổ phải thu",books ? [
        ["Đã ghi ngân hàng",money(books.bank_booked_vnd),...books.journal_ids],
        ["Đã ghi phí",money(books.fee_booked_vnd)]
      ] : []]
  ];
  return stages.map(([icon,title,value,note,records],index)=>({
    icon,title,value,note,records,attention:index===issueStage[code]
  }));
}

export function summary(c) {
  if (c.primary_code==="IN_TRANSIT") return ["Đang về",money(c.in_transit_vnd),"wait"];
  const delta=c.exposure_vnd;
  if (delta<0) return ["Giữ thừa",money(-delta),"refund"];
  if (delta>0) return ["Cần đòi",money(delta),"claim"];
  return ["Chênh lệch",money(delta),"neutral"];
}

export function guidance(view) {
  const {case:c,path,tip,actions}=view;
  if (!c) return "Mình chưa phân loại được đơn này. Bạn kiểm tra các chứng từ bên dưới nhé.";
  if (c.needs_review) return tip;
  if (view.deadline && ["soon","passed"].includes(view.deadline_level)) {
    return "Mình kiểm tra hạn khiếu nại và chứng từ giao hàng trước nhé.";
  }
  if (c.follow_up?.state==="da_dong") return "Đơn đã khớp rồi. Bạn có thể xem lại các quyết định trong nhật ký nhé.";
  if (c.follow_up) return "Đã đủ người duyệt. Mình kiểm tra lại tiền về vào ngày "+day(c.follow_up.recheck_date)+" nhé.";
  if (c.primary_code==="IN_TRANSIT") {
    const next=c.next_check_date || path.grace_end_date;
    return `Khoản ${money(c.in_transit_vnd)} vẫn trong hạn. Mình xem lại sao kê${next ? " vào ngày "+day(next) : ""} nhé.`;
  }
  if (c.primary_code==="DUPLICATE_CAPTURE") {
    const refund=actions.find(a=>a.type==="refund" && a.status!=="rejected");
    const hits=path.payments.filter(p=>p.status==="success");
    if (refund && hits.length===2 && hits.every(p=>p.amount_vnd===refund.amount_vnd)) {
      const fee=hits[1].fee_vnd;
      if (fee>0 && c.exposure_vnd<0 && refund.amount_vnd-fee===-c.exposure_vnd) {
        return `Khách bị thu thêm ${money(refund.amount_vnd)}. Trừ phí ${money(fee)}, shop đang giữ thừa ${money(-c.exposure_vnd)}. Mình so hai mã giao dịch nhé.`;
      }
      return `Khách bị thu hai lần, mỗi lần ${money(refund.amount_vnd)}. Mình so mã và giờ giao dịch trước khi hoàn nhé.`;
    }
  }
  return tip || (c.is_exception ? "Mình cùng xem chứng từ trước khi xử lý nhé." : "Đơn này đã khớp. Mình cùng xem lại dòng tiền nhé.");
}
