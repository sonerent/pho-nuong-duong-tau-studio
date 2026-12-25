"""Script đăng bài chuẩn MWN cho Phố Nướng Đường Tàu (Nha Trang): mặc định DRY_RUN=true, nuôi sạch 7 ngày đầu không link và bình luận UTM bằng {page_id}_{post_id}."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from composio_client import (
    build_compound_post_id,
    build_utm_url,
    execute_tool,
    get_composio_api_key,
    list_managed_pages,
    send_telegram_alert,
)
from gemini_client import generate_post_caption, get_gemini_api_keys

CHANNELS_PATH = Path("data/channels.json")

DEFAULT_BRAND: dict[str, str] = {
    "name": "Phố Nướng Đường Tàu",
    "address": "Hẻm 29 Thái Nguyên, P. Nha Trang, Khánh Hòa (gần Nhà Thờ Núi)",
    "opening_hours": "16:00–24:00 hằng ngày",
    "price_range": "70.000–300.000 đ",
    "hotline_zalo": "096 291 91 08",
    "website": "https://phoduongtau.com/",
}

DEFAULT_HASHTAGS: list[str] = [
    "#PhoNuongDuongTau",
    "#QuanNuongNhaTrang",
    "#AmThucNhaTrang",
    "#AnGiNhaTrang",
    "#Hem29ThaiNguyen",
]


def is_dry_run() -> bool:
    return os.environ.get("DRY_RUN", "true").strip().lower() != "false"


def days_since_created(created_at_iso: str | None) -> int:
    if not created_at_iso:
        return 0
    try:
        dt = datetime.fromisoformat(created_at_iso.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - dt).days)
    except ValueError:
        return 0


def load_channels_config() -> dict[str, Any]:
    if not CHANNELS_PATH.exists():
        return {
            "brand": DEFAULT_BRAND,
            "local_hashtags": DEFAULT_HASHTAGS,
            "channels": [],
            "default_warmup_days": 7,
            "website": DEFAULT_BRAND["website"],
        }
    return json.loads(CHANNELS_PATH.read_text(encoding="utf-8"))


def build_nha_trang_post_message(
    brand: dict[str, str], hashtags: list[str], custom_message: str | None = None
) -> str:
    """Tạo nội dung bài đăng tiếng Việt tự nhiên cho khách địa phương Nha Trang & khách du lịch (không chèn link ngoài để đảm bảo quy tắc nuôi sạch)."""
    if custom_message and custom_message.strip():
        return custom_message.strip()

    name = brand.get("name") or DEFAULT_BRAND["name"]
    address = brand.get("address") or DEFAULT_BRAND["address"]
    hours = brand.get("opening_hours") or DEFAULT_BRAND["opening_hours"]
    price = brand.get("price_range") or DEFAULT_BRAND["price_range"]
    hotline = brand.get("hotline_zalo") or DEFAULT_BRAND["hotline_zalo"]
    tag_line = " ".join(hashtags or DEFAULT_HASHTAGS)

    return (
        f"Tối nay ăn gì ở trung tâm Nha Trang? Ghé ngay {name} lai rai đồ nướng thơm lừng cùng bạn bè và gia đình nhé!\n"
        f"📍 Địa chỉ: {address}\n"
        f"⏰ Giờ mở cửa: {hours}\n"
        f"💸 Giá tham khảo: {price}\n"
        f"📞 Đặt bàn / Zalo: {hotline}\n\n"
        f"{tag_line}"
    )


def build_first_comment_message(target_link: str, brand: dict[str, str]) -> str:
    """Tạo bình luận đầu tiên kèm link đặt bàn UTM (chỉ dùng sau khi Page qua giai đoạn nuôi sạch 7 ngày)."""
    hotline = brand.get("hotline_zalo") or DEFAULT_BRAND["hotline_zalo"]
    return (
        f"Mời bạn xem menu chi tiết & đặt bàn nhanh tại: {target_link}\n"
        f"Hoặc gọi/nhắn Zalo {hotline} để {brand.get('name') or DEFAULT_BRAND['name']} giữ bàn đẹp cho mình nhé!"
    )


def publish_for_channel(
    api_key: str,
    channel: dict[str, Any],
    default_warmup_days: int,
    website: str,
    utm: dict[str, str],
    brand: dict[str, str],
    hashtags: list[str],
    dry_run: bool,
) -> None:
    page_id = str(channel.get("page_id") or "").strip()
    conn_id = str(channel.get("connected_account_id") or "").strip()
    user_id = channel.get("user_id")
    if not page_id or not conn_id:
        print("Bỏ qua kênh chưa có page_id hoặc connected_account_id thật.")
        return

    warmup_days = int(channel.get("warmup_days", default_warmup_days))
    age_days = days_since_created(channel.get("created_at"))
    allow_link_comment = age_days >= warmup_days

    custom_message = channel.get("custom_message")
    post_message = None
    if not dry_run and not custom_message and get_gemini_api_keys():
        post_message = generate_post_caption(
            brand=brand,
            hashtags=hashtags,
            channel_name=str(channel.get("name") or page_id),
            platform="Facebook Fanpage",
        )
    if not post_message:
        post_message = build_nha_trang_post_message(
            brand=brand,
            hashtags=hashtags,
            custom_message=custom_message,
        )
    target_link = build_utm_url(
        channel.get("website") or website,
        {**utm, "utm_content": channel.get("code") or page_id},
    )

    if dry_run:
        planned_comment = (
            build_first_comment_message(target_link, brand)
            if allow_link_comment
            else "KHÔNG ĐÍNH LINK (đang trong 7 ngày nuôi Page sạch)"
        )
        print(
            f"[DRY_RUN] Page `{page_id}` | tuổi Page={age_days} ngày | warmup={warmup_days} ngày | "
            f"cho_phep_binh_luan_link={allow_link_comment} | bình luận dự kiến: {planned_comment}"
        )
        return

    pages = list_managed_pages(api_key, connected_account_id=conn_id, user_id=user_id)
    page_token = next(
        (p.get("access_token") for p in pages if str(p.get("id")) == page_id),
        None,
    )
    if not page_token:
        raise RuntimeError(f"Không tìm thấy quyền quản lý cho Page ID {page_id}.")

    post_res = execute_tool(
        api_key=api_key,
        tool_slug="FACEBOOK_CREATE_POST",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments={
            "page_id": page_id,
            "message": post_message,
            "published": True,
            "page_access_token": page_token,
        },
    )
    raw_post_id = (
        ((post_res.get("data") or {}).get("response_data") or {}).get("id")
        or (post_res.get("data") or {}).get("id")
        or ""
    )

    if allow_link_comment and raw_post_id:
        compound_id = build_compound_post_id(page_id, str(raw_post_id))
        execute_tool(
            api_key=api_key,
            tool_slug="FACEBOOK_CREATE_COMMENT",
            connected_account_id=conn_id,
            user_id=user_id,
            arguments={
                "object_id": compound_id,
                "message": build_first_comment_message(target_link, brand),
                "page_access_token": page_token,
            },
        )
        print(f"Đã đăng bài và bình luận link UTM thành công cho bài viết {compound_id}.")
    else:
        print(
            f"Đã đăng bài sạch (không kèm link trong {warmup_days} ngày đầu nuôi Page) cho Page {page_id}."
        )


def main() -> int:
    dry_run = is_dry_run()
    config = load_channels_config()
    raw_channels = config.get("channels") or []
    channels = (
        raw_channels.get("facebook_pages") or []
        if isinstance(raw_channels, dict)
        else raw_channels
    )
    brand = {**DEFAULT_BRAND, **(config.get("brand") or {})}
    hashtags = config.get("local_hashtags") or DEFAULT_HASHTAGS
    schedule_slots = (config.get("schedule_recommendations") or {}).get("publish_slots_vn") or []
    slots_text = ", ".join(s.get("time", "") for s in schedule_slots if s.get("time")) or "11:00, 16:30, 19:30"

    print(
        f"Khởi chạy publish_posts.py — Thị trường: {config.get('market', 'Trung tâm Nha Trang, Việt Nam')} | "
        f"Khung giờ gợi ý (VN): {slots_text} | DRY_RUN={dry_run} | số kênh={len(channels)}"
    )
    if not channels:
        print(
            "Chưa có Fanpage nào trong data/channels.json. Chạy workflow list-fanpages-check.yml trước để lấy Numeric Page ID thật."
        )
        return 0

    try:
        api_key = "" if dry_run else get_composio_api_key()
        for ch in channels:
            publish_for_channel(
                api_key=api_key,
                channel=ch,
                default_warmup_days=int(config.get("default_warmup_days", 7)),
                website=config.get("website") or brand["website"],
                utm=config.get("utm") or {"utm_source": "facebook", "utm_medium": "social"},
                brand=brand,
                hashtags=hashtags,
                dry_run=dry_run,
            )
    except Exception as exc:
        msg = f"[Phố Nướng Đường Tàu][publish-posts] Lỗi thực thi: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
