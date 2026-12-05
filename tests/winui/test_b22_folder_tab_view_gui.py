"""Owned B22 folder-tab view switching and optional isolated relaunch."""
from pathlib import Path


def run(*, win, element, safe_click, eventually, left, owned_pid, restart=None):
    from pywinauto import Desktop
    from pywinauto.uia_defines import NoPatternInterfaceError

    assert Path(left).is_dir()
    assert win.wrapper_object().element_info.process_id == owned_pid
    desktop = Desktop(backend="uia")

    def owned_peer(peer):
        assert peer.element_info.process_id == owned_pid
        return peer

    def owned_element(name):
        return owned_peer(element(name).wrapper_object())

    def invoke(name):
        peer = owned_element(name)
        assert peer.is_visible() and peer.is_enabled(), name
        try:
            peer.iface_invoke.Invoke()
        except NoPatternInterfaceError:
            safe_click(peer)

    def visible(name):
        control = element(name)
        return (control.exists(timeout=.12)
                and owned_peer(control.wrapper_object()).is_visible())

    def tabs():
        strip = owned_element("LeftTabs")
        return [owned_peer(x) for x in strip.descendants(control_type="TabItem")]

    def selected_index():
        selected = [i for i, tab in enumerate(tabs())
                    if tab.iface_selection_item.CurrentIsSelected]
        return selected[0] if len(selected) == 1 else -1

    def select_tab(index):
        item = tabs()[index]
        assert item.is_visible() and item.is_enabled()
        item.iface_selection_item.Select()
        eventually(lambda: selected_index() == index, "B22 folder tab did not activate", 8)

    def menu_item(name):
        local = element(name)
        if local.exists(timeout=.12):
            return owned_peer(local.wrapper_object())
        # A WinUI MenuFlyout can be exposed from a separate popup HWND.
        roots = desktop.windows(process=owned_pid)
        matches = [x for root in roots for x in root.descendants()
                   if x.element_info.automation_id == name and x.is_visible()]
        return owned_peer(matches[0]) if matches else None

    def choose(name, details):
        invoke("ViewButton")
        item = eventually(lambda: menu_item(name), "B22 owned view item missing: " + name, 8)
        assert item.is_visible() and item.is_enabled()
        try:
            item.iface_toggle.Toggle()
        except NoPatternInterfaceError:
            try:
                item.iface_invoke.Invoke()
            except NoPatternInterfaceError:
                safe_click(item)
        check_view(details, "B22 view command did not update the file list")

    def same_owned_folder_rows(side="LeftFiles"):
        files = owned_element(side)
        return any("readme.txt" in owned_peer(row).window_text()
                   for row in files.descendants(control_type="ListItem"))

    def check_view(details, failure):
        eventually(lambda: same_owned_folder_rows()
                   and visible("LeftNameSortButton") == details, failure, 10)

    eventually(lambda: len(tabs()) == 1 and selected_index() == 0,
               "B22 initial left folder tab missing", 10)
    eventually(same_owned_folder_rows, "B22 owned fixture row missing", 12)
    choose("ViewDetailsItem", True)
    address = owned_element("AddressBox").get_value()
    invoke("NewTabButton")
    eventually(lambda: len(tabs()) == 2 and selected_index() == 1,
               "B22 same-pane duplicate folder tab did not open", 10)
    eventually(lambda: owned_element("AddressBox").get_value() == address,
               "B22 new folder tab did not retain the owned folder", 12)
    check_view(True, "B22 new tab did not inherit Details")
    choose("ViewLargeIconsItem", False)

    select_tab(0)
    check_view(True, "B22 tab A lost Details after showing large icons in B")
    select_tab(1)
    check_view(False, "B22 tab B lost large icons after revisiting A")
    print("B22_SAME_PANE_FOLDER_TAB_DISTINCT_VIEW=PASS", flush=True)

    if restart is not None:
        import ctypes
        from ctypes import wintypes
        import subprocess
        import psutil

        process, parent_args, localdata, env, exe = restart
        exe = Path(exe).resolve()
        profile = localdata / "flyExplorer" / "winui-session-v1.bin"
        assert Path(env["LOCALAPPDATA"]).resolve() == localdata.resolve()
        assert Path(left).resolve().parent == localdata.resolve().parent
        assert not profile.exists(), "B22 expected an unused owned session profile"
        eventually(lambda: same_owned_folder_rows("RightFiles"),
                   "B22 right pane has no owned folder to save", 12)
        invoke("WorkspacePanelButton")
        eventually(lambda: visible("SaveSessionButton"),
                   "B22 owned save command not exposed", 8)
        invoke("SaveSessionButton")
        eventually(lambda: profile.is_file() and profile.stat().st_size > 64
                   and "저장했습니다" in owned_element("StatusText").window_text(),
                   "B22 did not save the private session", 15)
        saved = profile.read_bytes()
        assert saved[:12] == b"FXSESS23\x05\x00\x00\x00", "B22 expected schema v5"

        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetWindowThreadProcessId.argtypes = (
            wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
        user32.PostMessageW.argtypes = (
            wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.PostMessageW.restype = wintypes.BOOL

        def exact_process(proc, argv):
            observed = psutil.Process(proc.pid)
            assert Path(observed.exe()).resolve() == exe
            assert observed.cmdline()[1:] == argv[1:]

        def close_owned(proc, argv, hwnd):
            exact_process(proc, argv)
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            assert owner.value == proc.pid, "B22 refuses to close a foreign window"
            assert user32.PostMessageW(hwnd, 0x10, 0, 0)
            assert proc.wait(timeout=15) == 0

        # Exit the old process before reading the saved state in a new one.
        close_owned(process, parent_args, win.wrapper_object().handle)
        assert profile.read_bytes() == saved, "B22 session changed during shutdown"
        child_args = [str(exe), str(left), "--m23-owned-auto-restore"]
        child = subprocess.Popen(
            child_args, cwd=exe.parent,
            env={**env, "FLY_M23_OWNED_SESSION": "YES"},
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        child_hwnd = None
        try:
            def find_child():
                assert child.poll() is None, ("B22 restarted app exited", child.returncode)
                exact_process(child, child_args)
                matches = [w for w in desktop.windows(process=child.pid)
                           if "flyExplorer" in w.window_text()]
                return matches[0] if len(matches) == 1 else None

            candidate = eventually(find_child, "B22 owned restarted app did not open a window", 25)
            child_hwnd = candidate.handle
            win = desktop.window(handle=child_hwnd)
            owned_pid = child.pid
            element = lambda name: win.child_window(auto_id=name)
            assert win.wrapper_object().element_info.process_id == child.pid
            eventually(lambda: len(tabs()) == 2 and selected_index() == 1
                       and owned_element("AddressBox").get_value() == address,
                       "B22 relaunched app did not restore tab B of the same folder", 25)
            check_view(False, "B22 did not restore tab B's icon view")
            select_tab(0)
            check_view(True, "B22 did not restore tab A's Details view")
            select_tab(1)
            check_view(False, "B22 relaunched tab B lost the restored icon view")
            assert profile.read_bytes() == saved, "B22 automatic restore modified the session"
        finally:
            if child.poll() is None:
                try:
                    if child_hwnd is not None:
                        close_owned(child, child_args, child_hwnd)
                finally:
                    if child.poll() is None:
                        # This Popen handle is the exact owned process launched above.
                        child.terminate()
                        child.wait(timeout=8)
        assert child.returncode == 0, ("B22 restarted app did not close normally", child.returncode)
        print("B22_V5_OWNED_RELAUNCH_RESTORES_DISTINCT_TAB_VIEWS=PASS", flush=True)
        return

    invoke("CloseTabButton")
    eventually(lambda: len(tabs()) == 1 and selected_index() == 0,
               "B22 closing B did not return to folder tab A", 8)
    check_view(True, "B22 closing B did not restore A Details")
    assert owned_element("AddressBox").get_value() == address
    print("B22_CLOSE_RESTORES_SURVIVING_FOLDER_TAB_VIEW=PASS", flush=True)
