"""B26 owned VM acceptance: explicit save, restart, missing path, and list-only removal."""
from pathlib import Path
from paths import ROOT, app_exe
from profile_guard import assert_legacy_profile_unchanged, snapshot_legacy_profile
from uia_polling import wait_until
import ctypes as c
import os
import subprocess
import tempfile
from ctypes import wintypes as W
from pywinauto import Desktop

CONFIG = os.environ.get("FLY_MIGRATION_CONFIGURATION", "Release")
assert CONFIG in ("Debug", "Release")
EXE = app_exe(CONFIG)
assert EXE.exists(), EXE
BASE = ROOT / "logs" / "b26-file-favorites-owned"
BASE.mkdir(parents=True, exist_ok=True)
owned = Path(tempfile.mkdtemp(prefix="b26-file-favorites-", dir=BASE))
source = owned / "fixture"
source.mkdir()
selected = source / "synthetic-favorite.txt"
data = b"B26 fixture only"
selected.write_bytes(data)
appdata = owned / "appdata"
localdata = owned / "localdata"
tmp = owned / "tmp"
for folder in (appdata, localdata, tmp):
    folder.mkdir()
profile = localdata / "flyExplorer"
profile.mkdir()
(profile / "ui-preferences-v1.txt").write_bytes(
    b"schema=2\r\nlanguage=ko-KR\r\ntheme=dark\r\nview=details\r\n"
)
real_conf, before = snapshot_legacy_profile()
u = c.windll.user32
CALL = c.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
u.EnumWindows.argtypes = [CALL, W.LPARAM]
u.GetWindowThreadProcessId.argtypes = [W.HWND, c.POINTER(W.DWORD)]
u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]
u.SetWindowPos.argtypes = [W.HWND, W.HWND, c.c_int, c.c_int,
                           c.c_int, c.c_int, W.UINT]

def windows(pid):
    found = []
    @CALL
    def callback(hwnd, _):
        owner = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, c.byref(owner))
        if owner.value == pid and u.IsWindowVisible(hwnd):
            found.append(int(hwnd))
        return 1
    u.EnumWindows(callback, 0)
    return found

def eventually(fn, label, timeout=10):
    return wait_until(fn, label, seconds=timeout, interval=.15)

def launch(start):
    env = {
        **os.environ,
        "APPDATA": str(appdata),
        "LOCALAPPDATA": str(localdata),
        "TEMP": str(tmp),
        "TMP": str(tmp),
    }
    process = subprocess.Popen(
        [str(EXE), str(start)], cwd=EXE.parent, env=env,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    eventually(lambda: bool(windows(process.pid)) or process.poll() is not None,
               "bookmark WinUI window did not appear")
    assert process.poll() is None, process.returncode
    hwnd = windows(process.pid)[0]
    u.SetWindowPos(hwnd, 0, 120, 70, 972, 720, 0x0040)
    win = Desktop(backend="uia").window(handle=hwnd)
    element = lambda name: win.child_window(auto_id=name, process=process.pid)
    eventually(lambda: str(start).lower() in
               element("AddressBox").get_value().lower(),
               "bookmark fixture did not finish initial navigation", 18)
    return process, hwnd, win, element

def close(process, hwnd):
    u.PostMessageW(hwnd, 0x0010, 0, 0)
    process.wait(timeout=12)
    assert process.returncode == 0, process.returncode

def invoke(target):
    try:
        target.invoke()
    except Exception:
        target.click()

favorite_file = profile / "file-favorites-v1.txt"
folder_file = profile / "bookmarks-v1.txt"

def favorite_panel(element):
    invoke(element("BookmarkManagerButton"))
    eventually(lambda: element("FileFavoriteBox").exists(timeout=.2),
               "B26 favorites combo did not appear")

def button(win, name):
    return win.child_window(title=name, control_type="Button", process=win.element_info.process_id)

def choose(win, element):
    combo = element("FileFavoriteBox").wrapper_object()
    combo.expand()
    from pywinauto.uia_defines import IUIA, NoPatternInterfaceError
    api = IUIA().iuia
    containers = [combo, *combo.descendants(control_type="List")]
    def match():
        owned = []
        for item in win.descendants(control_type="ListItem"):
            if (item.element_info.process_id != combo.element_info.process_id or
                    item.window_text() != selected.name or not item.is_visible()):
                continue
            try:
                container = item.iface_selection_item.CurrentSelectionContainer
            except NoPatternInterfaceError:
                continue
            if any(api.CompareElements(container, owner.element_info.element) for owner in containers):
                if not any(api.CompareElements(item.element_info.element, seen.element_info.element)
                           for seen in owned):
                    owned.append(item)
        return owned[0] if len(owned) == 1 else None
    item = eventually(match, "B26 unique favorite combo selection not present", 12)
    item.iface_selection_item.Select()
    assert item.iface_selection_item.CurrentIsSelected
    combo.collapse()

p = hwnd = None
try:
    p, hwnd, win, element = launch(source)
    assert not favorite_file.exists(), "B26 profile written before explicit action"
    def sample_row():
        rows = [
            r for r in element("LeftFiles").descendants(control_type="ListItem")
            if r.element_info.process_id == p.pid and selected.stem in r.window_text()
        ]
        if len(rows) == 1:
            return rows[0]
        return None
    row = eventually(sample_row, "B26 sample file row missing", 18)
    row.iface_selection_item.Select()
    assert row.iface_selection_item.CurrentIsSelected
    favorite_panel(element)
    assert not favorite_file.exists(), "B26 profile written by opening panel"
    old_folder = folder_file.read_bytes() if folder_file.exists() else None
    invoke(button(win, "선택 파일 즐겨찾기 추가"))
    eventually(lambda: favorite_file.is_file(), "B26 favorite not saved")
    original = favorite_file.read_bytes()
    assert original.startswith(b"schema=file-favorites-1\r\n")
    assert str(selected).encode("utf-8") in original
    assert (folder_file.read_bytes() if folder_file.exists() else None) == old_folder
    assert selected.read_bytes() == data
    print("B26 explicit add and separate schema PASS", flush=True)
    close(p, hwnd)
    p = hwnd = None

    # Rename only our fabricated file after clean app exit; never invoke its
    # default application. Missing lookup must not remove the saved entry.
    moved = source / "synthetic-moved.txt"
    selected.rename(moved)
    p, hwnd, win, element = launch(source)
    favorite_panel(element)
    choose(win, element)
    invoke(button(win, "즐겨찾기 파일 열기"))
    eventually(lambda: "파일이 없거나 접근할 수 없습니다" in element("StatusText").window_text(),
               "B26 missing file did not report failure", 18)
    assert favorite_file.read_bytes() == original and moved.read_bytes() == data
    print("B26 relaunch and missing favorite retained PASS", flush=True)
    invoke(button(win, "파일 즐겨찾기만 제거"))
    eventually(lambda: favorite_file.read_bytes() == b"schema=file-favorites-1\r\n",
               "B26 list-only removal not saved")
    assert moved.read_bytes() == data and not selected.exists()
    assert (folder_file.read_bytes() if folder_file.exists() else None) == old_folder
    close(p, hwnd)
    p = hwnd = None
    print("B26 list-only removal and original bytes PASS", flush=True)
finally:
    if p is not None and p.poll() is None:
        if hwnd is not None:
            u.PostMessageW(hwnd, 0x0010, 0, 0)
            try:
                p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                pass
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=8)
    assert_legacy_profile_unchanged(real_conf, before)
