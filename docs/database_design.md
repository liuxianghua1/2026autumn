# 新豆瓣系统 数据库设计文档

## 1. 业务实体与需求分析

### 1.1 系统概述
新豆瓣是一个类豆瓣的影音书评分与兴趣社区系统。用户可浏览、检索作品，注册登录后打分、写短评、标记观看状态，并通过片单、点赞、关注等形成社区互动。所有业务数据存储在 PostgreSQL 中。

### 1.2 实体识别
根据初始用户需求，抽取以下 **10 个实体 / 关联关系**：

| 实体 | 说明 | 核心属性 |
|---|---|---|
| users（用户） | 注册用户 | 用户名（唯一）、密码摘要、昵称、注册时间 |
| works（作品） | 电影/图书统一建模 | 名称、类型、年代、导演/作者、简介、平均分、评分人数 |
| tags（标签） | 作品分类标签 | 标签名（唯一） |
| work_tags（作品-标签） | 多对多关联 | 作品 ID、标签 ID |
| ratings（评分短评） | 用户对作品的评分与短评 | 评分 1~5、短评文本、点赞数 |
| user_work_status（状态标记） | 想看/在看/看过 | 用户 ID、作品 ID、状态 |
| collections（片单） | 用户创建的豆列 | 名称、简介、创建时间 |
| collection_items（片单明细） | 片单中的作品 | 作品 ID、推荐语 |
| review_likes（短评点赞） | 用户对短评的“有用” | 用户 ID、短评 ID |
| follows（用户关注） | 关注关系 | 关注者、被关注者 |

### 1.3 关键业务规则（转化为数据库约束）
- 用户名唯一；同一用户对同一作品只能打分一次；同一用户对同一短评只能点赞一次；不能重复关注；不能关注自己。→ 用 UNIQUE 约束。
- 评分必须是 1~5 的整数；作品类型只能是 movie/book；状态只能是 want/doing/done。→ 用 CHECK 约束。
- 作品名称、用户、评分等核心字段不允许为空。→ 用 NOT NULL 约束。
- 平均分、评分人数、点赞数随明细变化准确更新。→ 用 AFTER 触发器同步（第 5 节详述）。

---

## 2. 完整的表关系图（ER 图）

![新豆瓣系统 ER 图](er_diagram.png)

> 图中 `*` 表示主键，`#` 表示外键，连线上的 `N:1` 表示“多对一”关系。两个多对多关系（作品-标签、片单-作品）通过中间表拆成两个一对多。

文字版关系清单：

| 关系 | 类型 | 通过什么实现 |
|---|---|---|
| users — ratings | 一对多 | `ratings.user_id` 外键 |
| works — ratings | 一对多 | `ratings.work_id` 外键 |
| users — user_work_status — works | 两个一对多 | 状态表两个外键 + 联合主键 |
| works — work_tags — tags | 多对多 | 中间表 `work_tags(work_id, tag_id)` 联合主键 |
| users — collections | 一对多 | `collections.user_id` 外键 |
| collections — collection_items — works | 两个一对多 | 明细表两个外键 + 联合主键 |
| users — review_likes — ratings | 多对一（点赞） | `review_likes(user_id, rating_id)` 联合主键 |
| users — follows — users | 自关联多对多 | `follows(follower_id, followed_id)` 联合主键 |

---

## 3. 详细表结构说明

### 3.1 users（用户表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| user_id | SERIAL | PK | 是 | 自增 | 用户唯一标识 |
| username | VARCHAR(50) | — | 是 | UNIQUE | 登录用户名 |
| password_hash | VARCHAR(100) | — | 是 | — | PBKDF2-HMAC-SHA256（100000 次）的 `salt:digest`，不存明文 |
| nickname | VARCHAR(50) | — | 是 | — | 昵称 |
| created_at | TIMESTAMP | — | 是 | DEFAULT now() | 注册时间 |

### 3.2 works（作品表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| work_id | SERIAL | PK | 是 | 自增 | 作品唯一标识 |
| title | VARCHAR(200) | — | 是 | — | 作品名称 |
| work_type | VARCHAR(10) | — | 是 | CHECK in ('movie','book') | 电影/图书 |
| release_year | INTEGER | — | 否 | CHECK 1800~2100 | 年代/发行时间 |
| creator | VARCHAR(100) | — | 是 | DEFAULT '' | 导演（电影）/作者（图书） |
| intro | TEXT | — | 是 | DEFAULT '' | 简介 |
| avg_score | NUMERIC(3,2) | — | 是 | CHECK 0~5，触发器维护 | 冗余：平均分 |
| rating_count | INTEGER | — | 是 | CHECK >=0，触发器维护 | 冗余：评分人数 |
| created_at | TIMESTAMP | — | 是 | DEFAULT now() | 入库时间 |

