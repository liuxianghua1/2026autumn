"""
新豆瓣系统 - Flask 后端
所有业务数据均存放于 PostgreSQL；前端为最简 Jinja 模板，同时提供 JSON 接口便于 API 测试。

启动：python app/app.py  （或 flask --app app.app:app run）
"""

import hashlib
import secrets
from contextlib import contextmanager
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import (
    Flask, abort, flash, jsonify, redirect, render_template,
    request, session, url_for,
)
from psycopg2 import errors as pg_errors

try:
    from .config import DSN, SECRET_KEY
except ImportError:  # 直接 python app/app.py 运行时
    from config import DSN, SECRET_KEY

app = Flask(__name__, template_folder="templates", static_folder="static")
app.secret_key = SECRET_KEY


# ---------------- 基础设施 ----------------
@contextmanager
def db():
    conn = psycopg2.connect(DSN)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def q(sql, params=None, fetch="all"):
    """便捷查询：返回 dict 列表 / 单行 / 受影响行数。"""
    with db() as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or ())
            if fetch == "all":
                return cur.fetchall()
            if fetch == "one":
                return cur.fetchone()
            if fetch == "none":
                return cur.rowcount
            return None


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100000).hex()
    return f"{salt}:{digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, digest = stored.split(":", 1)
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100000).hex()
    return secrets.compare_digest(calc, digest)


def current_user():
    return session.get("user")


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            if wants_json():
                return jsonify({"error": "unauthorized"}), 401
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def wants_json() -> bool:
    return (
        request.path.startswith("/api/")
        or request.args.get("format") == "json"
        or request.headers.get("Accept", "").startswith("application/json")
    )


def ok(data=None, **extra):
    payload = {"ok": True}
    if data is not None:
        payload["data"] = data
    payload.update(extra)
    return jsonify(payload)


# ---------------- 首页 / 作品浏览检索 ----------------
@app.route("/")
@app.route("/api/works")
def index():
    keyword = request.args.get("q", "").strip()
    tag = request.args.get("tag", "").strip()

    sql = """
        SELECT w.work_id, w.title, w.work_type, w.release_year, w.creator,
               w.avg_score, w.rating_count,
               COALESCE(array_agg(t.tag_name) FILTER (WHERE t.tag_name IS NOT NULL), '{}') AS tags
        FROM works w
        LEFT JOIN work_tags wt ON wt.work_id = w.work_id
        LEFT JOIN tags t ON t.tag_id = wt.tag_id
        WHERE (%s = '' OR w.title ILIKE '%%' || %s || '%%')
          AND (%s = '' OR EXISTS (
                SELECT 1 FROM work_tags wt2 JOIN tags t2 ON t2.tag_id = wt2.tag_id
                WHERE wt2.work_id = w.work_id AND t2.tag_name = %s))
        GROUP BY w.work_id
        ORDER BY w.avg_score DESC, w.rating_count DESC, w.work_id
    """
    works = q(sql, (keyword, keyword, tag, tag))
    all_tags = q("SELECT tag_name FROM tags ORDER BY tag_id")

    if wants_json():
        return ok({"works": works, "tags": [r["tag_name"] for r in all_tags]})
    return render_template("index.html", works=works, tags=all_tags, q=keyword, tag=tag)


@app.route("/work/<int:work_id>")
@app.route("/api/works/<int:work_id>")
def work_detail(work_id):
    work = q("SELECT * FROM works WHERE work_id = %s", (work_id,), "one")
    if not work:
        abort(404)
    tags = q("""SELECT t.tag_name FROM tags t JOIN work_tags wt ON wt.tag_id=t.tag_id
                WHERE wt.work_id=%s ORDER BY t.tag_id""", (work_id,))
    stats = q("SELECT * FROM v_work_stats WHERE work_id=%s", (work_id,), "one")
    reviews = q("""
        SELECT r.rating_id, r.score, r.comment, r.like_count, r.created_at,
               u.user_id, u.nickname, u.username
        FROM ratings r JOIN users u ON u.user_id=r.user_id
        WHERE r.work_id=%s ORDER BY r.created_at DESC
    """, (work_id,))

    mine = None
    my_status = ""
    if current_user():
        mine = q("SELECT * FROM ratings WHERE user_id=%s AND work_id=%s",
                 (current_user()["user_id"], work_id), "one")
        st = q("SELECT status FROM user_work_status WHERE user_id=%s AND work_id=%s",
               (current_user()["user_id"], work_id), "one")
        my_status = st["status"] if st else ""

    if wants_json():
        return ok({"work": work, "tags": [t["tag_name"] for t in tags],
                   "stats": stats, "reviews": reviews, "mine": mine, "my_status": my_status})
    return render_template("detail.html", work=work, tags=tags, stats=stats,
                           reviews=reviews, mine=mine, my_status=my_status)


