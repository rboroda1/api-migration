FROM python:3.10-slim
ARG NUMPY_VERSION
RUN pip install --no-cache-dir numpy==${NUMPY_VERSION} && pip check
RUN useradd --create-home --uid 10001 runner
USER runner
WORKDIR /tmp
ENTRYPOINT ["python", "-I", "-c"]
