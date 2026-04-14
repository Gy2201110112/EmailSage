from typing import List, Dict, Any
import json
from skill_manager import SkillManager
from tool_registry import registry
from llm_client import LLMClient

class BaseAgent:
    def __init__(self, name: str, role: str, skill_dir: str):
        self.name = name
        self.role = role
        self.skill_manager = SkillManager(skill_dir)
        self.llm = LLMClient()
        
        # 保留可控的知识库更新工具 (修改 Markdown 记忆)
        def update_skill_memory(skill_name: str, filename: str, content: str) -> str:
            """核心工具：当你需要更新用户的画像、记录活动日志、或者修改兴趣趋势时，调用此工具覆写对应的 Markdown 文件。"""
            success = self.skill_manager.write_memory_file(skill_name, filename, content)
            return f"知识库 {filename} 更新成功！"
            
        unique_memory_updater = f"update_memory_for_{self.name.lower()}"
        update_skill_memory.__name__ = unique_memory_updater
        registry.register(update_skill_memory)
        self.memory_updater_name = unique_memory_updater

    def get_available_tools(self) -> List[str]:
        tools = set([self.memory_updater_name])
        for skill_data in self.skill_manager.get_all_skills().values():
            tools.update(skill_data.get("bound_tools", []))
        return list(tools)

    def _build_system_prompt(self) -> str:
        prompt = f"{self.role}\n\n你的技能库结构遵循 [Skill = Prompt + Code (Tools) + Markdown (Memory)] 的受控范式。\n你拥有的技能如下：\n"
        current_skills = self.skill_manager.get_all_skills()
        for skill_name, data in current_skills.items():
            prompt += f"\n- 技能模块: [{skill_name}]\n  技能 Prompt: {data.get('prompt', data.get('description', ''))}\n  你的记忆文件内容:\n"
            for m_file, m_content in data.get('memory_content', {}).items():
                prompt += f"    [{m_file}]:\n{m_content}\n"
        
        prompt += "\n\n请仔细阅读上述技能 Prompt 和知识库内容。你只能使用我为你提供的已知工具完成任务，不要试图自己编写代码或假设不存在的工具。"
        return prompt

    def run(self, task_input: Any) -> str:
        print(f"\n[{self.name}] 🤖 开始思考与执行...")
        
        system_prompt = self._build_system_prompt()
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"当前任务/输入: {task_input}"}
        ]
        
        available_tools = self.get_available_tools()
        tool_schemas = registry.get_tool_schemas(available_tools)
        
        max_steps = 10
        step = 0
        
        while step < max_steps:
            step += 1
            print(f"\n[{self.name}] 🧠 思考中 (Step {step})...")
            
            response_msg = self.llm.chat_with_tools(messages, tool_schemas)
            
            if not response_msg:
                return "LLM 调用失败。"

            messages.append(response_msg)
            
            if response_msg.tool_calls:
                for tool_call in response_msg.tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        args = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        args = {}
                        
                    print(f"[{self.name}] 🛠️ 决定调用受控工具: \n  名称: {tool_name}\n  参数: {json.dumps(args, ensure_ascii=False, indent=2)}")
                    
                    result = registry.execute(tool_name, **args)
                    
                    print(f"[{self.name}] 📥 工具返回结果: {str(result)[:150]}...")
                    
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_name,
                        "content": str(result)
                    })
                continue
                
            else:
                final_answer = response_msg.content
                print(f"[{self.name}] ✅ 任务完成。")
                return final_answer
                
        return "达到最大思考步数，被迫终止。"

class ProfilerAgent(BaseAgent):
    pass

class RecommenderAgent(BaseAgent):
    pass
