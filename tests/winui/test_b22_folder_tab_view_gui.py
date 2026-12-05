"""Owned live B22 folder-tab view switch; does not save or restore a session."""
from pathlib import Path


def run(*, win, element, safe_click, eventually, left, owned_pid):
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

    def same_owned_folder_rows():
        files = owned_element("LeftFiles")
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

    invoke("CloseTabButton")
    eventually(lambda: len(tabs()) == 1 and selected_index() == 0,
               "B22 closing B did not return to folder tab A", 8)
    check_view(True, "B22 closing B did not restore A Details")
    assert owned_element("AddressBox").get_value() == address
    print("B22_CLOSE_RESTORES_SURVIVING_FOLDER_TAB_VIEW=PASS", flush=True)
