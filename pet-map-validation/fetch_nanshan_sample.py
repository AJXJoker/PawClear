#!/usr/bin/env python3
"""南山片区样本数据采集 + 政府宠物公园页验证"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import requests

# Key 从环境变量或项目 txt 读取
def load_amap_key() -> str:
    key = os.getenv("AMAP_KEY", "")
    if key:
        return key
    txt = Path(__file__).resolve().parent.parent / "新建 文本文档.txt"
    if txt.exists():
        m = re.search(r"Key[:：]\s*([a-fA-F0-9]+)", txt.read_text(encoding="utf-8"))
        if m:
            return m.group(1)
    raise SystemExit("未找到 AMAP_KEY")


AMAP_KEY = load_amap_key()
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
}

# 南山区中心（深圳湾/区政府一带）
NANSHAN_CENTER = (22.5333, 113.9304)  # lat, lng
CITY = "深圳"
GOV_PARK_URL = "https://cgj.sz.gov.cn/zjcg/zh/content/post_10406034.html"

# 政府文章中的 11 座宠物公园（全深圳）
GOV_PET_PARKS = [
    "景田北六街宠物公园",      # 福田，近南山边界
    "洪湖东宠物乐园",          # 罗湖
    "春天海社区公园",          # 盐田
    "四海公园宠物乐园",        # 南山 ★
    "灵芝街心宠物公园",        # 宝安
    "龙岗河干流宠物乐园",      # 龙岗
    "龙华区宠物公园",          # 龙华
    "坪山养犬教育科普基地",    # 坪山
    "光明区宠物公园",          # 光明
    "大鹏宠物公园",            # 大鹏
    "深汕特别合作区宠物乐园",  # 深汕
]

NANSHAN_KEYWORDS = ["南山", "蛇口", "前海", "深圳湾", "华侨城"]


def amap_get(endpoint: str, params: dict) -> dict:
    params = {**params, "key": AMAP_KEY}
    r = requests.get(f"https://restapi.amap.com/v3/place/{endpoint}", params=params, timeout=20)
    r.raise_for_status()
    data = r.json()
    if data.get("status") != "1":
        raise RuntimeError(data.get("info", str(data)))
    return data


def amap_around(types: str, radius: int = 5000, keywords: str = "") -> list[dict]:
    lng, lat = NANSHAN_CENTER[1], NANSHAN_CENTER[0]
    params = {
        "location": f"{lng},{lat}",
        "radius": radius,
        "city": CITY,
        "offset": 25,
        "page": 1,
        "extensions": "all",
    }
    if types:
        params["types"] = types
    if keywords:
        params["keywords"] = keywords

    all_pois = []
    for page in range(1, 4):  # 最多 75 条
        params["page"] = page
        data = amap_get("around", params)
        pois = data.get("pois", [])
        if not pois:
            break
        all_pois.extend(pois)
        if len(pois) < 25:
            break
    return all_pois


def amap_text(keywords: str, types: str = "", city: str = CITY) -> list[dict]:
    params = {
        "keywords": keywords,
        "city": city,
        "offset": 25,
        "page": 1,
        "extensions": "all",
    }
    if types:
        params["types"] = types

    all_pois = []
    for page in range(1, 5):
        params["page"] = page
        data = amap_get("text", params)
        pois = data.get("pois", [])
        if not pois:
            break
        all_pois.extend(pois)
        if len(pois) < 25:
            break
    return all_pois


def normalize_poi(p: dict, source: str, category: str) -> dict:
    loc = p.get("location", "")
    lng, lat = ("", "")
    if loc and "," in loc:
        lng, lat = loc.split(",", 1)
    return {
        "name": p.get("name"),
        "address": p.get("address") or p.get("adname", ""),
        "district": p.get("adname", ""),
        "location": {"lng": lng, "lat": lat},
        "tel": p.get("tel", ""),
        "type": p.get("type", ""),
        "category": category,
        "source": source,
        "amap_id": p.get("id"),
    }


def is_nanshan(poi: dict) -> bool:
    text = f"{poi.get('district','')} {poi.get('address','')} {poi.get('name','')}"
    return any(k in text for k in NANSHAN_KEYWORDS) or poi.get("district") == "南山区"


def fetch_gov_park_page() -> dict:
    result = {"url": GOV_PARK_URL, "ok": False, "parks_found": [], "sections": [], "error": ""}
    try:
        r = requests.get(GOV_PARK_URL, headers=HEADERS, timeout=25)
        result["status_code"] = r.status_code
        result["html_len"] = len(r.text)
        if r.status_code != 200:
            result["error"] = f"HTTP {r.status_code}"
            return result

        html = r.text
        found = [name for name in GOV_PET_PARKS if name in html]
        sections = re.findall(
            r"0\s*\d\s*[\r\n]+([^<\r\n]{2,40}(?:宠物|公园|乐园)[^<\r\n]{0,30})",
            html,
        )
        result["ok"] = len(found) >= 8
        result["parks_found"] = found
        result["sections"] = [s.strip() for s in sections]
        result["has_rules"] = "暂时无法带宠物" in html or "免费开放" in html
    except Exception as e:
        result["error"] = str(e)
    return result


def geocode_gov_parks() -> list[dict]:
    rows = []
    for name in GOV_PET_PARKS:
        try:
            data = amap_get("text", {"keywords": name, "city": CITY, "offset": 1, "page": 1})
            pois = data.get("pois", [])
            if not pois:
                rows.append({"gov_name": name, "matched": False})
                continue
            p = pois[0]
            item = normalize_poi(p, "gov_list+amap_geocode", "official_pet_park")
            item["gov_name"] = name
            item["matched"] = True
            item["in_nanshan"] = is_nanshan(item)
            rows.append(item)
        except Exception as e:
            rows.append({"gov_name": name, "matched": False, "error": str(e)})
    return rows


def main() -> int:
    print("=" * 60)
    print("南山片区样本数据采集")
    print(f"中心点: {NANSHAN_CENTER} (南山区)")
    print("=" * 60)

    # 1. 政府页
    print("\n[1] 验证政府宠物公园名单页...")
    gov = fetch_gov_park_page()
    if gov.get("ok"):
        print(f"  OK - HTTP {gov['status_code']}, {gov['html_len']} 字符")
        print(f"  匹配公园名: {len(gov['parks_found'])}/11")
        for p in gov["parks_found"]:
            print(f"    - {p}")
    else:
        print(f"  FAIL - {gov.get('error') or '匹配不足'}")
        if gov.get("parks_found"):
            print(f"  部分匹配: {gov['parks_found']}")

    # 2. 南山周边公园 POI
    print("\n[2] 高德周边公园 (5km, type=110101)...")
    parks_raw = amap_around("110101", radius=5000)
    parks = [normalize_poi(p, "amap_around", "park") for p in parks_raw]
    parks_nanshan = [p for p in parks if is_nanshan(p)]
    print(f"  共 {len(parks)} 条, 南山区 {len(parks_nanshan)} 条")
    for p in parks_nanshan[:8]:
        print(f"    - {p['name']} | {p['address']}")

    # 3. 宠物公园关键词
    print("\n[3] 高德关键词「宠物公园」(深圳)...")
    pet_parks_raw = amap_text("宠物公园")
    pet_parks = [normalize_poi(p, "amap_keyword", "pet_park_keyword") for p in pet_parks_raw]
    pet_parks_nanshan = [p for p in pet_parks if is_nanshan(p)]
    print(f"  全市 {len(pet_parks)} 条, 南山相关 {len(pet_parks_nanshan)} 条")
    for p in pet_parks_nanshan[:10]:
        print(f"    - {p['name']} | {p['district']} {p['address']}")

    # 4. 宠物友好餐饮
    print("\n[4] 高德周边「宠物友好」餐饮 (5km)...")
    friendly_raw = amap_around("", radius=5000, keywords="宠物友好")
    friendly = [normalize_poi(p, "amap_around_keyword", "pet_friendly_merchant") for p in friendly_raw]
    friendly_nanshan = [p for p in friendly if is_nanshan(p)]
    print(f"  共 {len(friendly)} 条, 南山区 {len(friendly_nanshan)} 条")
    for p in friendly_nanshan[:10]:
        print(f"    - {p['name']} | {p['type']}")

    # 5. 政府 11 公园地理编码
    print("\n[5] 政府 11 公园 → 高德坐标...")
    gov_geo = geocode_gov_parks()
    matched = [g for g in gov_geo if g.get("matched")]
    nanshan_official = [g for g in gov_geo if g.get("in_nanshan")]
    print(f"  匹配成功 {len(matched)}/11, 南山区官方宠物公园 {len(nanshan_official)} 座")
    for g in gov_geo:
        flag = "★南山" if g.get("in_nanshan") else ("✓" if g.get("matched") else "✗")
        loc = g.get("location", {})
        print(f"    [{flag}] {g.get('gov_name')} -> {g.get('name', '未匹配')} {loc}")

    # 汇总输出
    output = {
        "meta": {
            "city": "深圳",
            "area": "南山区",
            "center": {"lat": NANSHAN_CENTER[0], "lng": NANSHAN_CENTER[1]},
            "radius_m": 5000,
        },
        "gov_page": gov,
        "datasets": {
            "parks_around_5km": parks_nanshan,
            "pet_park_keyword_nanshan": pet_parks_nanshan,
            "pet_friendly_merchant_around_5km": friendly_nanshan,
            "official_pet_parks_geocoded": gov_geo,
        },
        "counts": {
            "parks_around_nanshan": len(parks_nanshan),
            "pet_park_keyword_nanshan": len(pet_parks_nanshan),
            "pet_friendly_nanshan": len(friendly_nanshan),
            "gov_parks_in_nanshan": len(nanshan_official),
        },
    }

    out_path = Path(__file__).parent / "nanshan_sample_data.json"
    out_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完整 JSON 已保存: {out_path}")
    print("\n统计:", json.dumps(output["counts"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
