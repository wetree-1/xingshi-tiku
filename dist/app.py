# -*- coding: utf-8 -*-
"""形势与政策 · 题库检索（精简版：搜题 + 上传 + 审核）"""

import os
import streamlit as st

from config import DEFAULT_ADMIN_PASSWORD
from db import (
    approve_submission,
    db_mode,
    init_db,
    list_pending_submissions,
    list_questions,
    reject_submission,
    stats,
    add_submission,
)
from search import search
from usage_guide import USAGE_FOR_ADMIN, USAGE_FOR_CLASSMATES

st.set_page_config(
    page_title="形势与政策题库检索",
    page_icon="📚",
    layout="wide",
)

TOPICS = ["全部", "专题一", "专题二", "专题三", "专题四", "专题五", "专题六", "专题七"]
QTYPES = ["填空", "单选", "多选"]


def load_runtime_secrets():
    """Streamlit Cloud / 本地 secrets.toml 中的配置写入环境变量。"""
    try:
        if "database_url" in st.secrets:
            os.environ["DATABASE_URL"] = str(st.secrets["database_url"])
        if "admin_password" in st.secrets:
            os.environ["ADMIN_PASSWORD"] = str(st.secrets["admin_password"])
    except Exception:
        pass


def admin_password() -> str:
    return os.getenv("ADMIN_PASSWORD", DEFAULT_ADMIN_PASSWORD)


def ensure_db():
    init_db()


def render_search_page():
    st.header("🔍 搜题")
    st.caption("优先匹配已收录标准答案；未收录请使用「上传新题」。")

    col1, col2 = st.columns([3, 1])
    with col1:
        query = st.text_area(
            "输入题干或关键词",
            height=120,
            placeholder="粘贴题目文字，或输入几个关键词…",
        )
    with col2:
        topic = st.selectbox("限定专题", TOPICS)
        top_k = st.slider("最多显示", 3, 20, 8)

    if st.button("搜索", type="primary", use_container_width=True):
        if not query.strip():
            st.warning("请先输入题干或关键词。")
            return
        results = search(query.strip(), topic=topic, limit=top_k)
        if not results:
            st.info("未找到匹配题目。你可以到「上传新题」提交，管理员审核后会入库。")
            return
        for i, item in enumerate(results, 1):
            with st.container(border=True):
                meta = f"匹配度 {item['score']:.0%} · {item['topic']}"
                if item.get("num"):
                    meta += f" · 题号 {item['num']}"
                st.caption(meta)
                st.markdown(f"**题干：** {item['stem']}")
                if item.get("options"):
                    st.markdown(f"**选项：** {item['options'].replace('|', '  ')}")
                st.success(f"**标准答案：** {item['answer']}")
                if item.get("note"):
                    st.markdown(f"*{item['note']}*")


def render_upload_page():
    st.header("📤 上传新题")
    st.caption("提交后进入待审核队列，管理员通过后才会出现在搜索结果中。")

    with st.form("upload_form", clear_on_submit=True):
        topic = st.selectbox("专题", TOPICS[1:])
        qtype = st.selectbox("题型", QTYPES)
        stem = st.text_area("题干 *", height=140)
        answer = st.text_input("标准答案 *", help="多空用 | 分隔，如：传播|打破时空界限")
        options = st.text_input("选项（多选/单选时填写，用 | 分隔）", value="")
        submitter = st.text_input("上传者昵称（可选）")
        note = st.text_input("备注（可选，如来源、易错点）")
        submitted = st.form_submit_button("提交审核", type="primary")

    if submitted:
        if not stem.strip() or not answer.strip():
            st.error("题干和标准答案不能为空。")
            return
        sid = add_submission(
            topic=topic,
            qtype=qtype,
            stem=stem,
            answer=answer,
            options=options or None,
            submitter=submitter or None,
            note=note or None,
        )
        st.success(f"已提交，编号 #{sid}，请等待管理员审核。")


