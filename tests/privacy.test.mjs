import test from "node:test";
import assert from "node:assert/strict";
import {guidance,selectEvents,transition} from "../app/welcome/privacy-model.js";

const events=[
  {event:"consent_revoked",actor:"B",ts:"2026-12-04T11:00:00+07:00"},
  {event:"approve",actor:"B",case:"CASE-X",order:"ORD-X",ts:"2026-12-03T23:59:59+07:00"},
  {event:"consent_granted",actor:"A",ts:"2026-12-03T00:00:00+07:00"},
  {event:"reject",actor:"A",case:"CASE-Y",ts:"2026-12-02T23:59:59+07:00"},
];
const filter=props=>selectEvents(events,{query:"",group:"all",...props});

test("Lọc hai đầu ngày theo giờ ghi nhật ký và giữ thứ tự",()=>{
  assert.deepEqual(filter({from:"2026-12-03",to:"2026-12-03"}),events.slice(1,3));
  assert.deepEqual(filter({from:"2026-12-04",to:"2026-12-03"}),[]);
});
test("Tra cứu kết hợp theo ca, người, hành động và khoảng ngày",()=>{
  assert.deepEqual(filter({query:"  case-x ",actor:"B",event:"approve",from:"2026-12-03"}),[events[1]]);
  assert.deepEqual(filter({query:"ord-x"}),[events[1]]);
  assert.deepEqual(filter({query:"CASE",actor:"A",event:"approve"}),[]);
  assert.deepEqual(filter({group:"sharing"}),[events[0],events[2]]);
  assert.deepEqual(filter({group:"approvals"}),[events[1],events[3]]);
});
test("Trạng thái thực, hành động thủ công và lời giải thích quyền",()=>{
  assert.match(transition(events[0]),/Đã thu hồi/);
  assert.match(transition({before:"approved_1",after:"ready_manual"}),/thủ công/);
  assert.match(guidance({owner:false}),/kế toán/);
  assert.match(guidance({owner:true,current:{active:false}}),/thu hồi/);
  assert.match(guidance({owner:true,current:{active:true}}),/đã cấp quyền/);
  assert.match(guidance({owner:true,package:{}}),/chưa gửi/);
});
