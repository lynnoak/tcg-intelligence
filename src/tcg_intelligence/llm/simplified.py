"""V3 model inputs only. Execution always uses strict V2 requests."""

from datetime import timedelta
from typing import Literal

from pydantic import Field

from .analytics import SPECS, CardMetric, Identifier, SetMetric, boundary, demo
from .contracts import Contract
from .registry import parameters_from_contract


class Window(Contract):
    window: str = Field(
        description="Monday YYYY-MM-DD for one week, latest_week, or YYYY-MM-DD/YYYY-MM-DD with exclusive end."
    )
    set_code: Identifier | None = None
    series: Literal["week", "month"] | None = Field(
        None, description="Only for a time series. Omit for a single total or ranking."
    )
    top: int | None = Field(None, ge=1, le=20, description="Only for ranking. Omit otherwise.")


class SetWindow(Window):
    metric: SetMetric


class CardWindow(Window):
    metric: CardMetric
    collector_number: Identifier | None = Field(
        None, description="Exact printing string. Omit when ranking."
    )


V2 = {name: contract for name, contract, _ in SPECS}
V3 = {**V2, "query_set_adoption": SetWindow, "query_card_adoption": CardWindow}


def normalize(name: str, request: Contract) -> Contract:
    if type(request) is not V3[name]:
        raise ValueError("Wrong input type")
    if not isinstance(request, Window):
        return request
    if "/" in request.window:
        start, end = request.window.split("/")
        boundary(start, "total")
        boundary(end, "total")
    else:
        monday = (
            demo.END - timedelta(days=7)
            if request.window == "latest_week"
            else boundary(request.window, "week")
        )
        start, end = str(monday), str(monday + timedelta(days=7))
    if request.series and request.top is not None:
        raise ValueError("Cannot combine ranking and time series")
    args = request.model_dump(exclude={"window", "series"}, exclude_none=True)
    mode = (
        "time_series"
        if request.series
        else "ranking"
        if request.top is not None
        else "single_entity"
    )
    return V2[name].model_validate(
        {**args, "start": start, "end": end, "mode": mode, "period": request.series or "total"}
    )


def snapshot() -> dict:
    return {
        "version": "3.0",
        "internal": "2.0",
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": description,
                    "parameters": parameters_from_contract(V3[name]),
                },
            }
            for name, _, description in SPECS
        ],
    }
