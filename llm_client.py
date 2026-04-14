import os
import json
import time
from openai import OpenAI
from typing import List, Dict, Any
from dotenv import load_dotenv

# 加载 .env 文件中的配置
load_dotenv()

class LLMClient:
    """
    封装 API 调用逻辑。
    得益于智谱 GLM v4 已经完全兼容 OpenAI SDK 的调用方式，
    我们只需要替换 base_url 和 api_key 即可无缝使用。
    """
    def __init__(self):
        api_key = os.environ.get("OPENAI_API_KEY")
        base_url = os.environ.get("OPENAI_BASE_URL")
        self.model = os.environ.get("OPENAI_MODEL_NAME", "glm-4")
        
        if not api_key or api_key == "your_zhipu_api_key_here":
            print("\n" + "!"*50)
            print("⚠️  警告: 请先在 .env 文件中配置你的 API_KEY！")
            print("!"*50 + "\n")
            
        self.client = OpenAI(
            api_key=api_key,
            base_url=base_url
        )

    def _trace(self, payload: Dict[str, Any]):
        trace_path = os.environ.get("EMAIL_SAGE_TRACE_PATH", "").strip()
        if not trace_path:
            return
        trace_dir = os.path.dirname(trace_path)
        if trace_dir:
            os.makedirs(trace_dir, exist_ok=True)
        safe_payload = dict(payload)
        safe_payload["ts"] = time.time()
        with open(trace_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(safe_payload, ensure_ascii=False) + "\n")

    def chat_with_tools(self, messages: List[Dict[str, Any]], tools: List[Dict[str, Any]] = None) -> Any:
        """
        发送对话请求。
        """
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1 # 设置较低的 temperature 以保证工具调用的稳定性
        }
        
        if tools and len(tools) > 0:
            kwargs["tools"] = tools
            # 智谱目前在使用工具时通常不需要显式指定 tool_choice="auto" 
            # 兼容起见，我们传 auto
            kwargs["tool_choice"] = "auto"
            
        try:
            self._trace(
                {
                    "event": "llm_request",
                    "model": self.model,
                    "message_count": len(messages),
                    "tool_count": len(tools) if tools else 0,
                }
            )
            response = self.client.chat.completions.create(**kwargs)
            msg = response.choices[0].message
            self._trace(
                {
                    "event": "llm_response",
                    "model": self.model,
                    "has_tool_calls": bool(getattr(msg, "tool_calls", None)),
                    "content_preview": (msg.content or "")[:500],
                }
            )
            return msg
        except Exception as e:
            print(f"[LLM Error] 调用 API 失败: {str(e)}")
            self._trace({"event": "llm_error", "error": str(e)})
            return None
