from pydantic import BaseModel, ConfigDict


class AppModel(BaseModel):
    """Base for every request and response schema: one place to change
    behaviour for all of them. `from_attributes` lets a schema be built
    straight from a database model."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
