from animalens.batch.archive import build_zip


def test_zip_contains_all_files(tmp_path):
    root = tmp_path / "out"
    (root / "sub").mkdir(parents=True)
    first = root / "a.txt"
    second = root / "sub" / "b.txt"
    first.write_text("a", encoding="utf-8")
    second.write_text("b", encoding="utf-8")
    archive_path = build_zip([str(first), str(second)], str(tmp_path / "bundle.zip"), base_dir=str(root))
    import zipfile

    with zipfile.ZipFile(archive_path) as archive:
        names = set(archive.namelist())
    assert names == {"a.txt", "sub/b.txt"}


def test_zip_skips_missing(tmp_path):
    archive_path = build_zip([str(tmp_path / "nope.txt")], str(tmp_path / "empty.zip"))
    assert archive_path.endswith(".zip")


def test_zip_no_leftover_part_file(tmp_path):
    build_zip([], str(tmp_path / "clean.zip"))
    assert not (tmp_path / "clean.zip.part").exists()
