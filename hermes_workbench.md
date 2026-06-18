# Hermes 双机协同工作台方案 v2.2

> **版本**: v2.2 · 2026-06-18  
> **模型**: deepseek-v4-pro 深度思考版  
> **目标**: NAS + 云服务器双 Hermes，共享状态，统一工作台，微信集成

---

## 0. 架构决策记录 (ADR)

在动手之前，先说清楚**为什么这样设计**，以及**哪些方案被排除了**。

### ADR-1: 为什么是 Hub-Spoke 而不是 Peer-to-Peer？

| 对比维度 | Hub-Spoke（NAS为主） | Peer-to-Peer（对等） |
|----------|:---:|:---:|
| 数据一致性 | NAS 是唯一写入源，天然一致 | 需要分布式锁/冲突解决 |
| 故障隔离 | 云机离线 → 降级到纯 NAS | 任一离线数据都可能分裂 |
| 微信集成 | NAS 独占网关，路由分发 | 两机争抢消息响应 |
| 运维复杂度 | 单向同步，简单 | 双向同步，需要向量时钟 |
| 代码量 | ~300 行核心逻辑 | ~800 行核心逻辑 |
| **结论** | ✅ 采纳 | ❌ 过度工程化 |

**核心原则**: NAS 是**源端 (Source of Truth)**，云机是**计算节点 (Worker Node)**。所有决策、状态、持久化都在 NAS 完成。云机只做两件事：执行计算 + 返回结果。

### ADR-2: 为什么云机不用常驻 Hermes 进程？

两个原因：
1. **成本**: Hermes gateway 即使空闲也占用 ~200MB 内存 + token 心跳
2. **简洁**: 云机只需一个 `cron` + `sshd`，Hermes 按需 `ssh hermes chat -q` 启动

替代方案：云机运行一个**极简 heartbeat daemon**（Python 脚本，~50 行），每 30 秒写一次心跳文件。Workbench 通过读心跳文件判断云机在线状态。

### ADR-3: 为什么不用 MCP 而是 SSH dispatch？

Hermes v0.10.0 支持 `hermes mcp serve`，理论上 NAS 可以连接云 Hermes 作为 MCP server。但：
- MCP 要求云 Hermes 保持在 TCP 监听状态 → 常驻进程
- MCP 协议有 JSON-RPC 序列化开销
- SSH 更简单：一行命令，无需额外端口，复用已有 FRP 隧道

**结论**: MCP 适合工具暴露，不适合任务分发。SSH dispatch 更适合本场景。

---

## 1. 架构总览

```
                          微信
                           │
                    ┌──────┴──────┐
                    │  NAS Hermes │ ← Gateway (唯一微信入口)
                    │  常驻进程   │
                    │             │
                    │  ┌──────────┤
                    │  │Workbench │  Streamlit :8503
                    │  │ Dashboard│  双Agent状态+分发+日志
                    │  └──────────┤
                    │             │
                    │  本地工具:  │
                    │  terminal   │  数据库写入/文件操作
                    │  file       │  本地文件系统
                    │  memory     │  NAS 独占（不共享）
                    │             │
                    │  远程路由:  │
                    │  ssh_dispatch│  SSH → 云Hermes
                    │             │
                    └──────┬──────┘
                           │ SSH over FRP
                    ┌──────┴──────┐
                    │ 云 Hermes    │ ← Worker (按需启动)
                    │  ephemeral   │
                    │             │
                    │  ▸ rsync ←  │  Skills 从 NAS 推送
                    │  ▸ ssh query│  数据库只读访问 NAS
                    │             │
                    │  heartbeat  │  → 写心跳到 NAS
                    │  daemon     │  → 供 Workbench 监控
                    └─────────────┘
```

**角色定义**:

| 角色 | 机器 | 进程类型 | 职责 |
|------|:----:|----------|------|
| Gateway (网关) | NAS | 常驻 `hermes gateway` | 微信消息路由，轻量查询 |
| Worker (工人) | 云 | 按需 `hermes chat -q` | 计算密集型，长时间任务 |
| Monitor (监控) | 云 | 常驻 `heartbeat.py` (非Hermes) | 存活检测 ← 这是关键新增 |
| Dashboard (面板) | NAS | Streamlit 页面 | 双Agent监控+任务分发 |

---

## 2. 组件深度设计

### 2.1 心跳监控 (Heartbeat Daemon)

这是之前 v1.0 遗漏的关键设计。如果没有心跳监控，Workbench 不知道云机是否在线。