### 3.3 tags（标签表）/ work_tags（作品标签关联表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| tags.tag_id | SERIAL | PK | 是 | 自增 | 标签 ID |
| tags.tag_name | VARCHAR(50) | — | 是 | UNIQUE | 标签名 |
| work_tags.work_id | INTEGER | PK, FK→works | 是 | ON DELETE CASCADE | 作品 ID |
| work_tags.tag_id | INTEGER | PK, FK→tags | 是 | ON DELETE CASCADE | 标签 ID |

### 3.4 ratings（评分与短评表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| rating_id | SERIAL | PK | 是 | 自增 | 评分记录 ID |
| user_id | INTEGER | FK→users | 是 | ON DELETE CASCADE | 评分用户 |
| work_id | INTEGER | FK→works | 是 | ON DELETE CASCADE | 被评作品 |
| score | INTEGER | — | 是 | CHECK 1~5 | 星级评分 |
| comment | TEXT | — | 是 | DEFAULT '' | 短评内容 |
| like_count | INTEGER | — | 是 | CHECK >=0，触发器维护 | 冗余：被点赞数 |
| created_at / updated_at | TIMESTAMP | — | 是 | DEFAULT now() | 发表/修改时间 |
| — | — | — | — | **UNIQUE(user_id, work_id)** | 同一用户同一作品仅一条 |

### 3.5 user_work_status（状态标记表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| user_id | INTEGER | PK, FK→users | 是 | CASCADE | 用户 |
| work_id | INTEGER | PK, FK→works | 是 | CASCADE | 作品 |
| status | VARCHAR(10) | — | 是 | CHECK in ('want','doing','done') | 想看/在看/看过 |
| updated_at | TIMESTAMP | — | 是 | DEFAULT now() | 更新时间 |

### 3.6 collections（片单表）/ collection_items（片单明细表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| collections.collection_id | SERIAL | PK | 是 | 自增 | 片单 ID |
| collections.user_id | INTEGER | FK→users | 是 | CASCADE | 创建者 |
| collections.name | VARCHAR(100) | — | 是 | UNIQUE(user_id, name) | 片单名称，同一用户不重名 |
| collections.description | TEXT | — | 是 | DEFAULT '' | 简介 |
| collection_items.collection_id | INTEGER | PK, FK→collections | 是 | CASCADE | 所属片单 |
| collection_items.work_id | INTEGER | PK, FK→works | 是 | CASCADE | 作品 |
| collection_items.recommendation | TEXT | — | 是 | DEFAULT '' | 推荐语 |

### 3.7 review_likes（短评点赞表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| user_id | INTEGER | PK, FK→users | 是 | CASCADE | 点赞用户 |
| rating_id | INTEGER | PK, FK→ratings | 是 | CASCADE | 被点赞短评 |
| created_at | TIMESTAMP | — | 是 | DEFAULT now() | 点赞时间 |

### 3.8 follows（关注表）
| 字段 | 类型 | 主/外键 | 必填 | 约束 | 含义 |
|---|---|---|---|---|---|
| follower_id | INTEGER | PK, FK→users | 是 | CASCADE | 关注者 |
| followed_id | INTEGER | PK, FK→users | 是 | CASCADE | 被关注者 |
| created_at | TIMESTAMP | — | 是 | DEFAULT now() | 关注时间 |
| — | — | — | — | CHECK follower_id <> followed_id | 不能关注自己 |

---

## 4. 设计思路与索引说明

### 4.1 为什么要这样拆表
1. **避免“一张大表”**：按实体边界拆成用户、作品、标签、评分、状态、片单、点赞、关注等表，每表只描述一类业务对象，字段语义单一。
2. **消除数据冗余与更新异常**：作品信息只存一份，不随每条评分重复；用户的评分、短评、状态各自独立，修改其中一项不影响其他项。
3. **支持多对多**：作品与标签、用户与关注都是多对多，若塞进单表会导致字段重复或难以查询，因此引入中间表 `work_tags`、`follows`。
4. **便于统计与扩展**：评分独立成表后可方便做 AVG/COUNT 与星级分布聚合；后续增加作品类型、互动类型无需改动主表结构。

