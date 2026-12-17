-- QA-07 · 04 §5. Chạy bằng python scripts/qa_signals.py (nạp CSV vào temp.practice).
-- SQLite nguồn chỉ đọc. Các cột tiền lưu dưới dạng TEXT, dùng +0 trước so sánh.
-- Ngày chốt 02/12/2026. Giữ ngày giờ địa phương, không đổi sang UTC.
-- Mỗi SELECT sau dấu -- @ trả về ID, tiền VND và nhóm phụ nếu có.
CREATE TEMP TABLE linked AS
SELECT p.*, coalesce(o.order_id,p.order_id) AS target,
       coalesce(nullif(p.completed_at,''),p.initiated_at) AS ts
FROM payments p LEFT JOIN sales_orders o
  ON o.merchant_id=p.merchant_id AND o.channel_code=p.channel_code
 AND trim(o.channel_order_ref)=trim(p.provider_order_ref);

CREATE INDEX linked_target ON linked(merchant_id,target);
CREATE TEMP TABLE routes AS
SELECT p.payment_id, c.*,
       (p.amount_vnd*c.percent_bps+5000)/10000+c.fixed_fee_vnd AS processing
FROM linked p JOIN merchant_provider_contracts c
  ON p.merchant_id=c.merchant_id AND p.provider_code=c.provider_code
 AND p.method_code=c.method_code AND substr(p.ts,1,10)>=c.effective_from
 AND substr(p.ts,1,10)<=coalesce(nullif(c.effective_to,''),'9999-12-31');

-- Không đọc mô tả hay bank_ref. Đối chiếu đúng tài khoản của cửa hàng.
CREATE TEMP VIEW unlinked_bank AS
SELECT b.statement_line_id AS id, b.amount_vnd+0 AS vnd, b.counterparty,
       b.merchant_id,b.booking_date,
       b.counterparty=a.account_name AS owner, b.counterparty=a.bank_name AS bank
FROM bank_statement b JOIN bank_accounts a USING(merchant_id,bank_name,account_no)
WHERE trim(coalesce(b.end_to_end_id,''))='';

-- Lịch có đánh số ngày làm việc. Mốc cuối bao phủ cả SLA tháng 12.
CREATE TEMP VIEW days AS
WITH RECURSIVE calendar(d) AS (
  SELECT date(min(substr(order_time,1,10)),'-1 day') FROM sales_orders
  UNION ALL SELECT date(d,'+1 day') FROM calendar WHERE d<'2027-01-31'
)
SELECT d, row_number() OVER (ORDER BY d) AS n FROM calendar
WHERE strftime('%w',d) NOT IN ('0','6') AND d<>'2026-09-02';

-- @ duplicate_capture | Đơn thu lặp, chỉ cộng khoản thu thừa sau lần đầu
WITH captures AS (
  SELECT target,amount_vnd,row_number() OVER (PARTITION BY merchant_id,target
    ORDER BY ts,payment_id) AS seq FROM linked WHERE status='success'
)
SELECT target,sum(amount_vnd) FROM captures WHERE seq>1 GROUP BY target;

-- @ cancel_not_refunded | Đơn hủy đã thu và chưa có hoàn tất hoàn tiền
SELECT o.order_id,sum(p.amount_vnd) FROM sales_orders o JOIN linked p
 ON p.merchant_id=o.merchant_id AND p.target=o.order_id
WHERE o.fulfillment_status='cancelled' AND p.status='success'
 AND NOT EXISTS (SELECT 1 FROM refunds r WHERE r.merchant_id=o.merchant_id
                 AND r.order_id=o.order_id AND r.status='completed')
GROUP BY o.order_id;

-- @ mapping_conflict | Cặp đơn ghi trên payment -> đơn theo cổng, tổng tiền payment
SELECT order_id||' -> '||target,sum(amount_vnd) FROM linked
WHERE order_id<>target GROUP BY order_id,target;

-- @ padded_ref | Đơn có khoảng trắng biên, tổng khách phải trả
SELECT order_id,customer_payable_vnd FROM sales_orders
WHERE channel_order_ref<>trim(channel_order_ref);

-- @ adjustment | Điều chỉnh kỳ không có khóa giao dịch hay đơn
SELECT line_id,amount_vnd FROM settlement_lines WHERE line_type='adjustment'
 AND coalesce(provider_txn_id,'')='' AND coalesce(channel_order_ref,'')='';

-- @ penalty | Phạt quyết toán, giữ dấu gốc
SELECT line_id,amount_vnd FROM settlement_lines WHERE line_type='penalty';

-- @ refund_completed | Khoản hoàn thành công, giá trị hoàn
SELECT refund_id,amount_vnd FROM refunds WHERE status='completed';

-- @ chargeback | Ghi nợ không e2e với đối tác thẻ của chính merchant
SELECT b.id,b.vnd FROM unlinked_bank b WHERE vnd<0 AND NOT bank AND NOT owner
 AND EXISTS (SELECT 1 FROM merchant_provider_contracts c WHERE c.merchant_id=b.merchant_id
             AND c.method_code='CARD' AND c.provider_code=b.counterparty);

-- @ unmatched_credit | Báo có không e2e, loại ngân hàng và chính chủ
SELECT id,vnd FROM unlinked_bank WHERE vnd>0 AND NOT bank AND NOT owner;

-- @ pending | Payment chờ theo phương thức và nhà cung cấp
SELECT payment_id,amount_vnd,method_code||'/'||provider_code FROM payments WHERE status='pending';

