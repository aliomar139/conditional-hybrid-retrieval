# Build from the repository root:
#   docker build -f demo/Dockerfile -t hybrid-retrieval-demo .
#   docker run --rm -p 127.0.0.1:8000:8000 -v hybrid-retrieval:/cache hybrid-retrieval-demo
FROM python:3.12-slim

WORKDIR /app
RUN pip install --no-cache-dir torch==2.16.0 --index-url https://download.pytorch.org/whl/cpu
COPY demo/requirements.txt demo/requirements.txt
RUN pip install --no-cache-dir -r demo/requirements.txt

COPY cascaded-blended-rag/data_loader.py cascaded-blended-rag/data_loader.py
COPY cascaded-blended-rag/src cascaded-blended-rag/src
COPY cascaded-blended-rag/experiments/12_calibrate_nfcorpus_train_check_dev.py cascaded-blended-rag/experiments/
COPY cascaded-blended-rag/results/nfcorpus_frozen_retention_routers.json cascaded-blended-rag/results/
COPY final_results final_results
COPY demo demo

# The volume keeps the models and indexes between runs.
RUN useradd --create-home app && mkdir /cache && chown app /cache
USER app
ENV DEMO_CACHE=/cache HF_HOME=/cache/huggingface
VOLUME /cache
EXPOSE 8000
CMD ["python", "demo/app.py", "--host", "0.0.0.0"]
