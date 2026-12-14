FROM apache/spark:3.5.9

USER root
RUN python3 -m pip install --no-cache-dir "numpy<2"
COPY --chown=spark:spark jobs /opt/jobs
USER spark
