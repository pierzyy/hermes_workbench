"""
Hermes Workbench v10 — 完整重写，修复结构问题
后台进程 + state.db 轮询模式（切卡片不中断）
"""
import streamlit as st

st.set_page_config(
    page_title="Hermes Workbench",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# CSS — 浅色主题
# ============================================================
st.markdown("""
<style>
    .stApp { background: #ffffff; }
    .stApp > header { display: none; }
    .block-container { padding: 0.8rem 1rem !important; padding-top: calc(60px + 0.8rem) !important; }

    section[data-testid="stSidebar"] {
        background: #f8f9fa !important;
        border-right: 1px solid rgba(0,0,0,0.08) !important;
        min-width: 280px !important;
    }
    section[data-testid="stSidebar"] * { color: #333 !important; }
    section[data-testid="stSidebar"] .stButton > button {
        width: 100% !important; text-align: left !important;
        background: #ffffff !important;
        border: 1px solid rgba(0,0,0,0.08) !important;
        border-radius: 10px !important;
        padding: 0.4rem 0.6rem !important;
        font-size: 0.75rem !important;
        line-height: 1.3 !important;
        white-space: pre-line !important;
        min-height: unset !important;
        height: auto !important;
        margin-bottom: 0.2rem !important;
        color: #333 !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        border-color: #2563eb !important;
        background: #f0f4ff !important;
    }
    section[data-testid="stSidebar"] button[kind="primary"] {
        border-color: #2563eb !important;
        background: #e8f0fe !important;
        color: #2563eb !important;
    }

    div[data-testid="stSelectbox"] { margin-bottom: 0 !important; }
    div[data-testid="stSelectbox"] label { display: none !important; }
    div[data-testid="stSelectbox"] > div { min-height: 26px !important; height: 26px !important; }
    div[data-testid="stSelectbox"] > div > div { min-height: 26px !important; height: 26px !important; padding: 0 2px !important; }
    div[data-testid="stSelectbox"] > div > div > div { min-height: 26px !important; height: 26px !important; padding: 0 2px !important; font-size: 0.72rem !important; line-height: 26px !important; }
    div[data-testid="stSelectbox"] [data-baseweb="select"] { min-height: 26px !important; height: 26px !important; }
    div[data-testid="stSelectbox"] [data-baseweb="select"] > div { min-height: 26px !important; height: 26px !important; padding-top: 0 !important; padding-bottom: 0 !important; }
    div[data-testid="stSelectbox"] [data-baseweb="select"] span { font-size: 0.72rem !important; line-height: 26px !important; }
    div[data-testid="stSelectbox"] [data-baseweb="select"] input { min-height: 26px !important; height: 26px !important; font-size: 0.72rem !important; }
    div[data-testid="stSelectbox"] [data-baseweb="popover"] { margin-top: 0 !important; }
    li[role="option"] { font-size: 0.72rem !important; padding: 2px 6px !important; min-height: unset !important; }
    div[data-testid="column"] { gap: 2px !important; }
    div[data-testid="column"] > div { padding: 0 !important; }

    .streamlit-expanderHeader { min-height: 28px !important; padding: 0.2rem 0.4rem !important; font-size: 0.72rem !important; }
    .streamlit-expanderContent { padding: 0.3rem !important; }

    .glass-card {
        background: #ffffff !important;
        border: 1px solid rgba(0,0,0,0.08) !important;
        border-radius: 10px !important;
        padding: 0.4rem 0.6rem !important;
        margin-bottom: 0.25rem !important;
        transition: all 0.15s ease !important;
    }
    .glass-card:hover { border-color: #2563eb !important; background: #f0f4ff !important; }
    .glass-card.active { border-color: #2563eb !important; background: #e8f0fe !important; }

    /* 未读卡片：蓝色左边框 */
    .unread-card {
        border-left: 3px solid #2563eb !important;
        background: #f0f7ff !important;
    }
    .unread-card:hover {
        background: #e0eeff !important;
    }

    .stApp::before { display: none; }

    .stButton > button {
        background: #ffffff !important; color: #333 !important;
        border: 1px solid rgba(0,0,0,0.12) !important;
        border-radius: 6px !important;
        font-size: 0.75rem !important; padding: 0.3rem 0.6rem !important;
    }
    .stButton > button:hover { background: #f0f4ff !important; border-color: #2563eb !important; }

    .stTextInput > div > div > input, .stTextArea > div > div > textarea {
        background: #ffffff !important; color: #333 !important;
        border: 1px solid rgba(0,0,0,0.12) !important;
        border-radius: 6px !important; font-size: 0.82rem !important;
    }

    .stTabs [data-baseweb="tab-list"] { gap: 0 !important; background: transparent !important; border-bottom: 1px solid rgba(0,0,0,0.08) !important; }
    .stTabs [data-baseweb="tab"] { background: transparent !important; color: #888 !important; border-radius: 6px 6px 0 0 !important; padding: 0.35rem 0.7rem !important; font-size: 0.72rem !important; font-weight: 500 !important; }
    .stTabs [aria-selected="true"] { color: #2563eb !important; border-bottom: 2px solid #2563eb !important; }

    code, pre { font-family: 'JetBrains Mono','SF Mono',monospace !important; font-size: 0.7rem !important; }

    ::-webkit-scrollbar { width: 4px; height: 4px; }
    ::-webkit-scrollbar-track { background: transparent; }
    ::-webkit-scrollbar-thumb { background: rgba(0,0,0,0.12); border-radius: 9999px; }

    hr { border-color: rgba(0,0,0,0.08) !important; margin: 0.35rem 0 !important; }

    h1 { font-size: 1.2rem !important; font-weight: 700 !important; color: #1a1a2e !important; }
    h2 { font-size: 0.95rem !important; font-weight: 600 !important; color: #1a1a2e !important; }
    h3 { font-size: 0.78rem !important; font-weight: 600 !important; color: #666 !important; }

    [data-testid="stChatMessage"] { padding: 0.3rem 0.5rem !important; margin-bottom: 0.15rem !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] { font-size: 0.78rem !important; line-height: 1.35 !important; color: #333 !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p { margin: 0.15rem 0 !important; font-size: 0.78rem !important; line-height: 1.35 !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ul,
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] ol { margin: 0.15rem 0 !important; padding-left: 1.2rem !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li { margin: 0.05rem 0 !important; font-size: 0.78rem !important; line-height: 1.35 !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] code { font-size: 0.7rem !important; }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] pre { margin: 0.3rem 0 !important; font-size: 0.7rem !important; }
    [data-testid="stChatMessage"] .stCaption { font-size: 0.6rem !important; margin-bottom: 0.1rem !important; }

    button[kind="secondary"][data-testid="baseButton-secondary"] { padding: 0.15rem 0.3rem !important; min-height: 22px !important; font-size: 0.65rem !important; }

    section[data-testid="stSidebar"] .stCaption { color: #888 !important; }
    section[data-testid="stSidebar"] .streamlit-expanderHeader { color: #333 !important; }

    @keyframes thinking-pulse {
        0%, 100% { opacity: 0.4; }
        50% { opacity: 1; }
    }
    .thinking-indicator {
        display: inline-flex; align-items: center; gap: 4px;
        animation: thinking-pulse 1.5s ease-in-out infinite;
        color: #888; font-size: 0.75rem;
    }
    .thinking-indicator::after {
        content: ''; display: inline-block;
        width: 6px; height: 6px; border-radius: 50%;
        background: #2563eb;
        animation: thinking-pulse 1.5s ease-in-out infinite 0.5s;
    }

    .stream-box {
        background: #f8f9fa;
        border: 1px solid rgba(0,0,0,0.1);
        border-radius: 8px;
        padding: 1rem;
        font-size: 0.85rem;
        color: #333;
        max-height: 60vh;
        overflow-y: auto;
        white-space: pre-wrap;
        font-family: 'JetBrains Mono','SF Mono',monospace;
    }

    /* 聊天布局：消息区可滚动 + 输入框固定底部 */
    .chat-layout {
        display: flex;
        flex-direction: column;
        height: calc(100vh - 200px);
        max-width: 800px;
        margin: 0 auto;
    }
    .chat-messages-area {
        flex: 1;
        overflow-y: auto;
        min-height: 0;
        padding-right: 0.3rem;
        margin-bottom: 0.5rem;
        border: 1px solid rgba(0,0,0,0.04);
        border-radius: 8px;
        background: #fcfcfc;
    }
    .chat-messages-area::-webkit-scrollbar { width: 4px; }
    .chat-messages-area::-webkit-scrollbar-thumb { background: rgba(0,0,0,0.12); border-radius: 9999px; }
    .chat-input-area {
        flex-shrink: 0;
        padding-top: 0.3rem;
        border-top: 1px solid rgba(0,0,0,0.06);
        background: #ffffff;
    }
    .chat-input-area .stForm { margin-bottom: 0 !important; }
    .chat-input-area [data-testid="stForm"] { border: none !important; padding: 0 !important; }

    .main-wrap { max-width: 800px; margin: 0 auto; padding: 1rem 2rem; }

    [data-testid="stMetric"] { background: #f8f9fa !important; border: 1px solid rgba(0,0,0,0.08) !important; border-radius: 8px !important; padding: 0.4rem !important; }
    [data-testid="stMetric"] label { color: #888 !important; font-size: 0.62rem !important; }
    [data-testid="stMetric"] [data-testid="stMetricValue"] { color: #1a1a2e !important; font-size: 1.1rem !important; font-weight: 700 !important; }
</style>
""", unsafe_allow_html=True)

# ============================================================
# 数据层
# ============================================================
import sqlite3
import subprocess
import json
import re
import os
import uuid
import select
import time
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

STATE_DB = Path("/opt/data/state.db")
SKILLS_DIR = Path("/opt/data/skills")
CRON_JOBS_JSON = Path("/opt/data/cron/jobs.json")
HERMES_BIN = "/opt/hermes/.venv/bin/hermes"
CLOUD_HOST = "106.12.90.23"
CLOUD_USER = "root"
CLOUD_STATE_DB = "/root/.hermes/state.db"
PERSIST_FILE = Path("/opt/data/workbench-streamlit/open_chats.json")


def load_persist():
    """从磁盘加载持久化的会话数据"""
    if PERSIST_FILE.exists():
        try:
            return json.loads(PERSIST_FILE.read_text())
        except:
            pass
    return {"open_chats": [], "custom_names": {}, "real_sids": {}, "chat_history": {}}


def save_persist():
    """将会话数据持久化到磁盘"""
    data = {
        "open_chats": st.session_state.open_chats,
        "custom_names": dict(st.session_state.custom_names),
        "real_sids": dict(st.session_state.real_sids),
        "chat_history": {k: v for k, v in st.session_state.chat_history.items()},
    }
    PERSIST_FILE.parent.mkdir(parents=True, exist_ok=True)
    PERSIST_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2))


