---
trigger: always_on
alwaysApply: true
---

# 阿里云多账号凭证调用与身份验证规则

## 核心约束

**禁止依赖「环境变量注入 + aliyun CLI」验证账号身份或执行多账号切换调用。账号归属确认必须走原生签名直调 STS，或 aliyun CLI 显式指定具名 `--profile`。凡账单查询、资源释放等账号敏感操作，执行前必须先确认目标账号身份，汇报时给出账号 UID 掩码供用户核对。**

## 详细说明

1. **本机事实**：`~/.aliyun/config.json` 的 current profile 配置了 ai_test（国际站账号）的 AK，aliyun CLI 优先走 config 凭证，`ALIBABA_CLOUD_ACCESS_KEY_ID` / `ALIBABA_CLOUD_ACCESS_KEY_SECRET` 环境变量注入**不生效**；pop 掉 `ALIBABA_CLOUD_PROFILE` / `ALIBABA_CLOUD_CREDENTIALS_FILE` 也不能阻止 CLI 读默认 config.json。

2. **账号归属判据（二选一，其余无效）**：
   - Python 原生 HMAC-SHA1 签名直调 `sts.aliyuncs.com` `GetCallerIdentity`（Version `2015-04-01`，RPC GET 签名，零依赖）；
   - `aliyun sts GetCallerIdentity --profile <具名profile>`，profile 必须事先用 `aliyun configure --profile <name>` 显式建好。
   - 禁止把不带 `--profile` 的 CLI 返回当作账号归属证据；禁止用「换一对 Key 再跑同一 CLI 命令」做账号对照——输出一致可能只是凭证被 config 静默接管。

3. **多账号业务调用允许的两条路径**：
   - 原生签名直调对应 POP API（国内站 BSS `business.aliyuncs.com` 2017-12-14、国际站 `business.ap-southeast-1.aliyuncs.com`、ECS `ecs.{region}.aliyuncs.com` 2014-05-26 等 RPC 产品均适用）；
   - aliyun CLI 显式 `--profile ai_test`（国际站）/ `--profile ai-test-ram`（国内站）。

4. **账号敏感操作前置校验**：账单、释放、退订、开通、删快照/镜像等操作前，先对将使用的凭证按第 2 条确认 AccountId 与任务目标账号一致，再执行；操作汇报必须带 UID 掩码（前 3 后 3），让用户能一眼发现账号错位。

5. **存量与新代码**：仓库内沿用「环境变量注入 + aliyun CLI」的存量脚本不做批量改写，但涉及多账号或账号敏感场景时按第 2–4 条执行；新写脚本一律用原生签名或显式 profile，不再发明新的环境变量注入用法。

6. **配套安全约束不变**：密钥值不回显、不进 argv、不写入入库文件；账号 UID、实例 ID 只做掩码引用（与 `no-echo-secrets.md`、`protect-privacy.md` 一致）。

## 背景与解决的问题

> **为什么需要这条规则**：2026-12-29 用环境变量注入方式验证 `.env` 两对 Key 的归属，aliyun CLI 被本机 config.json 接管，两对 Key 返回同一身份，误判「两对 Key 同一账号」并据此查错账号的 12 月账单（029 国际站 vs 594 国内站）、漏查 594 账号美国资源，还把原本正确的记忆改成了错误结论。最终靠 Python 原生签名直调 STS 才拿到真实归属。同一错误通道重复验证多次结果一致，会造成「已交叉确认」的假象，危害大于单次报错。
>
> **为什么用规则而不是记忆 / skill**：身份验证与账号切换散落在大量临时拼命令的场景里（盘点、账单、释放），记忆依赖检索命中、skill 依赖触发加载，都可能被绕过。项目规则每次会话强制加载，与本机 `~/.aliyun/config.json` 的具名 profile 配置形成双保险：规则约束 Agent 行为，profile 让 CLI 路径本身也变得可靠。
