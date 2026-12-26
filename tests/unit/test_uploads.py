import pytest

from app.core.exceptions import InvalidInputError
from app.modules.books.validators import check_file, file_name, shelf_name, title_of


def test_names_are_made_tidy():
    assert file_name("C:\\books\\My_book (1).txt") == "My_book (1).txt"
    assert file_name("../../etc/passwd") == "passwd"
    assert file_name(None) == "book.txt"
    assert title_of("My_book (1).txt") == "My book"
    assert shelf_name("  Old   tales ") == "Old tales"
    assert shelf_name("") == "My books"


@pytest.mark.parametrize(
    ("name", "data", "problem"),
    [
        ("notes.docx", b"hello", "Unsupported"),
        ("no-extension", b"hello", "Unsupported"),
        ("book.txt", b"", "empty"),
        ("book.pdf", b"MZ this is a program", "not a real PDF"),
        ("book.epub", b"%PDF-1.4", "not a real EPUB"),
        ("book.txt", b"x" * (25 * 1024 * 1024 + 1), "over 25 MB"),
    ],
)
def test_wrong_files_are_refused(name, data, problem):
    with pytest.raises(InvalidInputError, match=problem):
        check_file(name, data)


def test_good_files_pass():
    check_file("book.PDF", b"\n%PDF-1.7")
    check_file("book.md", b"# Title")
