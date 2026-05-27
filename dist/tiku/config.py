import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "questions.db"

# 本地审核口令；云端在 secrets / Render 环境变量中设置 admin_password
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "xszc2026")

# 贴吧反馈帖链接（留空则不显示；也可在 secrets / 环境变量 tieba_feedback_url 中配置）
# 示例：https://tieba.baidu.com/p/1234567890
TIEBA_FEEDBACK_URL = "https://tieba.baidu.com/p/10748240001"
