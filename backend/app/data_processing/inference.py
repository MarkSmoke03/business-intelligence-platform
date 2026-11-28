"""Infer a likely data type for each column, to help users map columns correctly."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from app.data_processing.parsers import parse_date, parse_decimal, parse_integer

InferredType = Literal["empty", "integer", "decimal", "date", "text"]
MATCH_THRESHOLD = 0.95  # share of non-empty values that must parse for a type to be chosen
SAMPLE_SIZE = 500


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    inferred_type: InferredType
    empty_count: int
    unique_count: int
    sample_values: list[str]

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "inferred_type": self.inferred_type,
            "empty_count": self.empty_count,
            "unique_count": self.unique_count,
            "sample_values": self.sample_values,
        }


def _share_parsing(values: list[str], parser: Callable[[str], object]) -> float:
    ok = 0
    for value in values:
        try:
            parser(value)
            ok += 1
        except ValueError:
            pass
    return ok / len(values)


def infer_type(values: list[str], date_format: str = "DD/MM/YYYY") -> InferredType:
    non_empty = [v for v in values if v != ""][:SAMPLE_SIZE]
    if not non_empty:
        return "empty"
    if _share_parsing(non_empty, parse_integer) >= MATCH_THRESHOLD:
        return "integer"
    if _share_parsing(non_empty, parse_decimal) >= MATCH_THRESHOLD:
        return "decimal"
    if _share_parsing(non_empty, lambda v: parse_date(v, date_format)) >= MATCH_THRESHOLD:
        return "date"
    return "text"


def profile_columns(frame: pd.DataFrame, date_format: str = "DD/MM/YYYY") -> list[ColumnProfile]:
    profiles = []
    for name in frame.columns:
        series = frame[name]
        values = series.tolist()
        non_empty = series[series != ""]
        profiles.append(
            ColumnProfile(
                name=str(name),
                inferred_type=infer_type(values, date_format),
                empty_count=int((series == "").sum()),
                unique_count=int(non_empty.nunique()),
                sample_values=[str(v) for v in non_empty.drop_duplicates().head(3).tolist()],
            )
        )
    return profiles
