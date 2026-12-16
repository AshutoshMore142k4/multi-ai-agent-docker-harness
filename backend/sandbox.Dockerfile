# The image every agent run starts from. Build once on the server:
#   docker build -t forge-sandbox:latest -f backend/sandbox.Dockerfile backend
FROM python:3.12-slim
# Pre-install what agents usually need, since the sandbox has no network at run time
RUN pip install --no-cache-dir pytest flask requests \
 && useradd -m -u 1000 agent \
 && mkdir /workspace && chown agent:agent /workspace
USER agent
WORKDIR /workspace
