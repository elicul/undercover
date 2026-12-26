"""Run an isolated copy of the claims API for browser tests."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn
from backend.main import app
from e2e import stub


@app.post("/api/test/run", operation_id="test_run")
def run():
    """Run scripted claims."""
    stub.run()


@app.post("/api/test/continue", operation_id="test_continue")
def resume():
    """Release the first assessment."""
    stub.resume.set()


with TemporaryDirectory() as folder:
    os.environ["CLAIMS_DB"] = str(Path(folder) / "claims.db")
    uvicorn.run(app, port=8101)
