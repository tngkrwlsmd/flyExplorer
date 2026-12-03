"""R07-23E: actual owned WinUI Rename -> private restore completion.

Requires the explicitly compiled R07 owned-runtime binary. It creates one file
under the process-local TEMP directory, renames it through the real toolbar, and
waits for the product's DispatcherQueue completion trace. No user file,
clipboard, recycle bin, external transfer, or user Undo command is touched.
"""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import psutil
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

from r07_delivery_trace import observed_delivery_boundary
from paths import ROOT, OUT
from profile_guard import (
    assert_legacy_profile_unchanged, snapshot_legacy_profile,
)
from uia_polling import wait_until

sys.path.insert(0, str(ROOT / "tools" / "winui"))
from check_r07_runtime_variant import check_variant


user32 = ctypes.windll.user32
user32.GetWindowThreadProcessId.argtypes = (
    wintypes.HWND, ctypes.POINTER(wintypes.DWORD),
)
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetForegroundWindow.restype = wintypes.HWND
user32.PostMessageW.argtypes = (
    wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
)
user32.PostMessageW.restype = wintypes.BOOL


def owned_foreground(pid: int) -> bool:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    owner = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    return owner.value == pid


def require_owned(control, pid: int):
    if control.element_info.process_id != pid:
        raise AssertionError("Refusing UIA action on a non-test process")
    return control


def open_owned_rename(files, find_source, rename, pid: int) -> None:
    files = require_owned(files, pid)
    rename = require_owned(rename, pid)
    # WinUI can recycle the row while changing the active pane. Resolve from
    # the current tree after setting focus, not from the previous UIA snapshot.
    files.set_focus()

    def owned_source():
        source = find_source()
        return require_owned(source, pid) if source is not None else None

    source = wait_until(owned_source, "owned source row is not available",
                        seconds=18, interval=.2)
    source.iface_selection_item.Select()

    def selected_source():
        current = owned_source()
        return current is not None and current.iface_selection_item.CurrentIsSelected

    # Select() requests the change. A single immediate property read does not
    # establish that the WinUI selection has settled.
    wait_until(selected_source, "test-owned source selection did not settle",
               seconds=6, interval=.15)
    require_owned(rename, pid).iface_invoke.Invoke()


def file_identity(path: Path) -> tuple[int, int]:
    stat = path.stat()
    return stat.st_dev, stat.st_ino


