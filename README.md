# freequota-agent

> 一个只使用各平台**免费额度**的个人 Agent：自动选平台、用完自动换、每天用量本地记账。

[English](README_EN.md) · 许可证 MIT · 零第三方依赖 · Python 3.9+

---

## 在线体验

👉 **https://lez33mzv6b1zj.space.mcode.cn** —— 打开即用，零安装。

- 天气 / 翻译 / 搜索 / 画图 / 计算：**免 Key 可用，0 token**；
- 自由问答：免 Key 文本通道（Pollinations）对浏览器请求启用了人机校验，会返回 403，
  在页面右上角填一个自己的平台 Key 即可（走的仍是该平台免费额度，Key 只存在你浏览器本地）。

想让朋友直接用，把这个链接转发过去就行；命令行版则是**一个 Key 都不用填**也能直接问答。

## 这是什么

大多数"个人 Agent"教程都要你自己申请一堆付费 API Key。freequota-agent 反过来做：
它把 **Gemini / Groq / OpenRouter / 智谱 / 火山方舟 / 云雀 / 本地 Ollama** 等平台公开的免费额度
统一接进一个路由层，你填**一个或多个**平台的 Key 就能用起来：所有就绪平台会一起进入路由池，
按顺序依次尝试，谁先报错或额度用尽就自动切到下一家，
并且把每天消耗的额度记在本地，随时可查。

它同时内置了一批**完全不需要 Key、不消耗任何 LLM 额度**的工具（天气、翻译、搜索、文生图、
时间、计算），这类请求连模型都不会调用。

## 三个设计目标

1. **不花钱**：只走免费层，额度用尽就熔断，不偷偷回落到付费。
2. **不折腾**：一个 `.env`、一个命令，无需 Docker、无需向量库、无需编排框架。
3. **看得见**：本地记录每个平台今天用了多少次、剩多少，`fqa quota` 一眼看清。

## 支持的平台与免费额度

额度信息来自各平台公开文档，会随时调整，以官方页面为准（README 里附了申请入口）。

| 平台 | 模型示例 | 免费额度 | 是否需要 Key |
| --- | --- | --- | --- |
| Google Gemini | gemini-2.0-flash | 15 次/分，1500 次/天 | 需要 |
| Groq | llama-3.1-8b-instant | 30 次/分，14400 次/天 | 需要 |
| OpenRouter | 任意 `*:free` 模型 | 20 次/分，50 次/天（免费模型） | 需要 |
| Cerebras | llama3.1-8b | 100 万 token/天，30 次/分 | 需要 |
| Mistral | mistral-small-latest | 实验层，小模型免费 | 需要 |
| 智谱 GLM | glm-4-flash | Flash 模型免费开放 | 需要 |
| 阿里云百炼 | qwen-turbo | 新用户赠送 token 额度 | 需要 |
| 火山方舟 | doubao-1-5-pro-32k | 新用户赠送 token 额度 | 需要 |
| 硅基流动 | Qwen2.5-7B-Instruct | 注册送额度，部分模型长期免费 | 需要 |
| Hugging Face | Llama-3.2-3B-Instruct | 每月赠送少量算力 | 需要 |
| Cloudflare Workers AI | @cf/meta/llama-3.1-8b-instruct | 10000 neuron/天 | 需要 + 账号 ID |
| Ollama（本地） | qwen2.5:7b | 无限，不消耗云额度 | 不需要（需自装） |
| Pollinations（文生图） | flux | 免费，有速率限制 | 不需要 |
| Pollinations（免 Key 文本） | text.pollinations.ai | 免 Key 免费文本接口，有速率限制 | 不需要 |

`fqa providers` 可以随时查看这份清单在本机的实时状态。

## 快速开始

**给朋友：最省事的两种方式**

1. **直接用网页**：https://lez33mzv6b1zj.space.mcode.cn
   （GitHub Pages 镜像：https://88yu-jian.github.io/freequota-agent/ ）
   —— 打开即用，天气 / 翻译 / 搜索 / 画图 / 计算全免 Key。
2. **Windows 下载即用**：到 https://github.com/88Yu-Jian/freequota-agent/archive/refs/heads/main.zip
   下载解压，**双击 `run.bat`** 就能聊（没装 Python 会提示并给下载链接）。
   macOS / Linux 解压后执行 `./run.sh`。

**开发者**

```bash
git clone https://github.com/88Yu-Jian/freequota-agent.git
cd freequota-agent

# 复制配置模板，填一个或多个平台的 Key（不填也能用内置工具）
cp .env.example .env

# 不安装依赖，直接跑
python fqa.py providers
python fqa.py chat "用一句话解释什么是向量数据库"
```