def fmt_ts(ts):
    if isinstance(ts, (int, float)):
        dt = datetime.fromtimestamp(ts)
    else:
        return str(ts)
    diff = datetime.now() - dt
    if diff < timedelta(minutes=1):
        return "刚刚"
    elif diff < timedelta(hours=1):
        return f"{int(diff.total_seconds()/60)}分钟前"
    elif diff < timedelta(days=1):
        return f"{int(diff.total_seconds()/3600)}小时前"
    return dt.strftime("%m-%d %H:%M")


def get_db():
    conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def get_db_write():
    conn = sqlite3.connect(str(STATE_DB))
    conn.row_factory = sqlite3.Row
    return conn


def delete_session(sid):
    try:
        conn = get_db_write()
        conn.execute("DELETE FROM messages WHERE session_id = ?", (sid,))
        conn.execute("DELETE FROM sessions WHERE id = ?", (sid,))
        conn.commit()
        conn.close()
        st.cache_data.clear()
        return True
    except:
        return False


@st.cache_data(ttl=5)
def get_sessions(source=None, limit=50):
    if not STATE_DB.exists():
        return [], 0
    conn = get_db()
    try:
        where = "WHERE source != 'cron'" if source is None else f"WHERE source = '{source}'"
        total = conn.execute(f"SELECT COUNT(*) FROM sessions {where}").fetchone()[0]
        rows = conn.execute(f"""
            SELECT s.*,
                (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) as msg_count,
                COALESCE((SELECT SUBSTR(m.content,1,80) FROM messages m
                 WHERE m.session_id = s.id AND m.role='user' AND m.content IS NOT NULL
                 ORDER BY m.timestamp LIMIT 1), '') as preview
            FROM sessions s {where}
            ORDER BY s.started_at DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows], total
    finally:
        conn.close()


@st.cache_data(ttl=5)
def get_messages(sid):
    conn = get_db()
    try:
        return [dict(r) for r in conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY timestamp, id", (sid,)
        ).fetchall()]
    finally:
        conn.close()


@st.cache_data(ttl=5)
def get_child_sessions(parent_sid):
    conn = get_db()
    try:
        return [dict(r) for r in conn.execute("""
            SELECT id, source, started_at,
                (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) as msg_count
            FROM sessions s WHERE parent_session_id = ? ORDER BY started_at
        """, (parent_sid,)).fetchall()]
    finally:
        conn.close()


@st.cache_data(ttl=30)
def cloud_available():
    try:
        r = subprocess.run(["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=5",
                           f"{CLOUD_USER}@{CLOUD_HOST}", "echo OK"],
                          capture_output=True, text=True, timeout=10)
        return r.returncode == 0
    except:
        return False


@st.cache_data(ttl=30)
def cloud_query(sql):
    safe = sql.replace("'", "'\"'\"'")
    try:
        r = subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
             f"{CLOUD_USER}@{CLOUD_HOST}", f"sqlite3 -json '{CLOUD_STATE_DB}' '{safe}'"],
            capture_output=True, text=True, timeout=15)
        return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else []
    except:
        return []


@st.cache_data(ttl=30)
def get_cloud_sessions(limit=50):
    """通过SSH拉取云端state.db的会话列表"""
    if not cloud_available():
        return [], 0
    try:
        sql = f"""SELECT s.id, s.source, s.started_at,
            (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) as msg_count,
            COALESCE((SELECT SUBSTR(m.content,1,80) FROM messages m
             WHERE m.session_id = s.id AND m.role='user' AND m.content IS NOT NULL
             ORDER BY m.timestamp LIMIT 1), '') as preview
        FROM sessions s
        WHERE s.source != 'cron'
        ORDER BY s.started_at DESC LIMIT {limit}"""
        rows = cloud_query(sql)
        return rows, len(rows)
    except:
        return [], 0


@st.cache_data(ttl=30)
def get_cloud_messages(sid):
    """通过SSH拉取云端会话消息"""
    if not cloud_available():
        return []
    try:
        safe_sid = sid.replace("'", "''")
        sql = f"SELECT * FROM messages WHERE session_id = '{safe_sid}' ORDER BY timestamp, id"
        return cloud_query(sql)
    except:
        return []


@st.cache_data(ttl=30)
def get_cron_jobs():
    jobs = []
    if CRON_JOBS_JSON.exists():
        try:
            data = json.loads(CRON_JOBS_JSON.read_text())
            job_list = data.get("jobs", data if isinstance(data, list) else [])
            for j in job_list:
                schedule = j.get("schedule_display", "") or j.get("schedule", "")
                if isinstance(schedule, dict):
                    schedule = schedule.get("display", schedule.get("expr", ""))
                jobs.append({
                    "id": j.get("id", ""),
                    "name": j.get("name", ""),
                    "prompt": j.get("prompt", ""),
                    "schedule": schedule,
                    "state": j.get("state", "unknown"),
                    "enabled": j.get("enabled", j.get("state") != "paused"),
                    "last_run_at": j.get("last_run_at", ""),
                    "next_run_at": j.get("next_run_at", ""),
                    "last_status": j.get("last_status", ""),
                    "source": "Hermes Cron",
                })
        except:
            pass
    try:
        r = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.strip().split('\n'):
            line = line.strip()
            if line and not line.startswith('#'):
                parts = line.split(None, 5)
                schedule = " ".join(parts[:5]) if len(parts) >= 5 else ""
                desc = parts[5] if len(parts) >= 6 else line[:80]
                jobs.append({"id": f"cron_{hash(line)&0xffff}", "name": desc[:80],
                            "prompt": "", "schedule": schedule, "source": "crontab",
                            "enabled": True, "state": "active",
                            "last_run_at": "", "next_run_at": "", "last_status": ""})
    except:
        pass
    cd = Path("/etc/cron.d")
    if cd.exists():
        for f in sorted(cd.iterdir()):
            if f.is_file():
                for line in f.read_text().split('\n'):
                    line = line.strip()
                    if line and not line.startswith('#') and not line.startswith('SHELL') and not line.startswith('PATH'):
                        parts = line.split(None, 5)
                        schedule = " ".join(parts[:5]) if len(parts) >= 5 else ""
                        desc = parts[5] if len(parts) >= 6 else line[:80]
                        jobs.append({"id": f"crond_{f.name}", "name": desc[:80],
                                    "prompt": "", "schedule": schedule, "source": f"cron.d/{f.name}",
                                    "enabled": True, "state": "active",
                                    "last_run_at": "", "next_run_at": "", "last_status": ""})
    return jobs


@st.cache_data(ttl=30)
def get_skills():
    skills = []
    if not SKILLS_DIR.exists():
        return skills
    for sm in SKILLS_DIR.rglob("SKILL.md"):
        try:
            content = sm.read_text()
            name = sm.parent.name
            desc = ""
            if content.startswith("---"):
                parts = content.split("---", 2)
                if len(parts) >= 3:
                    for line in parts[1].split('\n'):
                        if line.startswith("name:"):
                            name = line.split(":",1)[1].strip()
                        elif line.startswith("description:"):
                            desc = line.split(":",1)[1].strip()
            skills.append({"name": name, "path": str(sm.parent.relative_to(SKILLS_DIR)),
                          "description": desc, "file": str(sm)})
        except:
            pass
    return sorted(skills, key=lambda s: s["name"])


@st.cache_data(ttl=5)
def get_processes():
    try:
        r = subprocess.run(["ps","aux","--sort=-%mem"], capture_output=True, text=True, timeout=5)
        lines = r.stdout.strip().split('\n')
        procs = []
        for line in lines[1:]:
            parts = line.split(None, 10)
            if len(parts) >= 11:
                procs.append({"pid": parts[1], "user": parts[0], "cpu": parts[2],
                            "mem": parts[3], "command": parts[10]})
        return procs
    except:
        return []


def clean_output(content):
    """从 Hermes 原始输出中只提取模型的实际回复文本。"""
    if not content:
        return ""

    # 1. 移除 ANSI 转义码
    content = re.sub(r'\x1b\[[0-9;]*m', '', content)

    # 2. 移除所有系统噪音行
    content = re.sub(r'^\[pth\].*$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^.*deprecated.*$', '', content, flags=re.MULTILINE | re.IGNORECASE)
    content = re.sub(r'^Initializing agent.*$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^.*config\.yaml.*$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^.*old entries.*$', '', content, flags=re.MULTILINE)
    content = re.sub(r'^Query:.*$', '', content, flags=re.MULTILINE)

    # 3. 找到第一个模型标签行
    parts = re.split(
        r'^\s*\[(?:deepseek-v4-(?:pro|flash)|kimi-k2\.6|doubao-[^\]]+|minimax-[^\]]+|glm-[^\]]+)\]',
        content, maxsplit=1, flags=re.MULTILINE
    )
    if len(parts) > 1:
        result = parts[1]
    else:
        parts = re.split(r'^\s*\[([^\]]+)\]', content, maxsplit=1, flags=re.MULTILINE)
        if len(parts) > 1:
            result = parts[-1]
        else:
            result = content

    # 3b. 云端格式：从 ⚕ Hermes 装饰框中提取
    hermese_box = re.search(
        r'─+\s*⚕ Hermes\s*─+.*?\n(.*?)\n\s*─+',
        result, flags=re.DOTALL
    )
    if hermese_box:
        result = hermese_box.group(1)

    # 4. 在第一个分隔线处截断
    result = re.split(r'^[─═]{10,}', result, maxsplit=1, flags=re.MULTILINE)[0]
    result = re.sub(r'^\s*[─═]{3,}\s*$', '', result, flags=re.MULTILINE)
    result = re.sub(r'^\s*[-]{3,}\s*$', '', result, flags=re.MULTILINE)
    result = re.sub(r'^\s*[=]{3,}\s*$', '', result, flags=re.MULTILINE)

    # 5. 移除 Hermes 横幅框线字符行
    result = re.sub(r'^[╭╮╰╯├┤┌┐└┘│]+.*$', '', result, flags=re.MULTILINE)

    # 6. 移除 "Available Tools" / "Available Skills" 块
    result = re.sub(r'Available (?:Tools|Skills).*?(?=\n\n|\Z)', '', result, flags=re.DOTALL)

    # 7. 移除各种系统信息行
    for pattern in [
        r'^Resume this session.*$',
        r'^Duration:.*$',
        r'^Messages:.*$',
        r'^Session:.*$',
        r'^Query:.*$',
        r'^↻ Resumed session.*$',
        r'^.*?/help for commands.*$',
        r'^\d+ tools \| \d+ skills.*$',
    ]:
        result = re.sub(pattern, '', result, flags=re.MULTILINE)

    result = re.sub(r'^[─═]{3,}.*$', '', result, flags=re.MULTILINE)

    # 8. 移除 thinking 块
    result = re.sub(r'<thinking>.*?</thinking>', '', result, flags=re.DOTALL)
    result = re.sub(r'^.*?thinking.*?\n.*?^response\n?', '', result, flags=re.MULTILINE | re.DOTALL)
    result = re.sub(r'^\s*thinking\s*$', '', result, flags=re.MULTILINE)
    result = re.sub(r'^\s*response\s*$', '', result, flags=re.MULTILINE)

    # 移除 hermes --resume 行
    result = re.sub(r'^.*hermes --resume.*$', '', result, flags=re.MULTILINE)
    result = re.sub(r'^.*\| (?:\s*Nous|Anthropic|OpenAI|Google|Meta|DeepSeek|Volces).*$', '', result, flags=re.MULTILINE)
    result = re.sub(r'^\s+/[a-z]+/?\s*$', '', result, flags=re.MULTILINE)

    # 9. 移除纯 role 标签行
    result = re.sub(r'^\s*(?:face|smart_toy|user|assistant)\s*$', '', result, flags=re.MULTILINE)

    # 10. 合并多余空行
    result = re.sub(r'\n{3,}', '\n\n', result)

    return result.strip()


def run_hermes(query, model, target="NAS", resume_sid=None):
    """运行 Hermes 对话，返回 (clean_content, session_id)。"""
    sid = None
    if target == "NAS":
        env = os.environ.copy()
        env["HERMES_HOME"] = "/opt/data"
        if resume_sid:
            cmd = [HERMES_BIN, "chat", "--resume", resume_sid, "-q", query, "-Q", "-m", model, "--source", "workbench"]
        else:
            cmd = [HERMES_BIN, "chat", "-q", query, "-Q", "-m", model, "--source", "workbench"]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd="/opt/data", timeout=600)
        output = proc.stdout
        m = re.search(r'(?:hermes --resume|session_id:)\s*(\S+)', output)
        if m:
            sid = m.group(1)
        content = _read_last_assistant(sid)
    else:
        safe_q = query.replace("'", "'\\''")
        if resume_sid:
            cmd = f"hermes chat --resume {resume_sid} -q '{safe_q}' -m {model} --source workbench"
        else:
            cmd = f"hermes chat -q '{safe_q}' -m {model} --source workbench"
        proc = subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
             f"{CLOUD_USER}@{CLOUD_HOST}", cmd],
            capture_output=True, text=True, timeout=600
        )
        output = proc.stdout
        m = re.search(r'(?:hermes --resume|session_id:)\s*(\S+)', output)
        if m:
            sid = m.group(1)
        content = _read_last_assistant_cloud(sid)
    return content, sid


def _read_last_assistant(sid):
    """从 NAS state.db 读取指定 session 的最后一条 assistant 消息"""
    if not sid or not STATE_DB.exists():
        return ""
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
        row = conn.execute(
            "SELECT content FROM messages WHERE session_id = ? AND role = 'assistant' ORDER BY timestamp DESC LIMIT 1",
            (sid,)
        ).fetchone()
        conn.close()
        return row[0] if row else ""
    except:
        return ""


def _read_last_assistant_cloud(sid):
    """从云端 state.db 读取指定 session 的最后一条 assistant 消息"""
    if not sid:
        return ""
    try:
        safe_sid = sid.replace("'", "''")
        r = subprocess.run(
            ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
             f"{CLOUD_USER}@{CLOUD_HOST}",
             f"sqlite3 '{CLOUD_STATE_DB}' \"SELECT content FROM messages WHERE session_id = '{safe_sid}' AND role = 'assistant' ORDER BY timestamp DESC LIMIT 1\""],
            capture_output=True, text=True, timeout=10
        )
        return r.stdout.strip() if r.returncode == 0 else ""
    except:
        return ""


def _find_latest_workbench_sid():
    """从 state.db 找最新的 session ID（不限来源，因为 --source workbench 可能不生效）"""
    if not STATE_DB.exists():
        return None
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
        row = conn.execute(
            "SELECT id FROM sessions ORDER BY started_at DESC LIMIT 1"
        ).fetchone()
        conn.close()
        return row[0] if row else None
    except:
        return None


def _count_messages(sid):
    """统计 state.db 中某 session 的消息数"""
    if not sid or not STATE_DB.exists():
        return 0
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True)
        row = conn.execute("SELECT COUNT(*) FROM messages WHERE session_id = ?", (sid,)).fetchone()
        conn.close()
        return row[0] if row else 0
    except:
        return 0


# ============================================================
# Session State 初始化
# ============================================================
_persist = load_persist()
if "active_sid" not in st.session_state:
    st.session_state.active_sid = None
if "open_chats" not in st.session_state:
    st.session_state.open_chats = _persist.get("open_chats", [])
if "nav_tab" not in st.session_state:
    st.session_state.nav_tab = None
if "chat_history" not in st.session_state:
    st.session_state.chat_history = _persist.get("chat_history", {})
if "real_sids" not in st.session_state:
    st.session_state.real_sids = _persist.get("real_sids", {})
if "custom_names" not in st.session_state:
    st.session_state.custom_names = _persist.get("custom_names", {})
if "running_procs" not in st.session_state:
    st.session_state.running_procs = {}  # sid -> {"proc": Popen, "real_sid": None, "output": ""}
if "_followup_ctr" not in st.session_state:
    st.session_state._followup_ctr = 0
if "unread" not in st.session_state:
    st.session_state.unread = set()


# ============================================================
# 重启恢复：从 state.db 补回崩溃期间丢失的 assistant 回复
# ============================================================
for cid, _, target, _ in st.session_state.open_chats:
    real_sid = st.session_state.real_sids.get(cid)
    if not real_sid:
        continue
    # 查 state.db 中最后一条 assistant 消息
    if target == "云端":
        content = _read_last_assistant_cloud(real_sid)
    else:
        content = _read_last_assistant(real_sid)
    if content:
        existing = st.session_state.chat_history.get(cid, [])
        has_it = any(
            m.get("role") == "assistant" and m.get("content") == content
            for m in existing
        )
        if not has_it:
            existing.append({"role": "assistant", "content": content})
            st.session_state.chat_history[cid] = existing
            st.session_state.unread.add(cid)
            save_persist()


# ============================================================
# 全局：检查所有后台 Hermes 进程（无论当前在哪个卡片）
# ============================================================
for cid in list(st.session_state.running_procs.keys()):
    pinfo = st.session_state.running_procs[cid]
    proc = pinfo["proc"]
    rc = proc.poll()

    if rc is not None:
        # 进程已结束：读完所有剩余输出
        remaining, _ = proc.communicate()
        pinfo["output"] += remaining

        # 从全部输出中提取 session_id
        real_sid = pinfo.get("real_sid")
        if not real_sid:
            m = re.search(r'(?:hermes --resume|session_id:)\s*(\S+)', pinfo["output"])
            if m:
                real_sid = m.group(1)

        if real_sid:
            # 根据 target 选择读取 NAS 还是云端 state.db
            target = pinfo.get("target", "NAS")
            if target == "云端":
                content = _read_last_assistant_cloud(real_sid)
            else:
                content = _read_last_assistant(real_sid)
            if content:
                has_it = any(
                    m.get("role") == "assistant" and m.get("content") == content
                    for m in st.session_state.chat_history.get(cid, [])
                )
                if not has_it:
                    if cid not in st.session_state.chat_history:
                        st.session_state.chat_history[cid] = []
                    st.session_state.chat_history[cid].append({"role": "assistant", "content": content})
                    st.session_state.real_sids[cid] = real_sid
                    # 非当前卡片标记未读
                    if st.session_state.active_sid != cid:
                        st.session_state.unread.add(cid)
        del st.session_state.running_procs[cid]
        save_persist()
        if st.session_state.active_sid == cid:
            st.rerun()


# ============================================================
# 侧边栏
# ============================================================
with st.sidebar:
    st.markdown("### ⚡ Hermes Workbench")
    co = cloud_available()
    st.caption(f"NAS 🟢 · {'云端 🟢' if co else '云端 🔴'}")

    # ── 新建对话（+号） ──
    with st.expander("➕ 新建对话", expanded=len(st.session_state.open_chats) == 0):
        query = st.text_area("消息", placeholder="输入问题...", height=70, key="new_q")
        col_t, col_m = st.columns([1, 1.8])
        with col_t:
            target = st.selectbox("目标", ["NAS", "云端"], key="new_target", label_visibility="collapsed")
        with col_m:
            model = st.selectbox("模型", ["deepseek-v4-pro", "deepseek-v4-flash", "kimi-k2.6",
                                       "doubao-seed-code", "doubao-seed-2.0-code",
                                       "doubao-seed-2.0-pro", "doubao-seed-2.0-lite",
                                       "minimax-m2.7", "minimax-m3", "glm-5.2"],
                                index=1, key="new_model_sel", label_visibility="collapsed")
        if st.button("🚀 发送", key="send_new", use_container_width=True) and query.strip():
            new_id = f"new_{uuid.uuid4().hex[:12]}"
            title = query[:40]
            st.session_state.open_chats.insert(0, (new_id, title, target, model))
            st.session_state.active_sid = new_id
            st.session_state.nav_tab = None
            st.session_state.chat_history[new_id] = [{"role": "user", "content": query}]
            st.session_state[f"pending_{new_id}"] = True
            save_persist()
            st.rerun()

    st.divider()

    # ── 活跃会话卡片 ──
    if st.session_state.open_chats:
        st.caption(f"活跃会话 ({len(st.session_state.open_chats)})")
        for i, (cid, title, tgt, mdl) in enumerate(st.session_state.open_chats):
            active = st.session_state.active_sid == cid
            icon = "🖥️" if tgt == "NAS" else "☁️"
            display_name = st.session_state.custom_names.get(cid, title[:30])
            col_dots, col_card = st.columns([0.6, 12])
            with col_dots:
                with st.popover("⋮", help="操作", use_container_width=True):
                    new_name = st.text_input("重命名", value=display_name, key=f"rename_{cid}", label_visibility="collapsed")
                    if st.button("✓ 确认", key=f"confirm_rename_{cid}", use_container_width=True):
                        st.session_state.custom_names[cid] = new_name.strip() or title[:30]
                        save_persist()
                        st.rerun()
                    if st.button("🗑️ 删除", key=f"popover_del_{cid}", use_container_width=True):
                        st.session_state._to_remove = cid
                        st.rerun()
            with col_card:
                has_unread = cid in st.session_state.unread
                unread_mark = " 🔵" if has_unread else ""
                card_label = f"{icon} {display_name}{unread_mark}\n{tgt} · {mdl}"
                card_key = f"card_{cid}"
                if st.button(card_label, key=card_key, use_container_width=True,
                            type="primary" if active else "secondary"):
                    st.session_state.active_sid = cid
                    st.session_state.nav_tab = None
                    st.session_state.unread.discard(cid)
                    st.rerun()
        if st.session_state.get("_to_remove"):
            cid = st.session_state.pop("_to_remove")
            st.session_state.open_chats = [c for c in st.session_state.open_chats if c[0] != cid]
            if st.session_state.active_sid == cid:
                st.session_state.active_sid = None
            st.session_state.chat_history.pop(cid, None)
            st.session_state.real_sids.pop(cid, None)
            st.session_state.custom_names.pop(cid, None)
            save_persist()
            st.rerun()
    else:
        st.caption("暂无活跃会话")


# ============================================================
# 顶栏导航
# ============================================================
nav_cols = st.columns([1, 1, 1, 1, 8])
nav_items = [
    ("📋 历史会话", "history"),
    ("✦ 技能", "skills"),
    ("⏱ Cron", "cron"),
    ("📊 进程", "procs"),
]
for i, (label, key) in enumerate(nav_items):
    with nav_cols[i]:
        active = st.session_state.nav_tab == key
        if st.button(label, key=f"nav_{key}", use_container_width=True,
                    type="primary" if active else "secondary"):
            st.session_state.nav_tab = key if not active else None
            st.session_state.active_sid = None
            st.rerun()

st.divider()


# ============================================================
# 主区域
# ============================================================
st.markdown('<div class="main-wrap">', unsafe_allow_html=True)

# ── 历史会话 ──
if st.session_state.nav_tab == "history":
    st.markdown("### 📋 历史会话")
    hist_scope = st.radio("范围", ["全部", "NAS", "云端"], horizontal=True, key="hist_scope", label_visibility="collapsed")

    # NAS 会话
    if hist_scope in ("全部", "NAS"):
        sessions, total = get_sessions(limit=50)
        managed_sids = set(st.session_state.real_sids.values())
        sessions = [s for s in sessions if s["id"] not in managed_sids]
        st.caption(f"🖥️ NAS 共 {total} 个会话（侧边栏已管理 {len(managed_sids)} 个），显示最近 {len(sessions)} 个")
        for s in sessions:
            sid = s["id"]
            source = s.get("source", "?")
            preview = (s.get("preview", "") or sid)[:50]
            msg_count = s.get("msg_count", 0)
            started = fmt_ts(s.get("started_at", 0))
            icons = {"weixin": "🟢", "cli": "🔵", "workbench": "🟣", "acp": "🟡"}
            icon = icons.get(source, "⚪")
            with st.expander(f"{icon} [{source}] {preview} — {msg_count}条 · {started}"):
                if st.button("🗑️ 删除此会话", key=f"del_hist_{sid[:16]}", use_container_width=True):
                    if delete_session(sid):
                        st.success("已删除")
                        st.rerun()
                    else:
                        st.error("删除失败")
                msgs = get_messages(sid)
                for m in msgs:
                    role = m.get("role", "")
                    content = m.get("content", "") or ""
                    ts = datetime.fromtimestamp(m.get("timestamp", 0)).strftime("%H:%M:%S")
                    if role == "user":
                        st.chat_message("user").write(f"**{ts}**\n\n{content[:1000]}")
                    elif role == "assistant":
                        cleaned = clean_output(content)
                        if cleaned:
                            with st.chat_message("assistant"):
                                st.caption(ts)
                                st.markdown(cleaned[:2000])
                children = get_child_sessions(sid)
                if children:
                    st.divider()
                    st.markdown(f"🔗 子Agent ({len(children)} 个)")
                    for child in children:
                        cid = child["id"]
                        c_msgs = get_messages(cid)
                        with st.expander(f"子会话: {cid[:30]}... ({child['msg_count']}条)"):
                            for cm in c_msgs:
                                role = cm.get("role", "")
                                content = cm.get("content", "") or ""
                                if role == "user":
                                    st.chat_message("user").write(content[:500])
                                elif role == "assistant":
                                    cleaned = clean_output(content)
                                    if cleaned:
                                        st.chat_message("assistant").markdown(cleaned[:1500])

    # 云端会话
    if hist_scope in ("全部", "云端"):
        st.divider()
        st.markdown("#### ☁️ 云端历史会话")
        if cloud_available():
            cloud_sessions, cloud_total = get_cloud_sessions(limit=30)
            if cloud_sessions:
                st.caption(f"☁️ 云端共 {cloud_total} 个会话，显示最近 30 个")
                for s in cloud_sessions:
                    sid = s.get("id", "?")
                    source = s.get("source", "?")
                    preview = (s.get("preview", "") or sid)[:50]
                    msg_count = s.get("msg_count", 0)
                    started = fmt_ts(s.get("started_at", 0))
                    icons = {"weixin": "🟢", "cli": "🔵", "workbench": "🟣", "acp": "🟡"}
                    icon = icons.get(source, "⚪")
                    with st.expander(f"☁️ {icon} [{source}] {preview} — {msg_count}条 · {started}"):
                        c_msgs = get_cloud_messages(sid)
                        for cm in c_msgs:
                            role = cm.get("role", "")
                            content = cm.get("content", "") or ""
                            ts = fmt_ts(cm.get("timestamp", 0))
                            if role == "user":
                                st.chat_message("user").write(f"**{ts}**\n\n{content[:1000]}")
                            elif role == "assistant":
                                cleaned = clean_output(content)
                                if cleaned:
                                    with st.chat_message("assistant"):
                                        st.caption(ts)
                                        st.markdown(cleaned[:2000])
            else:
                st.caption("☁️ 云端无历史会话")
        else:
            st.warning("☁️ 云端不可达，无法获取历史会话")

# ── 技能 ──
elif st.session_state.nav_tab == "skills":
    st.markdown("### ✦ 技能管理")
    skill_scope = st.radio("范围", ["全部", "NAS", "云端"], horizontal=True, key="skill_scope", label_visibility="collapsed")
    skills = get_skills()
    search = st.text_input("搜索", placeholder="关键词...", key="skill_search", label_visibility="collapsed")
    filtered = [s for s in skills if not search or search.lower() in s["name"].lower() or search.lower() in s["description"].lower()]
    st.caption(f"{len(filtered)}/{len(skills)} 个技能")

    cloud_skills = []
    if skill_scope in ("全部", "云端") and cloud_available():
        try:
            r = subprocess.run(
                ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
                 f"{CLOUD_USER}@{CLOUD_HOST}",
                 "find /opt/data/skills -name SKILL.md 2>/dev/null | head -5"],
                capture_output=True, text=True, timeout=10
            )
            if r.stdout.strip():
                cloud_skills = r.stdout.strip().split('\n')
        except:
            pass

    if skill_scope in ("全部", "NAS"):
        for s in filtered:
            with st.expander(f"✦ {s['name']} — {s['description'][:60]}"):
                st.markdown(f"**路径:** `{s['path']}`")
                try:
                    content = Path(s["file"]).read_text()
                    st.code(content[:3000], language="markdown")
                except Exception as e:
                    st.error(str(e))

    if skill_scope in ("全部", "云端"):
        if cloud_skills:
            st.markdown(f"**☁️ 云端技能 ({len(cloud_skills)} 个)**")
            for cs in cloud_skills:
                st.markdown(f"- `{cs}`")
        else:
            st.caption("☁️ 云端技能: 未获取到")

# ── Cron ──
elif st.session_state.nav_tab == "cron":
    st.markdown("### ⏱ Cron 任务")
    cron_scope = st.radio("范围", ["全部", "NAS", "云端"], horizontal=True, key="cron_scope", label_visibility="collapsed")

    if cron_scope in ("全部", "NAS"):
        jobs = get_cron_jobs()
        sources = defaultdict(list)
        for j in jobs:
            sources[j["source"]].append(j)
        for src, src_jobs in sources.items():
            st.markdown(f"#### {src} ({len(src_jobs)})")
            for j in src_jobs:
                status = "🟢" if j["enabled"] else "🔴"
                state = j.get("state", "")
                state_tag = f" · {state}" if state and state != "active" else ""
                name = j["name"] or j["schedule"]
                schedule = j["schedule"]
                prompt = j.get("prompt", "")
                last_run = j.get("last_run_at", "")
                next_run = j.get("next_run_at", "")
                last_status = j.get("last_status", "")

                with st.expander(f"{status} {name}{state_tag}"):
                    st.markdown(f"**调度:** `{schedule}`")
                    if prompt:
                        st.markdown(f"**说明:** {prompt[:200]}")
                    if last_run:
                        st.markdown(f"**上次执行:** {last_run}")
                    if next_run:
                        st.markdown(f"**下次执行:** {next_run}")
                    if last_status:
                        st.markdown(f"**状态:** {last_status}")
                    st.markdown(f"**来源:** {src}")

    if cron_scope in ("全部", "云端") and cloud_available():
        st.markdown("#### ☁️ 云端 Cron")
        try:
            r = subprocess.run(
                ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=10",
                 f"{CLOUD_USER}@{CLOUD_HOST}", "crontab -l 2>/dev/null | head -20"],
                capture_output=True, text=True, timeout=10
            )
            if r.stdout.strip():
                st.code(r.stdout.strip(), language="bash")
            else:
                st.caption("云端无 crontab 任务")
        except:
            st.warning("云端不可达")

# ── 进程 ──
elif st.session_state.nav_tab == "procs":
    st.markdown("### 📊 进程管理")
    search = st.text_input("搜索", placeholder="过滤...", key="proc_search", label_visibility="collapsed")
    procs = get_processes()
    if search:
        procs = [p for p in procs if search.lower() in p["command"].lower()]
    st.caption(f"{len(procs)} 进程")
    if procs:
        table_data = [{"PID": p["pid"], "用户": p["user"], "CPU%": p["cpu"],
                       "内存%": p["mem"], "命令": p["command"][:80]} for p in procs[:200]]
        st.dataframe(table_data, use_container_width=True, hide_index=True, height=400)
        st.divider()
        kc1, kc2 = st.columns([1, 3])
        with kc1:
            kill_pid = st.text_input("PID", placeholder="终止PID", key="kill_pid")
        with kc2:
            if st.button("🔴 Kill", key="kill_btn", use_container_width=True) and kill_pid:
                try:
                    os.kill(int(kill_pid), 9)
                    st.success(f"已终止 {kill_pid}")
                    st.rerun()
                except Exception as e:
                    st.error(str(e))

# ── 对话界面 ──
elif st.session_state.active_sid is not None:
    sid = st.session_state.active_sid
    chat_info = None
    for c in st.session_state.open_chats:
        if c[0] == sid:
            chat_info = c
            break

    if chat_info is None:
        # 非侧边栏管理的会话（从历史会话直接查看）
        msgs = get_messages(sid)
        preview = ""
        for m in msgs:
            if m.get("role") == "user" and m.get("content"):
                preview = m["content"][:60]
                break
        if not preview:
            preview = sid[:30]
        st.markdown(f"### 💬 {preview}")
        st.caption(f"ID: `{sid}` · {len(msgs)} 条消息")
        for m in msgs:
            role = m.get("role", "")
            content = m.get("content", "") or ""
            ts = datetime.fromtimestamp(m.get("timestamp", 0)).strftime("%H:%M:%S")
            if role == "user":
                st.chat_message("user").write(f"**{ts}**\n\n{content[:2000]}")
            elif role == "assistant":
                cleaned = clean_output(content)
                if cleaned:
                    with st.chat_message("assistant"):
                        st.caption(ts)
                        st.markdown(cleaned[:3000])
        children = get_child_sessions(sid)
        if children:
            st.divider()
            st.markdown(f"🔗 子Agent ({len(children)} 个)")
            for child in children:
                cid = child["id"]
                c_msgs = get_messages(cid)
                with st.expander(f"子会话: {cid[:30]}... ({child['msg_count']}条)"):
                    for cm in c_msgs:
                        role = cm.get("role", "")
                        content = cm.get("content", "") or ""
                        if role == "user":
                            st.chat_message("user").write(content[:500])
                        elif role == "assistant":
                            cleaned = clean_output(content)
                            if cleaned:
                                st.chat_message("assistant").markdown(cleaned[:1500])
    else:
        title = chat_info[1]
        target = chat_info[2]
        model = chat_info[3]
        st.markdown(f"### 💬 {title}")
        st.caption(f"{'🖥️ NAS' if target == 'NAS' else '☁️ 云端'} · {model}")

        # ── 启动后台 Hermes 进程（如果是首次发送） ──
        pending_key = f"pending_{sid}"
        if pending_key in st.session_state and st.session_state[pending_key]:
            st.session_state.pop(pending_key)
            query = st.session_state.chat_history[sid][0]["content"]
            resume = st.session_state.real_sids.get(sid)
            if target == "云端":
                safe_q = query.replace("'", "'\\''")
                if resume:
                    ssh_cmd = f"hermes chat --resume {resume} -q '{safe_q}' -m {model} --source workbench"
                else:
                    ssh_cmd = f"hermes chat -q '{safe_q}' -m {model} --source workbench"
                proc = subprocess.Popen(
                    ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
                     f"{CLOUD_USER}@{CLOUD_HOST}", ssh_cmd],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1
                )
            else:
                env = os.environ.copy()
                env["HERMES_HOME"] = "/opt/data"
                if resume:
                    cmd = [HERMES_BIN, "chat", "--resume", resume, "-q", query, "-Q", "-m", model, "--source", "workbench"]
                else:
                    cmd = [HERMES_BIN, "chat", "-q", query, "-Q", "-m", model, "--source", "workbench"]
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, env=env, cwd="/opt/data"
                )
            st.session_state.running_procs[sid] = {
                "proc": proc, "real_sid": resume, "output": "",
                "msg_count_before": _count_messages(resume) if resume else 0,
                "target": target
            }
            st.rerun()

        # ── 显示消息（先渲染，再检查思考状态） ──
        # 用 sid 做容器 key，切换卡片时强制重建，防止旧卡片消息残留
        chat_container = st.container(key=f"chat_area_{sid}")
        with chat_container:
            for msg in st.session_state.chat_history.get(sid, []):
                role = msg["role"]
                content = msg["content"]
                if role == "user":
                    st.chat_message("user").write(content)
                elif role == "assistant":
                    st.chat_message("assistant").markdown(content)

        # ── 正在运行指示器（消息已渲染后再检查） ──
        proc_info = st.session_state.running_procs.get(sid)
        if proc_info and proc_info["proc"].poll() is None:
            st.markdown('<div class="thinking-indicator">🤖 正在思考...</div>', unsafe_allow_html=True)
            time.sleep(0.5)
            st.rerun()

        # ── 继续对话（chat_input 固定在底部） ──
        followup = st.chat_input(f"输入后续消息...", key=f"chat_input_{sid}")
        if followup and followup.strip():
            st.session_state.chat_history[sid].append({"role": "user", "content": followup})
            resume = st.session_state.real_sids.get(sid)
            if target == "云端":
                safe_q = followup.replace("'", "'\\''")
                if resume:
                    ssh_cmd = f"hermes chat --resume {resume} -q '{safe_q}' -m {model} --source workbench"
                else:
                    ssh_cmd = f"hermes chat -q '{safe_q}' -m {model} --source workbench"
                proc = subprocess.Popen(
                    ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=15",
                     f"{CLOUD_USER}@{CLOUD_HOST}", ssh_cmd],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1
                )
            else:
                env = os.environ.copy()
                env["HERMES_HOME"] = "/opt/data"
                if resume:
                    cmd = [HERMES_BIN, "chat", "--resume", resume, "-q", followup, "-Q", "-m", model, "--source", "workbench"]
                else:
                    cmd = [HERMES_BIN, "chat", "-q", followup, "-Q", "-m", model, "--source", "workbench"]
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, env=env, cwd="/opt/data"
                )
            st.session_state.running_procs[sid] = {
                "proc": proc, "real_sid": resume, "output": "",
                "msg_count_before": _count_messages(resume) if resume else 0,
                "target": target
            }
            st.rerun()

# ── 默认空状态 ──
else:
    st.markdown("### ⚡ Hermes Workbench")
    st.caption("从左侧新建对话，或浏览历史会话 / 技能 / Cron / 进程")

st.markdown('</div>', unsafe_allow_html=True)  # /main-wrap
