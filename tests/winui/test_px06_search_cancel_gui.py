"""PX06 exact-source owned Windows GUI: cancel a busy search and reject late rows.

All filesystem I/O stays under a uniquely-created owned test folder. It never
touches an existing Explorer window, machine settings, or a user search history.
"""
import ctypes as c
from ctypes import wintypes as w
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from pywinauto import Desktop
from pywinauto.keyboard import send_keys
from paths import ROOT, app_exe
from uia_polling import wait_until

LEGACY = ("fxfile.conf", "fxfile-main.conf", "fxfile-toolbar.dat",
          "fxfile-coolbar.dat", "fxfile-dlg_state.conf", "fxfile-folder_layout.conf")
user = c.windll.user32
user.GetWindowThreadProcessId.argtypes = (w.HWND, c.POINTER(w.DWORD))
user.GetWindowThreadProcessId.restype = w.DWORD
user.PostMessageW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM)
user.PostMessageW.restype = w.BOOL
user.GetForegroundWindow.restype = w.HWND


def eventually(predicate, label, seconds=15):
    return wait_until(predicate, label, seconds=seconds, interval=.15)


def owner_pid(hwnd):
    pid = w.DWORD()
    user.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    return pid.value


def owned_control(control, expected_pid):
    if expected_pid <= 0 or control.element_info.process_id != expected_pid:
        raise AssertionError("Refusing UIA action outside the owned process")
    return control


def invoke(control, expected_pid):
    owned_control(control, expected_pid).iface_invoke.Invoke()


def visible_search_control(element, name, expected_pid, *, required=True):
    def visible():
        candidate = element(name)
        if candidate.exists(timeout=.2) and candidate.is_visible():
            return owned_control(candidate.wrapper_object(), expected_pid)
        return None

    found = visible()
    if found is not None:
        return found
    # SearchCountText/results can be virtualized outside the ScrollViewer.
    # Only scroll the panel owned by this process; never use global input.
    panel = owned_control(element("SearchPanel").wrapper_object(), expected_pid)
    scroll = panel.iface_scroll
    if scroll.CurrentVerticallyScrollable:
        for percent in (100, 80, 60, 40, 20, 0):
            scroll.SetScrollPercent(-1, percent)
            found = visible()
            if found is not None:
                return found
    if required:
        raise AssertionError("Owned search control is not visible after scrolling: " + name)
    return None


