from agents import ProfilerAgent, RecommenderAgent
import tools
import os

class EmailSageWorkflow:
    def __init__(self):
        self.profiler = ProfilerAgent(
            name="Profiler",
            role="你是 Email Sage 系统中的用户画像专家。",
            skill_dir="./skills/profiler"
        )
        
        self.recommender = RecommenderAgent(
            name="Recommender",
            role="你是 Email Sage 系统中的论文推荐与邮件交互专家。",
            skill_dir="./skills/recommender"
        )

    def daily_startup(self):
        """模拟每天早晨系统启动时的例行工作"""
        print("\n" + "="*50)
        print("🌅 早晨 8:00 - Email Sage 系统苏醒")
        print("="*50)

        repo_dir = os.environ.get("PAPER_REPO_DIR", "./my_paper_repo")
        log_dir = os.environ.get("EMAIL_SAGE_DAILY_LOG_DIR", "./runs/daily_logs")
        daily_log_info = tools.save_daily_repo_activity_log(repo_dir=repo_dir, log_dir=log_dir)

        # 1. Profiler 去读取本地文件，决定今天的焦点
        print("\n>>> Phase 1: Profiler 分析最新动态 <<<")
        self.profiler.run(task_input=f"论文仓库路径 repo_dir={repo_dir}。系统已保存今日活动日志：\n{daily_log_info}\n\n请先扫描仓库概览，然后基于这份今日活动日志更新 profile.md 和 daily_focus.md。")
        
        # 2. Recommender 根据今天的焦点去检索并发送邮件
        print("\n>>> Phase 2: Recommender 检索与发送邮件 <<<")
        self.recommender.run(task_input="新的一天开始了。请去查看 daily_focus.md 和你的 interest_trends.md，去 arXiv 或全网搜一下相关的最新论文，然后发一封邮件给用户。")

    def handle_user_reply(self, email_reply: str):
        """模拟用户回复了邮件"""
        print("\n" + "="*50)
        print("📩 收到用户的邮件回复")
        print("="*50)
        print(f"用户说: {email_reply}")
        
        # Recommender 阅读回信，调整知识库
        print("\n>>> Phase 3: Recommender 根据回信调整兴趣模型 <<<")
        self.recommender.run(task_input=f"用户回信了：'{email_reply}'。请根据用户的反馈，调用工具更新 interest_trends.md 中的兴趣倾向。如果需要，你也可以再发一封邮件确认。")
