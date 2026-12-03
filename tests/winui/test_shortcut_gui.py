"""Focused owned GUI acceptance for non-mutating F5/F6 semantics."""

from pathlib import Path
import ctypes as c
import os
import subprocess
import tempfile
import time
from ctypes import wintypes as W

from pywinauto import Desktop
from pywinauto.keyboard import send_keys

from paths import ROOT, app_exe
from owned_process_dump import capture_owned_dump
from profile_guard import (
    assert_legacy_profile_unchanged,
    snapshot_legacy_profile,
)
from uia_polling import wait_until


CONFIG = os.environ.get("FLY_MIGRATION_CONFIGURATION", "Release")
assert CONFIG in ("Debug", "Release")
EXE = app_exe(CONFIG)
assert EXE.exists(), EXE

REAL_CONF, ORIGINAL_PROFILE = snapshot_legacy_profile()
base = ROOT / "logs" / "shortcut-gui"
base.mkdir(parents=True, exist_ok=True)
owned = Path(tempfile.mkdtemp(prefix="f5-f6-owned-", dir=base))
left = owned / "Left"
right = owned / "Right"
source = left / "F5-새로고침-원본"
secondary = right / "F6-오른쪽-표식"
for folder in (source, secondary):
    folder.mkdir(parents=True, exist_ok=True)
appdata = owned / "appdata"
localdata = owned / "localdata"
temp = owned / "tmp"
for folder in (appdata, localdata, temp):
    folder.mkdir()

u = c.windll.user32
CALL = c.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
u.EnumWindows.argtypes = [CALL, W.LPARAM]
u.GetWindowThreadProcessId.argtypes = [W.HWND, c.POINTER(W.DWORD)]
u.GetForegroundWindow.restype = W.HWND
u.GetWindowTextW.argtypes = [W.HWND, W.LPWSTR, c.c_int]
u.PostMessageW.argtypes = [W.HWND, W.UINT, W.WPARAM, W.LPARAM]


# Both messages are successful Shell refresh completions. A bounded helper
# recovery is not a file operation failure; error/loading notices remain invalid.
F5_SUCCESS_NOTICES = (
    "폴더 변경 알림을 반영했습니다.",
    "일시적인 오류 후 재시도하여 폴더를 불러왔습니다.",
)


def eventually(fn, label, seconds=10):
    scale = 1.5 if os.environ.get("GITHUB_ACTIONS") == "true" else 1.0
    return wait_until(fn, label, seconds=seconds * scale, interval=.13)


def owned_windows(pid):
    found = []

    @CALL
    def cb(hwnd, _):
        process = W.DWORD()
        u.GetWindowThreadProcessId(hwnd, c.byref(process))
        if process.value == pid and u.IsWindowVisible(hwnd):
            buf = c.create_unicode_buffer(700)
            u.GetWindowTextW(hwnd, buf, len(buf))
            found.append((int(hwnd), buf.value))
        return 1

    u.EnumWindows(cb, 0)
    return found


