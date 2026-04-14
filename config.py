import os
from dataclasses import dataclass

@dataclass
class ResearchConfig:
    # 搜索的主题或关键词
    query: str = "large language models"
    
    # 最大检索数量
    max_results: int = 5
    
    # 下载目录
    download_dir: str = "./papers"
    
    def __post_init__(self):
        # 确保下载目录存在
        if not os.path.exists(self.download_dir):
            os.makedirs(self.download_dir)
