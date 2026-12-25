> [!IMPORTANT]
> **QUY TẮC BẮT BUỘC:** Trước khi triển khai bất kỳ công việc nào, Anty PHẢI đọc và học kỹ `CODE_MAP.md` và `CODE_MAP.json` trước để đi đúng hướng, đúng kiến trúc và tránh làm lệch hoặc trùng lặp.

# Code Map & Kiến trúc dự án: Phố Nướng Đường Tàu

## 1. Sơ đồ kiến trúc (Mermaid)

```mermaid
graph TD
    Gemini[Gemini Cloud] <-->|Bridge 01_To_Anty / 02_From_Anty| Anty[Anty Local Agent]
    Anty --> Workspace[Local Workspace: pho nuong duong tau]
    
    subgraph Core Resources
        Sheet[Google Sheet: Ke_Hoach_Marketing]
        Drive[Google Drive: 17 Video TikTok]
        Web[Website: phoduongtau.com]
    end

    subgraph Channels & Integration
        Workspace --> Web
        Workspace --> Sheet
        Workspace --> Drive
        
        Composio[Composio Hub: MCP/API Integration] -->|Tự động hóa MXH| Social[Mạng xã hội: FB, TikTok, IG, YT, Telegram, Zalo]
    end
```

## 2. Các Node & Thành phần chính
- **Web:** `https://phoduongtau.com/` (Địa chỉ: Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa).
- **Google Sheet:** `Ke_Hoach_Marketing_CSKH_Pho_Nuong_Duong_Tau` (38 đầu việc đa kênh).
- **Google Drive:** Kho 17 video TikTok (`1rL1MHASN8ytvIqK5QgKcPjvsAZrfWqYw`).
- **Composio Hub:** Cổng tích hợp tự động hóa qua MCP/API khi kết nối tài khoản MXH (Facebook, Instagram, YouTube, TikTok, Telegram...).
- **Bridge State:** `Gemini_Anty_Bridge` sync qua thư mục Google Drive cố định (`1t3-COhTxScquKTOFCNo3gjAjOJhZ1zhy`).

## 3. Tài nguyên gốc của quán (Đã lọc trùng)
- **Kho Media Chung** & **Video Recap 17-12 (1.07GB)** (Lưu ý: Không tải video nặng về local hay backup lại lên Drive để tiết kiệm dung lượng).
- **Thư mục Bài 3 / Bài 4** & **Google Doc Caption Bài Đăng**.