process = None
hwnd = None
try:
    env = {
        **os.environ,
        "APPDATA": str(appdata),
        "LOCALAPPDATA": str(localdata),
        "TEMP": str(temp),
        "TMP": str(temp),
    }
    process = subprocess.Popen(
        [str(EXE), str(left)],
        cwd=EXE.parent,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    def main_window():
        return [(handle, title) for handle, title in owned_windows(process.pid)
                if "flyExplorer" in title]

    eventually(
        lambda: len(main_window()) == 1 or process.poll() is not None,
        "owned flyExplorer window not discovered",
        18,
    )
    assert process.poll() is None, ("owned flyExplorer exited early", process.returncode)
    hwnd = main_window()[0][0]
    win = Desktop(backend="uia").window(handle=hwnd)

    def element(name):
        return win.child_window(auto_id=name)

    def focus():
        # Do not reset child keyboard focus on an already-foreground window.
        # The actual TabItem/ListItem must keep focus for physical key input.
        for _ in range(4):
            foreground = u.GetForegroundWindow()
            owner = W.DWORD()
            if foreground:
                u.GetWindowThreadProcessId(foreground, c.byref(owner))
            if foreground == hwnd and owner.value == process.pid:
                return True
            win.set_focus()
            time.sleep(.12)
        raise AssertionError("refusing physical input to a foreign window")

    def safe_click(target):
        focus()
        target.click_input()

    for key in ("AddressBox", "LeftFiles", "RightFiles", "StatusText"):
        assert element(key).exists(timeout=5), ("missing owned control", key)

    def row(side_id, expected_name):
        return next(
            (
                entry for entry in element(side_id).descendants()
                if entry.element_info.control_type == "ListItem"
                and expected_name in entry.window_text()
            ),
            None,
        )

    def visit(side_id, path, expected_name):
        safe_click(element(side_id))
        address = element("AddressBox")
        address.set_edit_text(str(path))
        focus()
        address.type_keys("{ENTER}", set_foreground=True)
        eventually(
            lambda: str(path).rstrip("\\/").casefold()
            in element("AddressBox").get_value().rstrip("\\/").casefold(),
            "owned pane route did not load: " + side_id,
            18,
        )
        eventually(
            lambda: row(side_id, expected_name) is not None,
            "owned row did not render after explicit route: " + expected_name,
            18,
        )

    # Reassert both owned routes explicitly. AddressBox navigation can replace
    # WinUI list peers, so do not rely on the startup peer or an earlier pane
    # activation when preparing the focused shortcut fixture.
    visit("LeftFiles", left, source.name)
    visit("RightFiles", right, secondary.name)
    visit("LeftFiles", left, source.name)

    # Neither refresh binding may interrupt an uncommitted address draft.
    # Begin from a settled owned folder and observe the actual focused editor.
    focus()
    send_keys("^l")
    address = element("AddressBox")
    eventually(lambda: address.has_keyboard_focus(), "address editor not focused")
    focus()
    send_keys("{ESC}")
    status_before = "주소 입력을 취소했습니다."
    eventually(lambda: element("StatusText").window_text() == status_before,
               "could not establish a distinct settled navigation status")
    focus()
    send_keys("^l")
    eventually(lambda: address.has_keyboard_focus(), "address editor not refocused")
    draft = str(left / "uncommitted-refresh-draft")
    address.set_edit_text(draft)
    eventually(lambda: address.get_value() == draft and address.has_keyboard_focus(),
               "owned address draft not ready")
    assert element("StatusText").window_text() == status_before
    for keys in ("{F5}", "^r"):
        focus()
        send_keys(keys)
        until = time.monotonic() + 1.0
        while time.monotonic() < until:
            assert address.get_value() == draft and address.has_keyboard_focus(), (
                "refresh shortcut interrupted an address draft", keys)
            assert element("StatusText").window_text() == status_before, (
                "refresh shortcut changed navigation status during an address edit", keys)
            time.sleep(.1)
    return_row = row("LeftFiles", source.name)
    assert return_row is not None
    safe_click(return_row)
    return_row.set_focus()
    eventually(
        lambda: element("AddressBox").get_value().rstrip("\\/").casefold()
        == str(left).rstrip("\\/").casefold(),
        "leaving the draft did not restore the committed owned route",
    )
    print("REAL_F5_CTRL_R_PRESERVE_ADDRESS_DRAFT", True, flush=True)

    # F5: return to left, select a real filesystem row and physically press F5.
    left_surface = element("LeftFiles")
    left_item = row("LeftFiles", source.name)
    assert left_item is not None
    safe_click(left_item)
    left_item.select()
    # A click/selection is not proof of keyboard focus after WinUI rebinds.
    # Establish the owned file row as the physical F5 input target.
    left_item = row("LeftFiles", source.name)
    assert left_item is not None
    left_item.set_focus()
    eventually(lambda: left_item.has_keyboard_focus(),
               "owned left file row did not receive keyboard focus", 7)
    focus()
    send_keys("{F5}")

    def owned_f5_refresh_completed():
        # The helper may recover during this owned refresh. Accept only its
        # documented successful completion, never a loading/failure footer,
        # and keep the exact active-pane route and visible fixture check.
        return (
            element("StatusText").window_text() in F5_SUCCESS_NOTICES
            and process.poll() is None
            and "왼쪽" in element("ActivePaneText").window_text()
            and element("AddressBox").get_value().rstrip("\\/").casefold()
                == str(left).rstrip("\\/").casefold()
            and row("LeftFiles", source.name) is not None
            and source.is_dir()
            and not (right / source.name).exists()
        )

    try:
        eventually(
            owned_f5_refresh_completed,
            "plain F5 did not complete active-pane refresh",
            15,
        )
    except AssertionError:
        # Failure-only evidence: classify live, test-owned UI status without
        # exposing filenames, full paths, arbitrary control text or profiles.
        status = element("StatusText").window_text()
        try:
            row_focused = bool(left_item.has_keyboard_focus())
        except Exception:
            row_focused = False
        print("OWNED_F5_COMPLETION_DIAGNOSTIC",
              "REFRESH_NOTICE", "폴더 변경 알림을 반영했습니다." in status,
              "RECOVERED_NOTICE", "재시도하여 폴더를 불러왔습니다." in status,
              "SHELL_FAILURE", "Shell 폴더를 열지 못했습니다." in status,
              "FOLDER_LOADING", "불러오는 중" in status,
              "INVALID_CURRENT", "새로 고칠 수 없습니다." in status,
              "LEFT_PANE_ACTIVE", "왼쪽" in element("ActivePaneText").window_text(),
              "LEFT_ROUTE_OWNED", str(left).casefold() in
                  element("AddressBox").get_value().casefold(),
              "OWNED_ROW_FOCUSED", row_focused,
              "OWNED_WINDOW_FOREGROUND", u.GetForegroundWindow() == hwnd,
              "APP_ALIVE", process.poll() is None,
              flush=True)
        raise
    time.sleep(.5)
    assert source.is_dir()
    assert not (right / source.name).exists(), (
        "plain F5 must not invoke historical cross-pane copy"
    )
    print("REAL_F5_REFRESH_NO_FILE_MUTATION", True, flush=True)

    # F6: split view must traverse between panes without moving the selected item.
    safe_click(element("LeftFiles"))
    focus()
    send_keys("{F6}")
    eventually(
        lambda: str(right).lower() in element("AddressBox").get_value().lower(),
        "plain F6 did not activate the right pane",
        10,
    )
    assert source.is_dir()
    assert not (right / source.name).exists(), (
        "plain F6 must not invoke historical cross-pane move"
    )
    focus()
    send_keys("{F6}")
    eventually(
        lambda: str(left).lower() in element("AddressBox").get_value().lower(),
        "second plain F6 did not return activation to the left pane",
        10,
    )
    print("REAL_F6_DUAL_PANE_FOCUS_NO_FILE_MUTATION", True, flush=True)

    # A selected PaneTab must keep keyboard focus after the model/chrome
    # refresh. Otherwise the next Enter can activate a column sort button.
    def pane_tabs(tabs_id):
        return element(tabs_id).descendants(control_type="TabItem")

    def focused_tab(tabs_id, index):
        items = pane_tabs(tabs_id)
        return (len(items) == 2
                and bool(items[index].element_info.element.CurrentHasKeyboardFocus))

    def selected_and_focused(tabs_id, index):
        items = pane_tabs(tabs_id)
        return (focused_tab(tabs_id, index)
                and bool(items[index].iface_selection_item.CurrentIsSelected))

    for files_id, tabs_id in (("LeftFiles", "LeftTabs"), ("RightFiles", "RightTabs")):
        safe_click(element(files_id))
        safe_click(element("NewTabButton"))
        eventually(lambda: len(pane_tabs(tabs_id)) == 2,
                   "second owned folder tab missing: " + tabs_id)
        safe_click(pane_tabs(tabs_id)[1])
        # The arrow key is meaningful only after the keyboard focus enters
        # the TabView strip; clicking to select is not that precondition.
        pane_tabs(tabs_id)[1].set_focus()
        eventually(lambda: selected_and_focused(tabs_id, 1),
                   "owned second folder tab did not receive keyboard focus: "
                   + tabs_id, 7)
        for keys, index in (("{LEFT}", 0), ("{RIGHT}", 1)):
            focus()
            send_keys(keys, pause=.12)
            # Reject focus loss before Enter can trigger an unrelated sort
            # button. Both arrow navigation and Enter activation must pass.
            try:
                # WinUI TabView arrow keys move focus but do not select.
                # Confirm that Enter will be sent only to the intended tab.
                eventually(lambda: focused_tab(tabs_id, index),
                           "folder-tab arrow navigation lost keyboard focus: "
                           + tabs_id)
                focus()
                send_keys("{ENTER}")
                eventually(lambda: selected_and_focused(tabs_id, index),
                           "folder-tab activation lost keyboard focus: " + tabs_id)
            except AssertionError:
                # Failure-only, bounded UIA diagnostics of our private window.
                # Never print folder labels, file names or arbitrary UI text.
                peers = pane_tabs(tabs_id)
                states = []
                for tab_index, tab in enumerate(peers[:3]):
                    try:
                        states.append((
                            tab_index,
                            bool(tab.iface_selection_item.CurrentIsSelected),
                            bool(tab.element_info.element.CurrentHasKeyboardFocus),
                        ))
                    except Exception:
                        states.append((tab_index, "UIA_UNAVAILABLE"))
                focused = []
                for peer in win.descendants():
                    try:
                        if peer.element_info.element.CurrentHasKeyboardFocus:
                            focused.append((
                                peer.element_info.control_type,
                                peer.element_info.automation_id,
                            ))
                            if len(focused) >= 3:
                                break
                    except Exception:
                        continue
                print("OWNED_PANE_TAB_FOCUS_DIAGNOSTIC",
                      tabs_id, "target_index", index, "tabs", states,
                      "focused_control", focused, flush=True)
                raise
            # Check again after queued Shell publications have had time to run.
            time.sleep(.35)
            assert selected_and_focused(tabs_id, index), tabs_id
        print("REAL_PANE_TAB_KEYBOARD_FOCUS_RETAINED", tabs_id, True, flush=True)

    # Ctrl+L and Ctrl+F focus the existing controls; neither opens a
    # folder, starts a search, mutates selected files or steals foreground.
    focus()
    send_keys("^l")
    eventually(
        lambda: element("AddressBox").has_keyboard_focus(),
        "Ctrl+L did not focus the existing address editor", 7,
    )
    assert source.is_dir() and secondary.is_dir()
    assert not (right / source.name).exists()
    print("REAL_CTRL_L_ADDRESS_FOCUS_NO_FILE_MUTATION", True, flush=True)

    focus()
    send_keys("^f")
    eventually(
        lambda: element("QuickSearchBox").has_keyboard_focus(),
        "Ctrl+F did not focus the existing quick search box", 7,
    )
    assert source.is_dir() and secondary.is_dir()
    assert not (right / source.name).exists()
    print("REAL_CTRL_F_QUICK_SEARCH_FOCUS_NO_FILE_MUTATION", True, flush=True)

    # User changes only a disposable private profile, never system shortcuts.
    safe_click(element("WorkspacePanelButton"))
    address_shortcut = element("AddressShortcutBox")
    search_shortcut = element("SearchShortcutBox")
    eventually(
        lambda: address_shortcut.is_visible() and search_shortcut.is_visible(),
        "bounded shortcut editor not visible", 7,
    )
    address_shortcut.select(1)  # Ctrl+E
    search_shortcut.select(3)   # Ctrl+K
    safe_click(element("ApplyShortcutButton"))
    private = localdata / "flyExplorer" / "ui-preferences-v1.txt"
    eventually(
        lambda: private.is_file() and b"address-shortcut=1" in private.read_bytes()
        and b"search-shortcut=3" in private.read_bytes(),
        "custom focus shortcuts not durably saved", 9,
    )
    focus()
    send_keys("^e")
    eventually(
        lambda: element("AddressBox").has_keyboard_focus(),
        "custom Ctrl+E did not focus address editor", 7,
    )
    focus()
    send_keys("^k")
    eventually(
        lambda: element("QuickSearchBox").has_keyboard_focus(),
        "custom Ctrl+K did not focus quick search", 7,
    )
    print("REAL_CUSTOM_FOCUS_SHORTCUTS_SAVED_APPLIED", True, flush=True)

    # A duplicate binding must fail closed and keep the last saved values.
    address_shortcut.select(4)  # new Ctrl+G
    search_shortcut.select(4)   # duplicate Ctrl+G
    safe_click(element("ApplyShortcutButton"))
    eventually(
        lambda: "서로 다른 Ctrl 단축키" in element("StatusText").window_text(),
        "duplicate Ctrl+G binding did not report a collision", 7,
    )
    assert b"address-shortcut=1" in private.read_bytes()
    assert b"search-shortcut=3" in private.read_bytes()

    # Both newly added choices must persist and dispatch from physical keys.
    search_shortcut.select(5)  # new Ctrl+J
    safe_click(element("ApplyShortcutButton"))
    eventually(
        lambda: private.is_file() and b"address-shortcut=4" in private.read_bytes()
        and b"search-shortcut=5" in private.read_bytes(),
        "extended Ctrl+G / Ctrl+J shortcuts not durably saved", 9,
    )
    focus()
    send_keys("^g")
    eventually(
        lambda: element("AddressBox").has_keyboard_focus(),
        "custom Ctrl+G did not focus address editor", 7,
    )
    focus()
    send_keys("^j")
    eventually(
        lambda: element("QuickSearchBox").has_keyboard_focus(),
        "custom Ctrl+J did not focus quick search", 7,
    )
    assert source.is_dir() and secondary.is_dir()
    assert not (right / source.name).exists()
    print("REAL_EXTENDED_FOCUS_SHORTCUTS_NO_FILE_MUTATION", True, flush=True)

    safe_click(element("ResetShortcutButton"))
    eventually(
        lambda: private.is_file() and b"address-shortcut=0" in private.read_bytes()
        and b"search-shortcut=2" in private.read_bytes(),
        "default focus shortcuts not durably restored", 9,
    )
    focus()
    send_keys("^l")
    eventually(
        lambda: element("AddressBox").has_keyboard_focus(),
        "reset Ctrl+L did not refocus address editor", 7,
    )
    focus()
    send_keys("^f")
    eventually(
        lambda: element("QuickSearchBox").has_keyboard_focus(),
        "reset Ctrl+F did not refocus quick search", 7,
    )
    assert source.is_dir() and secondary.is_dir()
    assert not (right / source.name).exists()
    print("REAL_CUSTOM_FOCUS_SHORTCUTS_RESET", True, flush=True)
finally:
    if process and process.poll() is None:
        if hwnd:
            owner = W.DWORD()
            u.GetWindowThreadProcessId(hwnd, c.byref(owner))
            assert owner.value == process.pid, "refuse WM_CLOSE on foreign window"
            assert u.PostMessageW(hwnd, 0x10, 0, 0), "owned WM_CLOSE failed"
        try:
            process.wait(timeout=14)
        except subprocess.TimeoutExpired:
            evidence = capture_owned_dump(process, EXE, owned / "shutdown-evidence")
            print("OWNED_SHORTCUT_SHUTDOWN_DUMP", evidence, flush=True)
            process.terminate()
            process.wait(timeout=5)
            raise AssertionError("owned shortcut probe did not close normally")
    if process:
        assert process.returncode == 0, process.returncode
    assert_legacy_profile_unchanged(REAL_CONF, ORIGINAL_PROFILE)

print("SHORTCUT_GUI_ACCEPTANCE=PASS", flush=True)
