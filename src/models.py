# Data models

from datetime import date
from typing import Literal, Annotated

from pydantic import BaseModel, Field, model_validator, ConfigDict, StringConstraints

# Document
class Document(BaseModel):
    document_id: str
    version_id: str
    title: str
    revision_date: date
    organization: str | None = None
    file_path: str
    sha256: str

class SourceMetadata(BaseModel):
    section_type: Literal["main", "addendum", "appendix"] # 본문, 부칙, 별표

    chapter: int | None = None
    chapter_title: str | None = None

    article: str | None = None
    article_title: str | None = None

    addendum_date: date | None = None

    appendix_number: int | None = None
    appendix_title: str | None = None

class SourceLocation(BaseModel):
    start_offset: int = Field(ge=0)
    end_offset: int = Field(ge=0)
    page: int | None = None

    @model_validator(mode="after")
    def check_range(self):
        if self.end_offset <= self.start_offset:
            raise ValueError("end_offset must be gt start_offset")
        return self

class SourceUnit(BaseModel):
    source_id: str
    version_id: str
    metadata: SourceMetadata
    location: SourceLocation
    text: str

    @model_validator(mode="after")
    def check_length(self):
        if len(self.text) != (self.location.end_offset - self.location.start_offset):
            raise ValueError("Source text length does not match offsets")
        return self


# Triple
NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

class ExtractedTriple(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    subject: NonEmptyString
    predicate: NonEmptyString
    object: NonEmptyString

    source_ids: list[NonEmptyString] = Field(min_length=1)

class ExtractionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    triples: list[ExtractedTriple]

class Triple(ExtractedTriple):
    triple_id: str