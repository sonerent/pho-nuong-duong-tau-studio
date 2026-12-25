# BÁO CÁO TIẾN ĐỘ TASK 10: THIẾT LẬP GITHUB ACTIONS 24/7 CHUẨN MWN

- **Dự án:** Phố Nướng Đường Tàu (`https://phoduongtau.com/`)
- **Task ID:** `TASK_20261225_10_GITHUB_ACTIONS_24_7`
- **Chế độ:** `STEP_BY_STEP_WITH_CONFIRMATION`
- **Thời gian cập nhật:** 2026-12-25 13:50 (+07:00)

---

## 1. Kết quả Bước 1 — Kiểm tra Git & GitHub CLI (`gh`)
- `git --version`: `git version 2.50.1 (Apple Git-155)` (Đã có sẵn).
- `gh --version` & `gh auth status`: **Chưa cài đặt `gh`** (`command not found: gh`; `/usr/local/bin/brew` có sẵn).
- Thư mục `/Users/hongson/Downloads/pho nuong duong tau`: **Chưa khởi tạo Git repository** (`not a git repository`) và chưa nối remote GitHub.
- **Đề xuất tên Public GitHub Repo:** `pho-nuong-duong-tau-studio` (Public để được miễn phí không giới hạn phút chạy GitHub Actions theo chuẩn MWN). Đang chờ chủ máy xác nhận trước khi `git init` & tạo repo.

## 2. Kết quả Bước 2 — Khởi tạo cấu trúc Workflow chuẩn MWN (Local)
Đã tạo đầy đủ các tệp khung tại workspace (chưa bật đăng bài công khai, mặc định `DRY_RUN=true`):
- `.gitignore`: Chặn tuyệt đối `.env`, `*.key`, `*.pem`, `*credentials*`, `*service_account*`, `*.command`, `.venv/`, `__pycache__/`, `node_modules/`, `*.mp4`, `*.zip`, `tmp/`.
- `requirements.txt`: Khai báo `requests>=2.31.0`.
- `data/channels.json`: Khung cấu hình kênh (`default_warmup_days: 7`, không chứa placeholder Page ID).
- `scripts/composio_client.py`: Module dùng chung gọi Composio API v3 (`FACEBOOK_LIST_MANAGED_PAGES` với `limit=100` + vòng lặp `after_cursor`, tự lọc bỏ token/secret khỏi log, hỗ trợ `{page_id}_{post_id}` & Telegram alert).
- `scripts/list_fanpages.py`, `scripts/publish_posts.py`, `scripts/auto_reply_cskh.py`: Đã vượt qua kiểm tra `py_compile` và smoke test `DRY_RUN=true`.
- `.github/workflows/` (đồng bộ khóa `concurrency.group: pho-nuong-data-write`, `cancel-in-progress: false`, kích hoạt qua `workflow_dispatch`):
  1. `list-fanpages-check.yml`: Quét danh sách Fanpage thật (Read-only, xuất artifact đã lọc token).
  2. `publish-posts.yml`: Khung đăng bài chuẩn MWN (`DRY_RUN=true` mặc định, nuôi sạch 7 ngày đầu không link, sau 7 ngày bình luận UTM bằng `{page_id}_{post_id}`).
  3. `auto-reply-cskh.yml`: Khung CSKH tự động (`DRY_RUN=true` mặc định, lọc bỏ bình luận tiêu cực/chửi bới).

## 3. Hướng dẫn Bước 3 — Nạp GitHub Secrets (An toàn tuyệt đối)
**Tuyệt đối KHÔNG dán giá trị key/token vào chat hoặc Google Drive.** Sau khi tạo xong repo `pho-nuong-duong-tau-studio` và push code, chủ máy nạp tại:
`Repo Settings -> Secrets and variables -> Actions -> New repository secret` (hoặc chạy `gh secret set <TEN_BIEN>` trong Terminal):
- **Bắt buộc:** `COMPOSIO_API_KEY` (v3 API key từ `https://dashboard.composio.dev`).
- **Tùy chọn:** `GEMINI_API_KEYS` (3–5 key cách nhau bằng dấu phẩy), `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.

## 4. Chuẩn bị Bước 4 — Chạy thử Read-Only & Lịch `cron-job.org` 24/7
- **Chạy thử ngay sau khi nạp `COMPOSIO_API_KEY`:** Vào tab **Actions** -> chọn **List Fanpages Check (Read-Only)** -> bấm **Run workflow** để lấy Numeric Page ID thật của Phố Nướng Đường Tàu.
- **Bảng hướng dẫn `cron-job.org` (Miễn phí, múi giờ `Asia/Ho_Chi_Minh`, gọi GitHub `workflow_dispatch` thay cho `on: schedule`):**
  - Endpoint mẫu: `https://api.github.com/repos/<OWNER>/pho-nuong-duong-tau-studio/actions/workflows/<WORKFLOW_FILE>/dispatches`
  - Method: `POST` | Header: `Authorization: Bearer <GITHUB_PAT>` + `Accept: application/vnd.github+json` | Body: `{"ref":"main","inputs":{"dry_run":true}}` (chỉ đổi `false` khi đã điền Page ID thật và hoàn tất kiểm thử).
  - Lịch gợi ý:
    - `publish-posts.yml`: Khung giờ vàng ăn uống (ví dụ 10:30, 16:30, 19:00 giờ VN).
    - `auto-reply-cskh.yml`: Mỗi 1–2 giờ trong khung giờ quán hoạt động (09:00–22:00 giờ VN).
