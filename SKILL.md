---
name: c-drive-cleaner
description: C盘空间清理助手。安全扫描C盘空间占用、识别可清理项目、分步执行清理。当用户提到"C盘清理"、"磁盘空间不足"、"C盘满了"、"清理垃圾"、"磁盘清理"、"free up C drive"、"clean C drive"等关键词时触发此技能。采用两阶段安全机制：先只读扫描展示结果，用户确认后才执行清理操作。
agent_created: true
---

# 磁盘清理

## 概述

安全、分步地帮助用户清理磁盘空间。核心原则：**先扫描后清理、用户确认才执行、回收站优先**。

## 工作流程

### 第一步：扫描（只读，不修改任何文件）

根据用户需求选择扫描模式：

| 模式 | 适用场景 | 命令 |
|------|----------|------|
| **deep**（默认） | C盘深度扫描 | `disk_scan.py deep` |
| **all** | 全盘扫描（含所有驱动器） | `disk_scan.py all` |
| **quick** | C盘快速扫描 | `disk_scan.py quick` |

执行扫描：
```bash
python "c-drive-cleaner\scripts\disk_scan.py" deep
```

输出JSON结构：
- `disk`: 磁盘使用概况（total_gb/used_gb/free_gb/used_pct）
- `items[]`: 各扫描项，统一字段：
  - `name`: 项目名称
  - `path`: 路径
  - `size_bytes` / `size_readable`: 大小
  - `file_count`: 文件数
  - `risk`: 风险等级（low/medium/high）
  - `category`: 类别
  - `description`: 说明
- `summary`: 汇总（可清理总量/各级别数量）

**全盘模式（all）** 输出按盘符分组的对象，每个盘包含 disk/items/cleanable_bytes/cleanable_readable。

### 第二步：展示与确认

扫描结果按风险等级分组展示：

| 风险 | 说明 | 操作建议 |
|------|------|----------|
| 🟢 低 | 临时文件、浏览器缓存、缩略图缓存、回收站 | 可直接清理 |
| 🟡 中 | 应用缓存、浏览器数据、开发工具缓存、系统缓存 | 谨慎清理，确认不含重要数据 |
| 🔴 高 | 用户数据、大型文件夹、WinSxS | 仅展示，由用户决定 |

**展示规则：**
- 列出每个项目的名称、路径、大小、说明
- 按大小降序排列
- 标注预计可释放总量
- 询问用户要清理哪些项目（用 AskUserQuestion 让用户选择）

### 第三步：执行清理

用户确认后，逐项执行清理。提供两种删除策略：

**策略1：回收站删除（优先）**
```bash
python "c-drive-cleaner\scripts\clean_c_drive.py" clean_dir "<path>" recycle_bin
```

**策略2：永久删除（回收站失败时回退，需用户明确确认）**
```bash
python "c-drive-cleaner\scripts\clean_c_drive.py" clean_dir "<path>" permanent
```

**其他操作：**
```bash
# 清空回收站
clean_c_drive.py empty_recycle_bin

# 启动Windows磁盘清理工具
clean_c_drive.py disk_cleanup
```

**清理执行流程：**
1. 对每个用户确认的清理项，先尝试回收站删除
2. 如果回收站操作失败（沙箱/权限问题），告知用户并请求确认永久删除
3. 用户确认后执行永久删除
4. 每项清理后汇报结果
5. 全部完成后重新检查磁盘空间

### 第四步：确认效果

清理完成后，重新检查磁盘空间：
```bash
python -c "import shutil; t,u,f=shutil.disk_usage('C:\\\\'); print(f'总量{t/1024**3:.1f}GB | 已用{u/1024**3:.1f}GB | 可用{f/1024**3:.1f}GB | 使用率{u/t*100:.1f}%')"
```

展示清理前后对比。

## 安全规则

### 绝对禁止
1. **禁止删除系统关键目录**：`C:\Windows\System32`、`C:\Windows\SysWOW64`、`C:\Program Files`、`C:\Program Files (x86)`、`C:\ProgramData`、`C:\Users`、`C:\Windows`
2. **禁止跳过确认** — 任何清理操作前必须展示将要删除的内容并获得用户确认
3. **禁止删除受保护文件**：`.sys`、`.dll`、`.drv`、`.inf` 扩展名

### 操作规范
1. **回收站优先** — 所有删除操作优先尝试回收站，回收站不可用时请求用户确认永久删除
2. **永久删除需二次确认** — 当回收站失败需永久删除时，必须用 AskUserQuestion 单独确认，说明"不可恢复"
3. **禁止写脚本到磁盘** — 不在Windows上写含非ASCII路径的 .ps1/.bat 脚本文件
4. **逐项操作** — 每个清理项独立执行，一项完成后再做下一项

## 触发关键词

- C盘清理、磁盘清理、清理垃圾、C盘满了、磁盘空间不足
- free up C drive、clean C drive、disk cleanup
- 其他盘清理（自动切换到全盘扫描模式）

## 推荐的系统级清理方案

1. **存储感知**：设置→系统→存储→开启存储感知（自动定期清理）
2. **磁盘清理**：运行 `cleanmgr /d C`（含系统文件清理选项）
3. **DISM组件清理**：`dism /Online /Cleanup-Image /StartComponentCleanup /ResetBase`
4. **关闭休眠**：`powercfg /h off`（释放约4-8GB，需管理员权限）
5. **大文件迁移**：将大型应用/游戏安装到D盘或其他非系统盘

## 参考文档

详细的清理目标说明、风险等级和系统工具用法见 `references/cleanup_targets.md`。
