FROM python:3.12-slim-bookworm AS whisper-build
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v1.7.5 https://github.com/ggerganov/whisper.cpp.git /src/whisper && cmake -S /src/whisper -B /src/whisper/build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DGGML_NATIVE=OFF && cmake --build /src/whisper/build --config Release -j2 --target whisper-cli
FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core ca-certificates curl libgomp1 && rm -rf /var/lib/apt/lists/*
COPY --from=whisper-build /src/whisper/build/bin/whisper-cli /usr/local/bin/whisper-cli
RUN mkdir -p /opt/whisper && curl -fsSL --retry 3 https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin -o /opt/whisper/ggml-tiny.bin
RUN pip install flask gunicorn requests pillow yt-dlp deep-translator
WORKDIR /app
COPY app.py .
RUN python -m py_compile app.py
CMD ["gunicorn","--workers","1","--threads","4","--timeout","120","--bind","0.0.0.0:10000","app:app"]
