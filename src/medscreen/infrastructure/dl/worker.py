"""Retina worker process: `python -m medscreen.infrastructure.dl.worker WEIGHTS META`. Torch lives only here."""
import io
import sys
from pathlib import Path

from PIL import Image

from medscreen.infrastructure.dl import protocol


def main(weights: str, meta: str) -> None:
    output = sys.stdout.buffer
    sys.stdout = sys.stderr  # prints and warnings must not corrupt the response channel
    from medscreen.infrastructure.dl.retina_model import RetinaModel

    model = RetinaModel(Path(weights), Path(meta))
    while (request := protocol.read(sys.stdin.buffer)) is not None:  # None: the API process has exited
        command, payload = request
        if command == "ping":
            protocol.write(output, ("ok", True))
            continue
        try:
            image = Image.open(io.BytesIO(payload))
            image.load()
        except Exception as e:  # noqa: BLE001  the worker must survive any bad input
            protocol.write(output, ("invalid_image", f"{type(e).__name__}: {e}"))
            continue
        try:
            protocol.write(output, ("ok", model.analyze(image)))
        except Exception as e:  # noqa: BLE001  the worker must survive any bad input
            protocol.write(output, ("error", f"{type(e).__name__}: {e}"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
