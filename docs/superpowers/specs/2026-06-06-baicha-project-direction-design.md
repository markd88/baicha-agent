# Baicha 项目定位与 CLAUDE.md 重写设计

## 背景

Baicha 已经完成第一阶段：以 Helixent 为主要参考对象，完成 Python 重实现的基础骨架，包括 foundation、agent loop、coding tools、todo/skills/approval，以及 CLI/TUI 主路径。

从现在开始，项目进入第二阶段：Baicha 不再被定义为“Helixent 的 Python 复刻品”，而是作为用户自己的 personal agent 持续演进。Helixent 仍然是重要参考，但不再是唯一目标，也不再自动拥有最高优先级。

本设计的目标不是修改运行时代码，而是重写 `CLAUDE.md`，让后续协作默认遵循新的项目身份和决策规则。

## 目标

1. 把项目身份从“Helixent Python reimplementation”重定位为“Baicha-first 的 personal agent 项目”。
2. 保留 Helixent 的重要参考地位，但明确它只是多个参考实现之一。
3. 让 `CLAUDE.md` 能直接影响后续协作：默认围绕 Baicha 自身目标做设计，而不是优先追求和 Helixent 一致。
4. 保留 learning-first 与 rapid-build 的协作模式，但让它们服务 Baicha 的长期产品目标。

## 非目标

1. 这一轮不删除 `HELIXENT_REPLICA_TODO.md`，只改变它在项目中的优先级和解释方式。
2. 这一轮不重写仓库结构、模块边界或 roadmap 文件。
3. 这一轮不把 `CLAUDE.md` 写成空泛宣言；它仍然必须是可执行的协作约束文档。

## 核心决策

### 1. 项目定位改为 Baicha-first

`CLAUDE.md` 应明确说明：第一阶段的 Helixent Python 重实现已经完成，当前阶段的核心目标是把 Baicha 做成一个持续演进的 personal agent。

这会改变 Claude 的默认判断方式：以后面对设计选择时，首要问题不是“Helixent 怎么做”，而是“什么更适合 Baicha 的长期能力、产品体验和上限”。

### 2. Helixent 保持重要，但降为多参考中的一个

`CLAUDE.md` 不应删除 Helixent 参考信息，因为它仍然是理解当前代码来源、边界和已有抽象的重要依据。

但文档必须明确：
- Helixent 是重要参考之一
- 可以主动参考其他 agent、CLI/TUI、工具系统、prompt orchestration、memory、planning、approval 等实现
- 当多个参考方案冲突时，不默认以 Helixent 为准，而是选择最适合 Baicha 的方案

### 3. 保留雄心，但把雄心约束成工程规则

文档可以明确写出 Baicha 的长期目标是成为世界级、能力更强、体验更完整、上限更高的 personal agent。

但这种表达必须配套约束：
- 不因为“想做最强”而引入无边界的大而全设计
- 仍然要求优先做可落地、可迭代、能进入主路径的能力
- 允许主动提出更强方向，但要说明为什么它提升 Baicha，而不是单纯增加复杂度

## 建议的 CLAUDE.md 结构调整

## 1. 重写 `Project status`

当前 `Project status` 应从“Python reimplementation of Helixent”改成双阶段表述：
- 第一阶段：完成以 Helixent 为核心参考的 Python 基础重实现
- 第二阶段：Baicha 进入作为 personal agent 的独立演进阶段

这一节应直接声明：
- Baicha-first 是现在的默认立场
- Helixent 仍然重要，但不再是唯一中心
- 当前项目目标是构建更强的 Baicha，而不是无限期维持“复刻中”身份

## 2. 新增 `Project vision` 或 `Current direction`

建议新增独立章节，集中表达新方向，避免这些原则散落在别处不够醒目。

这一节应至少包含三条：
- **Baicha-first**：所有架构、能力和体验决策优先服务 Baicha 自身目标
- **Multi-reference**：可以参考多个优秀实现，Helixent 只是其中一个高质量样本
- **Ambitious-agent**：鼓励朝更高能力上限推进，但必须保持可落地、可迭代

