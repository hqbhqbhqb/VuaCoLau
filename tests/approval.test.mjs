import test from "node:test";
import assert from "node:assert/strict";
import {advice,counts,due,filters,selectCases} from "../app/welcome/approval-model.js";

const today = "2026-12-02";
const first = {done:0,required:1,eligible:false,team:"Vận hành",label:"Hoàn tiền",amount:"120.000 đ"};
const second = {...first,done:1,required:2,eligible:true,label:"Điều chỉnh sổ"};
const row = {state:"pending",order_id:"ORD-01",actions:[first,second]};
const followed = {state:"dang_theo_doi",order_id:"ORD-03",actions:[],recheck:"2026-12-02"};
const closed = {state:"da_dong",order_id:"ORD-04",actions:[],recheck:null};
const queue = [row,{...row,order_id:"ORD-02",actions:[first]},followed,closed];

test("đếm riêng đề xuất và ca, không cộng tiền hoặc gom phiếu của cùng một đơn",()=>{
  assert.deepEqual(counts(queue),{pending:3,dang_theo_doi:1,da_dong:1});
  const visible = selectCases(queue,filters({search:" ord-01 "}));
  assert.deepEqual(visible,[row]);
  assert.deepEqual(visible[0].actions,[first,second]);
  const pair = {...row,order_ids:["ORD-01","ORD-09"]};
  assert.deepEqual(selectCases([pair],filters({search:"ord-09"})),[pair]);
});

test("lọc từng đề xuất, giữ thứ tự ca và kiểm tra quyền thực tế",()=>{
  assert.deepEqual(selectCases(queue,filters({step:"mine"})),[{...row,actions:[second]}]);
  assert.deepEqual(selectCases(queue,filters({step:"first"})).map(r=>r.order_id),["ORD-01","ORD-02"]);
  assert.deepEqual(selectCases(queue,filters({step:"second"}))[0].actions,[second]);
  assert.equal(selectCases([row],filters({step:"mine",search:"ORD-03"})).length,0);
  assert.equal(selectCases([{...row,actions:[{...second,eligible:false}]}],filters({step:"mine"})).length,0);
  assert.equal(row.actions.length,2);
});

test("lọc bước duyệt không loại bỏ ca đã duyệt, bỏ qua tham số lạ",()=>{
  assert.deepEqual(selectCases(queue,filters({tab:"dang_theo_doi",step:"mine"})),[followed]);
  assert.deepEqual(selectCases(queue,filters({tab:"da_dong"})),[closed]);
  assert.deepEqual(filters({tab:"__proto__",step:"bad",search:12}),filters());
});

test("Lộc chỉ gợi ý đúng quyền và trạng thái",()=>{
  const pending = selectCases(queue,filters());
  assert.match(advice(pending,filters(),today)[1],/Điều chỉnh sổ/);
  assert.match(advice([pending[1]],filters(),today)[0],/Chưa đến lượt/);
  assert.match(advice([],filters({search:"ORD"}),today)[0],/Chưa có kết quả/);
  assert.match(advice([closed],filters({tab:"da_dong"}),today)[0],/Đã đối soát/);
});

test("mốc kiểm lại tính theo ngày chốt, cảnh báo tranh chấp được ưu tiên",()=>{
  const future = {...followed,recheck:"2026-12-05"};
  assert.equal(due(followed,today),true);
  assert.equal(due(future,today),false);
  assert.equal(due(closed,today),false);
  const f=filters({tab:"dang_theo_doi"});
  const [title,text,target]=advice([future,followed],f,today);
  assert.match(title,/1 ca/);
  assert.match(text,/02\/12\/2026/);
  assert.equal(target,followed);
  const late = {...followed,urgent:true,deadline:"Quá hạn khiếu nại"};
  assert.equal(advice([future,late],f,today)[2],late);
});