```python
#!/usr/bin/env python3
"""云机心跳守护进程 — 部署在 106.12.90.23"""
import time, os, json
from datetime import datetime

HEARTBEAT_FILE = "/tmp/hermes_heartbeat.json"

while True:
    heartbeat = {
        "timestamp": datetime.now().isoformat(),
        "hostname": os.uname().nodename,
        "uptime": open("/proc/uptime").read().split()[0],
        "load": os.getloadavg(),
        "memory": os.popen("free -m | awk '/Mem:/ {print $3, $7}'").read().strip(),
        "disk": os.popen("df -h /opt | awk 'NR==2 {print $3, $5}'").read().strip(),
    }
    with open(HEARTBEAT_FILE, "w") as f:
        json.dump(heartbeat, f)
    time.sleep(30)
```

Workbench 通过 `ssh root@106.12.90.23 cat /tmp/hermes_heartbeat.json` 获取状态。如果心跳超过 90 秒未更新 → 标记 🔴 离线。

### 2.2 SSH Dispatch Engine

```python
#!/usr/bin/env python3
"""SSH 任务分发引擎 — 部署在 NAS"""
import subprocess, shlex, time, json
from pathlib import Path

CLOUD_HOST = "root@106.12.90.23"
CLOUD_WORKDIR = "/opt/data"
TASK_LOG_DIR = Path("/opt/data/task_logs")

def dispatch_cloud(prompt: str, skills: list = None, 
                   background: bool = True, 
                   model: str = "deepseek-v4-pro",
                   provider: str = "opencode-go") -> dict:
    """
    通过 SSH 在云 Hermes 上执行任务
    
    Returns:
        {"task_id": str, "started_at": str, "background": bool}
    """
    task_id = f"cloud_{int(time.time())}"
    
    # 构建命令
    cmd_parts = ["cd", CLOUD_WORKDIR, "&&", "hermes", "chat", "-q", shlex.quote(prompt)]
    cmd_parts.extend(["-m", model, "--provider", provider])
    if skills:
        for s in skills:
            cmd_parts.extend(["-s", s])
    
    ssh_cmd = ["ssh", CLOUD_HOST, " ".join(cmd_parts)]
    
    # 日志重定向
    log_file = TASK_LOG_DIR / f"{task_id}.log"
    log_file.parent.mkdir(exist_ok=True)
    
    if background:
        with open(log_file, "w") as f:
            proc = subprocess.Popen(ssh_cmd, stdout=f, stderr=subprocess.STDOUT)
        return {
            "task_id": task_id, 
            "started_at": time.strftime("%H:%M:%S"),
            "background": True,
            "pid": proc.pid,
            "log": str(log_file)
        }
    else:
        result = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=1800)
        return {
            "task_id": task_id,
            "started_at": time.strftime("%H:%M:%S"),
            "background": False,
            "output": result.stdout,
            "error": result.stderr,
            "exit_code": result.returncode
        }

def dispatch_parallel(prompt: str, skills: list = None) -> dict:
    """
    双机并行执行同一任务 → 汇总结果
    """
    import concurrent.futures
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        # NAS 本地执行
        nas_future = executor.submit(
            lambda: subprocess.run(
                ["hermes", "chat", "-q", prompt] + 
                (["-s"] + ",".join(skills) if skills else []),
                capture_output=True, text=True, timeout=1800,
                cwd="/opt/data"
            )
        )
        # 云机远程执行
        cloud_future = executor.submit(
            dispatch_cloud, prompt, skills=skills, background=False
        )
        
        nas_result = nas_future.result()
        cloud_result = cloud_future.result()
    
    return {
        "nas": {"output": nas_result.stdout, "exit_code": nas_result.returncode},
        "cloud": cloud_result
    }
```

### 2.3 任务分流决策树

```
NAS Agent 收到微信消息
    │
    ├─ 预估 tool call ≤ 5 轮？
    │   └─ Yes → NAS 本地执行 (即时响应)
    │
    ├─ 需要本地资源 (SDK/文件/数据库写)？
    │   └─ Yes → NAS 本地执行
    │
    ├─ 预估耗时 > 5 分钟？
    │   └─ Yes → dispatch_cloud() 异步执行
    │        → NAS 回复 "已分发到云机，完成后通知"
    │        → 云 Hermes 完成后，SSH 回写结果文件
    │        → NAS cron 检查结果文件 → 微信通知用户
    │
    ├─ 可并行拆分的任务？
    │   └─ Yes → dispatch_parallel()
    │        → NAS 做一部分，云机做另一部分
    │        → 汇总后回复
    │
    └─ 默认 → NAS 本地执行 (兜底)
```

