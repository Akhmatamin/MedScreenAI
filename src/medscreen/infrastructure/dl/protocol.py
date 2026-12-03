"""Length-prefixed pickle messages between the API process and the retina worker (stdin/stdout)."""
import pickle
import struct
from typing import Any, BinaryIO


def read(stream: BinaryIO) -> Any | None:
    """Returns None when the other side has closed the pipe."""
    head = stream.read(4)
    if len(head) < 4:
        return None
    (size,) = struct.unpack(">I", head)
    body = stream.read(size)
    return pickle.loads(body) if len(body) == size else None


def write(stream: BinaryIO, message: Any) -> None:
    data = pickle.dumps(message)
    stream.write(struct.pack(">I", len(data)) + data)
    stream.flush()
