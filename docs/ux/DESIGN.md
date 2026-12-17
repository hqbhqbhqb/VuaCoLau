# Hệ thiết kế: Tiền Về (tên tạm) · trợ lý đối soát cho hộ kinh doanh

**Nguồn:** bản mẫu HTML một file, có đủ 7 màn và 2 ca mẫu. Bản mẫu chưa có trong repo (hỏi Bảo). Wireframe 7 màn: [`wireframe_v0.pdf`](wireframe_v0.pdf).
**Số liệu:** cửa hàng "Trà Bà Hạnh", tên người và mọi con số đều là minh họa. Không có dữ liệu cuộc thi.
**Kiểm tra:** chạy Playwright + `review.js` (script kiểm giao diện của skill thiết kế) ngày 13/12/2026, gồm 8 màn × 2 khổ × 2 chế độ xem = 32 tổ hợp. Kết quả 0 lỗi, 0 cảnh báo.

---

## 1. Không khí chung

Giao diện sáng, ấm, thoáng. Người dùng chính là chủ shop lớn tuổi, nên:

- chữ to;
- mỗi màn ít chữ;
- mỗi thẻ chỉ nói một việc;
- mỗi việc có một nút chính, to và rõ.

Tiêu đề viết bằng lời thường, không dùng thuật ngữ. Ví dụ: "J&T đã thu tiền của khách nhưng chưa chuyển cho bạn".

Mỗi loại tiền có một màu cố định, để người dùng nhìn màu là biết việc thuộc loại nào.

Câu trấn an luôn ở đầu mọi trang: "Hệ thống chỉ đề xuất. Không tự chuyển tiền hay sửa sổ. Mọi việc cần người duyệt có tên."

**Kính mờ (liquid glass):**
- Chỉ dùng cho khung: thanh bên, thanh trên và thẻ chọn vai trò.
- Đặt trên nền sáng có vài vệt màu loang rất nhạt.
- Nội dung luôn nằm trên thẻ trắng đặc, để chữ đọc rõ.

## 2. Màu và vai trò

| Tên | Mã | Dùng cho |
|---|---|---|
| Nền giấy ấm | `#F6F5F1` | Nền trang |
| Trắng đặc | `#FFFFFF` | Thẻ, ô nhập |
| Mực đậm | `#18212F` | Chữ chính |
| Mực phụ | `#3B4859` | Chữ phụ (8,5:1 trên nền trang) |
| Kẻ mảnh | `#E2E6EC` | Viền thẻ, đường chia |
| Kẻ đậm | `#C9D1DC` | Đường kẻ phụ, chấm bước chưa xong |
| Viền ô nhập | `#7C8799` | Viền ô nhập (3,6:1 trên nền trắng, đạt WCAG 1.4.11) |
| Viền nút phụ | `#9AA6B5` | Nút phụ, nút đang tắt |
| Xanh hành động | `#1A4FC4` | Nút chính, liên kết, nút "Xem đơn giản / Xem đầy đủ" đang chọn, viền khi chọn bằng bàn phím |
| Xanh hành động khi rê chuột | `#153F9E` | Nút chính lúc rê chuột |
| Xanh hành động nhạt | `#EAF0FF` (nền), `#C9D7FA` (viền) | Mục đang chọn ở thanh bên, viền thẻ duyệt |

### Màu theo loại tiền

Mỗi loại có ba mức: chữ/vạch đậm, nền nhạt, viền.

| Loại | Đậm | Nền | Viền | Ý nghĩa |
|---|---|---|---|---|
| Tiền của khách | `#B4234A` đỏ mận | `#FDECEF` | `#F2B8C6` | Luôn làm trước |
| Tiền có rủi ro | `#9A4A00` nâu cam | `#FFF2DF` | `#F2C98C` | Cần đòi |
| Sổ cần sửa | `#5B3CC4` tím | `#F1EDFF` | `#CEC2F5` | Cần ghi sổ, thường phải có 2 người duyệt |
| Tiền đang về | `#0B6B63` xanh két | `#E3F5F2` | `#A6DCD3` | Không cần làm gì |
| Khớp / xong | `#156B38` xanh lá | `#E5F5EB` | `#AADBBB` | Bước đã khớp, việc đã duyệt |

