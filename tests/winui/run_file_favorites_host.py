"""Compile the actual bookmark store and file favorites controller with in-memory OS stubs."""
import pathlib
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[2]
out = pathlib.Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
src = (root / "src/base/bookmark_store.cpp").read_text(encoding="utf-8")
slices = [
    ("bool hasForbidden(", "bool utf8ToWide("),
    ("bool profileMatches(", "bool decodeLegacy("),
    ("MutationResult Store::add(", "ImportResult Store::importLegacy("),
]
(out / "favorite-store.inc").write_text(
    "\n".join(src[src.index(a):src.index(b, src.index(a))] for a, b in slices),
    encoding="utf-8",
)
ui = (root / "app/winui/bookmark_features.cpp").read_text(encoding="utf-8")
a = ui.index("void MainWindow::OnOpenFileFavorite(")
b = ui.index("void MainWindow::InitializeBookmarks()", a)
(out / "favorite-open.inc").write_text(ui[a:b], encoding="utf-8")
exe = out / "file-favorites-host"
cmd = [
    "g++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
    "-fsanitize=undefined", "-I" + str(out), "-I" + str(root / "src/base"),
    str(root / "tests/winui/native_file_favorites.cpp"), "-o", str(exe),
]
print("COMPILE:", " ".join(cmd), flush=True)
result = subprocess.run(cmd, check=False)
print("COMPILE EXIT:", result.returncode, flush=True)
if result.returncode:
    sys.exit(result.returncode)
result = subprocess.run([exe], check=False)
print("RUN EXIT:", result.returncode, flush=True)
sys.exit(result.returncode)
