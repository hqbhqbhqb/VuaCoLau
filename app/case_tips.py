"""Gợi ý đọc chứng từ theo kết quả đối soát, không tạo đề xuất hay tự phê duyệt."""

TIPS = {
    "COD_NOT_REMITTED": (
        "Mình so ngày giao trên vận đơn với ngày hẹn chuyển tiền nhé. "
        "Nếu sao kê vẫn chưa có khoản thu hộ, bạn dùng mã vận đơn để hỏi hãng vận chuyển."
    ),
    "DUPLICATE_CAPTURE": (
        "Bạn kiểm tra mã giao dịch và giờ thu của cả hai lần nhé. "
        "Nếu đúng là thu trùng, hãy xem số tiền của giao dịch cần hoàn trong mục Đề xuất. "
        "Khoản chênh lệch sau phí có thể khác số tiền khách bị trừ."
    ),
    "CANCEL_NOT_REFUNDED": (
        "Mình xem thời điểm hủy đơn rồi tìm chứng từ hoàn tiền tương ứng trên sao kê nhé."
    ),
    "SETTLEMENT_LATE": (
        "Bạn so ngày hẹn trả tiền với ngày ghi có trên sao kê nhé. "
        "Nếu tiền chưa về, hãy dùng mã giao dịch để hỏi bên thanh toán."
    ),
    "ORDER_MAPPING_ERROR": "Mình so mã giao dịch của cả hai đơn trước khi sửa liên kết nhé.",
    "TRANSFER_UNMATCHED": (
        "Bạn so số tiền, thời điểm và mã tham chiếu với từng dòng báo có bên dưới nhé."
    ),
    "FEE_OVERCHARGE": "Mình so phí đã trừ với biểu phí có hiệu lực tại thời điểm thu tiền nhé.",
    "CASH_DRAWER_SHORT": "Bạn so phiếu kiểm quỹ với số tiền mặt thu trong ca nhé.",
    "PROVIDER_HOLD": "Bạn kiểm tra lý do giữ tiền và ngày đối tác dự kiến giải tỏa nhé.",
    "CHARGEBACK": "Mình kiểm tra hạn phản hồi và chuẩn bị chứng từ giao hàng nhé.",
    "PARTIAL_PAYMENT": "Bạn kiểm tra các lần thu, kể cả khoản khách trả bằng phương thức khác nhé.",
    "FALSE_PAYMENT_SUCCESS": "Mình so mã trên máy POS với xác nhận từ bên thanh toán nhé.",
    "PAYOUT_NETTING": "Bạn so thời điểm giao hàng với lý do sàn trừ tiền phạt nhé.",
    "SHIPPING_OMITTED": "Mình kiểm tra phí giao hàng khách đã trả và phần được quyết toán nhé.",
    "WITHHOLDING_NOT_ACCRUED": "Bạn so khoản đã khấu trừ trên quyết toán với sổ phải thu nhé.",
    "PLATFORM_SUBSIDY_MISSING": "Mình so khoản sàn tài trợ cho đơn với khoản đã ghi sổ nhé.",
    "STALE_FEE_SCHEDULE": "Bạn kiểm tra ngày hiệu lực của biểu phí trước khi cập nhật sổ nhé.",
    "COMMISSION_NOT_ACCRUED": "Mình so hoa hồng sàn đã trừ với chi phí đã ghi sổ nhé.",
    "REFUND_NOT_SYNCED": "Bạn tìm chứng từ hoàn tiền rồi kiểm tra bút toán đảo trên sổ nhé.",
    "FEE_NOT_ACCRUED": "Mình kiểm tra phí cổng thanh toán đã trừ và khoản phí đã ghi sổ nhé.",
}


def case_tip(case: dict) -> str:
    if case["needs_review"]:
        return "Mình kiểm tra phần bằng chứng còn thiếu bên dưới trước khi kết luận nhé."
    return TIPS.get(case["primary_code"], "")
