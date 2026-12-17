"""Strict public contracts for the fictional weekly benchmark."""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

Week = Literal["2026-01-05", "2026-01-12", "2026-01-19"]
Code = Literal["NOVA", "ÉON"]
Number = Literal["007", "012", "001"]
PRINTINGS = {"NOVA": ("007", "012"), "ÉON": ("001",)}


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", validate_default=True)


class Window(Contract):
    set_code: Code
    start: Week = "2026-01-12"
    end: Literal["2026-01-12", "2026-01-19", "2026-01-26"] = "2026-01-19"
    period: Literal["week", "total"] = "week"

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.start >= self.end or (
            self.period == "total" and self.start < "2026-01-19" < self.end
        ):
            raise ValueError("Use ordered weekly boundaries and avoid partial coverage for totals.")
        return self


class SetQuery(Window):
    metric: Literal["C2-002", "C2-001"]


class CardQuery(Window):
    metric: Literal["C1-001", "C1-002"]
    collector_number: Number | None = Field(
        None, description="Exact printing string including leading zeros. Omit for ranking."
    )
    top: int = Field(5, ge=1, le=5, description="Maximum printings per period.")

    @model_validator(mode="after")
    def printing(self) -> Self:
        if self.collector_number and self.collector_number not in PRINTINGS[self.set_code]:
            raise ValueError("Unknown printing for set.")
        return self


class Growth(Contract):
    set_code: Code
    previous: Week
    current: Week

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.previous >= self.current:
            raise ValueError("Previous week must precede current week.")
        return self


class Row(Contract):
    start: Week
    collector_number: Number | None
    numerator: int | None
    denominator: int | None
    value: float | None
    status: Literal["available", "missing"]


class Evidence(Contract):
    source: str
    set_code: Code


class Adoption(Evidence):
    metric: Literal["C1-001", "C1-002", "C2-001", "C2-002"]
    unit: Literal["percent", "copies"]
    rows: list[Row]


class Change(Evidence):
    status: Literal["available", "missing"]
    previous: Week
    current: Week
    denominators: list[int | None]
    change_pp: float | None
    contributions_pp: dict[Number, float]
    residual_pp: float | None
