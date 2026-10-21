FROM ghcr.io/astral-sh/uv:python3.13-bookworm

# Build deps for dlib (with OpenBLAS, so cblas is present) and PyAudio; runtime libs for
# OpenCV/pygame windows over X11 and PyAudio through the host's PulseAudio/PipeWire socket.
RUN apt-get update && apt-get install -y --no-install-recommends \
        cmake build-essential libopenblas-dev liblapack-dev portaudio19-dev \
        libgl1 libglib2.0-0 libsm6 libxext6 libxrender1 libsdl2-2.0-0 \
        libasound2-plugins pulseaudio-utils bzip2 \
    && rm -rf /var/lib/apt/lists/* \
    && printf 'pcm.!default pulse\nctl.!default pulse\n' > /etc/asound.conf

WORKDIR /app
ENV UV_LINK_MODE=copy UV_COMPILE_BYTECODE=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-install-project

# dlib model files are not in git
RUN mkdir -p face_reco/models && cd face_reco/models \
    && for f in dlib_face_recognition_resnet_model_v1 shape_predictor_68_face_landmarks; do \
         curl -fsSL --retry 5 -O http://dlib.net/files/$f.dat.bz2 && bunzip2 $f.dat.bz2; done

COPY . .

# faster-whisper (CTranslate2) needs CUDA 12 libs; torch's wheels already ship them in the venv.
ENV PATH=/app/.venv/bin:$PATH \
    VIRTUAL_ENV=/app/.venv \
    PYTHONUNBUFFERED=1 \
    LD_LIBRARY_PATH=/app/.venv/lib/python3.13/site-packages/nvidia/cublas/lib:/app/.venv/lib/python3.13/site-packages/nvidia/cudnn/lib

CMD ["python", "supervisor.py"]
