import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "questions.db"

# 本地审核口令；云端在 secrets / Render 环境变量中设置 admin_password
DEFAULT_ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "xszc2026")