这节是整份文档的核心开关，用于改变 Claude 的默认工作取向。

## 3. 重写 `Important reference points`

当前文档里的 `Important Helixent reference points` 可以保留，但建议改名为更开放的形式，例如 `Important reference points`。

结构上建议拆成两类：
- Helixent reference points：保留本地 clone 和关键文件路径
- Other references：写明允许参考其他项目、产品和实现，但不在这次改动里硬编码具体清单

这样做的好处是保留历史连续性，同时从标题层面去掉“只有 Helixent 才是正统参考”的暗示。

## 4. 重写 `Reimplementation strategy`

这一节不应继续把项目描述为“按阶段复刻 Helixent”。建议改成：
- 第一阶段已经完成主要骨架搭建
- 现在的重点是沿着 Baicha 自己的路线补强能力、体验和产品完成度
- 当 Helixent 的设计适合当前目标时，优先复用其经验
- 当其他参考更优时，可以直接采纳更好的方案
- 当现有实现限制 Baicha 的长期上限时，应优先优化 Baicha，而不是保留历史对齐

## 5. 新增 `Engineering decision rules`

建议新增一个非常实用的规则段，直接改变后续协作行为。

应包含以下判断规则：
- 先判断什么方案让 Baicha 更强，而不是更像 Helixent
- 优先保留清晰边界、长期可演进性和主路径体验
- 当多个参考实现冲突时，选择最适合 Baicha 长期目标的方案
- 可以提出增强能力，但要避免脱离当前项目阶段的空泛扩张
- 优先做能进入核心路径的能力，而不是外围玩具式实验

## 6. 校准 `Working style` / `Learning-first` / `Current execution mode`

这些章节不需要推翻，但要调整语义焦点：
- `Working style` 里应强调：研究参考实现时，不是为了机械对齐，而是为了吸收适合 Baicha 的方案
- `Learning-first collaboration mode` 保留，因为这是用户的协作偏好
- `Current execution mode` 保留 rapid-build，但要补一句：快速推进应优先服务 Baicha 产品能力，而不是继续为了复刻而复刻

## 建议删除或弱化的旧表达

新版 `CLAUDE.md` 应删除或弱化以下倾向：

1. 把仓库核心身份定义为“Helixent Python reimplementation”
2. 把目标架构写成仅仅“Python version should follow the same high-level decomposition”式的从属表达
3. 把阶段目标写成默认继续围绕 Helixent checklist 收敛
4. 任何会让 Claude 自动把“对齐 Helixent”置于“提升 Baicha”之前的措辞

## 对协作行为的预期影响

在文档改写完成后，Claude 的默认行为应发生这些变化：

1. 讨论设计时，默认以 Baicha 目标为先，而不是先找 Helixent 对位点。
2. 当用户提出更强功能或更大野心时，Claude 不应默认把需求压回“最小复刻范围”，而应判断它是否符合 Baicha 的长期方向。
3. 当 Helixent 与其他实现存在冲突时，Claude 应主动比较并选择更适合 Baicha 的方案。
4. 在保持快速推进的同时，Claude 仍应避免脱离主路径的炫技式扩展。

## 实施范围

本次只修改 `CLAUDE.md` 的定位和协作规则，不同步改写其他文档，除非改动后出现直接冲突。

如果 `HELIXENT_REPLICA_TODO.md` 与新版项目定位存在轻微张力，当前解释应为：它记录第一阶段及过渡期的技术债与剩余对齐项，但不再单独定义整个项目身份。

## 建议落地方式

实际编辑 `CLAUDE.md` 时，建议按以下顺序修改：

1. 重写 `Project status`
2. 新增 `Project vision` / `Current direction`
3. 改写 `Important Helixent reference points` 为更开放的参考章节
4. 改写 `Reimplementation strategy`
5. 新增 `Engineering decision rules`
6. 微调 `Working style`、`Learning-first collaboration mode`、`Current execution mode`

这样可以先改身份定义，再改执行规则，避免只改局部句子却保留旧框架。
