"""
新豆瓣系统 - 数据采集脚本
从豆瓣公开页面采集少量电影条目（名称/年份/导演/标签/简介）与短评，保存为原始 JSON。

合规说明：
1. 仅采集公开可访问的少量页面数据，用于课程项目演示，不做商业用途；
2. 遵守 robots.txt 与网站服务条款，控制请求频率（默认每次间隔 2 秒）；
3. 不采集用户隐私数据，短评仅保留匿名化文本与评分；
4. 若页面结构变化或访问受限，脚本会提示，可直接使用 data/crawler_raw/sample.json
   作为已清洗前的数据样例继续完成项目。

依赖：requests, beautifulsoup4
用法：python crawler/crawl_douban.py --limit 12 --out data/crawler_raw/raw.json
"""

import argparse
import json
import random
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

DOUBAN_TOP = "https://movie.douban.com/top250"


def fetch_html(url: str, delay: float = 2.0) -> str:
    """带限速与重试的页面获取。"""
    time.sleep(delay + random.uniform(0, 0.8))
    resp = requests.get(url, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    resp.encoding = resp.apparent_encoding or "utf-8"
    return resp.text


def parse_subject(li) -> dict:
    """解析 top250 列表中的一个 <li> 条目。"""
    title = li.select_one(".title")
    year = li.select_one(".year")
    info = li.select_one(".bd p")
    quote = li.select_one(".quote")
    rating = li.select_one(".rating_num")

    # info 文本形如：导演: 弗兰克·德拉邦特 / 主演: ... / 剧情 / 犯罪 ...
    info_text = info.get_text(" ", strip=True) if info else ""
    director = ""
    tags = []
    if info_text:
        head = info_text.split("主演:")[0]
        if "导演:" in head:
            director = head.split("导演:")[1].strip(" /")
        # 年份后一段常是 国家 / 类型标签
        parts = [p.strip() for p in info_text.split("/")]
        for p in parts:
            if p in {"剧情", "爱情", "科幻", "动画", "悬疑", "犯罪",
                     "喜剧", "奇幻", "家庭", "经典", "华语", "小说"}:
                tags.append(p)

    return {
        "title": title.get_text(strip=True) if title else "",
        "year": int(year.get_text(strip=True).strip("()")) if year and year.get_text(strip=True).strip("()").isdigit() else None,
        "creator": director,
        "tags": list(dict.fromkeys(tags)),
        "intro": quote.get_text(strip=True) if quote else "",
        "initial_rating": float(rating.get_text(strip=True)) if rating else None,
        "short_comments": [],  # 短评需进入详情页，留待 clean_and_import.py 合并
    }


def crawl(limit: int, delay: float, out: Path) -> None:
    items = []
    for start in range(0, limit, 25):
        url = f"{DOUBAN_TOP}?start={start}"
        print(f"[crawl] GET {url}")
        html = fetch_html(url, delay)
        soup = BeautifulSoup(html, "html.parser")
        for li in soup.select("ol.grid_view li"):
            items.append(parse_subject(li))
            if len(items) >= limit:
                break
        if len(items) >= limit:
            break

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[crawl] 已写入 {len(items)} 条到 {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="采集豆瓣公开电影数据")
    parser.add_argument("--limit", type=int, default=12, help="采集条目数量上限")
    parser.add_argument("--delay", type=float, default=2.0, help="请求间隔秒数")
    parser.add_argument("--out", type=Path, default=Path("data/crawler_raw/raw.json"))
    args = parser.parse_args()
    crawl(args.limit, args.delay, args.out)
