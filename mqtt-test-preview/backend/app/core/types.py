from typing import Annotated

from pydantic import Field, StringConstraints

type ZoneId = Annotated[int, Field(strict=True, ge=1)]

type HardwareId = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=64),
]

type MessageId = Annotated[
    str,
    StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=128),
]
