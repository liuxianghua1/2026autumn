"""生成《大作业二：新豆瓣系统开发》项目完成报告 DOCX。

风格沿用此前实验报告：无封面、无图注、无表格底纹边框、文字自然、页脚页码。
内容依据本地实际建库、导数据与测试结果生成。
"""
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT.parent / "大作业二_新豆瓣系统开发_项目完成报告_提交版.docx"
ER = ROOT / "docs" / "er_diagram.png"


def set_font(run, name="微软雅黑", size=10.5, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)


def add_para(doc, text, size=10.5, bold=False, align=None, space_after=4,
             first_indent=True, color=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing = Pt(15)
    pf.space_after = Pt(space_after)
    if first_indent:
        pf.first_line_indent = Pt(21)
    r = p.add_run(text)
    set_font(r, size=size, bold=bold, color=color)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing = Pt(18)
    pf.space_before = Pt(10 if level == 1 else 6)
    pf.space_after = Pt(4)
    r = p.add_run(text)
    set_font(r, size=13 if level == 1 else 11.5, bold=True)
    return p


def add_bullet(doc, text, size=10.5):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.line_spacing = Pt(15)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(text)
    set_font(r, size=size)
    return p


def add_footer_number(doc):
    section = doc.sections[0]
    footer = section.footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("第 ")
    set_font(r, size=9)
    # PAGE 域
    run = p.add_run()
    set_font(run, size=9)
    fldChar1 = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "begin"})
    instr = run._element.makeelement(qn("w:instrText"), {qn("xml:space"): "preserve"})
    instr.text = " PAGE "
    fldChar2 = run._element.makeelement(qn("w:fldChar"), {qn("w:fldCharType"): "end"})
    run._element.append(fldChar1)
    run._element.append(instr)
    run._element.append(fldChar2)
    r2 = p.add_run(" 页")
    set_font(r2, size=9)


