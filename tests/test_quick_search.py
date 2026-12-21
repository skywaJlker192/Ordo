from pathlib import Path

from ordo.gui.quick_search import conversion_formats
from ordo.radial import parse_radial


def test_quick_search_is_available_in_default_radial_menu():
    radial = parse_radial(None)
    assert "builtin:search" in radial.items


def test_document_conversion_formats_exclude_original_type():
    formats = conversion_formats(Path("report.docx"))
    assert "pdf" in formats
    assert "docx" not in formats


def test_spreadsheet_and_image_formats_are_limited_to_supported_outputs():
    assert "xlsx" in conversion_formats(Path("table.csv"))
    assert conversion_formats(Path("photo.png")) == ("pdf",)
    assert conversion_formats(Path("unknown.bin")) == ()
