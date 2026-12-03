"""Retina model client: runs the model in a separate process.

Why: on macOS PyTorch and LightGBM in one process crash with a segmentation fault (two OpenMP copies).
IMPORTANT: never import torch, or `retina_model`, in the API process.
"""
import subprocess
import sys
import threading
from pathlib import Path

from medscreen.domain.errors import InvalidImage, RetinaModelUnavailable
from medscreen.domain.retina import EyeAssessment
from medscreen.infrastructure.dl import protocol


class RetinaWorkerClient:
    def __init__(self, weights: Path, meta: Path):
        self._command = [sys.executable, "-m", "medscreen.infrastructure.dl.worker", str(weights), str(meta)]
        self._lock = threading.Lock()  # one pipe, many request threads
        self._process: subprocess.Popen | None = None

    def start(self) -> None:
        """Starts the worker and waits until the model is loaded."""
        self._call(("ping", None))

    def stop(self) -> None:
        with self._lock:
            if self._process:
                self._process.kill()
                self._process.communicate()
                self._process = None

    def analyze(self, image: bytes) -> EyeAssessment:
        return self._call(("analyze", image))

    def _call(self, request: tuple):
        with self._lock:
            if self._process is None or self._process.poll() is not None:  # first call, or the worker has crashed
                self._process = subprocess.Popen(self._command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            try:
                protocol.write(self._process.stdin, request)
                response = protocol.read(self._process.stdout)
            except OSError:
                response = None
            if response is None:
                self._process.kill()
                self._process.wait()  # so that the next request starts a fresh worker
        if response is None:
            raise RetinaModelUnavailable("The retina model has stopped. Please try again.")
        status, payload = response
        if status == "invalid_image":
            raise InvalidImage("The file could not be opened as an image. Please upload a JPG or PNG.")
        if status == "error":
            raise RetinaModelUnavailable("The retina model failed to process the photo.", [payload])
        return payload
