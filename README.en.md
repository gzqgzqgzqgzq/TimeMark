# TimeMark · A family memory archive

[中文](README.md) · [Run locally](#run-locally) · [Developer notes](docs/DEVELOPMENT.md)

**Where did Grandma fly the blue kite?** A search can bring back the passage where she told the story, the photo her family saved with it, and the references needed to check the details.

TimeMark is a six-person graduation project. Family members collect photos, notes and documents in a shared space. They can link the originals to a story, revisit it in a simpler interface for older adults, or export a search result as a PDF.

![The TimeMark home page](docs/images/home.png)

| Elder Mode | Family workspace |
| --- | --- |
| [![Photo carousel with three main actions](docs/images/elder.png)](docs/images/elder.png) | [![Story editor with linked materials](docs/images/stories.png)](docs/images/stories.png) |
| Upload, search or read a story. | Organize source material, edit stories and manage membership. |

## Run locally

Tested on Windows with Python 3.12, Node.js 22.12 and npm 10. The first install requires internet access. The demo uses local SQLite and FAISS and needs no model keys.

From the repository root in PowerShell, run the following commands.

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
<summary>macOS / Linux</summary>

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

Open [TimeMark](http://127.0.0.1:8000/) or the [API documentation](http://127.0.0.1:8000/docs). Press `Ctrl+C` to stop. To start again, run the last command from `backend`.

## Try one story

1. Choose **Sign up**. Use a test email and a new demo password. Leave **Create a family space now** selected.
2. Open **Capture → Text**. Enter “Grandma opened the old photo album and told us about flying a blue kite by the lake.” Choose **Save text**.
3. In **Capture → Photo**, choose [album.jpg](docs/demo/album.jpg) and add the caption “Grandma opens the photo album on Sunday afternoon.” Choose **Ingest photo**.
4. Search for **photo album**. Check the original excerpt and the photo, then select **Export PDF**.
5. Create a story under **Stories** and attach the two items. Switch to **Elder Mode → Story** to read it.

![An offline search with the original excerpt and matching photograph](docs/images/search.png)

The offline profile matches words, Chinese character sequences, photo captions and colors. **Offline preview** displays excerpts from stored material. Model-based semantic search, generated answers, speech, OCR and face processing require separate providers.

## Explore the implementation

- [Vue 3 routes](frontend/src/router/index.js) connect both interfaces to a [typed API client](frontend/src/apiContract.ts).
- [Retrieval](backend/app/core/retrieval/pipeline.py) combines text and image candidates with captions and people. [Meta-RAG](backend/app/core/retrieval/meta_orchestrator.py) adds optional routing, rewriting and verification.
- [FastAPI](backend/app/api/v1/query.py) streams progress, sources and answers via server-sent events. The [PDF exporter](backend/app/core/export/pdf_exporter.py) resolves image references in the current family space.
- [Authorization](backend/app/core/auth.py) checks membership and roles. The [integration scenario](backend/tests/showcase_scenario.py) exercises two separate families, bilingual retrieval, PDF export and a second startup.

This public snapshot has its own history. The original team’s development history and individual reports are excluded. Screenshots use fictional records and project artwork. Try it with sample material only. Local data is stored under `backend/rag_storage/`, and the browser retains your session until you sign out. Keep `backend/.env` private. Optional external providers can receive submitted content.
