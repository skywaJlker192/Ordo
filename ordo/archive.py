"""Safe archive review and copy planning.

The source tree is read-only: files are inspected and copied into a separate
destination after the caller has shown the returned plan to the user.
"""
from __future__ import annotations

import hashlib
import os
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .filetypes import detect


@dataclass(frozen=True)
class ArchiveItem:
    source: Path
    relative_source: Path
    kind: str
    date_group: str
    size: int
    sha256: str
    duplicate_of: Optional[Path]
    destination: Optional[Path]


@dataclass(frozen=True)
class ArchivePlan:
    source_root: Path
    destination_root: Path
    items: Tuple[ArchiveItem, ...]

    @property
    def copies(self) -> Tuple[ArchiveItem, ...]:
        return tuple(item for item in self.items if item.destination is not None)

    @property
    def duplicates(self) -> Tuple[ArchiveItem, ...]:
        return tuple(item for item in self.items if item.duplicate_of is not None)


def _digest(path: Path, chunk_size: int = 1024 * 1024) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _unique_path(path: Path, reserved: set[Path]) -> Path:
    candidate = path
    index = 1
    while candidate.exists() or candidate in reserved:
        candidate = path.with_name(f"{path.stem} ({index}){path.suffix}")
        index += 1
    return candidate


def plan_archive(source_root: Path, destination_root: Path) -> ArchivePlan:
    """Inspect regular files recursively, grouping by detected type and mtime.

    Exact-content duplicates are reported and only the first copy is scheduled.
    The destination must be separate from the source, so applying a plan cannot
    mutate the archive being reviewed.
    """
    source_root = Path(source_root).expanduser().resolve()
    destination_root = Path(destination_root).expanduser().resolve()
    if not source_root.is_dir():
        raise ValueError(f"Исходная папка не найдена: {source_root}")
    if _inside(destination_root, source_root) or _inside(source_root, destination_root):
        raise ValueError("Папка результата должна быть отдельно от исходной папки")

    hashes: Dict[str, Path] = {}
    reserved: set[Path] = set()
    items: List[ArchiveItem] = []
    for path in sorted(source_root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        stat = path.stat()
        info = detect(path)
        date_group = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m")
        relative = path.relative_to(source_root)
        digest = _digest(path)
        duplicate_of = hashes.get(digest)
        destination: Optional[Path] = None
        if duplicate_of is None:
            hashes[digest] = path
            target_dir = destination_root / info.kind / date_group
            destination = _unique_path(target_dir / path.name, reserved)
            reserved.add(destination)
        items.append(ArchiveItem(
            source=path,
            relative_source=relative,
            kind=info.kind,
            date_group=date_group,
            size=stat.st_size,
            sha256=digest,
            duplicate_of=duplicate_of,
            destination=destination,
        ))
    return ArchivePlan(source_root, destination_root, tuple(items))


def apply_archive_plan(plan: ArchivePlan) -> Tuple[Path, ...]:
    """Copy planned unique files, preserving metadata and never overwriting."""
    copied: List[Path] = []
    for item in plan.copies:
        assert item.destination is not None
        if _digest(item.source) != item.sha256:
            raise RuntimeError(f"Исходный файл изменился после предпросмотра: {item.source}")
        item.destination.parent.mkdir(parents=True, exist_ok=True)
        # O_EXCL prevents overwriting even if another process creates the path
        # between planning and copying.
        try:
            fd = os.open(item.destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        except FileExistsError:
            raise FileExistsError(f"Файл появился после предпросмотра: {item.destination}")
        try:
            with os.fdopen(fd, "wb") as target, item.source.open("rb") as source:
                shutil.copyfileobj(source, target)
            shutil.copystat(item.source, item.destination)
            if _digest(item.destination) != item.sha256:
                raise RuntimeError(f"Файл изменился во время копирования: {item.source}")
        except Exception:
            item.destination.unlink(missing_ok=True)
            raise
        copied.append(item.destination)
    return tuple(copied)
