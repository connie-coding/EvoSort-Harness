# EvoSort-Harness: Self-Evolving Embodied Agent Harness for VLA Manipulation

> **执行 (Execute) $\rightarrow$ 自动评估 (Auto-Eval) $\rightarrow$ VLM 失败诊断 (Failure Diagnosis) $\rightarrow$ 分层改进 (Harness vs. Model Recovery) $\rightarrow$ 回归验证与合入/回滚 (Regression Gate)**

`EvoSort-Harness` 是一个面向 **Agent Harness × VLA × 物流抓放分拣** 场景的具身自进化闭环框架。它基于 **MuJoCo (`LIBERO`)** 与 **LeRobot / OpenPI ($\pi_{0.5}$ / SmolVLA)** 通用策略接口构建，探索机械臂在真实产线常见异常（包裹打滑、碰撞卡死、放置偏差、卡顿超时）下如何**自动发现失败、由多模态大模型诊断根因、在线自救并筛选恢复轨迹回流模型微调，最后通过自动化回归门禁决定合入或回滚**。

---

## 1. 系统架构（Closed-Loop Architecture）

```mermaid
flowchart LR
    subgraph Env["1. 仿真执行与物流故障注入 (EmbodiedEnv + FaultInjector)"]
        SIM["MuJoCo LIBERO 抓放任务<br/>(Pick-and-Place into Basket)"]
        FAULT["可控物流异常注入<br/>(低摩擦打滑 / 动作扰动 / 腕部偏移)"]
    end

    subgraph Policy["2. 通用 VLA 执行接口 (VLAPolicy)"]
        VLA["LeRobot π0.5 / SmolVLA<br/>或 OpenPI WebSocket PolicyServer"]
    end

    subgraph Harness["3. Agent Harness 核心闭环"]
        MON["在线监控与自动评估<br/>(夹爪状态 + 位移停滞 + 终态校验)"]
        DIAG["VLM 失败诊断医生<br/>(4帧时序连环画 + Qwen2.5-VL)"]
        ROUTER{"分层改进路由<br/>Harness层 vs. 模型层"}
        HFIX["Harness 层在线恢复<br/>(安全抬升复位 + 清空动作队列 + 重抓)"]
        MFIX["模型层数据回流<br/>(RECAP 风格优势标注 + LeRobot 轨迹筛选)"]
    end

    subgraph Gate["4. 回归守门员 (Regression Gate)"]
        REG["标准集防退化 + 异常集涨分检验<br/>→ MERGE 或 ROLLBACK"]
    end

    VLA --> SIM
    FAULT --> SIM
    SIM --> MON
    MON -- "在线异常拦截" --> HFIX --> VLA
    MON -- "失败回合轨迹" --> DIAG --> ROUTER
    ROUTER -- "流程/状态异常" --> HFIX
    ROUTER -- "底层接触手感缺陷" --> MFIX --> REG
    HFIX --> REG
```

---

## 2. 核心模块说明

| 模块路径 | 核心职责 | 关键设计 |
| :--- | :--- | :--- |
| `src/evosort/envs/base.py` & `libero_env.py` | 仿真器解耦抽象接口与 LIBERO (MuJoCo) 适配器 | 自动处理无头 Linux `MUJOCO_GL=egl` 渲染与 LIBERO 180° 视角翻转对齐，预留 Isaac Lab (`LeIsaac`) 同接口扩展位。 |
| `src/evosort/envs/fault_injector.py` | 物流分拣故障压力测试集 | 注入 `grasp_slip`（调低摩擦系数 + 搬运中途滑脱）、`execution_perturbation`（腕部偏移 + 动作扰动）、`compound_stress`（复合干扰）。 |
| `src/evosort/policies/` | 通用 VLA 执行器接口 | 同时支持本地 PyTorch **LeRobot ($\pi_{0.5}$ / `SmolVLA`)** 与远程 **Physical-Intelligence `openpi` WebSocket PolicyServer**。 |
| `src/evosort/harness/evaluator.py` | 在线执行监控与自动评估 | 结合 Franka 夹爪开合宽度的抓持状态机与末端执行器（EEF）位移停滞检测，实时捕捉半途滑脱、碰撞卡死与超时停滞。 |
| `src/evosort/harness/diagnostician.py` | 多模态 VLM 失败诊断医生 | 抽取 4 帧带时间戳的时序关键帧拼接图，支持本地 **`Qwen2.5-VL-7B-Instruct`**、OpenAI 兼容 API 与物理遥测混合归因，输出结构化 JSON 诊断单（4 类失败 + 修复层建议）。 |
| `src/evosort/harness/recovery_router.py` | 分层恢复路由器 | 针对抓滑/碰撞/超时触发安全抬升复位原语（Reset Primitive）、清空 VLA 过期 Action Chunk 队列并重新触发抓取。 |
| `src/evosort/harness/data_curator.py` | 自进化轨迹筛选与标注器 | 借鉴 $\pi^{*}_{0.6}$ RECAP 思路，自动给轨迹打上 `positive_recovery` / `positive` / `negative` 优势标签并导出为后续微调清单（`manifest.jsonl` + `.npz`）。 |
| `src/evosort/regression/gate.py` | 自动化回归门禁 | 严格校验“标准无干扰集不退化（$\Delta \ge -2\%$）且异常压力集显著提升（$\Delta \ge +5\%$）”，自动输出 **MERGE** 或 **ROLLBACK** 决策报告。 |

