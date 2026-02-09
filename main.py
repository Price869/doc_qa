"""
企业文档问答系统 - 改进版
功能：上传、下载、删除、编辑、展示文档，以及基于文档的AI问答
支持格式：TXT, MD, PDF, DOCX, XLSX
"""

import os
import logging
from pathlib import Path
from typing import Optional, List, Dict
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request
from dotenv import load_dotenv
from openai import OpenAI
import httpx

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 加载.env配置文件
load_dotenv()

# 创建FastAPI应用
app = FastAPI(title="企业文档问答系统")

# 配置模板目录（用于渲染HTML）
templates = Jinja2Templates(directory="templates")

# 文档存储目录
DOCUMENTS_DIR = Path("documents")
DOCUMENTS_DIR.mkdir(exist_ok=True)

# 配置常量
MAX_FILE_SIZE = 100 * 1024 * 1024  # 10MB
MAX_CONTENT_LENGTH = 50000  # 最大内容长度（字符数）
SUPPORTED_EXTENSIONS = {'.txt', '.md', '.pdf', '.docx', '.xlsx', '.doc', '.xls'}

# 初始化OpenAI客户端
http_client = httpx.Client(timeout=60.0)
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
    http_client=http_client
)
MODEL = os.getenv("OPENAI_MODEL", "gpt-3.5-turbo")


# ==================== 文档解析工具函数 ====================

def extract_text_from_file(file_path: Path) -> Optional[str]:
    """
    从文件中提取文本内容
    支持格式：TXT, MD, PDF, DOCX, XLSX
    """
    try:
        suffix = file_path.suffix.lower()
        
        # 纯文本文件
        if suffix in {'.txt', '.md'}:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        
        # PDF文件
        elif suffix == '.pdf':
            try:
                import PyPDF2
                text_parts = []
                with open(file_path, 'rb') as f:
                    pdf_reader = PyPDF2.PdfReader(f)
                    for page in pdf_reader.pages:
                        text_parts.append(page.extract_text())
                return '\n'.join(text_parts)
            except ImportError:
                logger.warning("PyPDF2未安装，无法读取PDF文件")
                return None
            except Exception as e:
                logger.error(f"读取PDF文件失败: {e}")
                return None
        
        # Word文档
        elif suffix in {'.docx', '.doc'}:
            try:
                from docx import Document
                doc = Document(file_path)
                paragraphs = [para.text for para in doc.paragraphs]
                return '\n'.join(paragraphs)
            except ImportError:
                logger.warning("python-docx未安装，无法读取Word文件")
                return None
            except Exception as e:
                logger.error(f"读取Word文件失败: {e}")
                return None
        
        # Excel文件
        elif suffix in {'.xlsx', '.xls'}:
            try:
                import pandas as pd
            except ImportError:
                logger.warning("pandas未安装，无法读取Excel文件。请运行: pip install pandas")
                return None

            try:
                # 根据文件类型选择引擎
                if suffix == '.xlsx':
                    try:
                        import openpyxl
                        engine = 'openpyxl'
                    except ImportError:
                        logger.warning("openpyxl未安装，无法读取.xlsx文件。请运行: pip install openpyxl")
                        return None
                else:  # .xls
                    try:
                        import xlrd
                        engine = 'xlrd'
                    except ImportError:
                        logger.warning("xlrd未安装，无法读取.xls文件。请运行: pip install xlrd")
                        return None

                # 读取所有工作表
                excel_file = pd.ExcelFile(file_path, engine=engine)
                text_parts = []
                for sheet_name in excel_file.sheet_names:
                    df = pd.read_excel(excel_file, sheet_name=sheet_name)
                    # 处理空值，避免显示NaN
                    df = df.fillna('')
                    text_parts.append(f"【工作表：{sheet_name}】\n{df.to_string()}")
                return '\n\n'.join(text_parts)
            except Exception as e:
                logger.error(f"读取Excel文件失败: {e}")
                return None
        
        else:
            logger.warning(f"不支持的文件格式: {suffix}")
            return None
            
    except Exception as e:
        logger.error(f"提取文件内容时出错 {file_path}: {e}")
        return None


