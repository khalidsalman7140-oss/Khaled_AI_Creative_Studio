from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_required_files_exist():
    for name in ("main.py", "requirements.txt", "README.md", "LICENSES.md", "run_app.bat"):
        assert (ROOT / name).is_file(), name

def test_portrait_exists():
    assert (ROOT / "assets" / "khaled_portrait.jpg").is_file()