def run(config: str = "Release", *, reject_restore_post: bool = False) -> None:
    assert config == "Release"
    # Never fall back to the normal product executable.
    exe = OUT / "winui-r07-owned" / config / "flyExplorer.exe"
    assert exe.is_file(), f"Owned R07 runtime is not built: {exe}"
    check_variant(exe, "owned")
    original_root, original_settings = snapshot_legacy_profile()
    base = ROOT / "logs" / "r07-owned-restore-runtime"
    base.mkdir(parents=True, exist_ok=True)
    assert not base.is_symlink()
    owned = Path(tempfile.mkdtemp(prefix="r07-runtime-", dir=base)).resolve()
    profile = {}
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP"):
        directory = owned / key.lower()
        directory.mkdir()
        profile[key] = str(directory)
    # GetTempPathW resolves TMP before TEMP. Keep both in the same test-owned
    # directory so the product's fail-closed temporary-path guards are valid.
    profile["TMP"] = profile["TEMP"]
    assert profile["TMP"] == profile["TEMP"]
    fixture = Path(tempfile.mkdtemp(
        prefix="fixture-", dir=profile["TEMP"]
    )).resolve()
    original = fixture / "OwnedBefore.txt"
    target = fixture / "OwnedAfter.txt"
    trace = Path(profile["TEMP"]) / "r07-restore-trace.txt"
    delivery_trace = Path(profile["TEMP"]) / "r07-delivery-trace.txt"
    worker_trace = Path(profile["TEMP"]) / "r07-worker-trace.txt"
    payload = b"r07 owned runtime bytes must survive rename and restore\n"
    original.write_bytes(payload)
    before_identity = file_identity(original)
    env = {
        **os.environ,
        **profile,
        "FLYEXPLORER_R07_OWNED_ORIGINAL": str(original),
        "FLYEXPLORER_R07_OWNED_TARGET": str(target),
        "FLYEXPLORER_R07_OWNED_TRACE": str(trace),
        "FLYEXPLORER_R07_OWNED_DELIVERY_TRACE": str(delivery_trace),
        "FLYEXPLORER_R07_OWNED_WORKER_TRACE": str(worker_trace),
    }
    rejection = Path(profile["TEMP"]) / "r07-rejected-post.txt"
    # Do not inherit a rejection path into the positive case.
    env.pop("FLYEXPLORER_R07_OWNED_REJECT_POST_TRACE", None)
    if reject_restore_post:
        env["FLYEXPLORER_R07_OWNED_REJECT_POST_TRACE"] = str(rejection)
    process = None
    hwnd = None
    passed = False
    try:
        process = subprocess.Popen(
            [str(exe), str(fixture)],
            cwd=exe.parent, env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        def window():
            assert process.poll() is None, (
                "test-owned flyExplorer exited before R07 assertions",
                process.returncode,
            )
            assert Path(psutil.Process(process.pid).exe()).resolve() == exe.resolve()
            candidates = [
                item for item in Desktop(backend="uia").windows(
                    process=process.pid
                )
                if "flyExplorer" in item.window_text()
            ]
            return (Desktop(backend="uia").window(handle=candidates[0].handle)
                    if len(candidates) == 1 else None)

        view = wait_until(
            window, "one test-owned WinUI window missing",
            seconds=22, interval=.25,
        )
        hwnd = view.handle
        address = view.child_window(auto_id="AddressBox")
        wait_until(
            lambda: str(fixture).casefold() in address.get_value().casefold(),
            "test-owned startup folder was not loaded",
            seconds=18, interval=.2,
        )
        files = view.child_window(auto_id="LeftFiles")
        editor = view.child_window(auto_id="FileNameBox")
        rename = view.child_window(auto_id="RenameButton")

        def row(label: str):
            matches = [
                item for item in files.descendants()
                if item.element_info.control_type == "ListItem"
                and label in item.window_text()
                and item.element_info.process_id == process.pid
            ]
            return matches[0] if len(matches) == 1 else None

        open_owned_rename(
            files.wrapper_object(), lambda: row(original.name),
            rename.wrapper_object(), process.pid,
        )
        editor = require_owned(editor.wrapper_object(), process.pid)
        wait_until(
            lambda: editor.get_value() == original.name,
            "RenameButton did not open the exact owned source",
            seconds=9, interval=.15,
        )
        editor.iface_value.SetValue(target.name)
        # Enter is a real product key binding. Never send it to another
        # process or even another control in the correct window.
        view.set_focus()
        editor.set_focus()

        def owned_editor_focused():
            return (owned_foreground(process.pid)
                    and editor.element_info.element.CurrentHasKeyboardFocus
                    and editor.get_value() == target.name)

        wait_until(owned_editor_focused, "test-owned name editor not focused",
                   seconds=6, interval=.15)
        if not owned_editor_focused():
            raise AssertionError("Refusing Enter outside the test-owned name editor")
        send_keys("{ENTER}")

        if reject_restore_post:
            wait_until(
                lambda: rejection.is_file()
                and rejection.read_text(encoding="ascii") == "RESTORE_POST_REJECTED\n"
                and trace.is_file()
                and trace.read_text(encoding="ascii").splitlines()[-1:] == ["STARTED"],
                "test-owned restore did not reach forced queue rejection",
                seconds=24, interval=.2,
            )
            lines = trace.read_text(encoding="ascii").splitlines()
            assert lines in (["BEGIN", "STARTED"],
                             ["BEGIN", "WAIT_NAV_REFRESH", "STARTED"]), lines
            assert original.is_file() and not target.exists()
            assert original.read_bytes() == payload
            assert file_identity(original) == before_identity
            assert process.poll() is None, "owned app exited during rejected Post"
            print("R07_OWNED_RESTORE_POST_REJECTED_FILE_PRESERVED=PASS", flush=True)
            return

        try:
            wait_until(
                lambda: trace.is_file()
                and trace.read_text(encoding="ascii", errors="strict").endswith(
                    "COMPLETE_VERIFIED\n"
                ),
                "owned restore did not reach verified DispatcherQueue completion",
                seconds=24, interval=.2,
            )
        except AssertionError as error:
            trace_text = (
                trace.read_text(encoding="ascii", errors="replace")
                if trace.is_file() else "<missing>"
            )
            delivery_text = (
                delivery_trace.read_text(encoding="ascii", errors="replace")
                if delivery_trace.is_file() else "<missing>"
            )
            worker_text = (
                worker_trace.read_text(encoding="ascii", errors="replace")
                if worker_trace.is_file() else "<missing>"
            )
            boundary = observed_delivery_boundary(
                delivery_text.splitlines() if delivery_trace.is_file() else None
            )
            print(
                "R07_OWNED_RUNTIME_DIAGNOSTIC="
                f"boundary={boundary};trace={trace_text!r};"
                f"delivery={delivery_text!r};worker={worker_text!r};"
                f"original={original.exists()};target={target.exists()};"
                f"editor={editor.get_value()!r}",
                flush=True,
            )
            raise AssertionError(
                "owned restore did not reach verified DispatcherQueue "
                f"completion; boundary={boundary};trace={trace_text!r};"
                f"delivery={delivery_text!r};worker={worker_text!r};"
                f"original={original.exists()};target={target.exists()}"
            ) from error
        lines = trace.read_text(encoding="ascii", errors="strict").splitlines()
        assert lines in (
            ["BEGIN", "STARTED", "COMPLETE_VERIFIED"],
            ["BEGIN", "WAIT_NAV_REFRESH", "STARTED", "COMPLETE_VERIFIED"],
            ["BEGIN", "STARTED", "WAIT_COMPLETION_REFRESH", "COMPLETE_VERIFIED"],
            ["BEGIN", "WAIT_NAV_REFRESH", "STARTED",
             "WAIT_COMPLETION_REFRESH", "COMPLETE_VERIFIED"],
        ), lines
        worker_lines = worker_trace.read_text(
            encoding="ascii", errors="strict"
        ).splitlines()
        assert worker_lines == ["WORKER_POST_PENDING", "WORKER_POST_TRUE"], worker_lines
        delivery_lines = delivery_trace.read_text(
            encoding="ascii", errors="strict"
        ).splitlines()
        assert delivery_lines.count("POST_CALLED") == 1, delivery_lines
        assert delivery_lines.count("POST_ACCEPTED") == 1, delivery_lines
        assert delivery_lines.count("UI_TASK_ENTERED") == 1, delivery_lines
        assert delivery_lines.count("UI_TASK_DISPATCH") == 1, delivery_lines
        assert delivery_lines.count("ON_FILE_COMPLETION") == 1, delivery_lines
        assert len(delivery_lines) == 5, delivery_lines
        assert delivery_lines[0] == "POST_CALLED", delivery_lines
        assert delivery_lines.index("UI_TASK_ENTERED") < delivery_lines.index(
            "UI_TASK_DISPATCH"
        ), delivery_lines
        assert delivery_lines.index("UI_TASK_DISPATCH") < delivery_lines.index(
            "ON_FILE_COMPLETION"
        ), delivery_lines
        wait_until(
            lambda: original.is_file() and not target.exists(),
            "owned file was not restored to the original name",
            seconds=8, interval=.2,
        )
        assert original.read_bytes() == payload
        assert file_identity(original) == before_identity
        assert not target.exists()
        print("R07_OWNED_RUNTIME_RENAME_RESTORE_VERIFIED=PASS", flush=True)
        print("R07_OWNED_RUNTIME_TRACE_EXACTLY_ONCE=PASS", flush=True)
        print("R07_OWNED_RUNTIME_DELIVERY_TRACE=PASS", flush=True)
        print("R07_OWNED_RUNTIME_WORKER_POST_TRUE=PASS", flush=True)
        print("R07_OWNED_RUNTIME_FILE_ID_AND_BYTES_PRESERVED=PASS", flush=True)
        passed = True
    finally:
        if process is not None and process.poll() is None:
            try:
                assert Path(psutil.Process(process.pid).exe()).resolve() == exe.resolve()
                if hwnd:
                    user32.PostMessageW(hwnd, 0x0010, 0, 0)
                    try:
                        process.wait(timeout=7)
                    except subprocess.TimeoutExpired:
                        pass
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
            finally:
                assert process.poll() is not None, "owned process remained active"
        assert_legacy_profile_unchanged(original_root, original_settings)
        assert owned.parent == base and owned.name.startswith("r07-runtime-")
        assert not owned.is_symlink() and not base.is_symlink()
        shutil.rmtree(owned)
        print("R07_OWNED_RUNTIME_FIXTURE_CLEANED=YES", flush=True)
        print("R07_LEGACY_PROFILE_UNCHANGED=YES", flush=True)
    assert passed
    print("R07_OWNED_RUNTIME_FOCUSED_GUI_PASS=True", flush=True)


if __name__ == "__main__":
    config = sys.argv[1] if len(sys.argv) > 1 else "Release"
    run(config)
    run(config, reject_restore_post=True)