---

## 3. 实验结果（在 NVIDIA RTX PRO 6000 96G 上 90 回合实测）

我们在 `LIBERO-Object`（5 个典型桌面分拣入篮任务：`alphabet_soup`、`cream_cheese`、`salad_dressing`、`bbq_sauce`、`ketchup` × 每任务 3 初始状态 = 15 回合/组）上，使用开源 Flow-Matching VLA（`lerobot/smolvla_libero`）对比了 **Baseline 裸跑** 与 **EvoSort Agent Harness（v1 开环抬升复位 vs. v2 闭环分布内 Home-Pose P-Control 复位）**：

### 3.1 定量对比与自动化回归门禁结果

| 评测集（各 15 回合） | 模拟物流场景 | Vanilla VLA Baseline | EvoSort Harness v1<br>*(开环抬升)* | EvoSort Harness v2<br>*(闭环 Home-Pose P-Control)* | 增益 ($\Delta$) | Regression Gate 决策 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`clean`**（标准回归集） | 正常分拣入篮 | 86.7% (13/15) | 93.3% (14/15) | **93.3% (14/15)** | **+6.7%** | ✅ 无退化（反涨） |
| **`execution_perturbation`** | 腕部标定偏移 + 动作噪声 | 93.3% (14/15) | — | **100.0% (15/15)** | **+6.7%** | **✅ MERGE APPROVED** |
| **`grasp_slip`** | 低摩擦打滑（0.35×）+ 中途滑脱 | 40.0% (6/15) | 40.0% (6/15) | 33.3% (5/15) | -6.7% | **⛔ ROLLBACK** |

### 3.2 核心研究发现：哪些问题该在 Harness 层解决，哪些必须走模型层？

这组 90 回合真实对比实验直接刻画了具身自进化系统中 **Harness 层 vs. 模型层** 的清晰能力边界：

1. **Harness 层可高效修复的问题（`clean` 86.7% $\rightarrow$ 93.3%，`execution_perturbation` 93.3% $\rightarrow$ 100.0%，`✅ MERGE`）**：
   - 面对初始位姿偏差、执行噪声与轻微放置偏差，目标物体仍处于策略训练分布内。通过在线监控器捕捉停滞/空爪异常、用闭环 P-Control 将机械臂平滑归位至分布内初始抓取姿态并清空过期 Action Chunk 队列，Harness 在**零训练成本**下即可稳定救回失败回合（如 `Task 2 ep=2` 经 2 次恢复后成功入篮）。
2. **纯 Harness 无法突破、必须回流模型层微调的问题（`grasp_slip` 40.0% $\rightarrow$ 33.3%，`⛔ ROLLBACK`）**：
   - 当包裹在搬运中途打滑跌落，物体会翻倒或滚落到桌面边缘/篮子旁等**策略从未见过的 OOD 姿态**，且低摩擦表面（`0.35×`）对夹爪接触力提出更高要求。此时单纯在 Harness 层复位重抓无法教会模型“如何扶正或抓取翻倒的低摩擦包裹”。
   - **回归门禁（`RegressionGate`）准确拦截了无效的 Harness 补丁并触发 `ROLLBACK`**；同时 `TrajectoryDataCurator` 已自动将本次运行中的 `positive_recovery` 与 `negative` 轨迹整理至 `results/exp_v2/curated_trajectories/manifest.jsonl`，可直接通过 `scripts/run_lora_finetune.sh` 进入下一轮模型层 LoRA / RECAP 后训练！

### 3.3 防特权信息泄露审计与严格零泄露重测（`exp_v3_zero_leak`）

