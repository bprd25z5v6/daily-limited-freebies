#!/usr/bin/env python3
"""每日更新「每日限時免費」清單，生成 deals.json。

資料來源：
1. App Store：Grovetab 每日 deals 頁（發現來源）+ iTunes Lookup（香港區驗證）
2. Steam：featuredcategories（cc=hk）+ appdetails（cc=hk）驗證

規則（Tang 定落）：
- 列晒所有優惠，包括香港拎唔到嘅（標明，唔好 filter 走）
- 永久領取 / 免費試玩 / 內購限免永遠分開
- 每項都要有香港狀態：yes / no / unknown
- 唔好作截止時間：來源冇講就唔寫 deadlineHkt
- 只係報告優惠，唔會買、唔會下載、唔會領取任何嘢

只用 Python 標準函式庫，唔使 pip install。
用法：python3 scripts/update_deals.py [--date YYYY-MM-DD] [--output deals.json]
"""

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HKT = ZoneInfo("Asia/Hong_Kong")
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
TIMEOUT = 30


def fetch(url, retries=2, timeout=TIMEOUT):
    """GET 一個 URL，回傳 bytes。失敗會重試，之後 raise。"""
    last_err = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            last_err = err
            if attempt < retries:
                time.sleep(2 * (attempt + 1))
    raise last_err


def fetch_json(url, retries=2, timeout=TIMEOUT):
    return json.loads(fetch(url, retries=retries, timeout=timeout).decode("utf-8", errors="replace"))


