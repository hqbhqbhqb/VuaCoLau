"""Quản trị (DEV-13): duyệt 1/2 người + maker ≠ checker, audit nối nguồn, đồng ý của merchant.

Agent chỉ ĐỀ XUẤT. Không module nào ở đây (hay ở bất kỳ đâu trong ``src/``) gửi claim, hoàn tiền,
ghi sổ hay phản hồi chargeback: đủ người duyệt thì đề xuất ở trạng thái ``ready_manual``
("sẵn sàng thực hiện thủ công ngoài hệ thống") [ĐỀ tr.4 §6.4].
"""
