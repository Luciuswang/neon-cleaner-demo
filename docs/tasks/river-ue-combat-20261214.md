# Riverfall · UE 5.8 对战接入

- 任务编号 `river-ue-combat-20261214`，日期 2026-12-14，分支 `codex/character-continuity-pipeline`。
- 当前阶段为接入前检查，原生对战 **BLOCKED**。本次未编译或运行原生对局。
- 用户目标为保留雨霁河村地图和原版出生点，复用 UE 角色、动画与游戏道具，首先在 UE 内运行 4v4 回合对战。网页部署另行考虑。
- 协调范围为独立项目 `experiments/river-ue-combat`、离屏入口、任务与验收记录。原地图、编辑器会话和网页项目保持原样。

## 已核对的依据

- [原地图验收](river-astra-20261214.md)对应 `/Game/RiverAstra/L_RiverVillage_Astra`。逐项校验 54 个包，全部与原记录相同。原关卡只有漫游起点 `Astra_ExploreStart`。
- [网页模拟](../../experiments/sunbreak-river-v4/squads-sim.js)按偶数席位分西队、奇数席位分东队。下表为网页平面坐标，单位为米。

| 队内顺序 | 西队 x, z | 东队 x, z |
|---|---|---|
| 1 | −27, 20 | 24, −29 |
| 2 | −23.8, 18.6 | 27, −27 |
| 3 | −25.9, 23.3 | 26, −32 |
| 4 | −22.4, 21.7 | 22, −26 |

原版首局准备 6 秒，后续准备 3 秒，每局 75 秒，局间结算 4 秒，先得 5 分获胜。超时依次比较存活人数和剩余生命值，相同则平局。原版可由 AI 填补空缺。

本机 UE 5.8.1 安装包含 Manny、Quinn、移动、受击和倒地等动画以及第一人称模板道具。仅核对本机文件存在，未导入模板资产。无关私有电影素材库有本地改动，保持原状。

## 验证范围

```powershell
node experiments/sunbreak-river-v4/qa/squads-opening.mjs
node experiments/sunbreak-river-v4/qa/squads-rules.mjs
```

[原版基准记录](../qa/river-ue-combat-20261214/preflight.json)中，网页模拟的开局可直视样本数为 0/864。UE 场景中的出生占位、遮挡、控制、回合及联网尚未验证。没有新画面验收。

## 阻碍与恢复

请求 `claude-fable-5-2` 时，托管客户端返回配置错误，另一次直接请求未通过认证。两个请求均未返回模型产出，未获得额度耗尽的证据。按项目规则暂停生产，不据此切换模型。恢复条件为指定的 Gateway 可用或用户明确修改本次模型要求。下一步为取得制作方案并进入独立 UE 项目开发。
