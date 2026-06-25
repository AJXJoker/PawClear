#!/usr/bin/env python3
"""
深圳宠物友好地图 - 数据源技术可行性验证脚本
优先级: 高德/腾讯 POI API > 政府公开页 > 第三方平台探测
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import quote

import requests

# ---------------------------------------------------------------------------
# 配置（API Key 从环境变量读取，勿硬编码）
# ---------------------------------------------------------------------------
AMAP_KEY = os.getenv("AMAP_KEY", "")
TENCENT_KEY = os.getenv("TENCENT_KEY", "")

SHENZHEN_CENTER = (22.5431, 114.0579)  # 市政府附近
CITY = "深圳"
CITY_ADCODE = "440300"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/json,*/*",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

GOV_URLS = [
    {
        "name": "深圳城管局-宠物公园名单",
        "url": "https://cgj.sz.gov.cn/zjcg/zh/content/post_10406034.html",
    },
    {
        "name": "深圳市场监管局-它经济报道",
        "url": "https://amr.sz.gov.cn/xxgk/xwzx/mtbd/content/post_12339554.html",
    },
]

# 公园名称关键词（用于从政府 HTML 提取）
PARK_NAME_PATTERNS = [
    r"景田北六街宠物公园",
    r"洪湖东宠物乐园",
    r"春天海社区公园",
    r"四海公园宠物乐园",
    r"灵芝街心宠物公园",
    r"龙岗河干流宠物乐园",
    r"龙华区宠物公园",
    r"坪山养犬教育科普基地",
    r"光明区宠物公园",
    r"大鹏宠物公园",
    r"深汕特别合作区宠物乐园",
]

THIRD_PARTY_PROBES = [
    {
        "name": "大众点评-深圳宠物友好搜索页",
        "url": "https://www.dianping.com/shenzhen/ch10/g110",
        "type": "html",
    },
    {
        "name": "小红书-宠物友好深圳(搜索页)",
        "url": "https://www.xiaohongshu.com/search_result?keyword=" + quote("深圳 宠物友好"),
        "type": "html",
    },
]


@dataclass
class ProbeResult:
    source: str
    status: str  # ok | partial | fail | skip
    message: str
    sample_count: int = 0
    samples: list[dict[str, Any]] = field(default_factory=list)
    raw_hint: str = ""


def _get(url: str, params: dict | None = None, timeout: int = 15) -> requests.Response:
    return requests.get(url, params=params, headers=HEADERS, timeout=timeout)


# ---------------------------------------------------------------------------
# 1. 高德 POI API
# ---------------------------------------------------------------------------
def probe_amap() -> list[ProbeResult]:
    results: list[ProbeResult] = []
    if not AMAP_KEY:
        results.append(
            ProbeResult(
                source="高德 POI API",
                status="skip",
                message="未设置 AMAP_KEY 环境变量，跳过。请在高德开放平台申请 Web 服务 Key。",
            )
        )
        return results

    lng, lat = SHENZHEN_CENTER[1], SHENZHEN_CENTER[0]

    # 1a 周边公园
    try:
        r = _get(
            "https://restapi.amap.com/v3/place/around",
            {
                "key": AMAP_KEY,
                "location": f"{lng},{lat}",
                "types": "110101",
                "radius": 5000,
                "city": CITY,
                "offset": 10,
                "page": 1,
                "extensions": "base",
            },
        )
        data = r.json()
        if data.get("status") != "1":
            results.append(
                ProbeResult(
                    source="高德-周边公园(110101)",
                    status="fail",
                    message=f"API 返回错误: {data.get('info', data)}",
                )
            )
        else:
            pois = data.get("pois", [])
            samples = [
                {
                    "name": p.get("name"),
                    "address": p.get("address"),
                    "location": p.get("location"),
                    "type": p.get("type"),
                }
                for p in pois[:5]
            ]
            results.append(
                ProbeResult(
                    source="高德-周边公园(110101)",
                    status="ok",
                    message=f"5km 内公园 POI 共 {data.get('count', len(pois))} 条",
                    sample_count=int(data.get("count", len(pois))),
                    samples=samples,
                )
            )
    except Exception as e:
        results.append(
            ProbeResult(
                source="高德-周边公园(110101)",
                status="fail",
                message=str(e),
            )
        )

    # 1b 关键词 宠物友好
    try:
        r = _get(
            "https://restapi.amap.com/v3/place/text",
            {
                "key": AMAP_KEY,
                "keywords": "宠物友好",
                "types": "050000",
                "city": CITY,
                "offset": 10,
                "page": 1,
                "extensions": "base",
            },
        )
        data = r.json()
        if data.get("status") != "1":
            results.append(
                ProbeResult(
                    source="高德-关键词「宠物友好」餐饮",
                    status="fail",
                    message=f"API 返回错误: {data.get('info', data)}",
                )
            )
        else:
            pois = data.get("pois", [])
            samples = [
                {
                    "name": p.get("name"),
                    "address": p.get("address"),
                    "location": p.get("location"),
                }
                for p in pois[:5]
            ]
            results.append(
                ProbeResult(
                    source="高德-关键词「宠物友好」餐饮",
                    status="ok" if pois else "partial",
                    message=f"关键词命中 {data.get('count', len(pois))} 条（需人工核实是否真友好）",
                    sample_count=int(data.get("count", len(pois))),
                    samples=samples,
                    raw_hint="无「是否允许宠物」字段，仅作候选线索",
                )
            )
    except Exception as e:
        results.append(
            ProbeResult(
                source="高德-关键词「宠物友好」餐饮",
                status="fail",
                message=str(e),
            )
        )

    # 1c 关键词 宠物公园
    try:
        r = _get(
            "https://restapi.amap.com/v3/place/text",
            {
                "key": AMAP_KEY,
                "keywords": "宠物公园",
                "city": CITY,
                "offset": 20,
                "page": 1,
                "extensions": "base",
            },
        )
        data = r.json()
        if data.get("status") == "1":
            pois = data.get("pois", [])
            results.append(
                ProbeResult(
                    source="高德-关键词「宠物公园」",
                    status="ok" if pois else "partial",
                    message=f"命中 {data.get('count', len(pois))} 条",
                    sample_count=int(data.get("count", len(pois))),
                    samples=[
                        {"name": p.get("name"), "location": p.get("location")}
                        for p in pois[:8]
                    ],
                )
            )
    except Exception as e:
        results.append(
            ProbeResult(
                source="高德-关键词「宠物公园」",
                status="fail",
                message=str(e),
            )
        )

    return results


# ---------------------------------------------------------------------------
# 2. 腾讯位置服务 POI API
# ---------------------------------------------------------------------------
def probe_tencent() -> list[ProbeResult]:
    results: list[ProbeResult] = []
    if not TENCENT_KEY:
        results.append(
            ProbeResult(
                source="腾讯位置服务 API",
                status="skip",
                message="未设置 TENCENT_KEY 环境变量，跳过。请在腾讯位置服务申请 Key。",
            )
        )
        return results

    lat, lng = SHENZHEN_CENTER

    try:
        r = _get(
            "https://apis.map.qq.com/ws/place/v1/search",
            {
                "key": TENCENT_KEY,
                "keyword": "公园",
                "boundary": f"nearby({lat},{lng},5000)",
                "page_size": 10,
                "page_index": 1,
            },
        )
        data = r.json()
        if data.get("status") != 0:
            results.append(
                ProbeResult(
                    source="腾讯-周边公园",
                    status="fail",
                    message=f"API 错误 status={data.get('status')} msg={data.get('message', data)}",
                )
            )
        else:
            items = data.get("data", [])
            results.append(
                ProbeResult(
                    source="腾讯-周边公园",
                    status="ok",
                    message=f"返回 {len(items)} 条（本页）",
                    sample_count=len(items),
                    samples=[
                        {
                            "title": i.get("title"),
                            "address": i.get("address"),
                            "location": i.get("location"),
                        }
                        for i in items[:5]
                    ],
                )
            )
    except Exception as e:
        results.append(
            ProbeResult(
                source="腾讯-周边公园",
                status="fail",
                message=str(e),
            )
        )

    try:
        r = _get(
            "https://apis.map.qq.com/ws/place/v1/search",
            {
                "key": TENCENT_KEY,
                "keyword": "宠物友好",
                "boundary": f"region(深圳,0)",
                "page_size": 10,
                "page_index": 1,
            },
        )
        data = r.json()
        if data.get("status") == 0:
            items = data.get("data", [])
            results.append(
                ProbeResult(
                    source="腾讯-关键词「宠物友好」",
                    status="ok" if items else "partial",
                    message=f"返回 {len(items)} 条候选",
                    sample_count=len(items),
                    samples=[
                        {"title": i.get("title"), "address": i.get("address")}
                        for i in items[:5]
                    ],
                    raw_hint="无宠物准入规则字段",
                )
            )
        else:
            results.append(
                ProbeResult(
                    source="腾讯-关键词「宠物友好」",
                    status="fail",
                    message=str(data.get("message", data)),
                )
            )
    except Exception as e:
        results.append(
            ProbeResult(
                source="腾讯-关键词「宠物友好」",
                status="fail",
                message=str(e),
            )
        )

    return results


# ---------------------------------------------------------------------------
# 3. 政府公开页面
# ---------------------------------------------------------------------------
def probe_gov_pages() -> list[ProbeResult]:
    results: list[ProbeResult] = []

    for item in GOV_URLS:
        name, url = item["name"], item["url"]
        try:
            r = _get(url)
            html = r.text
            status_code = r.status_code

            if status_code != 200:
                results.append(
                    ProbeResult(
                        source=f"政府页-{name}",
                        status="fail",
                        message=f"HTTP {status_code}，可能被 WAF 拦截，需浏览器 UA/代理或人工复制",
                    )
                )
                continue

            found_parks = [p for p in PARK_NAME_PATTERNS if re.search(p, html)]
            # 提取 0x 序号段落标题（城管局文章结构）
            section_titles = re.findall(
                r"0\s*\d\s*[\r\n]+([^<\r\n]{2,30}(?:宠物|公园|乐园)[^<\r\n]{0,20})",
                html,
            )

            results.append(
                ProbeResult(
                    source=f"政府页-{name}",
                    status="ok" if found_parks else "partial",
                    message=(
                        f"HTTP 200, 页面 {len(html)} 字符; "
                        f"匹配已知公园名 {len(found_parks)}/{len(PARK_NAME_PATTERNS)}; "
                        f"段落标题 {len(section_titles)} 个"
                    ),
                    sample_count=len(found_parks),
                    samples=[
                        {"matched_park": p} for p in found_parks[:11]
                    ]
                    + [{"section": t.strip()} for t in section_titles[:5]],
                    raw_hint="可 BeautifulSoup 解析正文，稳定性高于商业平台爬虫",
                )
            )
        except Exception as e:
            results.append(
                ProbeResult(
                    source=f"政府页-{name}",
                    status="fail",
                    message=str(e),
                )
            )
        time.sleep(0.5)

    return results


# ---------------------------------------------------------------------------
# 4. 第三方平台可达性探测（不做深度爬取，仅测是否可访问/是否反爬）
# ---------------------------------------------------------------------------
def probe_third_party() -> list[ProbeResult]:
    results: list[ProbeResult] = []

    for item in THIRD_PARTY_PROBES:
        name, url = item["name"], item["url"]
        try:
            r = _get(url, timeout=12)
            html = r.text
            code = r.status_code

            # 常见反爬信号
            blocked_signals = [
                "验证" in html and len(html) < 8000,
                "captcha" in html.lower(),
                "访问过于频繁" in html,
                "请登录" in html[:3000] and "dianping" in url,
                code in (403, 429, 503),
            ]

            # 大众点评店铺卡片特征
            has_shop = "shop-list" in html or "shopName" in html or "data-shopid" in html
            # 小红书笔记特征
            has_note = "note" in html.lower() or "xiaohongshu" in html

            if any(blocked_signals):
                status = "fail"
                msg = f"HTTP {code}, 疑似反爬/需登录, 页面 {len(html)} 字符"
            elif code == 200 and (has_shop or has_note):
                status = "partial"
                msg = (
                    f"HTTP 200 可拿到 HTML({len(html)}字符)，"
                    f"但动态数据可能需 JS 渲染/签名接口，不适合简单 requests 爬虫"
                )
            else:
                status = "partial"
                msg = f"HTTP {code}, 页面 {len(html)} 字符, 未检测到结构化店铺数据"

            results.append(
                ProbeResult(
                    source=f"第三方-{name}",
                    status=status,
                    message=msg,
                    raw_hint="建议: 人工导出/官方合作/API，不建议生产环境裸爬",
                )
            )
        except Exception as e:
            results.append(
                ProbeResult(
                    source=f"第三方-{name}",
                    status="fail",
                    message=str(e),
                )
            )
        time.sleep(1)

    return results


# ---------------------------------------------------------------------------
# 5. 交叉验证：政府公园名能否在高德搜到坐标（需 AMAP_KEY）
# ---------------------------------------------------------------------------
def cross_validate_gov_vs_amap() -> ProbeResult:
    if not AMAP_KEY:
        return ProbeResult(
            source="交叉验证-政府公园名→高德坐标",
            status="skip",
            message="需要 AMAP_KEY",
        )

    matched = []
    failed = []
    for park in PARK_NAME_PATTERNS[:5]:  # 抽 5 个验证
        try:
            r = _get(
                "https://restapi.amap.com/v3/place/text",
                {
                    "key": AMAP_KEY,
                    "keywords": park,
                    "city": CITY,
                    "offset": 1,
                    "page": 1,
                },
            )
            data = r.json()
            pois = data.get("pois", [])
            if pois:
                matched.append(
                    {
                        "gov_name": park,
                        "amap_name": pois[0].get("name"),
                        "location": pois[0].get("location"),
                    }
                )
            else:
                failed.append(park)
            time.sleep(0.2)
        except Exception as e:
            failed.append(f"{park}({e})")

    return ProbeResult(
        source="交叉验证-政府公园名→高德坐标",
        status="ok" if len(matched) >= 3 else "partial",
        message=f"5 个样本中 {len(matched)} 个成功匹配坐标, 失败 {len(failed)}",
        sample_count=len(matched),
        samples=matched,
        raw_hint="政府名单 + 高德 API 可组成「有坐标的高质量遛狗地」",
    )


def print_report(all_results: list[ProbeResult]) -> None:
    print("\n" + "=" * 72)
    print("深圳宠物友好地图 - 数据源技术可行性验证报告")
    print("=" * 72)

    status_icon = {"ok": "[OK]", "partial": "[WARN]", "fail": "[FAIL]", "skip": "[SKIP]"}

    for r in all_results:
        icon = status_icon.get(r.status, "?")
        print(f"\n{icon} [{r.status.upper()}] {r.source}")
        print(f"   {r.message}")
        if r.raw_hint:
            print(f"   提示: {r.raw_hint}")
        if r.samples:
            print("   样本:")
            for s in r.samples[:5]:
                print(f"     - {s}")

    # 汇总
    ok = sum(1 for r in all_results if r.status == "ok")
    partial = sum(1 for r in all_results if r.status == "partial")
    fail = sum(1 for r in all_results if r.status == "fail")
    skip = sum(1 for r in all_results if r.status == "skip")

    print("\n" + "-" * 72)
    print(f"汇总: OK={ok}  WARN={partial}  FAIL={fail}  SKIP={skip}  共{len(all_results)}项")
    print("-" * 72)

    if skip > 0 and not AMAP_KEY and not TENCENT_KEY:
        print(
            "\n【下一步】请设置环境变量后重跑:\n"
            "  Windows PowerShell:\n"
            "    $env:AMAP_KEY='你的高德Key'\n"
            "    $env:TENCENT_KEY='你的腾讯Key'  # 可选\n"
            "    python validate_data_sources.py\n"
        )


def main() -> int:
    all_results: list[ProbeResult] = []

    print("开始探测数据源...")
    all_results.extend(probe_gov_pages())
    all_results.extend(probe_third_party())
    all_results.extend(probe_amap())
    all_results.extend(probe_tencent())
    all_results.append(cross_validate_gov_vs_amap())

    print_report(all_results)

    out_path = os.path.join(os.path.dirname(__file__), "validation_report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in all_results], f, ensure_ascii=False, indent=2)
    print(f"\nJSON 报告已保存: {out_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
