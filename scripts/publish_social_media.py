"""Script tự động đăng video/bài viết đa kênh (TikTok, YouTube, Instagram) qua Composio v3 cho Phố Nướng Đường Tàu."""

from __future__ import annotations

import os
import sys
import time
from typing import Any

from composio_client import (
    execute_tool,
    get_composio_api_key,
    send_telegram_alert,
)
from gemini_client import generate_post_caption, get_gemini_api_keys
from publish_posts import (
    DEFAULT_BRAND,
    DEFAULT_HASHTAGS,
    build_nha_trang_post_message,
    is_dry_run,
    load_channels_config,
)


def _extract_response_data(res: dict[str, Any]) -> dict[str, Any]:
    data = res.get("data") if isinstance(res, dict) else {}
    if isinstance(data, dict) and isinstance(data.get("response_data"), dict):
        return data["response_data"]
    return data if isinstance(data, dict) else {}


def publish_tiktok(
    api_key: str,
    account: dict[str, Any],
    caption: str,
    video_url: str,
    dry_run: bool,
) -> None:
    """Đăng video lên TikTok qua Composio v3 (Upload -> Fetch Status -> Publish)."""
    conn_id = str(account.get("connected_account_id") or "").strip()
    user_id = account.get("user_id")
    if not conn_id:
        print("Bỏ qua tài khoản TikTok chưa có connected_account_id.")
        return

    if dry_run:
        print(
            f"[DRY_RUN][TikTok] conn_id={conn_id} | video_url={video_url or '(chưa truyền)'} | "
            f"caption_preview={caption[:80]!r}"
        )
        return

    if not video_url:
        print("Bỏ qua TikTok vì chưa cung cấp VIDEO_URL công khai (.mp4).")
        return

    upload_res = execute_tool(
        api_key=api_key,
        tool_slug="TIKTOK_UPLOAD_VIDEO",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments={
            "video_url": video_url,
            "source": "PULL_FROM_URL",
        },
    )
    upload_data = _extract_response_data(upload_res)
    publish_id = str(upload_data.get("publish_id") or upload_data.get("id") or "").strip()

    if publish_id:
        for _ in range(5):
            status_res = execute_tool(
                api_key=api_key,
                tool_slug="TIKTOK_FETCH_PUBLISH_STATUS",
                connected_account_id=conn_id,
                user_id=user_id,
                arguments={"publish_id": publish_id},
            )
            status_data = _extract_response_data(status_res)
            status_val = str(status_data.get("status") or "").upper()
            if status_val in {"PUBLISH_COMPLETE", "SEND_TO_USER_INBOX", "SUCCESS"}:
                break
            if status_val == "FAILED":
                raise RuntimeError(f"TikTok upload failed: {status_data}")
            time.sleep(3)

        execute_tool(
            api_key=api_key,
            tool_slug="TIKTOK_PUBLISH_VIDEO",
            connected_account_id=conn_id,
            user_id=user_id,
            arguments={
                "publish_id": publish_id,
                "caption": caption[:2200],
                "privacy_level": "PUBLIC_TO_EVERYONE",
            },
        )
    print(f"Đã xử lý đăng TikTok thành công (conn_id={conn_id}, publish_id={publish_id}).")


def publish_youtube(
    api_key: str,
    account: dict[str, Any],
    title: str,
    description: str,
    hashtags: list[str],
    video_url: str,
    dry_run: bool,
) -> None:
    """Đăng video / Shorts lên YouTube qua Composio v3."""
    conn_id = str(account.get("connected_account_id") or "").strip()
    user_id = account.get("user_id")
    if not conn_id:
        print("Bỏ qua kênh YouTube chưa có connected_account_id.")
        return

    clean_tags = [t.lstrip("#") for t in hashtags]
    if dry_run:
        print(
            f"[DRY_RUN][YouTube] conn_id={conn_id} | title={title[:60]!r} | "
            f"video_url={video_url or '(chưa truyền)'} | tags={clean_tags}"
        )
        return

    if not video_url:
        print("Bỏ qua YouTube vì chưa cung cấp VIDEO_URL công khai (.mp4).")
        return

    execute_tool(
        api_key=api_key,
        tool_slug="YOUTUBE_UPLOAD_VIDEO",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments={
            "title": title[:100],
            "description": description[:5000],
            "tags": clean_tags,
            "privacyStatus": "public",
            "videoFile": video_url,
        },
    )
    print(f"Đã gửi yêu cầu đăng YouTube thành công (conn_id={conn_id}).")


