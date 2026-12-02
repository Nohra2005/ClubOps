"""Assets (D-12): reference files kept outside the know-how items.

Contacts are not here: they are relationship facts in the club's knowledge (D-271), so the planner and the
chatbot read them and they go through the same review as every other fact.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from clubops.contracts.common import ClubId, Contract

AssetId = Annotated[str, StringConstraints(pattern=r"^as-[a-z0-9-]{2,63}$")]


class AssetKind(StrEnum):
    LOGO = "logo"
    TEMPLATE = "template"
    SIGNED_AGREEMENT = "signed_agreement"
    PHOTO = "photo"
    OTHER = "other"


class Asset(Contract):
    asset_id: AssetId
    club_id: ClubId | None = Field(description="None for AUB-wide files (official forms)")
    name: str = Field(max_length=120)
    kind: AssetKind
    owner: str = Field(max_length=120, description="whose logo or file this is")
    official: bool = Field(description="True only for files from the owner; never a redrawn copy (D-07)")
    file_ref: str = Field(max_length=300, description="where the file is stored; never the file itself")
    vector: bool = False
    width_px: int | None = Field(default=None, ge=1)
    height_px: int | None = Field(default=None, ge=1)
    allowed_uses: list[str] = Field(default_factory=list, description="e.g. 'club posters', 'not on bibs'")

    @model_validator(mode="after")
    def _size(self) -> Self:
        if not self.vector and (self.width_px is None) != (self.height_px is None):
            raise ValueError("give both width and height, or neither")
        return self