def main(config="Release"):
    exe = app_exe(config)
    assert exe.is_file()
    owned_root = ROOT / "logs" / "px06-owned-search-cancel"
    owned_root.mkdir(parents=True, exist_ok=True)
    owned = Path(tempfile.mkdtemp(prefix="px06-cancel-", dir=owned_root))
    slow = owned / "검색-취소-전용"
    quick = owned / "검색-재실행-전용"
    slow.mkdir()
    quick.mkdir()
    # 18k owned 1 KiB files force repeated bounded Win32 file reads while
    # remaining under the product's 20k-walk and 16 MiB content budgets.
    # No sleeps or hooks are added to product code.
    payload = b"owned-px06-content-never-matches-" + b"a" * 992
    for index in range(18000):
        (slow / f"px06-cancel-{index:05d}.txt").write_bytes(payload)
    survivor = slow / "px06-cancel-00000.txt"
    sample = quick / "px06-accepted-one.txt"
    sample_bytes = b"px06-test-owned-accepted"
    sample.write_bytes(sample_bytes)
    before_survivor = hashlib.sha256(survivor.read_bytes()).hexdigest()
    mfc = Path(os.environ["APPDATA"]) / "fxfile" / "conf"
    legacy = {name: hashlib.sha256((mfc / name).read_bytes()).digest()
              for name in LEGACY if (mfc / name).is_file()}
    env = os.environ.copy()
    for key in ("APPDATA", "LOCALAPPDATA", "TEMP", "TMP"):
        sub = owned / key.lower()
        sub.mkdir()
        env[key] = str(sub)
    for key in ("FLY_M23_OWNED_SESSION", "FLY_M23_OWNED_DRAG_TEST"):
        env.pop(key, None)
    app = subprocess.Popen([str(exe), str(quick)], cwd=exe.parent, env=env,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
    hwnd = None
    completed = False
    try:
        def view():
            nonlocal hwnd
            assert app.poll() is None, "PX06 owned app exited before search GUI"
            windows = [x for x in Desktop(backend="uia").windows(process=app.pid)
                       if "flyExplorer" in x.window_text()]
            if len(windows) != 1:
                return None
            hwnd = windows[0].handle
            assert owner_pid(hwnd) == app.pid
            return Desktop(backend="uia").window(handle=hwnd)

        win = eventually(view, "PX06 owned WinUI window not found", 25)
        element = lambda name: win.child_window(auto_id=name)
        search = lambda name: visible_search_control(element, name, app.pid)

        def set_search_text(name, value):
            search(name).iface_value.SetValue(value)
        eventually(lambda: str(quick).casefold() in
                   element("AddressBox").get_value().casefold(),
                   "Owned initial PX06 search folder not active", 22)
        invoke(element("SearchPanelButton").wrapper_object(), app.pid)
        eventually(lambda: element("SearchCancelButton").exists() and
                   element("SearchRunButton").is_enabled(),
                   "PX06 search controls not visible")
        assert not search("SearchCancelButton").is_enabled()
        assert not search("SearchRememberBox").get_toggle_state()
        set_search_text("SearchScopeBox", str(slow))
        set_search_text("SearchTermBox", "px06-cancel-")
        set_search_text("SearchContentBox", "an-owned-needle-not-present-in-any-file")
        invoke(search("SearchRunButton"), app.pid)
        # Click before the bounded 18k-file content pass is complete.
        eventually(lambda: element("SearchCancelButton").is_enabled(),
                   "Search finished before an actual in-flight cancel", 4)
        assert not element("SearchRunButton").is_enabled()
        assert "직접 탐색" in search("SearchActiveScopeText").window_text()
        assert str(slow).casefold() in (
            search("SearchActiveScopeText").window_text().casefold())
        print("PX06_CANCEL_ACTUALLY_IN_FLIGHT=PASS", flush=True)
        invoke(search("SearchCancelButton"), app.pid)
        eventually(lambda: "검색을 취소했습니다" in
                   search("SearchCountText").window_text(),
                   "Cancel did not surface canceled state", 5)
        assert not search("SearchCancelButton").is_enabled()
        assert search("SearchRunButton").is_enabled()
        assert not search("SearchLocateButton").is_enabled()
        assert not search("SearchMatches").descendants(control_type="ListItem")
        print("PX06_CANCEL_CLEAR_VISIBLE_RESULTS=PASS", flush=True)

        # Immediately issue an unrelated, tiny scope. The old ticket must
        # never repopulate its stale results or replace this accepted result.
        set_search_text("SearchContentBox", "")
        set_search_text("SearchTermBox", "px06-accepted-one")
        set_search_text("SearchScopeBox", str(quick))
        invoke(search("SearchRunButton"), app.pid)
        eventually(lambda: "검색 결과 1개" in
                   search("SearchCountText").window_text(),
                   "New search did not complete after canceled worker", 20)
        assert str(quick).casefold() in (
            search("SearchActiveScopeText").window_text().casefold())
        assert not search("SearchCancelButton").is_enabled()
        assert search("SearchLocateButton").is_enabled() is False
        # Wait beyond the owned scan's ordinary completion opportunity.
        # A late callback must not change the accepted new-scope summary.
        time.sleep(3)
        assert "검색 결과 1개" in search("SearchCountText").window_text()
        assert str(quick).casefold() in (
            search("SearchActiveScopeText").window_text().casefold())
        assert "px06-accepted-one" in " ".join(
            x.window_text() for x in search("SearchMatches").descendants())
        print("PX06_CANCEL_LATE_RESULT_DID_NOT_REPLACE_NEW_SEARCH=PASS",
              flush=True)
        # Start another real in-flight search, but dismiss it using a
        # sibling panel rather than Cancel. Reopening must be fresh.
        set_search_text("SearchScopeBox", str(slow))
        set_search_text("SearchTermBox", "px06-cancel-")
        set_search_text("SearchContentBox", "an-owned-needle-not-present-in-any-file")
        invoke(search("SearchRunButton"), app.pid)
        eventually(lambda: element("SearchCancelButton").is_enabled(),
                   "Search finished before sibling panel dismissal", 4)
        invoke(element("BookmarkManagerButton").wrapper_object(), app.pid)
        eventually(lambda: not element("SearchRunButton").exists(timeout=.2)
                   or not element("SearchRunButton").is_visible(),
                   "Search did not close when opening bookmarks")
        invoke(element("SearchPanelButton").wrapper_object(), app.pid)
        eventually(lambda: search("SearchRunButton").is_enabled(),
                   "Dismissed search reopened with stale run state")
        assert not search("SearchCancelButton").is_enabled()
        # Required: no stale result rows, a fresh empty summary, and a Run
        # control that can start a new query. A disabled Locate button may
        # be absent from the accessibility tree after the panel reopens.
        eventually(lambda: search("SearchCountText").window_text() == "검색 결과 없음"
                   and not search("SearchMatches").descendants(control_type="ListItem"),
                   "Dismissed search reopened with stale results")
        locate = visible_search_control(
            element, "SearchLocateButton", app.pid, required=False)
        if locate is not None:
            assert not locate.is_enabled()
        # A second accepted query proves the reopened panel remains usable.
        set_search_text("SearchContentBox", "")
        set_search_text("SearchTermBox", "px06-accepted-one")
        set_search_text("SearchScopeBox", str(quick))
        invoke(search("SearchRunButton"), app.pid)
        eventually(lambda: "검색 결과 1개" in search("SearchCountText").window_text(),
                   "New search after panel dismissal did not complete", 20)
        assert "px06-accepted-one" in " ".join(
            x.window_text() for x in search("SearchMatches").descendants())
        print("PX06_DISMISS_SEARCH_REOPEN_CLEAN=PASS", flush=True)

        def panel_visible(name):
            target = element(name)
            return target.exists(timeout=.2) and target.is_visible()

        # Toolbar Enter must replace Home just like the full Search button.
        # The PID-scoped editor receives one deliberate physical key.
        invoke(element("HomeButton").wrapper_object(), app.pid)
        eventually(lambda: panel_visible("HomeOverviewPanel")
                   and not panel_visible("SearchPanel"),
                   "Owned Home was not the only visible panel before quick search")
        editor = owned_control(element("QuickSearchBox").wrapper_object(), app.pid)
        editor.iface_value.SetValue("px06-accepted-one")
        win.set_focus()
        editor.set_focus()
        eventually(lambda: user.GetForegroundWindow() == hwnd
                   and owner_pid(hwnd) == app.pid and editor.has_keyboard_focus(),
                   "Refusing quick-search Enter without owned editor focus", 5)
        assert user.GetForegroundWindow() == hwnd and owner_pid(hwnd) == app.pid
        send_keys("{ENTER}")
        eventually(lambda: panel_visible("SearchPanel")
                   and not panel_visible("HomeOverviewPanel"),
                   "Quick search did not replace the owned Home overview")
        eventually(lambda: "검색 결과 1개" in search("SearchCountText").window_text(),
                   "Quick search did not return the one owned file")
        assert str(quick).casefold() in search("SearchActiveScopeText").window_text().casefold()
        assert "px06-accepted-one" in " ".join(
            x.window_text() for x in search("SearchMatches").descendants())
        print("PX06_QUICK_SEARCH_REPLACES_HOME=PASS", flush=True)

        # An invalid toolbar replacement must cancel the in-flight query,
        # not leave its busy summary or allow a late stale-context notice.
        set_search_text("SearchScopeBox", str(slow))
        set_search_text("SearchTermBox", "px06-cancel-")
        set_search_text("SearchContentBox", "an-owned-needle-not-present-in-any-file")
        regex = search("SearchRegexBox")
        assert not regex.get_toggle_state()
        regex.iface_toggle.Toggle()
        editor.iface_value.SetValue("[")
        win.set_focus()
        editor.set_focus()
        eventually(lambda: user.GetForegroundWindow() == hwnd
                   and owner_pid(hwnd) == app.pid and editor.has_keyboard_focus(),
                   "Refusing invalid test input without owned editor focus", 5)
        invoke(search("SearchRunButton"), app.pid)
        # WinUI moves focus to the invoked Run button even when the
        # toolbar held focus before starting. Reacquire the actual editor.
        editor = owned_control(element("QuickSearchBox").wrapper_object(), app.pid)
        editor.set_focus()
        eventually(lambda: editor.has_keyboard_focus() and
                   user.GetForegroundWindow() == hwnd and owner_pid(hwnd) == app.pid,
                   "Owned toolbar did not regain focus after Run", 4)
        assert element("SearchCancelButton").is_enabled(), (
            "Prior search finished before the invalid replacement")
        assert editor.has_keyboard_focus()
        assert user.GetForegroundWindow() == hwnd and owner_pid(hwnd) == app.pid
        send_keys("{ENTER}")
        print("PX06_INVALID_REPLACEMENT_SENT_FROM_OWNED_FOCUS=PASS", flush=True)
        eventually(lambda: "정규식 문법을 확인하세요." in
                   element("StatusText").window_text(),
                   "Malformed replacement did not report its own validation error")
        assert search("SearchCountText").window_text() == "정규식이 올바르지 않습니다."
        assert not search("SearchCancelButton").is_enabled()
        time.sleep(3)
        assert "정규식 문법을 확인하세요." in element("StatusText").window_text()
        assert search("SearchCountText").window_text() == "정규식이 올바르지 않습니다."
        assert not search("SearchMatches").descendants(control_type="ListItem")
        print("PX06_INVALID_REPLACEMENT_CANCELS_OLD_SEARCH=PASS", flush=True)
        search("SearchRegexBox").iface_toggle.Toggle()
        set_search_text("SearchContentBox", "")
        set_search_text("SearchTermBox", "px06-accepted-one")

        # Move to an actual virtual location after the local scope is set.
        # Reopening Search must not silently reuse the prior owned path.
        invoke(element("SearchPanelButton").wrapper_object(), app.pid)
        eventually(lambda: not panel_visible("SearchPanel"),
                   "Search did not close before the virtual folder test")
        invoke(element("ThisPCButton").wrapper_object(), app.pid)
        eventually(lambda: element("AddressBox").get_value() == "내 PC",
                   "This PC did not become the committed virtual folder")
        invoke(element("SearchPanelButton").wrapper_object(), app.pid)
        eventually(lambda: panel_visible("SearchPanel")
                   and search("SearchScopeBox").iface_value.CurrentValue == ""
                   and "검색할 폴더를 직접 지정하세요." in
                   search("SearchActiveScopeText").window_text(),
                   "Virtual folder reused a previous filesystem search scope")
        invoke(search("SearchRunButton"), app.pid)
        eventually(lambda: "검색 폴더와 하나 이상의" in
                   element("StatusText").window_text(),
                   "An empty virtual scope started an unintended search")
        assert not search("SearchCancelButton").is_enabled()
        assert not search("SearchMatches").descendants(control_type="ListItem")
        set_search_text("SearchScopeBox", str(quick))
        invoke(search("SearchRunButton"), app.pid)
        eventually(lambda: "검색 결과 1개" in search("SearchCountText").window_text(),
                   "Explicit owned folder could not be searched from This PC")
        assert "px06-accepted-one" in " ".join(
            x.window_text() for x in search("SearchMatches").descendants())
        print("PX06_VIRTUAL_SCOPE_REQUIRES_EXPLICIT_FOLDER=PASS", flush=True)
        assert survivor.is_file()
        assert hashlib.sha256(survivor.read_bytes()).hexdigest() == before_survivor
        assert sample.read_bytes() == sample_bytes
        completed = True
    finally:
        if app.poll() is None:
            if hwnd and owner_pid(hwnd) == app.pid:
                user.PostMessageW(hwnd, 0x10, 0, 0)
                try:
                    app.wait(timeout=14)
                except subprocess.TimeoutExpired:
                    app.terminate()
                    app.wait(timeout=6)
            else:
                app.terminate()
                app.wait(timeout=6)
        exited = app.poll() == 0
        unchanged = all((mfc / name).is_file() and
                        hashlib.sha256((mfc / name).read_bytes()).digest()
                        == digest for name, digest in legacy.items())
        files_ok = (survivor.is_file() and
                    hashlib.sha256(survivor.read_bytes()).hexdigest()
                    == before_survivor and sample.read_bytes() == sample_bytes)
        print("PX06_CANCEL_APP_NORMAL_EXIT", exited, flush=True)
        print("PX06_CANCEL_LEGACY_PROFILE_UNCHANGED", unchanged, flush=True)
        print("PX06_CANCEL_OWNED_FILES_PRESERVED", files_ok, flush=True)
        if completed and exited and unchanged and files_ok:
            shutil.rmtree(owned)
            print("PX06_CANCEL_OWNED_WORKSPACE_REMOVED=True", flush=True)
        else:
            print("PX06_CANCEL_OWNED_TEST_RETAINED_FOR_DIAGNOSTIC=True",
                  flush=True)
    return 0 if completed and exited and unchanged and files_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "Release"))
