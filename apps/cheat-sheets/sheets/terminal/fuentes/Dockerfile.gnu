FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends jq less python3 && rm -rf /var/lib/apt/lists/*
RUN ln -s /usr/bin/python3 /usr/local/bin/python
