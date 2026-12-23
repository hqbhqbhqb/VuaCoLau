import test from "node:test";
import assert from "node:assert/strict";
import {guidance,money,stages,summary} from "../app/welcome/detail-model.js";
import {proposals,readable} from "../app/welcome/detail-actions.js";

const blank = {
  order:{order_id:"ORD-1"},payments:[],shipments:[],settlement_lines:[],
  bank_lines:[],bank_candidates:[],books:null,
};

test("phân biệt chưa có dữ liệu, giữ thừa, cần đòi và tiền trong hạn",()=>{
  assert.equal(money(null),"—");
  assert.equal(stages(blank)[0].value,"—");
  assert.equal(stages(blank)[3].records.length,0);
  assert.deepEqual(summary({exposure_vnd:-922807}),["Giữ thừa",money(922807),"refund"]);
  assert.deepEqual(summary({exposure_vnd:418460}),["Cần đòi",money(418460),"claim"]);
  const transit={primary_code:"IN_TRANSIT",in_transit_vnd:120990,exposure_vnd:0};
  assert.deepEqual(summary(transit),["Đang về",money(120990),"wait"]);
  assert.match(guidance({case:transit,path:blank}),/vẫn trong hạn/);
});

test("báo có của cả kỳ khác tiền về theo đơn, giao dịch lỗi không cộng vào tiền thu",()=>{
  const path={...blank,payments:[
    {status:"success",amount_vnd:120000},{status:"failed",amount_vnd:50000}],
    settlement_lines:[{amount_vnd:120000},{amount_vnd:-3000}],
    bank_lines:[{amount_vnd:620000}],received_vnd:117000};
  const [,payment,settlement,bank]=stages(path);
  assert.equal(payment.value,money(120000));
  assert.equal(settlement.value,money(117000));
  assert.equal(bank.value,money(117000));
  assert.equal(bank.records[0][1],money(620000));
});

test("chuyển khoản ứng viên cần đối chiếu, không ghi nhận tiền đã về",()=>{
  const path={...blank,bank_candidates:[{amount_vnd:178000,statement_line_id:"BNK-000234",shared:true}],
    transfer_window:{start:"2026-10-19",end:"2026-10-22"}};
  const bank=stages(path,"TRANSFER_UNMATCHED")[3];
  assert.ok(bank.attention);
  assert.equal(bank.value,"");
  assert.match(bank.records[0].join(" "),/BNK-000234.*đơn khác.*19\/10\/2026.*22\/10\/2026/);
});

test("Lộc chỉ giải thích phí khi số tiền khớp và ưu tiên ca thiếu chứng từ",()=>{
  const view={case:{primary_code:"DUPLICATE_CAPTURE",exposure_vnd:-922807},
    actions:[{type:"refund",amount_vnd:931000,status:"proposed"}],
    path:{payments:Array(2).fill({status:"success",amount_vnd:931000,fee_vnd:8193})},
    tip:"Cần thêm chứng từ"};
  assert.match(guidance(view),/931\.000.*8\.193.*922\.807/);
  view.case.exposure_vnd=-931000;
  assert.doesNotMatch(guidance(view),/8\.193/);
  view.case.needs_review=true;
  assert.equal(guidance(view),view.tip);
});

test("chứng từ COD cho biết thời hạn và mã vận đơn",()=>{
  const path={...blank,shipments:[{shipment_id:"SHP-000003",carrier:"J&T",
    cod_amount_vnd:436000,expected_remit_date:"2026-09-14",tracking_no:"JNT123"}]};
  const cod=stages(path,"COD_NOT_REMITTED")[1];
  assert.ok(cod.attention);
  assert.match(cod.records[0].join(" "),/SHP-000003.*14\/09\/2026.*Chưa ghi nhận/);
});

test("giữ cụm ngày và tiền nguyên vẹn, không ghép chữ đ của từ đến",()=>{
  const html=readable("BNK-000234 từ 19/10/2026 đến 22/10/2026 · 178.000 đ <b>");
  assert.match(html,/19\/10\/2026<\/span> đến /);
  assert.match(html,/178.000 đ<\/span> &lt;b&gt;/);
  assert.doesNotMatch(html,/<b>/);
});

test("không có phiếu duyệt khi chỉ đọc hoặc đã hoàn tất",()=>{
  const a={type:"refund",status:"proposed",required_approvals:1,done:0,team:"Đội",
    names:[],history:[],makers:[],journal_lines:[],draft_text:"<script>",recipient:"Shop"};
  const html=()=>proposals({actions:[a]});
  assert.doesNotMatch(html(),/<form|<script>/);
  a.names.push("A");
  assert.match(html(),/<form/);
  a.status="ready_manual";
  assert.doesNotMatch(html(),/<form/);
  assert.match(html(),/thủ công/);
});
