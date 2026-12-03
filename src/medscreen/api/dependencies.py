from typing import Annotated

from fastapi import Depends, Request, UploadFile

from medscreen.container import Container
from medscreen.domain.errors import InvalidImage


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def read_image(upload: UploadFile, max_mb: int) -> bytes:
    data = upload.file.read(max_mb * 1024 * 1024 + 1)
    if not data:
        raise InvalidImage("The uploaded file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise InvalidImage(f"The file is too large: the limit is {max_mb} MB.")
    return data
