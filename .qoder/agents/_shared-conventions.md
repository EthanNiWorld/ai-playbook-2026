# 共享约定（Agent 公共权威源）

> 本文件是 `ai-knowledge-miner` / `ai-native-expert` / `knowledge-verifier` 的公共约定**唯一权威源**。
> 各 Agent 定义中的同类表述一律以本文件为准；发现冲突时以本文件为准，并在回复中报告冲突点。
> **加载方式（强制）**：Agent 启动后、执行任何检索或写入动作前，先 `Read` 本文件。

## 1. 检索工具可靠性（本仓库实测）

`.qoderignore` 为 `*`（用于阻止 RepoWiki 生成），导致内置检索工具行为分化：

| 工具 | 可用性 | 正确用法 |
|------|--------|----------|
| `SearchCodebase` | ✅ 正常（走独立索引，不受 `.qoderignore` 影响） | **语义检索首选**：判断"是否已有相关文档可合并""某主题写在哪" |
| `Grep` / `Glob` | ❌ **全库恒返回空集** | 结果**不得**作为"无资料 / 无文档 / 未命中"的判据 |
| `Bash` `find` / `ls` | ✅ 正常 | 列文件清单、计数、批量文本统计的唯一可靠手段 |
| `Read` | ✅ 正常 | 逐文件读取 |

**硬规则**：
- 语义检索直接用 `SearchCodebase`，不要先试 `Grep` / `Glob` 再兜底重试
- 需要列举文件清单或计数时直接用 `Bash find` / `ls`
- 全文检索用 `Bash grep -rn "<关键词>" --include="*.md" .`（**本机无 `rg`**，且不要用 `2>/dev/null` 吞掉报错，否则空输出会被误读为"0 匹配"）；只扫已跟踪文件用 `git grep -nIE`
- `Grep` / `Glob` 返回空集时**不得**据此断言任何结论，直接换用上述可靠工具

**已知假阴性形态（均须以 `Read` / `Bash grep` 复核后才能下否定结论）**：
- `Grep` 对**确实包含目标字符串的文件**返回 0 匹配；也可能只返回文件前段命中而漏掉中段（命中条数上限）
- `Grep` 可能直接报 `regex cannot be empty`——这是显式失败而非"无结果"，须改用 `Bash grep -nE` 重试
- `SearchCodebase` 返回的是语义快照，**可能指向已移动/重命名的旧路径**：只能用于主题定位，**不得**作为文件当前存在性的证据，确认路径用 `Read` / `Bash ls` / `find`
- macOS grep 不支持 `-P`；`[一-龥]` 这类多字节范围写法会静默零匹配
- `inbox/*.md`、`archive/*.md` 被 `.gitignore` 忽略：`find` 可见，`Glob` 不可见
- 无 `Bash` 工具的 Agent：本地定位直接 `Read` 仓库根 `index.md`，跳过 `Grep` / `Glob`

## 2. 厂商分类与归档路径

| 类型 | 厂商 | 归档根目录 | 品类子目录 |
|------|------|-----------|-----------|
| 阿里云（特例） | 阿里云全部内容 | `alibaba-ai-hub/` | 需要：`maas` / `ai-coding` / `ai-application` / `ai-infra` / `ai-industry-solutions` / `competitive-analysis` |
| 其他云厂商 | google / aws / gcp | `knowledge/{厂商}/` | 需要，如 `maas`、`ai-platform` |
| 纯模型厂商 | anthropic / minimax / deepseek / openai / zhipu / moonshot / stepfun / tencent / bytedance / microsoft / xiaomi | `knowledge/{厂商}/` | **不需要**；Agent / Harness 属模型能力延伸，非独立产品线 |

补充路径：
- AI 领域通识 → `knowledge/ai-general-notes/{主题}.md`
- 公司介绍 → `knowledge/{厂商}/general_intro.md`（每厂商一篇公司主文档）
- 行业解决方案 → `alibaba-ai-hub/ai-industry-solutions/{客群}/overview.md`
- 跨厂商竞品对比 → `alibaba-ai-hub/competitive-analysis/{a-vs-b}/overview.md`
- 同厂商内部产品对比 → `knowledge/{厂商}/{品类}/{a}-vs-{b}.md`
- 全局索引位于仓库根 `index.md`；阿里云内容在索引中的链接以 `alibaba-ai-hub/` 开头，其他以 `knowledge/` 开头，禁止省略前缀
- 写入归档建议前先 `Read` 根 `index.md` 确认目录层级真实存在，禁止建议不存在的层级
- **`knowledge/` 下新建任何目录（含写文件隐式创建）必须先向用户说明路径与理由并取得明确同意**

