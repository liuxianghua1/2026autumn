"""
pytest 公共夹具：使用 Flask test_client，无需启动真实服务器。
注意：测试需要本地 PostgreSQL 已建库并导入 seed.sql（见 README）。
作者已静态编写但未在当前环境执行（数据库服务按要求保持关闭）。
"""
import pytest

from app.app import app as flask_app


@pytest.fixture
def client():
    flask_app.config["TESTING"] = True
    return flask_app.test_client()


@pytest.fixture
def alice(client):
    r = client.post("/api/login", json={"username": "alice", "password": "123456"})
    assert r.status_code == 200
    return client
