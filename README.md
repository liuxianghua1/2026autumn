# 新豆瓣系统（基于 PostgreSQL）

简化版类豆瓣影音书评分与兴趣社区系统。后端使用 Python + Flask + psycopg2，数据库为 PostgreSQL，前端为最简 Jinja 模板（不考察美观度）。所有业务数据均存储在 PostgreSQL 中。

> **运行验证说明**：本项目已在本地 PostgreSQL 17 环境实际建库、导入数据并运行测试：16 条 pytest 用例全部通过，另完成 SQL 层约束与触发器同步验证，结果见 `docs/test_cases.md`。按交付要求，验证完成后本地 PostgreSQL 服务已恢复为停止并禁用开机自启；如需再次运行，请按下列步骤重新启动服务。

## 目录结构

```
douban_project/
├── README.md                     # 本文件：配置与本地运行说明
├── requirements.txt              # Python 依赖
├── sql/
│   ├── schema.sql                # 建表脚本（含约束、索引、触发器、视图）
│   └── seed.sql                  # 清洗后的示例数据（12 部作品 + 用户/评分/互动）
├── data/
│   ├── crawler_raw/sample.json   # 豆瓣采集样例（清洗前格式）
│   └── cleaned_works.json        # 由清洗脚本生成（可选）
├── crawler/
│   ├── crawl_douban.py           # 豆瓣公开数据采集脚本（限速、合规声明）
│   └── clean_and_import.py       # 清洗 JSON / 一键导入 SQL
├── app/
│   ├── app.py                    # Flask 后端与全部 API
│   ├── config.py                 # 数据库连接串配置
│   ├── templates/                # 极简前端页面
│   └── static/style.css
├── tests/
│   ├── conftest.py               # pytest 夹具
│   └── test_api.py               # 16 个自动化测试用例
└── docs/
    ├── database_design.md        # 数据库设计文档（核心）
    ├── er_diagram.png            # ER 图
    ├── make_er_diagram.py        # ER 图生成脚本
    ├── ai_usage_log.md           # AI 使用日志与总结
    └── test_cases.md             # 测试用例与结果记录
```

## 一、环境要求
- Python 3.9+
- PostgreSQL 12+（本项目在 17 上设计）
- pip

## 二、安装依赖
```bash
python -m pip install -r requirements.txt
```

## 三、创建数据库
```bash
# 方式 1：用 psql 交互创建
createdb -U postgres douban

# 方式 2：在 psql 中执行
psql -U postgres -h localhost -c "CREATE DATABASE douban;"
```

## 四、建表并导入示例数据
```bash
# 方式 1：用 psql
psql -U postgres -h localhost -d douban -f sql/schema.sql
psql -U postgres -h localhost -d douban -f sql/seed.sql

# 方式 2：用 Python 脚本一键导入（需先建好 douban 库）
python crawler/clean_and_import.py --import --dsn "postgresql://postgres:123456@localhost:5432/douban"
```

导入完成后，可用以下语句快速核对：
```sql
SELECT COUNT(*) FROM works;      -- 12
SELECT COUNT(*) FROM ratings;    -- 38
SELECT work_id, title, avg_score, rating_count FROM works ORDER BY work_id LIMIT 5;
```

## 五、启动应用
```bash
# 默认连接串：postgresql://postgres:123456@localhost:5432/douban
python app/app.py
```
浏览器打开 <http://127.0.0.1:5000/>。

如需修改连接串，设置环境变量：
```bash
export DOUBAN_DSN="postgresql://用户名:密码@localhost:5432/douban"
```

示例账号：`alice / 123456`（其他示例用户同理，密码均为 123456）。

## 六、运行测试
```bash
pytest -q tests/
```
测试使用 Flask test_client，不需要启动服务器，但需要数据库已导入 `schema.sql` + `seed.sql`。
执行后请将实际结果填写到 `docs/test_cases.md`，并注意部分用例会修改数据，建议在测试库上运行。

## 七、核心 API 一览

| 方法 | 路径 | 功能 |
|---|---|---|
| GET | `/api/works?q=&tag=` | 作品列表 / 关键词搜索 / 标签筛选 |
| GET | `/api/works/<id>` | 作品详情（标签、平均分、人数、星级分布、短评） |
| GET | `/api/ranking` | 高分榜单 |
| POST | `/api/register` | 注册 |
| POST | `/api/login` | 登录 |
| GET | `/api/logout` | 退出 |
| GET | `/api/me` | 个人记录 |
| POST | `/api/works/<id>/status` | 标记想看/在看/看过 |
| POST | `/api/works/<id>/rating` | 新增或修改评分（UPSERT） |
| POST | `/api/works/<id>/rating/delete` | 删除评分 |
| POST | `/api/ratings/<id>/like` / `unlike` | 点赞 / 取消点赞 |
| GET / POST | `/api/collections` | 片单列表 / 创建片单 |
| GET | `/api/collections/<id>` | 片单详情 |
| POST / DELETE | `/api/collections/<id>/items` | 加入 / 移除作品 |
| DELETE | `/api/collections/<id>` | 删除片单 |
| POST | `/api/users/<id>/follow` / `unfollow` | 关注 / 取消关注 |
| GET | `/api/feed` | 关注动态 |

curl 示例：
```bash
curl -c cookies.txt -X POST http://127.0.0.1:5000/api/login \
     -H "Content-Type: application/json" \
     -d '{"username":"alice","password":"123456"}'
curl -b cookies.txt "http://127.0.0.1:5000/api/works?q=%E6%98%9F%E9%99%85"
```

## 八、数据采集说明
`crawler/crawl_douban.py` 从豆瓣公开页面采集少量电影数据（名称、年份、导演、标签、简介、初始评分、短评），带请求限速与合规声明。若无法访问，可直接使用 `data/crawler_raw/sample.json` 作为样例；`python crawler/clean_and_import.py --clean --raw data/crawler_raw/sample.json --out data/cleaned_works.json` 可将其清洗为 `data/cleaned_works.json`。本项目已清洗入库的示例数据以 `sql/seed.sql` 为准，可离线复现全部功能。

## 九、数据库设计要点（摘要）
- 10 张表，合理拆表，主键/外键清晰表达一对多与多对多。
- UNIQUE 约束保证不重复打分/点赞/关注/片单重名；CHECK 约束保证评分 1~5、状态与类型合法；禁关注自己。
- 高频检索字段建立索引：作品名使用 pg_trgm GIN 支持模糊搜索，标签/外键/动态时间使用 B-tree。
- 平均分、评分人数、点赞数作为冗余字段，由 AFTER 触发器同步；星级分布由 `v_work_stats` 视图实时聚合。
- 详细论证见 `docs/database_design.md`。

## 十、AI 使用说明
见 `docs/ai_usage_log.md`，含工具、提示词、结果、修改与自我设计部分的完整记录。
