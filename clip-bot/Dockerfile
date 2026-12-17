FROM node:22-bookworm-slim AS js-runtime
FROM python:3.12-slim-bookworm AS whisper-build
RUN apt-get update && apt-get install -y --no-install-recommends git cmake build-essential ca-certificates && rm -rf /var/lib/apt/lists/*
RUN git clone --depth 1 --branch v1.7.5 https://github.com/ggerganov/whisper.cpp.git /src/whisper && cmake -S /src/whisper -B /src/whisper/build -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF -DWHISPER_BUILD_EXAMPLES=ON -DGGML_NATIVE=OFF && cmake --build /src/whisper/build --config Release -j2 --target whisper-cli
FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg fonts-dejavu-core ca-certificates curl libgomp1 espeak-ng && rm -rf /var/lib/apt/lists/*
COPY --from=js-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=whisper-build /src/whisper/build/bin/whisper-cli /usr/local/bin/whisper-cli
RUN mkdir -p /opt/whisper && curl -fsSL --retry 3 https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin -o /opt/whisper/ggml-tiny.bin
RUN pip install "flask>=3.1,<4" gunicorn requests requests-toolbelt pillow "yt-dlp[default]" deep-translator "opencv-python-headless==4.11.0.86"
COPY patch_vk.py /tmp/patch_vk.py
RUN python /tmp/patch_vk.py
RUN node --version && yt-dlp --version && ffmpeg -version && whisper-cli --help >/dev/null 2>&1
WORKDIR /app
COPY app.py studio.py miniapp.py mini.html banner.mp4 ./
COPY smoke_test.py .
RUN python -m py_compile app.py studio.py miniapp.py smoke_test.py && python smoke_test.py
CMD ["gunicorn","--workers","1","--threads","4","--timeout","120","--bind","0.0.0.0:10000","app:app"]