@app.route("/ranking")
@app.route("/api/ranking")
def ranking():
    rows = q("""SELECT * FROM v_work_stats WHERE rating_count>0
                ORDER BY avg_score DESC, rating_count DESC, work_id LIMIT 20""")
    if wants_json():
        return ok(rows)
    return render_template("ranking.html", rows=rows)


# ---------------- 用户账号 ----------------
@app.route("/register", methods=["GET", "POST"])
@app.route("/api/register", methods=["POST"])
def register():
    if request.method == "GET" and not wants_json():
        return render_template("register.html")
    data = request.get_json(silent=True) or request.form
    username = (data.get("username") or "").strip()
    nickname = (data.get("nickname") or "").strip() or username
    password = data.get("password") or ""
    if not username or not password:
        if wants_json():
            return jsonify({"ok": False, "error": "用户名和密码不能为空"}), 400
        flash("用户名和密码不能为空")
        return redirect(url_for("register"))
    try:
        uid = q("""INSERT INTO users(username,password_hash,nickname)
                   VALUES(%s,%s,%s) RETURNING user_id""",
                (username, hash_password(password), nickname), "one")["user_id"]
    except pg_errors.UniqueViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "用户名已存在"}), 409
        flash("用户名已存在")
        return redirect(url_for("register"))
    session["user"] = {"user_id": uid, "username": username, "nickname": nickname}
    if wants_json():
        return ok({"user_id": uid, "username": username, "nickname": nickname})
    return redirect(url_for("index"))


@app.route("/login", methods=["GET", "POST"])
@app.route("/api/login", methods=["POST"])
def login():
    if request.method == "GET" and not wants_json():
        return render_template("login.html")
    data = request.get_json(silent=True) or request.form
    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    row = q("SELECT * FROM users WHERE username=%s", (username,), "one")
    if not row or not verify_password(password, row["password_hash"]):
        if wants_json():
            return jsonify({"ok": False, "error": "用户名或密码错误"}), 401
        flash("用户名或密码错误")
        return redirect(url_for("login"))
    session["user"] = {"user_id": row["user_id"], "username": row["username"],
                       "nickname": row["nickname"]}
    if wants_json():
        return ok({"user_id": row["user_id"], "username": row["username"]})
    return redirect(url_for("index"))


@app.route("/logout")
@app.route("/api/logout")
def logout():
    session.clear()
    if wants_json():
        return ok()
    return redirect(url_for("index"))


@app.route("/me")
@app.route("/api/me")
@login_required
def me():
    uid = current_user()["user_id"]
    ratings = q("""SELECT r.*, w.title FROM ratings r JOIN works w ON w.work_id=r.work_id
                   WHERE r.user_id=%s ORDER BY r.updated_at DESC""", (uid,))
    statuses = q("""SELECT s.status, w.work_id, w.title FROM user_work_status s
                    JOIN works w ON w.work_id=s.work_id WHERE s.user_id=%s""", (uid,))
    collections = q("SELECT * FROM collections WHERE user_id=%s ORDER BY created_at DESC", (uid,))
    followers = q("""SELECT u.user_id,u.nickname FROM follows f JOIN users u ON u.user_id=f.follower_id
                     WHERE f.followed_id=%s""", (uid,))
    following = q("""SELECT u.user_id,u.nickname FROM follows f JOIN users u ON u.user_id=f.followed_id
                     WHERE f.follower_id=%s""", (uid,))
    if wants_json():
        return ok({"ratings": ratings, "statuses": statuses, "collections": collections,
                   "followers": followers, "following": following})
    return render_template("me.html", ratings=ratings, statuses=statuses,
                           collections=collections, followers=followers, following=following)


# ---------------- 评分与短评 ----------------
@app.route("/work/<int:work_id>/status", methods=["POST"])
@app.route("/api/works/<int:work_id>/status", methods=["POST"])
@login_required
def set_status(work_id):
    data = request.get_json(silent=True) or request.form
    status = data.get("status", "")
    if status not in ("want", "doing", "done"):
        if wants_json():
            return jsonify({"ok": False, "error": "非法状态"}), 400
        return redirect(url_for("work_detail", work_id=work_id))
    q("""INSERT INTO user_work_status(user_id,work_id,status) VALUES(%s,%s,%s)
         ON CONFLICT (user_id,work_id) DO UPDATE SET status=EXCLUDED.status,
         updated_at=CURRENT_TIMESTAMP""",
      (current_user()["user_id"], work_id, status), "none")
    if wants_json():
        return ok({"status": status})
    return redirect(url_for("work_detail", work_id=work_id))