### 2.4 故障降级策略

```python
def dispatch_with_fallback(prompt, skills=None):
    """带故障降级的任务分发"""
    if is_cloud_reachable():  # 检查心跳
        try:
            return dispatch_cloud(prompt, skills)
        except (subprocess.TimeoutExpired, ConnectionError):
            logger.warning("云机不可达，降级到 NAS 本地执行")
    
    # 降级: NAS 本地执行
    return subprocess.run(
        ["hermes", "chat", "-q", prompt] + 
        (["-s", ",".join(skills)] if skills else []),
        capture_output=True, text=True, timeout=3600,
        cwd="/opt/data"
    )
```

---

## 3. 状态同步机制 (增强版)

### 3.1 一致性模型

```
      NAS (Source of Truth)            Cloud (Mirror)
      ─────────────────────            ─────────────
      
Skills:  [git push] → [rsync push] ──→ 即时同步 (<1s)
         每次 commit 后 hook 触发          事件驱动，零轮询
         云机自主 skill 不受影响            每小时 cron 兜底
         
Data:    [本地读写]                        [SSH 远程查询]
         2.4GB DB 不同步                   只读访问 NAS
```

### 3.2 Skills 同步：事件驱动 rsync 直推

NAS post-commit hook 在每次 git commit 后自动 rsync 直推云机，延迟 <1 秒。

```bash
# NAS: /opt/data/skills/.git/hooks/post-commit
#!/bin/bash
# 1. Push 到本地 bare repo（版本控制）
git push origin main
# 2. rsync 直推云机（事件驱动，不带 --delete 保留云机自主 skill）
rsync -avz --exclude='.git' \
    /opt/data/skills/ \
    root@106.12.90.23:/opt/hermes/skills/
```

**关键设计**：
- 不带 `--delete`：云机自己装的 NAS 没有的 skill 不会被冲走
- 排除 `.git`：不覆盖云机的 git 仓库
- 云机 cron `0 * * * *` 每小时兜底，防止 hook 推送失败


---

## 4. Workbench UI (增强版 v2)

### 4.1 新增页面

| 面板 | v1.0 | v2.0 增强 |
|------|:---:|------|
| Agent 状态 | 在线/离线 | 在线/离线 + 过去24h任务统计 + 心跳图 |
| 任务分发 | 纯文本框 | 模板库 + 历史记录 + 预估耗时 |
| 会话浏览 | 列表 | 跨Agent搜索 + 标签云 + 时间线 |
| 日志 | 文本tail | 彩色高亮 + 过滤器 + 导出 |
| **新增** 崩溃恢复 | - | 一键盘点到NAS + 任务队列清空 |
| **新增** 同步状态 | - | Skills版本对比 + 强制同步 |

### 4.2 崩溃恢复一键操作

```
┌──── 紧急操作 ──────────────────┐
│                                │
│  [⚡ 全部回切到 NAS]            │
│  停止所有云机任务               │
│  将任务队列迁移到 NAS 本地      │
│  微信通知用户 "云机已断连"      │
│                                │
│  [🔄 重连云机]                 │
│  测试 SSH 连接                  │
│  重新同步 Skills               │
│  恢复云机心跳                   │
│                                │
│  [🗑 清空任务队列]              │
│  放弃所有排队中的云机任务       │
│  保留已完成的任务日志            │
└────────────────────────────────┘
```

---

### 4.3 Workbench 已知问题修复记录

#### 修复1：切换卡片时旧消息残留 (2026-06-18)

**症状**：从卡片A切换到正在思考的卡片B，卡片A的部分对话内容显示在卡片B中。等B思考完毕，旧内容消失。

**根因**：`st.chat_message` 和 `st.chat_input` 没有唯一 key，Streamlit widget diffing 跨卡片复用同一实例。

**修复**：
```python
# 聊天区域用 sid 做容器 key，切换卡片时强制重建
chat_container = st.container(key=f"chat_area_{sid}")
with chat_container:
    for msg in st.session_state.chat_history.get(sid, []):
        ...

# 输入框用 sid 做 key
followup = st.chat_input("输入后续消息...", key=f"chat_input_{sid}")
```

#### 修复2：重启后丢失 assistant 回复 (2026-06-18)

**症状**：Workbench 崩溃重启后，崩溃前 Hermes 已完成但未读取的回复丢失。

