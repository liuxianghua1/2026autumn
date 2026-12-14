"""
新豆瓣系统 - 数据清洗与入库脚本

两条路径：
1) 清洗 crawler_raw/raw.json -> 输出 data/cleaned_works.json（去空值、统一标签、限定范围）
2) 可选：直接把本项目自带的 sql/seed.sql 导入 PostgreSQL（推荐演示路径）

脚本使用 psycopg2 直连数据库，执行 schema.sql 与 seed.sql，
便于在 README 的一条命令中完成"建库+导数据"。

依赖：psycopg2-binary
用法：
  python crawler/clean_and_import.py --clean
  python crawler/clean_and_import.py --import \
      --dsn "postgresql://postgres:123456@localhost:5432/douban"
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALID_TAGS = {"剧情", "科幻", "动画", "爱情", "悬疑", "犯罪",
              "喜剧", "奇幻", "家庭", "经典", "华语", "小说"}


def clean(raw_path: Path, out_path: Path) -> None:
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    cleaned = []
    for item in raw:
        title = (item.get("title") or "").strip()
        if not title:
            continue  # 丢弃无标题记录
        year = item.get("year")
        if year is not None and not (1800 <= int(year) <= 2100):
            year = None
        tags = [t.strip() for t in item.get("tags", []) if t.strip() in VALID_TAGS]
        cleaned.append({
            "title": title,
            "work_type": "movie",
            "release_year": year,
            "creator": (item.get("creator") or "").strip()[:100],
            "intro": (item.get("intro") or "").strip()[:500],
            "tags": list(dict.fromkeys(tags)),
            "initial_rating": item.get("initial_rating"),
            "short_comments": item.get("short_comments", []),
        })
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[clean] {len(raw)} -> {len(cleaned)} 条，写入 {out_path}")


def import_sql(dsn: str) -> None:
    import psycopg2

    schema = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    seed = (ROOT / "sql" / "seed.sql").read_text(encoding="utf-8")
    with psycopg2.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(schema)
            cur.execute(seed)
    print("[import] schema.sql 与 seed.sql 执行完成")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="清洗豆瓣数据 / 导入示例数据")
    p.add_argument("--clean", action="store_true", help="清洗原始 JSON")
    p.add_argument("--import", dest="do_import", action="store_true", help="导入 SQL 到 PostgreSQL")
    p.add_argument("--dsn", default="postgresql://postgres:123456@localhost:5432/douban")
    p.add_argument("--raw", type=Path, default=ROOT / "data" / "crawler_raw" / "raw.json")
    p.add_argument("--out", type=Path, default=ROOT / "data" / "cleaned_works.json")
    a = p.parse_args()
    if a.clean:
        clean(a.raw, a.out)
    if a.do_import:
        import_sql(a.dsn)
    if not (a.clean or a.do_import):
        p.print_help()
