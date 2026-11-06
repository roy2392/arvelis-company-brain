FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000
WORKDIR /app
COPY integrations/remote-mcp/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt \
    && groupadd --gid 10001 app && useradd --uid 10001 --gid app --no-create-home app
COPY integrations/remote-mcp/ /app/integrations/remote-mcp/
COPY integrations/claude-fabric-mcp/presentation.py /app/integrations/claude-fabric-mcp/presentation.py
COPY config/demo.json /app/config/demo.json
USER 10001:10001
WORKDIR /app/integrations/remote-mcp
EXPOSE 8000
CMD ["uvicorn", "app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--timeout-graceful-shutdown", "10"]
