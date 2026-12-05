"""Exercise a folder tab moving between two real HWNDs of one owned process."""
from pathlib import Path


def run(*, win, parent_hwnd, owned_pid, ownedwindows, eventually, owned, left,
        inner, session_file):
    import ctypes
    from ctypes import wintypes

    from pywinauto import Desktop
    from pywinauto.keyboard import send_keys

    owned = Path(owned).resolve()
    left = Path(left).resolve()
    inner = Path(inner).resolve()
    assert left.parent == owned and inner.parent == left
    assert Path(session_file).resolve().is_relative_to(owned)
    root_name, child_name = "readme.txt", "B23-Owned-Detached.txt"
    originals = {path: path.read_bytes()
                 for path in (left / root_name, inner / child_name)}
    original_paths = set(left.rglob("*"))
    assert not session_file.exists(), "B23 harness requires a fresh owned profile"

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = (
        wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.IsWindow.argtypes = (wintypes.HWND,)
    user32.IsWindow.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = (
        wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.PostMessageW.restype = wintypes.BOOL
    desktop = Desktop(backend="uia")

    def hwnd_owner(hwnd):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        return owner.value

    assert win.wrapper_object().handle == parent_hwnd
    assert hwnd_owner(parent_hwnd) == owned_pid

    def owned_element(window, name):
        peer = window.child_window(auto_id=name).wrapper_object()
        assert peer.element_info.process_id == owned_pid
        return peer

    def invoke(window, name):
        item = owned_element(window, name)
        assert item.is_visible() and item.is_enabled(), name
        item.iface_invoke.Invoke()

    def tabs(window):
        peers = owned_element(window, "LeftTabs").descendants(control_type="TabItem")
        assert all(peer.element_info.process_id == owned_pid for peer in peers)
        return peers

    def selected_tab(window, count, index):
        peers = tabs(window)
        return len(peers) == count and peers[index].iface_selection_item.CurrentIsSelected

    def named_row(window, name):
        peers = owned_element(window, "LeftFiles").descendants(control_type="ListItem")
        assert all(peer.element_info.process_id == owned_pid for peer in peers)
        return next((r for r in peers if name in r.window_text()), None)

    def at(window, folder):
        return owned_element(window, "AddressBox").get_value().casefold() == (
            str(folder).casefold())

    def status(window):
        return owned_element(window, "StatusText").window_text()

    def app_hwnds():
        return {h for h, title in ownedwindows(owned_pid) if "flyExplorer" in title}

    eventually(lambda: selected_tab(win, 1, 0) and at(win, left)
               and named_row(win, root_name),
               "B23 source did not start with its owned folder and one tab", 12)
    assert app_hwnds() == {parent_hwnd}
    invoke(win, "DetachFolderTabButton")
    eventually(lambda: "원본 패널에 탭 한 개를 남기고" in status(win),
               "B23 did not refuse detaching the sole tab", 8)
    assert app_hwnds() == {parent_hwnd} and selected_tab(win, 1, 0)
    assert at(win, left) and named_row(win, root_name)
    print("B23_MINIMUM_ONE_FOLDER_TAB_REFUSAL=PASS", flush=True)

    invoke(win, "NewTabButton")
    eventually(lambda: selected_tab(win, 2, 1) and at(win, left)
               and named_row(win, root_name) and named_row(win, "Nested"),
               "B23 second source tab did not load the owned folder", 12)
    # The XAML row handles Enter rather than exposing a folder Invoke. Scope
    # the only physical input to the EXACT owned foreground parent, not any
    # HWND of the same process, before detachment creates the sibling window.
    def focus_owned_parent():
        win.set_focus()
        return user32.GetForegroundWindow() == parent_hwnd and hwnd_owner(parent_hwnd) == owned_pid
    eventually(focus_owned_parent, "B23 could not focus the exact owned parent", 8)
    nested = named_row(win, "Nested")
    assert nested is not None
    nested.iface_selection_item.Select()
    owned_element(win, "LeftFiles").set_focus()
    assert user32.GetForegroundWindow() == parent_hwnd and hwnd_owner(parent_hwnd) == owned_pid
    assert named_row(win, "Nested").iface_selection_item.CurrentIsSelected
    send_keys("{ENTER}")
    eventually(lambda: at(win, inner) and named_row(win, child_name)
               and selected_tab(win, 2, 1),
               "B23 second tab did not open the known nested folder", 12)

    child_hwnd = None
    try:
        invoke(win, "DetachFolderTabButton")

        def find_child():
            windows = app_hwnds()
            if len(windows) == 2 and parent_hwnd in windows:
                return (windows - {parent_hwnd}).pop()
            return None

        child_hwnd = eventually(find_child, "B23 did not create a second app HWND", 15)
        assert child_hwnd != parent_hwnd and hwnd_owner(child_hwnd) == owned_pid
        child = desktop.window(handle=child_hwnd)
        assert child.wrapper_object().element_info.process_id == owned_pid
        eventually(lambda: selected_tab(child, 1, 0) and at(child, inner)
                   and named_row(child, child_name)
                   and "새 창에 폴더 탭을 열었습니다." in status(child),
                   "B23 child window did not acknowledge the expected owned path", 15)
        eventually(lambda: selected_tab(win, 1, 0) and at(win, left)
                   and named_row(win, root_name)
                   and "폴더 탭을 새 창으로 옮겼습니다." in status(win),
                   "B23 source did not retain only the original folder tab", 12)
        assert app_hwnds() == {parent_hwnd, child_hwnd}
        print("B23_SAME_PROCESS_TWO_HWND_MOVE_AND_SOURCE_SURVIVES=PASS", flush=True)
    finally:
        if child_hwnd is None:
            # Recover only a unique newly visible HWND of our exact process
            # if the test failed immediately after creating the child.
            candidates = app_hwnds() - {parent_hwnd}
            if len(candidates) == 1:
                child_hwnd = candidates.pop()
        if child_hwnd is not None and user32.IsWindow(child_hwnd):
            assert child_hwnd != parent_hwnd and hwnd_owner(child_hwnd) == owned_pid
            assert user32.PostMessageW(child_hwnd, 0x10, 0, 0)
            eventually(lambda: not user32.IsWindow(child_hwnd),
                       "B23 detached HWND did not close", 12)

    assert user32.IsWindow(parent_hwnd) and hwnd_owner(parent_hwnd) == owned_pid
    assert app_hwnds() == {parent_hwnd}
    assert at(win, left) and selected_tab(win, 1, 0) and named_row(win, root_name)
    assert set(left.rglob("*")) == original_paths
    assert all(path.read_bytes() == data for path, data in originals.items())
    assert not session_file.exists(), "B23 detach must not write a private session implicitly"
    # The harness then closes the exact parent process and verifies the
    # legacy user-profile snapshot and owned fixture cleanup.
    print("B23_CHILD_CLOSE_PRESERVES_PARENT_AND_OWNED_DATA=PASS", flush=True)