想装成命令：

```bash
pip install -e .
fqa chat "帮我写一个快排"
```

Windows 用户如果 `python` 指向 Microsoft Store 占位符，可以用 `py -3` 或直接写全路径：
`py -3 fqa.py chat "你好"`。

> **一个 Key 都不用填也能直接用**：`fqa chat "问题"` 会自动落到免 Key 的 Pollinations 文本接口。
> 填了 Key 之后，有 Key 的平台会按顺序排在它前面。

## 命令一览

| 命令 | 说明 | 是否消耗 LLM 额度 |
| --- | --- | --- |
| `fqa chat "问题"` | 与 Agent 对话，自动路由 + 自动容灾 | 是（自动选最省的可用平台） |
| `fqa weather 北京` | 当前天气与三天预报 | 否 |
| `fqa translate "hello" --to zh` | 翻译 | 否 |
| `fqa search "关键词"` | 搜索资料与百科摘要 | 否 |
| `fqa image "一只戴帽子的柴犬"` | 生成图片链接 | 否 |
| `fqa providers` | 列出平台、模型、额度与就绪状态 | 否 |
| `fqa quota` | 今天每个平台用了多少次、还剩多少 | 否 |
| `fqa doctor` | 配置体检，告诉你缺哪个 Key | 否 |
| `fqa reset [--provider groq]` | 清空本地用量记录 | 否 |

常用参数：

```bash
fqa chat "问题" --prefer groq   # 指定优先平台
fqa chat "问题" --no-tools      # 跳过内置工具，直接走模型
fqa chat "问题" --steps         # 打印每一步路由细节
fqa chat "问题" --json          # 结构化输出，方便脚本消费
```

## 工作原理

```
             ┌──────────────────────────────┐
   用户输入 → │ 1. 意图识别（本地正则，零成本） │
             └───────────────┬──────────────┘
                             │ 命中？
        ┌────────────────────┴───────────────────┐
        │ 是                                     │ 否
        ▼                                        ▼
┌────────────────────┐              ┌─────────────────────────┐
│ 免费工具直出        │              │ 2. 路由：过滤掉没配 Key /  │
│ 天气·翻译·搜索·绘图 │              │    额度用尽·熔断中的平台    │
└────────────────────┘              └───────────┬─────────────┘
                                                     ▼
                                        ┌─────────────────────────┐
                                        │ 3. 按优先级 + 剩余额度排序 │
                                        └───────────┬─────────────┘
                                                    ▼
                                   ┌───────────────────────────────┐
                                   │ 4. 调用模型 → 失败则自动换下一家 │
                                   │    （模型可用 [[tool:...]] 调工具）│
                                   └───────────────┬───────────────┘
                                                   ▼
                                        ┌────────────────────┐
                                        │ 5. 记账：写本地 usage.json│
                                        └────────────────────┘
```

### 路由规则

1. 平台必须已配置（Key 存在、账号 ID 齐、没有被 `XXX_ENABLED=0` 关掉）；
2. 平台今天的免费额度必须还有剩余（按各平台公开上限估算）；
3. 连续失败 3 次的平台进入熔断，2 分钟后自动恢复；
4. 剩下的按"优先级 + 剩余额度"排序，`--prefer` 或 `FREEQUOTA_PREFER` 可以指定首选；
5. 一次请求内失败的平台不会重试，直接顺延到下一家。

### 模型调用工具

模型如果需要实时数据，可以在回答里写一条指令：

```
[[tool:weather {"location": "北京"}]]
[[tool:search {"query": "2026 台风路径"}]]
```

Agent 会执行工具、把结果喂回模型，再让模型给出最终答案。工具执行本身不消耗 LLM 额度。

## 内置工具（全部免 Key）

| 工具 | 底层服务 | 说明 |
| --- | --- | --- |
| `weather` | Open-Meteo | 地理编码 + 当前天气 + 3 天预报 |
| `translate` | MyMemory | 中英互译 |
| `search` | DuckDuckGo + 中文维基 | 即时答案，答案不足时回退百科 |
| `image` | Pollinations | 文生图，返回可直接打开的图片链接 |
| `time` | Python zoneinfo | 任意 IANA 时区时间 |
| `calc` | Python AST | 安全算术求值（不用 eval） |

## 配置

所有配置都来自环境变量或项目根目录的 `.env`（环境变量优先），模板见 `.env.example`。

