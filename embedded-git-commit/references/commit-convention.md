# 嵌入式固定多行 Commit 模板与 Change Type 规范

本模板采用固定纯文本结构（不含 `<Jira ID>`），字段名称、大小写与先后顺序均固定，**全文不允许任何空行**，每行一个字段，结尾保留单个 LF 换行。

## 1. 模板结构

```text
<项目><功能块>:修改说明
<Change Type>:new requirements
<Change Reason>:实际修改原因
<Root Cause>:已核实根因或现状说明
<Solution>:最终代码改动摘要
<AI-Tool-Used>:Y/N
<AI-Tool-Scenario>:Code Generation / Code Inspection / Code Refactoring / Test Case / Design Document / Other
<AI-Tool-Detail>:实际 AI 参与细节（未使用时填“未使用 AI 工具”）
<Affected Function Name>:受影响的函数或模块
<Applicable Project>:适用项目与硬件平台
<RN>:Y/N
<RN description>:Release Notes 说明（RN=N 时默认填“无”）
<<<Test Notes>>>
<Test-Proposal>:Y/N
范围：实际验收范围
步骤：可复现测试步骤
预期：可观察的预期结果
<Stress-Test>:Y/N
<HW-Test>:Y/N
```

> 当 `<Test-Proposal>:N`（纯非运行时文档/配置改动）时，**必须省略** `范围：`、`步骤：`、`预期：` 三行；当 `<Test-Proposal>:Y` 时三行必须齐全。

---

## 2. `<Change Type>` 区分规则（重点）

必须依据本次提交的**核心交付意图与真实 diff** 选择唯一枚举值，不得混用：

| `<Change Type>` | 适用场景 | 判定要点与示例 |
| --- | --- | --- |
| `new requirements` | **新增功能 / 新模块 / 新需求** | 原先不存在该功能、外设驱动、RTOS 任务/队列、协议指令或接口。例如：新增 `BSP/led` 队列任务、新增按键长按识别、新增 OTA 校验流程。*若为实现新需求顺带整理了局部代码，仍归为 `new requirements`。* |
| `bug fix` | **修复缺陷 / 异常 / 回归问题** | 修复已有功能不符合预期的错误行为，如死锁、队列溢出、空指针、按键误触发、中断优先级配置错误、DMA 丢包、内存泄漏。`<Root Cause>` 必须写清实际根因。 |
| `refactor` | **纯代码重构 / 解耦** | **不新增对外功能，也不修复已知 Bug**，仅优化模块划分、代码分层、目录解耦或可读性（如仅将原有逻辑从 `main.c` 拆到 `bsp_key.c`）。 |
| `perf` | **性能优化** | 不改变业务功能前提下，优化内存占用（如零拷贝队列）、执行耗时、中断响应延迟或低功耗电流。 |
| `docs` | **纯文档与注释** | 仅修改 `README.md`、设计文档、Doxygen 注释，不涉及可执行代码逻辑。 |
| `test` | **纯测试代码** | 仅新增或修改单元测试、Mock 用例或测试脚本。 |
| `build` | **构建与工程配置** | 仅调整 Keil `.uvprojx`、CMake、Makefile、分散加载脚本 `.sct` 或第三方库版本。 |
| `chore` | **工程杂项维护** | 仅调整 `.gitignore`、格式化配置、辅助脚本等不影响产物逻辑的杂项。 |

### 快速判定口诀（防误判）
1. **有没有解决一个已有功能的错误？** → 有，优先看是否 `bug fix`；
2. **有没有交付原先没有的新功能/新模块？** → 有，选 `new requirements`；
3. **既没加功能也没修 Bug，只是整理代码结构？** → 选 `refactor`；
4. **只是改文档 / 测试 / 编译配置 / `.gitignore`？** → 分别选 `docs` / `test` / `build` / `chore`。

---

## 3. 其余字段校验约束（由 `safe_commit.py check` 强制执行）

1. **首行**：必须为 `<项目><功能块>:修改说明`，两个独立尖括号，项目与功能块内不得包含 `<`、`>`、`:`，冒号后**不加空格**且说明非空。
2. **无 `<Jira ID>`**：模板不包含 `<Jira ID>` 行，混入将被拦截。
3. **无空行与尾随空白**：全文不得出现任何空行、Markdown 围栏（```` ``` ````）或行尾空格/制表符。
4. **AI 字段联动**：
   - `<AI-Tool-Used>:N` 时，`<AI-Tool-Scenario>` 必须为 `N/A`；
   - `<AI-Tool-Used>:Y` 时，`<AI-Tool-Scenario>` 为以下枚举之一或多个（以 ` / ` 分隔且不重复）：`Code Generation`、`Code Inspection`、`Code Refactoring`、`Test Case`、`Design Document`、`Other`。
5. **RN 字段联动**：未明确要求时 `<RN>` 默认 `N`、`<RN description>` 填 `无`；若 `<RN>:Y`，`<RN description>` 不得为 `无`。
6. **测试字段**：`<Test-Proposal>` 表示测试建议是否适用（运行时改动一般为 `Y`），不代表已测；`<Stress-Test>` 与 `<HW-Test>` 仅在实际完成对应测试时填 `Y`，否则填 `N`。

---

## 4. `render` 命令 JSON 输入示意

```json
{
  "project": "09_FreeRTOS_Queue_Led",
  "module": "BSP_Key_Led",
  "summary": "新增LED队列任务并解耦按键任务模块",
  "changeType": "new requirements",
  "changeReason": "将按键任务从main.c解耦至BSP/key并新增LED队列控制模块",
  "rootCause": "原有按键任务耦合在main.c中且缺少独立LED队列任务",
  "solution": "新增BSP/led模块并迁移key_task_func至BSP/key，在main.c串联队列通信",
  "aiToolUsed": true,
  "aiToolScenarios": ["Code Inspection"],
  "aiToolDetail": "使用AI审阅代码差异、排查编译产物并生成规范提交文案",
  "affectedFunctionName": "main / StartDefaultTask / key_task_func / led_task_func / led_on_off",
  "applicableProject": "09_FreeRTOS_Queue_Led (STM32F411 FreeRTOS)",
  "rn": false,
  "testProposal": true,
  "testScope": "STM32F411开发板按键扫描与LED队列翻转",
  "testSteps": "1. 编译烧录；2. 按下按键观察串口日志及LED变化",
  "testExpected": "队列收发日志正常且板载LED同步翻转",
  "stressTest": false,
  "hwTest": false
}
```
