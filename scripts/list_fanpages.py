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
    """Fetch schemas for Facebook page/post read tools on Composio v3."""
    info: dict[str, Any] = {}
    for slug in ("FACEBOOK_LIST_MANAGED_PAGES", "FACEBOOK_GET_USER_PAGES"):
        r = requests.get(
            f"{COMPOSIO_BASE_URL}/tools/{slug}",
            headers=_headers(api_key),
            timeout=30,
        )
        if r.ok:
            payload = r.json()
            info[slug] = {
                "status": r.status_code,
                "input_parameters": payload.get("input_parameters"),
            }
        else:
            info[slug] = {"status": r.status_code, "error": r.text[:250]}

    r_list = requests.get(
        f"{COMPOSIO_BASE_URL}/tools",
        headers=_headers(api_key),
        params={"toolkit_slug": "facebook", "limit": 100},
        timeout=30,
    )
    if r_list.ok:
        items = r_list.json().get("items") or []
        info["available_page_or_post_tools"] = [
            t.get("slug")
            for t in items
            if any(k in str(t.get("slug", "")).upper() for k in ("PAGE", "POST", "FEED", "USER"))
        ]

    r_cfg = requests.get(
        f"{COMPOSIO_BASE_URL}/auth_configs",
        headers=_headers(api_key),
        params={"limit": 100},
        timeout=30,
    )
    if r_cfg.ok:
        info["auth_configs"] = {
            c.get("id"): {
                "name": c.get("name"),
                "toolkit": (c.get("toolkit") or {}).get("slug") if isinstance(c.get("toolkit"), dict) else c.get("toolkit"),
            }
            for c in (r_cfg.json().get("items") or [])
            if c.get("id")
        }
    return info


