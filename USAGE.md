# Quant Panel 使用指南

## 快速开始（5 分钟上手）

### 1. 环境准备

确保已安装：
- Python 3.10+
- MiniQMT 客户端（已安装并能正常运行）

```bash
# 创建虚拟环境
python -m venv venv

# Windows 激活
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置账户

复制配置模板：

```bash
copy config.example.yaml config.yaml
```

编辑 `config.yaml`，填写你的信息：

```yaml
accounts:
  - id: "YOUR_ACCOUNT_ID"
    client_path: "F:/XtItQMT/userdata_mini"

schedule:
  collect_time: "15:05"

email:
  smtp_host: "smtp.qq.com"
  smtp_port: 465
  username: "your_email@qq.com"
  password: "your_auth_code"
  to: "your_email@qq.com"

storage:
  db_path: "data/quant_panel.db"
```

**获取 QQ 邮箱授权码**：
1. 登录 QQ 邮箱网页版
2. 设置 → 账户 → 开启 SMTP 服务
3. 生成授权码（一串 16 位字符）

### 3. 验证安装

运行验证脚本：

```bash
python verify_setup.py
```

这将检查：
- ✅ 配置文件是否正确
- ✅ 数据库是否能正常创建
- ✅ MiniQMT 是否可连接
- ✅ 邮件配置是否有效

## 日常使用

### 查看当前资产（实时）

```bash
# 查看默认账户
python cli.py current

# 查看指定账户
python cli.py current --account YOUR_ACCOUNT_ID
```

输出示例：
```
账户：YOUR_ACCOUNT_ID
总资产：¥150,000.00
持仓市值：¥100,000.00
可用资金：¥50,000.00

持仓 (5 只股票):
  1. 沪深 300ETF (510300.SH): 1,000 股，¥35,000.00
  2. 中证 500ETF (510500.SH): 800 股，¥28,000.00
  ...
```

### 手动采集数据

```bash
# 采集所有账户
python cli.py collect

# 采集指定账户
python cli.py collect --account YOUR_ACCOUNT_ID
```

**注意**：
- 需要在交易时间或收盘后执行
- MiniQMT 必须正在运行
- 同一账户同一天多次执行会更新数据

### 生成报告

```bash
# 生成 HTML 报告（保存到文件）
python cli.py report

# 指定账户
python cli.py report --account YOUR_ACCOUNT_ID
```

报告文件：`report_YOUR_ACCOUNT_ID_2026-04-02.html`

### 发送邮件报告

```bash
# 生成并发送邮件
python cli.py send-report

# 指定账户
python cli.py send-report --account YOUR_ACCOUNT_ID
```

邮件主题：`[资产日报] YOUR_ACCOUNT_ID | 2026-04-02 | +3,400`

### 查看历史数据

```bash
# 查看最近 30 天
python cli.py history --account YOUR_ACCOUNT_ID

# 查看最近 90 天
python cli.py history --account YOUR_ACCOUNT_ID --days 90
```

输出示例：
```
账户：YOUR_ACCOUNT_ID (最近 30 天)
日期         总资产          日变动        变动%
--------------------------------------------------
2026-03-03   ¥146,600       +0           +0.00%
2026-03-04   ¥147,200       +600         +0.41%
...
2026-04-02   ¥150,000       +1,200       +0.81%
```

### 启动自动定时任务

```bash
# 启动调度器（持续运行，等待每天的采集时间）
python scheduler.py

# 立即执行一次采集（用于测试或补采）
python scheduler.py --once

# 检查今日是否为交易日
python scheduler.py --check
```

这将：
- 每天 15:05 自动采集数据（仅交易日运行）
- 自动生成并发送邮件报告
- 持续运行直到按 Ctrl+C 停止

**节假日自动识别**：系统会读取 `data/trading_calendar_YYYY.csv` 文件，自动跳过节假日和周末。

**日历缺失警告**：如果缺少当年的交易日历文件，发送邮件时会添加警告提示，但仍会尝试采集。

**建议**：将此命令添加到开机启动，保持后台运行。

## 完整工作流程

### 第一次使用

```bash
# 1. 验证配置
python verify_setup.py

# 2. 测试实时查询（确保 MiniQMT 已启动）
python cli.py current

# 3. 手动采集今天数据
python cli.py collect

# 4. 生成并查看报告
python cli.py report

# 5. 测试邮件发送
python cli.py send-report
```

### 每日自动运行

```bash
# 启动定时任务（只需执行一次，会常驻后台）
python scheduler.py
```

然后每天 15:05 你会自动收到邮件报告。

### 手动补充数据

如果某天定时任务没运行（比如电脑关机）：

```bash
# 启动 MiniQMT
# 然后手动采集
python cli.py collect

# 或者使用 scheduler 的 --once 参数（推荐）
python scheduler.py --once

# 发送补发的报告
python cli.py send-report
```

**交易日检查**：会自动检查今日是否为交易日，如果不是会发出警告但仍会执行。

## 常见问题

### Q: 提示 "Not connected to MiniQMT"
**A**:
- 检查 MiniQMT 是否已启动
- 检查 `client_path` 配置是否正确
- 尝试重启 MiniQMT

### Q: 邮件发送失败
**A**:
- 检查邮箱和授权码是否正确
- 检查是否开启 SMTP 服务
- 部分邮箱（如 Gmail）需要应用专用密码

### Q: 采集的数据为空
**A**:
- 确保在交易时间或收盘后采集
- 检查账户 ID 是否正确
- 查看 MiniQMT 中是否能正常看到资产数据

### Q: 如何修改定时时间？
**A**: 编辑 `config.yaml` 中的 `schedule.collect_time`，格式为 `"HH:MM"`（24 小时制）

### Q: 如何添加更多账户？
**A**: 在 `config.yaml` 的 `accounts` 列表中添加：

```yaml
accounts:
  - id: "YOUR_ACCOUNT_ID"
    client_path: "F:/XtItQMT/userdata_mini"
  - id: "新账户 ID"
    client_path: "F:/新路径/userdata_mini"
```

### Q: 数据库文件在哪里？
**A**: 默认在 `data/quant_panel.db`，可以用 SQLite 浏览器打开查看。

### Q: 如何备份数据？
**A**: 直接复制 `data/quant_panel.db` 文件即可。

## 目录结构说明

```
quant-panel/
├── config.yaml              # 你的配置（隐私，不上传 git）
├── config.example.yaml      # 配置模板
├── data/
│   └── quant_panel.db       # SQLite 数据库（自动创建）
├── venv/                    # 虚拟环境
├── quant_panel/             # 核心代码
│   ├── db.py               # 数据库操作
│   ├── collector.py        # MiniQMT 采集
│   ├── report.py           # 报告生成
│   └── email_sender.py     # 邮件发送
├── cli.py                   # 命令行工具
├── scheduler.py             # 定时任务
└── tests/                   # 测试代码
```

## 安全提示

1. **不要上传 config.yaml 到 Git** - 已添加到 .gitignore
2. **不要泄露邮箱授权码** - 相当于邮箱密码
3. **本系统只读** - 不会进行任何交易操作
4. **本地存储** - 所有数据保存在本地，不会上传到云端

## 获取帮助

```bash
# 查看 CLI 帮助
python cli.py --help

# 查看具体命令帮助
python cli.py collect --help

# 运行测试
python -m pytest tests/ -v
```