Màu không bao giờ đứng một mình. Luôn có chữ đi kèm ("Làm trước", "Cần đòi", "Cần ghi sổ", "Không cần làm gì") và một biểu tượng.

## 3. Chữ

**Phông:**
- **Be Vietnam Pro** (400–800) cho chữ. Phông này đủ dấu tiếng Việt.
- **Inter** cho số tiền, ngày và giờ, có bật chữ số đều cột (`tabular-nums`). Lý do: Be Vietnam Pro không có chữ số đều cột. Đo ở cỡ 40px, "111111" rộng 107px còn "000000" rộng 170px, nên cột tiền bị lệch.

**Cỡ chữ:**

| Loại chữ | Cỡ / độ đậm |
|---|---|
| Chữ thường | 18px, cách dòng 1,6 |
| Nhỏ nhất | 16px (không có chữ nào dưới 16px) |
| Tiêu đề trang | 36px / 800 |
| Tiêu đề mục | 25px / 700 |
| Tiêu đề thẻ | 22px / 700 |
| Tiêu đề việc | 20–21px / 700 |
| Số tiền lớn | 30–36px / 800 |
| Chữ trên nút | 18px / 700 |

**Cách viết:**
- Tiền viết dạng `501.200 đ`: dấu chấm ngăn hàng nghìn, và dấu cách không ngắt dòng trước "đ" để số và "đ" luôn chung một dòng.
- Ngày viết dd/mm/yyyy; giờ theo kiểu 24 giờ.
- Tiêu đề dùng `text-wrap: balance`, đoạn văn dùng `text-wrap: pretty`, để tránh một chữ rơi lẻ xuống dòng cuối.

## 4. Khoảng cách, bo góc, độ nổi

**Khoảng cách:**
- Bước 4px.
- Giữa các thẻ: 14–18px. Giữa các khối: 24px. Đệm trong thẻ: 22px.
- Nội dung rộng tối đa 1180px. Thanh bên rộng 316px.

**Bo góc:**

| Thành phần | Bo góc |
|---|---|
| Thẻ lớn | 22px |
| Ô số liệu | 16px |
| Nút | 14px |
| Ô nhập | 12px |
| Chip | tròn hẳn (999px) |

**Bóng:** rất nhẹ, `0 1px 2px rgba(24,33,47,.05), 0 10px 28px rgba(24,33,47,.06)`.

**Kính mờ:**
- Nền trắng mờ dần từ 82% xuống 64%.
- `backdrop-filter: blur(22px) saturate(170%)`.
- Viền trắng 90%.

**Nền trang:** `#F6F5F1` với ba vệt loang rất nhạt (xanh dương góc trên trái, cam góc trên phải, xanh két ở đáy).

## 5. Thành phần

### Nút và ô nhập

**Nút:**
- Nút chính: nền xanh `#1A4FC4`, chữ trắng, cao ít nhất 52px.
- Nút phụ: nền trắng, viền 2px `#9AA6B5`.
- Nút tắt: nền `#EEF0F3`, viền đứt, chữ `#4A5566`.
- Nhãn nút là động từ: "Xem và duyệt", "Duyệt", "Từ chối", "Ghi nhận đồng ý".

**Ô nhập:** cao 52px, chữ 18px, viền 2px `#7C8799`. Khi đang nhập, viền chuyển xanh và có quầng 4px.

**Chip:** cao ít nhất 32px, chữ 16px / 600, nền nhạt và chữ đậm theo loại tiền.

**Nút chuyển "Xem đơn giản / Xem đầy đủ":**
- Hai nút, mỗi nút cao 48px. Nút đang chọn có nền xanh, chữ trắng (`aria-pressed`).
- Chế độ đơn giản ẩn mã lỗi, mã giao dịch, khối chỉ số và cột nguồn.

### Màn Hôm nay

**Ô tiền:** bốn ô theo thứ tự Tiền của khách → Tiền có rủi ro → Sổ cần sửa → Tiền đang về. Mỗi ô có:
- vạch màu 6px bên trái;
- biểu tượng;
- số tiền 30px;
- chip hành động.

Ô gấp nhất có viền đậm.

**Việc cần làm:** mỗi việc là một thẻ, gồm:
- số thứ tự trong vòng tròn 52px;
- chip loại tiền;
- tiêu đề 21px;
- một dòng thông tin;
- một nút.

Việc gấp nhất có viền đậm và nền loang nhẹ.

