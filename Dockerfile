FROM python:3.12-slim
WORKDIR /app
COPY src/ src/
ENV PORT=8080 DATA_DIR=/data/caller-memory
VOLUME ["/data"]
EXPOSE 8080
CMD ["python3", "src/mega_girl_voice.py"]
