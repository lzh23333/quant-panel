# Quant Panel

个人量化交易资产监控系统，自动采集国金证券账户收盘数据并生成日报。

## 功能

- 📊 **自动采集**：每日 15:05 自动采集账户资产和持仓数据
- 📈 **资产趋势**：生成资产变化曲线图
- 📋 **持仓分析**：展示 Top 10 持仓及占比
- 📧 **邮件日报**：收盘后自动发送报告到邮箱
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

**手动发送报告**：
```bash
python cli.py send-report
```

**启动定时任务**（每天自动执行）：
```bash
python scheduler.py
```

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
