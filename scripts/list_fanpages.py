"""Read-only check of managed Facebook Pages via Composio (MWN limit=100 + pagination)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import requests

from composio_client import (
    COMPOSIO_BASE_URL,
    execute_tool,
    get_composio_api_key,
    list_connected_accounts,
    sanitize_record,
    send_telegram_alert,
)

MATCH_KEYWORDS = (
    "đường tàu",
    "duong tau",
    "phố nướng",
    "pho nuong",
    "phở",
    "pho ",
    "nha trang",
    "phoduongtau",
    "0962919108",
    "096 291 91 08",
    "thái nguyên",
    "thai nguyen",
    "hẻm 29",
    "hem 29",
    "nướng",
    "nuong",
)


def _headers(api_key: str) -> dict[str, str]:
    return {"x-api-key": api_key, "Content-Type": "application/json"}


def inspect_facebook_tools(api_key: str) -> dict[str, Any]:
    """Fetch available Facebook tools on Composio v3."""
    info: dict[str, Any] = {}
    r_list = requests.get(
        f"{COMPOSIO_BASE_URL}/tools",
        headers=_headers(api_key),
        params={"search": "FACEBOOK", "limit": 100},
        timeout=30,
    )
    if r_list.ok:
        items = r_list.json().get("items") or []
        info["facebook_tools_search"] = [
            t.get("slug") for t in items if str(t.get("slug", "")).upper().startswith("FACEBOOK_")
        ]
    else:
        info["facebook_tools_search_error"] = f"{r_list.status_code}: {r_list.text[:200]}"
    return info


def proxy_facebook_get(
    api_key: str,
    connected_account_id: str,
    user_id: str | None,
    endpoint: str,
    query_params: dict[str, str],
) -> dict[str, Any]:
    """Execute a read-only GET against Facebook Graph API via Composio proxy."""
    params_with_in = [{"name": k, "value": str(v), "in": "query"} for k, v in query_params.items()]
    rel_endpoint = endpoint.replace("https://graph.facebook.com/v19.0", "").replace("https://graph.facebook.com", "")

    attempts = [
        (COMPOSIO_BASE_URL, rel_endpoint, params_with_in, True),
        ("https://backend.composio.dev/api/v3.1", rel_endpoint, params_with_in, True),
        (COMPOSIO_BASE_URL, endpoint, params_with_in, False),
        ("https://backend.composio.dev/api/v3.1", endpoint, params_with_in, False),
    ]
    errors: list[str] = []
    for base, ep, params_payload, include_uid in attempts:
        body: dict[str, Any] = {
            "connected_account_id": connected_account_id,
            "method": "GET",
            "endpoint": ep,
            "parameters": params_payload,
        }
        if include_uid and user_id:
            body["user_id"] = user_id
        resp = requests.post(
            f"{base}/tools/execute/proxy",
            headers=_headers(api_key),
            json=body,
            timeout=60,
        )
        if resp.ok:
            return resp.json()
        errors.append(f"{base} ep={ep} uid={include_uid} -> {resp.status_code}: {resp.text[:300]}")
    raise RuntimeError(" | ".join(errors))


def fetch_pages_with_trace(
    api_key: str, connected_account_id: str, user_id: str | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch ALL managed pages using limit=100 + after cursor pagination via Composio proxy."""
    pages_by_id: dict[str, dict[str, Any]] = {}
    ordered_pages: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []

    after_cursor: str | None = None
    seen_cursors: set[str] = set()
    fields = (
        "id,name,access_token,category,tasks,link,about,description,"
        "website,phone,single_line_address,location,fan_count,followers_count"
    )

    # First try Composio proxy with limit=100 + after pagination
    proxy_failed = False
    for page_num in range(1, 25):
        q: dict[str, str] = {"limit": "100", "fields": fields}
        if after_cursor:
            q["after"] = after_cursor
        try:
            res = proxy_facebook_get(
                api_key=api_key,
                connected_account_id=connected_account_id,
                user_id=user_id,
                endpoint="https://graph.facebook.com/v19.0/me/accounts",
                query_params=q,
            )
        except Exception as exc:
            trace.append({"iteration": page_num, "mode": "proxy", "error": str(exc)[:600]})
            proxy_failed = page_num == 1
            break

        data = res.get("data") if isinstance(res, dict) else res
        if isinstance(data, dict) and "response_data" in data:
            data = data["response_data"]

        batch: list[dict[str, Any]] = []
        paging: dict[str, Any] = {}
        if isinstance(data, dict):
            batch = data.get("data") or data.get("pages") or []
            paging = data.get("paging") or {}
        elif isinstance(data, list):
            batch = data

        new_count = 0
        for p in batch:
            pid = str(p.get("id") or "")
            if pid and pid not in pages_by_id:
                pages_by_id[pid] = p
                ordered_pages.append(p)
                new_count += 1

        cursors = paging.get("cursors") if isinstance(paging, dict) else {}
        next_url = paging.get("next") if isinstance(paging, dict) else None
        next_after = (cursors or {}).get("after") or (
            paging.get("after_cursor") if isinstance(paging, dict) else None
        )

        trace.append(
            {
                "iteration": page_num,
                "mode": "proxy_limit_100",
                "batch_count": len(batch),
                "new_unique_count": new_count,
                "has_paging_next": bool(next_url),
                "has_after_cursor": bool(next_after),
            }
        )

        if not next_url or not next_after or next_after in seen_cursors or new_count == 0:
            break
        seen_cursors.add(next_after)
        after_cursor = next_after

    if proxy_failed:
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
        batch = data.get("data") or [] if isinstance(data, dict) else []
        for p in batch:
            pid = str(p.get("id") or "")
            if pid and pid not in pages_by_id:
                pages_by_id[pid] = p
                ordered_pages.append(p)
        trace.append({"iteration": 1, "mode": "fallback_FACEBOOK_GET_USER_PAGES", "batch_count": len(batch)})

    return ordered_pages, trace