**Hộp "đang về"** (xanh két): nói rõ "Không cần làm gì", kèm nút "Xem 6 khoản".

### Màn Việc cần xử lý (hàng đợi)

Mỗi ca là một hàng, gồm:
- vạch màu 6px bên trái;
- số thứ tự;
- tiêu đề;
- số tiền;
- hạn;
- nút.

### Màn Chi tiết ca

**Đầu trang:** tiêu đề bằng lời thường, rồi chip loại tiền, mã đơn và người xử lý.

**Hàng số liệu:**
- Ô chính: số tiền cần đòi hoặc đang giữ, cỡ 36px.
- Ô "Đã trễ" kèm thanh ngày.
- Ô "Cần duyệt" kèm nút "Đi tới phần duyệt". Bấm nút thì trang cuộn tới thẻ duyệt và viền thẻ nháy một lần.

**Thanh ngày:**
- Ba mốc: 13/11 hạn chuyển → 16/11 hết ân hạn → 02/12 hôm nay.
- Độ dài các đoạn theo đúng số ngày (3 ngày và 16 ngày).
- Đoạn ân hạn màu nhạt, đoạn trễ màu đậm.
- Nhãn mốc giữa đặt phía trên thanh, để không đè lên nhãn khác trên điện thoại.

**Đường đi của tiền:**
- Năm bước: Khách đặt hàng → Shipper thu tiền (hoặc Khách trả tiền) → Chuyển tiền (Settlement) → Tiền vào tài khoản (Sao kê) → Ghi sổ.
- Mỗi bước có:
  - một dấu tròn: ✓ khớp, ✗ thiếu, ! trùng, đồng hồ là đang chờ;
  - số tiền;
  - một dòng giải thích;
  - chip.
- Đường nối:
  - liền xanh: khớp;
  - đứt đỏ: tiền dừng ở đây;
  - đôi đỏ: khách bị trừ 2 lần.
- Có nhãn nổi "Tiền kẹt ở đây" hoặc "Khách bị trừ 2 lần" ở chỗ gãy.
- Xếp ngang trên máy tính, xếp dọc khi màn hẹp hơn 980px.

**Phép tính (kiểu hóa đơn):**
- Mỗi dòng có nhãn bên trái, số canh phải.
- Công thức xuống dòng, chữ nhỏ hơn.
- Dòng tổng có kẻ 2px phía trên; số tổng gạch đôi bên dưới.
- Có chip "Quy tắc tính, không phải AI".

**Trợ lý AI giải thích:**
- Bốn bước đánh số, rồi kết luận trong vòng xanh có dấu ✓.
- Chip "Khớp với quy tắc".
- Một gợi ý trong khung viền đứt, kèm một nút.
- Dòng cuối: "AI chỉ giải thích và soạn nháp."

**Thẻ duyệt:**
- Nằm đầu cột phải.
- Số người cần duyệt thể hiện bằng chấm tròn (1 hoặc 2).
- Có ô tên người duyệt, nút "Duyệt" và nút "Từ chối".
- Ca có nhiều việc thì dùng chung một ô tên đặt phía trên.

**Con dấu:** hiện khi đủ người duyệt hoặc khi bị từ chối.
- Viền đôi, nghiêng −6°.
- "ĐÃ DUYỆT" màu xanh lá, hoặc "ĐÃ TỪ CHỐI" màu đỏ mận, kèm giờ.
- Nút chuyển sang trạng thái tắt.
- Hộp xanh ghi ai duyệt, lúc nào, và bước tiếp theo người dùng tự làm.

**Tin nháp:** nền kem `#FFFDF6`, viền `#EBDDB6`, chữ 17px, giữ nguyên chỗ xuống dòng. Có nút "Sao chép nháp".

**Nhật ký:** mỗi dòng gồm giờ (phông Inter) và việc đã làm. Mỗi lần bấm Duyệt hoặc Từ chối thêm một dòng.

### Màn Doanh thu và đồng ý

**Đồng ý chia sẻ:**
- Gồm mục đích, họ tên và một ô tích.
- Nút "Chia sẻ cho ngân hàng" bị khóa cho tới khi có đồng ý.
- Bấm "Rút lại đồng ý" thì nút khóa lại.

### Dùng chung

