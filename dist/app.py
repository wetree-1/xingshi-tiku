# -*- coding: utf-8 -*-
"""形势与政策 · 题库检索（精简版：搜题 + 上传 + 审核）"""

import os
import streamlit as st

from tiku.config import DEFAULT_ADMIN_PASSWORD
from tiku.db import (
    add_feedback,
    add_submission,
    approve_submission,
    db_mode,
    delete_question,
    delete_feedback,
    get_question,
    init_db,
    insert_question_admin,
    list_feedback,
    list_pending_submissions,
    list_questions,
    reject_submission,
    search_questions_admin,
    stats,
    update_question,
)
from tiku.search import search
from tiku.usage_guide import USAGE_FOR_ADMIN, USAGE_FOR_CLASSMATES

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


def render_feedback_section() -> None:
    st.markdown("---")
    st.subheader("💬 评论区")
    st.caption("所有人可见。搜不到、答案有误、功能建议，欢迎留言；可选填昵称，不填则显示「匿名同学」。")

    rows = list_feedback(limit=80)

    with st.form("feedback_form", clear_on_submit=True):
        content = st.text_area("写留言 *", height=100, placeholder="请尽量写清题干或问题描述…", max_chars=500)
        nickname = st.text_input("昵称（可选）", placeholder="如：张三 / 24级某班")
        submitted = st.form_submit_button("发布留言", type="primary", use_container_width=True)

    if submitted:
        if not content.strip():
            st.error("请先填写留言内容。")
            return
        add_feedback(content, nickname or None)
        st.success("已发布，刷新后大家都能看到。")
        st.rerun()

    st.markdown("#### 全部留言")
    if not rows:
        st.info("还没有留言，来发第一条吧。")
        return

    for item in rows:
        with st.container(border=True):
            who = (item.get("nickname") or "").strip() or "匿名同学"
            st.markdown(f"**{who}** · {item['created_at']}")
            st.write(item["content"])


def render_feedback_admin() -> None:
    rows = list_feedback(limit=100)
    st.markdown("### 评论区管理")
    st.caption(f"共 {len(rows)} 条。下方与同学看到的评论区同步；可删除不当留言。")
    if not rows:
        st.info("暂无留言。")
        return
    for item in rows:
        with st.container(border=True):
            who = (item.get("nickname") or "").strip() or "匿名同学"
            st.markdown(f"**#{item['id']}** · {who} · {item['created_at']}")
            st.write(item["content"])
            if st.button("删除此条", key=f"del_fb_{item['id']}"):
                delete_feedback(item["id"])
                st.rerun()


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
                meta = f"匹配度 {item['score']:.0%} · {item['topic']} · {item.get('qtype', '填空')}"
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


def _stem_preview(stem: str, max_len: int = 36) -> str:
    text = stem.replace("\n", " ").strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


def render_browse_page():
    st.header("📋 题库浏览")
    st.caption("按专题分类浏览；不显示题号（不同同学题库编号可能不同）。")

    topic_filter = st.selectbox("选择专题", TOPICS, key="browse_topic")
    rows = list_questions(None if topic_filter == "全部" else topic_filter)
    st.caption(f"共 {len(rows)} 题")

    topics_to_show = TOPICS[1:] if topic_filter == "全部" else [topic_filter]
    grouped: dict[str, list] = {t: [] for t in topics_to_show}
    for row in rows:
        if row["topic"] in grouped:
            grouped[row["topic"]].append(row)

    for topic in topics_to_show:
        topic_rows = grouped[topic]
        if not topic_rows:
            continue
        with st.expander(f"**{topic}** · {len(topic_rows)} 题", expanded=(topic_filter != "全部")):
            for row in topic_rows:
                label = f"{row['qtype']} · {_stem_preview(row['stem'])}"
                with st.container(border=True):
                    st.markdown(f"**{label}**")
                    st.write(row["stem"])
                    st.write(f"**答案：** {row['answer']}")
                    if row.get("options"):
                        st.write(f"**选项：** {row['options'].replace('|', ' | ')}")
                    if row.get("note"):
                        st.write(f"*{row['note']}*")


def render_guide_page(for_admin: bool = False):
    st.header("📖 使用说明")
    st.info("若校园网无法互访，或不想电脑一直开着，请阅读 **docs/部署指南.md**（Supabase + Streamlit 免费部署，固定网址，¥0）。")
    if for_admin:
        st.markdown(USAGE_FOR_ADMIN)
    else:
        st.markdown(USAGE_FOR_CLASSMATES)
        with st.expander("管理员说明（仅搭建者查看）"):
            st.markdown(USAGE_FOR_ADMIN)


def _is_admin() -> bool:
    return bool(st.session_state.get("admin_ok"))


def _render_admin_login_sidebar() -> None:
    """侧边栏统一登录，避免「审核」「题库编辑」两个标签重复创建同一 key。"""
    st.sidebar.markdown("### 管理员")
    if _is_admin():
        st.sidebar.success("已登录")
        if st.sidebar.button("退出登录", use_container_width=True):
            st.session_state.pop("admin_ok", None)
            st.rerun()
        return
    pwd = st.sidebar.text_input("口令", type="password", key="admin_pwd_gate")
    if pwd and pwd == admin_password():
        st.session_state["admin_ok"] = True
        st.rerun()
    st.sidebar.caption("登录后可使用「审核」「题库编辑」。")


