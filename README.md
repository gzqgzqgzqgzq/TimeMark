# TimeMark · 时光印记

**把家人的讲述、照片和文档整理成可以查证的家庭故事。**

[English](README.en.md) · [运行项目](#运行项目) · [演示步骤](#试一试) · [开发与配置](docs/DEVELOPMENT.md)

> “外婆说过的那只蓝风筝，是在哪里放的？”

在 TimeMark 里，家人可以用“风筝”找回当时的讲述，查看关联照片和原文，再把这些材料放进同一篇故事。长辈可以直接上传、查找和阅读，其他家人可以在普通模式里整理资料、管理成员和导出 PDF。

![TimeMark 产品首页，提供普通模式和长辈模式](docs/images/home.png)

## 从资料到故事

| 长辈模式 | 家庭工作台 |
| --- | --- |
| [![长辈模式下的相册与三个主要入口](docs/images/elder.png)](docs/images/elder.png) | [![工作台中正在编辑的家庭故事及其关联照片](docs/images/stories.png)](docs/images/stories.png) |
| 首页只保留上传、搜索、故事三个主要入口。 | 为故事选择照片和文档，编辑标题、描述与封面。 |

**检索结果保留出处。** 中间栏给出原文片段，右侧展示关联照片。点击资料引用可回看来源，也可以把这一次检索的内容导出为 PDF。截图中的故事和账号均为演示数据。

![搜索 Grandma's photo album 后的文字出处与照片](docs/images/search.png)

## 运行项目

本地演示已在 **Windows、Python 3.12、Node.js 22.12 和 npm 10** 下验证。首次安装依赖需要联网。启动后无需申请模型密钥，也无需单独部署数据库或向量服务。

从仓库根目录打开 PowerShell，依次运行以下命令。

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Set-Location backend
..\.venv\Scripts\python.exe scripts\init_demo.py
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

<details>
<summary>macOS / Linux 命令</summary>

```bash
npm --prefix frontend ci
npm --prefix frontend run build
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd backend
../.venv/bin/python scripts/init_demo.py
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

</details>

打开 [应用首页](http://127.0.0.1:8000/) 或 [API 文档](http://127.0.0.1:8000/docs)。按 `Ctrl+C` 停止服务。下次启动时，在 `backend` 目录执行最后一行即可。

## 试一试

1. 点击 **Sign up**，使用测试邮箱和自己设置的演示密码注册，保留 **Create a family space now** 勾选项。
2. 在 **Capture → Text** 输入“周日下午，外婆翻开旧相册，说起小时候和妹妹在湖边放蓝风筝的故事。”，点击 **Save text**。
3. 在 **Capture → Photo** 选择仓库内的 [示例照片](docs/demo/album.jpg)，填写说明“外婆和家人一起看旧相册”，点击 **Ingest photo**。
4. 进入 **Search**，输入“外婆”或“相册”，查看原文、照片和出处。点击 **Export PDF** 导出结果。
5. 在 **Stories** 新建故事并关联两份资料。切换到 **Elder Mode → Story**，以长辈视角阅读。

**演示范围**　默认配置使用 SQLite、FAISS 和本地检索器。文字按词和相邻汉字匹配，照片按说明、颜色等线索检索。标有 `Offline preview` 的内容是原文摘录。语义检索、模型生成、语音、OCR 和人脸处理需要额外配置，详见[服务说明](docs/DEVELOPMENT.md#可选服务)。

## 技术实现

| 设计问题 | 实现与代码入口 |
| --- | --- |
| 两种界面怎样共享一份资料？ | [Vue 3 路由与布局](frontend/src/router/index.js)共用账号、家庭空间和[类型化 API](frontend/src/apiContract.ts)。 |
| 检索时怎样结合人物、文本和图片？ | [检索管线](backend/app/core/retrieval/pipeline.py)结合分块、向量召回、图片说明和人物线索。[Meta-RAG](backend/app/core/retrieval/meta_orchestrator.py)可选启用分类、改写和验证。 |
| 如何保留答案出处？ | [FastAPI 流式接口](backend/app/api/v1/query.py)通过 SSE 返回进度、证据和回答，[PDF 导出器](backend/app/core/export/pdf_exporter.py)按引用组织文字与图片。 |
| 不同家庭如何分开协作？ | [身份与权限](backend/app/core/auth.py)检查登录状态、空间成员关系与角色。[集成测试](backend/tests/showcase_scenario.py)用两个家庭验证访问边界。 |

### 团队与数据

这是六人团队共同完成的毕业设计。该仓库是为演示整理的独立快照，提交记录仅反映展示版的维护情况。项目保留团队成果，不包含原始开发历史、个人报告、真实账号或家庭数据库。

请使用虚构资料体验原型。默认服务只监听本机，令牌保存在当前浏览器，资料保存在 `backend/rag_storage/`。在共用电脑上使用后请退出登录。启用外部服务前，请先阅读[数据与配置说明](docs/DEVELOPMENT.md)。
