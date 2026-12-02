FROM debian:trixie-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        foot fonts-dejavu-mono grim jq python3 python3-prompt-toolkit sway util-linux wtype \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY bin/sway-ask bin/sway-ask-chat bin/
COPY install.sh config.example.toml README.md ./
COPY tests/__init__.py tests/chat_stub.py tests/
COPY tests/sway/test_panel.py tests/sway/

ENV SWAY_TEST_ARTIFACTS=/tmp/sway-test-artifacts
USER 1000:1000
CMD ["python3", "-m", "unittest", "-v", "tests.sway.test_panel"]
