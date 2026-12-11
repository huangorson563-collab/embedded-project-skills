# embedded-project-organizer

面向 Windows 的嵌入式项目目录骨架初始化与资料安全归档 Skill（Python 3.9+ / PowerShell）。

## 解决什么问题

嵌入式项目往往同时包含需求文档、芯片手册、原理图/PCB、Keil/CubeMX 工程、厂商 SDK、发布固件、结构图与产线测试工具，文件散放极易丢失依赖或版本错乱。本 Skill 提供 **21 个固定工程分类目录**与安全归档脚本，按完整交付单元自动校验归档并维护项目 `README.md`。

## 主要功能

- **21 个标准分类目录**：覆盖项目管理（QFD / Pugh / DFMEA / 法规认证 / 知识产权 / Scrum / DevOps / Six Sigma / Jira）、参考文档、功能图谱、硬件（HDK / 原理图与 PCB）、发布固件、软件（SDK / 源码工程）、机械结构、产线测试（FCT）与研发工具，见 [layout.txt](layout.txt)。
- **完整交付单元归档**：保留 Keil/CubeMX 工程、SDK、EDA 设计包原有内部层级，归类规则见 [references/classification.md](references/classification.md)。
- **SHA-256 完整性校验与防覆盖**：归档前后核对文件哈希与空目录结构；内容相同自动去重跳过，内容不同递增重命名保留两份；遇到符号链接/重解析点主动拦截。
- **无损刷新项目 `README.md`**：自动更新固定分类说明与实际目录树，保留用户原有正文并检测失效的相对路径链接。

## 使用方法

```powershell
# 1) 初始化 21 个标准目录并刷新项目 README.md
python scripts/organize.py init "D:\Projects\MyEmbeddedProject"

# 2) 只读扫描（--details 逐项预览）
python scripts/organize.py scan "D:\Projects\MyEmbeddedProject"

# 3) 自动归档识别出的完整 SDK 与固件发布包，并按 JSON 清单归档其余资料
python scripts/organize.py apply "D:\Projects\MyEmbeddedProject" --auto --plan "D:\Temp\plan.json"
```

详细调用规范见 [SKILL.md](SKILL.md)。