def clean_text(fragment):
    """由 HTML 片段抽純文字。"""
    text = re.sub(r"<[^>]+>", " ", fragment or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


# ---------------------------------------------------------------- App Store

BADGE_KIND = {
    "paid → free": "keep",
    "paid -> free": "keep",
    "in-app purchase free": "iap",
    "promo code": "iap",
    "game deal": "keep",  # 之後用香港價錢再確認：唔係免費就當普通折扣跳過
}


def parse_grovetab(page_html):
    """解析 Grovetab deals 頁嘅 deal cards。"""
    deals = []
    for card in re.findall(r'<article class="card".*?</article>', page_html, re.S):
        link = re.search(r'href="/app/[^"]*-(\d+)"', card)
        if not link:
            continue
        app_id = link.group(1)

        title_match = re.search(r"<h3>(.*?)</h3>", card, re.S)
        title = clean_text(title_match.group(1)) if title_match else f"App {app_id}"

        badge_match = re.search(r'class="badge [^"]*">(.*?)</span>', card, re.S)
        badge = clean_text(badge_match.group(1)) if badge_match else ""
        kind = BADGE_KIND.get(badge.lower())
        if kind is None:
            # 未知標籤：有 promo code 當內購解鎖，否則跳過唔好亂估
            if "data-code=" in card:
                kind = "iap"
            else:
                continue

        meta_match = re.search(
            r'class="badge [^"]*">.*?</span>\s*<span class="muted">(.*?)</span>',
            card, re.S,
        )
        meta = clean_text(meta_match.group(1)) if meta_match else ""

        icon_match = re.search(r'<img class="icon" src="([^"]+)"', card)
        icon = html.unescape(icon_match.group(1)) if icon_match else None

        code_match = re.search(r'data-code="([^"]+)"', card)
        promo_code = html.unescape(code_match.group(1)) if code_match else None
        redeem_match = re.search(r'href="(https://apps\.apple\.com/redeem[^"]*)"', card)
        redeem_url = html.unescape(redeem_match.group(1)) if redeem_match else None
        if promo_code and not redeem_url:
            redeem_url = f"https://apps.apple.com/redeem?id={app_id}&code={promo_code}"

        deals.append({
            "app_id": app_id,
            "title": title,
            "kind": kind,
            "badge": badge,
            "meta": meta,
            "icon": icon,
            "promo_code": promo_code,
            "redeem_url": redeem_url,
        })
    return deals


def itunes_lookup_hk(app_ids):
    """批次查香港 App Store。回傳 (results_by_id, failed_ids)。"""
    results = {}
    failed_ids = set()
    # 細批次：一次查太多 id 容易逾時（2026-12-13 實測 39 個一次過查會 timeout）
    for i in range(0, len(app_ids), 10):
        batch = app_ids[i:i + 10]
        url = "https://itunes.apple.com/lookup?id={}&country=hk".format(",".join(batch))
        try:
            data = fetch_json(url, retries=1, timeout=20)
        except Exception as err:  # noqa: BLE001 - 防禦性：查唔到就標 unknown
            print(f"警告：iTunes lookup 失敗（{err}），呢批標為未確認", file=sys.stderr)
            failed_ids.update(batch)
            continue
        for entry in data.get("results", []):
            track_id = entry.get("trackId")
            if track_id is not None:
                results[str(track_id)] = entry
    return results, failed_ids


def appstore_items(date_str):
    # GroveTab 用美國日期，香港朝早今日嗰頁通常未出（404）。
    # 咁就用返尋日嗰頁，唔好成個 App Store 清單消失淨返 Steam。
    try:
        page = fetch(f"https://grovetab.com/deals/{date_str}").decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        if err.code != 404:
            raise
        prev = (datetime.strptime(date_str, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        print(f"Grovetab {date_str} 未出，用 {prev} 嗰頁", file=sys.stderr)
        page = fetch(f"https://grovetab.com/deals/{prev}").decode("utf-8", errors="replace")
    deals = parse_grovetab(page)
    if not deals:
        raise RuntimeError("Grovetab 頁面解析唔到任何 deal card")

    lookup, lookup_failed = itunes_lookup_hk([d["app_id"] for d in deals])

    items = []
    for deal in deals:
        entry = lookup.get(deal["app_id"])
        item = {
            "platform": "appstore",
            "kind": deal["kind"],
            "title": deal["title"],
            "url": f"https://apps.apple.com/app/id{deal['app_id']}",
        }
        if deal["meta"]:
            item["subtitle"] = deal["meta"]
        if deal["icon"]:
            item["imageUrl"] = deal["icon"]
        if deal["promo_code"]:
            item["promoCode"] = deal["promo_code"]
        if deal["redeem_url"]:
            item["redeemUrl"] = deal["redeem_url"]

        if entry is None:
            if deal["app_id"] in lookup_failed:
                item["hkStatus"] = "unknown"
                item["hkNote"] = "香港地區查唔到，要自己開 App Store 確認"
            else:
                item["hkStatus"] = "no"
                item["hkNote"] = "香港 App Store 未有上架"
            items.append(item)
            continue

        # 香港有上架：用香港商店資料
        item["title"] = entry.get("trackName") or item["title"]
        track_url = entry.get("trackViewUrl")
        if track_url:
            item["url"] = track_url.split("?")[0]
        artwork = entry.get("artworkUrl512") or entry.get("artworkUrl100")
        if artwork:
            item["imageUrl"] = artwork
        genre = entry.get("primaryGenreName")
        if genre and not item.get("subtitle"):
            item["subtitle"] = genre

        price = entry.get("price")
        if deal["kind"] == "keep":
            if price == 0:
                item["hkStatus"] = "yes"
                item["hkNote"] = "香港 App Store 而家免費"
            elif deal["badge"].lower() == "game deal":
                # Game deal 但香港唔係免費 = 普通折扣，唔係限時免費，跳過
                continue
            else:
                item["hkStatus"] = "no"
                formatted = entry.get("formattedPrice") or f"HK${price}"
                item["hkNote"] = f"香港 App Store 價錢唔係免費（{formatted}）"
        else:  # iap：lookup 查唔到內購價，只能確認香港有上架
            item["hkStatus"] = "yes"
            if deal["promo_code"]:
                item["hkNote"] = "香港有上架；用兌換碼解鎖，兌換前確認係免費"
            else:
                item["hkNote"] = "香港有上架；入 app 確認 $0 先好撳購買"
        items.append(item)
    return items


# -------------------------------------------------------------------- Steam

FREE_WEEKEND_HINTS = ("免費週末", "free weekend", "免費遊玩", "free to play", "試玩")


def steam_candidates():
    """由 featuredcategories（香港區）搵免費週末同 100% off 候選。"""
    data = fetch_json(
        "https://store.steampowered.com/api/featuredcategories?cc=hk&l=tchinese"
    )
    candidates = {}  # app_id -> {"trial": bool, "keep_hint": bool}
    for category in data.values():
        if not isinstance(category, dict):
            continue
        for entry in category.get("items", []) or []:
            name = (entry.get("name") or "").lower()
            body = (entry.get("body") or "").lower()
            url = entry.get("url") or ""
            app_match = re.search(r"/app/(\d+)", url)

            if app_match and any(h in name or h in body for h in FREE_WEEKEND_HINTS):
                cand = candidates.setdefault(app_match.group(1), {})
                cand["trial"] = True

            if entry.get("discount_percent") == 100 and entry.get("id"):
                cand = candidates.setdefault(str(entry["id"]), {})
                cand["keep_hint"] = True
                cand["name_hint"] = entry.get("name")
    return candidates


def steam_items():
    candidates = steam_candidates()
    items = []
    for app_id, hint in candidates.items():
        item = {
            "platform": "steam",
            "kind": "trial" if hint.get("trial") else "keep",
            "title": hint.get("name_hint") or f"Steam App {app_id}",
            "url": f"https://store.steampowered.com/app/{app_id}/",
            "hkStatus": "unknown",
            "hkNote": "香港地區查唔到，要自己開 Steam 確認",
        }
        try:
            detail = fetch_json(
                "https://store.steampowered.com/api/appdetails"
                f"?appids={app_id}&cc=hk&l=tchinese"
            )
        except Exception as err:  # noqa: BLE001
            print(f"警告：Steam appdetails {app_id} 失敗（{err}）", file=sys.stderr)
            items.append(item)
            continue

        record = detail.get(str(app_id)) or {}
        if not record.get("success") or not record.get("data"):
            item["hkStatus"] = "no"
            item["hkNote"] = "香港 Steam 商店未有顯示"
            items.append(item)
            continue

        data = record["data"]
        item["title"] = data.get("name") or item["title"]
        if data.get("header_image"):
            item["imageUrl"] = data["header_image"]
        genres = [g.get("description") for g in data.get("genres", []) if g.get("description")]
        if genres:
            item["subtitle"] = " · ".join(genres[:3])

        price = data.get("price_overview") or {}
        if price.get("initial_formatted"):
            item["originalPrice"] = price["initial_formatted"]

        full_game = data.get("fullgame") or {}
        if data.get("type") == "dlc" and full_game.get("name"):
            item["baseGame"] = full_game["name"]

        if price.get("discount_percent") == 100 and price.get("final") == 0:
            # 100% off 可以加入帳戶永久保留（就算同時係免費週末都當永久）
            item["kind"] = "keep"
            item["hkStatus"] = "yes"
            item["hkNote"] = "香港 Steam 而家免費加入帳戶"
        elif hint.get("trial"):
            item["kind"] = "trial"
            item["hkStatus"] = "yes"
            item["hkNote"] = "香港 Steam 免費週末試玩，完咗就冇得玩，唔會保留"
        elif hint.get("keep_hint"):
            item["hkStatus"] = "unknown"
            item["hkNote"] = "香港 Steam 價錢未能確認免費，撳之前睇清楚"
        items.append(item)
    return items


# --------------------------------------------------------------------- main

KIND_ORDER = {"keep": 0, "trial": 1, "iap": 2}
HK_ORDER = {"yes": 0, "unknown": 1, "no": 2}


def main():
    parser = argparse.ArgumentParser(description="更新每日限時免費清單 deals.json")
    parser.add_argument(
        "--date",
        default=datetime.now(HKT).strftime("%Y-%m-%d"),
        help="清單日期 YYYY-MM-DD（預設：香港今日）",
    )
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent.parent / "deals.json"),
        help="輸出檔案（預設：項目根目錄 deals.json）",
    )
    args = parser.parse_args()

    items = []
    failures = []

    try:
        app_items = appstore_items(args.date)
        print(f"App Store：{len(app_items)} 項")
        items.extend(app_items)
    except Exception as err:  # noqa: BLE001
        failures.append(f"App Store 來源失敗：{err}")
        print(failures[-1], file=sys.stderr)
        # 保險：來源失敗時保留舊清單嘅 App Store 項，唔好將網站縮到得返 Steam
        try:
            old = json.loads(Path(args.output).read_text(encoding="utf-8"))
            kept = [i for i in old.get("items", []) if i.get("platform") == "appstore"]
            if kept:
                print(f"保留舊清單 App Store {len(kept)} 項", file=sys.stderr)
                items.extend(kept)
        except Exception:  # noqa: BLE001
            pass

    try:
        steam = steam_items()
        print(f"Steam：{len(steam)} 項")
        items.extend(steam)
    except Exception as err:  # noqa: BLE001
        failures.append(f"Steam 來源失敗：{err}")
        print(failures[-1], file=sys.stderr)

    # 去重（同一平台同一連結只留一項）
    seen = set()
    unique = []
    for item in items:
        key = (item["platform"], item["url"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)

    unique.sort(key=lambda i: (
        KIND_ORDER.get(i["kind"], 9),
        HK_ORDER.get(i["hkStatus"], 9),
        i["platform"],
        i["title"].lower(),
    ))

    payload = {
        "date": args.date,
        "updatedAt": datetime.now(HKT).isoformat(timespec="seconds"),
        "items": unique,
    }
    output_path = Path(args.output)
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"已寫入 {output_path}，共 {len(unique)} 項")

    if len(failures) == 2:
        print("兩個來源都失敗", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
