"""Read-only check of managed Facebook Pages via Composio (MWN limit=100 + pagination)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import requests

from composio_client import (
    COMPOSIO_BASE_URL,
    execute_tool,
    get_composio_api_key,
    list_connected_accounts,
    sanitize_record,
    send_telegram_alert,
)


def _inspect_tool_schema(api_key: str, slug: str) -> dict:
    resp = requests.get(
        f"{COMPOSIO_BASE_URL}/tools/{slug}",
        headers={"x-api-key": api_key},
        timeout=30,
    )
    print(f"[Tool Lookup] {slug}: HTTP {resp.status_code}")
    if not resp.ok:
        print(f"  Body: {resp.text[:500]}")
        return {}
    data = resp.json()
    params = data.get("input_parameters") or {}
    props = params.get("properties") or {}
    print(f"  Input params: {list(props.keys())}")
    return data


def _fetch_pages_with_cursor_key(
    api_key: str,
    connected_account_id: str,
    user_id: str | None,
    cursor_param: str,
) -> tuple[list[dict], list[str]]:
    pages: list[dict] = []
    seen_ids: set[str] = set()
    after_cursor: str | None = None
    seen_cursors: set[str] = set()
    debug_notes: list[str] = []

    page_num = 0
    while True:
        page_num += 1
        args: dict = {
            "limit": 100,
            "fields": "id,name,category,tasks,link",
        }
        if after_cursor:
            args[cursor_param] = after_cursor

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

        batch = []
        paging = {}
        if isinstance(data, dict):
            batch = data.get("data") or data.get("pages") or []
            paging = data.get("paging") or {}
        elif isinstance(data, list):
            batch = data

        new_in_batch = 0
        for p in batch:
            pid = str(p.get("id") or "")
            if pid and pid not in seen_ids:
                seen_ids.add(pid)
                pages.append(p)
                new_in_batch += 1

        cursors = paging.get("cursors") if isinstance(paging, dict) else {}
        next_after = (cursors or {}).get("after") or (
            paging.get("after_cursor") if isinstance(paging, dict) else None
        )
        has_next_url = bool(paging.get("next")) if isinstance(paging, dict) else False
        debug_notes.append(
            f"p{page_num}: batch={len(batch)}, new={new_in_batch}, has_next={has_next_url}, next_after={bool(next_after)}"
        )

        if not has_next_url or not next_after or next_after in seen_cursors or new_in_batch == 0:
            break
        seen_cursors.add(next_after)
        after_cursor = next_after

    return pages, debug_notes


def main() -> int:
    try:
        api_key = get_composio_api_key()
        all_accounts = list_connected_accounts(api_key, toolkit="", status="")
    except Exception as exc:
        msg = f"[Pho Nuong][list-fanpages-check] Loi ket noi Composio: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    # Inspect both FACEBOOK_LIST_MANAGED_PAGES (per MWN doc) and FACEBOOK_GET_USER_PAGES
    _inspect_tool_schema(api_key, "FACEBOOK_LIST_MANAGED_PAGES")
    fb_get_schema = _inspect_tool_schema(api_key, "FACEBOOK_GET_USER_PAGES")
    fb_props = ((fb_get_schema.get("input_parameters") or {}).get("properties") or {}).keys()
    cursor_param = "after" if "after" in fb_props else ("after_cursor" if "after_cursor" in fb_props else "cursor")
    print(f"Using cursor_param='{cursor_param}' for FACEBOOK_GET_USER_PAGES")

    print(f"\nTong so ket noi (moi trang thai) tren Composio Project: {len(all_accounts)}")
    for acc in all_accounts:
        tk = ((acc.get("toolkit") or {}).get("slug") or acc.get("appName") or "unknown").lower()
        st = (acc.get("status") or "UNKNOWN").upper()
        auth_cfg = (acc.get("auth_config") or {}).get("id") or ""
        safe_meta = sanitize_record(
            {
                "name": acc.get("name"),
                "alias": acc.get("alias"),
                "label": acc.get("label"),
                "created_at": acc.get("created_at"),
                "status_reason": acc.get("status_reason"),
            }
        )
        print(
            f"  - [{tk}] status={st} id={acc.get('id')} user_id={acc.get('user_id') or acc.get('entityId')} auth_config={auth_cfg} meta={json.dumps(safe_meta, ensure_ascii=False)}"
        )

    accounts = [
        acc
        for acc in all_accounts
        if ((acc.get("toolkit") or {}).get("slug") or acc.get("appName") or "").lower() == "facebook"
        and (acc.get("status") or "").upper() == "ACTIVE"
    ]
    print(f"\nTim thay {len(accounts)} ket noi Facebook ACTIVE tren Composio.")

    # Also test FACEBOOK_LIST_MANAGED_PAGES once on first active FB account to capture real error if any
    if accounts:
        first_acc = accounts[0]
        try:
            execute_tool(
                api_key=api_key,
                tool_slug="FACEBOOK_LIST_MANAGED_PAGES",
                connected_account_id=first_acc.get("id") or "",
                user_id=first_acc.get("user_id") or first_acc.get("entityId"),
                arguments={"limit": 100},
            )
            print("[Check FACEBOOK_LIST_MANAGED_PAGES] OK")
        except Exception as exc:
            print(f"[Check FACEBOOK_LIST_MANAGED_PAGES] ERROR: {exc}")

    summary_rows: list[dict[str, str]] = []
    for acc in accounts:
        conn_id = acc.get("id") or ""
        user_id = acc.get("user_id") or acc.get("entityId")
        if not conn_id:
            continue
        try:
            pages, notes = _fetch_pages_with_cursor_key(
                api_key, connected_account_id=conn_id, user_id=user_id, cursor_param=cursor_param
            )
            print(f"[Pagination {conn_id}] {'; '.join(notes)} -> total_unique={len(pages)}")
        except Exception as exc:
            print(
                f"Canh bao: Khong lay duoc Page cho ket noi {conn_id}: {exc}",
                file=sys.stderr,
            )
            continue

        for page in pages:
            summary_rows.append(
                {
                    "connected_account_id": str(conn_id),
                    "user_id": str(user_id or ""),
                    "page_id": str(page.get("id") or ""),
                    "page_name": str(page.get("name") or ""),
                    "category": str(page.get("category") or ""),
                    "link": str(page.get("link") or ""),
                    "tasks": ",".join(page.get("tasks") or []) if isinstance(page.get("tasks"), list) else "",
                }
            )

    out_dir = Path("tmp")
    out_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = out_dir / "fanpages_check.json"
    snapshot_path.write_text(
        json.dumps(sanitize_record(summary_rows), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    lines = [
        "### Ket qua quet Fanpage Facebook (Read-Only)",
        "",
        f"- Tong so ket noi Facebook ACTIVE: **{len(accounts)}**",
        f"- Tong so Fanpage tim thay: **{len(summary_rows)}**",
        "",
        "| Page Name | Numeric Page ID | Connected Account ID | Category | Link | Tasks |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in summary_rows:
        lines.append(
            f"| {row['page_name']} | `{row['page_id']}` | `{row['connected_account_id']}` | {row['category']} | {row['link']} | {row['tasks']} |"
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
