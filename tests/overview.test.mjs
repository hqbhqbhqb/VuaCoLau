// node --test tests/overview.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import {bankCard, guidance, reportNotes, tiles, value} from "../app/welcome/guide.js";

const metric = value => ({value, unit:"đ", status:value == null ? "missing_data" : "available"});
function sample(){
  return {
    summary:{order_count:4,as_of:"2026-12-02",in_transit_vnd:30000,top_actions:[]},
    queue:[{primary_code:"IN_TRANSIT",is_exception:false,days_overdue:0}],
    kpis:{
      overall:{settled_sales_vnd:metric(100000)},
      bank:{sales_credits_vnd:metric(95000),aml_flags:{value:0,unit:"dòng"}},
    },
  };
}

test("Không có ngoại lệ thì Lộc báo cáo dòng tiền, tách riêng khoản đang về",()=>{
  const [title,text] = guidance(sample(),"today");
  assert.match(title,/chưa có đơn nào cần bạn xử lý/);
  for(const expected of ["100.000 đ","95.000 đ","30.000 đ"]) assert.ok(text.includes(expected));
});

test("Thiếu sao kê khác với đã nhận 0 đồng, chưa phân loại khác với đã khớp",()=>{
  const data = sample();
  data.kpis.bank.sales_credits_vnd=metric(null);
  data.summary.unclassified_count=2;
  const [title,text] = guidance(data,"money");
  assert.match(title,/chưa phân loại/);
  assert.match(text,/chưa có sao kê/);
  assert.equal(value(metric(null)),"Thiếu dữ liệu");
  assert.equal(value(metric(0)),"0 đ");
});

test("Phân biệt ưu tiên xử lý và số ngày quá hạn, nhắc tiền chủ shop tự nạp",()=>{
  const data = sample();
  data.kpis.bank.aml_flags.value=1;
  data.queue.push(
    {is_exception:true,priority:"P1",order_id:"A",primary_name:"Thu trùng",primary_code:"DUPLICATE_CAPTURE"},
    {is_exception:true,priority:"P2",order_id:"B",days_overdue:70,exposure_vnd:40000},
  );
  data.summary.top_actions=data.queue.slice(1);
  Object.assign(data.summary,{at_risk_count:1,at_risk_vnd:40000});
  assert.match(guidance(data,"today")[1],/đơn A bị trừ tiền hai lần/);
  const [title,advice]=guidance(data,"risk");
  assert.match(title,/40.000 đ/);
  assert.match(advice,/B, đã quá hạn 70 ngày/);
  assert.match(advice,/1 dòng sao kê là tiền chủ shop tự nạp/);
  assert.doesNotMatch(advice,/AML/);
  assert.deepEqual(tiles.map(t=>data.queue.filter(t.match).length),[1,1,0,1]);
});

function report(){
  const {bank,overall}=sample().kpis;
  bank.owner_capital_vnd=metric(500000);
  overall.ageing=Object.fromEntries(["trong_han","1-7","8-30",">30","-"].map(
    key=>[key,{unit:"ca",value:key===">30"?2:1}]
  ));
  overall.match_rate={unit:"%",value:75,numerator:3,denominator:4};
  overall.fees_vnd=metric(5000);
  overall.effective_fee_pct={unit:"%",value:5};
  overall.penalty_count={unit:"dòng",value:0};
  return {bank,overall};
}

test("Lộc giải thích đúng nhóm tuổi nợ lâu nhất, mẫu số và tiền tách riêng",()=>{
  const notes=reportNotes(report());
  assert.match(notes.cash,/95.000 đ.*vốn góp 500.000 đ/);
  assert.match(notes.age,/2 ca.*hơn 30 ngày/);
  assert.match(notes.channels,/4 đơn đến hạn.*3 đơn.*75%/);
  assert.match(notes.fees,/5.000 đ.*5%/);
});

test("Phạt đã nằm trong khấu trừ và không tính thêm một lần",()=>{
  const data=report();
  data.overall.penalty_count.value=1;
  data.overall.penalties_vnd=metric(15000);
  assert.match(reportNotes(data).fees,/15.000 đ.*đã nằm trong khấu trừ/);
});

test("Thiếu số liệu không biến thành kết luận không mất phí hoặc không quá hạn",()=>{
  const data=report();
  data.bank.sales_credits_vnd=metric(null);
  data.overall.match_rate=metric(null);
  data.overall.ageing={">30":metric(null)};
  data.overall.fees_vnd=metric(null);
  for(const note of Object.values(reportNotes(data))){
    assert.match(note,/chưa|thiếu/);
    assert.doesNotMatch(note,/0 đ|NaN|undefined/);
  }
});

test("Thẻ ngân hàng: chưa đồng ý thì ngân hàng chưa nhận, tiền lạ chỉ là việc cần xem",()=>{
  const line = (v,records,extra={}) => ({...metric(v),records,formula:"công thức",...extra});
  const data = {consent_active:false,signals:{
    refunds:line(20,1,{unit:"%",amount_vnd:50000}),
    chargebacks:line(150000,1),
    unmatched_payments:line(0,0),
    owner_topups:line(5000000,1),
    unknown_credits:line(null,0),
  }};
  const card = bankCard(data);
  assert.match(card.consent,/chưa nhận.*Quyền chia sẻ/);
  assert.equal(card.lines[0].value,"20% · 50.000 đ");
  assert.equal(card.lines[1].source,"Từ 1 dòng sao kê");
  assert.equal(card.lines[4].value,"Thiếu dữ liệu");
  assert.deepEqual(card.lines.filter(l=>l.review).map(l=>l.key),["owner_topups"]);
  for(const l of card.lines) assert.doesNotMatch(l.label+l.note,/rửa tiền|gian lận|AML/i);
  assert.match(bankCard({...data,consent_active:true}).consent,/đã đồng ý/);
});
