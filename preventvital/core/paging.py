"""
Pages for lists that grow with use (audit package 6, AUD-01-010).

    ?page=2&per_page=50   ->   the second fifty, with `total`, `page` and `per_page` beside the list

A request without `page` gets the whole list, as before. `page_size` (at most 100) is another name for `per_page`, and
asking for it alone asks for the first page (OPT-01).
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from flask import request

from .errors import ApiError

MAX_PER_PAGE = 200
MAX_PAGE_SIZE = 100


def _number(name: str, default: int, most: int) -> int:
    text = request.args.get(name, "")
    if not text:
        return default
    if not (text.isascii() and text.isdigit() and len(text) < 10 and 1 <= int(text) <= most):
        raise ApiError(400, "invalid_field", f"'{name}' must be a whole number from 1 to {most}.", fields=[name])
    return int(text)


@dataclass
class Page:
    page: int
    per_page: int
    asked: bool
    sized: bool = False
    total: int = field(default=0, init=False)

    @classmethod
    def asked_for(cls) -> Page:
        sized = bool(request.args.get("page_size"))
        size = _number("page_size", 25, MAX_PAGE_SIZE) if sized else _number("per_page", 50, MAX_PER_PAGE)
        return cls(_number("page", 1, 10**9 - 1), size, sized or bool(request.args.get("page")), sized)

    def cut(self, rows: Sequence[Any]) -> Sequence[Any]:
        self.total = len(rows)
        return rows[(self.page - 1) * self.per_page:self.page * self.per_page] if self.asked else rows

    def info(self) -> dict[str, int]:
        out = {"total": self.total, "page": self.page, "per_page": self.per_page} if self.asked else {}
        return out | {"page_size": self.per_page} if self.sized else out
