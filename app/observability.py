import os

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006")

from phoenix.otel import register

tracer_provider = register(
    project_name="precios",
    protocol="http/protobuf",
    auto_instrument=True,
)
