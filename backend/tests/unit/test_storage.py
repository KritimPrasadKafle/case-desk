"""Local file storage, in a temporary folder."""

import pytest

from app.core.storage import LocalStorage


async def test_a_saved_file_loads_back_unchanged(tmp_path):
    storage = LocalStorage(str(tmp_path))
    await storage.save("org/case/doc/passport.pdf", b"%PDF-1.4 content", "application/pdf")
    assert await storage.load("org/case/doc/passport.pdf") == b"%PDF-1.4 content"
    assert (tmp_path / "org" / "case" / "doc" / "passport.pdf").is_file()


@pytest.mark.parametrize("key", ["../outside.txt", "a/../../outside.txt", "/etc/outside.txt"])
async def test_keys_that_escape_the_storage_root_are_refused(tmp_path, key):
    storage = LocalStorage(str(tmp_path / "root"))
    with pytest.raises(ValueError, match="escapes"):
        await storage.save(key, b"x", "text/plain")
    with pytest.raises(ValueError, match="escapes"):
        await storage.load(key)