**Thông báo nhỏ:** hiện ở đáy màn, nền mực đậm, chữ trắng, có `role="status"`.

## 6. Trạng thái

### Thẻ duyệt

Các trạng thái lần lượt:
1. Chưa ai duyệt.
2. Đã có 1/2 người, cần thêm người khác.
3. Đủ người: con dấu xanh. Trong code đây là trạng thái `ready_manual` ("Sẵn sàng thực hiện thủ công ngoài hệ thống").

Hoặc bị từ chối: con dấu đỏ.

### Lỗi khi duyệt

| Tình huống | Lời báo |
|---|---|
| Thiếu tên | "Vui lòng ghi tên người duyệt." |
| Người thứ 2 trùng người thứ nhất | "Người duyệt thứ 2 phải khác người thứ nhất (…). Hãy nhờ kế toán hoặc người khác duyệt." |

Ứng dụng thật hiện đúng lời báo của `ApprovalError` mà `api.approve` trả về (luật ở `src/mra/governance/approvals.py`, DEV-13). Ngoài 2 tình huống trên, code còn chặn khi:

- người đã sửa nháp (maker) tự duyệt hoặc từ chối;
- người duyệt 1 không thuộc nhóm phụ trách đề xuất;
- người duyệt 2 không phải chủ shop, kế toán trưởng hoặc kế toán dịch vụ;
- tên không có trong `config/users.yaml` hoặc không được phép với cửa hàng đang chọn.

### Ai được làm gì (khớp UI-01, `app/session.py`)

| Vai trò | Chọn thêm | Thấy | Được duyệt |
|---|---|---|---|
| Chủ shop | — | Mọi màn của cửa hàng mình | Bước 2 |
| Kế toán (kế toán trưởng / kế toán dịch vụ) | — | Mọi màn, mặc định "Xem đầy đủ" | Bước 2 |
| Người duyệt | **Bắt buộc** chọn 1 trong 6 đội phụ trách | Đề xuất của đội mình đang chờ bước 1 | Bước 1, chỉ đề xuất của đội mình |
| RM ngân hàng | — | Chỉ doanh thu tổng hợp ở Màn 7 khi cửa hàng **còn** đồng ý; chưa đồng ý hoặc đã thu hồi thì chặn; không mở chi tiết đơn, không thấy Màn 5 | Không |

Bước 2 (trên 1.000.000 đ hoặc đổi sổ) phải khác người duyệt bước 1 và khác người đã sửa nháp.

### Đồng ý chia sẻ

| Trạng thái | Hiển thị |
|---|---|
| Thiếu thông tin | "Cần ghi họ tên và đánh dấu ô đồng ý." |
| Đã đồng ý | Giờ, người đồng ý, mục đích. Còn hiệu lực tới khi rút lại. Mở khóa nút chia sẻ. |
| Đã rút lại | Khóa nút chia sẻ. |

Theo `src/mra/governance/consent.py`: chỉ chủ shop của chính cửa hàng được đồng ý hoặc rút lại. Nút chia sẻ chỉ là mô phỏng: hiện bản tóm tắt số tổng hợp, không có tên người hay số tài khoản, không gửi đi đâu.

### Thiếu dữ liệu

Hiện "Thiếu dữ liệu" bằng chữ xám, không tự đoán số.

### Chức năng chưa dựng trong bản mẫu

Nút sẽ hiện thông báo nói rõ là chưa dựng.

### Chọn bằng bàn phím

Viền xanh 3px, cách thành phần 3px. Phím Esc đóng menu trên điện thoại.

### Giảm chuyển động

Khi máy bật chế độ giảm chuyển động thì tắt hiệu ứng con dấu, nháy viền và cuộn mượt.

### Ứng dụng thật cần thêm (bản mẫu chưa có)

| Tình huống | Cách làm gợi ý |
|---|---|
| Đang tải | `st.spinner` |
| Không có việc | Câu "Hôm nay không có việc cần làm." |
| AI lỗi | Vẫn hiện kết quả quy tắc, kèm dòng "Trợ lý AI tạm thời không trả lời." |

## 7. Bố cục và màn hình

**Các màn và địa chỉ trong bản mẫu:**

