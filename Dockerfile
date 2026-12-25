FROM python:3.12-slim AS base
WORKDIR /service
ENV PYTHONDONTWRITEBYTECODE=1
RUN pip install --no-cache-dir fastapi==0.124.4 uvicorn==0.38.0

FROM base AS convert
RUN pip install --no-cache-dir scikit-learn==1.6.1 joblib==1.4.2
COPY export.py app.py ./
RUN python export.py download && mkdir /out && chown 65534 /out
USER 65534
WORKDIR /out
RUN --network=none ln -s /service/model.joblib . && ln -s /service/source . && python /service/export.py convert

FROM base
COPY --from=convert /out/tree.json ./
COPY app.py ./
USER 65534
EXPOSE 8080
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8080","--no-access-log"]
