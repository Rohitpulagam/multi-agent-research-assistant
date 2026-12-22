---
title: ResearchMind
emoji: 🔎
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
---

# ResearchMind

Start with a question, approve an analyst panel and inspect the passages behind each finding. ResearchMind builds on the supplied LangGraph Research Assistant's analyst approval and interview design. The analyst schema is retained. The search, interview, verification, ranking and web application code has been reworked for a deployable demonstration.

**Start here** · [Hugging Face setup](docs/DEPLOY.md) · [Engineering and API](docs/ENGINEERING.md)

## Run locally

From this directory run `bash start-local.sh`, then visit http://localhost:7860. This switches the existing researchmind Compose service to this version. If the previous image is available, the launcher mounts the new files over the old code without rebuilding or contacting Docker Hub. Old files in the image are unused. The launcher uses .env in this folder or ../ResearchMind/.env. It preserves the Compose history volume. To stop it run `docker compose -p researchmind down`.

For a fresh standalone build copy .env.example to .env, edit it privately and run `docker compose -p researchmind up --build`. Use `SEMANTIC=0 docker compose -p researchmind up --build` for the smaller keyword-only build. Docker includes a pretrained sentence encoder by default. No custom training step is required.

For Python 3.12 only, create a virtual environment, install requirements.txt and run `python -m uvicorn main:app --port 7860`. This uses TF-IDF without the optional semantic packages. Run `python -m unittest discover -s tests -v` for checks.

## Start with one document

1. Select PDF. Choose tests/sample.pdf or a text PDF. If you set LIVE_ACCESS_CODE, enter it in Settings. Do not enter API keys into the page.
2. Ask “What is this PDF about?” and choose Review plan, then Approve & run. The overview samples the beginning, middle and end where space permits. Try Deep for a larger sample.
3. Click a numbered reference. Inspect the text, filename and page number. For a specific question look at the matching words and semantic rank. A rank describes closeness within this search, not whether a claim is true.
4. For web research choose Web and review the actual queries. In the report, Search details shows the number of results per query. Each original passage has its source link. Hybrid also includes uploaded text. Demo uses fixed illustrative notes exclusively.

## If Gemini is unavailable

The app retries temporary Gemini failures three times. If planning fails it can use template queries. If writing or citation review fails, you get labelled original passages instead of a generated answer. For PDF mode without any Gemini access, leave GEMINI_API_KEY empty. No Tavily calls are made in PDF mode. For Web or Hybrid configure both provider keys and a separate presenter code.

[Deployment](docs/DEPLOY.md) · [How retrieval works](docs/ENGINEERING.md)