| Màn | Địa chỉ |
|---|---|
| Chọn vai trò | `#role` |
| Hôm nay | `#home` |
| Việc cần xử lý | `#queue` |
| Chi tiết ca (J&T chưa chuyển tiền thu hộ) | `#case` |
| Chi tiết ca (khách bị trừ 2 lần) | `#case-khach` |
| Kênh thanh toán | `#channels` |
| Duyệt và nhật ký | `#approvals` |
| Doanh thu và đồng ý | `#revenue` |

**Mốc đổi bố cục:**

| Chiều rộng | Thay đổi |
|---|---|
| ≤ 1320px | Ô tiền và chỉ số còn 2 cột |
| ≤ 1100px | Thanh bên thành ngăn kéo, có nút "Menu" và "Đóng menu" |
| ≤ 980px | Nội dung một cột; đường đi của tiền xếp dọc; hàng đợi ẩn cột hạn |
| ≤ 760px (điện thoại) | Việc cần làm lên trước ô tiền; bảng thành thẻ có nhãn từng ô; thanh trên không dính nữa |

**Thứ tự đọc màn Chi tiết ca:**
1. Tiêu đề.
2. Hàng số liệu (có nút đi tới phần duyệt).
3. Đường đi của tiền.
4. Cột trái: phép tính, AI giải thích. Cột phải: duyệt, tin nháp, nhật ký.

Trên điện thoại, cột trái xếp trước cột phải. Đây cũng là cách Streamlit xếp `st.columns` khi màn hẹp.

## 8. Đã kiểm

**Playwright + `review.js`:**
- 8 màn × 2 khổ (1440×900, 390×844) × 2 chế độ = 32 tổ hợp.
- Kết quả 0 lỗi, 0 cảnh báo: không tràn ngang, không chữ dưới 16px, tương phản chữ đạt, vùng bấm từ 44px.

**Đã bấm thử:**
- Duyệt 1 người.
- Duyệt 2 người, có chặn người thứ 2 trùng tên người thứ nhất.
- Từ chối.
- Đồng ý chia sẻ, rút lại đồng ý.
- Menu trên điện thoại.
- Thông báo nhỏ.
- Nút "Đi tới phần duyệt".
- Con dấu không đè chữ ở 1440px và 390px.
- Thanh ngày không chồng nhãn ở 7 khổ, từ 360px đến 1440px.

---

## 9. Dựng trên Streamlit

Repo đang ghi `streamlit>=1.32` trong `pyproject.toml`. Thành phần nào cần bản mới hơn thì ghi rõ ở bảng dưới.

### 9.1 Theme: `.streamlit/config.toml`

Giữ nguyên khối `[browser]` đang có và thêm:

```toml
[theme]
base = "light"
primaryColor = "#1A4FC4"
backgroundColor = "#F6F5F1"
secondaryBackgroundColor = "#FFFFFF"
textColor = "#18212F"
font = "sans serif"
```

### 9.2 Một khối CSS dùng chung

Đặt CSS trong một file (ví dụ `app/ui/style.css`). Mỗi trang nạp một lần:

```python
from pathlib import Path
import streamlit as st

def nap_css() -> None:
    css = Path(__file__).with_name("style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
```

File CSS gồm ba phần.

**Phần 1. Phông chữ.** Mặc định dùng Google Fonts:

```css
@import url("https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;600;700;800&family=Inter:wght@600;700;800&display=swap");
```

Cách này cần mạng lúc demo. Nếu sợ mất mạng, tải file woff2 về `app/static/` và bật `server.enableStaticServing = true`.

**Phần 2. Widget có sẵn.** Đổi cỡ nút và ô nhập của Streamlit:

```css
.stButton > button, .stFormSubmitButton > button { min-height: 52px; border-radius: 14px; font-size: 18px; font-weight: 700; }
.stTextInput [data-baseweb="input"] { border: 2px solid #7C8799; border-radius: 12px; }
.stTextInput input { min-height: 48px; font-size: 18px; }
```

Tên class của Streamlit có thể đổi giữa các bản. Đổi bản thì mở DevTools kiểm lại.

**Phần 3. Thành phần tự vẽ.** Chép nguyên các class từ bản mẫu: `.tile`, `.task`, `.calm`, `.stat`, `.datebar`, `.path`/`.node`, `.calc`, `.timeline`, `.chip`, `.stamp`, `.draft`, cùng các biến màu `:root`. Các thành phần này vẽ bằng `st.markdown(html, unsafe_allow_html=True)`.