def get_all_documents_text() -> List[Dict[str, str]]:
    """
    获取所有文档的文本内容
    返回: [{"filename": "xxx", "content": "xxx"}, ...]
    """
    documents = []
    for file_path in DOCUMENTS_DIR.glob("*"):
        print(f"file_path: {file_path}")
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
            text = extract_text_from_file(file_path)
            if text:
                # 限制单个文档内容长度
                if len(text) > MAX_CONTENT_LENGTH:
                    text = text[:MAX_CONTENT_LENGTH] + "\n\n[内容过长，已截断...]"
                documents.append({
                    "filename": file_path.name,
                    "content": text
                })
    return documents


def validate_filename(filename: str) -> bool:
    """验证文件名安全性，防止路径遍历攻击"""
    if not filename or '..' in filename or '/' in filename or '\\' in filename:
        return False
    return True


def get_file_type(filename: str) -> str:
    """获取文件类型描述"""
    ext = Path(filename).suffix.lower()
    type_map = {
        '.txt': '文本文件',
        '.md': 'Markdown',
        '.pdf': 'PDF文档',
        '.docx': 'Word文档',
        '.doc': 'Word文档',
        '.xlsx': 'Excel表格',
        '.xls': 'Excel表格'
    }
    return type_map.get(ext, '未知类型')


# ==================== 页面路由 ====================

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    """首页 - 显示文档列表和问答界面"""
    documents = []
    for file_path in DOCUMENTS_DIR.glob("*"):
        if file_path.is_file():
            try:
                size_kb = file_path.stat().st_size / 1024
                documents.append({
                    "name": file_path.name,
                    "size": f"{size_kb:.1f} KB",
                    "type": get_file_type(file_path.name)
                })
            except Exception as e:
                logger.error(f"获取文件信息失败 {file_path}: {e}")
                continue
    
    return templates.TemplateResponse("index.html", {
        "request": request,
        "documents": documents
    })


# ==================== 文档管理API ====================

@app.post("/upload")
async def upload_document(file: UploadFile = File(...)):
    """上传文档"""
    # 验证文件名
    if not validate_filename(file.filename):
        raise HTTPException(status_code=400, detail="文件名不合法")
    
    # 验证文件扩展名
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400, 
            detail=f"不支持的文件格式。支持的格式：{', '.join(SUPPORTED_EXTENSIONS)}"
        )
    
    # 读取文件内容
    content = await file.read()
    
    # 验证文件大小
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400, 
            detail=f"文件过大，最大支持 {MAX_FILE_SIZE / 1024 / 1024:.1f}MB"
        )
    
    # 保存文件
    file_path = DOCUMENTS_DIR / file.filename
    
    # 处理重名文件
    counter = 1
    original_path = file_path
    while file_path.exists():
        stem = original_path.stem
        suffix = original_path.suffix
        file_path = DOCUMENTS_DIR / f"{stem}_{counter}{suffix}"
        counter += 1
    
    try:
        with open(file_path, "wb") as f:
            f.write(content)
        logger.info(f"文件上传成功: {file_path.name}")
        return {
            "message": f"文件 {file_path.name} 上传成功",
            "filename": file_path.name
        }
    except Exception as e:
        logger.error(f"文件上传失败: {e}")
        raise HTTPException(status_code=500, detail=f"文件上传失败：{str(e)}")


@app.get("/download/{filename}")
async def download_document(filename: str):
    """下载文档"""
    if not validate_filename(filename):
        raise HTTPException(status_code=400, detail="文件名不合法")
    
    file_path = DOCUMENTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    return FileResponse(file_path, filename=filename)


@app.delete("/delete/{filename}")
async def delete_document(filename: str):
    """删除文档"""
    if not validate_filename(filename):
        raise HTTPException(status_code=400, detail="文件名不合法")
    
    file_path = DOCUMENTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    try:
        os.remove(file_path)
        logger.info(f"文件删除成功: {filename}")
        return {"message": f"文件 {filename} 已删除"}
    except Exception as e:
        logger.error(f"文件删除失败: {e}")
        raise HTTPException(status_code=500, detail=f"文件删除失败：{str(e)}")