def is_candidate_page(page: dict[str, Any]) -> bool:
    haystack = " ".join(
        str(page.get(k) or "")
        for k in ("name", "about", "description", "website", "phone", "single_line_address", "link", "location")
    ).lower()
    return any(kw in haystack for kw in MATCH_KEYWORDS)


def inspect_page_posts(
    api_key: str,
    connected_account_id: str,
    user_id: str | None,
    page_id: str,
    page_access_token: str | None = None,
) -> dict[str, Any]:
    """Read recent posts for a candidate Page to distinguish Page mới vs Page cũ."""
    if page_access_token:
        for edge in ("published_posts", "posts", "feed"):
            try:
                resp = requests.get(
                    f"https://graph.facebook.com/v19.0/{page_id}/{edge}",
                    params={
                        "access_token": page_access_token,
                        "fields": "id,created_time",
                        "limit": "25",
                    },
                    timeout=30,
                )
                if resp.ok:
                    payload = resp.json()
                    posts = payload.get("data") or []
                    dates = [p.get("created_time") for p in posts if p.get("created_time")]
                    if posts or edge == "feed":
                        return {
                            "tool": f"graph_{edge}",
                            "post_count_sampled": len(posts),
                            "has_more": bool((payload.get("paging") or {}).get("next")),
                            "latest_post_time": dates[0] if dates else None,
                            "oldest_sampled_post_time": dates[-1] if dates else None,
                        }
            except Exception:
                pass

    last_err = "no tool attempted"
    for slug in ("FACEBOOK_GET_PAGE_POSTS", "FACEBOOK_LIST_POSTS"):
        try:
            res = execute_tool(
                api_key=api_key,
                tool_slug=slug,
                connected_account_id=connected_account_id,
                user_id=user_id,
                arguments={"page_id": page_id, "limit": 10},
            )
            data = res.get("data") if isinstance(res, dict) else {}
            if isinstance(data, dict) and "response_data" in data:
                data = data["response_data"]
            posts = data.get("data") if isinstance(data, dict) else (data if isinstance(data, list) else [])
            dates = [
                p.get("created_time")
                for p in (posts or [])
                if isinstance(p, dict) and p.get("created_time")
            ]
            return {
                "tool": slug,
                "post_count_sampled": len(posts or []),
                "latest_post_time": dates[0] if dates else None,
                "oldest_sampled_post_time": dates[-1] if dates else None,
            }
        except Exception as exc:
            last_err = str(exc)
    return {"tool": "none", "error": last_err[:200]}


