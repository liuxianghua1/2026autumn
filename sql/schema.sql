-- =============================================================
-- 新豆瓣系统  PostgreSQL 建表脚本
-- 目标库：douban  编码：UTF8
-- 执行方式：psql -U postgres -h localhost -d douban -f sql/schema.sql
-- 说明：本脚本可重复执行（DROP ... IF EXISTS 先清理）。
-- =============================================================

-- 关键词模糊搜索用的三元组索引扩展（可选，但推荐；无权限时可删除下面两行）
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 按依赖顺序清理：多对多 / 关联表在前，主表在后
DROP TABLE IF EXISTS review_likes       CASCADE;
DROP TABLE IF EXISTS follows            CASCADE;
DROP TABLE IF EXISTS collection_items   CASCADE;
DROP TABLE IF EXISTS collections        CASCADE;
DROP TABLE IF EXISTS user_work_status   CASCADE;
DROP TABLE IF EXISTS ratings            CASCADE;
DROP TABLE IF EXISTS work_tags          CASCADE;
DROP TABLE IF EXISTS tags               CASCADE;
DROP TABLE IF EXISTS works              CASCADE;
DROP TABLE IF EXISTS users              CASCADE;
DROP VIEW  IF EXISTS v_work_stats       CASCADE;
DROP VIEW  IF EXISTS v_user_feed        CASCADE;

-- -------------------------------------------------------------
-- 1. 用户表 users
-- -------------------------------------------------------------
CREATE TABLE users (
    user_id      SERIAL       PRIMARY KEY,
    username     VARCHAR(50)  NOT NULL UNIQUE,          -- 登录名，唯一
    password_hash VARCHAR(100) NOT NULL,                -- PBKDF2-HMAC-SHA256 盐值+摘要，不存明文
    nickname     VARCHAR(50)  NOT NULL,                 -- 昵称
    created_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- -------------------------------------------------------------
-- 2. 作品表 works（电影 / 图书共用一张表，用 work_type 区分）
--    冗余字段 avg_score / rating_count / like_count 由触发器维护
-- -------------------------------------------------------------
CREATE TABLE works (
    work_id      SERIAL        PRIMARY KEY,
    title        VARCHAR(200)  NOT NULL,
    work_type    VARCHAR(10)   NOT NULL DEFAULT 'movie',
    release_year INTEGER,
    creator      VARCHAR(100)  NOT NULL DEFAULT '',     -- 导演（电影）/ 作者（图书）
    intro        TEXT          NOT NULL DEFAULT '',
    avg_score    NUMERIC(3,2)  NOT NULL DEFAULT 0.00,   -- 冗余：平均分，触发器同步
    rating_count INTEGER       NOT NULL DEFAULT 0,      -- 冗余：评分人数，触发器同步
    created_at   TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_works_type CHECK (work_type IN ('movie','book')),
    CONSTRAINT ck_works_year CHECK (release_year IS NULL OR release_year BETWEEN 1800 AND 2100),
    CONSTRAINT ck_works_score CHECK (avg_score >= 0 AND avg_score <= 5),
    CONSTRAINT ck_works_count CHECK (rating_count >= 0)
);

-- -------------------------------------------------------------
-- 3. 标签表 tags + 作品标签关联表 work_tags（多对多）
-- -------------------------------------------------------------
CREATE TABLE tags (
    tag_id   SERIAL      PRIMARY KEY,
    tag_name VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE work_tags (
    work_id INTEGER NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    tag_id  INTEGER NOT NULL REFERENCES tags(tag_id)  ON DELETE CASCADE,
    PRIMARY KEY (work_id, tag_id)
);

-- -------------------------------------------------------------
-- 4. 评分与短评 ratings
--    一个用户对一部作品只能有一条评分/短评 => UNIQUE(user_id, work_id)
--    like_count 冗余字段由触发器同步
-- -------------------------------------------------------------
CREATE TABLE ratings (
    rating_id  SERIAL       PRIMARY KEY,
    user_id    INTEGER      NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    work_id    INTEGER      NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    score      INTEGER      NOT NULL,
    comment    TEXT         NOT NULL DEFAULT '',
    like_count INTEGER      NOT NULL DEFAULT 0,          -- 冗余：被点赞数，触发器同步
    created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_rating_user_work UNIQUE (user_id, work_id),
    CONSTRAINT ck_rating_score CHECK (score BETWEEN 1 AND 5),
    CONSTRAINT ck_rating_like CHECK (like_count >= 0)
);

-- -------------------------------------------------------------
-- 5. 作品状态标记 user_work_status（想看/在看/看过）
-- -------------------------------------------------------------
CREATE TABLE user_work_status (
    user_id    INTEGER     NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    work_id    INTEGER     NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    status     VARCHAR(10) NOT NULL,
    updated_at TIMESTAMP   NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, work_id),
    CONSTRAINT ck_status_value CHECK (status IN ('want','doing','done'))
);

-- -------------------------------------------------------------
-- 6. 片单 / 豆列 collections + 明细 collection_items
-- -------------------------------------------------------------
CREATE TABLE collections (
    collection_id SERIAL       PRIMARY KEY,
    user_id       INTEGER      NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    name          VARCHAR(100) NOT NULL,
    description   TEXT         NOT NULL DEFAULT '',
    created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_collection_user_name UNIQUE (user_id, name)
);

CREATE TABLE collection_items (
    collection_id INTEGER  NOT NULL REFERENCES collections(collection_id) ON DELETE CASCADE,
    work_id       INTEGER  NOT NULL REFERENCES works(work_id) ON DELETE CASCADE,
    recommendation TEXT    NOT NULL DEFAULT '',
    added_at      TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (collection_id, work_id)
);

-- -------------------------------------------------------------
-- 7. 短评点赞 review_likes（同一用户对同一短评只能点赞一次）
-- -------------------------------------------------------------
CREATE TABLE review_likes (
    user_id    INTEGER  NOT NULL REFERENCES users(user_id)   ON DELETE CASCADE,
    rating_id  INTEGER  NOT NULL REFERENCES ratings(rating_id) ON DELETE CASCADE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, rating_id)
);

