FROM ghcr.io/vadimdzitiev/mlops-hw1:f2d929c6f840a19a617c381ab257b9d6ca63e4ba
ARG RELEASE=1
ENV RELEASE=${RELEASE}
COPY app.py features.py seed.py /service/
