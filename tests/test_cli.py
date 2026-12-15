import json

from animalens.cli import main


def test_cli_version_returns_zero(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "AnimaLean" in capsys.readouterr().out


def test_cli_check_reports_targets(tiny_video, capsys):
    assert main(["check", tiny_video]) == 0
    out = capsys.readouterr().out
    assert "lottie" in out and "gif" in out


def test_cli_convert_gif(tiny_video, tmp_path, capsys):
    rc = main(["convert", tiny_video, "-t", "gif", "-o", str(tmp_path), "--size", "32", "--frames", "5"])
    assert rc == 0
    assert any(p.suffix == ".gif" for p in tmp_path.iterdir())


def test_cli_convert_json_summary(tiny_video, tmp_path, capsys):
    rc = main(["convert", tiny_video, "-t", "apng", "-o", str(tmp_path), "--json", "--size", "16", "--frames", "3"])
    assert rc == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary[0]["outputs"]


def test_cli_check_missing_file(tmp_path):
    assert main(["check", str(tmp_path / "gone.mp4")]) == 1
