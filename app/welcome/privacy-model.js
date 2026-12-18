export const activities = {
  approve:"Đã duyệt đề xuất", reject:"Đã từ chối đề xuất", draft_edited:"Đã chỉnh sửa bản nháp",
  action_reset:"Đã đặt lại đề xuất", action_withdrawn:"Đã rút đề xuất",
  consent_granted:"Đã cấp quyền chia sẻ", consent_revoked:"Đã thu hồi quyền chia sẻ",
  verified_revenue_shared:"Đã chuẩn bị bản tóm tắt",
};
export const isSharing = row=>["consent_granted","consent_revoked","verified_revenue_shared"].includes(row.event);
export function selectEvents(events,filters) {
  const {group,actor,event,from,to}=filters;
  const query=filters.query.trim().toUpperCase();
  return events.filter(r=>{
    const day=r.ts.slice(0,10);
    return (!query || r.case?.toUpperCase().includes(query) || r.order?.toUpperCase().includes(query))
      && (!actor || r.actor===actor) && (!event || r.event===event)
      && (!from || day>=from) && (!to || day<=to)
      && (group==="all" || (group==="sharing" ? isSharing(r) : ["approve","reject"].includes(r.event)));
  });
}
export function transition(r) {
  const names={proposed:"Chờ duyệt", approved_1:"Đã duyệt lần một", ready_manual:"Sẵn sàng xử lý thủ công",
    rejected:"Đã từ chối", withdrawn:"Đã rút"};
  if(r.event==="consent_granted") return "Chưa cấp quyền → Đã cấp quyền";
  if(r.event==="consent_revoked") return "Đã cấp quyền → Đã thu hồi";
  if(r.event==="verified_revenue_shared") return "Quyền còn hiệu lực · Chỉ xem bản tổng hợp cục bộ";
  return [r.before,r.after].map(x=>names[x] || x || "Chưa ghi nhận").join(" → ");
}
export const answers = [
  ["book-open","Dữ liệu nào?", "Chỉ các đơn đã đối soát khớp từ đầu đến cuối mới được tính. Tiền đang về, vốn góp và lãi tiền gửi đều được loại ra."],
  ["landmark","Dùng để làm gì?", "Ngân hàng có thể tham khảo doanh thu đã xác minh để đánh giá hạn mức. Đây là mô phỏng, ứng dụng không gửi hồ sơ hay cấp tín dụng."],
  ["users","Ai được xem?", "Khi có quyền, RM ngân hàng chỉ xem được số liệu tổng hợp của cửa hàng này. RM không xem được đơn hàng hay nhật ký."],
  ["rotate-ccw","Cách thu hồi?", "Chủ shop chọn “Thu hồi quyền” rồi xác nhận. Yêu cầu mới sẽ bị chặn ngay. Tệp đã tải xuống vẫn còn trên thiết bị của người tải."],
];
export function guidance({owner,current,package:summary}) {
  if(!owner) return "Bạn đang xem với vai trò kế toán. Chỉ chủ shop mới có thể thay đổi quyền và chuẩn bị bản tóm tắt.";
  if(summary) return "Bản tóm tắt đã sẵn sàng. Bạn có thể tải về để xem trên máy. Mình chưa gửi dữ liệu đi đâu cả.";
  if(current?.active) return "Bạn đã cấp quyền cho cửa hàng này. Mình có thể giúp bạn xem những gì có trong bản tóm tắt trước khi tải về.";
  if(current) return "Bạn đã thu hồi quyền. Ngân hàng sẽ không xem được bản tóm tắt trong các lần truy cập tiếp theo.";
  return "Quyết định là ở bạn. Mình sẽ giúp bạn hiểu rõ dữ liệu nào được sử dụng và ai có thể xem trước khi bạn chọn nhé!";
}
