FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 TOKENIZERS_PARALLELISM=false \
    HOME=/home/user
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/* && useradd -m -u 1000 user
WORKDIR /home/user/app
COPY requirements.txt semantic.txt ./
RUN pip install --no-cache-dir -r requirements.txt
ARG SEMANTIC=1
RUN if [ "$SEMANTIC" = "1" ]; then \
    pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch && \
    pip install --no-cache-dir -r semantic.txt; fi
COPY --chown=user:user . .
RUN chown -R user:user /home/user/app
USER user
RUN mkdir -p store && python -m unittest discover -s tests -v
RUN if [ "$SEMANTIC" = "1" ]; then \
    python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2').save('/home/user/encoder')" && \
    EMBED_MODEL=/home/user/encoder python -c "from ranking import rank; assert rank('fraud',[{'text':'fraud prevention'}],1)"; fi
EXPOSE 7860
HEALTHCHECK --start-period=60s --interval=30s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:7860/health',timeout=5)"
CMD ["sh","-c","if [ -d /home/user/encoder ]; then export EMBED_MODEL=/home/user/encoder; fi; exec python -m uvicorn main:app --host 0.0.0.0 --port 7860"]
