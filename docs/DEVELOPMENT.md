# 本地开发和服务配置

[简体中文](../README.md) · [English](../README.en.md)

## 本地运行方式

[首页说明](../README.md#运行项目)里的命令会生成 `frontend/dist/`，由 FastAPI 在同一端口提供前端和 API。后端要在 `backend/` 目录启动，配置和本地存储都以这个目录为基准。

- `python scripts/init_demo.py` 根据 `.env.example` 生成本机独有的签名密钥。它只新建文件，遇到已有的 `.env` 会保留原值。进程环境变量可以覆盖同名配置，请在没有旧项目环境变量的终端里运行。
- `RUN_MIGRATIONS_ON_STARTUP=true` 让 Alembic 在启动时建立或升级表结构。首次启动使用空库，没有共享密码或预置管理员。
- 默认文件上限为 1 MiB。[示例图](demo/album.jpg)取自项目首页。请使用虚构文字和获准使用的图片，避免上传私人录音或含位置数据的原图。图片会重新编码，系统仍可能将原始拍摄时间、位置等作为独立元数据保存。
- `GET /v1/health` 可检查服务。演示配置应显示 `embed_provider=local`、`llm_provider=mock`，语音与视觉生成标志关闭。浏览器会保存会话，请使用应用内的退出按钮。
- 演示资料与索引保存在 `backend/rag_storage/`。若需要全新的演示空间，先停服，再把 `STORAGE_DIR` 改为一个新的本地目录，例如 `./rag_storage/session-2`。重新注册演示账号，不要复制其他部署的数据库。

### 开发模式

修改前端时可保持后端监听 `127.0.0.1:8000`，另开终端在仓库根目录运行 `npm --prefix frontend run dev`，打开 [Vite 开发服务器](http://127.0.0.1:5173/)。Vite 把 `/v1` 请求代理到后端。不同端口的浏览器会话彼此独立。开发完毕后重新构建并重启后端，单服务模式才会显示新版页面。

## 验证和接口同步

以下 PowerShell 命令从仓库根目录执行，假定已按首页说明创建虚拟环境并安装前端依赖。

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
..\.venv\Scripts\python.exe -m pip check
..\.venv\Scripts\python.exe -m pytest -q tests
..\.venv\Scripts\python.exe scripts\export_openapi.py
Set-Location ..\frontend
npm.cmd run generate:api-types
npm.cmd run typecheck:api
npm.cmd run build
```

`backend/openapi.json` 是临时产物。修改 API 后检查并提交生成的 `frontend/src/types/api.d.ts`。`typecheck:api` 只覆盖接口层。

[集成测试](../backend/tests/test_showcase.py)在临时目录中生成一次性配置，启动真实 FastAPI 应用，验证注册与登录、两个家庭的资料隔离、图文关联、中英文检索、流式事件、PDF 内嵌图片和二次启动。另有用例检查在含中文和空格的目录中保存和重载 FAISS 索引。

## 数据流程

```mermaid
flowchart TD
    A[普通工作台] --> C[FastAPI]
    B[长辈模式] --> C
    C --> D[验证身份和家庭空间权限]
    D --> E[分块和图片处理]
    D --> F[搜索与故事管理]
    E --> G[(SQLite 与本地素材)]
    E --> H[(FAISS)]
    F --> G
    F --> H
    F --> I[检索排序与引用]
    I --> J[SSE 原文预览]
    I --> K[带出处的 PDF]
    I -. 可选 .-> L[模型生成]
```

SQLite 存放成员关系、故事、资料描述及索引记录。FAISS 使用内积检索候选，检索管线结合家庭空间、人物、图片说明等信息筛选。默认文本检索器使用词和汉字组合的哈希向量，颜色检索器比较调色板分布。两者均是本地演示算法，存在词义、哈希碰撞和召回范围的限制。样例检索结果不代表外部模型效果。

## 可选服务

首次运行可以跳过本节。云端功能保留了原项目的适配器。若要使用，在虚拟环境中从 `backend/` 安装 `python -m pip install -r requirements-cloud.txt`，仅在本机 `.env` 配置所需服务。下表按功能列出主要开关，具体字段见 [Settings](../backend/app/core/config.py)。

| 功能 | 配置项与注意事项 |
| --- | --- |
| 文本向量 | `EMBED_PROVIDER=openai_compat`，配套 `EMBED_BASE_URL`、`EMBED_MODEL`、`EMBED_API_KEY`、`EMBED_DIMENSIONS`。 |
| 生成与图片理解 | `LLM_PROVIDER=openai_compat` 搭配 `LLM_BASE_URL`、`CHAT_MODEL`、`LLM_API_KEY`。视觉生成单独配置 `VLM_PROVIDER=openai_compat`、`VLM_BASE_URL`、`VLM_MODEL`、`VLM_API_KEY`。 |
| 图文向量 | `MM_EMBED_PROVIDER=dashscope_mm`，检查 `MM_EMBED_ENDPOINT`、`MM_EMBED_MODEL`、`MM_EMBED_API_KEY` 和 `MM_EMBED_DIMENSIONS`。 |
| 语音与 OCR | `SPEECH_PROVIDER=alibaba` 配合 `SPEECH_API_KEY`，`OCR_PROVIDER=qwen_ocr` 配合 `OCR_API_KEY`。检查服务地址和地域。适配器在部分配置下会复用其他模型凭据。 |
| 存储与人脸 | 只有显式配置 OSS 上传、IMM 项目与数据集、访问凭据和对应开关后，才试用云端素材处理。人脸、声音和定位信息应先取得资料提供者同意。 |
| Qdrant | `VECTOR_STORE=qdrant` 需要独立服务。检查 `QDRANT_URL`、`QDRANT_API_KEY` 和集合名，使用独立的演示集合。 |

更换向量模型、维度或存储方式时使用新目录与新索引，避免混用两种向量空间。开启外部服务后，文本、照片、语音或其他资料可能离开本机并产生费用。默认离线配置下的测试不验证云端模型、费用或服务可用性。

## 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 首页返回 404，健康检查正常 | 确认已构建 `frontend/dist/index.html`，`backend/.env` 中有 `SERVE_FRONTEND=true`，再从 `backend/` 重启。 |
| 启动提示缺少 JWT 密钥 | 确认工作目录。若手动复制过空模板，请在保留原文件备份的前提下另行生成密钥，勿把真实值写入样例文件。 |
| 端口被占用 | 单服务启动可用 `--port 18000`，然后访问相应端口。Vite 开发代理默认仍指向 8000。 |
| 搜索不到资料 | 确认当前家庭空间和上传状态。离线模式请使用原文中的词或照片说明，不支持开放式语义推断。 |
| 只看到文字与照片入口 | 这是离线配置的预期行为。语音和视觉生成需单独启用。 |

本项目用于本机展示。请勿将开发服务器直接暴露到公网，也不要把密钥、签名链接、真实资料、测试响应或运行目录加入 Git。
