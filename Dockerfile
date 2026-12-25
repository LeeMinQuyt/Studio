FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY server.py movie.py worker.py providers.py studio_pipeline.py projects.py ./
COPY static ./static
COPY skills ./skills
RUN mkdir -p /app/data && useradd -m -u 10001 app && chown -R app:app /app/data
USER app
EXPOSE 8000
CMD ["python", "server.py"]

