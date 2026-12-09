FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        build-essential cmake \
        libpango-1.0-0 libpangoft2-1.0-0 libgdk-pixbuf-2.0-0 \
        libffi-dev libcairo2 shared-mime-info && \
    rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Compile the C++ scheduler into /app (CMakeLists drops the .so one level up).
# Copied before the rest of the code so editing Python files doesn't recompile it.
COPY scheduler_engine ./scheduler_engine
RUN cd scheduler_engine && cmake -B build && cmake --build build
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]