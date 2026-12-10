FROM python:3.12-slim
WORKDIR /srv/app
COPY service.py .
USER 65532:65532
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --retries=3 CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/health', timeout=2).close()"]
ENTRYPOINT ["python", "-u", "-B", "service.py"]
