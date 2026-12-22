# ResearchMind — Multi-Agent Research Assistant

ResearchMind searches the web, reads PDFs, and answers questions with links to the original sources. You can review the research plan before it runs and check each citation against the source text.

## Features

- Search the web, uploaded PDFs, or both.
- Edit research questions and follow progress in real time.
- Inspect source passages, web links, and PDF page numbers.
- Ask follow-up questions and export reports as Markdown or PDF.

## Tech stack

Python, FastAPI, LangGraph, Google Gemini, Tavily, Sentence Transformers, FAISS, SQLite, and Docker Compose.

## Run locally

Install Docker with Docker Compose, then run the following commands.

```bash
git clone https://github.com/Rohitpulagam/multi-agent-research-assistant.git
cd multi-agent-research-assistant
cp .env.example .env
docker compose up --build
```

Open [localhost:7860](http://localhost:7860) and select **Demo** to try the app without API keys.

## Enable live research

Edit `.env` and set these values.

| Variable | Value |
| --- | --- |
| `GEMINI_API_KEY` | Your Google Gemini API key |
| `TAVILY_API_KEY` | Your Tavily search API key |
| `LIVE_ACCESS_CODE` | A private password you choose for the app |

Restart the app with `docker compose up -d --force-recreate`. Open **Settings** and enter your access code.

Keep `.env` out of Git. Live research sends selected passages to Gemini and web queries to Tavily.
