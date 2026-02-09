# 企业文档问答系统

一个简单的文档管理和AI问答系统，适合Python初学者学习。

## 功能特性

- 📤 上传文档（支持拖拽）
- 📥 下载文档
- 🗑️ 删除文档
- ✏️ 编辑文本文档
- 📋 展示文档列表
- 🤖 基于文档内容的AI问答

## 项目结构

```
doc_qa/
├── main.py           # 主程序（FastAPI后端）
├── .env              # 配置文件（需要填写你的API密钥）
├── .env.example      # 配置示例
├── requirements.txt  # Python依赖
├── templates/
│   └── index.html    # 前端页面
└── documents/        # 上传的文档存储目录
```

## 安装步骤

### 1. 安装依赖

```bash
cd D:\doc_qa
pip install -r requirements.txt
```

### 2. 配置API密钥

编辑 `.env` 文件，填入你的OpenAI API密钥：

```
OPENAI_API_KEY=sk-xxxxxxxxxxxxxxxx
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-3.5-turbo
```

> 如果使用其他兼容OpenAI接口的服务，修改 `OPENAI_BASE_URL` 即可。

### 3. 启动服务

```bash
python main.py
```

### 4. 访问系统

打开浏览器访问: http://127.0.0.1:8000

## 使用说明

1. **上传文档**: 点击上传区域或拖拽文件上传
2. **管理文档**: 可以下载、编辑、删除已上传的文档
3. **AI问答**: 在右侧输入问题，AI会根据已上传的文档内容回答

## 代码说明（适合初学者）

### main.py 主要部分

- `load_dotenv()` - 加载.env配置文件
- `FastAPI()` - 创建Web应用
- `@app.get("/")` - 定义首页路由
- `@app.post("/upload")` - 处理文件上传
- `client.chat.completions.create()` - 调用OpenAI API

### 前端 index.html

- 使用原生HTML/CSS/JavaScript，无需框架
- `fetch()` - 发送HTTP请求到后端
- Jinja2模板语法 `{{ }}` - 在服务端渲染数据

## 注意事项

- 本项目为学习用途，生产环境需要添加安全措施
- 文档内容会全部发送给AI，注意敏感信息
- 建议上传纯文本文件（.txt, .md等）以获得最佳效果
