"""The base every stored model extends."""

from pydantic import BaseModel, ConfigDict


class RecordModel(BaseModel):
    """Base for every record model: immutable, and strict about unknown fields.

    frozen: shared instances can't be changed by accident.
    extra="forbid": a typo in the data is an error, not a silently dropped field.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
