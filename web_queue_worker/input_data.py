"""Чтение журнала публичных поступлений без идентификаторов клиентов."""
import csv
from io import StringIO
from math import isfinite


def read_arrivals(text, horizon):
    if not isinstance(text, str) or len(text) > 1_000_000:
        raise ValueError("CSV должен быть текстовым файлом до 1 МБ")
    reader = csv.reader(StringIO(text.removeprefix("\ufeff")), strict=True)
    if next(reader, None) != ["arrival_s"]:
        raise ValueError("Первая строка CSV должна быть arrival_s")
    times = []
    for line, row in enumerate(reader, 2):
        if not row:
            continue
        try:
            if len(row) != 1:
                raise ValueError()
            value = float(row[0])
            if not isfinite(value) or not 0 <= value < horizon:
                raise ValueError()
        except ValueError:
            raise ValueError(f"CSV, строка {line}: введите время от 0 до горизонта, не включая горизонт") from None
        times.append(value)
        if len(times) > 100_000:
            raise ValueError("В CSV допустимо до 100 000 поступлений")
    if not times:
        raise ValueError("Добавьте в CSV хотя бы одно поступление")
    return sorted(times)