**根因**：`running_procs` 在内存中，重启后消失。Hermes 进程可能已把回复写入 state.db，但没人去读。

**修复**：初始化时遍历所有 `open_chats`，对有 `real_sid` 的卡片去 state.db 查最新 assistant 消息补回：
```python
for cid, _, target, _ in st.session_state.open_chats:
    real_sid = st.session_state.real_sids.get(cid)
    if not real_sid:
        continue
    content = _read_last_assistant(real_sid) if target == "NAS" else _read_last_assistant_cloud(real_sid)
    if content:
        existing = st.session_state.chat_history.get(cid, [])
        has_it = any(m.get("role") == "assistant" and m.get("content") == content for m in existing)
        if not has_it:
            existing.append({"role": "assistant", "content": content})
            st.session_state.chat_history[cid] = existing
            st.session_state.unread.add(cid)
            save_persist()
```

#### 修复3：Cron 任务不显示 + 卡片无说明 (2026-06-18)

**症状**：Cron 页面只显示 crontab 和 cron.d 的系统任务，Hermes Cron (jobs.json) 的任务一个都不显示。卡片标题是原始命令文本，没有任务名称和说明。

**根因**：`jobs.json` 结构是 `{"jobs": [...]}`，但代码直接遍历整个 JSON 对象，没取 `data["jobs"]`。crontab/cron.d 的展示也只显示命令原文。

**修复**：
```python
# 1. 正确解析 jobs.json 结构
data = json.loads(CRON_JOBS_JSON.read_text())
job_list = data.get("jobs", data if isinstance(data, list) else [])
for j in job_list:
    schedule = j.get("schedule_display", "") or j.get("schedule", "")
    if isinstance(schedule, dict):
        schedule = schedule.get("display", schedule.get("expr", ""))
    jobs.append({
        "name": j.get("name", ""),
        "prompt": j.get("prompt", ""),
        "schedule": schedule,
        "state": j.get("state", "unknown"),
        "last_run_at": j.get("last_run_at", ""),
        "next_run_at": j.get("next_run_at", ""),
        "last_status": j.get("last_status", ""),
        "source": "Hermes Cron",
    })

# 2. 卡片展示优化：标题显示任务名称，展开后显示调度/说明/执行时间/状态
with st.expander(f"{status} {name}{state_tag}"):
    st.markdown(f"**调度:** `{schedule}`")
    if prompt:
        st.markdown(f"**说明:** {prompt[:200]}")
    if last_run:
        st.markdown(f"**上次执行:** {last_run}")
    if next_run:
        st.markdown(f"**下次执行:** {next_run}")
```

**额外**：`@st.cache_data(ttl=30, version=2)` 加版本号强制刷新缓存，避免旧函数缓存残留。

---

## 5. 安全加固

### 5.1 SSH 免密 + 密钥隔离

```bash
# NAS 端生成专用密钥对
ssh-keygen -t ed25519 -f ~/.ssh/hermes_cloud -N "" -C "hermes-nas-to-cloud"

# 云机端授权（仅允许执行特定命令）
# /root/.ssh/authorized_keys:
command="hermes chat -q *",no-port-forwarding,no-X11-forwarding,no-agent-forwarding,no-pty ssh-ed25519 AAAAC3... hermes-nas-to-cloud
```

**关键**: 用 `command=` 限制 SSH 只能执行 Hermes 命令，防止入侵后横向移动。

### 5.2 凭证管理

| 凭证 | NAS | 云机 |
|------|:---:|:---:|
| DeepSeek API Key | sk-6bf...521e | 复用同一 Key (余额共享) |
| OpenCode Go Key | sk-LJr...oz9s | 复用同一 Key |
| SSH 私钥 | ~/.ssh/hermes_cloud | 不存私钥，只有公钥 |
| 微信 Token | NAS 独占 | 不存 |

### 5.3 网络层

```
云机 (106.12.90.23)
  ├─ SSH :22 (仅接受 NAS IP 的 FRP 转发)
  ├─ FRP :7000 (token=frp_nas_2026)
  └─ 其他端口: iptables DROP all

NAS (内网)
  ├─ FRP :25601 → Streamlit (对外)
  └─ SSH :22 → 内网 only
```

---

## 6. 实施清单

### Phase 1: 云机基础部署 (~20 min)

