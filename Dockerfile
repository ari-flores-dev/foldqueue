FROM python:3.12-slim

WORKDIR /code

# Install dependencies first so Docker caches this layer until pyproject.toml changes.
# Editable (-e) so Python imports app/ from /code, which the real code (and the dev volume) fills.
COPY pyproject.toml ./
COPY app/__init__.py app/__init__.py
RUN pip install --no-cache-dir -e ".[dev]"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
