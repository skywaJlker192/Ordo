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
        ("Документы/Отчёт.txt", "Версия отчёта А".encode("utf-8")),
        ("Архивы/Отчёт.txt", "Версия отчёта Б — содержимое отличается".encode("utf-8")),
        ("Дубли/копия-07.txt", "Демонстрационное содержимое 07".encode("utf-8")),
    ]
    extensions = ["txt", "pdf", "png", "zip", "py"]
    for number in range(27):
        ext = "txt" if number == 7 else extensions[number % len(extensions)]
        payload = f"Демонстрационное содержимое {number:02d}".encode()
        if ext == "pdf":
            payload = b"%PDF-1.4\n" + payload
        elif ext == "png":
            payload = b"\x89PNG\r\n\x1a\n" + payload
        elif ext == "zip":
            payload = b"PK\x03\x04" + payload
        records.append((f"Пакет-{number % 4 + 1}/файл-{number:02d}.{ext}", payload))
    # This file is an exact-content duplicate of файл-07.txt, but has another name.
    records[2] = ("Дубли/копия-07.txt", "Демонстрационное содержимое 07".encode("utf-8"))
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
