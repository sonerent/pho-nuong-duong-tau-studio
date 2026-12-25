# BÁO CÁO KẾT QUẢ THỰC TẾ COMPOSIO (THEO KIẾN TRÚC MWN)

- **Task ID:** `TASK_20261225_09_COMPOSIO_MWN_CONNECT`
- **Dự án:** Phố Nướng Đường Tàu (`https://phoduongtau.com/`)
- **Thời gian kiểm tra:** 2026-12-25 13:43 (+07:00)

## 1. Kiến trúc Composio đối chiếu từ tài liệu MWN (`1i9efcCcH5E716kDNFAS4BQp2MtzVZ0t20K8aD6KTs7A`)
- **Cơ chế xác thực:** Dùng `COMPOSIO_API_KEY` (lưu tại GitHub Secrets trong repo vận hành hoặc biến môi trường local, tuyệt đối không lưu vào chat/Drive/repo công khai) kết hợp OAuth liên kết tài khoản Facebook (quản lý nhiều Fanpage) và Pinterest/MXH.
- **Quy chuẩn gọi API Facebook:**
  - Khi liệt kê Fanpage (`auto_reply.py` / quét Page), bắt buộc gọi `FACEBOOK_LIST_MANAGED_PAGES` với `limit=100` kèm vòng lặp phân trang `after_cursor` để tránh lỗi cắt ở mốc 25 Page.
  - Khi bình luận đầu tiên gắn link UTM dưới bài Reels, bắt buộc dùng mã ghép `{page_id}_{post_id}` cho `object_id`.
  - Với Fanpage mới (`Stateside Dispatch`), áp dụng cơ chế nuôi sạch 7 ngày đầu (chỉ đăng ảnh gốc không thả link comment, từ Ngày 7 mới mở website/link).

## 2. Kết quả kiểm tra môi trường Local & MCP thực tế
- **Biến môi trường `COMPOSIO_API_KEY` local:** **KHÔNG CÓ** (đã kiểm tra `os.environ`, `~/.zprofile`, `.env` đều không tồn tại `COMPOSIO_API_KEY`).
- **Composio CLI local (`.venv/bin/composio`, `composio_core 0.3.11`):** Chạy `HOME=/tmp .venv/bin/composio whoami` trả về nguyên văn:
  ```text
  API Key: None
  ```
  Thư mục `~/.composio` và `/tmp/.composio` đều rỗng.
- **Composio MCP server trong phiên chat / `~/.gemini/config/mcp_config.json`:** **KHÔNG CÓ** (`mcp_config.json` không cấu hình `composio`, không có công cụ MCP `FACEBOOK_LIST_MANAGED_PAGES` khả dụng trong phiên làm việc).
- **Trạng thái gọi `FACEBOOK_LIST_MANAGED_PAGES` (`limit=100` + `after_cursor`):** **CHƯA THỰC THI ĐƯỢC** do thiếu cả `COMPOSIO_API_KEY` local lẫn MCP server Composio sống trong phiên chat. Do đó **chưa lấy được Tên Fanpage thật và Numeric Page ID thật của "Phố Nướng Đường Tàu"** từ 5 kết nối (`cheder-urna`, `glans-nesiot`, `pickstylego_fb`, `otiant-prest`, `ricrac-rillet`) qua API/MCP (tuân thủ không dùng placeholder như `pending_page_id_1`).

## 3. Hướng dẫn cho chủ máy (1 dòng cụ thể)
Lấy v3 API key từ `https://dashboard.composio.dev` nạp vào biến môi trường local (`export COMPOSIO_API_KEY="<key>"` trong terminal, không dán key vào chat/Drive) hoặc chạy qua Repo GitHub Actions dùng GitHub Secret `COMPOSIO_API_KEY` đúng như MWN.
