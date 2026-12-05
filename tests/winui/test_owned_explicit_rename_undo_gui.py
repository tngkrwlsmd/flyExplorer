"""Run explicit-only B20 Undo against a normal Release using disposable files."""

import tempfile
from pathlib import Path
from ctypes import wintypes

from pywinauto import mouse

import benchmark_filtered_folder_gui as h
from paths import ROOT, app_exe
from test_owned_r07_restore_runtime_gui import (
    check_variant, file_identity, open_owned_rename, require_owned,
)


MENU_LABEL = "마지막 파일 이름 변경 되돌리기"


def run_case(exe, folder, collision):
    original = folder / "OwnedBefore.txt"
    target = folder / "OwnedAfter.txt"
    original.write_bytes(b"the original file must retain the same identity")
    identity = file_identity(original)
    payload = original.read_bytes()
    h.u.WindowFromPoint.argtypes = (wintypes.POINT,)
    h.u.WindowFromPoint.restype = wintypes.HWND

    with h.App(exe, folder, "b20-collision" if collision else "b20-success") as app:
        pid = app.app.pid

        def row(name):
            return next((item for item in app.rows() if name in item.window_text()), None)

        open_owned_rename(
            app.el("LeftFiles").wrapper_object(), lambda: row(original.name),
            app.el("RenameButton").wrapper_object(), pid,
        )
        editor = require_owned(app.el("FileNameBox").wrapper_object(), pid)
        h.wait(lambda: editor.get_value() == original.name, "exact name editor not opened")
        editor.iface_value.SetValue(target.name)
        editor.set_focus()
        h.wait(lambda: editor.element_info.element.CurrentHasKeyboardFocus
               and editor.get_value() == target.name, "test-owned editor not focused")
        app.keys("{ENTER}")
        # Waiting for the new row ensures ordinary rename settled without
        # auto-Undo and that its navigation refresh can no longer block the menu.
        h.wait(lambda: target.is_file() and not original.exists() and row(target.name)
               and app.el("UpButton").is_enabled(), "ordinary rename did not settle")
        assert file_identity(target) == identity and target.read_bytes() == payload

        if collision:
            with original.open("xb") as stream:
                stream.write(b"occupied original must stay untouched")
            h.wait(lambda: row(original.name) and app.el("UpButton").is_enabled(),
                   "collision fixture not visible")
            occupying_identity = file_identity(original)

        view = require_owned(app.el("LeftFiles").wrapper_object(), pid)
        view.set_focus()
        area = view.rectangle()
        last_bottom = max(item.rectangle().bottom for item in app.rows())
        blank = (area.left + 40, max(area.top + 100, last_bottom + 30))
        assert area.left < blank[0] < area.right and area.top < blank[1] < area.bottom - 8
        assert h.owner(h.u.GetForegroundWindow()) == pid
        assert h.owner(h.u.WindowFromPoint(wintypes.POINT(*blank))) == pid
        mouse.click(button="right", coords=blank)

        def menu_item():
            roots = [app.win]
            roots += [item for item in h.Desktop(backend="uia").windows(process=pid)
                      if item.handle != app.hwnd]
            matches = {}
            for root in roots:
                for item in root.descendants(control_type="MenuItem"):
                    if (item.window_text() == MENU_LABEL and item.is_visible()
                            and item.element_info.process_id == pid):
                        box = item.rectangle()
                        matches[(box.left, box.top, box.right, box.bottom)] = item
            return next(iter(matches.values())) if len(matches) == 1 else None

        item = h.wait(menu_item, "explicit Undo missing from the current owned folder menu")
        assert require_owned(item, pid).is_enabled()
        item.iface_invoke.Invoke()
        if collision:
            h.wait(lambda: "이름 변경을 되돌리지 않았습니다" in app.el("StatusText").window_text(),
                   "occupied original must refuse Undo")
            assert file_identity(original) == occupying_identity
            assert original.read_bytes() == b"occupied original must stay untouched"
            assert file_identity(target) == identity and target.read_bytes() == payload
        else:
            h.wait(lambda: original.is_file() and not target.exists() and row(original.name),
                   "explicit Undo did not restore original filename and row")
            assert file_identity(original) == identity and original.read_bytes() == payload
        h.wait(lambda: app.el("CreateFolderButton").is_enabled(), "file toolbar remained busy")
    print("B20_EXPLICIT_RENAME_UNDO_" + ("COLLISION" if collision else "IDENTITY") +
          "=PASS", flush=True)


def main():
    exe = app_exe("Release").resolve()
    assert exe.is_file(), exe
    check_variant(exe, "normal")
    h.BASE = ROOT / "logs" / "b20-explicit-rename-undo"
    h.BASE.mkdir(parents=True, exist_ok=True)
    assert not h.BASE.is_symlink()
    with tempfile.TemporaryDirectory(prefix="owned-b20-", dir=h.BASE) as path:
        for collision in (False, True):
            folder = Path(path) / ("collision" if collision else "identity")
            folder.mkdir()
            run_case(exe, folder, collision)


if __name__ == "__main__":
    main()
