# BÁO CÁO TASK 11: KHỞI TẠO GIT REPO & BẢN ĐỊA HÓA NHA TRANG

- **Dự án:** Phố Nướng Đường Tàu (`https://phoduongtau.com/`)
- **Task ID:** `TASK_20261225_11_INIT_REPO_AND_NHA_TRANG_LOCALIZATION`
- **Thời gian cập nhật:** 2026-12-26 10:45 (+07:00)
- **Public Repo:** `https://github.com/sonerent/pho-nuong-duong-tau-studio`

---

## 1. Bản địa hóa thị trường Trung tâm Nha Trang, Việt Nam
Đã kiểm tra & đồng bộ đầy đủ `data/channels.json`, `scripts/publish_posts.py`, và `scripts/auto_reply_cskh.py`:
- **Ngôn ngữ:** 100% tiếng Việt tự nhiên, thân thiện cho cả khách địa phương Nha Trang và khách du lịch.
- **Thông tin chuẩn:** Phố Nướng Đường Tàu | Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa (gần Nhà Thờ Núi) | 16:00–24:00 hằng ngày | Giá 70.000–300.000 đ | Hotline/Zalo: `096 291 91 08` | Web: `https://phoduongtau.com/`.
- **Khung giờ gợi ý (`Asia/Ho_Chi_Minh`):**
  - Đăng bài: `11:00` (gợi ý hẹn tối), `16:30` (mở quán / tan làm), `19:30` (cao điểm ăn tối & nhóm bạn).
  - CSKH auto-reply (`cskh_window_vn` trong `data/channels.json`): `10:00–23:30 hằng ngày` (bao phủ đặt bàn trước & giờ cao điểm mở cửa đến 24:00).
- **Hashtag địa phương:** `#PhoNuongDuongTau #QuanNuongNhaTrang #AmThucNhaTrang #AnGiNhaTrang #Hem29ThaiNguyen`.
- **An toàn MWN:** Giữ nguyên `DRY_RUN=true` mặc định, nuôi sạch 7 ngày đầu không link cho Page mới, bình luận đầu gắn link UTM dùng `{page_id}_{post_id}`, bỏ qua bình luận tiêu cực/chửi bới.

## 2. Kiểm thử (`py_compile` + Smoke Test `DRY_RUN=true`)
- `json.tool` kiểm tra `data/channels.json`: **PASS**.
- `py_compile` toàn bộ 6 script trong `scripts/`: **PASS**.
- Smoke test `DRY_RUN=true` (`publish_posts.py`, `publish_social_media.py`, `auto_reply_cskh.py`) và unit assertions (bài viết Nha Trang, link UTM, `{page_id}_{post_id}`, trả lời CSKH, lọc bình luận tiêu cực): **PASS**.

## 3. GitHub CLI & Git Repo Local
- **GitHub CLI (`gh`):** Đã cài (`gh` qua Homebrew) và đã đăng nhập tài khoản `sonerent` (scope: `gist`, `read:org`, `repo`, `workflow`).
- **Git repo & bảo mật:** Nhánh `main` đã kết nối `origin` (`https://github.com/sonerent/pho-nuong-duong-tau-studio.git`). Đã rà soát `.gitignore` và `git ls-files` — **KHÔNG dính** `.env`, API key, token, credentials, `*.command`, `*.zip` hay file `.mp4` nặng.

*Cam kết bảo mật: Báo cáo không chứa bất kỳ secret, token hay API key nào.*
