# 分布式MCP数据库系统（readme还没写完，按这个暂时部署不了）

一个基于MCP协议的分布式数据库查询系统，支持跨服务器的统一数据概念查询和自然语言交互。


```

## 核心功能

- **分布式数据查询**: 统一查询多个远程数据库
- **智能概念映射**: AI自动识别不同数据库中语义相似的列
- **自然语言接口**: 支持通过自然语言查询跨服务器数据
- **动态服务器注册**: 运行时动态注册新的数据库服务器
- **多种工具调用**: 内涵多种工具，支持关系型数据库查询基本操作，支持图片数据查询
- **MCP协议标准**: 完全兼容MCP协议规范

## 快速开始

### 前置条件

- Python 3.8+
- PostgreSQL 12+
- 网络连通的多台服务器

### 依赖安装

```bash
sudo apt install python3-full python3-venv
python3 -m venv ~/mcp_env
source ~/mcp_env/bin/activate
pip install flask psycopg2-binary requests pandas mcp
```

## 部署指南

### 1. 数据库设置

#### 1.1 安装PostgreSQL(远程数据库服务器)
```bash
# Ubuntu/Debian
sudo apt update && sudo apt install postgresql postgresql-contrib

# 配置数据库
sudo -u postgres psql
ALTER USER postgres PASSWORD 'your_password';
\q
```

#### 1.2 创建测试数据库
```bash
# 在远程服务器A上创建电商数据库
sudo -u postgres psql -c "CREATE DATABASE ecommerce_db1;"

# 在远程服务器B上创建零售数据库  
sudo -u postgres psql -c "CREATE DATABASE retail_db2;"

# 导入测试数据
sudo -u postgres psql -d ecommerce_db1 -f database_setup.sql
sudo -u postgres psql -d retail_db2 -f database_setup.sql
```

### 2. 远程服务器部署

#### 2.1 服务器A配置 (电商数据库)
```bash
# 创建项目目录
mkdir -p /opt/mcp_server_a && cd /opt/mcp_server_a

# 下载并配置remote_server1.py
# 修改配置参数:
PG_CONFIG = {
    'host': 'localhost',
    'database': 'ecommerce_db1', 
    'user': 'postgres',
    'password': 'your_actual_password',
    'port': 5432
}
SERVER_PORT = 8080
CENTRAL_ANALYZER_URL = "http://121.199.164.193:8000"

# 启动服务
python3 remote_server1.py
```

#### 2.2 服务器B配置 (零售数据库)
```bash
# 创建项目目录
mkdir -p /opt/mcp_server_b && cd /opt/mcp_server_b

# 下载并配置remote_server2.py  
# 修改配置参数:
PG_CONFIG = {
    'host': 'localhost',
    'database': 'retail_db2',
    'user': 'postgres', 
    'password': 'your_actual_password',
    'port': 5432
}
SERVER_PORT = 3000
CENTRAL_ANALYZER_URL = "http://121.199.164.193:8000"

# 启动服务
python3 remote_server2.py
```

### 3. 中央服务器部署

#### 3.1 配置文件设置
```bash
cd /your/existing/mcp_server

# 创建analyzer_config.json
cat > analyzer_config.json << 'EOF'
{
  "llm": {
    "api_url": "https://api.ifopen.ai/v1/chat/completions",
    "api_key": "your-openai-api-key",
    "model": "gpt-4",
    "temperature": 0.3
  },
  "known_servers": [],
  "output": {
    "file_prefix": "analysis_result_",
    "save_directory": "."
  },
  "analyzer_port": 8000
}
EOF

# 更新servers_config.json
cat > servers_config.json << 'EOF'
{
  "mcpServers": {
    "distributed-database": {
      "command": "python3",
      "args": ["integrated_mcp_server.py"],
      "env": {}
    }
  }
}
EOF
```

#### 3.2 启动中央服务器
```bash
# 启动集成MCP服务器

1. 启动 MCP 服务端

在项目目录下执行：

python3 mcp_server.py

这会启动 MCP 服务端，负责暴露所有工具（元数据、概念搜索等）。

2. 启动 HTTP 客户端中间层（Flask）
另开一个终端窗口，在同一目录下执行：

python3 mcp_http_client.py

这会启动 Flask HTTP API 服务，端口默认是 8000。
```

### 4. 服务器注册和分析

#### 4.1 注册远程服务器
```bash
# 在服务器A上执行
curl -X POST http://localhost:8080/api/register_to_analyzer

# 在服务器B上执行
curl -X POST http://localhost:3000/api/register_to_analyzer

# 验证注册状态
curl http://121.199.164.193:8000/api/status
```

#### 4.2 运行元数据分析
```bash
# 触发完整分析
curl -X POST http://121.199.164.193:8000/api/analyze_all

