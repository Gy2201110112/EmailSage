import os
import json
from typing import Dict, Any

class SkillManager:
    """
    管理 Agent 的技能库。
    现在，每个 Skill 是一个独立的文件夹，包含:
    - config.json (描述该技能和绑定的工具)
    - 若干个 .md 文件 (用于记录该技能相关的持久化知识、状态或规则)
    """
    def __init__(self, skill_dir: str):
        self.skill_dir = skill_dir
        if not os.path.exists(self.skill_dir):
            os.makedirs(self.skill_dir)
            
    def get_skill_config(self, skill_name: str) -> Dict[str, Any]:
        """读取指定技能的 config.json"""
        config_path = os.path.join(self.skill_dir, skill_name, "config.json")
        if os.path.exists(config_path):
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"description": "", "bound_tools": [], "memory_files": []}

    def update_skill_config(self, skill_name: str, config_data: Dict[str, Any]) -> bool:
        config_path = os.path.join(self.skill_dir, skill_name, "config.json")
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        return True

    def read_memory_file(self, skill_name: str, filename: str) -> str:
        """读取技能目录下的 Markdown 记忆/规则文件"""
        filepath = os.path.join(self.skill_dir, skill_name, filename)
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        return f"[File {filename} is empty or not found]"

    def write_memory_file(self, skill_name: str, filename: str, content: str) -> bool:
        """覆写技能目录下的 Markdown 记忆/规则文件"""
        filepath = os.path.join(self.skill_dir, skill_name, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[*] 技能附属文件更新成功: {filepath}")
        return True

    def get_all_skills(self) -> Dict[str, Dict[str, Any]]:
        """获取该 Agent 的所有技能及其完整的配置与状态"""
        skills = {}
        for folder_name in os.listdir(self.skill_dir):
            folder_path = os.path.join(self.skill_dir, folder_name)
            if os.path.isdir(folder_path):
                config = self.get_skill_config(folder_name)
                # 顺便把关联的 Markdown 文件的内容也读取出来
                memories = {}
                for m_file in config.get("memory_files", []):
                    memories[m_file] = self.read_memory_file(folder_name, m_file)
                config["memory_content"] = memories
                skills[folder_name] = config
        return skills
