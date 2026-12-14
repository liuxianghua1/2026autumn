"""用 PIL 生成新豆瓣系统 ER 图（PNG），无需第三方绘图库。"""
from PIL import Image, ImageDraw, ImageFont

W, H = 1400, 1000
BG = "#ffffff"
BOX = "#eef4fb"
EDGE = "#6b7f99"
PK = "#c0392b"

# 表位置与字段（主键标 *，外键标 #）
TABLES = {
    "users": (60, 60, [
        "* user_id SERIAL", "  username VARCHAR(50) UQ", "  password_hash", "  nickname", "  created_at"]),
    "works": (520, 60, [
        "* work_id SERIAL", "  title VARCHAR(200)", "  work_type movie/book", "  release_year",
        "  creator", "  intro", "  avg_score NUMERIC(3,2)", "  rating_count INT", "  created_at"]),
    "tags": (1000, 60, ["* tag_id SERIAL", "  tag_name VARCHAR(50) UQ"]),
    "ratings": (520, 400, [
        "* rating_id SERIAL", "# user_id  -> users", "# work_id  -> works",
        "  score INT CHECK 1..5", "  comment TEXT", "  like_count INT", "  created_at", "  updated_at"]),
    "user_work_status": (60, 340, [
        "# user_id  -> users", "# work_id  -> works", "  status want/doing/done", "  updated_at"]),
    "work_tags": (1000, 250, ["# work_id -> works", "# tag_id  -> tags", "  PK(work_id,tag_id)"]),
    "collections": (60, 620, [
        "* collection_id SERIAL", "# user_id -> users", "  name VARCHAR(100)", "  description", "  created_at"]),
    "collection_items": (520, 740, [
        "# collection_id -> collections", "# work_id -> works", "  recommendation TEXT", "  added_at", "  PK(collection_id,work_id)"]),
    "review_likes": (1000, 500, [
        "# user_id -> users", "# rating_id -> ratings", "  created_at", "  PK(user_id,rating_id)"]),
    "follows": (1000, 720, [
        "# follower_id -> users", "# followed_id -> users", "  created_at", "  PK(follower_id,followed_id)"]),
}

# 实体间关系线：(起点表, 终点表, 标签)
EDGES = [
    ("ratings", "users", "N:1"), ("ratings", "works", "N:1"),
    ("user_work_status", "users", "N:1"), ("user_work_status", "works", "N:1"),
    ("work_tags", "works", "N:1"), ("work_tags", "tags", "N:1"),
    ("collections", "users", "N:1"), ("collection_items", "collections", "N:1"),
    ("collection_items", "works", "N:1"), ("review_likes", "users", "N:1"),
    ("review_likes", "ratings", "N:1"), ("follows", "users", "N:1 x2"),
]

def font(size, bold=False):
    candidates = [
        "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in candidates:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()

def box_rect(name):
    x, y, fields = TABLES[name]
    h = 26 + len(fields) * 20 + 10
    return (x, y, x + 250, y + h)

def center(name):
    x1, y1, x2, y2 = box_rect(name)
    return ((x1 + x2) // 2, (y1 + y2) // 2)

img = Image.new("RGB", (W, H), BG)
d = ImageDraw.Draw(img)
f_title = font(18, True)
f_field = font(14)

# 先画关系线
for a, b, label in EDGES:
    p1, p2 = center(a), center(b)
    d.line([p1, p2], fill=EDGE, width=2)
    mx, my = (p1[0] + p2[0]) // 2, (p1[1] + p2[1]) // 2
    d.text((mx + 4, my - 8), label, fill="#2c3e50", font=font(12))

# 再画表框
for name, (x, y, fields) in TABLES.items():
    x1, y1, x2, y2 = box_rect(name)
    d.rectangle([x1, y1, x2, y2], fill=BOX, outline="#34495e", width=2)
    d.rectangle([x1, y1, x2, y1 + 26], fill="#34495e")
    d.text((x1 + 10, y1 + 4), name, fill="white", font=f_title)
    for i, fld in enumerate(fields):
        color = PK if fld.strip().startswith("*") else ("#8e44ad" if fld.strip().startswith("#") else "#222")
        d.text((x1 + 10, y1 + 30 + i * 20), fld, fill=color, font=f_field)

d.text((60, 940), "图：新豆瓣系统 ER 图（* 主键，# 外键；关系线上的 N:1 表示多对一）", fill="#555", font=font(14))
out = "docs/er_diagram.png"
img.save(out)
print("saved", out)