def fetch_pages_with_trace(
    api_key: str, connected_account_id: str, user_id: str | None, param_mode: str = "auto"
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Fetch managed pages using limit=100 + cursor pagination, returning (unique_pages, trace)."""
    pages_by_id: dict[str, dict[str, Any]] = {}
    ordered_pages: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []

    after_cursor: str | None = None
    seen_cursors: set[str] = set()
    fields = (
        "id,name,access_token,category,tasks,link,about,description,"
        "website,phone,single_line_address,location,fan_count,followers_count"
    )

    for page_num in range(1, 25):
        args: dict[str, Any] = {"limit": 100, "fields": fields}
        if after_cursor:
            if param_mode == "after":
                args["after"] = after_cursor
            else:
                args["after_cursor"] = after_cursor

        res = execute_tool(
            api_key=api_key,
            tool_slug="FACEBOOK_GET_USER_PAGES",
            connected_account_id=connected_account_id,
            user_id=user_id,
            arguments=args,
        )

        data = res.get("data") if isinstance(res, dict) else {}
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
                "param_used": "after" if (after_cursor and param_mode == "after") else ("after_cursor" if after_cursor else "none"),
                "batch_count": len(batch),
                "new_unique_count": new_count,
                "has_paging_next": bool(next_url),
                "has_after_cursor": bool(next_after),
                "paging_keys": list(paging.keys()) if isinstance(paging, dict) else [],
            }
        )

        if not next_url:
            break
        # Try cursor param first; if it yielded 0 new pages, follow paging.next in memory (never logging URL/token)
        if not next_after or next_after in seen_cursors or new_count == 0:
            seen_next_urls: set[str] = set()
            while next_url and next_url not in seen_next_urls and len(trace) < 25:
                seen_next_urls.add(next_url)
                try:
                    r_next = requests.get(next_url, timeout=30)
                    if not r_next.ok:
                        trace.append({"iteration": len(trace) + 1, "param_used": "paging.next", "http_error": r_next.status_code})
                        break
                    next_payload = r_next.json()
                except Exception as exc:
                    trace.append({"iteration": len(trace) + 1, "param_used": "paging.next", "error": type(exc).__name__})
                    break
                next_batch = next_payload.get("data") or []
                next_new = 0
                for p in next_batch:
                    pid = str(p.get("id") or "")
                    if pid and pid not in pages_by_id:
                        pages_by_id[pid] = p
                        ordered_pages.append(p)
                        next_new += 1
                next_paging = next_payload.get("paging") or {}
                next_url = next_paging.get("next") if isinstance(next_paging, dict) else None
                trace.append(
                    {
                        "iteration": len(trace) + 1,
                        "param_used": "paging.next",
                        "batch_count": len(next_batch),
                        "new_unique_count": next_new,
                        "has_paging_next": bool(next_url),
                    }
                )
                if next_new == 0:
                    break
            break
        seen_cursors.add(next_after)
        after_cursor = next_after

    return ordered_pages, trace


def is_candidate_page(page: dict[str, Any]) -> bool:
    haystack = " ".join(
        str(page.get(k) or "")
        for k in ("name", "about", "description", "website", "phone", "single_line_address", "link", "location")
    ).lower()
    return any(kw in haystack for kw in MATCH_KEYWORDS)


def inspect_page_posts(
    api_key: str, connected_account_id: str, user_id: str | None, page_id: str
) -> dict[str, Any]:
    """Read recent posts for a candidate Page to distinguish Page mới vs Page cũ."""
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

    schema_props = (
        ((tool_info.get("FACEBOOK_GET_USER_PAGES") or {}).get("input_parameters") or {}).get("properties")
        or {}
    )
    param_mode = "after" if "after" in schema_props and "after_cursor" not in schema_props else "after_cursor"

    print(f"Tong so ket noi (moi trang thai) tren Composio Project: {len(all_accounts)}")
    auth_configs_map = tool_info.get("auth_configs") or {}
    sanitized_accounts: list[dict[str, Any]] = []
    for acc in all_accounts:
        tk = ((acc.get("toolkit") or {}).get("slug") or acc.get("appName") or "unknown").lower()
        st = acc.get("status")
        uid = acc.get("user_id") or acc.get("entityId")
        auth_cfg_id = (acc.get("auth_config") or {}).get("id") if isinstance(acc.get("auth_config"), dict) else None
        acc_summary = sanitize_record(
            {
                "id": acc.get("id"),
                "toolkit": tk,
                "status": st,
                "user_id": uid,
                "auth_config_id": auth_cfg_id,
                "auth_config_name": (auth_configs_map.get(auth_cfg_id) or {}).get("name"),
                "created_at": acc.get("created_at"),
                "updated_at": acc.get("updated_at"),
                "state_keys": list((acc.get("state") or {}).keys()) if isinstance(acc.get("state"), dict) else [],
                "data": acc.get("data"),
            }
        )
        sanitized_accounts.append(acc_summary)
        print(f"  - [{tk}] status={st} id={acc.get('id')} user_id={uid} auth_cfg={auth_cfg_id} ({(auth_configs_map.get(auth_cfg_id) or {}).get('name')})")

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
                api_key, connected_account_id=conn_id, user_id=user_id, param_mode=param_mode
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
                    api_key, connected_account_id=conn_id, user_id=user_id, page_id=row["page_id"]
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
        "| Page Name | Numeric Page ID | Connected Account ID | Category | Link | Tasks | Fans/Followers |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in summary_rows:
        tasks_str = ", ".join(row.get("tasks") or [])
        fans = f"{row.get('fan_count')}/{row.get('followers_count')}"
        lines.append(
            f"| {row['page_name']} | `{row['page_id']}` | `{row['connected_account_id']}` | {row['category']} | {row['link']} | {tasks_str} | {fans} |"
        )

    lines.extend(["", "### Ung vien khop / nghi ngo nham (Pho Nuong / Duong Tau / Pho)", ""])
    for row in summary_rows:
        if is_candidate_page(row):
            lines.append("```json")
            lines.append(json.dumps(row, ensure_ascii=False, indent=2))
            lines.append("```")

    report = "\n".join(lines)
    print(report)
    print("\nPagination traces:", json.dumps(pagination_traces, ensure_ascii=False))

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(report + "\n")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
