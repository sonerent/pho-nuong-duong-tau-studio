# BÁO CÁO TASK 11: KHỞI TẠO GIT REPO & BẢN ĐỊA HÓA NHA TRANG

- **Dự án:** Phố Nướng Đường Tàu (`https://phoduongtau.com/`)
- **Task ID:** `TASK_20261225_11_INIT_REPO_AND_NHA_TRANG_LOCALIZATION`
- **Thời gian:** 2026-12-25 13:53 (+07:00)
- **Public Repo dự kiến:** `pho-nuong-duong-tau-studio`

---

## 1. Bản địa hóa thị trường Trung tâm Nha Trang, Việt Nam
Đã cập nhật đồng bộ `data/channels.json`, `scripts/publish_posts.py`, và `scripts/auto_reply_cskh.py`:
- **Ngôn ngữ:** 100% tiếng Việt tự nhiên, thân thiện cho cả khách địa phương Nha Trang và khách du lịch.
- **Thông tin chuẩn:** Phố Nướng Đường Tàu | Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa (gần Nhà Thờ Núi) | 16:00–24:00 hằng ngày | Giá 70.000–300.000 đ | Hotline/Zalo: `096 291 91 08` | Web: `https://phoduongtau.com/`.
- **Khung giờ gợi ý (`Asia/Ho_Chi_Minh`):**
  - Đăng bài: `11:00` (hẹn tối), `16:30` (mở quán / tan làm), `19:30` (cao điểm ăn tối & nhóm bạn).
  - CSKH auto-reply: `10:00–23:30 hằng ngày` (bao phủ đặt bàn trước & giờ mở cửa cao điểm đến 24:00).
- **Hashtag địa phương:** `#PhoNuongDuongTau #QuanNuongNhaTrang #AmThucNhaTrang #AnGiNhaTrang #Hem29ThaiNguyen`.
- **An toàn MWN:** Giữ nguyên `DRY_RUN=true` mặc định, nuôi sạch 7 ngày đầu không link cho Page mới, bình luận đầu gắn link UTM dùng `{page_id}_{post_id}`, bỏ qua bình luận tiêu cực/chửi bới.

## 2. Kiểm thử (`py_compile` + Smoke Test `DRY_RUN=true`)
- `py_compile` toàn bộ 4 script trong `scripts/`: **PASS**.
- Smoke test `DRY_RUN=true` (`publish_posts.py`, `auto_reply_cskh.py`) và kiểm tra logic nội dung bài viết / bình luận UTM / CSKH / lọc tiêu cực: **PASS**.

## 3. GitHub CLI & Git Repo Local
- **Cài đặt `gh`:** Đã cài thành công `gh version 2.75.1` qua Homebrew.
- **Git init & bảo mật:** Đã khởi tạo nhánh `main` tại `/Users/hongson/Downloads/pho nuong duong tau`, rà soát `.gitignore` và `git status` — bảo đảm **KHÔNG dính** `.env`, API key, token, credentials, `*.command`, `*.zip` hay file `.mp4` nặng.
- **Trạng thái `gh auth status`:** Chưa đăng nhập GitHub (`You are not logged into any GitHub hosts`).

## 4. Bước chờ chủ máy thực hiện (1 lần duy nhất)
1. Chạy `gh auth login` (hoặc tạo repo Public trống `pho-nuong-duong-tau-studio` trên GitHub.com).
2. Chạy lệnh tạo & push 1 lần duy nhất (tại thư mục dự án):
   `gh repo create pho-nuong-duong-tau-studio --public --source=. --remote=origin --push`
3. Sau khi push, nạp secret `COMPOSIO_API_KEY` (và các secret tùy chọn) vào GitHub Actions để chạy `list-fanpages-check.yml`.

*Cam kết bảo mật: Báo cáo không chứa bất kỳ secret, token hay API key nào.*
