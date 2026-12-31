"""The checks an upload must pass before anything is stored."""

import pytest

from app.modules.documents.exceptions import (
    ContentDoesNotMatchType,
    EmptyFile,
    FileTooLarge,
    UnsupportedFileType,
)
from app.modules.documents.service import max_upload_bytes, safe_filename, validate_upload

PDF = b"%PDF-1.4\nunit test\n"
JPEG = b"\xff\xd8\xff\xe0 unit test"
PNG = b"\x89PNG\r\n\x1a\n unit test"


@pytest.mark.parametrize(
    ("content_type", "data"),
    [("application/pdf", PDF), ("image/jpeg", JPEG), ("image/png", PNG)],
)
def test_accepted_types_pass(content_type, data):
    validate_upload(content_type, data)


@pytest.mark.parametrize("content_type", ["text/plain", "application/zip", "image/gif", ""])
def test_other_types_are_refused(content_type):
    with pytest.raises(UnsupportedFileType):
        validate_upload(content_type, b"anything")


def test_content_must_match_the_declared_type():
    with pytest.raises(ContentDoesNotMatchType):
        validate_upload("application/pdf", PNG)


def test_an_empty_file_is_refused():
    with pytest.raises(EmptyFile):
        validate_upload("application/pdf", b"")


def test_a_file_at_the_limit_passes_and_one_byte_over_is_refused():
    limit = max_upload_bytes()
    validate_upload("application/pdf", PDF.ljust(limit, b"0"))
    with pytest.raises(FileTooLarge):
        validate_upload("application/pdf", PDF.ljust(limit + 1, b"0"))


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ("passport.pdf", "passport.pdf"),
        ("bank statement (final).pdf", "bank_statement_final_.pdf"),
        ("../../etc/passwd", "passwd"),
        ("नागरिकता.pdf", "pdf"),
        ("...", "document"),
        ("", "document"),
        (None, "document"),
    ],
)
def test_filenames_are_reduced_to_safe_characters(given, expected):
    assert safe_filename(given) == expected


def test_long_filenames_are_cut_to_120_characters():
    assert len(safe_filename("a" * 500 + ".pdf")) == 120
