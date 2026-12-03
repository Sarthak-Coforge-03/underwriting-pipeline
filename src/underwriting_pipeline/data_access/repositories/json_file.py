"""Repository over a folder of JSON files, one <record_id>.json per record."""

from pathlib import Path

from underwriting_pipeline.data_access.models import RecordModel
from underwriting_pipeline.data_access.repositories.base import Repository


class JsonFileRepository[RecordT: RecordModel](Repository[RecordT]):
    """Reads each record from <folder>/<record_id>.json.

    Attributes:
        folder: the folder holding the JSON files.
    """

    def __init__(self, record_model: type[RecordT], folder: Path) -> None:
        """Set which model the files hold and where they are.

        Args:
            record_model: the model class each file is parsed into, e.g. CreditReport.
            folder: folder of <record_id>.json files.
        """
        super().__init__(record_model)
        self.folder = folder

    def _find(self, record_id: str) -> RecordT | None:
        """Read and parse <folder>/<record_id>.json.

        Args:
            record_id: an ID already checked by Repository.get.

        Returns:
            The parsed record, or None if the file doesn't exist.

        Raises:
            pydantic.ValidationError: if the file doesn't match the model.
        """
        record_file = self.folder / f"{record_id}.json"
        if not record_file.is_file():
            return None
        return self.record_model.model_validate_json(record_file.read_text())
