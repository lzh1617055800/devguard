# DevGuard - AI-Powered Code Review & Technical Debt Management

**基于多Agent协作和长链推理的智能代码审查与技术债管理系统**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Anthropic](https://img.shields.io/badge/LLM-Anthropic%20Claude-orange.svg)](https://www.anthropic.com/)

## 项目概述

DevGuard 是一个 AI 驱动的自动化代码审查系统。它使用 **5 个专业 Agent** 协作完成从代码扫描到修复验证的完整闭环，并集成 **长链推理引擎** 进行深度代码分析——将复杂问题分解为多步骤推理链，逐步得出高置信度结论。

### 核心痛点

- **人工代码审查效率瓶颈**：大型项目的 PR 审查耗时数小时且标准不一致
- **技术债无声累积**：代码坏味、反模式、安全隐患在日常开发中被忽视
- **重构风险不可控**：缺乏系统化的影响分析，修复一个问题可能引发连锁故障
- **知识分布不均**：高级工程师的架构知识难以规模化应用

### 技术亮点

- ✅ **5 Agent 协作管道**：Scanner → Analyzer → Planner → Fixer → Reviewer
- ✅ **长链推理引擎**：多步骤因果溯源、依赖分析、影响评估
- ✅ **多模型分层调度**：Haiku 快速扫描 + Sonnet 深度分析 + Opus 架构推理
- ✅ **Token 预算管理**：实时追踪消耗，按预算自动调控
- ✅ **闭环验证系统**：5 步验证 Chain + 自动化测试回归检测

## 项目结构

```
devguard/
├── src/
│   ├── main.py                 # CLI 入口
│   ├── orchestrator.py         # 5 Agent 编排器
│   ├── agents/
│   │   ├── base.py             # Agent 基类（LLM集成）
│   │   ├── scanner.py          # 扫描Agent - 代码坏味检测
│   │   ├── analyzer.py         # 分析Agent - 架构深度推理
│   │   ├── planner.py          # 规划Agent - 重构计划生成
│   │   ├── fixer.py            # 修复Agent - 代码变更生成
│   │   └── reviewer.py         # 审查Agent - 变更验证
│   ├── chains/
│   │   ├── reasoning.py        # 长链推理引擎
│   │   └── verification.py     # 验证链（5步验证）
│   ├── tools/
│   │   ├── code_parser.py      # AST解析与代码度量
│   │   ├── git_ops.py          # Git集成
│   │   ├── test_runner.py      # 测试执行器
│   │   └── report_gen.py       # 报告生成（MD/JSON）
│   └── utils/
│       ├── config.py           # 配置管理
│       ├── logger.py           # 日志系统
│       └── token_tracker.py    # Token使用追踪
├── examples/
│   └── demo.py                 # 演示脚本
├── tests/                      # 单元测试
├── requirements.txt
└── .env.example
```

## 快速开始

### 1. 安装依赖

```bash
cd devguard
pip install -r requirements.txt
```

### 2. 配置 API Key

```bash
cp .env.example .env
# 编辑 .env，填入 ANTHROPIC_API_KEY
```

### 3. 运行分析

```bash
# 完整管道分析当前目录
python -m src.main analyze .

# 仅扫描模式
python -m src.main scan ./your-project

# 运行演示（分析自带示例代码）
python examples/demo.py --mode sample

# 查看代码统计
python -m src.main stats .
```

## 多 Agent 管道流程

```
用户输入 → Scanner Agent (扫描)
              ↓ findings
         Analyzer Agent (深度推理)
              ↓ risk_assessment
         Planner Agent (重构计划)
              ↓ plan
         Fixer Agent (生成修复)
              ↓ fixes
         Reviewer Agent (验证审批)
              ↓
         最终报告 + Token使用报告
```

### 各 Agent 职责

| Agent | 模型 | 职责 |
|-------|------|------|
| **Scanner** | Haiku | 快速扫描代码坏味、反模式、安全漏洞 |
| **Analyzer** | Opus | 深度架构推理、循环依赖检测、根因分析 |
| **Planner** | Sonnet | 生成分阶段重构计划，含风险和时间评估 |
| **Fixer** | Sonnet | 生成精准代码修复，保持行为不变 |
| **Reviewer** | Sonnet | 验证修复、回归测试、最终审批 |

### 长链推理示例

当检测到关键问题时，ReasoningEngine 分步骤推理：

```
Step 1: 识别受影响模块 → 确定直接和间接依赖
Step 2: 追溯根本原因 → 追溯设计决策或约束
Step 3: 评估系统性影响 → 分析跨模块交互
Step 4: 评估修复选项 → 权衡策略和风险
```

## 适用场景

- **日常开发**：PR 提交前自动扫描，拦截常见问题
- **技术债管理**：定期全库扫描，量化技术债并跟踪治理进度
- **重构辅助**：重构前进行影响分析，降低变更风险
- **安全审计**：检测硬编码密钥、SQL 注入、XSS 等安全问题
- **新人培训**：代码审查建议帮助团队统一编码标准

## License

MIT License
