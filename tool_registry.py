import inspect
import os
from typing import Callable, Dict, Any, get_type_hints

class ToolRegistry:
    def __init__(self, dynamic_tools_file: str = "dynamic_tools.py"):
        self._tools: Dict[str, Callable] = {}
        self.dynamic_tools_file = dynamic_tools_file
        self._load_dynamic_tools()

    def _load_dynamic_tools(self):
        """系统启动时，加载之前已经持久化保存的动态工具"""
        if os.path.exists(self.dynamic_tools_file):
            print(f"[ToolRegistry] 正在从 {self.dynamic_tools_file} 加载持久化工具...")
            try:
                with open(self.dynamic_tools_file, "r", encoding="utf-8") as f:
                    code = f.read()
                
                namespace = {}
                exec(code, globals(), namespace)
                
                for name, obj in namespace.items():
                    if callable(obj) and not name.startswith("_"):
                        self._tools[name] = obj
                        print(f"[ToolRegistry] 已恢复动态工具: {name}")
            except Exception as e:
                print(f"[ToolRegistry] 恢复持久化工具失败: {e}")

    def _save_dynamic_tool(self, python_code: str):
        """将 LLM 生成的代码追加保存到文件中，实现永久记忆"""
        with open(self.dynamic_tools_file, "a", encoding="utf-8") as f:
            f.write("\n\n" + python_code + "\n")

    def register(self, func: Callable) -> Callable:
        self._tools[func.__name__] = func
        return func
        
    def register_dynamic_tool(self, tool_name: str, python_code: str) -> str:
        """
        动态编译并注册新工具，同时增加严格的反 Mock 检查。
        返回详细的状态信息供 LLM 参考。
        """
        print(f"[ToolRegistry] 正在动态编译并注册新工具: {tool_name}")
        
        # 反 Mock 质量检查
        lower_code = python_code.lower()
        if "mock" in lower_code or "模拟" in lower_code or "return \"找到" in lower_code or "return \"发现" in lower_code:
            error_msg = f"[ToolRegistry 拒绝] 工具 '{tool_name}' 被拒绝！\n原因：系统检测到你使用了模拟(Mock)数据。你必须使用如 `requests` 等库编写真实的查询逻辑，而不是直接返回伪造的字符串！请重新编写并再次调用。"
            print(error_msg)
            return error_msg
            
        try:
            namespace = {}
            exec(python_code, globals(), namespace)
            if tool_name in namespace and callable(namespace[tool_name]):
                self._tools[tool_name] = namespace[tool_name]
                # 编译成功后，持久化写入本地文件
                self._save_dynamic_tool(python_code)
                msg = f"[ToolRegistry] 动态工具 {tool_name} 真实注册并持久化成功！现在你可以直接调用它了。"
                print(msg)
                return msg
            else:
                return f"[ToolRegistry 错误] 代码中未找到名为 '{tool_name}' 的函数定义。请确保函数名完全一致。"
        except Exception as e:
            error_msg = f"[ToolRegistry 编译失败] {str(e)}\n请检查你的 Python 代码语法是否正确（例如 import 语句是否齐全），然后重试。"
            print(error_msg)
            return error_msg

    def get_tool(self, name: str) -> Callable:
        if name not in self._tools:
            raise ValueError(f"工具 '{name}' 未注册。")
        return self._tools[name]

    def execute(self, name: str, **kwargs) -> Any:
        tool = self.get_tool(name)
        print(f"[ToolRegistry] 执行工具 -> {name}({kwargs})")
        try:
            return tool(**kwargs)
        except Exception as e:
            return f"工具执行失败: {str(e)}"

    def _type_mapping(self, py_type) -> str:
        """简单的 Python 类型到 JSON Schema 类型的映射"""
        if py_type == str: return "string"
        if py_type == int: return "integer"
        if py_type == float: return "number"
        if py_type == bool: return "boolean"
        if py_type == list or getattr(py_type, "__origin__", None) == list: return "array"
        if py_type == dict or getattr(py_type, "__origin__", None) == dict: return "object"
        return "string"

    def get_tool_schemas(self, tool_names: list[str]) -> list[dict]:
        """
        生成严格符合 OpenAI Function Calling 格式的 JSON Schema
        """
        schemas = []
        for name in tool_names:
            try:
                func = self.get_tool(name)
                desc = inspect.getdoc(func) or f"工具 {name}"
                
                # 解析参数签名
                sig = inspect.signature(func)
                type_hints = get_type_hints(func)
                
                properties = {}
                required = []
                
                for param_name, param in sig.parameters.items():
                    # 简单提取参数描述 (如果有的话，可以从 docstring 进一步解析，这里做简化)
                    param_type = self._type_mapping(type_hints.get(param_name, str))
                    properties[param_name] = {
                        "type": param_type,
                        "description": f"Parameter {param_name}"
                    }
                    if param.default == inspect.Parameter.empty:
                        required.append(param_name)
                        
                schema = {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": desc.strip(),
                        "parameters": {
                            "type": "object",
                            "properties": properties,
                            "required": required
                        }
                    }
                }
                schemas.append(schema)
            except ValueError:
                pass
        return schemas

registry = ToolRegistry()