```bash
# === 在云机执行 ===

# 1. 安装 Hermes
curl -fsSL https://raw.githubusercontent.com/NousResearch/hermes-agent/main/scripts/install.sh | bash

# 2. 创建云机 Profile
hermes profile create cloud --clone-from default

# 3. 配置 API key (直接编辑，不拷贝整个 config.yaml 避免冲突)
hermes config set model.api_key sk-6bf...521e --profile cloud
hermes config set model.provider deepseek --profile cloud
hermes config set model.default deepseek-v4-pro --profile cloud
# 关键: 禁用微信 gateway
hermes config set gateway.enabled false --profile cloud

# 4. 部署心跳 daemon
cat > /opt/heartbeat.py << 'HEARTBEAT'
#!/usr/bin/env python3
import time, os, json
from datetime import datetime
while True:
    heartbeat = {
        "ts": datetime.now().isoformat(),
        "up": float(open("/proc/uptime").read().split()[0]),
        "load": list(os.getloadavg()),
        "mem": os.popen("free -m | awk '/Mem:/{printf \"%s/%s\",$3,$2}'").read().strip(),
    }
    with open("/tmp/hermes_heartbeat.json", "w") as f:
        json.dump(heartbeat, f)
    time.sleep(30)
HEARTBEAT
nohup python3 /opt/heartbeat.py > /dev/null 2>&1 &

# 5. 测试
hermes --profile cloud chat -q "echo OK"
```

### Phase 2: 共享状态 (~10 min)

```bash
# === Skills: Git 同步 ===
# 在 NAS 上初始化 Git repo
cd /opt/data/skills
git init && git add -A && git commit -m "initial skills sync"
git remote add origin git@github.com:YOUR_USER/hermes-skills.git
git push -u origin main

# 在云机上 clone
cd /opt/hermes/skills
git clone git@github.com:YOUR_USER/hermes-skills.git .
# 设置 cron pull
echo "0 * * * * /opt/scripts/sync_skills.sh" | crontab -

```

### Phase 3: SSH 分发引擎 (~30 min)

```bash
# 在 NAS 上创建 dispatch 模块
cat > /opt/data/scripts/hermes_dispatch.py << 'DISPATCH'
# (上面的 dispatch_cloud + dispatch_parallel 代码)
DISPATCH

# 测试
python3 /opt/data/scripts/hermes_dispatch.py
```

### Phase 4: Workbench UI (~2 h)

- 文件: `/opt/data/fund-advisor-system/app/pages/workbench.py`
- 复用已有 Streamlit 基础设施
- 核心组件: `streamlit` columns + `subprocess` SSH 轮询

### Phase 5: 增强 NAS Agent (~1 h)

- 修改 NAS Agent 的 system prompt：告知云 Worker 存在
- 增加分流决策逻辑：`if task_complexity > 5: dispatch_cloud()`
- 在 `star_ring_system.md` 中加入 `cloud_dispatch` 工具

---

## 7. 日常运维 Runbook

### 云机掉线
```bash
# 1. 检查心跳
ssh root@106.12.90.23 cat /tmp/hermes_heartbeat.json

# 2. 如果 SSH 不通，检查 FRP
ssh root@106.12.90.23 -p 7000  # 通过 FRP 端口

# 3. 重启云 Hermes
ssh root@106.12.90.23 'pkill -f heartbeat; nohup python3 /opt/heartbeat.py &'

# 4. 如果彻底不可达 → Workbench 一键 "全部回切到 NAS"
```

### 强制同步
```bash
# NAS → 云 全量同步
ssh root@106.12.90.23 << 'SYNC'
cd /opt/hermes/skills && git pull
echo "同步完成: $(date)"
SYNC
```

### 查看云机任务日志
```bash
# 列出最近任务
ssh root@106.12.90.23 'ls -lt /opt/data/task_logs/ | head -10'

# 查看特定任务
ssh root@106.12.90.23 'cat /opt/data/task_logs/cloud_1718xxx.log'
```

---

## 8. 成本估算

| 资源 | NAS现有 | 云机新增 | 说明 |
|------|:---:|:---:|------|
| DeepSeek Token | 已有 | 共享同一 Key | 云机执行的任务消耗从同一余额扣除 |
| 内存 | - | ~200MB (按需) | 云 Hermes 仅在执行时占用 |
| CPU | - | 按需 | 百度 BCC 基础配置够用 |
| 磁盘 | - | ~500MB | Hermes 安装 + 少量缓存 |
| FRP 带宽 | 已有 | 复用 | 任务分发走 FRP 已建立的隧道 |

**边际成本**: 几乎为零。云机 Hermes 是按需启动的 `hermes chat -q`，不常驻。

---

## 9. 未解决的开放问题

