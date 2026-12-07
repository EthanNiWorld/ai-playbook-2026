---
trigger: always_on
alwaysApply: true
---

# 敏感信息禁止回显明文规则

## 核心约束

**禁止在对话回复、工具输出、终端输出中打印 .env、配置文件、环境变量中的密钥、Token、Secret 等敏感值的明文。**

## 详细说明

1. **禁止回显明文**：在回复用户时，不得将 `.env`、`config.json`、环境变量中的实际值完整打印出来，包括但不限于：
   - API Key（如 `sk-xxx`、`ak-xxx`、`LTAI5txxx`）
   - AccessKey Secret
   - Token / Password / Secret
   - 数据库连接串

2. **允许的操作**：
   - 引用**变量名**（如 `DASHSCOPE_API_KEY_CN`、`oss_AccessKey_ID`）
   - 确认配置状态（如「已读取」「配置完整」「缺失 XX 变量」）
   - 调试时仅展示**脱敏格式**：前 6 位 + `****` + 后 3 位（如 `LTAI5t****ntC`）

3. **读取 .env 时的行为**：
   - 可以用工具读取 `.env` 来确认变量是否存在
   - 回复中只说「已确认 `OSS_BUCKET_NAME` 已配置」，不回显实际值
   - 如果需要对比或排查，用脱敏格式或只确认长度/前缀

4. **代码和文件中的处理**：
   - 代码中通过 `os.getenv()` 读取，不硬编码
   - 日志输出中使用脱敏处理
   - 此规则与 `protect-api-keys.md`（禁止提交到 Git）互补

5. **Shell 命令侧约束**（2026-12-04 新增）：
   - 查看 `.env` 有哪些变量，**只输出变量名**：`grep -oE '^[[:space:]]*[A-Za-z_0-9.-]+=' .env`（输出以 `=` 结尾，不含值）
   - **禁止让 `.env` 的内容流经任何 shell 文本处理管线**（`grep` / `sed` / `awk` / `cut` 等读取 `.env` 后再「打码」）：打码逻辑一旦写错，密钥会原样进入终端输出与对话记录，且属于拿真实密钥做测试
   - 禁止 `cat` / `less` / `source` / `set -a && . .env` 读取 `.env`
   - 需要取值时，在 Python 脚本内用 `dotenv_values()` 读取（见 `use-python-dotenv.md`）；确需确认状态时只输出布尔值、长度或脱敏后的主机名
   - 反向比对某个已知密钥是否出现在仓库或日志中时，先做值替换再输出，只报「变量名 + 文件:行号」

## 脱敏格式示例

```
✅ 正确：oss_AccessKey_ID 已配置（LTAI5t****ntC）
✅ 正确：已读取 OSS_BUCKET_NAME，值为 Bucket_for_ai_project（Bucket 名非密钥，可显示）
❌ 错误：oss_AccessKey_ID=LTAI5tC48mt916eWycUZSntC
❌ 错误：密钥是 sk-ws-H.RPXHHRM.7OJG.MEYCIQD5bnCc...
```

## 背景与解决的问题

> **为什么需要这条规则**：2026-07-03 构建 CosyVoice Demo 时，在对话中直接打印了 `.env` 的完整 OSS 密钥和 DashScope API Key 明文。
> 虽然 `.env` 已在 `.gitignore` 中不会被提交，但对话记录可能被截图、转发或存档，明文密钥一旦泄露后果严重。
> **解决什么问题**：从 Agent 行为层面强制脱敏，杜绝在任何回复中暴露敏感信息的真实值。
> **2026-12-04 补充（工具输出侧与 shell 管道）**：规则原文只约束「回复用户时」不回显，实际泄漏却多次发生在工具输出侧：`git grep` 反向比对打印命中行、`source .env` 报错回显整行，以及用 `grep .env | sed | awk` 多级管道「打码」查看变量时其中一级失效，4 个 DashScope Key 明文进入终端输出与对话记录。即使扫描结论是「未泄漏」，动作本身已造成回显。
> **解决什么问题**：把约束范围从「回复」扩展到「任何会进入对话记录的输出」，并明确 shell 侧只允许输出变量名，杜绝「先读原文再打码」这类把真实密钥当测试数据的做法。