@app.get("/content/{filename}")
async def get_document_content(filename: str):
    """获取文档内容（用于编辑，仅支持文本文件）"""
    if not validate_filename(filename):
        raise HTTPException(status_code=400, detail="文件名不合法")
    
    file_path = DOCUMENTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 只允许编辑文本文件
    if file_path.suffix.lower() not in {'.txt', '.md'}:
        raise HTTPException(status_code=400, detail="只能编辑文本文件（.txt, .md）")
    
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()
        return {"filename": filename, "content": content}
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="该文件不是有效的UTF-8文本文件")
    except Exception as e:
        logger.error(f"读取文件内容失败: {e}")
        raise HTTPException(status_code=500, detail=f"读取文件失败：{str(e)}")


@app.put("/edit/{filename}")
async def edit_document(filename: str, content: str = Form(...)):
    """编辑文档内容（仅支持文本文件）"""
    if not validate_filename(filename):
        raise HTTPException(status_code=400, detail="文件名不合法")
    
    file_path = DOCUMENTS_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    
    # 只允许编辑文本文件
    if file_path.suffix.lower() not in {'.txt', '.md'}:
        raise HTTPException(status_code=400, detail="只能编辑文本文件（.txt, .md）")
    
    try:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)
        logger.info(f"文件编辑成功: {filename}")
        return {"message": f"文件 {filename} 已更新"}
    except Exception as e:
        logger.error(f"文件编辑失败: {e}")
        raise HTTPException(status_code=500, detail=f"文件更新失败：{str(e)}")


# ==================== AI问答API ====================

@app.post("/ask")
async def ask_question(question: str = Form(...)):
    """基于文档内容回答问题"""
    if not question or not question.strip():
        return {"answer": "请输入有效的问题。"}
    
    # 获取所有文档内容
    documents = get_all_documents_text()
    
    if not documents:
        return {"answer": "没有找到可读取的文档，请先上传支持的文档格式（TXT, MD, PDF, DOCX, XLSX）。"}
    
    # 拼接所有文档内容
    all_text_parts = []
    total_length = 0
    
    for doc in documents:
        doc_text = f"【文档：{doc['filename']}】\n{doc['content']}"
        # 控制总长度，避免token超限
        if total_length + len(doc_text) > MAX_CONTENT_LENGTH * 3:  # 最多3个文档
            all_text_parts.append(f"\n\n[已加载 {len(all_text_parts)} 个文档，其余文档未包含...]")
            break
        all_text_parts.append(doc_text)
        total_length += len(doc_text)
    
    documents_text = "\n\n---\n\n".join(all_text_parts)
    
    # 构建提示词
    system_prompt = """你是一个专业的企业文档助手。根据提供的文档内容准确回答用户问题。
要求：
1. 只基于文档内容回答，不要编造信息
2. 如果文档中没有相关信息，请明确告知
3. 回答要简洁、准确、有条理
4. 可以引用文档中的具体内容"""
    
    user_prompt = f"""以下是企业文档内容：

{documents_text}

---

用户问题：{question}

请根据以上文档内容回答问题："""
    
    try:
        # 调用OpenAI API
        response = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=2000,
            temperature=0.7
        )
        answer = response.choices[0].message.content
        logger.info(f"AI问答成功，问题：{question[:50]}...")
        return {"answer": answer}
    except Exception as e:
        logger.error(f"AI服务出错: {e}")
        return {"answer": f"AI服务出错：{str(e)}。请检查API配置或稍后重试。"}


# ==================== 启动服务 ====================

if __name__ == "__main__":
    import uvicorn
    print("=" * 50)
    print("启动企业文档问答系统...")
    print(f"支持格式: {', '.join(SUPPORTED_EXTENSIONS)}")
    print(f"最大文件大小: {MAX_FILE_SIZE / 10240 / 10240:.1f}MB")
    print("访问地址: http://127.0.0.1:8000")
    print("=" * 50)
    uvicorn.run(app, host="127.0.0.1", port=8000)