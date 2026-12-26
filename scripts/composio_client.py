"""Shared Composio REST API v3 client and MWN safety helpers."""

from __future__ import annotations

import os
from typing import Any
from urllib.parse import urlencode, urlparse, urlunparse, parse_qsl

import requests

COMPOSIO_BASE_URL = "https://backend.composio.dev/api/v3"
SENSITIVE_KEY_MARKERS = ("token", "secret", "password", "api_key", "credential")


def get_composio_api_key() -> str:
    """Return COMPOSIO_API_KEY from environment or raise ValueError."""
    api_key = os.environ.get("COMPOSIO_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "Thieu bien moi truong COMPOSIO_API_KEY. Vui long nap trong GitHub Secrets."
        )
    return api_key


def sanitize_record(data: Any) -> Any:
    """Recursively redact sensitive fields before logging or writing snapshots."""
    if isinstance(data, dict):
        cleaned: dict[str, Any] = {}
        for k, v in data.items():
            if any(marker in k.lower() for marker in SENSITIVE_KEY_MARKERS):
                cleaned[k] = "[REDACTED]"
            else:
                cleaned[k] = sanitize_record(v)
        return cleaned
    if isinstance(data, list):
        return [sanitize_record(item) for item in data]
    return data


def _headers(api_key: str) -> dict[str, str]:
    return {
        "x-api-key": api_key,
        "Content-Type": "application/json",
    }


def list_connected_accounts(
    api_key: str, toolkit: str = "facebook", status: str = "ACTIVE"
) -> list[dict[str, Any]]:
    """Fetch all connected accounts matching toolkit and status via Composio v3."""
    accounts: list[dict[str, Any]] = []
    cursor: str | None = None
    seen_cursors: set[str] = set()

    while True:
        params: dict[str, Any] = {"limit": 100}
        if toolkit:
            params["toolkit_slugs"] = toolkit
        if status:
            params["statuses"] = status
        if cursor:
            params["cursor"] = cursor

        resp = requests.get(
            f"{COMPOSIO_BASE_URL}/connected_accounts",
            headers=_headers(api_key),
            params=params,
            timeout=30,
        )
        resp.raise_for_status()
        payload = resp.json()

        items = payload.get("items") or payload.get("data") or []
        for item in items:
            item_toolkit = (
                (item.get("toolkit") or {}).get("slug")
                or item.get("appName")
                or ""
            ).lower()
            item_status = (item.get("status") or "").upper()
            if toolkit and item_toolkit and item_toolkit != toolkit.lower():
                continue
            if status and item_status and item_status != status.upper():
                continue
            accounts.append(item)

        next_cursor = payload.get("next_cursor")
        if not next_cursor or next_cursor in seen_cursors:
            break
        seen_cursors.add(next_cursor)
        cursor = next_cursor

    return accounts


