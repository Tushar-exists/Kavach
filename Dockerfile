FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md policy.yaml ./
COPY kavach ./kavach
RUN pip install --no-cache-dir . && useradd --system kavach && mkdir data && chown kavach data
USER kavach
EXPOSE 8787
CMD ["python", "-m", "kavach", "serve", "--host", "0.0.0.0"]