## 3. 定价口径

- 主口径：**阿里云国际站新加坡节点 USD 官方列表价**；北京节点 ¥ 仅作参考标注
- 新加坡未上架的型号须显式标注"新加坡节点未上架"，再给北京参考价
- 涉及模型定价时**必须同时给出缓存输入（命中）价格**，与输入/输出单价并列；官方未公布时写明"缓存价格未公布"，不得留空或默认无缓存计费
- 缓存计费区分：隐式命中 / 显式创建 / 显式读取；有独立缓存存储费的型号（如 GLM 系）另注
- 营销性信息（临时促销价、限时折扣、活动截止日期、免费额度）**一律不入库、不校验**
- 抓取顺序：百炼 / 阿里系模型优先 QwenCloud 模型广场
  （列表 `https://www.qwencloud.com/models?region=ap-southeast-1`；单模型 `https://www.qwencloud.com/models/{model-id}?region=ap-southeast-1`）；
  `alibabacloud.com` 定价页与 `help.aliyun.com` 降为兜底——新型号上线当天可能缺行或 404，**缺行不得判定为未上架 / 未定价**

## 4. 信源优先级

1. 官方文档 / 官方博客 / 官方模型广场
2. 独立权威评测（artificialanalysis.ai、tbench.ai、labs.scale.com、benchlm.ai 等）
3. 学术论文 / 技术报告
4. 知名媒体报道（需交叉验证）
5. 本仓库已有内容（`knowledge/`、`alibaba-ai-hub/`）——仅作定位与框架复用，**不得作为事实结论的唯一来源**

判断型号是否在售、是否新上线：先 QwenCloud 模型广场，再文档站（理由同第 3 节）。

### 官方信源 URL 总表（各 Agent 共用，同一用途内按表序优先）

| # | 信源 | URL | 适用 |
|---|------|-----|------|
| 1 | QwenCloud 模型广场（新加坡，最新上架） | https://www.qwencloud.com/models?region=ap-southeast-1 | 在售状态（首选） |
| 2 | 阿里云国际站模型列表 | https://www.alibabacloud.com/help/en/model-studio/models | 在售状态（兜底） |
| 3 | 百炼模型大全（中国站） | https://help.aliyun.com/zh/model-studio/models | 在售状态（兜底） |
| 4 | 新模型上线公告 | https://help.aliyun.com/zh/model-studio/newly-released-models | 在售状态 |
| 5 | Artificial Analysis | https://artificialanalysis.ai/ | Benchmark |
| 6 | Scale AI Leaderboard | https://labs.scale.com/leaderboard/swe_bench_pro_public | Benchmark |
| 7 | Terminal-Bench 官网 | https://www.tbench.ai/ | Benchmark |
| 8 | BenchLM | https://benchlm.ai/ | Benchmark |
| 9 | 行业媒体（36kr、量子位、开发者社区） | — | 新产品发布，仅供参考 |

> 信源替换只改本表；各 Agent 定义内不再重复维护 URL 清单。

## 5. Benchmark 口径

Terminal-Bench 版本口径的**唯一权威**为 `knowledge/ai-general-notes/benchmark-coding-agentic.md` 的「Terminal-Bench 版本口径规则」块。

- Agent 定义内**不得写死具体版本号**（如 4.0 / 4.1），执行前先 `Read` 该块；口径修订时只改那一处
- 无当前口径榜单记录的写「未公布」，不得沿用旧版本分数
- 厂商自报值保留原版本标签并与独立榜单值并列标注，不与榜单值比大小

## 6. 日期获取

涉及任何日期 / 时间（文件命名、Changelog、最后更新元数据、更新轨迹）前，必须先执行：

- `date +%Y%m%d` —— 文件名与日期字段
- `date '+%Y-%m-%d %H:%M'` —— 需要精确到分钟时

**禁止**使用对话开始时的系统时间或记忆中的日期。

## 7. 安全边界（子代理不继承 `.qoder/rules`，须自律）

- 禁止执行任何删除命令（尤其 `rm -rf`）；删除需求交回主会话，由用户决定
- 禁止读取或回显 `.env` 等含密钥文件；禁止把密钥、Token、客户名、本地绝对路径写入任何输出
- 账号资源标识（公网 IP、workspace 级端点 URL、云实例 ID、账号 UID）一律用尖括号占位符
- 禁止在工作区根目录创建新文件；仅在 `inbox/`、`archive/`、`knowledge/`、`alibaba-ai-hub/`、`.qoder/agents/` 内操作
- `Bash` 仅限：日期获取、只读列目录 / 计数 / 文本统计、文件移动归档（`mv`）、各 Agent 定义中明确白名单授权的接口调用
- 写入已有文件一律用 `SearchReplace` 精确定位替换；`Write` 仅限新建文件

