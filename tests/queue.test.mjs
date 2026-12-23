// node --test tests/queue.test.mjs
import assert from "node:assert/strict";
import test from "node:test";
import {
  deadline, filters, late, locAdvice, orderFor, rowMoney, selectCases, suggestedCase,
} from "../app/welcome/queue-model.js";

function row(id,priority,code,fields={}){
  return {
    priority, order_id:id, order_ids:[id], primary_code:code, primary_name:code,
    is_exception:code!=="IN_TRANSIT", owner_team:"finance", days_overdue:null, aging_bucket:"-",
    exposure_vnd:0, ...fields,
  };
}

const queue = [
  row("A1","P1","DUPLICATE_CAPTURE",{exposure_vnd:-100}),
  row("A2","P2","COD_NOT_REMITTED",{exposure_vnd:800,days_overdue:31,aging_bucket:">30",owner_team:"carrier"}),
  row("A3","P2","COD_NOT_REMITTED",{exposure_vnd:200,days_overdue:43,aging_bucket:">30",owner_team:"carrier"}),
  row("A4","P3","ORDER_MAPPING_ERROR",{order_ids:["A4","A5"]}),
  row("A6","P4","FEE_NOT_ACCRUED"),
  row("A7","P5","IN_TRANSIT",{in_transit_vnd:520,next_check_date:"2026-12-04",aging_bucket:"trong_han"}),
  row("A8","P5","IN_TRANSIT",{in_transit_vnd:300,next_check_date:"2026-12-03",aging_bucket:"trong_han"}),
  row("A9","P6","NONE",{is_exception:false}),
];
const select = state=>selectCases(queue,filters(state)).rows;

test("Giữ thứ tự API, không trộn khoản đang về với ngoại lệ",()=>{
  assert.deepEqual(select(),queue.slice(0,5));
  assert.deepEqual(select({transit:true}),queue.slice(0,7));
  assert.deepEqual(select({age:"overdue"}),queue.slice(1,3));
  assert.equal(rowMoney(queue[0]),"-100 đ");
  assert.equal(rowMoney(queue[1]),"+800 đ");
  assert.equal(rowMoney(queue[4]),"Không lệch tiền");
});

test("Tìm đơn và kết hợp cả bốn bộ lọc, có số lượng từng nhóm",()=>{
  const state = filters({group:"P2",code:"COD_NOT_REMITTED",team:"carrier",age:">30",search:" a2 "});
  const {rows,counts}=selectCases(queue,state);
  assert.deepEqual(rows,[queue[1]]);
  assert.equal(counts.P2,1);
  assert.equal(counts[""],1);
  for(const change of [{group:"P3"},{code:"OTHER"},{team:"finance"},{age:"1-7"},{search:"A4"}]){
    assert.equal(select({...state,...change}).length,0);
  }
  assert.equal(select({age:"-"}).length,3);
});

test("Mở đúng mã đơn thứ hai mà không nhân đôi ca",()=>{
  const result = select({search:"a5"});
  assert.equal(result.length,1);
  assert.equal(orderFor(result[0]," a5 "),"A5");
  assert.match(locAdvice(result,filters({search:"A5"}),{})[1],/A5/);
});

test("Lộc ưu tiên ngày hẹn gần nhất, ngày kiểm tra và số tiền theo đúng từng dòng",()=>{
  const state=filters({group:"P5",transit:true});
  const pending=select(state);
  assert.deepEqual(pending,queue.slice(5,7));
  assert.equal(suggestedCase(pending).order_id,"A8");
  assert.equal(rowMoney(pending[0]),"520 đ");
  assert.match(deadline(pending[0]),/04\/12\/2026/);
  assert.match(locAdvice(pending,state,{})[1],/A8.*03\/12\/2026/);
  assert.equal(filters({...state,transit:false}).group,"");
  assert.equal(filters({code:"IN_TRANSIT"}).code,"");
  assert.equal(select({group:"P5",transit:"false"}).length,5);
});

test("Phân biệt danh sách rỗng, dữ liệu chưa phân loại và lọc không có kết quả",()=>{
  assert.match(locAdvice([],filters(),{})[0],/chưa có việc/);
  assert.match(locAdvice([],filters(),{unclassified_count:2})[1],/2 đơn chưa phân loại/);
  assert.match(locAdvice([],filters({search:"X"}),{})[0],/chưa tìm thấy/);
  assert.match(locAdvice(select(),filters(),{})[0],/khoản của khách/);
  assert.match(locAdvice(select({transit:true}),filters({transit:true}),{})[0],/5 việc.*2 khoản/);
});

test("Ca tranh chấp thẻ hiện hạn khiếu nại tính từ ngày chốt, gồm đúng ngày hạn",()=>{
  const cb = (days_left,level)=>row("C1","P2","CHARGEBACK",
    {exposure_vnd:150,chargeback_deadline:{deadline:"2026-12-02",days_left,level}});
  assert.equal(deadline(cb(0,"soon")),"Hạn khiếu nại hôm nay");
  assert.equal(deadline(cb(1,"soon")),"Còn 1 ngày khiếu nại");
  assert.equal(deadline(cb(-1,"passed")),"Quá hạn khiếu nại 1 ngày");
  assert.ok(late(cb(0,"soon")) && late(cb(-1,"passed")) && !late(cb(9,"ok")));
  assert.equal(deadline(queue[4]),"Chưa có hạn");
  assert.ok(late(queue[1]) && !late(queue[5]));
  // Bộ lọc "Đã quá hạn" gồm cả ca đã qua hạn khiếu nại; sắp hết hạn thì chưa.
  const {rows,counts} = selectCases([cb(-1,"passed"),cb(0,"soon"),cb(9,"ok")],filters({age:"overdue"}));
  assert.deepEqual(rows.map(r=>r.chargeback_deadline.days_left),[-1]);
  assert.equal(counts[""],1);
});
