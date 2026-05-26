"""初始化/重置种子题库。用法: python init_db.py [--force]"""

import argparse

from db import init_db, stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="重新导入 seed 数据")
    args = parser.parse_args()
    init_db(force_seed=args.force)
    s = stats()
    print(f"完成。已收录 {s['approved']} 题，待审核 {s['pending']} 条。")


if __name__ == "__main__":
    main()
