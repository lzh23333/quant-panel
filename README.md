# Quant Panel

个人量化交易资产监控系统，自动采集国金证券账户收盘数据并生成日报。

## 功能

- 📊 **自动采集**：每日 15:05 自动采集账户资产和持仓数据
- 📈 **资产趋势**：生成资产变化曲线图
- 📋 **持仓分析**：展示 Top 10 持仓及占比
- 📧 **邮件日报**：收盘后自动发送报告到邮箱
- 💬 **飞书推送**：通过飞书 Bot 发送交互卡片报告
- 🗄️ **本地存储**：SQLite 数据库保存历史数据

## 支持的账户

本项目支持多个国金证券账户，具体账户请在 `config.yaml` 中配置。

## 快速开始

### 1. 安装

```bash
# 克隆仓库
git clone <repository-url>
cd quant-panel

# 创建虚拟环境
python -m venv venv

# Windows
venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt
```

### 2. 配置

复制配置模板并修改：

```bash
copy config.example.yaml config.yaml
```

编辑 `config.yaml`：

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
  password: "your_auth_code"  # QQ 邮箱授权码
  to: "your_email@qq.com"

storage:
  db_path: "data/quant_panel.db"
```

### 3. 运行

**手动采集今天数据**：
```bash
python cli.py collect
```

**手动发送报告**（邮件）：
```bash
python cli.py send-report
```

**手动发送报告**（飞书 Bot）：
```bash
python cli.py send-feishu
```

**启动定时任务**（每天自动执行）：
```bash
python scheduler.py
```

## 飞书 Bot 配置（可选）

飞书 Bot 作为邮件之外的补充渠道，通过**交互卡片**推送每日摘要到你的飞书私聊。

### 第一步：创建飞书自建应用

1. 打开 [飞书开放平台](https://open.feishu.cn)，登录你的飞书账号
2. 点击「创建应用」→「企业自建应用」
3. 填写应用名称（如「量化面板」），创建

### 第二步：获取凭证并开通权限

进入应用管理页：

| 页面 | 操作 |
|------|------|
| **凭证与基础信息** | 复制 `App ID` 和 `App Secret` |
| **权限管理** | 搜索并开通：`im:message:send_as_bot`（发送消息）、`im:resource`（上传图片）、获取用户邮箱信息 |
| **应用功能 → 机器人** | 打开机器人开关 |

### 第三步：发布应用

点击顶部「创建版本」→ 填写版本号 → 「发布」。如果你只是自己用，可以保持「开发者模式」，不需要走审批流程。

### 第四步：获取你的飞书邮箱

飞书客户端 → 点击自己头像 → 查看个人信息 → 找到你的飞书绑定邮箱（如 `zhangsan@xxx.feishu.cn`）。

### 第五步：填写 config.yaml

```yaml
feishu:
  app_id: "cli_a1b2c3d4e5f6g7h8"     # 第一步拿到的 App ID
  app_secret: "AbCdEfGhIjKlMnOpQrSt"  # 第一步拿到的 App Secret
  receive_id_type: "email"            # 用邮箱告诉飞书发给谁
  receive_ids:
    - "zhangsan@xxx.feishu.cn"        # 你的飞书绑定邮箱
  chart_enabled: true                 # 是否在卡片中嵌入资产趋势图
  chart_days: 60                      # 趋势图包含多少天数据
```

### 测试

```bash
# 发到飞书
python cli.py send-feishu

# 也可以只发一个账户
python cli.py send-feishu --account YOUR_ACCOUNT_ID
```

成功后你的飞书会收到一张卡片，包含：

- 🟢/🔴 总资产 + 日涨跌
- 📈 资产趋势曲线图
- 📊 持仓 Top 10 表格
- 🤖 今日成交表格
- 💸 交易损耗合计
- 🗣️ 锐评

> **注意**：飞书发送是非致命的——即使飞书挂了，邮件照样发，定时任务不会报错。

## 报告内容示例

```
📊 账户 YOUR_ACCOUNT_ID - 2026-04-01

💰 今日概览
总资产：¥150,000.00 (+¥3,400 / +2.3%)

📈 资产趋势（近 30 天）
[资产变化曲线图]

📊 持仓 Top10
1. 沪深 300ETF    ¥35,000 (23%)
2. 中证 500ETF    ¥28,000 (19%)
...

🤖 今日成交
买入沪深 300ETF 500 股 (¥1,925)
卖出中证 500ETF 200 股 (¥1,100)
```

## 系统要求

- Windows（MiniQMT 仅支持 Windows）
- Python 3.10+
- 国金证券 MiniQMT 客户端

## 依赖

- `xtquant` - 国金证券量化接口
- `matplotlib` - 图表生成
- `jinja2` - 邮件模板
- `PyYAML` - 配置解析
- `schedule` - 定时任务

## 开发

```bash
# 安装开发依赖
pip install -r requirements-dev.txt

# 运行测试
pytest

# 运行指定测试
pytest tests/test_collector.py -v
```

## 注意事项

1. **MiniQMT 必须运行**：使用前确保 MiniQMT 客户端已启动
2. **只读模式**：本系统仅使用查询接口，不会进行任何交易操作
3. **本地存储**：所有数据保存在本地 SQLite 数据库中
4. **邮件授权码**：QQ 邮箱需要使用授权码而非登录密码

## License

Private - 个人使用
