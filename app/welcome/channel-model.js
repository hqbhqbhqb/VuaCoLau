import {value} from "./guide.js";

export const columns = {
  order_count:"Số đơn", order_share:"Tỷ trọng", effective_fee_pct:"Phí hiệu dụng",
  settlement_speed_days:"Về tiền", exception_rate:"Tỷ lệ lỗi",
};
export const actions = {add:"Bổ sung", keep:"Giữ", switch:"Thay đổi", drop:"Loại bỏ"};
export const nameOf = code => ({
  POS:"POS",WEB:"Website",SFOOD:"ShopeeFood",SHOPEE:"Shopee",GRAB:"Grab",
  LAZADA:"Lazada",TIKTOK:"TikTok",
})[code] ?? code;

export function sortedRows(channels, key, desc) {
  return Object.entries(channels).sort(([a,x],[b,y])=>{
    const left=x[key]?.value, right=y[key]?.value;
    // Luôn để các kênh chưa có dữ liệu ở cuối bảng.
    if (left == null || right == null) return Number(left == null)-Number(right == null);
    return (desc ? right-left : left-right) || a.localeCompare(b);
  });
}

function highest(channels,key) {
  const rows = sortedRows(channels,key,true);
  const metric = rows[0]?.[1][key];
  if (metric?.value == null) return null;
  const names = rows.filter(([,m])=>m[key].value === metric.value).map(([code])=>nameOf(code));
  return {name:names.join(" và "), label:value(metric), number:metric.value,
    numerator:metric.numerator, denominator:metric.denominator, tied:names.length>1};
}

export function explain(topic,channels,advice,selected) {
  if(topic==="bank" || topic==="ideas"){
    if(advice.state==="error") return "Mình chưa tải được gợi ý. Bạn vẫn xem được hiệu quả thực tế của từng kênh nhé.";
    const bank = topic==="bank";
    const item = selected ?? advice.items.find(r=>!bank || r.vpbank_option);
    if(!item) return bank ? "Mình chưa có phương án VPBank để so sánh cho cửa hàng này." :
      "Hiện chưa có gợi ý cho cửa hàng này. Mình cùng xem lại bảng hiệu quả nhé!";
    const example = advice.state==="sample";
    if(bank) return (example?"Mình lấy ví dụ với ":"Mình cùng xem ") + item.vpbank_option.service +
      " nhé. Hãy xem điều kiện áp dụng trước khi so chi phí với cách bạn đang dùng.";
    if(example) return "Đây là ví dụ để bạn tham khảo cách so sánh thôi nhé. Mình chưa có đề xuất riêng cho cửa hàng của bạn.";
    return "Mình xếp các gợi ý theo thứ tự ưu tiên. Cùng xem lý do cho phương án “"+item.channel+"” trước nhé!";
  }
  if(topic==="fees"){
    const fee = highest(channels,"effective_fee_pct");
    if(!fee) return "Chưa đủ dữ liệu quyết toán để so phí. Mình sẽ cần thêm số liệu phí và doanh số đã quyết toán.";
    return `${fee.name} ${fee.tied?"cùng ":""}có mức phí hiệu dụng ${fee.label}. Phí này gồm cả hoa hồng, nên mình cần tách khoản đó trước khi so với phí ngân hàng nhé.`;
  }
  const top = highest(channels,"order_share");
  if(!top) return "Mình chưa có đủ dữ liệu đơn hàng để tính tỷ trọng theo kênh.";
  const errors = highest(channels,"exception_rate");
  if(errors?.number>0 && top.name===errors.name && !top.tied && top.numerator!=null){
    return `Trong ${top.denominator} đơn của bạn, ${top.numerator} đơn đến từ ${top.name}. Có ${errors.numerator} đơn trên kênh này cần kiểm tra. Mình cùng xem nhé!`;
  }
  const detail = errors?.number>0 ? `${errors.name} ${errors.tied?"cùng ":""}có ${errors.label} đơn gặp ngoại lệ. Mình xem kỹ nhóm này nhé!` :
    "Bạn muốn xem chi phí hay phương án thanh toán trước?";
  return `${top.name} ${top.tied?"mỗi kênh ":""}chiếm ${top.label} số đơn. ${detail}`;
}
