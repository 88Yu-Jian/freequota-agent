"""Static descriptions of the supported platforms and their free tiers.

The numbers below reflect the public free-tier documentation at the time of
writing. Providers change their quotas often, so treat the values as hints
for routing and budgeting rather than as a contract. The README links to the
official pages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class ProviderSpec:
    """Static metadata about one upstream platform."""

    name: str
    label: str
    kind: str = "llm"
    env_key: str = ""
    base_url: str = ""
    path: str = "/chat/completions"
    model: str = ""
    models: tuple[str, ...] = ()
    priority: int = 50
    daily_limit: Optional[int] = None
    rpm: Optional[int] = None
    api_style: str = "openai"
    needs_account_id: bool = False
    signup_url: str = ""
    free_notes: str = ""
    headers: dict[str, str] = field(default_factory=dict)

    def all_models(self) -> tuple[str, ...]:
        return self.models or ((self.model,) if self.model else ())


SPECS: tuple[ProviderSpec, ...] = (
    ProviderSpec(
        name="gemini",
        label="Google Gemini API",
        env_key="GEMINI_API_KEY",
        base_url="https://generativelanguage.googleapis.com/v1beta/models",
        api_style="gemini",
        model="gemini-2.0-flash",
        models=("gemini-2.0-flash", "gemini-2.5-flash", "gemini-2.5-flash-lite"),
        priority=10,
        daily_limit=1500,
        rpm=15,
        signup_url="https://aistudio.google.com/apikey",
        free_notes="AI Studio 免费层：每分钟 15 次、每天 1500 次请求，Flash 系列模型免费。",
    ),
    ProviderSpec(
        name="groq",
        label="Groq",
        env_key="GROQ_API_KEY",
        base_url="https://api.groq.com/openai/v1",
        model="llama-3.1-8b-instant",
        models=("llama-3.1-8b-instant", "llama-3.3-70b-versatile", "openai/gpt-oss-20b"),
        priority=20,
        daily_limit=14400,
        rpm=30,
        signup_url="https://console.groq.com/keys",
        free_notes="免费层：每分钟 30 次、每天 14400 次请求，推理速度极快。",
    ),
    ProviderSpec(
        name="openrouter",
        label="OpenRouter",
        env_key="OPENROUTER_API_KEY",
        base_url="https://openrouter.ai/api/v1",
        model="meta-llama/llama-3.3-70b-instruct:free",
        models=(
            "meta-llama/llama-3.3-70b-instruct:free",
            "google/gemini-2.0-flash-exp:free",
            "deepseek/deepseek-chat-v3-0324:free",
        ),
        priority=25,
        daily_limit=50,
        rpm=20,
        signup_url="https://openrouter.ai/keys",
        free_notes="免费模型以 :free 结尾，每天 50 次免费请求上限，另有每日赠送额度。",
    ),
    ProviderSpec(
        name="cerebras",
        label="Cerebras Inference",
        env_key="CEREBRAS_API_KEY",
        base_url="https://api.cerebras.ai/v1",
        model="llama3.1-8b",
        models=("llama3.1-8b", "qwen-3-32b", "gpt-oss-120b"),
        priority=30,
        daily_limit=10000,
        rpm=30,
        signup_url="https://cloud.cerebras.ai/",
        free_notes="开发者免费层：每天 100 万 token、每分钟 30 次请求。",
    ),
    ProviderSpec(
        name="mistral",
        label="Mistral AI",
        env_key="MISTRAL_API_KEY",
        base_url="https://api.mistral.ai/v1",
        model="mistral-small-latest",
        models=("mistral-small-latest", "ministral-3b-latest", "open-mistral-nemo"),
        priority=35,
        daily_limit=500000,
        rpm=60,
        signup_url="https://console.mistral.ai/api-keys",
        free_notes="实验层免费：可用小模型，速率与月度 token 由平台动态调整。",
    ),
    ProviderSpec(
        name="zhipu",
        label="智谱 GLM (BigModel)",
        env_key="ZHIPUAI_API_KEY",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        model="glm-4-flash",
        models=("glm-4-flash", "glm-4-flashx"),
        priority=15,
        daily_limit=200000,
        rpm=10,
        signup_url="https://open.bigmodel.cn/usercenter/apikeys",
        free_notes="GLM-4-Flash 免费开放；付费模型对新用户也有赠送额度。",
    ),
    ProviderSpec(
        name="dashscope",
        label="阿里云百炼 (DashScope)",
        env_key="DASHSCOPE_API_KEY",
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model="qwen-turbo",
        models=("qwen-turbo", "qwen-plus", "qwen-max"),
        priority=18,
        daily_limit=100000,
        rpm=60,
        signup_url="https://bailian.console.aliyun.com/",
        free_notes="新用户有免费 token 额度，qwen-turbo 属于低价模型。",
    ),
    ProviderSpec(
        name="ark",
        label="火山方舟 (豆包)",
        env_key="ARK_API_KEY",
        base_url="https://ark.cn-beijing.volces.com/api/v3",
        model="doubao-1-5-pro-32k",
        models=("doubao-1-5-pro-32k", "doubao-1-5-lite-32k", "doubao-pro-32k"),
        priority=22,
        daily_limit=100000,
        rpm=60,
        signup_url="https://console.volcengine.com/ark",
        free_notes="新用户赠送模型 tokens 额度，用完按量计费。",
    ),
    ProviderSpec(
        name="siliconflow",
        label="硅基流动 SiliconFlow",
        env_key="SILICONFLOW_API_KEY",
        base_url="https://api.siliconflow.cn/v1",
        model="Qwen/Qwen2.5-7B-Instruct",
        models=("Qwen/Qwen2.5-7B-Instruct", "deepseek-ai/DeepSeek-V2.5"),
        priority=40,
        daily_limit=200000,
        rpm=100,
        signup_url="https://cloud.siliconflow.cn/",
        free_notes="注册送额度，部分模型可长期免费调用。",
    ),
    ProviderSpec(
        name="huggingface",
        label="Hugging Face Inference",
        env_key="HF_TOKEN",
        base_url="https://api-inference.huggingface.co/models",
        api_style="huggingface",
        model="meta-llama/Llama-3.2-3B-Instruct",
        models=("meta-llama/Llama-3.2-3B-Instruct", "Qwen/Qwen2.5-0.5B-Instruct"),
        priority=45,
        daily_limit=1000,
        rpm=30,
        signup_url="https://huggingface.co/settings/tokens",
        free_notes="免费账号每月赠送少量算力额度，适合小模型与补位调用。",
    ),
    ProviderSpec(
        name="cloudflare",
        label="Cloudflare Workers AI",
        env_key="CLOUDFLARE_API_KEY",
        base_url="https://api.cloudflare.com/client/v4/accounts",
        api_style="cloudflare",
        model="@cf/meta/llama-3.1-8b-instruct",
        models=("@cf/meta/llama-3.1-8b-instruct", "@cf/baai/bge-large-en-v1.5"),
        priority=50,
        daily_limit=10000,
        rpm=60,
        needs_account_id=True,
        signup_url="https://dash.cloudflare.com/profile/api-tokens",
        free_notes="每天 10000 个 neuron 免费额度，边缘推理速度快。",
    ),
    ProviderSpec(
        name="ollama",
        label="Ollama (本地模型)",
        env_key="",
        base_url="http://127.0.0.1:11434/v1",
        model="qwen2.5:7b",
        models=("qwen2.5:7b", "llama3.2:3b", "gemma2:2b"),
        priority=90,
        daily_limit=None,
        rpm=None,
        signup_url="https://ollama.com/download",
        free_notes="本地运行，无限额度、不消耗云端免费额度，需自行安装 Ollama。",
    ),
    ProviderSpec(
        name="pollinations_text",
        label="Pollinations (免 Key 文本)",
        env_key="",
        base_url="https://text.pollinations.ai",
        api_style="pollinations_text",
        model="default",
        models=("default",),
        priority=95,
        daily_limit=100,
        rpm=5,
        signup_url="https://pollinations.ai/",
        free_notes="完全免 Key 的免费文本接口（GET 方式），有速率限制，适合零配置兜底。",
    ),
    ProviderSpec(
        name="pollinations",
        label="Pollinations (文生图)",
        kind="image",
        env_key="",
        base_url="https://image.pollinations.ai/prompt",
        api_style="image_url",
        model="flux",
        models=("flux", "turbo"),
        priority=10,
        daily_limit=200,
        rpm=10,
        signup_url="https://pollinations.ai/",
        free_notes="无需 Key 的免费文生图接口，有速率限制。",
    ),
)

SPECS_BY_NAME: dict[str, ProviderSpec] = {spec.name: spec for spec in SPECS}