### 4.2 表间关系如何设计
- **一对多**：在“多”的一方放外键。例如一个用户多条评分，评分表存 `user_id`；一部作品多条评分，评分表存 `work_id`。
- **多对多**：用中间表拆成两个一对多，例如 `work_tags(work_id, tag_id)`，并以两列联合主键保证一条作品-标签关系不重复。
- **自关联多对多**：`follows(follower_id, followed_id)` 两个外键都指向 `users`，联合主键保证不重复关注，CHECK 约束禁止自关注。
- **删除行为**：所有外键使用 `ON DELETE CASCADE`，删除用户/作品时相关明细自动清理，避免孤儿数据。

### 4.3 约束与索引分别解决什么问题

**约束：**
| 约束 | 所在表 | 解决的问题 |
|---|---|---|
| PRIMARY KEY | 全部表 | 唯一标识每行，建立聚簇索引 |
| FOREIGN KEY + CASCADE | 关联表 | 保证引用完整性，删除主表记录时自动清理从表 |
| UNIQUE(username) | users | 用户名不重复 |
| UNIQUE(user_id, work_id) | ratings | 同一用户对同一作品只能打分一次，防止刷分 |
| UNIQUE(user_id, name) | collections | 同一用户片单不重名 |
| UNIQUE(rating_id, user_id) 联合主键 | review_likes | 同一用户对同一短评只能点赞一次 |
| UNIQUE(follower_id, followed_id) 联合主键 | follows | 不能重复关注 |
| CHECK score 1~5 | ratings | 评分值合法 |
| CHECK status枚举 | user_work_status | 状态值合法 |
| CHECK work_type枚举 | works | 作品类型合法 |
| CHECK follower<>followed | follows | 不能关注自己 |
| NOT NULL + DEFAULT | 各表 | 核心字段不缺值，避免空值参与统计出错 |

**索引：**
| 索引 | 解决的查询 |
|---|---|
| works.title 的 GIN(gin_trgm_ops) | 作品名称模糊搜索 `ILIKE '%关键词%'`（普通 B-tree 对前后通配无效） |
| works(work_type, avg_score DESC) | 按类型筛高分榜单 |
| work_tags(tag_id) | 按标签反查作品（联合主键已覆盖 work_id 方向，补反向索引） |
| ratings(work_id) / ratings(user_id) | 作品详情聚合、个人评分记录 |
| user_work_status(work_id) | 按作品查标记情况 |
| collections(user_id) | 个人片单列表 |
| collection_items(work_id) | 作品被哪些片单收录 |
| review_likes(rating_id) | 统计短评点赞数 |
| follows(followed_id) | 查粉丝列表 |
| follows(follower_id, created_at DESC) | 关注动态按时间倒序 |

> 主键与 UNIQUE 列由 PostgreSQL 自动创建 B-tree 索引，无需重复建立。

### 4.4 平均分与评分人数如何统计 / 同步更新
采用**冗余字段 + 触发器同步**方案，而非每次查询实时聚合：

- `works.avg_score`、`works.rating_count`、`ratings.like_count` 三列作为冗余字段存放统计结果，读时直接取用，避免详情页与榜单每次做全表聚合。
- 在 `ratings` 表上建立 `AFTER INSERT OR UPDATE OF score, work_id OR DELETE` 行级触发器 `trg_sync_work_stats`，调用 `sync_work_rating_stats()`：对受影响的 `work_id` 重新执行 `ROUND(AVG(score),2)` 与 `COUNT(*)`，回写作品表。
- 在 `review_likes` 表上建立 `AFTER INSERT OR DELETE` 触发器 `trg_sync_like_count`，重算对应短评的点赞数。
- 由于触发器在事务内执行，评分的增删改与统计回写要么同时成功、要么同时回滚，保证一致性。
- 另建 `v_work_stats` 视图，用 `COUNT(*) FILTER (WHERE score = n)` 实时给出 1~5 星各级人数；星级分布查询频率较低，直接由明细聚合，不额外冗余。
- 应用层“修改评分”使用 `INSERT ... ON CONFLICT (user_id, work_id) DO UPDATE`，走 UPDATE 分支同样触发统计同步，因此新增、修改、删除三条路径都能更新统计。

---

## 5. 与 PDF 第四部分“须说明”逐条对照

| PDF 要求 | 本文档位置 |
|---|---|
| 为什么要这样拆表 | 4.1 |
| 表与表之间关系（一对多、多对多）如何设计 | 4.2 |
| 用了哪些约束和索引，分别解决什么问题 | 4.3 |
| 作品平均分与评分人数如何统计或同步更新 | 4.4 |

完整建表 SQL 见 `sql/schema.sql`，示例数据见 `sql/seed.sql`。
