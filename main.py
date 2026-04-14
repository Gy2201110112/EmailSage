import time
import os
from workflow import EmailSageWorkflow

def main():
    print("="*60)
    print("🚀 启动 [Email Sage] 模式")
    print("="*60)
        
    workflow = EmailSageWorkflow()
    
    # 阶段 1：每天早晨例行公事 (Profiler 分析 -> Recommender 搜索并发送邮件)
    workflow.daily_startup()
    
    # 阶段 2：模拟用户收到邮件后，给系统回了一封邮件
    time.sleep(2)
    user_reply = "谢谢你的推荐，这几篇论文看起来不错。以后你可以多关注一下如何在生产环境中监控和测试这些 Agent，我对 evaluation metric 很感兴趣。"
    workflow.handle_user_reply(user_reply)
    
    print("\n" + "="*60)
    print("🎉 演示结束。你可以查看以下被更新的文件：")
    print("1. skills/profiler/user_profiling/daily_focus.md")
    print("2. skills/recommender/paper_discovery/interest_trends.md")

if __name__ == "__main__":
    main()