# 检查分析结果
ls -la analysis_result_*.json
```

### 5. 客户端使用

#### 5.1 启动MCP客户端
```bash
cd /your/mcp_server
python3 dbagent.py  # 或你的MCP客户端
```

#### 5.2 查询示例
```
You: 加载元数据
You: 显示所有数据概念
You: 搜索客户相关的数据
You: 查询customer_identifier的数据
You: 查询商品名称信息
```

## API接口文档

### 中央服务器API

#### 服务器注册
```http
POST /api/register
Content-Type: application/json

{
  "server_name": "数据库服务器1",
  "server_port": 8080
}
```

#### 查看状态
```http
GET /api/status
```

#### 运行分析
```http
POST /api/analyze_all
```

### 远程服务器API

#### 健康检查
```http
GET /api/health
```

#### 获取元数据
```http
GET /api/metadata
```

#### 请求数据访问令牌
```http
POST /api/request_token
Content-Type: application/json

{
  "table_name": "users"
}
```

#### 下载数据
```http
GET /api/data/{token}
```

## 数据概念映射示例

系统会自动识别跨服务器的语义相似列：

```json
{
  "complete_column_mapping": {
    "customer_identifier": {
      "description": "客户的唯一标识符，用于跟踪和识别用户",
      "8.152.99.79": {"table": "users", "column": "user_id"},
      "39.105.178.170": {"table": "customers", "column": "customer_id"}
    },
    "customer_name": {
      "description": "客户姓名信息",
      "8.152.99.79": {"table": "users", "column": "full_name"},
      "39.105.178.170": {"table": "customers", "column": "client_name"}
    },
    "product_name": {
      "description": "商品名称",
      "8.152.99.79": {"table": "products", "column": "product_name"},
      "39.105.178.170": {"table": "item_catalog", "column": "item_name"}
    }
  }
}
```

## 项目结构

```
mcp_server/
├── analyzer_config.json          # 系统配置文件
├── servers_config.json           # MCP服务器配置
├── integrated_mcp_server.py      # 集成MCP服务器主文件
├── analyzer.py                   # 分析器模块
├── metadata_manager.py           # 元数据管理器
├── remote_server1.py             # 远程服务器1
├── remote_server2.py             # 远程服务器2
├── database_setup.sql            # 数据库初始化脚本
├── dbagent.py                    # MCP客户端 (原有)
├── analysis_result_*.json        # 分析结果文件 (自动生成)
└── temp_*.csv                    # 临时数据文件 (自动生成)
```

## 故障排除

### 常见问题

#### 1. 数据库连接失败
```bash
# 检查PostgreSQL服务状态
sudo systemctl status postgresql

# 验证数据库存在
sudo -u postgres psql -l

# 测试连接
sudo -u postgres psql -d ecommerce_db1 -c "SELECT 1;"
```

#### 2. 远程服务器注册失败
```bash
# 检查网络连通性
curl http://121.199.164.193:8000/api/status

# 检查防火墙设置
sudo ufw status
sudo ufw allow 8080
sudo ufw allow 3000
sudo ufw allow 8000

# 检查服务器状态
curl http://localhost:8080/api/health
curl http://localhost:3000/api/health
```

#### 3. LLM分析失败
- 验证API密钥有效性
- 检查网络连接到LLM服务
- 查看错误日志了解具体问题

#### 4. MCP客户端连接失败
```bash
# 验证Python依赖
pip list | grep mcp

# 检查配置文件格式
python3 -m json.tool servers_config.json

# 查看服务器日志
tail -f integrated_mcp_server.log
```

### 调试命令

```bash
# 查看端口占用
netstat -tuln | grep -E ':(8000|8080|3000)'

# 检查进程状态  
ps aux | grep -E '(integrated_mcp|remote_server)'

# 测试API连通性
curl -v http://localhost:8000/api/status
curl -v http://IP_A:8080/api/health
curl -v http://IP_B:3000/api/health

# 查看分析结果
cat analysis_result_*.json | jq .
```

## 配置说明

### analyzer_config.json
- `llm`: LLM API配置，包括端点、密钥、模型参数
- `known_servers`: 预知服务器列表，可为空支持动态注册
- `output`: 分析结果文件保存配置
- `analyzer_port`: Flask API服务端口

### 环境变量
```bash
# 可选的环境变量配置
export OPENAI_API_KEY="your-api-key"
export OPENAI_BASE_URL="https://api.openai.com/v1/chat/completions"
export OPENAI_MODEL="gpt-4"
```

## 安全考虑

- 数据访问令牌有1小时有效期
- 临时CSV文件自动定期清理
- 建议在生产环境使用HTTPS
- 考虑添加API认证机制
- 限制服务器访问IP白名单

## 性能优化

- 数据库查询使用索引优化
- 大数据量查询支持分页限制
- CSV数据传输支持压缩
- 元数据缓存减少重复分析

## 许可证

MIT License

## 贡献指南

欢迎提交Issue和Pull Request来改进项目。

## 更新日志

### v1.0.0
- 初始版本发布
- 支持分布式数据库查询
- AI驱动的概念映射
- MCP协议兼容
- 自然语言交互界面