-- -------------------------------------------------------------
-- 8. 用户关注 follows（不能重复关注、不能关注自己）
-- -------------------------------------------------------------
CREATE TABLE follows (
    follower_id INTEGER  NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    followed_id INTEGER  NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    created_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (follower_id, followed_id),
    CONSTRAINT ck_no_self_follow CHECK (follower_id <> followed_id)
);

-- =============================================================
-- 索引：围绕高频查询字段
-- =============================================================
-- 主键/唯一约束已自带 btree 索引，下面补充外键列与检索列的索引
CREATE INDEX idx_works_title_trgm ON works USING GIN (title gin_trgm_ops);  -- 名称关键词 LIKE '%x%'
CREATE INDEX idx_works_type_score ON works(work_type, avg_score DESC);     -- 分类榜单
CREATE INDEX idx_work_tags_tag    ON work_tags(tag_id);                    -- 按标签反查作品
CREATE INDEX idx_ratings_work     ON ratings(work_id);                     -- 作品详情页聚合
CREATE INDEX idx_ratings_user     ON ratings(user_id);                     -- 个人记录
CREATE INDEX idx_status_work      ON user_work_status(work_id);
CREATE INDEX idx_collections_user ON collections(user_id);
CREATE INDEX idx_items_work       ON collection_items(work_id);
CREATE INDEX idx_likes_rating     ON review_likes(rating_id);
CREATE INDEX idx_follows_followed ON follows(followed_id);                 -- 粉丝列表
CREATE INDEX idx_follows_created  ON follows(follower_id, created_at DESC); -- 动态按时间

-- =============================================================
-- 触发器：冗余统计字段同步（保证平均分/人数/点赞数始终准确）
-- =============================================================
CREATE OR REPLACE FUNCTION sync_work_rating_stats() RETURNS TRIGGER AS $$
DECLARE
    target_work INTEGER;
BEGIN
    target_work := COALESCE(NEW.work_id, OLD.work_id);
    UPDATE works w
       SET avg_score    = COALESCE((
               SELECT ROUND(AVG(score)::NUMERIC, 2) FROM ratings WHERE work_id = target_work
           ), 0.00),
           rating_count = (SELECT COUNT(*) FROM ratings WHERE work_id = target_work)
     WHERE w.work_id = target_work;
    RETURN NULL;  -- AFTER 触发器返回值忽略
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_work_stats ON ratings;
CREATE TRIGGER trg_sync_work_stats
AFTER INSERT OR UPDATE OF score, work_id OR DELETE ON ratings
FOR EACH ROW EXECUTE FUNCTION sync_work_rating_stats();

CREATE OR REPLACE FUNCTION sync_rating_like_count() RETURNS TRIGGER AS $$
DECLARE
    target_rating INTEGER;
BEGIN
    target_rating := COALESCE(NEW.rating_id, OLD.rating_id);
    UPDATE ratings r
       SET like_count = (SELECT COUNT(*) FROM review_likes WHERE rating_id = target_rating)
     WHERE r.rating_id = target_rating;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_sync_like_count ON review_likes;
CREATE TRIGGER trg_sync_like_count
AFTER INSERT OR DELETE ON review_likes
FOR EACH ROW EXECUTE FUNCTION sync_rating_like_count();

-- =============================================================
-- 视图：作品统计（平均分/人数/星级分布，星级由明细实时聚合）
-- =============================================================
CREATE VIEW v_work_stats AS
SELECT w.work_id,
       w.title,
       w.avg_score,
       w.rating_count,
       COUNT(r.rating_id) FILTER (WHERE r.score = 1) AS star1_count,
       COUNT(r.rating_id) FILTER (WHERE r.score = 2) AS star2_count,
       COUNT(r.rating_id) FILTER (WHERE r.score = 3) AS star3_count,
       COUNT(r.rating_id) FILTER (WHERE r.score = 4) AS star4_count,
       COUNT(r.rating_id) FILTER (WHERE r.score = 5) AS star5_count
FROM works w
LEFT JOIN ratings r ON r.work_id = w.work_id
GROUP BY w.work_id, w.title, w.avg_score, w.rating_count;

-- 视图：关注动态（我关注的人最近发表的评分/短评）
CREATE VIEW v_user_feed AS
SELECT f.follower_id AS viewer_id,
       r.rating_id, r.user_id, u.nickname, r.work_id, w.title,
       r.score, r.comment, r.created_at
FROM follows f
JOIN ratings r   ON r.user_id = f.followed_id
JOIN users   u   ON u.user_id = r.user_id
JOIN works   w   ON w.work_id = r.work_id;