def main() -> int:
    try:
        api_key = get_composio_api_key()
        all_accounts = list_connected_accounts(api_key, toolkit="", status="")
    except Exception as exc:
        msg = f"[Pho Nuong][list-fanpages-check] Loi ket noi Composio: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    tool_info = inspect_facebook_tools(api_key)
    print("Composio Facebook tool info:", json.dumps(tool_info, ensure_ascii=False))

    print(f"Tong so ket noi (moi trang thai) tren Composio Project: {len(all_accounts)}")
    sanitized_accounts: list[dict[str, Any]] = []
    for acc in all_accounts:
        tk = ((acc.get("toolkit") or {}).get("slug") or acc.get("appName") or "unknown").lower()
        st = acc.get("status")
        uid = acc.get("user_id") or acc.get("entityId")
        acc_summary = sanitize_record(
            {
                "id": acc.get("id"),
                "toolkit": tk,
                "status": st,
                "user_id": uid,
                "created_at": acc.get("created_at"),
                "updated_at": acc.get("updated_at"),
                "data": acc.get("data"),
            }
        )
        sanitized_accounts.append(acc_summary)
        print(f"  - [{tk}] status={st} id={acc.get('id')} user_id={uid}")

    fb_accounts = [
        acc
        for acc in all_accounts
        if ((acc.get("toolkit") or {}).get("slug") or acc.get("appName") or "").lower() == "facebook"
        and str(acc.get("status") or "").upper() == "ACTIVE"
    ]
    print(f"Tim thay {len(fb_accounts)} ket noi Facebook ACTIVE tren Composio.")

    summary_rows: list[dict[str, Any]] = []
    pagination_traces: dict[str, Any] = {}
    for acc in fb_accounts:
        conn_id = acc.get("id") or ""
        user_id = acc.get("user_id") or acc.get("entityId")
        if not conn_id:
            continue
        try:
            pages, trace = fetch_pages_with_trace(
                api_key, connected_account_id=conn_id, user_id=user_id
            )
            pagination_traces[conn_id] = trace
        except Exception as exc:
            print(f"Canh bao: Khong lay duoc Page cho ket noi {conn_id}: {exc}", file=sys.stderr)
            continue

        for page in pages:
            row = sanitize_record(
                {
                    "connected_account_id": str(conn_id),
                    "user_id": str(user_id or ""),
                    "page_id": str(page.get("id") or ""),
                    "page_name": str(page.get("name") or ""),
                    "category": str(page.get("category") or ""),
                    "link": str(page.get("link") or ""),
                    "tasks": page.get("tasks") or [],
                    "about": page.get("about") or "",
                    "description": page.get("description") or "",
                    "website": page.get("website") or "",
                    "phone": page.get("phone") or "",
                    "single_line_address": page.get("single_line_address") or "",
                    "location": page.get("location") or {},
                    "fan_count": page.get("fan_count"),
                    "followers_count": page.get("followers_count"),
                }
            )
            if is_candidate_page(row):
                row["posts_info"] = inspect_page_posts(
                    api_key,
                    connected_account_id=conn_id,
                    user_id=user_id,
                    page_id=row["page_id"],
                    page_access_token=page.get("access_token"),
                )
            summary_rows.append(row)

    out_dir = Path("tmp")
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "accounts": sanitized_accounts,
        "tool_info": tool_info,
        "pagination_traces": pagination_traces,
        "pages": summary_rows,
    }
    snapshot_path = out_dir / "fanpages_check.json"
    snapshot_path.write_text(
        json.dumps(sanitize_record(snapshot), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = [
        "### Ket qua quet Fanpage Facebook (Read-Only)",
        "",
        f"- Tong so ket noi Facebook ACTIVE: **{len(fb_accounts)}**",
        f"- Tong so Fanpage duy nhat tim thay: **{len(summary_rows)}**",
        "",
        "| Page Name | Numeric Page ID | Connected Account ID | Category | Link | Fans/Followers |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in summary_rows:
        fans = f"{row.get('fan_count')}/{row.get('followers_count')}"
        lines.append(
            f"| {row['page_name']} | `{row['page_id']}` | `{row['connected_account_id']}` | {row['category']} | {row['link']} | {fans} |"
        )

    report = "\n".join(lines)
    print(report)

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
