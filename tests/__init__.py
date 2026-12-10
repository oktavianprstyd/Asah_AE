"""Test package guard.

`ai_service.main` loads `.env` at import time. Without this guard the real
DeepSeek/Gemini keys and LLM_PROVIDER would leak into unit tests and trigger
live API calls. Individual tests still override these values with patch.dict
when they need to.
"""

import os


os.environ["DEEPSEEK_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["LLM_PROVIDER"] = ""
