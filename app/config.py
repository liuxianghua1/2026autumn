"""应用配置。DSN 可用环境变量覆盖。"""

import os

DSN = os.environ.get(
    "DOUBAN_DSN",
    "postgresql://postgres:123456@localhost:5432/douban",
)
SECRET_KEY = os.environ.get("DOUBAN_SECRET", "dev-only-change-me")
