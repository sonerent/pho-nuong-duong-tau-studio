# Báo cáo Bước 2: Quét và Lọc Fanpage Thực Tế — Phố Nướng Đường Tàu

- **Task ID:** `TASK_20261225_08_STEP2_RUN` (`parent_task`: `TASK_20261225_08_MWN_FANPAGE_STEP_BY_STEP`)
- **Thời gian kiểm tra thực tế:** 2026-12-26 10:51 (+07:00)
- **Nguồn dữ liệu:** Composio v3 REST API qua GitHub Actions `sonerent/pho-nuong-duong-tau-studio` (workflow `list-fanpages-check.yml`, Run ID `51892856294` — `PASS`)
- **Quy chuẩn MWN (`limit=100` + phân trang đầy đủ):**
  - Tool slug `FACEBOOK_LIST_MANAGED_PAGES` trả về `404 Tool_ToolNotFound` trên Composio v3; tool `FACEBOOK_GET_USER_PAGES` chỉ nhận `fields` & `user_id` nên bị Graph API cắt mặc định ở **25 Page** (`has_paging_next: true`, bỏ sót 4 Page cuối).
  - Đã cập nhật `scripts/composio_client.py` và `scripts/list_fanpages.py` gọi qua **Composio Proxy** (`POST /api/v3/tools/execute/proxy` -> `https://graph.facebook.com/v19.0/me/accounts`) với **`limit=100` + vòng lặp `after` theo `paging.next`**, quét trọn vẹn **29/29 Page** trên `ca_EA3mgloOiHA2` (`has_paging_next: false`).

---

## 1. Kết nối Facebook `ACTIVE` thực tế trên Composio Project
Project hiện tại (`user_id: pg-test-83d8eef2-1c4a-46f9-8ee0-1c9b8f76cc02`) có **6 kết nối `ACTIVE`** (3 Facebook, 1 Instagram, 1 YouTube, 1 TikTok). Trong đó **3 kết nối Facebook `ACTIVE`**:

1. `ca_EA3mgloOiHA2` (kết nối ngày `2026-12-25T08:16:44Z`) — quản lý **29 Fanpage duy nhất** (bao gồm toàn bộ 6 Page cụm Đường Tàu).
2. `ca_f7L0qWriOrvw` (kết nối ngày `2026-12-10T15:52:11Z`) — quản lý **1 Fanpage**: `Meovant Pet Care` (`1103643089492223`).
3. `ca_uJv8b3OqsEDH` (kết nối ngày `2026-12-10T15:48:19Z`) — quản lý **1 Fanpage**: `Meovant Pet Care` (`1103643089492223`).

> **Ghi chú đối chiếu 5 alias trong task:** Các tên alias `cheder-urna`, `glans-nesiot`, `pickstylego_fb`, `otiant-prest`, `ricrac-rillet` **không xuất hiện** trong `/api/v3/connected_accounts` của API key Composio hiện hành (có thể thuộc workspace/lần kết nối trước đó). Toàn bộ kết quả dưới đây được trích xuất trực tiếp từ 3 kết nối Facebook `ACTIVE` hiện có, **không dùng dữ liệu mẫu/placeholder**.

---

## 2. Danh sách Fanpage khớp với cụm "Phố Nướng Đường Tàu" (6/29 Page duy nhất)

> **Lưu ý quan trọng về tên gọi:** Trong toàn bộ **29 Page duy nhất** quét được, **chưa có Fanpage nào mang tên chính xác nguyên văn `"Phố Nướng Đường Tàu"`**. Page trung tâm khớp đầy đủ nhất về thương hiệu, địa chỉ (`Hẻm 29 Thái Nguyên, Nha Trang`), website (`https://phoduongtau.com/`) và hotline (`+84962919108`) là **`Phố Ẩm Thực Đường Tàu`** (`1252041551327393`).

| Tên Fanpage | Page ID | Kết nối/Alias | Link | Quyền hiện có | Loại Page (Mới/Cũ) | Lý do khớp |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Phố Ẩm Thực Đường Tàu** | `1252041551327393` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1252041551327393 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page cũ** *(102 followers; 23 bài viết từ `2026-08-13` đến `2026-12-23` — đủ điều kiện chạy Reels + Photo Post + comment link UTM `{page_id}_{post_id}`)* | Khớp tên cụm Đường Tàu, web `https://phoduongtau.com/`, địa chỉ `hẻm 29 Thái Nguyên, Nha Trang`, SĐT `+84962919108`, mô tả `"Ăn ngon - chill vui -tàu qua"`. |
| **Ăn đêm đường tàu** | `1409921325539326` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1409921325539326 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page mới (cần nuôi sạch 7 ngày)** *(7 followers; chỉ có 1 bài khởi tạo ngày `2026-11-06`, chưa vận hành đều)* | Khớp cụm `Đường Tàu`, web `https://phoduongtau.com/`, địa chỉ `Hẻm 29 Thái Nguyên, Nha Trang` (SĐT phụ `+84869918879`). |
| **Caffe đường tàu Nha Trang** | `1491165810736207` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1491165810736207 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page mới (cần nuôi sạch 7 ngày)** *(6 followers; chỉ có 1 bài khởi tạo ngày `2026-11-06`)* | Khớp địa chỉ `Hẻm 29 Thái Nguyên, Nha Trang` & web `https://phoduongtau.com/` (SĐT `+84869918879`), nhưng tên thiên về Caffe. |
| **Ẩm thực đường tàu** | `1505364902654132` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1505364902654132 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page mới (cần nuôi sạch 7 ngày)** *(0 followers; chỉ có 1 bài khởi tạo ngày `2026-11-06`)* | Khớp cụm `Đường Tàu`, địa chỉ `Hẻm 29 Thái Nguyên, Nha Trang`, web `https://phoduongtau.com/` (SĐT `+84869918879`). |
| **Chợ đêm đường tàu** | `1487579207764283` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1487579207764283 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page mới (cần nuôi sạch 7 ngày)** *(0 followers; chỉ có 1 bài khởi tạo ngày `2026-11-06`)* | Khớp cụm `Đường Tàu`, địa chỉ `Hẻm 29 Thái Nguyên, Nha Trang`, web `https://phoduongtau.com/` (SĐT `+84869918879`). |
| **Phố đường tàu** | `1407423245789721` | `ca_EA3mgloOiHA2` | https://www.facebook.com/1407423245789721 | `MANAGE, CREATE_CONTENT, MODERATE, MESSAGING, ADVERTISE, ANALYZE, MANAGE_LEADS` | **Page mới (cần nuôi sạch 7 ngày)** *(0 followers; chỉ có 1 bài khởi tạo ngày `2026-11-05`)* | Khớp cụm `Phố đường tàu`, địa chỉ `Hẻm 29 Thái Nguyên, Nha Trang`, web `https://phoduongtau.com/` (chưa gắn SĐT). |