def publish_instagram(
    api_key: str,
    account: dict[str, Any],
    caption: str,
    video_url: str,
    image_url: str,
    dry_run: bool,
) -> None:
    """Đăng bài hoặc Reels lên Instagram Business qua Composio v3."""
    conn_id = str(account.get("connected_account_id") or "").strip()
    user_id = account.get("user_id")
    if not conn_id:
        print("Bỏ qua tài khoản Instagram chưa có connected_account_id.")
        return

    media_type = "REELS" if video_url else ("IMAGE" if image_url else "")
    if dry_run:
        print(
            f"[DRY_RUN][Instagram] conn_id={conn_id} | media_type={media_type or '(chưa truyền media)'} | "
            f"caption_preview={caption[:80]!r}"
        )
        return

    if not media_type:
        print("Bỏ qua Instagram vì chưa cung cấp VIDEO_URL hoặc IMAGE_URL công khai.")
        return

    user_info = execute_tool(
        api_key=api_key,
        tool_slug="INSTAGRAM_GET_USER_INFO",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments={},
    )
    ig_user_id = str(_extract_response_data(user_info).get("id") or "").strip()
    if not ig_user_id:
        raise RuntimeError("Không lấy được Instagram Business User ID.")

    container_args: dict[str, Any] = {
        "ig_user_id": ig_user_id,
        "caption": caption[:2200],
    }
    if video_url:
        container_args["video_url"] = video_url
        container_args["media_type"] = "REELS"
    else:
        container_args["image_url"] = image_url

    container_res = execute_tool(
        api_key=api_key,
        tool_slug="INSTAGRAM_CREATE_MEDIA_CONTAINER",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments=container_args,
    )
    creation_id = str(_extract_response_data(container_res).get("id") or "").strip()
    if not creation_id:
        raise RuntimeError("Không tạo được Instagram media container.")

    execute_tool(
        api_key=api_key,
        tool_slug="INSTAGRAM_CREATE_POST",
        connected_account_id=conn_id,
        user_id=user_id,
        arguments={
            "ig_user_id": ig_user_id,
            "creation_id": creation_id,
        },
    )
    print(f"Đã đăng Instagram thành công (conn_id={conn_id}, creation_id={creation_id}).")


def main() -> int:
    dry_run = is_dry_run()
    config = load_channels_config()
    raw_channels = config.get("channels")
    if not isinstance(raw_channels, dict):
        print("data/channels.json chưa có cấu trúc đa kênh (tiktok_accounts / youtube_channels / instagram_accounts).")
        return 0

    brand = {**DEFAULT_BRAND, **(config.get("brand") or {})}
    hashtags = config.get("local_hashtags") or DEFAULT_HASHTAGS
    custom_caption = os.environ.get("POST_CAPTION", "").strip()
    caption = None
    if not dry_run and not custom_caption and get_gemini_api_keys():
        caption = generate_post_caption(
            brand=brand,
            hashtags=hashtags,
            channel_name=brand.get("name", "Phố Nướng Đường Tàu"),
            platform="TikTok / YouTube / Instagram",
        )
    if not caption:
        caption = build_nha_trang_post_message(brand, hashtags, custom_caption or None)
    title = os.environ.get("POST_TITLE", "").strip() or "Phố Nướng Đường Tàu Nha Trang - Quán Nướng Ngon Hẻm 29 Thái Nguyên"
    video_url = os.environ.get("VIDEO_URL", "").strip()
    image_url = os.environ.get("IMAGE_URL", "").strip()
    platforms_env = os.environ.get("PLATFORMS", "all").strip().lower()
    selected = {"tiktok", "youtube", "instagram"} if platforms_env in {"", "all"} else {
        p.strip() for p in platforms_env.split(",") if p.strip()
    }

    print(f"Khởi chạy publish_social_media.py — PLATFORMS={sorted(selected)} | DRY_RUN={dry_run}")

    try:
        api_key = "" if dry_run else get_composio_api_key()
        if "tiktok" in selected:
            for acc in raw_channels.get("tiktok_accounts") or []:
                publish_tiktok(api_key, acc, caption, video_url, dry_run)
        if "youtube" in selected:
            for acc in raw_channels.get("youtube_channels") or []:
                publish_youtube(api_key, acc, title, caption, hashtags, video_url, dry_run)
        if "instagram" in selected:
            for acc in raw_channels.get("instagram_accounts") or []:
                publish_instagram(api_key, acc, caption, video_url, image_url, dry_run)
    except Exception as exc:
        msg = f"[Phố Nướng Đường Tàu][publish-social] Lỗi thực thi: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
