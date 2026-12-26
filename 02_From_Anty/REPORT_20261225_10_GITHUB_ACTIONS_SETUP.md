# BÁO CÁO HOÀN TẤT TASK 10: THIẾT LẬP GITHUB ACTIONS 24/7 CHUẨN MWN

- **Dự án:** Phố Nướng Đường Tàu (`https://phoduongtau.com/`)
- **Task ID:** `TASK_20261225_10_GITHUB_ACTIONS_24_7`
- **Public Repo:** `https://github.com/sonerent/pho-nuong-duong-tau-studio` (nhánh `main`)
- **Thời gian cập nhật:** 2026-12-26 10:44 (+07:00)

---

## 1. Bước 1 — GitHub CLI (`gh`) & Repo Public
- `git --version`: `git version 2.50.1 (Apple Git-155)`
- `gh --version`: `gh version 2.75.1` — đã đăng nhập tài khoản `sonerent` (có quyền `repo`, `workflow`).
- **GitHub Repo:** `sonerent/pho-nuong-duong-tau-studio` (`PUBLIC`, miễn phí không giới hạn phút GitHub Actions chuẩn MWN).

## 2. Bước 2 — Cấu trúc Workflow & Bảo mật `.gitignore`
- `.gitignore`: Chặn tuyệt đối `.env`, `.env.*`, `*.key`, `*.pem`, `*credentials*`, `*service_account*`, `*.command`, `.venv/`, `__pycache__/`, `node_modules/`, `*.mp4`, `*.zip`, `tmp/`.
- `.github/workflows/` — cả 3 workflow đều dùng `workflow_dispatch` và đồng bộ `concurrency.group: pho-nuong-data-write` (`cancel-in-progress: false`):
  1. `list-fanpages-check.yml`: Quét toàn bộ kết nối & Fanpage Facebook (Read-only).
  2. `publish-posts.yml`: Đăng bài chuẩn MWN (`DRY_RUN=true` mặc định, nuôi sạch 7 ngày đầu không link, sau 7 ngày bình luận link UTM bằng `{page_id}_{post_id}`).
  3. `auto-reply-cskh.yml`: CSKH tự động (`DRY_RUN=true` mặc định, bỏ qua bình luận tiêu cực/spam).

## 3. Bước 3 — Trạng thái GitHub Secrets (An toàn tuyệt đối)
*Chỉ ghi tên biến, tuyệt đối không lưu hay in giá trị key/token.*
- **Đã nạp trên GitHub Secrets:** `COMPOSIO_API_KEY`, `GEMINI_API_KEYS`.
- **Tùy chọn (chưa nạp, nạp nếu muốn nhận cảnh báo lỗi qua Telegram):** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.

## 4. Bước 4 — Kết quả chạy thử Read-Only & Lịch `cron-job.org` 24/7
- **Kiểm tra local (`.venv`):** `py_compile` & smoke test `DRY_RUN=true` (`publish_posts.py`, `auto_reply_cskh.py`, `publish_social_media.py`) **PASS**.
- **Kiểm tra trên GitHub Actions:**
  - `list-fanpages-check.yml` (Run `51892051020`, `2026-12-26`): **PASS (`success`)** — ghi nhận 6 kết nối ACTIVE (3 Facebook, 1 Instagram, 1 YouTube, 1 TikTok) và 6 Fanpage Phố Nướng Đường Tàu đã ánh xạ trong `data/channels.json`:
    - `Phố Ẩm Thực Đường Tàu` (`1252041551327393`)
    - `Phố đường tàu` (`1407423245789721`)
    - `Caffe đường tàu Nha Trang` (`1491165810736207`)
    - `Ăn đêm đường tàu` (`1409921325539326`)
    - `Ẩm thực đường tàu` (`1505364902654132`)
    - `Chợ đêm đường tàu` (`1487579207764283`)
  - `publish-posts.yml` (Run `51754526965`) & `auto-reply-cskh.yml` (Run `51756703397`) với `DRY_RUN=true`: **PASS (`success`)**.

### Bảng hướng dẫn gắn `cron-job.org` 24/7 (Thay cho `on: schedule`)
- **Múi giờ:** `Asia/Ho_Chi_Minh` | **Method:** `POST`
- **Headers:**
  - `Accept`: `application/vnd.github+json`
  - `Authorization`: `Bearer <GITHUB_PAT_QUYEN_WORKFLOW>` (tự dán trực tiếp trên `cron-job.org`)
  - `Content-Type`: `application/json`

| Workflow | Endpoint `workflow_dispatch` | Lịch gợi ý (Giờ VN) | Body mẫu (an toàn -> chạy thật) |
| :--- | :--- | :--- | :--- |
| `publish-posts.yml` | `https://api.github.com/repos/sonerent/pho-nuong-duong-tau-studio/actions/workflows/publish-posts.yml/dispatches` | `11:00`, `16:30`, `19:30` hằng ngày | `{"ref":"main","inputs":{"dry_run":true,"platforms":"facebook"}}` (đổi `false` khi mở đăng thật) |
| `auto-reply-cskh.yml` | `https://api.github.com/repos/sonerent/pho-nuong-duong-tau-studio/actions/workflows/auto-reply-cskh.yml/dispatches` | Mỗi 1 giờ từ `10:00–23:00` hằng ngày | `{"ref":"main","inputs":{"dry_run":true}}` (đổi `false` khi mở CSKH thật) |