在完成早期原型迭代后，我们对 Harness 代码进行了严格的 **Sim2Real 防特权信息泄露（Zero Oracle Leakage）审计**：
- **发现与修复**：彻底移除了 `evaluator.py` 和 `diagnostician.py` 中对仿真器故障注入标签 `info["fault_event"]` 的任何读取，确保在线监控与离线诊断 **100% 仅依赖真机同样可观测的本体遥测（Franka 夹爪指距 `gripper_qpos`、末端位姿 `eef_pos`、动作幅值）与相机视觉帧**，并在 `tests/test_harness_components.py` 中新增 `test_zero_oracle_leakage_in_harness()` 自动化守门测试防止回归引入。
- **严格零泄露 90 回合重测结果（`results/exp_v3_zero_leak/`）**：

| 评测集（各 15 回合，零泄露纯本体信号） | Vanilla Baseline | Zero-Leakage Harness | 在线触发次数 | Regression Gate 决策 |
| :--- | :---: | :---: | :---: | :---: |
| **`clean`**（标准回归集） | 93.3% (14/15) | 86.7% (13/15) | 2 次 | ⛔ 标准集掉 1 局（-6.7%） |
| **`execution_perturbation`**（手抖/偏移） | 93.3% (14/15) | 93.3% (14/15) | 2 次 | ⛔ ROLLBACK |
| **`grasp_slip`**（0.35× 低摩擦 + 滑脱） | 40.0% (6/15) | 40.0% (6/15) | **15 次** | ⛔ ROLLBACK |

- **大规模低方差验证（300 回合，全套 10 任务 × 5 局 = 50 局/组，严格零泄露，`results/exp_v4_50ep/`）**：

| 评测集（全 10 任务 × 5 局 = 50 局/组） | Vanilla Baseline | Zero-Leakage Harness | 变化 ($\Delta$) | 在线触发次数 | Regression Gate 决策 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`clean`**（标准回归集） | **90.0%** (45/50) | 86.0% (43/50) | -4.0% (-2 局) | 13 次 | ❌ 标准集退化（> -2%） |
| **`execution_perturbation`**（手抖/偏移） | **90.0%** (45/50) | 86.0% (43/50) | -4.0% (-2 局) | 15 次 | **⛔ ROLLBACK** |
| **`grasp_slip`**（0.35× 低摩擦 + 滑脱） | **44.0%** (22/50) | 38.0% (19/50) | -6.0% (-3 局) | **54 次** | **⛔ ROLLBACK** |

- **300 回合大规模实测的核心科研结论**：
  1. **小样本（15 局）易出方差假象，大样本（50 局）+ 回归门禁才能暴露真实负优化**：在 15 局小样本下，单局 6.7% 的随机波动容易让启发式规则呈现出表面提分（`exp_v2`）；扩大至全套 10 任务 50 局并彻底去除特权标签后，过早触发（`min_step=75`）的 `v2` 在强基线（90.0%）上暴露出 **-4.0% ~ -6.0%** 的真实退化，`RegressionGate` 准确全部拦截触发 `ROLLBACK`。
  2. **异常检测有效，且诊断直指改进方向**：分析 `v2` 误触发日志发现，正常任务在 120~140 步即可完成，75 步触发导致误伤 2 局正常回合。

- **针对 `v2` 误伤根因升级 `v3`（超时守卫 `min_step=155` + `max_recoveries=1`，100% 零泄露）全 4 组完整矩阵实测（`results/exp_v5_v3_50ep/`，50 局/组）**：

