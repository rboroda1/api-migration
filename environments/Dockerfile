FROM python:3.10-slim
ARG SKLEARN_VERSION
RUN pip install --no-cache-dir numpy==1.24.4 scipy==1.10.1 scikit-learn==${SKLEARN_VERSION} && pip check
RUN useradd --create-home --uid 10001 runner
USER runner
WORKDIR /tmp
ENTRYPOINT ["python", "-I", "-c"]
