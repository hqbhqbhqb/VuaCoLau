import test from "node:test";
import assert from "node:assert/strict";
import {sortedRows, explain, actions} from "../app/welcome/channel-model.js";

const pct = value=>({value,unit:"%",status:value==null?"missing_data":"available"});
const channels = {
  WEB:{order_share:pct(60), exception_rate:pct(8), effective_fee_pct:pct(null)},
  POS:{order_share:pct(40), exception_rate:pct(0), effective_fee_pct:pct(1.25)},
};
const sample = {state:"sample",items:[
  {channel:"Website",vpbank_option:{service:"MerchantQR"}},
  {channel:"POS",vpbank_option:{service:"SoftPOS"}},
]};

test("Thứ tự kênh và nhãn không phụ thuộc thứ tự đầu vào",()=>{
  assert.deepEqual(sortedRows(channels,"order_share",false).map(([k])=>k),["POS","WEB"]);
  for (const desc of [false,true]){
    assert.equal(sortedRows(channels,"effective_fee_pct",desc).at(-1)[0],"WEB");
  }
  assert.deepEqual(Object.values(actions).sort(),["Bổ sung","Giữ","Loại bỏ","Thay đổi"].sort());
});

test("Lộc dẫn số liệu thực và không suy luận từ dữ liệu thiếu",()=>{
  assert.match(explain("table",channels,sample),/Website.*8%/);
  const real={WEB:{order_share:{...pct(60),numerator:30,denominator:50},
    exception_rate:{...pct(10),numerator:3,denominator:30}}};
  assert.match(explain("table",real,sample),/50 đơn.*30 đơn.*Website.*3 đơn/);
  assert.match(explain("fees",channels,sample),/POS.*1,25%/);
  assert.match(explain("fees",{WEB:channels.WEB},sample),/Chưa đủ/);
  assert.match(explain("table",{},sample),/chưa có đủ/);
});

test("Lộc giải thích đúng phương án đang mở và phân biệt ví dụ với tư vấn thật",()=>{
  assert.match(explain("bank",channels,sample),/ví dụ.*MerchantQR/);
  assert.match(explain("bank",channels,sample,sample.items[1]),/ví dụ.*SoftPOS/);
  assert.doesNotMatch(explain("bank",channels,{...sample,state:"live"}),/ví dụ/);
  assert.match(explain("ideas",channels,{state:"error",items:[]}),/chưa tải/);
  assert.match(explain("bank",channels,{state:"live",items:[]}),/chưa có phương án/);
});