| 评测集（全 10 任务 × 5 局 = 50 局/组，零泄露） | Vanilla Baseline | Harness v2<br>*(75步触发)* | **EvoSort Harness v3**<br>*(155步超时守卫)* | `v3` 触发次数 | Regression Gate (`v3`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`clean`**（标准回归集） | 90.0% (45/50) | 86.0% (43/50) | **92.0%** (46/50, **+2.0%**) | **6** *(v2: 13)* | ✅ PASS（零退化反涨） |
| **`approach_deflection`**（强接近碰撞偏移） | 4.0% (2/50) | — | **18.0%** (9/50, **+14.0%, 4.5×**) | 47 *(救回 6 局)* | **✅ MERGE APPROVED** |
| **`execution_perturbation`**（轻度随机抖动） | 90.0% (45/50) | 86.0% (43/50) | 86.0% (43/50, -4.0%) | **6** *(v2: 15)* | ⛔ ROLLBACK（已近基线天花板） |
| **`grasp_slip`**（0.35× 低摩擦中途滑脱） | 44.0% (22/50) | 38.0% (19/50) | **40.0%** (20/50, -4.0%) | **30** *(v2: 54)* | ⛔ ROLLBACK（需模型层后训练） |

> 完整 50 局零泄露回归报告见：[regression_report_deflection.md](results/exp_v5_v3_50ep/regression_report_deflection.md)（`✅ MERGE`）、[regression_report_perturbation.md](results/exp_v5_v3_50ep/regression_report_perturbation.md) 与 [regression_report_grasp_slip.md](results/exp_v5_v3_50ep/regression_report_grasp_slip.md)（`⛔ ROLLBACK`）。`v3` 相比 `v2` 在所有场景上均将触发次数砍半、彻底消除标准集退化并在强接近偏移上获得 **4.5×** 提升；同时再次印证低摩擦翻倒（`grasp_slip`）等 OOD 接触难题需通过沉淀轨迹清单（`manifest.jsonl`）交由下游 **模型层 LoRA / RECAP 后训练**（`scripts/run_lora_finetune.sh`）解决。

### 3.4 诊断关键帧可视化样例（4 帧时序连环画）

* **Harness v2 在线自救成功样例（`execution_perturbation` Task 2 ep=2，2 次复位后成功入篮）**：
  ![Harness Recovery Success](results/exp_v2/keyframes/harness_execution_perturbation_libero_object_t2_s2_strip.png)
* **低摩擦滑脱 OOD 翻倒失败样例（被归因为 `GRASP_SLIP -> HYBRID_HARNESS_AND_MODEL` 并回流至微调清单）**：
  ![Grasp Slip Failure](results/exp_v2/keyframes/harness_grasp_slip_libero_object_t0_s1_strip.png)

> 完整自动化回归报告见：[results/exp_v2/regression_report_perturbation.md](results/exp_v2/regression_report_perturbation.md)（`✅ MERGE`）与 [results/exp_v2/regression_report.md](results/exp_v2/regression_report.md)（`⛔ ROLLBACK`）。

---

## 4. 快速复现指南

### 4.1 环境安装（Linux GPU 服务器：RTX 4090 / RTX PRO 6000 / H100）
```bash
bash scripts/setup_server_env.sh
conda activate evosort
```

### 4.2 运行单元测试（Mac / Linux 均可，无需 GPU）
```bash
PYTHONPATH=src python tests/test_harness_components.py
```

### 4.3 运行闭环对比实验（Baseline vs. EvoSort Harness）
```bash
# 1. 标准无干扰基线 vs. Harness 回归验证
MUJOCO_GL=egl python scripts/run_eval_loop.py \
  --policy-type pi05 --pretrained lerobot/pi05_libero_finetuned \
  --suite libero_object --task-ids 0 1 2 --episodes-per-task 2 \
  --fault clean --mode baseline --output-dir results/exp_v1

MUJOCO_GL=egl python scripts/run_eval_loop.py \
  --policy-type pi05 --pretrained lerobot/pi05_libero_finetuned \
  --suite libero_object --task-ids 0 1 2 --episodes-per-task 2 \
  --fault clean --mode harness --output-dir results/exp_v1

# 2. 物流打滑故障集：Baseline 裸跑 vs. EvoSort Harness 自救 + Qwen2.5-VL 诊断
MUJOCO_GL=egl python scripts/run_eval_loop.py \
  --policy-type pi05 --pretrained lerobot/pi05_libero_finetuned \
  --suite libero_object --task-ids 0 1 2 --episodes-per-task 2 \
  --fault grasp_slip --mode baseline --vlm-backend qwen25_vl_local --output-dir results/exp_v1

MUJOCO_GL=egl python scripts/run_eval_loop.py \
  --policy-type pi05 --pretrained lerobot/pi05_libero_finetuned \
  --suite libero_object --task-ids 0 1 2 --episodes-per-task 2 \
  --fault grasp_slip --mode harness --vlm-backend qwen25_vl_local --output-dir results/exp_v1

# 3. 自动化回归门禁（决定 MERGE 或 ROLLBACK）
python scripts/run_regression_gate.py \
  --standard-baseline results/exp_v1/report_baseline_clean.json \
  --standard-candidate results/exp_v1/report_harness_clean.json \
  --fault-baseline results/exp_v1/report_baseline_grasp_slip.json \
  --fault-candidate results/exp_v1/report_harness_grasp_slip.json \
  --out-md results/exp_v1/regression_report.md
```