@app.route("/work/<int:work_id>/rating", methods=["POST"])
@app.route("/api/works/<int:work_id>/rating", methods=["POST"])
@login_required
def save_rating(work_id):
    """新增或修改评分（同一用户对同一作品只保留一条）。"""
    data = request.get_json(silent=True) or request.form
    try:
        score = int(data.get("score"))
    except (TypeError, ValueError):
        score = 0
    comment = (data.get("comment") or "").strip()
    if score < 1 or score > 5:
        if wants_json():
            return jsonify({"ok": False, "error": "评分必须为 1~5 的整数"}), 400
        flash("评分必须为 1~5 的整数")
        return redirect(url_for("work_detail", work_id=work_id))
    q("""INSERT INTO ratings(user_id,work_id,score,comment) VALUES(%s,%s,%s,%s)
         ON CONFLICT (user_id,work_id) DO UPDATE
         SET score=EXCLUDED.score, comment=EXCLUDED.comment, updated_at=CURRENT_TIMESTAMP""",
      (current_user()["user_id"], work_id, score, comment), "none")
    if wants_json():
        return ok({"score": score, "comment": comment})
    return redirect(url_for("work_detail", work_id=work_id))


@app.route("/work/<int:work_id>/rating/delete", methods=["POST"])
@app.route("/api/works/<int:work_id>/rating/delete", methods=["POST"])
@login_required
def delete_rating(work_id):
    n = q("DELETE FROM ratings WHERE user_id=%s AND work_id=%s",
          (current_user()["user_id"], work_id), "none")
    if wants_json():
        return ok({"deleted": n})
    return redirect(url_for("work_detail", work_id=work_id))


@app.route("/rating/<int:rating_id>/like", methods=["POST"])
@app.route("/api/ratings/<int:rating_id>/like", methods=["POST"])
@login_required
def like_review(rating_id):
    try:
        q("INSERT INTO review_likes(user_id,rating_id) VALUES(%s,%s)",
          (current_user()["user_id"], rating_id), "none")
    except pg_errors.ForeignKeyViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "短评不存在"}), 404
        return redirect(url_for("index"))
    except pg_errors.UniqueViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "不能重复点赞"}), 409
    if wants_json():
        return ok()
    return redirect(request.referrer or url_for("index"))


@app.route("/rating/<int:rating_id>/unlike", methods=["POST"])
@app.route("/api/ratings/<int:rating_id>/unlike", methods=["POST"])
@login_required
def unlike_review(rating_id):
    q("DELETE FROM review_likes WHERE user_id=%s AND rating_id=%s",
      (current_user()["user_id"], rating_id), "none")
    if wants_json():
        return ok()
    return redirect(request.referrer or url_for("index"))


# ---------------- 片单 / 豆列 ----------------
@app.route("/collections")
@app.route("/api/collections")
@login_required
def collections():
    uid = current_user()["user_id"]
    rows = q("""SELECT c.*, (SELECT COUNT(*) FROM collection_items ci
                WHERE ci.collection_id=c.collection_id) AS item_count
                FROM collections c WHERE c.user_id=%s ORDER BY c.created_at DESC""", (uid,))
    if wants_json():
        return ok(rows)
    return render_template("collections.html", rows=rows)


@app.route("/collection/create", methods=["POST"])
@app.route("/api/collections", methods=["POST"])
@login_required
def create_collection():
    data = request.get_json(silent=True) or request.form
    name = (data.get("name") or "").strip()
    desc = (data.get("description") or "").strip()
    if not name:
        if wants_json():
            return jsonify({"ok": False, "error": "片单名称不能为空"}), 400
        return redirect(url_for("collections"))
    try:
        cid = q("""INSERT INTO collections(user_id,name,description) VALUES(%s,%s,%s)
                   RETURNING collection_id""",
                (current_user()["user_id"], name, desc), "one")["collection_id"]
    except pg_errors.UniqueViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "同名片单已存在"}), 409
        return redirect(url_for("collections"))
    if wants_json():
        return ok({"collection_id": cid})
    return redirect(url_for("collection_detail", collection_id=cid))


