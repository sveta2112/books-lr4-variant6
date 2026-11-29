"""Модель книги и клиент поискового API Open Library."""

import json
import re
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class CatalogError(Exception):
    """Каталог недоступен или прислал неожиданный ответ."""


def normalize_isbn(text):
    """Проверяет форму и контрольную цифру ISBN-10 или ISBN-13."""
    code = re.sub(r"[\s-]", "", text).upper()
    if re.fullmatch(r"[0-9]{9}[0-9X]", code):
        digits = [int(digit) for digit in code[:9]]
        digits.append(10 if code[-1] == "X" else int(code[-1]))
        if sum((10 - i) * digit for i, digit in enumerate(digits)) % 11 == 0:
            return code
    if re.fullmatch(r"97[89][0-9]{10}", code):
        total = sum(int(d) * (1 + 2 * (i % 2)) for i, d in enumerate(code))
        if total % 10 == 0:
            return code
    raise ValueError(
        "Проверьте ISBN. Нужен действительный ISBN-10 или ISBN-13."
    )


@dataclass(frozen=True)
class Book:
    key: str
    title: str
    authors: tuple[str, ...]
    year: int | None
    editions: int | None

    @classmethod
    def from_record(cls, record):
        key = str(record.get("key", "")).rsplit("/", 1)[-1]
        title = str(record.get("title") or "Без названия")
        names = record.get("author_name") or []
        authors = tuple(str(name) for name in names[:3]) if isinstance(
            names, list
        ) else ()
        return cls(key, title, authors, record.get("first_publish_year"),
                   record.get("edition_count"))

    def card(self, number):
        authors = ", ".join(self.authors)[:180] or "не указан"
        year = self.year if type(self.year) is int else "не указан"
        count = self.editions if type(self.editions) is int else "не указано"
        lines = [f"{number}. {self.title[:180]}", f"Автор: {authors}",
                 f"Первая публикация: {year} • Изданий в каталоге: {count}"]
        if re.fullmatch(r"OL[0-9]+W", self.key):
            lines.append(f"https://openlibrary.org/works/{self.key}")
        return "\n".join(lines)


class OpenLibraryClient:
    URL = "https://openlibrary.org/search.json"
    FIELDS = "key,title,author_name,first_publish_year,edition_count"

    def search(self, mode, query, limit):
        params = urlencode({mode: query, "limit": limit,
                            "fields": self.FIELDS})
        request = Request(f"{self.URL}?{params}", headers={
            "Accept": "application/json",
            "User-Agent": "Books-LR4-V6/1.0 (educational prototype)",
        })
        try:
            with urlopen(request, timeout=8) as response:
                records = json.load(response)["docs"]
            if not isinstance(records, list):
                raise ValueError("Неверный формат списка книг")
            return [Book.from_record(row) for row in records[:limit]
                    if isinstance(row, dict)]
        except (URLError, OSError, ValueError, KeyError, TypeError) as error:
            raise CatalogError from error
