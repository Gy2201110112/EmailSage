import os
import json
from typing import List, Dict
from tool_registry import registry
import requests
import smtplib
import imaplib
import poplib
import email
from email.message import EmailMessage
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

from repository import PaperRepository

# ==========================================
# Profiler Agent 工具
# ==========================================

@registry.register
def read_local_activity_log(log_path: str = "./my_activity.log") -> str:
    """
    读取用户本地的日常活动日志。
    参数:
        log_path (str): 日志文件路径。
    返回:
        str: 日志内容。如果文件不存在则返回提示。
    """
    if os.path.exists(log_path):
        with open(log_path, "r", encoding="utf-8") as f:
            return f.read()
    return f"活动日志 {log_path} 为空或不存在。"

@registry.register
def scan_paper_repo_overview(repo_dir: str, exts: str = ".pdf,.txt", max_samples: int = 30) -> str:
    """
    扫描论文仓库目录（递归），输出一个可读的概览（文件数量、最近修改、样例路径）。
    参数:
        repo_dir (str): 论文仓库根目录
        exts (str): 以逗号分隔的扩展名列表，例如 \".pdf,.txt\"
        max_samples (int): 返回的样例文件数量上限
    """
    repo = PaperRepository(repo_dir)
    ext_list = [e.strip() for e in exts.split(",") if e.strip()]
    files = repo.snapshot(exts=ext_list)
    if not files:
        return f"仓库为空或未发现匹配文件。repo_dir={repo_dir}, exts={exts}"

    files_sorted = sorted(files, key=lambda m: m.mtime, reverse=True)
    recent = files_sorted[: max_samples]
    latest = files_sorted[0]

    lines: list[str] = []
    lines.append(f"# 论文仓库概览\n")
    lines.append(f"- repo_dir: {repo_dir}")
    lines.append(f"- file_count: {len(files)}")
    lines.append(f"- latest_mtime: {datetime.fromtimestamp(latest.mtime).isoformat(sep=' ', timespec='seconds')}")
    lines.append(f"- latest_file: {latest.rel_path}")
    lines.append("\n## 最近文件样例\n")
    for m in recent:
        ts = datetime.fromtimestamp(m.mtime).isoformat(sep=' ', timespec='seconds')
        lines.append(f"- {ts} | {m.size_bytes}B | {m.rel_path}")
    return "\n".join(lines)

@registry.register
def scan_paper_repo_updates(repo_dir: str, exts: str = ".pdf,.txt", max_items: int = 50) -> str:
    """
    扫描论文仓库目录（递归），返回自上次扫描以来新增/修改的文件列表，并更新扫描状态文件。
    参数:
        repo_dir (str): 论文仓库根目录
        exts (str): 以逗号分隔的扩展名列表，例如 \".pdf,.txt\"
        max_items (int): 返回的最大条数
    """
    repo = PaperRepository(repo_dir)
    ext_list = [e.strip() for e in exts.split(",") if e.strip()]
    updates = repo.check_for_updates(exts=ext_list)
    prev_ts = repo.get_prev_last_scan_ts()
    prev_ts_str = datetime.fromtimestamp(prev_ts).isoformat(sep=' ', timespec='seconds') if prev_ts else "(none)"
    if not updates:
        return f"自上次扫描以来没有新增/修改文件。prev_last_scan_ts={prev_ts_str}"

    updates_sorted = sorted(updates, key=lambda m: m.ctime, reverse=True)
    updates_sorted = updates_sorted[:max_items]
    lines: list[str] = []
    lines.append(f"# 今日/本次新增动态 (Paper Repo Updates)\n")
    lines.append(f"- repo_dir: {repo_dir}")
    lines.append(f"- prev_last_scan_ts: {prev_ts_str}")
    lines.append(f"- update_count: {len(updates)} (显示前 {len(updates_sorted)} 条)\n")
    for m in updates_sorted:
        ctime = datetime.fromtimestamp(m.ctime).isoformat(sep=' ', timespec='seconds')
        mtime = datetime.fromtimestamp(m.mtime).isoformat(sep=' ', timespec='seconds')
        lines.append(f"- created: {ctime} | modified: {mtime} | {m.size_bytes}B | {m.rel_path}")
    return "\n".join(lines)

