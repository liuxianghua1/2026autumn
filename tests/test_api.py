"""
接口测试：对应 test_cases.md 的 TC-01 ~ TC-16。
运行前须保证 douban 库已执行 schema.sql + seed.sql。
"""
import urllib.parse
import uuid


def test_tc01_seed_imported(client):
    """TC-01 示例数据导入与查询"""
    r = client.get("/api/works")
    assert r.status_code == 200
    data = r.get_json()["data"]
    assert len(data["works"]) == 12
    assert len(data["tags"]) == 12


def test_tc02_register_login_logout(client):
    """TC-02 注册 / 登录 / 退出"""
    username = "testuser_" + uuid.uuid4().hex[:8]
    r = client.post("/api/register", json={
        "username": username, "nickname": "测试用户", "password": "123456"})
    assert r.status_code == 200
    assert client.get("/api/me").status_code == 200
    assert client.get("/api/logout").status_code == 200
    assert client.get("/api/me").status_code == 401


def test_tc03_duplicate_username(client):
    """TC-03 用户名唯一约束"""
    r = client.post("/api/register", json={
        "username": "alice", "nickname": "重名", "password": "123456"})
    assert r.status_code == 409


def test_tc04_wrong_password(client):
    r = client.post("/api/login", json={"username": "alice", "password": "wrong"})
    assert r.status_code == 401


def test_tc05_search_by_name(client):
    """TC-05 按名称关键词搜索"""
    r = client.get("/api/works?q=" + urllib.parse.quote("星际"))
    titles = [w["title"] for w in r.get_json()["data"]["works"]]
    assert titles == ["星际穿越"]


def test_tc06_filter_by_tag(client):
    """TC-06 按标签筛选"""
    r = client.get("/api/works?tag=" + urllib.parse.quote("科幻"))
    titles = [w["title"] for w in r.get_json()["data"]["works"]]
    assert "星际穿越" in titles and "三体" in titles
    assert "霸王别姬" not in titles


def test_tc07_work_detail_stats(client):
    """TC-07 详情页：平均分、评分人数、星级分布、短评"""
    r = client.get("/api/works/1")
    d = r.get_json()["data"]
    assert d["stats"]["rating_count"] == 5
    assert float(d["stats"]["avg_score"]) == 4.6
    assert d["stats"]["star5_count"] == 3
    assert len(d["reviews"]) == 5


def test_tc08_rating_upsert_and_stats(client, alice):
    """TC-08 新增/修改评分 + 统计同步"""
    # 修改已存在的评分：alice 对作品 6 原本未评分
    r = alice.post("/api/works/6/rating", json={"score": 2, "comment": "自动化测试短评"})
    assert r.status_code == 200
    d = alice.get("/api/works/6").get_json()["data"]
    assert d["stats"]["rating_count"] == 4
    # 再次提交应覆盖，不新增
    alice.post("/api/works/6/rating", json={"score": 4, "comment": "修改后的短评"})
    d2 = alice.get("/api/works/6").get_json()["data"]
    assert d2["stats"]["rating_count"] == 4
    assert any(x["comment"] == "修改后的短评" for x in d2["reviews"])


def test_tc09_rating_delete_and_stats(client, alice):
    """TC-09 删除评分后统计回落"""
    alice.post("/api/works/6/rating", json={"score": 3, "comment": "待删除"})
    alice.post("/api/works/6/rating/delete")
    d = alice.get("/api/works/6").get_json()["data"]
    assert d["stats"]["rating_count"] == 3


def test_tc10_invalid_score(client, alice):
    """TC-10 非法评分分值被拦截"""
    for bad in (0, 6, "abc"):
        r = alice.post("/api/works/2/rating", json={"score": bad, "comment": ""})
        assert r.status_code == 400


def test_tc11_like_and_unlike(client, alice):
    """TC-11 点赞 / 取消点赞 + 计数同步"""
    r = alice.post("/api/ratings/10/like")
    assert r.status_code == 200
    n1 = alice.get("/api/works/5").get_json()["data"]["reviews"]
    row = next(x for x in n1 if x["rating_id"] == 10)
    assert row["like_count"] == 2  # 原有 1 次（dave）
    # 重复点赞被拦截
    assert alice.post("/api/ratings/10/like").status_code == 409
    alice.post("/api/ratings/10/unlike")
    row2 = next(x for x in alice.get("/api/works/5").get_json()["data"]["reviews"]
                if x["rating_id"] == 10)
    assert row2["like_count"] == 1


def test_tc12_follow_self_and_duplicate(client, alice):
    """TC-12 不能关注自己 / 不能重复关注"""
    assert alice.post("/api/users/1/follow").status_code == 400
    assert alice.post("/api/users/2/follow").status_code == 409  # alice 已关注 bob


def test_tc13_feed(client, alice):
    """TC-13 关注动态"""
    r = alice.get("/api/feed")
    assert r.status_code == 200
    rows = r.get_json()["data"]
    assert len(rows) > 0
    assert all(row["viewer_id"] == 1 for row in rows)


def test_tc14_collections(client, alice):
    """TC-14 片单创建 / 加作品 / 移除 / 删除"""
    r = alice.post("/api/collections", json={"name": "自动化测试片单", "description": "临时"})
    cid = r.get_json()["data"]["collection_id"]
    alice.post(f"/api/collections/{cid}/items", json={"work_id": 5, "recommendation": "好看"})
    d = alice.get(f"/api/collections/{cid}").get_json()["data"]
    assert len(d["items"]) == 1
    alice.delete(f"/api/collections/{cid}/items/5")
    assert len(alice.get(f"/api/collections/{cid}").get_json()["data"]["items"]) == 0
    alice.delete(f"/api/collections/{cid}")
    assert alice.get(f"/api/collections/{cid}").status_code == 404


def test_tc15_duplicate_collection_name(client, alice):
    assert alice.post("/api/collections", json={"name": "我的奥斯卡片单"}).status_code == 409


def test_tc16_status_mark(client, alice):
    """TC-16 状态标记"""
    r = alice.post("/api/works/7/status", json={"status": "doing"})
    assert r.status_code == 200
    d = alice.get("/api/works/7").get_json()["data"]
    assert d["my_status"] == "doing"