| 问题 | 状态 | 计划 |
|------|:---:|------|
| 云 Hermes 结果如何回传给微信？ | 待定 | 方案A: 写结果文件 → NAS cron 检查 → 微信通知。方案B: 云机直接调用 NAS 的 send_message API |
| Skill patch 冲突 | 需要流程 | 约定：只在 NAS 上创建/patch skill，云机只读 |
| Hermes 版本升级 | 需文档 | 两个实例需保持同版本。GitHub release 同步升级 |

---

## 10. 关键命令速查

```bash
# === 云机部署 ===
ssh root@106.12.90.23 "curl -fsSL https://raw... | bash"
scp ./config_cloud.yaml root@106.12.90.23:~/.hermes/config.yaml

# === 测试连通 ===
ssh root@106.12.90.23 "hermes --profile cloud chat -q 'ping'"

# === 分发任务 ===
ssh root@106.12.90.23 "cd /opt/data && hermes --profile cloud chat -q '分析 fund_advisor.db 中评分最高的10只基金'"

# === 查看心跳 ===
ssh root@106.12.90.23 "cat /tmp/hermes_heartbeat.json | python3 -m json.tool"


# === 清理云机任务 ===
ssh root@106.12.90.23 "pkill -f 'hermes chat'; rm -f /opt/data/task_logs/*.log"
```

---

## 11. 子 Agent 监控面板（新增 v2.1）

`delegate_task` 创建的每个子 Agent 都是独立 Session（SQLite），Workbench 每 2 秒轮询其 DB 即可实现近实时监控。

每个子 Agent 渲染为一张卡片：
- 进度条：已完成 tool call / 总 tool call
- 实时输出流：最新 5 条日志（tool call 名称、输出摘要、错误/重试）
- 操作按钮：暂停、终止、复制日志、打开完整会话

云机子 Agent 通过 `ssh sqlite3 session.db` 远程查询。支持双栏布局：左 NAS 子 Agent、右 Cloud 子 Agent。

---

## 12. 多 API Key 支持（新增 v2.1）

Hermes Profile 机制天然支持。NAS 保持 `--profile default` (opencode-go)，云机使用 `--profile cloud`（独立 API Key/Provider）。

```bash
# 云机部署
hermes profile create cloud
hermes config set model.api_key sk-NEW_KEY --profile cloud
hermes config set model.provider deepseek --profile cloud

# SSH 分发时自动使用
ssh root@106.12.90.23 "hermes --profile cloud chat -q '...'"
```

Workbench 可展示两个 Agent 各自使用的模型/Provider/Key，支持成本优化策略：双 Key 分流、按任务分配模型、云机优先承担重活。


---

## 13. 代码共享 (GitHub)

### 仓库结构

```
hermes-dual-agent/
├── README.md                    # 项目说明
├── hermes_workbench.md          # 本文档（架构设计）
├── workbench-streamlit/         # Workbench Streamlit 面板
│   ├── app.py                   # 主应用
│   ├── keepalive.sh             # 保活脚本
│   └── requirements.txt         # Python 依赖
├── scripts/                     # 运维脚本
│   ├── hermes_dispatch.py       # SSH 任务分发引擎
│   └── sync_skills.sh           # 技能同步（云机兜底）
├── frp/                         # FRP 配置
│   └── frpc.toml                # NAS 端 FRP 客户端配置
└── skills/                      # 自定义技能
    └── .git/hooks/post-commit   # 技能同步 hook
```

### 共享方式

```bash
# 接收方
git clone https://github.com/YOUR_USER/hermes-dual-agent.git
cd hermes-dual-agent

# 1. 安装 Workbench
cd workbench-streamlit
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. 复制技能同步 hook
cp skills/.git/hooks/post-commit /opt/data/skills/.git/hooks/
chmod +x /opt/data/skills/.git/hooks/post-commit

# 3. 配置 FRP（修改 serverAddr 为自己的云服务器 IP）
cp frp/frpc.toml /opt/data/frp/frpc.toml
# 编辑 frpc.toml 中的 serverAddr

# 4. 启动 Workbench
cd workbench-streamlit
nohup .venv/bin/streamlit run app.py --server.port 25610 --server.address 0.0.0.0 --server.headless true &
```

### 注意事项

- API Key 等敏感信息**不入库**，通过 `.env` 或 `config.yaml` 单独配置
- `frpc.toml` 中的 `serverAddr` 和 `auth.token` 需替换为自己的
- 云机端部署参考 Phase 1 实施清单
