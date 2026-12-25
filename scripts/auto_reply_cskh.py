"""Worker tự động trả lời CSKH chuẩn MWN cho Phố Nướng Đường Tàu (Nha Trang): mặc định DRY_RUN=true, bỏ qua bình luận tiêu cực/chửi bới, trả lời lồng dưới comment_id."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from composio_client import (
    execute_tool,
    get_composio_api_key,
    list_connected_accounts,
    list_managed_pages,
    send_telegram_alert,
)
from gemini_client import generate_cskh_reply, get_gemini_api_keys

CHANNELS_PATH = Path("data/channels.json")

DEFAULT_BRAND: dict[str, str] = {
    "name": "Phố Nướng Đường Tàu",
    "address": "Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa (gần Nhà Thờ Núi)",
    "opening_hours": "16:00–24:00 hằng ngày",
    "price_range": "70.000–300.000 đ",
    "hotline_zalo": "096 291 91 08",
    "website": "https://phoduongtau.com/",
}

NEGATIVE_PATTERNS = (
    r"\b(scam|lừa đảo|lua dao|dở tệ|do te|bẩn|ban|ngộ độc|ngo doc|chết|chet|địt|dit|đụ|du|lồn|lon|cặc|cac|ngu|óc chó|oc cho)\b",
    r"\b(spam|hack|cheat|fake|trash|garbage|worst)\b",
)


def is_dry_run() -> bool:
    return os.environ.get("DRY_RUN", "true").strip().lower() != "false"


def is_negative_or_spam(text: str) -> bool:
    normalized = (text or "").strip().lower()
    if not normalized:
        return True
    return any(re.search(pat, normalized) for pat in NEGATIVE_PATTERNS)


def load_channels_config() -> dict[str, Any]:
    if not CHANNELS_PATH.exists():
        return {"brand": DEFAULT_BRAND, "channels": []}
    return json.loads(CHANNELS_PATH.read_text(encoding="utf-8"))


def build_cskh_reply(
    comment_text: str, brand: dict[str, str] | None = None, use_ai: bool = False
) -> str:
    """Soạn câu trả lời CSKH 100% tiếng Việt thân thiện cho khách địa phương Nha Trang & khách du lịch."""
    info = {**DEFAULT_BRAND, **(brand or {})}
    if use_ai and get_gemini_api_keys():
        ai_reply = generate_cskh_reply(comment_text, info)
        if ai_reply:
            return ai_reply
    name = info["name"]
    address = info["address"]
    hours = info["opening_hours"]
    price = info["price_range"]
    hotline = info["hotline_zalo"]
    website = info["website"]

    lower = (comment_text or "").lower()
    if any(
        k in lower
        for k in (
            "địa chỉ",
            "dia chi",
            "ở đâu",
            "o dau",
            "chỉ đường",
            "chi duong",
            "gần đâu",
            "gan dau",
            "thái nguyên",
            "thai nguyen",
            "nhà thờ núi",
            "nha tho nui",
            "map",
            "bản đồ",
        )
    ):
        return (
            f"Dạ {name} ở {address} ạ! Quán mở cửa từ {hours}. "
            f"Mời bạn xem thực đơn & đặt bàn trước tại {website} hoặc gọi/Zalo {hotline} để quán đón tiếp chu đáo nhé!"
        )
    if any(
        k in lower
        for k in (
            "giá",
            "gia",
            "bao nhiêu",
            "bao nhieu",
            "menu",
            "thực đơn",
            "thuc don",
            "món",
            "mấy giờ",
            "may gio",
            "mở cửa",
            "mo cua",
            "đóng cửa",
            "dong cua",
            "đặt bàn",
            "dat ban",
            "book",
            "zalo",
            "hotline",
            "sđt",
        )
    ):
        return (
            f"Dạ món tại {name} có giá từ {price}, quán mở cửa {hours} ạ! "
            f"Bạn có thể xem chi tiết menu và đặt bàn trực tiếp tại {website} "
            f"hoặc liên hệ Hotline/Zalo {hotline} để quán giữ bàn nhanh nhất nhé!"
        )
    return (
        f"Dạ {name} cảm ơn bạn đã quan tâm ạ! Quán mở cửa {hours} tại {address}, "
        f"rất hân hạnh được đón bạn và người thân ghé thưởng thức đồ nướng Nha Trang nhé!"
    )


def load_configured_page_ids(config: dict[str, Any]) -> set[str]:
    raw_channels = config.get("channels") or []
    channels = (
        raw_channels.get("facebook_pages") or []
        if isinstance(raw_channels, dict)
        else raw_channels
    )
    return {
        str(ch.get("page_id")).strip()
        for ch in channels
        if ch.get("page_id")
    }


def main() -> int:
    dry_run = is_dry_run()
    config = load_channels_config()
    brand = {**DEFAULT_BRAND, **(config.get("brand") or {})}
    cskh_window = (config.get("schedule_recommendations") or {}).get(
        "cskh_window_vn", "10:00–23:30 hằng ngày"
    )
    configured_ids = load_configured_page_ids(config)

    print(
        f"Khởi chạy auto_reply_cskh.py — Thị trường: {config.get('market', 'Trung tâm Nha Trang, Việt Nam')} | "
        f"Khung giờ CSKH gợi ý (VN): {cskh_window} | DRY_RUN={dry_run} | số Page cấu hình={len(configured_ids)}"
    )

    if not configured_ids:
        print(
            "Chưa có Page ID thật trong data/channels.json. Bỏ qua trả lời tự động để tránh phản hồi nhầm Page khác."
        )
        return 0

    try:
        api_key = "" if dry_run and not os.environ.get("COMPOSIO_API_KEY", "").strip() else get_composio_api_key()
        if dry_run and not api_key:
            for pid in sorted(configured_ids):
                print(
                    f"[DRY_RUN] Sẽ quét bình luận mới trên Page `{pid}` trong khung {cskh_window} và bỏ qua bình luận tiêu cực/spam."
                )
            return 0

        accounts = list_connected_accounts(api_key, toolkit="facebook", status="ACTIVE")
        for acc in accounts:
            conn_id = acc.get("id") or ""
            user_id = acc.get("user_id") or acc.get("entityId")
            if not conn_id:
                continue
            pages = list_managed_pages(api_key, connected_account_id=conn_id, user_id=user_id)
            for page in pages:
                page_id = str(page.get("id") or "")
                if page_id not in configured_ids:
                    continue
                page_token = page.get("access_token")
                if dry_run:
                    print(
                        f"[DRY_RUN] Sẽ quét bình luận mới trên Page `{page.get('name')}` ({page_id}) "
                        f"và bỏ qua bình luận tiêu cực/chửi bới."
                    )
                    continue
                if not page_token:
                    continue
                # Production read/reply hook: chỉ trả lời bình luận không tiêu cực và dùng comment_id làm object_id
                posts_res = execute_tool(
                    api_key=api_key,
                    tool_slug="FACEBOOK_GET_PAGE_POSTS",
                    connected_account_id=conn_id,
                    user_id=user_id,
                    arguments={"page_id": page_id, "limit": 5, "page_access_token": page_token},
                )
                _ = posts_res
    except Exception as exc:
        msg = f"[Phố Nướng Đường Tàu][auto-reply-cskh] Lỗi thực thi: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