def main():
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(1.8)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin = Cm(1.6)
    sec.right_margin = Cm(1.8)
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)

    normal = doc.styles["Normal"]
    normal.font.name = "微软雅黑"
    normal.font.size = Pt(10.5)
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    add_footer_number(doc)

    # 标题与仓库地址（按提交要求，报告开头写明仓库地址）
    t = doc.add_paragraph()
    t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t.paragraph_format.space_after = Pt(6)
    set_font(t.add_run("大作业二：基于 PostgreSQL 的“新豆瓣”系统开发"), size=16, bold=True)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    set_font(p.add_run("项目完成报告"), size=13, bold=True)

    add_para(doc, "仓库地址：https://github.com/liuxianghua1/2026autumn",
             size=10, first_indent=False, color=(0x55, 0x55, 0x55))

    add_para(doc, "说明：本项目已在本地 PostgreSQL 17 环境实际建库、导入示例数据并运行测试，"
                  "16 条 pytest 用例全部通过，另有 SQL 层约束与触发器同步验证结果均正常，详见第五节与 docs/test_cases.md。",
             size=9.5, first_indent=False, color=(0x77, 0x77, 0x77))

    # 一、项目目标
    add_heading(doc, "一、项目目标")
    add_para(doc, "本项目要做一个简化版的类豆瓣影音书评分与兴趣社区系统。系统以少量从豆瓣公开页面采集的数据作为初始数据集，"
                  "支持用户浏览、检索作品，注册登录后打分、写短评、标记观看状态，并提供片单、短评点赞和用户关注等社区互动。"
                  "项目重点在 PostgreSQL 数据库设计：合理拆表、用主键和外键表达关系、用约束保证数据合法、为常用查询建立索引，"
                  "并保证平均分、评分人数这类统计字段在评分变动后同步准确。")
    add_para(doc, "交付内容包括可运行的后端与极简前端代码、爬虫及数据清洗脚本、建表脚本 schema.sql、清洗后的示例数据 seed.sql、"
                  "本地运行说明 README、数据库设计文档、测试用例和本报告。")

    # 二、系统设计与核心 API
    add_heading(doc, "二、系统设计与核心 API")
    add_para(doc, "系统分为四层。数据层是 PostgreSQL，存放全部业务数据；数据准备层由爬虫和清洗脚本组成，把豆瓣公开数据整理成可入库的样例；"
                  "应用层是 Flask 后端，负责业务逻辑与数据库访问；展示层是几张最简 Jinja 页面，能完成基本操作和展示数据。"
                  "后端同时提供 JSON 接口，便于用 curl 和 pytest 做 API 测试。")
    add_para(doc, "核心 API 按功能分为几组：作品浏览类有 GET /api/works（支持名称关键词 q 与标签 tag 筛选）、"
                  "GET /api/works/<id>（详情含标签、平均分、评分人数、星级分布与短评）和 GET /api/ranking（高分榜单）；"
                  "账号类有注册、登录、退出和 GET /api/me；评分类有作品状态标记、评分短评的新增/修改/删除；"
                  "社区类有片单的增删改查、短评点赞与取消、用户关注与取消、GET /api/feed 关注动态。")
    add_para(doc, "几处实现细节值得说明。评分的新增和修改合并为一个接口，用 INSERT … ON CONFLICT (user_id, work_id) DO UPDATE 实现，"
                  "既符合“同一用户对同一作品只保留一条评分”的业务规则，也避免重复提交时违反唯一约束。"
                  "后端用 RealDictCursor 返回字典行，网页模板和 JSON 接口共用同一套查询结果。"
                  "重复关注、关注自己、重复点赞等情况在路由层捕获数据库异常并返回对应的错误码。")

    # 前端运行截图（普通页面截图，不加图注）
    add_para(doc, "以下是系统本地运行时的几张页面截图，展示作品浏览、详情统计、榜单与个人记录。", size=10,
             first_indent=False, color=(0x66, 0x66, 0x66))
    SHOTS = ROOT / "screenshots"
    for shot_name in ("01_home.png", "04_detail.png", "05_ranking.png", "07_me.png"):
        img = SHOTS / shot_name
        if img.exists():
            sp = doc.add_picture(str(img), width=Cm(11))
            sp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 三、PostgreSQL 设计要点
    add_heading(doc, "三、PostgreSQL 设计要点")
    add_para(doc, "数据库共 10 张表。用户表 users 和作品表 works 是主体；作品与标签是多对多，用中间表 work_tags 连接；"
                  "评分短评表 ratings 同时记录用户、作品、星级和短评文本；作品状态单独放在 user_work_status，"
                  "因为“想看”阶段还没有评分，不能混进评分表；片单用 collections 和 collection_items 两张表表达；"
                  "点赞用 review_likes，关注用自关联的 follows。这样拆表后每张表只描述一类业务对象，"
                  "修改作品信息或评分不会互相影响。")
    add_para(doc, "关系通过外键和主键清楚表达。一对多在“多”的一方放外键，例如 ratings.user_id、ratings.work_id；"
                  "多对多用中间表拆成两个一对多，中间表以两列联合主键防止同一关系重复；关注是两个外键都指向 users 的自关联。"
                  "所有外键带 ON DELETE CASCADE，删除用户或作品时相关明细自动清理。")
    add_para(doc, "约束方面，用户名、同一用户对同一作品的评分、同一用户对同一短评的点赞、同一用户的片单名和关注关系都加了唯一约束；"
                  "评分限制在 1~5，作品类型限定为 movie/book，状态限定为 want/doing/done，关注表用 CHECK 禁止关注自己。"
                  "这些规则放在数据库层，即使绕过应用层直接写 SQL 也拦得住。")
    add_para(doc, "索引围绕高频查询建立。作品名称用 pg_trgm 的 GIN 索引，这样 ILIKE '%关键词%' 才能走索引；"
                  "标签、各外键列、片单所属用户、动态时间列用普通 B-tree 索引，分别服务按标签筛选、作品详情聚合、"
                  "个人记录和关注动态排序。主键和唯一列由 PostgreSQL 自动建索引，没有重复创建。")
    add_para(doc, "统计字段的处理上，只把平均分、评分人数、短评点赞数三项高频统计做成 works 和 ratings 里的冗余列，"
                  "星级分布不冗余，由 v_work_stats 视图从明细实时聚合。两个 AFTER 触发器分别监听评分表和点赞表，"
                  "在评分新增、修改、删除以及点赞增减后重算对应统计并回写。触发器在事务内执行，统计和明细要么一起成功要么一起回滚，"
                  "删空评分时用 COALESCE 把平均分归零，避免出现 NULL。")
    if ER.exists():
        doc.add_picture(str(ER), width=Cm(15.5))
        doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 四、AI 使用过程
    add_heading(doc, "四、AI 使用过程")
    add_para(doc, "开发过程中使用了 Claude 辅助生成代码初稿，主要用在五个环节：数据库表结构、统计同步方案、"
                  "Flask 后端与页面、爬虫与清洗脚本、测试用例。每次都给出明确的需求描述作为提示词，"
                  "例如“设计 PostgreSQL 表结构存放电影、标签、用户打分和短评，同一用户不能对同一电影重复打分，评分必须在 1~5 之间”，"
                  "再对返回的结果逐处核对。完整的工具、提示词、结果和修改记录见仓库 docs/ai_usage_log.md。")
    add_para(doc, "Claude 帮上的地方主要是样板代码。建表语句、路由骨架、模板和测试文档的结构都能快速生成，"
                  "触发器加聚合回写、COUNT(*) FILTER 做星级分布、ON CONFLICT 幂等写入这些写法也可直接采用。")
    add_para(doc, "Claude 出错的地方集中在几处。表结构初稿把评分和短评拆成两张表，与实际操作粒度不符；"
                  "统计触发器初稿用 BEFORE 且只监听 INSERT，数据会滞后；后端查询默认返回元组，模板和 JSON 取不到字段；"
                  "新增评分用纯 INSERT，重复提交会直接违反唯一约束；测试用例里作品 1 的星级分布和作品 5 删评分后的平均分也算错了。"
                  "这些问题都是在核对 schema 和 seed 数据时发现的。")
    add_para(doc, "自己改动的部分包括：合并评分与短评表，补全状态标记、点赞和自关联关注及相应约束；"
                  "把触发器改成 AFTER 并覆盖增删改三种事件，加 COALESCE 处理空集；统一用 RealDictCursor，"
                  "增加网页与 JSON 请求的分流，把新增评分改成 UPSERT，补齐异常捕获；按真实数据更正测试预期值。"
                  "实体划分、10 张表之间的关系、哪些规则用唯一约束或 CHECK、哪些字段值得冗余、索引建在哪些列上，"
                  "这些是本人逐项确定并写进数据库设计文档的。")

    # 五、测试结果
    add_heading(doc, "五、测试结果")
    add_para(doc, "测试用例写在 docs/test_cases.md，共 29 条，覆盖示例数据导入与查询、注册登录退出、作品搜索与标签筛选、"
                  "评分短评的发表修改删除、数据库约束拦截、评分统计同步和社区互动七类。每条都列出测试步骤、输入、预期输出，"
                  "并留出实际结果栏。另有 tests/test_api.py 把其中 16 条写成 pytest 自动化用例，用 Flask test_client 发起请求，"
                  "不需要单独启动服务器。")
    add_para(doc, "测试已在本地实际执行。运行 python -m pytest -q tests/ ，16 条用例全部通过（4.36 秒）。"
                  "SQL 层另做了六项约束验证，重复打分、非法分值、重复点赞、关注自己、重复关注、片单重名均被数据库约束正确拦截。"
                  "触发器同步也逐项实测：对作品 6 新增一条 2 星评分后，平均分由 4.33 变为 3.75、人数由 3 变 4；"
                  "改为 4 星后平均分变为 4.25；删除后回到 4.33、人数 3。"
                  "作品 1 的统计实测为平均分 4.60、5 人，5 星 3 人、4 星 2 人，与明细一致。"
                  "测试结束后数据库已恢复到 seed.sql 的初始状态，29 条用例的实际结果逐条记录在 docs/test_cases.md。")

    # 六、遇到的问题及解决
    add_heading(doc, "六、遇到的问题及解决")
    add_para(doc, "第一个问题是统计字段的一致性。如果平均分和人数每次查询都现算，详情页和榜单会反复做聚合；"
                  "如果存成冗余列，又怕评分改了统计没跟上。最后用 AFTER 触发器解决，把回写和评分操作放在同一个事务里，"
                  "并覆盖新增、修改、删除三条路径。")
    add_para(doc, "第二个问题是评分与短评要不要分表。分表看起来更规范，但业务上两者总是一起产生、一起修改、一起删除，"
                  "拆开反而增加连接和同步负担，因此合并为 ratings 一张表，短评内容允许为空。")
    add_para(doc, "第三个问题是作品名称搜索。普通 B-tree 索引对 ILIKE '%关键词%' 无效，改用 pg_trgm 扩展的 GIN 索引后才真正用得上索引。"
                  "如果目标环境不允许创建扩展，删掉这两行仍能运行，只是搜索退化为顺序扫描。")
    add_para(doc, "第四个问题是数据采集。豆瓣页面结构可能变化，直接跑爬虫不一定成功，因此在仓库里保留了一份采集样例 JSON，"
                  "并写明清洗脚本可以直接处理它；最终入库的示例数据以 seed.sql 为准，可以完全离线复现所有功能。")
    add_para(doc, "第五个问题是导入脚本的兼容性。seed.sql 首行原本写了 psql 专用的 \\set ON_ERROR_STOP on ，"
                  "用 psycopg2 执行时报语法错误，去掉该行后 psql 和 Python 两种方式都能正常导入。"
                  "此外配置里的数据库密码最初写成示例值，与实际本机密码不一致，已更正为可用的连接串，"
                  "保证按 README 操作能一次跑通。")

    doc.save(OUT)
    print("saved:", OUT)


if __name__ == "__main__":
    main()
