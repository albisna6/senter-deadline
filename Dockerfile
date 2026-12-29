FROM python:3.12-slim
WORKDIR /app
COPY app.py connector.py README.md ./
ENV PORT=8080
EXPOSE 8080
CMD ["python3", "app.py", "serve"]