### 9.3 Ánh xạ từng phần

| Phần | Trong bản mẫu | Trên Streamlit | Ghi chú |
|---|---|---|---|
| Câu trấn an | `.reassure` | `st.success(...)` hoặc HTML | Đặt đầu mọi trang |
| Xem đơn giản / đầy đủ | `.seg` | `st.radio(..., horizontal=True)` (có từ 1.32); `st.segmented_control` cần ≥ 1.40 | Lưu vào `st.session_state["che_do"]`, bọc phần "chỉ đầy đủ" bằng `if` |
| Thanh bên có số đếm | `.sidebar .nav` | `st.navigation` + `st.Page(title="Việc cần xử lý (4)", icon=":material/inbox:")`, cần ≥ 1.36 | Thư mục `pages/` lấy nhãn từ tên file nên mất dấu ("Chi tiet ca"); `st.navigation` cho phép đặt tên có dấu |
| Ô tiền | `.tile` | HTML qua `st.markdown`. Bản nhanh: `st.metric` trong `st.container(border=True)` | Màu theo loại tiền |
| Việc cần làm | `.task` | `st.container(border=True)` + `st.columns([1, 6, 2])` + `st.button("Xem và duyệt", type="primary")` rồi `st.switch_page` | Ghi mã ca vào `st.session_state` trước khi chuyển trang |
| Hộp đang về | `.calm` | HTML | |
| Chỉ số (chế độ đầy đủ) | `.kpi` | `st.metric` trong `st.columns(4)` | Thiếu số thì ghi "Thiếu dữ liệu" |
| Hàng đợi | `.qrow` | Mỗi ca một `st.container(border=True)` có nút riêng | Người lớn tuổi bấm nút dễ hơn chọn dòng trong bảng |
| Hàng số liệu và thanh ngày | `.stats`, `.datebar` | `st.columns([1.25, 2.2, 1.2])` + HTML | Nút "Đi tới phần duyệt" là liên kết tới `st.subheader("Duyệt đề xuất", anchor="duyet")` |
| Đường đi của tiền | `.path`, `.node` | HTML + CSS (có media query xếp dọc) | Streamlit không có widget sẵn cho phần này |
| Phép tính | `.calc` | HTML | Gạch đôi dưới số tổng |
| AI giải thích | `.timeline` | `st.container(border=True)` + danh sách markdown; chip vẽ bằng HTML | |
| Duyệt | `.approve` | `st.form` + `st.text_input` + 2 `st.form_submit_button` | Gọi `api.approve(..., decision="approve")` hoặc `decision="reject"`; luật nằm ở `src/mra/governance/approvals.py` (DEV-13). Giao diện chỉ hiện lời báo bằng `st.error` hoặc `st.success` |
| Con dấu | `.stamp` | HTML hiện sau khi duyệt, kèm `st.toast` | |
| Tin nháp | `.draft` | `st.text_area` (sửa được trước khi gửi), hoặc `st.code(..., language=None)` | `st.code` có sẵn nút sao chép nhưng chữ kiểu máy đánh chữ |
| Nhật ký, bảng kiểm toán | `.mini-log`, bảng nhật ký | `st.dataframe(df, hide_index=True)` | |
| Bảng kênh | `.rtable` | `st.dataframe` + pandas `Styler` để tô hàng COD | |
| Đồng ý chia sẻ | khối đồng ý | `st.form` (họ tên, `st.checkbox`) + `st.button("Chia sẻ cho ngân hàng", disabled=not da_dong_y)` | Gọi `api.record_consent`, `api.revoke_consent`; số chia sẻ lấy từ `api.verified_revenue_share` (báo lỗi khi chưa có đồng ý) |
| Thông báo nhỏ | `.toast` | `st.toast` | |
| Kính mờ | `.glass` | CSS cho `[data-testid="stSidebar"]` + nền loang cho `.stApp` | Làm sau cùng, bỏ được nếu thiếu thời gian |

### 9.4 Thứ tự làm gợi ý

1. Theme và CSS chung.
2. Màn Hôm nay.
3. Màn Chi tiết ca.
4. Hàng đợi.
5. Duyệt và nhật ký.
6. Kênh thanh toán.
7. Doanh thu và đồng ý.

Kính mờ để cuối cùng. Ghép vào các task UI theo plan của đội.
