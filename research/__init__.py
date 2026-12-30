"""The Riverside Library Research Assistant."""

import os

# What people ask in a library is nobody's business. onnxruntime reports to its maker by default,
# and it must hear "no" before it starts (docs/Privacy.md in its repository).
os.environ.setdefault("ORT_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
