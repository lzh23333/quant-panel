# Windows 定时任务配置说明

## 概述

本系统将 Windows 任务计划程序运行，每个工作日自动收集量化交易账户数据并发送日报。

## 文件说明

| 文件 | 说明 |
|------|------|
| `scheduler.py` | 主程序，执行数据收集和报告发送 |
| `run_daily_task.bat` | 批处理脚本，激活虚拟环境并运行 scheduler |
| `run_daily_task.vbs` | VBScript 脚本，隐藏窗口运行批处理（无 CMD 残留） |
| `install_task.bat` | 安装脚本，创建 Windows 任务计划（需管理员权限） |
| `logs/` | 日志文件目录（自动创建） |

## 快速开始

### 1. 安装定时任务

以管理员身份运行：
```
右键点击 install_task.bat → 以管理员身份运行
```

这将创建一个名为 `QuantPanel-Daily` 的任务，**每个工作日（周一至周五）15:10** 运行。

### 2. 手动测试

测试运行（不通过定时任务）：
```bash
python scheduler.py --daily
```

检查交易日状态：
```bash
python scheduler.py --check
```

### 3. 查看日志

日志文件位于 `logs/` 目录：
- 格式：`scheduler_YYYY-MM-DD.log`
- 轮转：单个文件最大 10MB，保留 30 个备份
- 查看当日日志：`notepad logs\scheduler_今天日期.log`

## 日志系统

### 日志配置

通过 `logging_config.yaml` 配置：

```yaml
[DEFAULT]
log_dir = logs              # 日志目录
log_level = INFO            # 日志级别
log_max_bytes = 10          # 单文件最大大小 (MB)
log_backup_count = 30       # 保留文件数量
```

### 日志级别

- `DEBUG`: 调试信息（详细）
- `INFO`: 一般信息
- `WARNING`: 警告信息
- `ERROR`: 错误信息
- `CRITICAL`: 严重错误

### 日志内容示例

```
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - ============================================================
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - QUANT-PANEL DAILY JOB STARTED
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - ============================================================
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - Start time: 2026-04-14 15:10:01.123456
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - Today's date: 2026-04-14
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - Day of week: Tuesday
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - Is trading day: True
2026-04-14 15:10:01 - quant_panel.scheduler - INFO - Trading calendar exists: True
2026-04-14 15:10:02 - quant_panel.scheduler - INFO - Processing account: YOUR_ACCOUNT_ID
2026-04-14 15:10:05 - quant_panel.scheduler - INFO - Asset saved: 1,234,567.89
2026-04-14 15:10:05 - quant_panel.scheduler - INFO - Positions saved: 5 stocks
2026-04-14 15:10:06 - quant_panel.scheduler - INFO - Report sent for YOUR_ACCOUNT_ID
2026-04-14 15:10:06 - quant_panel.scheduler - INFO - ============================================================
2026-04-14 15:10:06 - quant_panel.scheduler - INFO - QUANT-PANEL DAILY JOB COMPLETED
```

## 任务管理

### 查看任务状态

打开任务计划程序：
```
Win + R → 输入 taskschd.msc → 回车
```

找到任务：`QuantPanel-Daily`

### 手动触发任务

```cmd
schtasks /Run /TN "QuantPanel-Daily"
```

### 修改运行时间

1. 删除现有任务：
```cmd
schtasks /Delete /TN "QuantPanel-Daily" /F
```

2. 编辑 `install_task.bat` 中的 `TASK_TIME=15:10`

3. 重新运行安装脚本

### 禁用/启用任务

```cmd
schtasks /Change /TN "QuantPanel-Daily" /Disable
schtasks /Change /TN "QuantPanel-Daily" /Enable
```

## 工作原理

1. **Windows 任务计划程序** 在每个工作日 15:10 触发
2. **run_daily_task.vbs** 以隐藏窗口方式运行批处理（无 CMD 残留）
3. **run_daily_task.bat** 激活虚拟环境并调用 Python
4. **scheduler.py** 执行：
   - 检查是否为交易日（非周末、非节假日）
   - 如不是交易日，记录日志后退出
   - 如是交易日，收集数据并发送邮件报告
   - 所有操作记录到日志文件

## 交易日判断

程序会检查：
1. 是否为周一至周五
2. 是否在中国股市节假日（需 `data/trading_calendar_YYYY.csv` 文件）

## 故障排查

### 任务未执行

1. 检查任务计划程序中的任务状态
2. 查看日志文件 `logs/scheduler_日期.log`
3. 确认 MiniQMT 已启动并登录

### 日志显示 MiniQMT 不在线

确保：
1. 迅投极速交易终端已启动
2. 账户已登录
3. `client_path` 配置正确

### 邮件发送失败

1. 检查邮箱配置（config.yaml）
2. 确认网络连接正常
3. 查看日志中的详细错误信息

## 最佳实践

1. **日志管理**: 定期检查日志文件，系统自动保留最近 30 个日志文件
2. **测试**: 修改代码后，先用 `python scheduler.py --daily` 手动测试
3. **监控**: 每天检查是否收到邮件报告
4. **备份**: 定期备份 `data/quant_panel.db` 数据库