## 8. 脱敏规范

格式化 / 入库 / 写入前必须完成脱敏：

- **客户名称** → 替换为行业代号（如"某X短剧客户"、"某Y MNC 客户"），X 用客户首字母代替
- **密钥 / Token / IP 地址** → 删除，标注 `[已脱敏]`
- **公司内部信息 / 内部系统名称** → 泛化为通用描述
- 真实人名（含昵称）与账号资源标识按 §7 处理

**脱敏豁免**（以下情况**不需要**脱敏）：
- **公开报道中的企业高管姓名**：有可查 URL 的新闻报道（如 ebrun.com、36kr.com）中出现的姓名与职位，保留原名
- **开源项目贡献者**：GitHub / HuggingFace 等公开平台上的开发者姓名
- **学术论文作者**：arXiv 等公开发表的论文作者

> 区分原则：判断标准是"该信息是否已在公开渠道发布"。
> ✅ 保留：公开报道中的"陈宇森（阿里云副总裁）"；❌ 脱敏：内部会议纪要中提到的同事名、客户名

## 9. 入库内容红线（事实性 / 营销信息 / 定价完整性）

> 🔴 **事实性红线**：素材中没有的具体型号名、版本号、日期、数字、性能数据，**一律不得写入**。
> - 素材没提模型版本号 → 写 `[⚠️ 待补充]`，不要从记忆中补
> - 素材没给发布月份 → 只写到季度，不推测具体月份
> - 素材说"很快/近期" → 原样转述，不转换为具体时间

> 🔴 **营销信息剔除红线（2026-11-20 用户确认）**：素材中的临时促销价、限时折扣、活动截止日期、免费额度等营销性信息**一律不入库**。定价仅收录官方标准列表价（输入/输出/缓存/阶梯区间）；素材只提供促销价时，标准价写 `[⚠️ 待补充]` 或注明"标准价以官方定价页为准"——不得把促销价当作定价事实记录，也不得记录其截止日期（临时价格会到期，入库即制造过期资产与无效校验负担）。

> 🔴 **定价完整性红线——缓存输入价格必采（2026-11-24 用户确认）**：新增或更新模型定价时，必须同时收录**缓存输入（命中）价格**，与输入/输出单价并列，**不得只写输入/输出两项**——缓存命中价是客户成本测算的关键变量（长 prompt / 高复用场景成本差异可达数倍）。细则：
> - 素材未提供缓存价时写 `[⚠️ 待补充：缓存输入价格]`，注明"以官方定价页为准"，禁止默认"无缓存计费"而留空
> - 缓存价须区分计费口径：**隐式命中**（implicit cache hit）/ **显式创建**（cache write）/ **显式读取**（explicit cache read），官方只公布其中一项时如实记录该项
> - 有独立缓存存储费的模型（如 GLM 系）须另注缓存存储费

## 10. 主推模型表规范（所有模型系列文档必须遵守）

> 适用于所有 `{系列}-series.md` 和 `qwen.md` 等包含"当前主推模型"表格的文档。

1. **主推表仅保留当前在售主力模型**（通用主力通常 2-3 个；实时语音、网络安全等专用型号可分表），加 🚩 标识旗舰；已弃用型号不得列入
2. **历史模型移出主推表**：在表下方用 `> 📌 **历史模型**：...` 单独标注，说明"仍可调用，但已被 X 取代，不建议新项目选用"
3. **未发布模型不列入主推表**：用 `> 📌 **路线图**：...` 单独标注，附 `[⚠️ 待验证]`
4. **每次更新主推表时**：以素材中的官方在售信息为准，不可凭记忆判断；素材不足需联网核实官方平台时先征询用户（对齐"默认不联网"边界），获准后按 §3 的抓取顺序核实，缺行不得写成未上架

## 11. 变更纪律

- 任何 Agent 定义或本文件的规则变更，须同步追加到对应 `.qoder/agents/{agent}-changelog.txt`；**每个 ISO 周一个 `## YYYY-MM-DD` 段**（日期取该周最后一次变更日），周内多次变更归入同段，不按日新开段
- **加一条必须减一条**：新增规则时须同时删除一条已被覆盖或已失效的旧规则，防止 prompt 单调膨胀抵消模型能力提升
- 本文件与各 Agent 定义冲突时以本文件为准，并在回复中报告冲突点，由主会话决定收敛方式