def render_browse_page():
    st.header("📋 题库浏览")
    topic = st.selectbox("按专题浏览", TOPICS, key="browse_topic")
    rows = list_questions(None if topic == "全部" else topic)
    st.caption(f"共 {len(rows)} 题")
    for row in rows:
        label = f"[{row['topic']}]"
        if row.get("num"):
            label += f" 第{row['num']}题"
        with st.expander(label):
            st.write(row["stem"])
            st.write(f"**答案：** {row['answer']}")
            if row.get("options"):
                st.write(f"**选项：** {row['options'].replace('|', ' | ')}")
            if row.get("note"):
                st.write(f"*{row['note']}*")


def render_guide_page(for_admin: bool = False):
    st.header("📖 使用说明")
    st.info("若校园网无法互访，或不想电脑一直开着，请阅读 **云端部署说明.md**（Supabase + Streamlit 免费部署，固定网址，¥0）。")
    if for_admin:
        st.markdown(USAGE_FOR_ADMIN)
    else:
        st.markdown(USAGE_FOR_CLASSMATES)
        with st.expander("管理员说明（仅搭建者查看）"):
            st.markdown(USAGE_FOR_ADMIN)


def render_admin_page():
    st.header("🛠 审核管理")
    pwd = st.text_input("管理员口令", type="password")
    if pwd != admin_password():
        st.info("请输入管理员口令。")
        return

    pending = list_pending_submissions()
    st.caption(f"待审核 {len(pending)} 条")
    if not pending:
        st.success("暂无待审核提交。")
        return

    for item in pending:
        with st.container(border=True):
            st.markdown(f"**#{item['id']}** · {item['topic']} · {item['qtype']} · {item['created_at']}")
            if item.get("submitter"):
                st.caption(f"上传者：{item['submitter']}")
            st.write(item["stem"])
            st.write(f"**答案：** {item['answer']}")
            if item.get("options"):
                st.write(f"**选项：** {item['options']}")
            if item.get("note"):
                st.write(f"**备注：** {item['note']}")

            c1, c2, c3 = st.columns([1, 1, 2])
            review_note = c3.text_input("审核备注", key=f"note_{item['id']}")
            if c1.button("通过", key=f"ok_{item['id']}", type="primary"):
                approve_submission(item["id"], review_note or None)
                st.rerun()
            if c2.button("驳回", key=f"no_{item['id']}"):
                reject_submission(item["id"], review_note or None)
                st.rerun()


def main():
    load_runtime_secrets()
    ensure_db()
    s = stats()

    st.title("形势与政策 · 题库检索")
    mode = db_mode()
    st.caption(f"精简版 · {'云端 PostgreSQL' if mode == 'postgresql' else '本地 SQLite'} · 题库优先")

    m1, m2, m3, m4, m5 = st.tabs(["搜题", "上传新题", "浏览题库", "使用说明", "审核"])

    with m1:
        render_search_page()
    with m2:
        render_upload_page()
    with m3:
        render_browse_page()
    with m4:
        render_guide_page()
    with m5:
        render_admin_page()

    st.sidebar.markdown("### 统计")
    st.sidebar.write(f"已收录：**{s['approved']}** 题")
    st.sidebar.write(f"待审核：**{s['pending']}** 条")
    st.sidebar.markdown("---")
    st.sidebar.markdown("**默认审核口令**")
    st.sidebar.code(DEFAULT_ADMIN_PASSWORD)
    st.sidebar.caption("可在 `.streamlit/secrets.toml` 中设置 admin_password 修改。")
    st.sidebar.caption("云端部署见项目内「云端部署说明.md」。")
    st.sidebar.markdown("---")
    if db_mode() == "sqlite":
        st.sidebar.markdown("### 同学访问（本地）")
        st.sidebar.caption("同一 WiFi 下将下面地址发给同学（需你先运行 run.bat）：")
        st.sidebar.code("http://<你的IP>:8501")
        st.sidebar.caption("查 IP：PowerShell 输入 ipconfig")
        st.sidebar.warning("本地版：你关机或关 run.bat，同学将无法访问。")
    else:
        st.sidebar.markdown("### 云端模式")
        st.sidebar.success("数据保存在 PostgreSQL，无需你的电脑开机。")
        st.sidebar.caption("将浏览器地址栏的链接发给同学即可。")


if __name__ == "__main__":
    main()