def execute_tool(
    api_key: str,
    tool_slug: str,
    connected_account_id: str,
    user_id: str | None = None,
    arguments: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Execute a Composio v3 tool for a specific connected account."""
    body: dict[str, Any] = {
        "connected_account_id": connected_account_id,
        "arguments": arguments or {},
    }
    if user_id:
        body["user_id"] = user_id

    resp = requests.post(
        f"{COMPOSIO_BASE_URL}/tools/execute/{tool_slug}",
        headers=_headers(api_key),
        json=body,
        timeout=60,
    )
    if not resp.ok:
        raise RuntimeError(f"HTTP {resp.status_code} ({resp.url}): {resp.text[:300]}")
    return resp.json()


def execute_proxy_get(
    api_key: str,
    endpoint: str,
    connected_account_id: str,
    user_id: str | None = None,
    query_params: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Execute a GET request via Composio v3/v3.1 proxy (injects auth server-side)."""
    params_list = [
        {"name": k, "type": "query", "value": str(v)}
        for k, v in (query_params or {}).items()
    ]
    body: dict[str, Any] = {
        "connected_account_id": connected_account_id,
        "method": "GET",
        "endpoint": endpoint,
        "parameters": params_list,
    }
    if user_id:
        body["user_id"] = user_id

    last_err = ""
    for base in (COMPOSIO_BASE_URL, "https://backend.composio.dev/api/v3.1"):
        resp = requests.post(
            f"{base}/tools/execute/proxy",
            headers=_headers(api_key),
            json=body,
            timeout=60,
        )
        if resp.ok:
            return resp.json()
        last_err = f"HTTP {resp.status_code} ({resp.url}): {resp.text[:300]}"
    raise RuntimeError(last_err)


def list_managed_pages(
    api_key: str, connected_account_id: str, user_id: str | None = None
) -> list[dict[str, Any]]:
    """List all Facebook Pages using limit=100 and after pagination (MWN rule)."""
    pages: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    after_cursor: str | None = None
    seen_cursors: set[str] = set()
    fields = "id,name,access_token,category,tasks,link"

    # Prefer Composio proxy /me/accounts so limit=100 & after actually paginate past 25 pages
    try:
        while True:
            q: dict[str, str] = {"limit": "100", "fields": fields}
            if after_cursor:
                q["after"] = after_cursor
            res = execute_proxy_get(
                api_key=api_key,
                endpoint="/me/accounts",
                connected_account_id=connected_account_id,
                user_id=user_id,
                query_params=q,
            )
            data = res.get("data") if isinstance(res, dict) else {}
            if isinstance(data, dict) and "response_data" in data:
                data = data["response_data"]
            batch = data.get("data") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            paging = data.get("paging") if isinstance(data, dict) else {}

            new_count = 0
            for p in batch or []:
                pid = str(p.get("id") or "")
                if pid and pid not in seen_ids:
                    seen_ids.add(pid)
                    pages.append(p)
                    new_count += 1

            cursors = paging.get("cursors") if isinstance(paging, dict) else {}
            next_after = (cursors or {}).get("after")
            has_next = bool(paging.get("next")) if isinstance(paging, dict) else False
            if not has_next or not next_after or next_after in seen_cursors or new_count == 0:
                break
            seen_cursors.add(next_after)
            after_cursor = next_after
        if pages:
            return pages
    except Exception:
        pass

    # Fallback to FACEBOOK_GET_USER_PAGES if proxy fails
    res = execute_tool(
        api_key=api_key,
        tool_slug="FACEBOOK_GET_USER_PAGES",
        connected_account_id=connected_account_id,
        user_id=user_id,
        arguments={"fields": fields},
    )
    data = res.get("data") if isinstance(res, dict) else {}
    if isinstance(data, dict) and "response_data" in data:
        data = data["response_data"]
    batch = data.get("data") or data.get("pages") or [] if isinstance(data, dict) else (data if isinstance(data, list) else [])
    for p in batch:
        pid = str(p.get("id") or "")
        if pid and pid not in seen_ids:
            seen_ids.add(pid)
            pages.append(p)
    return pages


def build_utm_url(base_url: str, utm_params: dict[str, str]) -> str:
    """Append UTM parameters safely to a destination URL."""
    parsed = urlparse(base_url)
    query = dict(parse_qsl(parsed.query))
    query.update(utm_params)
    return urlunparse(parsed._replace(query=urlencode(query)))


def build_compound_post_id(page_id: str, post_id: str) -> str:
    """Build MWN-compliant {page_id}_{post_id} object_id for first comment."""
    post_str = str(post_id).strip()
    page_str = str(page_id).strip()
    if "_" in post_str and post_str.startswith(f"{page_str}_"):
        return post_str
    return f"{page_str}_{post_str}"


def send_telegram_alert(message: str) -> None:
    """Send Telegram notification when TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are set."""
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not bot_token or not chat_id:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{bot_token}/sendMessage",
            json={"chat_id": chat_id, "text": message[:3900]},
            timeout=15,
        )
    except Exception:
        pass
