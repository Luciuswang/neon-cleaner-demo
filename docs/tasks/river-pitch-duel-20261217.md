# Task Packet · river-pitch-duel-20261217 河谷玩法立项评审

- State · DONE，创意评审交付完成
- Owner · 主控统筹，river_owner 与 river_producer 两个只读角色
- Created · 2026-12-17
- Target branch · `codex/character-continuity-pipeline`，基线 `3bce92e`
- Quality gate · 创意可证伪性，未触及影视及关卡验收
- Worker budget · 两个独立 GPT-6.3 Astra 子线程，11 份角色交付
- Human approval required · 本次设计无需另行审批，实际是否有趣必须由真人验证

## Objective

为既有 UE 河谷射击 Demo 编写两个可复用的虚构角色，以真实的独立提案、批评、反驳和复审选出一个值得投入最小试验的玩法。

## Scope

[复用手册](../../experiments/river-ue-print/design/duel/README.md)、[终稿 D4.1](../../experiments/river-ue-print/design/duel/plan.zh-CN.md)、[试玩记录卡](../../experiments/river-ue-print/design/duel/playtest.zh-CN.md)、[逐轮记录](../qa/river-pitch-duel-20261217/rounds.md)、两份 Agent 定义及两份纸面检查。

## Out Of Scope

未更改 UE 代码、关卡、个人配置、安装包、网页或线上服务。没有新可玩的发布，未发送试玩通知。原版与版画模式继续沿用原工程。

## Dependencies And Risks

角色文件使用项目级 TOML，按父会话和项目指示选择模型。本次通过两个独立线程显式指定 GPT-6.3 Astra 并注入对应指令，未测试未来各客户端的自动发现。两个角色均基于同一模型，履历为假设。未取得或宣称真实玩家、商业数据或公司的背书。既有私有库差异与编辑器个人设置保留，设计检查只依赖代码。

## Acceptance Criteria

- [x] 可解析、角色职责不同、模型配置不含个人账户。
- [x] 事前标准，五案打乱盲审，制作人反驳与重写，终审写明条件和否决项。
- [x] 有明确的对局、成本、取消、失败情形、手机和 AI、进入下一步的门槛。
- [x] 纸面数字与边界检查可重跑。无 UE 或真人验收声明。

## Write Set

- 主控独占 `.codex/agents/river_owner.toml`、`.codex/agents/river_producer.toml`、`experiments/river-ue-print/design/duel/`、本任务文档、对应 QA 子目录、交接与迭代记录、自动工作事件。
- 游戏工程、现有资产、个人设置均只读。

## Parallel Read-Only Checks

- river_owner 先锁定反例与真人门槛，再审五案，退回旧营救，比较 D3 与 D4，签收 D4.1 双人试验。
- river_producer 从五案独立初选，到 D2、D3、D4、D4.1。两角色在首轮互不知偏好的情况下都选中劫狱，最后保留主动双人配合并删去劫狱和冲线。

## Verification

```powershell
python docs/qa/river-pitch-duel-20261217/baseline.py
python docs/qa/river-pitch-duel-20261217/contract.py
git diff --cached --check
```

[baseline.py](../qa/river-pitch-duel-20261217/baseline.py) 读取 UE 代码常量。理论同高滞空 0.68 秒，额外 6 米/秒对应 4.08 米。护盾为 0/25 时从第一发到最后一发命中的理论间隔 0.315/0.420 秒。首次检查发现脚本误读了换弹重置值，改为匹配正时长并断言 2.25 秒后重跑。

[contract.py](../qa/river-pitch-duel-20261217/contract.py) 通过 5 组单元检查，覆盖 465 种弹量、距离和时间组合，60 种两位接应人、撤销及重复提交顺序，以及多项单独失效场景。仅为单份请求的规则样例。未模拟移动与预测、跨请求排他、真实弹药复制、网络丢包或误触。

## Review Decision

Gatekeeper · **CONDITIONAL PASS**。只批准实验成本。先做双方主动授权和清晰撤销，再判断双人助跳是否值得成为玩法。无市场判断，未批准成品立项。

## Result

- 设计与角色交付 PASS。具体玩法在 UE 中仍待验证。提交以包含本任务的工作事件所在 Git 提交为准。
- 风险包括交互负担、守落点强于突破、连跳必选、实际碰撞与联机修正。原私有资产快照不在本次交付范围。
- 下一步只增加可关闭的双人试验，常规网络和模拟弱网互换角色至少试 30 次。通过后再做 8 人 12 局压力检查与两组交叉试玩。
