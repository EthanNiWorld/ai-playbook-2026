---
trigger: always_on
alwaysApply: true
---

# 读取 .env 统一使用 python-dotenv 规则

## 核心约束

**凡新建或修改的 Python 代码需要读取 `.env` 时，一律使用 `python-dotenv`（`load_dotenv()` 或 `dotenv_values()`），禁止手写逐行解析。**

## 详细说明

1. **统一写法**：不得使用 `open()` 逐行读取 `.env` 再 `split("=")` / `partition("=")` 写入 `os.environ` 的手写解析，统一写成：

   ```python
   from dotenv import load_dotenv
   load_dotenv(Path(__file__).resolve().parent.parent / ".env")  # 按实际层级向上推导
   ```

2. **路径锚定**：`.env` 路径必须从 `Path(__file__).resolve()` 向上推导到文件实际所在位置（仓库根或项目根），
   不依赖当前工作目录，也不硬编码绝对路径（与 `protect-api-keys.md` 第 4 条一致）。

3. **依赖声明**：新建项目时把 `python-dotenv` 写入该项目的 `requirements.txt`；
   运行脚本前先确认当前虚拟环境已安装，未安装时先安装再运行。

4. **覆盖语义**：保持 `load_dotenv` 的默认行为（不覆盖进程里已存在的环境变量），
   不得传 `override=True`，除非用户明确要求。

   需要把 `.env` 中带后缀的变量映射成另一个环境变量名时（如 `DASHSCOPE_API_KEY_CN_TEST` → `DASHSCOPE_API_KEY`），
   用 `dotenv_values(path)` 读成 dict 后只取需要的键写入 `os.environ`，全程不打印任何值。

5. **容器部署**：镜像内不带 `.env` 文件，由 `docker run --env-file` 或 compose 注入环境变量；
   代码必须保证 `.env` 不存在时也能正常运行（`load_dotenv` 找不到文件会静默跳过）。

6. **默认值写法**：读取变量沿用 `os.getenv("X") or 默认值`，避免容器注入的空字符串击穿默认值。

7. **例外**：仅在以下两种情况可采用手写解析，除此之外一律使用 `python-dotenv`：
   - 目标环境确实无法安装 `python-dotenv`（如受限的远端主机）：须先向用户说明原因并获得确认。
   - `.env` 中存在**键名含空格**的行（如 `AccessKey ID=xxx`）：`python-dotenv` 无法把这类行解析成键值对，
     只允许对这几行手写取值，其余变量仍走 `python-dotenv`；同时提示用户将该变量改名为大写下划线形式，
     `.env` 本身不得由 Agent 修改（见 `no-auto-edit-env.md`）。

## 适用范围

- 仅约束**新建**和**本次修改**的代码。
- 存量手写解析的脚本保持原样，不做批量迁移；后续因其他原因修改到某个存量脚本的 `.env` 读取逻辑时，顺带改为 `load_dotenv`。

## 背景与解决的问题

> **为什么需要这条规则**：`protect-api-keys.md` 只要求「用环境变量读密钥」，没有规定如何加载 `.env`。
> 截至 2026-12-04，仓库内约 30 个脚本使用 `load_dotenv`，另有约 28 个脚本手写逐行解析，
> 且手写版本语义不一致：有的直接赋值 `os.environ[k]` 会覆盖已有环境变量，有的用 `setdefault` 不覆盖；
> 有的去引号，有的不去引号。`.env` 中的值带引号时，不去引号的写法会把引号一并读进变量，导致鉴权或路径异常。
> **解决什么问题**：统一 `.env` 加载方式，消除各脚本临场发明解析逻辑带来的覆盖语义与引号处理差异，
> 避免新脚本重复出现同类问题。
> **键名含空格的例外**：仓库根 `.env` 现有 26 个变量，其中 6 个键名含空格，这类行 `python-dotenv` 读不到，
> 若规则不留例外，新脚本会被迫整体回退到手写解析，例外仅限这几行。