def render_edit_bank_page():
    st.header("✏️ 题库编辑")
    st.caption("仅管理员可用。修改直接写入云端数据库，同学搜题即时生效。")

    if not _is_admin():
        st.info("请先在左侧边栏输入管理员口令登录。")
        return

    st.warning(
        "录入时若把**试卷里已填写的作答**抄进题干，请在此改正：题干空位统一用 **____**，答案只写在下方「标准答案」栏。"
    )

    tab_list, tab_new = st.tabs(["查找并修改", "手动新增"])

    with tab_list:
        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            filter_topic = st.selectbox("专题", TOPICS, key="edit_filter_topic")
        with c2:
            keyword = st.text_input("搜索题干/答案关键词", key="edit_keyword")
        with c3:
            if st.button("刷新列表", use_container_width=True):
                st.rerun()

        rows = search_questions_admin(
            keyword=keyword,
            topic=None if filter_topic == "全部" else filter_topic,
            limit=500,
        )
        st.caption(f"共 {len(rows)} 条（数据库 ID 仅管理员可见）")

        if not rows:
            st.info("没有匹配题目。")
            return

        id_options = {
            f"#{r['id']} · {r['topic']} · {r['qtype']} · {_stem_preview(r['stem'], 48)}": r["id"]
            for r in rows
        }
        pick_label = st.selectbox("选择要编辑的题目", list(id_options.keys()), key="edit_pick")
        qid = id_options[pick_label]
        row = get_question(qid)
        if not row:
            st.error("题目不存在，请刷新列表。")
            return

        with st.form(f"edit_form_{qid}", clear_on_submit=False):
            st.caption(f"数据库 ID：**{qid}** · 来源：{row.get('source') or '—'}")
            f1, f2 = st.columns(2)
            with f1:
                edit_topic = st.selectbox(
                    "专题",
                    TOPICS[1:],
                    index=TOPICS[1:].index(row["topic"]) if row["topic"] in TOPICS[1:] else 0,
                )
            with f2:
                edit_qtype = st.selectbox(
                    "题型",
                    QTYPES,
                    index=QTYPES.index(row["qtype"]) if row["qtype"] in QTYPES else 0,
                )
            edit_stem = st.text_area(
                "题干（空位用 ____ ）",
                value=row["stem"],
                height=160,
                help="不要保留别人作答填在空里的字，只保留题目原文 + ____",
            )
            edit_answer = st.text_input("标准答案", value=row["answer"])
            edit_options = st.text_input(
                "选项（多选/单选，用 | 分隔）",
                value=row.get("options") or "",
            )
            edit_note = st.text_input("备注", value=row.get("note") or "")

            b1, b2 = st.columns(2)
            save = b1.form_submit_button("保存修改", type="primary", use_container_width=True)
            delete = b2.form_submit_button("删除此题", use_container_width=True)

        if save:
            try:
                update_question(
                    qid,
                    topic=edit_topic,
                    qtype=edit_qtype,
                    stem=edit_stem,
                    answer=edit_answer,
                    options=edit_options or None,
                    note=edit_note or None,
                )
                st.success(f"已保存 #{qid}")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

        if delete:
            try:
                delete_question(qid)
                st.success(f"已删除 #{qid}")
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

    with tab_new:
        with st.form("admin_new_question"):
            st.markdown("**新增一道题**（直接入库，无需审核）")
            n1, n2 = st.columns(2)
            with n1:
                new_topic = st.selectbox("专题", TOPICS[1:])
            with n2:
                new_qtype = st.selectbox("题型", QTYPES)
            new_stem = st.text_area("题干 *", height=140, placeholder="空位用 ____")
            new_answer = st.text_input("标准答案 *")
            new_options = st.text_input("选项（可选）")
            new_note = st.text_input("备注（可选）")
            if st.form_submit_button("加入题库", type="primary"):
                if not new_stem.strip() or not new_answer.strip():
                    st.error("题干和答案不能为空。")
                else:
                    nid = insert_question_admin(
                        topic=new_topic,
                        qtype=new_qtype,
                        stem=new_stem,
                        answer=new_answer,
                        options=new_options or None,
                        note=new_note or None,
                    )
                    st.success(f"已新增 #{nid}")
                    st.rerun()


def render_admin_page():
    st.header("🛠 审核管理")
    if not _is_admin():
        st.info("请先在左侧边栏输入管理员口令登录。")
        return

    tab_sub, tab_fb = st.tabs(["题目审核", "评论区管理"])
    with tab_sub:
        _render_submission_review()
    with tab_fb:
        render_feedback_admin()


def _render_submission_review() -> None:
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
    st.title("形势与政策 · 题库检索")
    try:
        with st.spinner("正在连接题库数据库，首次启动可能需 10–30 秒…"):
            ensure_db()
        s = stats()
    except Exception as exc:
        st.error(f"启动失败：{exc}")
        st.markdown(
            "**请检查：** Streamlit → Settings → Secrets 是否已粘贴 `database_url` 和 `admin_password`；"
            "或打开 **Manage app → Logs** 查看详细报错。"
        )
        return
    mode = db_mode()
    st.caption(f"精简版 · {'云端 PostgreSQL' if mode == 'postgresql' else '本地 SQLite'} · 题库优先")

    _render_admin_login_sidebar()

    m1, m2, m3, m4, m5, m6 = st.tabs(
        ["搜题", "上传新题", "浏览题库", "使用说明", "审核", "题库编辑"]
    )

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
    with m6:
        render_edit_bank_page()

    render_feedback_section()

    st.sidebar.markdown("### 统计")
    st.sidebar.write(f"已收录：**{s['approved']}** 题")
    st.sidebar.write(f"待审核：**{s['pending']}** 条")
    if _is_admin():
        st.sidebar.write(f"评论区：**{s.get('feedback', 0)}** 条")
    st.sidebar.markdown("---")
    if _is_admin():
        st.sidebar.caption("管理员已登录。改口令：Streamlit → Settings → Secrets → admin_password。")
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
