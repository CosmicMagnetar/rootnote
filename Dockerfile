FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8765 ROOTNOTE_HOST=0.0.0.0 ROOTNOTE_DB_PATH=/data/rootnote.db
WORKDIR /app
COPY . /app
RUN useradd --system --create-home --uid 10001 rootnote && mkdir /data && chown rootnote:rootnote /data
USER rootnote
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import socket;s=socket.create_connection(('127.0.0.1',8765),3);s.close()" || exit 1
CMD ["python","server.py"]