| 变量 | 作用 | 默认 |
| --- | --- | --- |
| `GEMINI_API_KEY` | Google Gemini | 空 |
| `GROQ_API_KEY` | Groq | 空 |
| `OPENROUTER_API_KEY` | OpenRouter | 空 |
| `CEREBRAS_API_KEY` | Cerebras | 空 |
| `MISTRAL_API_KEY` | Mistral | 空 |
| `ZHIPUAI_API_KEY` | 智谱 GLM | 空 |
| `DASHSCOPE_API_KEY` | 阿里云百炼 | 空 |
| `ARK_API_KEY` | 火山方舟 | 空 |
| `SILICONFLOW_API_KEY` | 硅基流动 | 空 |
| `HF_TOKEN` | Hugging Face | 空 |
| `CLOUDFLARE_API_KEY` / `CLOUDFLARE_ACCOUNT_ID` | Cloudflare Workers AI | 空 |
| `FREEQUOTA_PREFER` | 默认优先平台 | 空 |
| `FREEQUOTA_ORDER` | 自定义平台顺序（逗号分隔），覆盖默认优先级 | 空 |
| `FREEQUOTA_MAX_STEPS` | 单次请求最大工具/模型轮数 | 4 |
| `FREEQUOTA_TIMEOUT` | 单次请求超时（秒） | 60 |
| `FREEQUOTA_HOME` | 状态目录 | `~/.freequota` |
| `<平台>_MODEL` | 覆盖某平台默认模型 | 见 `.env.example` |
| `<平台>_ENABLED=0` | 禁用某平台 | 启用 |

**可以只填一个 Key，也可以把多个平台都填上。** 所有就绪的平台会一起进入路由池：按优先级依次尝试，
某家报错、额度用尽或被熔断时自动切到下一家；额度消耗得快时，后续请求会自动倾向剩余额度更多的平台。
想自己决定顺序，用 `FREEQUOTA_ORDER=groq,zhipu,ark`（或命令行 `--order groq,zhipu,ark`），
填了就覆盖默认优先级，顺序里没提到的平台排在后面。

### 在哪里加 Key（三选一）

| 方式 | 怎么做 | 作用范围 |
| --- | --- | --- |
| **网页版** | 页面右侧「接入自己的平台 Key」面板，粘贴后点保存 | 只在那个浏览器 |
| **命令行（推荐）** | `fqa config` → 选平台序号 → 粘贴 Key | **全局**，存到 `~/.freequota/.env`，任何目录都生效 |
| **项目目录** | `cp .env.example .env` 后填入 | 只在那个目录 |

`fqa config --show` 看当前配置（Key 脱敏显示），`fqa config --clear` 清空。

**Key 只保存在你自己机器上**：程序不会把 Key 写到任何远程服务，用量记录也只存在
`~/.freequota/usage.json`（或 `FREEQUOTA_HOME` 指定目录）。

## 项目结构

```
freequota-agent/
├── fqa.py                    # 零安装启动脚本
├── web/index.html            # 零 Key 网页版（纯静态，可自行部署）
├── freequota/
│   ├── agent.py              # Agent 主循环：工具优先 → 模型 → 兜底
│   ├── router.py             # 路由、熔断、优先级
│   ├── quota.py              # 本地额度记账
│   ├── config.py             # .env / 环境变量配置
│   ├── http.py               # 标准库 HTTP + 重试
│   ├── providers/            # 各平台适配器（OpenAI 兼容 / Gemini / Cloudflare / HF）
│   └── tools/                # 免 Key 工具（天气 / 翻译 / 搜索 / 绘图 / 时间 / 计算）
├── tests/                    # unittest 测试
└── examples/demo.py          # 一键演示脚本
```

## 开发与测试

```bash
python -m unittest discover -s tests -v
python examples/demo.py
```

新增一个平台只要两步：在 `providers/specs.py` 加一条规格，在 `providers/llm.py` 里
复用 `OpenAICompatibleProvider`（大多数平台都是 OpenAI 兼容接口），必要时在
`providers/registry.py` 注册特殊协议。

## 免责声明

- 本项目只调用各平台公开的免费接口，请遵守各平台的服务条款与速率限制；
- 免费额度会随时调整，README 中的数字是编写时的公开信息，以官方文档为准；
- 工具类第三方服务（Open-Meteo / MyMemory / DuckDuckGo / Pollinations / 维基百科）
  有自己的使用政策，请勿高频滥用；
- 项目按"现状"提供，不对可用性、额度准确度做任何承诺。

## License

MIT © freequota-agent contributors