-- @ drawer_short | Khóa ghép cửa hàng/ngày, số tiền thiếu mang dấu âm
SELECT merchant_id||'/'||business_date,variance_vnd FROM cash_drawer_daily WHERE variance_vnd+0<0;

-- @ capital | Báo có chính chủ, nhóm theo cửa hàng và ngày
SELECT id,vnd,merchant_id||'/'||booking_date FROM unlinked_bank WHERE owner AND vnd>0;

-- @ interest | Lãi tài khoản
SELECT id,vnd FROM unlinked_bank WHERE bank AND vnd>0;

-- @ account_fee | Phí tài khoản
SELECT id,vnd FROM unlinked_bank WHERE bank AND vnd<0;

-- @ cod_pending | Tổng COD gốc, chỉ quá hạn sau ngày làm việc ân hạn
SELECT shipment_id,cod_amount_vnd,
 CASE WHEN '2026-12-02'>(SELECT min(d) FROM days WHERE d>s.expected_remit_date)
 THEN 'overdue' ELSE 'within_grace_or_not_due' END
FROM cod_shipments s WHERE remittance_status='pending';

-- @ cod_remitted | COD gốc đã chuyển
SELECT shipment_id,cod_amount_vnd FROM cod_shipments WHERE remittance_status='remitted';

-- @ partial | Thu một phần theo phương thức
SELECT payment_id,amount_vnd,method_code FROM payments WHERE status='partial';

-- @ held | Tiền bị giữ theo nhà cung cấp
SELECT payment_id,amount_vnd,provider_code FROM payments WHERE status='held';

-- @ failed | Số tiền trên lần thanh toán lỗi, không phải tiền đã thu
SELECT payment_id,amount_vnd FROM payments WHERE status='failed';

-- @ paid_no_payment | OMS paid không có payment theo mã đơn gốc, tổng khách phải trả
SELECT o.order_id,o.customer_payable_vnd FROM sales_orders o WHERE oms_payment_status='paid'
 AND NOT EXISTS (SELECT 1 FROM payments p WHERE p.merchant_id=o.merchant_id
                 AND p.order_id=o.order_id);

-- @ paid_no_link | Đối chiếu sau khi nối theo mã cổng, gồm cả đầu nguồn cặp mapping
SELECT o.order_id,o.customer_payable_vnd FROM sales_orders o WHERE oms_payment_status='paid'
 AND NOT EXISTS (SELECT 1 FROM linked p WHERE p.merchant_id=o.merchant_id AND p.target=o.order_id);

-- @ paid_failed_only | Kiểm tra bổ sung cho FALSE_PAYMENT_SUCCESS, chỉ có lần thu lỗi
SELECT o.order_id,o.customer_payable_vnd FROM sales_orders o JOIN linked p
 ON p.merchant_id=o.merchant_id AND p.target=o.order_id WHERE oms_payment_status='paid'
GROUP BY o.order_id HAVING sum(p.status='failed')=count(*);

-- @ card_unresolved | Không tuyến thẻ còn hiệu lực nào khớp phí, tổng tiền giao dịch
SELECT target,sum(amount_vnd) FROM linked p WHERE method_code='CARD'
 AND NOT EXISTS (SELECT 1 FROM routes r WHERE r.payment_id=p.payment_id
                 AND r.processing=p.fee_vnd+0) GROUP BY target;

-- @ over_threshold | Đơn vượt hẳn 1 triệu, tổng khách phải trả
SELECT order_id,customer_payable_vnd FROM sales_orders WHERE customer_payable_vnd+0>1000000;

-- @ practice | Tự tính net và ngày theo Phụ lục A, cộng net có giá trị
WITH ranked AS (
 SELECT p.*,row_number() OVER (PARTITION BY target ORDER BY ts,payment_id) AS seq
 FROM linked p JOIN practice x ON x.order_id=p.target
 WHERE status IN ('success','collected_by_carrier')
), calc AS (
 SELECT o.order_id, c.sla_business_days+0 AS sla, c.cutoff_hour+0 AS cutoff,
        CASE WHEN p.method_code='COD' THEN o.order_time ELSE p.ts END AS start_at,
        CASE WHEN p.method_code<>'CARD' OR c.processing=p.fee_vnd+0 THEN
          o.seller_basis_vnd+o.discount_platform_vnd+o.shipping_customer_vnd-o.shipping_merchant_vnd
          -c.processing-(p.amount_vnd*c.payment_fee_bps+5000)/10000
          -(o.seller_basis_vnd*c.commission_bps+5000)/10000
          -(o.seller_basis_vnd*c.withholding_bps+5000)/10000 END AS net
 FROM ranked p JOIN sales_orders o ON o.order_id=p.target AND o.merchant_id=p.merchant_id
 JOIN routes c ON c.payment_id=p.payment_id WHERE p.seq=1 AND (p.method_code<>'CARD'
 OR c.processing=p.fee_vnd+0 OR (c.rail_code='CARD_DOM' AND NOT EXISTS
 (SELECT 1 FROM routes r WHERE r.payment_id=p.payment_id AND r.processing=p.fee_vnd+0)))
), forecast AS (
 SELECT calc.*, (SELECT d FROM days WHERE n=sla+(SELECT min(n) FROM days
  WHERE d>substr(start_at,1,10) OR (d=substr(start_at,1,10)
  AND substr(start_at,12,2)+0<cutoff))) AS payout FROM calc
)
SELECT x.order_id, f.net,
 CASE WHEN f.net IS x.net AND f.payout IS x.payout THEN 'match' ELSE 'mismatch' END
FROM practice x LEFT JOIN forecast f USING(order_id);