@app.route("/collection/<int:collection_id>")
@app.route("/api/collections/<int:collection_id>")
def collection_detail(collection_id):
    col = q("SELECT c.*,u.nickname FROM collections c JOIN users u ON u.user_id=c.user_id WHERE c.collection_id=%s",
            (collection_id,), "one")
    if not col:
        abort(404)
    items = q("""SELECT ci.*, w.title,w.avg_score,w.work_type FROM collection_items ci
                 JOIN works w ON w.work_id=ci.work_id
                 WHERE ci.collection_id=%s ORDER BY ci.added_at""", (collection_id,))
    if wants_json():
        return ok({"collection": col, "items": items})
    return render_template("collection_detail.html", col=col, items=items)


@app.route("/collection/<int:collection_id>/add", methods=["POST"])
@app.route("/api/collections/<int:collection_id>/items", methods=["POST"])
@login_required
def add_collection_item(collection_id):
    data = request.get_json(silent=True) or request.form
    try:
        work_id = int(data.get("work_id"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "work_id 非法"}), 400
    owned = q("SELECT 1 FROM collections WHERE collection_id=%s AND user_id=%s",
              (collection_id, current_user()["user_id"]), "one")
    if not owned:
        return jsonify({"ok": False, "error": "只能修改自己的片单"}), 403
    rec = (data.get("recommendation") or "").strip()
    q("""INSERT INTO collection_items(collection_id,work_id,recommendation) VALUES(%s,%s,%s)
         ON CONFLICT (collection_id,work_id) DO UPDATE SET recommendation=EXCLUDED.recommendation""",
      (collection_id, work_id, rec), "none")
    if wants_json():
        return ok({"work_id": work_id})
    return redirect(url_for("collection_detail", collection_id=collection_id))


@app.route("/collection/<int:collection_id>/remove/<int:work_id>", methods=["POST"])
@app.route("/api/collections/<int:collection_id>/items/<int:work_id>", methods=["DELETE"])
@login_required
def remove_collection_item(collection_id, work_id):
    q("DELETE FROM collection_items WHERE collection_id=%s AND work_id=%s",
      (collection_id, work_id), "none")
    if wants_json():
        return ok()
    return redirect(url_for("collection_detail", collection_id=collection_id))


@app.route("/collection/<int:collection_id>/delete", methods=["POST"])
@app.route("/api/collections/<int:collection_id>", methods=["DELETE"])
@login_required
def delete_collection(collection_id):
    q("DELETE FROM collections WHERE collection_id=%s AND user_id=%s",
      (collection_id, current_user()["user_id"]), "none")
    if wants_json():
        return ok()
    return redirect(url_for("collections"))


# ---------------- 关注与动态 ----------------
@app.route("/user/<int:user_id>/follow", methods=["POST"])
@app.route("/api/users/<int:user_id>/follow", methods=["POST"])
@login_required
def follow(user_id):
    try:
        q("INSERT INTO follows(follower_id,followed_id) VALUES(%s,%s)",
          (current_user()["user_id"], user_id), "none")
    except pg_errors.CheckViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "不能关注自己"}), 400
        return redirect(request.referrer or url_for("index"))
    except pg_errors.UniqueViolation:
        if wants_json():
            return jsonify({"ok": False, "error": "不能重复关注"}), 409
        return redirect(request.referrer or url_for("index"))
    if wants_json():
        return ok()
    return redirect(request.referrer or url_for("index"))


@app.route("/user/<int:user_id>/unfollow", methods=["POST"])
@app.route("/api/users/<int:user_id>/unfollow", methods=["POST"])
@login_required
def unfollow(user_id):
    q("DELETE FROM follows WHERE follower_id=%s AND followed_id=%s",
      (current_user()["user_id"], user_id), "none")
    if wants_json():
        return ok()
    return redirect(request.referrer or url_for("index"))


@app.route("/feed")
@app.route("/api/feed")
@login_required
def feed():
    rows = q("""SELECT * FROM v_user_feed WHERE viewer_id=%s
                ORDER BY created_at DESC LIMIT 50""", (current_user()["user_id"],))
    if wants_json():
        return ok(rows)
    return render_template("feed.html", rows=rows)


# ---------------- 简单错误页 ----------------
@app.errorhandler(404)
def not_found(_):
    if wants_json():
        return jsonify({"ok": False, "error": "not found"}), 404
    return "404 Not Found", 404


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
