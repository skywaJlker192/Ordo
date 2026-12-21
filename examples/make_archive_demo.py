"""Создаёт безопасный демонстрационный архив из 30 небольших файлов."""
from __future__ import annotations

import argparse
from datetime import datetime
import os
from pathlib import Path


def build_demo(root: Path) -> int:
    root = root.expanduser().resolve()
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"Папка не пуста: {root}")
    root.mkdir(parents=True, exist_ok=True)
    records = [
        ("Документы/Отчёт.txt", b"Версия отчёта А"),
        ("Архивы/Отчёт.txt", b"Версия отчёта Б — содержимое отличается"),
        ("Дубли/копия-07.txt", b"Демонстрационное содержимое 07"),
    ]
    records.extend(
        (f"Пакет-{n % 4 + 1}/файл-{n:02d}.txt", f"Демонстрационное содержимое {n:02d}".encode())
        for n in range(27)
    )
    # This file is an exact-content duplicate of файл-07.txt, but has another name.
    records[2] = ("Дубли/копия-07.txt", b"Демонстрационное содержимое 07")
    when = datetime(2026, 3, 10, 12, 0).timestamp()
    for relative, data in records:
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        os.utime(path, (when, when))
    return len(records)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="новая или пустая папка для тестового архива")
    args = parser.parse_args()
    count = build_demo(args.folder)
    print(f"Создано файлов: {count}")
    print("Ожидается: 30 файлов, 1 точный дубль и 2 разных файла с именем Отчёт.txt.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