---

## 3. Các Fanpage bị loại hoặc cần phân biệt rõ (23/29 Page còn lại)
- **Kiểm tra nhầm tên ("Phở"):** **Không có Fanpage nào có từ `"Phở"`** trên cả 3 kết nối Facebook `ACTIVE` (dữ liệu `"Phở Nướng Đường Tàu"` trong bản nháp cũ là placeholder sai, đã xóa bỏ hoàn toàn).
- **Trùng địa bàn Nha Trang nhưng khác thương hiệu (Loại bỏ):**
  - `Urban Man Review` (`933975403142540`, `ca_EA3mgloOiHA2`) — địa chỉ Nha Trang, web `https://urbanmanreview.com/` -> Khác ngành/website.
  - `Công ty TNHH Tư Vấn -Xây Dựng CS` (`138722963142365`, `ca_EA3mgloOiHA2`) — địa chỉ Nha Trang, web `http://www.nhathepso1nhatrang.com/` -> Ngành xây dựng (nằm trong 4 Page cuối 26–29 vượt mốc 25).
- **Trùng SĐT `+84962919108` nhưng khác thương hiệu/dịch vụ (Loại bỏ):**
  - `Lái Hộ Lai Châu E‑Rent` (`739213325944821`), `Lái Hộ Hà Tĩnh E‑Rent` (`728060120395861`), `Lái Hộ Hà Nam E‑Rent` (`723274497538589`), `Lái Hộ Hà Giang E‑Rent` (`758856017309409`), `Lái Hộ Đồng Nai E‑Rent` (`789049447614760`) — cùng SĐT quản trị `+84962919108` nhưng là phần mềm/dịch vụ lái hộ `https://erent.vn/`.
- **Các Page khác (Loại bỏ):**
  - Nhóm US/Affiliate/Pet/Khác trên `ca_EA3mgloOiHA2` (14 Page): `Smart Kitchen & Living` (`1412863101919331`), `Clean & Cozy Hacks` (`1474187715782270`), `Dog Parent Dispatch` (`1453603421175844`), `Cozy Home Dispatch` (`1482554574945279`), `Yumidesignerbag` (`1392857960579715`), `Meovant Pet Care` (`1103643089492223`), `Cozy Home Pick` (`973243842548427`), `Meovant` (`1106475549208857`), `Baby Gear Review` (`1095964246924444`), `Slipcoupon` (`1054799871044969`), `Ember Coupon` (`1033659786504835`), `The Tech Station` (`1023617177508966`), `Azwer Mail` (`1009128098954866`), `Erent` (`1057314480794684`), `Trái Nhàu Kỳ Diệu` (`632019156652718`), `Cộng đồng tài xế` (`599849546534878`).
  - Trên `ca_f7L0qWriOrvw` & `ca_uJv8b3OqsEDH`: đều chỉ có `Meovant Pet Care` (`1103643089492223`) -> Loại bỏ.

---

## 4. Kết luận Bước 2 & Chờ xác nhận
- Đã quét đủ **29 Fanpage duy nhất** (vượt mốc 25 Page nhờ phân trang `limit=100` qua Composio Proxy), lọc chính xác **6 Page cụm Đường Tàu**, phân loại rõ **1 Page cũ (`1252041551327393` — Phố Ẩm Thực Đường Tàu)** và **5 Page mới/vệ tinh cần nuôi sạch 7 ngày**, đồng thời loại bỏ hoàn toàn 23 Page khác.
- **DỪNG LẠI TẠI BƯỚC 2** theo đúng rule: Đề nghị người dùng chọn/xác nhận **Page ID chính thức** (gợi ý chính: `1252041551327393` — `Phố Ẩm Thực Đường Tàu`, hoặc xác nhận chạy cả cụm 6 Page hay bổ sung kết nối chứa Page `"Phố Nướng Đường Tàu"` nếu có) trước khi sang **Bước 3 (Lập kế hoạch đăng bài nháp theo công thức MWN)**.

*Cam kết bảo mật: Báo cáo không chứa bất kỳ token, secret hay API key nào.*