@registry.register
def save_daily_repo_activity_log(repo_dir: str, exts: str = ".pdf,.txt", log_dir: str = "./runs/daily_logs") -> str:
    """
    将“论文仓库增量更新”保存为每日独立日志文件（Markdown）。
    该日志既可作为审计记录，也可作为 Profiler 的输入来源。
    参数:
        repo_dir (str): 论文仓库根目录
        exts (str): 以逗号分隔的扩展名列表，例如 \".pdf,.txt\"
        log_dir (str): 日志输出目录
    返回:
        str: 保存路径与日志内容摘要
    """
    os.makedirs(log_dir, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    ts = datetime.now().strftime("%H%M%S")
    file_name = f"{today}_{ts}_paper_repo_activity.md"
    out_path = os.path.join(log_dir, file_name)

    content = scan_paper_repo_updates(repo_dir=repo_dir, exts=exts)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(content)
        f.write("\n")

    return f"已写入今日活动日志: {out_path}\n\n{content[:800]}"

@registry.register
def read_text_file(file_path: str, max_chars: int = 12000) -> str:
    """
    读取本地文本文件（用于让 Agent 读取每日活动日志、配置等）。
    参数:
        file_path (str): 文件路径
        max_chars (int): 最大读取字符数（避免过长）
    """
    if not os.path.exists(file_path):
        return f"文件不存在: {file_path}"
    with open(file_path, "r", encoding="utf-8") as f:
        data = f.read()
    return data[:max_chars]

@registry.register
def read_profiler_memory(file_name: str) -> str:
    """
    读取 Profiler 的持久化 Markdown 记忆文件（跨 Agent 共享只读）。
    参数:
        file_name (str): 允许: \"profile.md\" 或 \"daily_focus.md\"
    """
    allowed = {"profile.md", "daily_focus.md"}
    if file_name not in allowed:
        raise ValueError(f"不允许读取该文件: {file_name}")
    path = os.path.join("./skills/profiler/user_profiling", file_name)
    if not os.path.exists(path):
        return ""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

# ==========================================
# Recommend Agent 检索工具
# ==========================================

@registry.register
def search_arxiv(query: str, max_results: int = 3) -> str:
    """
    使用真实 API 在 arXiv 上搜索最新论文。
    参数:
        query (str): 搜索关键词 (如 'large language models')
        max_results (int): 返回的最大论文数量
    返回:
        str: 包含标题、作者、摘要和链接的字符串格式结果。
    """
    print(f"[Tool] 正在 arXiv 检索: {query}...")
    try:
        encoded_query = urllib.parse.quote(query)
        url = f'http://export.arxiv.org/api/query?search_query=all:{encoded_query}&start=0&max_results={max_results}&sortBy=submittedDate&sortOrder=desc'
        
        response = urllib.request.urlopen(url)
        xml_data = response.read().decode('utf-8')
        
        root = ET.fromstring(xml_data)
        namespace = {'atom': 'http://www.w3.org/2005/Atom'}
        
        results = []
        for entry in root.findall('atom:entry', namespace):
            title = entry.find('atom:title', namespace).text.strip().replace('\n', ' ')
            summary = entry.find('atom:summary', namespace).text.strip().replace('\n', ' ')
            link = entry.find('atom:id', namespace).text
            authors = [author.find('atom:name', namespace).text for author in entry.findall('atom:author', namespace)]
            
            results.append(f"### {title}\n**Authors**: {', '.join(authors)}\n**Link**: {link}\n**Summary**: {summary[:300]}...\n")
            
        if not results:
            return f"未找到关于 '{query}' 的 arXiv 论文。"
            
        return "\n".join(results)
    except Exception as e:
        return f"arXiv 搜索失败: {str(e)}"

@registry.register
def duckduckgo_search(query: str, max_results: int = 3) -> str:
    """
    在 DuckDuckGo 上进行常规网页搜索。
    参数:
        query (str): 搜索关键词
    """
    print(f"[Tool] 正在 Web 检索: {query}...")
    try:
        from duckduckgo_search import DDGS
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
            
        formatted_results = []
        for r in results:
            formatted_results.append(f"Title: {r['title']}\nURL: {r['href']}\nSnippet: {r['body']}\n")
            
        return "\n".join(formatted_results) if formatted_results else "未找到相关结果。"
    except ImportError:
        raise ImportError("缺少 duckduckgo-search 库。请先执行：pip install duckduckgo-search")
    except Exception as e:
        return f"Web 搜索失败: {str(e)}"

@registry.register
def search_semantic_scholar_paper(query: str, limit: int = 3) -> str:
    """
    使用 Semantic Scholar Graph API 搜索论文（真实网络请求）。
    参数:
        query (str): 搜索关键词
        limit (int): 最大返回条数
    返回:
        str: 格式化后的搜索结果（含标题、年份、引用量、链接）。
    """
    print(f"[Tool] 正在 Semantic Scholar 检索论文: {query}...")
    url = "https://api.semanticscholar.org/graph/v1/paper/search"
    params = {
        "query": query,
        "limit": str(limit),
        "fields": "title,year,citationCount,externalIds,url,authors"
    }
    try:
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("data", []) or []
        if not items:
            return f"未找到关于 '{query}' 的 Semantic Scholar 论文。"

        lines: list[str] = []
        for p in items:
            title = (p.get("title") or "").strip()
            year = p.get("year")
            cites = p.get("citationCount")
            url_val = p.get("url") or ""
            authors = p.get("authors") or []
            author_names = ", ".join([a.get("name", "") for a in authors if isinstance(a, dict) and a.get("name")])
            lines.append(
                f"### {title}\n"
                f"**Year**: {year} | **Citations**: {cites}\n"
                f"**Authors**: {author_names}\n"
                f"**URL**: {url_val}\n"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"Semantic Scholar 搜索失败: {str(e)}"

@registry.register
def search_semantic_scholar_author(query: str, limit: int = 3) -> str:
    """
    使用 Semantic Scholar Graph API 搜索作者（真实网络请求）。
    参数:
        query (str): 作者名或关键词
        limit (int): 最大返回条数
    返回:
        str: 格式化后的作者信息（含 h-index、论文数、引用量等字段如可用）。
    """
    print(f"[Tool] 正在 Semantic Scholar 检索作者: {query}...")
    url = "https://api.semanticscholar.org/graph/v1/author/search"
    params = {
        "query": query,
        "limit": str(limit),
        "fields": "name,homepage,paperCount,citationCount,hIndex,url"
    }
    try:
        resp = requests.get(url, params=params, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("data", []) or []
        if not items:
            return f"未找到关于 '{query}' 的作者。"

        lines: list[str] = []
        for a in items:
            lines.append(
                f"### {a.get('name')}\n"
                f"**h-index**: {a.get('hIndex')} | **Papers**: {a.get('paperCount')} | **Citations**: {a.get('citationCount')}\n"
                f"**Homepage**: {a.get('homepage')}\n"
                f"**URL**: {a.get('url')}\n"
            )
        return "\n".join(lines)
    except Exception as e:
        return f"Semantic Scholar 作者搜索失败: {str(e)}"

# ==========================================
# Email 交互与记忆更新工具
# ==========================================

@registry.register
def send_email_to_user(subject: str, body: str) -> str:
    """
    模拟向用户发送一封电子邮件，将推荐内容推送到用户的收件箱。
    参数:
        subject (str): 邮件主题
        body (str): 邮件正文 (Markdown 格式)
    """
    print("\n" + "✉️ "*25)
    print(f"【Email Sage 发送了一封邮件给您】")
    print(f"主题: {subject}")
    print("-" * 50)
    print(body)
    print("✉️ "*25 + "\n")
    return "邮件发送成功，等待用户回复。"

@registry.register
def send_email_smtp(subject: str, body: str) -> str:
    """
    通过 SMTP 发送真实邮件。
    需要配置环境变量：
      EMAIL_SMTP_HOST, EMAIL_SMTP_PORT, EMAIL_SMTP_USER, EMAIL_SMTP_PASS, EMAIL_FROM, EMAIL_TO
    参数:
        subject (str): 邮件主题
        body (str): 邮件正文（Markdown 会以纯文本发送）
    """
    host = os.environ.get("EMAIL_SMTP_HOST", "").strip()
    port = int(os.environ.get("EMAIL_SMTP_PORT", "587"))
    user = os.environ.get("EMAIL_SMTP_USER", "").strip()
    password = os.environ.get("EMAIL_SMTP_PASS", "").strip()
    mail_from = os.environ.get("EMAIL_FROM", "").strip() or user
    mail_to = os.environ.get("EMAIL_TO", "").strip()

    if not host or not user or not password or not mail_to:
        return "SMTP 未配置：请设置 EMAIL_SMTP_HOST/EMAIL_SMTP_USER/EMAIL_SMTP_PASS/EMAIL_TO（或改用 send_email_to_user 在控制台查看邮件内容）"

    msg = EmailMessage()
    msg["From"] = mail_from
    msg["To"] = mail_to
    msg["Subject"] = subject
    msg.set_content(body)

    def _send_with_ssl() -> str:
        with smtplib.SMTP_SSL(host, 465, timeout=30) as server:
            server.ehlo()
            server.login(user, password)
            server.send_message(msg)
        return f"邮件已通过 SMTP(SSL:465) 发送至 {mail_to}"

    def _send_with_starttls() -> str:
        with smtplib.SMTP(host, 587, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(user, password)
            server.send_message(msg)
        return f"邮件已通过 SMTP(STARTTLS:587) 发送至 {mail_to}"

    try:
        if port == 465:
            return _send_with_ssl()
        if port == 587:
            return _send_with_starttls()
        with smtplib.SMTP(host, port, timeout=30) as server:
            server.ehlo()
            try:
                server.starttls()
                server.ehlo()
            except Exception:
                pass
            server.login(user, password)
            server.send_message(msg)
        return f"邮件已通过 SMTP({port}) 发送至 {mail_to}"
    except smtplib.SMTPServerDisconnected as e:
        if port == 587:
            try:
                return _send_with_ssl()
            except Exception as e2:
                return f"SMTP 连接被关闭（587/465 均失败）。587 错误: {str(e)} | 465 错误: {str(e2)}"
        if port == 465:
            try:
                return _send_with_starttls()
            except Exception as e2:
                return f"SMTP 连接被关闭（465/587 均失败）。465 错误: {str(e)} | 587 错误: {str(e2)}"
        return f"SMTP 连接被关闭: {str(e)}"
    except Exception as e:
        if port == 587:
            try:
                return _send_with_ssl()
            except Exception as e2:
                return f"SMTP 发送失败（587/465 均失败）。587 错误: {str(e)} | 465 错误: {str(e2)}"
        if port == 465:
            try:
                return _send_with_starttls()
            except Exception as e2:
                return f"SMTP 发送失败（465/587 均失败）。465 错误: {str(e)} | 587 错误: {str(e2)}"
        return f"SMTP 发送失败: {str(e)}"

@registry.register
def poll_latest_email_reply_imap(subject_keyword: str, mailbox: str = "INBOX") -> str:
    """
    通过 IMAP 拉取最新一封包含指定 subject 关键字的回信（用于对话闭环）。
    需要配置环境变量：
      EMAIL_IMAP_HOST, EMAIL_IMAP_USER, EMAIL_IMAP_PASS
    参数:
        subject_keyword (str): 主题关键字（用于过滤回信）
        mailbox (str): IMAP 邮箱文件夹（默认 INBOX）
    返回:
        str: 最新一封匹配邮件的纯文本内容（若无则返回空字符串）
    """
    host = os.environ.get("EMAIL_IMAP_HOST", "").strip()
    user = os.environ.get("EMAIL_IMAP_USER", "").strip()
    password = os.environ.get("EMAIL_IMAP_PASS", "").strip()
    if not host or not user or not password:
        return "IMAP 未配置：请设置 EMAIL_IMAP_HOST/EMAIL_IMAP_USER/EMAIL_IMAP_PASS"

    with imaplib.IMAP4_SSL(host) as imap:
        imap.login(user, password)
        selected = False
        select_err = ""
        candidates = [mailbox, f"\"{mailbox}\"", "INBOX", "\"INBOX\""]
        for cand in candidates:
            for readonly in (True, False):
                try:
                    typ, dat = imap.select(cand, readonly=readonly)
                    if typ == "OK":
                        selected = True
                        mailbox = cand
                        break
                    select_err = f"SELECT {cand} readonly={readonly} -> {typ} {dat}"
                except Exception as e:
                    select_err = f"SELECT {cand} readonly={readonly} exception: {e}"
            if selected:
                break

        if not selected:
            try:
                typ2, boxes = imap.list()
                if typ2 == "OK" and boxes:
                    preview = "\n".join([b.decode("utf-8", errors="replace") for b in boxes[:20]])
                    return f"IMAP 无法选择邮箱文件夹: {mailbox}\n{select_err}\n可用文件夹(前20):\n{preview}"
            except Exception:
                pass
            return f"IMAP 无法选择邮箱文件夹: {mailbox}\n{select_err}\n请确认 IMAP 已开启，且 mailbox 名称正确。"
        typ, data = imap.search(None, f'(SUBJECT "{subject_keyword}")')
        if typ != "OK":
            return ""
        ids = data[0].split()
        if not ids:
            return ""
        latest_id = ids[-1]
        typ, msg_data = imap.fetch(latest_id, "(RFC822)")
        if typ != "OK" or not msg_data or not msg_data[0]:
            return ""
        raw = msg_data[0][1]
        message = email.message_from_bytes(raw)
        payload_parts: list[str] = []
        if message.is_multipart():
            for part in message.walk():
                ctype = part.get_content_type()
                disp = str(part.get("Content-Disposition") or "")
                if ctype == "text/plain" and "attachment" not in disp:
                    charset = part.get_content_charset() or "utf-8"
                    payload_parts.append(part.get_payload(decode=True).decode(charset, errors="replace"))
        else:
            charset = message.get_content_charset() or "utf-8"
            payload_parts.append(message.get_payload(decode=True).decode(charset, errors="replace"))
        return "\n".join([p.strip() for p in payload_parts if p and p.strip()])

@registry.register
def poll_latest_email_reply_pop3(subject_keyword: str, max_messages: int = 30) -> str:
    """
    通过 POP3 拉取最新一封包含指定 subject 关键字的回信（用于对话闭环）。
    说明：POP3 协议通常不支持服务端搜索，因此会拉取最近 N 封邮件并在本地匹配 Subject。

    需要配置环境变量：
      EMAIL_POP3_HOST, EMAIL_POP3_PORT(默认995), EMAIL_POP3_USER, EMAIL_POP3_PASS

    参数:
        subject_keyword (str): 主题关键字（用于过滤回信）
        max_messages (int): 仅检查最近多少封邮件（避免拉取太多）
    返回:
        str: 最新一封匹配邮件的纯文本内容（若无则返回空字符串）
    """
    host = os.environ.get("EMAIL_POP3_HOST", "").strip()
    port = int(os.environ.get("EMAIL_POP3_PORT", "995") or 995)
    user = os.environ.get("EMAIL_POP3_USER", "").strip()
    password = os.environ.get("EMAIL_POP3_PASS", "").strip()
    if not host or not user or not password:
        return "POP3 未配置：请设置 EMAIL_POP3_HOST/EMAIL_POP3_USER/EMAIL_POP3_PASS（以及可选的 EMAIL_POP3_PORT）"

    try:
        pop = poplib.POP3_SSL(host, port, timeout=30)
        pop.user(user)
        pop.pass_(password)
        msg_count, _ = pop.stat()
        if msg_count <= 0:
            pop.quit()
            return ""

        start = max(1, msg_count - max_messages + 1)
        candidates = list(range(start, msg_count + 1))
        candidates.reverse()

        for i in candidates:
            _, lines, _ = pop.retr(i)
            raw = b"\n".join(lines)
            message = email.message_from_bytes(raw)

            subject = str(message.get("Subject") or "")
            if subject_keyword not in subject:
                continue

            payload_parts: list[str] = []
            if message.is_multipart():
                for part in message.walk():
                    ctype = part.get_content_type()
                    disp = str(part.get("Content-Disposition") or "")
                    if ctype == "text/plain" and "attachment" not in disp:
                        charset = part.get_content_charset() or "utf-8"
                        payload_parts.append(part.get_payload(decode=True).decode(charset, errors="replace"))
            else:
                charset = message.get_content_charset() or "utf-8"
                payload_parts.append(message.get_payload(decode=True).decode(charset, errors="replace"))

            pop.quit()
            return "\n".join([p.strip() for p in payload_parts if p and p.strip()])

        pop.quit()
        return ""
    except Exception as e:
        return f"POP3 拉取失败: {str(e)}"
