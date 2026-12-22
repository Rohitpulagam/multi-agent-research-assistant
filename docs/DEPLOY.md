# Run on Hugging Face Spaces

## Before you start

Revoke any credential shared in chat or source control. Create fresh keys in [Google AI Studio](https://aistudio.google.com/apikey) and the [Tavily dashboard](https://app.tavily.com/). Key names are labels. A Google project number is unnecessary. Avoid using personal or sensitive PDFs.

## Publish a rehearsal copy first

1. Unzip the project. In [Create a Space](https://huggingface.co/new-space), choose a name such as research-agent, Docker and a blank template. Start private while testing. CPU is sufficient for this small example.
2. Upload the **contents** of the ResearchMind directory. Dockerfile and README.md must be at the root. Preserve the static, tests and docs directories. Replace the template README with the supplied one. Never upload .env, local databases, virtual environments or the original ZIP.
3. Wait for the build logs to show the tests and Uvicorn on port 7860. Open the App tab. Run Demo first, then PDF with tests/sample.pdf. If a CPU wheel or the embedding download fails, change `ARG SEMANTIC=1` to `ARG SEMANTIC=0` in Dockerfile and rebuild. This keeps the TF-IDF retrieval path.
4. In the Space's **Settings → Variables and secrets**, create three **secrets**. Keep them out of ordinary variables.

| Secret | Value |
|---|---|
| GEMINI_API_KEY | Fresh Google Gemini API key |
| TAVILY_API_KEY | Fresh Tavily search API key |
| LIVE_ACCESS_CODE | Separate private presenter password. Generate with `python3 -c "import secrets; print(secrets.token_urlsafe(24))"` |

5. Optional non-secret variable GEMINI_MODEL chooses a Gemini model available to your key that supports generateContent and JSON output. Default is gemini-3.5-flash. Check availability in AI Studio before your interview. A 404 may mean you need a different model ID.
6. After restart, open the app's Settings and enter only LIVE_ACCESS_CODE. Enter it before screen sharing. Select Web → Quick, ask a narrow question and review the plan. Open the cited pages yourself. Try Hybrid with the practice PDF. Reload to clear the presenter code.
7. For GitHub Actions, push the project files including .github/workflows/check.yml to a GitHub repository. The workflow builds the lightweight Docker image, runs unit tests during build and then checks the UI in Chromium. It does not publish your app.

### Terminal upload option

From a freshly unzipped directory, after creating the Docker Space, use the Hugging Face CLI in a separate environment. The file list deliberately omits local state and provider credentials.

```bash
python3 -m pip install -U huggingface_hub
hf auth login
hf upload YOUR_USERNAME/research-agent . . --repo-type space --include "Dockerfile" "README.md" "*.py" "*.txt" "static/*" "tests/*" "docs/*" ".dockerignore"
```

Use the web upload instead if you prefer. Verify that tests/sample.pdf is present. The container runs as UID 1000 with a writable working directory. It serves FastAPI on 0.0.0.0:7860. Space disk contents can disappear on rebuild or restart. Export before leaving.

## Cost and failure checks

- Without an access code, Web and Hybrid are disabled. Setting a code also gates PDF requests. With valid secrets, the cost of accepted requests belongs to the presenter.
- Quick uses two analysts and one research round by default. Expect one planner call, up to two search calls and two Gemini research calls. Standard allows two rounds, Deep three. With four analysts and three rounds the maximum is 12 search calls and 7 Gemini calls including planning, before follow-ups.
- The default live action budget is 24 API actions per hour per server process. One plan, research request or AI follow-up counts as one action, even if it makes multiple provider calls. This is not a billing cap. Stopping the browser does not cancel a running job. Use provider-side limits.
- HTTP 403 means check access code or key permissions. HTTP 429 means wait, lower depth, or check quota. If the proxy disconnects, reopen History after the job finishes. For repeated failures use Demo and state that it is a local extractive rehearsal.
- For a publicly shared link, prefer a demo-only Space with no provider keys and a private live Space. Set LIVE_ACCESS_CODE even on the demo-only copy to restrict PDF processing. Keep the server behind access controls for untrusted visitors.

[Docker Spaces guide](https://huggingface.co/docs/hub/spaces-sdks-docker) · [Secrets](https://huggingface.co/docs/hub/spaces-overview) · [Gemini credentials](https://ai.google.dev/gemini-api/docs/api-key) · [Tavily search](https://docs.tavily.com/documentation/api-reference/endpoint/search)
