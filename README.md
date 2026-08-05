# 🛒 SmartServiceBot - 电商智能客服助手

<div align="center">

[![Python Version](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-pinduoduo-orange)](https://www.pinduoduo.com/)

**基于 AI 的电商客服自动化解决方案 - 智能回复，高效服务**

</div>

---

## 📖 项目简介

SmartServiceBot 是一个专为拼多多平台设计的智能客服自动化工具。通过集成 AI 大语言模型和自动化流程，帮助商家实现 7×24 小时智能客服服务，显著提升客服效率和客户满意度。

> **📦 开源版本说明**：本仓库为精简开源版本，已移除调试文件、缓存文件、TypeScript 源码及冗余文档，保留核心功能与完整文档，便于快速部署与二次开发。

---

## ⚠️ 免责声明

**重要提示：在使用本软件前，请仔细阅读并理解以下声明：**

1. **第三方工具性质**
   - 本软件为第三方开发的辅助工具，**非拼多多官方产品**
   - 使用本工具可能违反拼多多平台规则或服务条款
   - 使用本工具可能导致账号被限制、封禁或其他处罚

2. **使用风险**
   - **使用本软件的一切风险由使用者自行承担**
   - 开发者不对使用本软件造成的任何损失负责
   - 包括但不限于：账号封禁、店铺处罚、经济损失等

3. **合法合规**
   - 请确保您的使用行为符合当地法律法规
   - 请遵守拼多多平台规则和使用条款
   - 建议仅用于学习研究目的

4. **功能限制**
   - 本软件不保证 100% 规避平台检测
   - 平台规则变化可能导致功能失效
   - 开发者不承诺持续维护或提供支持

5. **使用建议**
   - 建议在小号或测试账号上使用
   - 建议控制使用频率，避免异常操作
   - 请定期备份重要数据

**如果您不同意以上声明，请立即停止使用本软件！**

---

### 核心优势

- **🤖 AI 驱动** - 集成 OpenAI/DeepSeek/Kimi 等大语言模型，智能理解客户意图
- **⚡ 实时响应** - WebSocket 实时消息处理，秒级响应客户咨询
- **🧠 知识库增强** - 支持自定义知识库，提供精准的商品和服务信息
- **🔄 智能转接** - 自动识别复杂问题，无缝转接人工客服
- **📊 数据驱动** - 完善的日志和监控，助力服务优化

---

## ✨ 主要功能

### 🔐 账号管理
- 多店铺账号管理
- 自动登录和凭证管理
- 账号状态实时监控

### 💬 智能对话
- 实时消息接收和自动回复
- AI 智能生成回复内容
- 知识库检索增强回复质量
- 支持图片、商品卡片等多种消息类型

### 🎯 智能路由
- 关键词匹配和意图识别
- 复杂问题自动转人工
- 优先级队列管理
- 多店铺消息隔离

### 📊 系统监控
- 实时日志记录
- 系统运行状态监控
- 消息处理统计
- 性能指标追踪

---

## 🚀 快速开始

### 环境要求

- Python 3.11+
- Windows 10/11
- 稳定的网络连接

### 安装步骤

#### 1. 克隆项目

```bash
git clone https://github.com/yourusername/SmartServiceBot.git
cd SmartServiceBot
```

#### 2. 安装依赖

```bash
# 使用 uv 进行环境管理（推荐）
pip install uv
uv venv
uv sync

# 或使用 pip
pip install -r requirements.txt
```

#### 3. 安装浏览器驱动

```bash
uv run playwright install chrome
```

### 配置

#### 1. 复制配置文件

```bash
cp config.json.example config.json
```

#### 2. 编辑配置

编辑 `config.json`，配置以下信息：

```json
{
  "llm": {
    "model_name": "gpt-3.5-turbo",
    "api_key": "your-api-key",
    "api_base": "https://api.openai.com/v1"
  },
  "db_path": "./temp/agent.db",
  "prompt": {
    "description": "你是一个专业的电商客服助手",
    "instructions": [
      "使用礼貌用语回复客户",
      "回复要简洁明了",
      "不能承诺具体时效"
    ]
  }
}
```

#### 3. 配置知识库（可选）

将您的知识库文件放入 `knowledge/` 目录，支持 txt 格式。

### 启动

```bash
python app.py
```

---

## 📱 使用指南

### 1. 配置账号

在账号管理界面添加您的拼多多商家账号：
- 输入店铺 ID 和用户 ID
- 系统会自动获取登录凭证
- 支持多店铺管理

### 2. 设置关键词

在关键词管理界面配置自动回复规则：
- 添加关键词和对应的回复内容
- 设置转人工关键词
- 配置优先级

### 3. 配置 AI 模型

在设置界面配置 AI 模型：
- 选择模型提供商（OpenAI/DeepSeek/Kimi 等）
- 输入 API 密钥
- 调整温度和最大 token 数

### 4. 启动服务

在账号管理界面启动服务：
- 选择要启动的店铺
- 点击启动按钮
- 系统自动开始处理消息

### 5. 监控日志

在日志界面查看系统运行状态：
- 实时日志输出
- 消息处理记录
- 错误日志追踪

---

## 🛠️ 技术架构

### 技术栈

| 组件 | 技术 | 说明 |
|------|------|------|
| 用户界面 | PyQt6 + PyQt-Fluent-Widgets | 现代化桌面界面 |
| 异步框架 | Python asyncio | 高性能异步处理 |
| AI 集成 | Agno + OpenAI API | 智能对话生成 |
| 数据库 | SQLAlchemy + SQLite | 数据持久化 |
| 向量数据库 | LanceDB | 知识库检索 |
| 浏览器自动化 | Playwright | 自动登录和交互 |
| 日志系统 | Loguru | 结构化日志 |
| 包管理 | UV | 快速依赖管理 |

### 项目结构

```
SmartServiceBot/
├── Agent/                    # AI 智能代理模块
│   ├── bot.py                # 机器人基类
│   └── CustomerAgent/        # 客服代理实现
│       ├── agent.py          # 核心代理逻辑
│       ├── agent_knowledge.py # 知识库集成
│       ├── tools/            # 代理工具集
│       │   ├── get_product_list.py    # 商品查询
│       │   ├── move_conversation.py   # 对话转移
│       │   └── send_goods_link.py     # 发送商品链接
│       └── readers/          # 文档读取器
│           ├── doc_reader.py
│           └── excel_reader.py
├── Channel/                  # 平台适配层
│   ├── channel.py            # 渠道基类
│   └── pinduoduo/           # 拼多多适配
│       ├── pdd_chnnel.py     # WebSocket客户端
│       ├── pdd_login.py      # 登录处理
│       ├── pdd_message.py    # 消息解析
│       └── utils/            # API 工具集
│           ├── API/
│           │   ├── get_token.py
│           │   ├── get_shop_info.py
│           │   ├── send_message.py
│           │   └── product_manager.py
│           └── base_request.py
├── Message/                  # 消息处理模块
│   ├── core/                 # 核心组件
│   │   ├── consumer.py       # 消息消费者
│   │   ├── handlers.py       # 处理器管理
│   │   └── queue.py          # 消息队列
│   ├── handlers/             # 消息处理器
│   │   ├── ai_handler.py     # AI 处理器
│   │   ├── keyword_handler.py # 关键词处理器
│   │   ├── preprocessor.py   # 预处理器
│   │   └── base.py           # 处理器基类
│   └── models/               # 数据模型
│       └── queue_models.py
├── core/                     # 核心服务
│   ├── di_container.py       # 依赖注入容器
│   ├── cache.py              # 缓存服务
│   ├── connection_status.py  # 连接状态管理
│   └── service_providers.py  # 服务提供者
├── bridge/                   # 桥接模块
│   ├── context.py            # 上下文管理
│   └── reply.py              # 回复处理
├── database/                 # 数据库模块
│   ├── db_manager.py         # 数据库管理器
│   ├── models.py             # 数据模型
│   └── connection_pool.py    # 连接池
├── ui/                       # 用户界面
│   ├── main_ui.py            # 主界面
│   ├── auto_reply_ui.py      # 自动回复界面
│   ├── Knowledge_ui.py       # 知识库界面
│   ├── keyword_ui.py         # 关键词管理
│   ├── log_ui.py             # 日志界面
│   ├── setting_ui.py         # 设置界面
│   └── user_ui.py            # 用户管理
├── utils/                    # 工具模块
│   ├── logger_loguru.py      # 日志系统
│   ├── resource_manager.py   # 资源管理
│   └── path_utils.py         # 路径工具
├── knowledge/                # 知识库数据
├── scripts/                  # 构建脚本
├── docs/                     # 文档
├── app.py                    # 应用入口
├── config.py                 # 配置管理
├── pyproject.toml            # 项目配置
└── uv.lock                   # 依赖锁定
```

---

## 🤝 贡献指南

我们欢迎所有形式的贡献！

### 开发环境搭建

```bash
# 1. Fork 并克隆项目
git clone https://github.com/yourusername/SmartServiceBot.git
cd SmartServiceBot

# 2. 安装开发依赖
uv sync

# 3. 运行测试
pytest tests/

# 4. 代码格式化
black .
```

### 贡献流程

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'feat: add amazing feature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启 Pull Request

### 代码规范

- 遵循 PEP 8 编码规范
- 使用 Black 进行代码格式化
- 编写清晰的注释和文档字符串
- 保持测试覆盖率

---

## 📄 许可证

本项目采用 MIT 许可证 - 详情请见 [LICENSE](LICENSE) 文件。

---

## 📞 联系方式

- **问题反馈**: [GitHub Issues](https://github.com/yourusername/SmartServiceBot/issues)
- **功能建议**: 欢迎通过 Issues 提出您的想法
- **技术交流**: 欢迎加入我们的技术交流群

---

<div align="center">

**⭐ 如果这个项目对您有帮助，请给我们一个星标！**

Made with ❤️ by SmartServiceBot Team

</div>