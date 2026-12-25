"""Read-only check of managed Facebook Pages via Composio (MWN limit=100 + pagination)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from composio_client import (
    get_composio_api_key,
    list_connected_accounts,
    list_managed_pages,
    sanitize_record,
    send_telegram_alert,
)


def main() -> int:
    try:
        api_key = get_composio_api_key()
        accounts = list_connected_accounts(api_key, toolkit="facebook", status="ACTIVE")
    except Exception as exc:
        msg = f"[Pho Nuong][list-fanpages-check] Loi ket noi Composio: {exc}"
        print(msg, file=sys.stderr)
        send_telegram_alert(msg)
        return 1

    print(f"Tim thay {len(accounts)} ket noi Facebook ACTIVE tren Composio.")

    summary_rows: list[dict[str, str]] = []
    for acc in accounts:
        conn_id = acc.get("id") or ""
        user_id = acc.get("user_id") or acc.get("entityId")
        if not conn_id:
            continue
        try:
            pages = list_managed_pages(api_key, connected_account_id=conn_id, user_id=user_id)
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
                }
            )

    if not summary_rows and accounts:
        try:
            import requests
            r = requests.get(
                "https://backend.composio.dev/api/v3/tools",
                headers={"x-api-key": api_key},
                params={"toolkit_slugs": "facebook", "limit": 50},
                timeout=30,
            )
            if r.ok:
                items = r.json().get("items") or []
                slugs = [f"{t.get('slug')} (v={t.get('version')})" for t in items if "PAGE" in str(t.get("slug", "")).upper() or "LIST" in str(t.get("slug", "")).upper()]
                print("Available Facebook page/list tools:", slugs[:20])
            else:
                print("Tools lookup error:", r.status_code, r.text[:200])
        except Exception as exc:
            print("Tools lookup exception:", exc)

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
        "| Page Name | Numeric Page ID | Connected Account ID | Category |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for row in summary_rows:
        lines.append(
            f"| {row['page_name']} | `{row['page_id']}` | `{row['connected_account_id']}` | {row['category']} |"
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
