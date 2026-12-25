"""Client gọi Gemini API với cơ chế xoay vòng GEMINI_API_KEYS tự động cho Phố Nướng Đường Tàu."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any

import requests

DEFAULT_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
GEMINI_ENDPOINT_TMPL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def get_gemini_api_keys() -> list[str]:
    """Đọc danh sách key từ GEMINI_API_KEYS (phân tách bằng dấu phẩy/xuống dòng) hoặc GEMINI_API_KEY."""
    raw = os.environ.get("GEMINI_API_KEYS", "") or os.environ.get("GEMINI_API_KEY", "")
    parts = [p.strip() for p in re.split(r"[,;\n\r]+", raw) if p.strip()]
    # Loại bỏ trùng lặp nhưng giữ nguyên thứ tự
    seen: set[str] = set()
    unique: list[str] = []
    for key in parts:
        if key not in seen:
            seen.add(key)
            unique.append(key)
    return unique


def generate_text(prompt: str, temperature: float = 0.8, max_tokens: int = 512) -> str | None:
    """Gọi Gemini API và tự động xoay vòng qua tất cả key nếu gặp lỗi quota/429/403/5xx."""
    keys = get_gemini_api_keys()
    if not keys:
        return None

    # Xoay vị trí bắt đầu theo giờ UTC để phân tải đều giữa các key
    start_idx = datetime.now(timezone.utc).hour % len(keys)
    ordered_indices = [(start_idx + i) % len(keys) for i in range(len(keys))]

    payload: dict[str, Any] = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    for idx in ordered_indices:
        api_key = keys[idx]
        try:
            resp = requests.post(
                GEMINI_ENDPOINT_TMPL.format(model=DEFAULT_GEMINI_MODEL),
                params={"key": api_key},
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=30,
            )
            if resp.status_code in {401, 403, 429, 500, 502, 503, 504}:
                print(
                    f"[Gemini] Key #{idx + 1}/{len(keys)} gặp HTTP {resp.status_code}, xoay sang key kế tiếp..."
                )
                continue
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                continue
            parts = ((candidates[0].get("content") or {}).get("parts") or [])
            text = "".join(str(p.get("text") or "") for p in parts).strip()
            if text:
                return text
        except requests.RequestException as exc:
            # Không in URL có chứa ?key=
            print(
                f"[Gemini] Key #{idx + 1}/{len(keys)} lỗi kết nối ({type(exc).__name__}), xoay sang key kế tiếp..."
            )
            continue

    return None


def generate_post_caption(
    brand: dict[str, str],
    hashtags: list[str],
    channel_name: str,
    platform: str = "facebook",
) -> str | None:
    """Sinh caption bài đăng tiếng Việt tự nhiên cho khách Nha Trang & khách du lịch."""
    tag_line = " ".join(hashtags)
    prompt = (
        f"Bạn là người quản lý truyền thông của quán '{brand.get('name', 'Phố Nướng Đường Tàu')}' "
        f"tại Trung tâm Nha Trang.\n"
        f"Thông tin quán:\n"
        f"- Địa chỉ: {brand.get('address', 'Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa (gần Nhà Thờ Núi)')}\n"
        f"- Giờ mở cửa: {brand.get('opening_hours', '16:00–24:00 hằng ngày')}\n"
        f"- Giá: {brand.get('price_range', '70.000–300.000 đ')}\n"
        f"- Hotline/Zalo đặt bàn: {brand.get('hotline_zalo', '096 291 91 08')}\n\n"
        f"Hãy viết 1 bài đăng ngắn (80-140 từ) bằng tiếng Việt tự nhiên, gần gũi, hấp dẫn cho kênh "
        f"{platform} ({channel_name}) nhắm tới khách địa phương Nha Trang và khách du lịch.\n"
        f"Quy tắc bắt buộc:\n"
        f"1. KHÔNG chèn bất kỳ đường link URL/website nào trong nội dung bài.\n"
        f"2. Có đủ địa chỉ, giờ mở cửa, hotline/Zalo.\n"
        f"3. Cuối bài giữ nguyên bộ hashtag: {tag_line}\n"
        f"Chỉ trả về đúng nội dung bài đăng, không giải thích thêm."
    )
    return generate_text(prompt, temperature=0.85, max_tokens=450)


def generate_cskh_reply(comment_text: str, brand: dict[str, str]) -> str | None:
    """Sinh câu trả lời CSKH ngắn gọn, lịch sự 100% tiếng Việt."""
    prompt = (
        f"Bạn là nhân viên CSKH của '{brand.get('name', 'Phố Nướng Đường Tàu')}'.\n"
        f"Thông tin quán: Địa chỉ {brand.get('address')}, mở cửa {brand.get('opening_hours')}, "
        f"giá {brand.get('price_range')}, Hotline/Zalo {brand.get('hotline_zalo')}, web {brand.get('website')}.\n"
        f"Bình luận của khách: {comment_text!r}\n\n"
        f"Hãy viết câu trả lời CSKH ngắn gọn (1-3 câu), thân thiện, xưng 'Dạ' / 'quán', "
        f"trả lời đúng trọng tâm câu hỏi và mời khách ghé quán hoặc đặt bàn. Chỉ trả về nội dung trả lời."
    )
    return generate_text(prompt, temperature=0.5, max_tokens=220)
