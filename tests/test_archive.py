from datetime import datetime
from pathlib import Path
import os

import pytest

from ordo.archive import apply_archive_plan, plan_archive
from examples.make_archive_demo import build_demo


def _write(path: Path, data: bytes, month: int = 3) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    timestamp = datetime(2026, month, 10, 12, 0).timestamp()
    os.utime(path, (timestamp, timestamp))


def test_30_files_group_duplicates_and_preserve_source(tmp_path):
    source = tmp_path / "source"
    destination = tmp_path / "result"
    _write(source / "one" / "report.txt", b"first report")
    _write(source / "two" / "report.txt", b"different report")
    _write(source / "copy" / "report-copy.txt", b"content 0")
    extensions = ["txt", "pdf", "png", "zip", "py"]
    for number in range(27):
        ext = "txt" if number == 7 else extensions[number % len(extensions)]
        payload = f"content {number}".encode()
        if ext == "pdf":
            payload = b"%PDF-1.4\\n" + payload
        elif ext == "png":
            payload = b"\\x89PNG\\r\\n\\x1a\\n" + payload
        elif ext == "zip":
            payload = b"PK\\x03\\x04" + payload
        _write(source / f"set-{number % 3}" / f"item-{number}.{ext}", payload)

    before = {
        str(path.relative_to(source)): path.read_bytes()
        for path in source.rglob("*") if path.is_file()
    }
    assert len(before) == 30

    plan = plan_archive(source, destination)
    assert len(plan.items) == 30
    assert len(plan.duplicates) == 1
    assert len(plan.copies) == 29

    same_name = [item for item in plan.copies if item.source.name == "report.txt"]
    assert len(same_name) == 2
    assert same_name[0].destination != same_name[1].destination
    assert all(item.kind == "document" and item.date_group == "2026-03" for item in same_name)

    # Предпросмотр не создаёт папку результата и не меняет исходники.
    assert not destination.exists()
    copied = apply_archive_plan(plan)
    assert len(copied) == 29
    after = {
        str(path.relative_to(source)): path.read_bytes()
        for path in source.rglob("*") if path.is_file()
    }
    assert after == before


def test_destination_must_be_separate_from_source(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(ValueError, match="отдельно"):
        plan_archive(source, source / "sorted")


def test_apply_refuses_to_overwrite_a_file_created_after_preview(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "result"
    _write(source / "note.txt", b"source data")
    plan = plan_archive(source, destination)
    target = plan.copies[0].destination
    assert target is not None
    target.parent.mkdir(parents=True)
    target.write_bytes(b"keep me")
    with pytest.raises(FileExistsError):
        apply_archive_plan(plan)
    assert target.read_bytes() == b"keep me"


def test_apply_refuses_source_changes_after_preview(tmp_path):
    source, destination = tmp_path / "source", tmp_path / "result"
    _write(source / "note.txt", b"before")
    plan = plan_archive(source, destination)
    (source / "note.txt").write_bytes(b"after")
    with pytest.raises(RuntimeError, match="изменился"):
        apply_archive_plan(plan)
    assert not destination.exists()
    assert (source / "note.txt").read_bytes() == b"after"


def test_demo_generator_builds_mixed_archive(tmp_path):
    source = tmp_path / "demo"
    assert build_demo(source) == 30
    plan = plan_archive(source, tmp_path / "result")
    assert len(plan.items) == 30
    assert len(plan.duplicates) == 1
    assert len(plan.copies) == 29
    assert len({item.kind for item in plan.items}) >= 4
    reports = [item for item in plan.items if item.source.name == "Отчёт.txt"]
    assert len(reports) == 2
    assert reports[0].sha256 != reports[1].sha256
