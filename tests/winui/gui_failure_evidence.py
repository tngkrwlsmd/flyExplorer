"""Bounded, test-owned evidence captured before a failed WinUI test closes its app.

Never enumerate a desktop, unrelated process, user profile, environment or
arbitrary filesystem path. Only the launched app HWND and synthetic GUI fixture
are eligible. Collection errors must never hide the original GUI failure.
"""
from __future__ import annotations

import json
import os
import re
from itertools import islice
from pathlib import Path
import traceback
from uuid import uuid4

MAX_ENTRIES = 70
MAX_UIA_NODES = 90
MAX_TEXT = 160


def _short(value):
    return str(value).replace("\r", " ").replace("\n", " ")[:MAX_TEXT]


def _inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except (ValueError, OSError):
        return False


def _safe_address(value, owned: Path):
    value = str(value)
    if not value:
        return ""
    if _inside(Path(value), owned):
        return _short(value)
    return "[outside test-owned scope]"


def _bounded_entries(directory: Path):
    """Read at most 71 direct test-owned entries, never the entire directory."""
    with os.scandir(directory) as scan:
        return list(islice(scan, MAX_ENTRIES + 1))


def _disk_rows(directory: Path, owned: Path):
    if not _inside(directory, owned) or not directory.is_dir():
        return {"error": "not a test-owned directory"}
    items = []
    try:
        candidates = _bounded_entries(directory)
        # Sort only the bounded sample, not the potentially huge folder.
        for child in sorted(candidates[:MAX_ENTRIES], key=lambda p: p.name.casefold()):
            if child.is_symlink():
                items.append({"name": _short(child.name), "kind": "symlink-skipped"})
                continue
            st = child.stat(follow_symlinks=False)
            items.append({"name": _short(child.name),
                          "kind": "directory" if child.is_dir(follow_symlinks=False) else "file",
                          "bytes": st.st_size if child.is_file(follow_symlinks=False) else None})
        return {"items": items, "truncated": len(candidates) > MAX_ENTRIES}
    except (OSError, PermissionError) as exc:
        return {"error_type": type(exc).__name__}


def _owned_labels(left: Path, right: Path):
    known = {"", "Left", "Right", "Nested", "Secondary"}
    for folder in (left, right):
        try:
            # Labels are only a redaction allowlist; unseen names stay redacted.
            # Do not enumerate every entry merely to whitelist UIA text.
            for child in _bounded_entries(folder)[:MAX_ENTRIES]:
                if not child.is_symlink():
                    known.add(child.name)
        except OSError:
            pass
    return known


def _uia_pane(win, control_id: str, allowed_names: set[str], *, probe_fixture=None):
    """Read only descendants of a known pane in the launched app."""
    try:
        spec = win.child_window(auto_id=control_id)
        if not spec.exists(timeout=0.25):
            return {"present": False, "nodes": []}
        nodes = []
        probe_names = []
        for node in spec.descendants():
            if len(nodes) >= MAX_UIA_NODES:
                break
            info = node.element_info
            label = _short(node.window_text())
            observed = probe_fixture is not None and (
                label == probe_fixture or label.startswith(probe_fixture + " "))
            # A WinUI ListItem may include metadata alongside its filename.
            # Preserve only the longest known fixture name, not an untrusted
            # suffix that happens to start with an allowlisted name.
            if label:
                label = max(
                    (name for name in allowed_names
                     if name and (label == name or label.startswith(name + " "))),
                    key=len, default="[non-fixture label]")
            nodes.append({"type": _short(info.control_type),
                          "automation_id": _short(info.automation_id),
                          "name": label})
            if observed:
                probe_names.append(label)
        result = {"present": True, "nodes": nodes,
                  "node_limit": MAX_UIA_NODES}
        if probe_fixture is not None:
            # Only redacted values from the exact observed nodes are retained.
            result["probe_names"] = probe_names
        return result
    except Exception as exc:
        return {"error_type": type(exc).__name__, "nodes": []}



def assert_owned_uia_prefix_redaction(win, control_id, fixture_name, allowed_prefix,
                                      *, allow_pending=False):
    """Prove observation and masking on one bounded UIA snapshot.

    An asynchronously replaced pane can temporarily omit the fixture. Only
    that absence is retryable; collector errors and masking failures are not.
    No raw UIA text is returned or emitted.
    """
    if not allowed_prefix or not fixture_name.startswith(allowed_prefix + " "):
        raise AssertionError("UIA redaction probe requires a distinct fixture suffix")
    suffix = fixture_name[len(allowed_prefix) + 1:]
    if not suffix:
        raise AssertionError("UIA redaction probe requires a distinct fixture suffix")
    rows = _uia_pane(win, control_id, {allowed_prefix}, probe_fixture=fixture_name)
    if "error_type" in rows:
        raise AssertionError("UIA redaction probe collector failed")
    if suffix in json.dumps(rows, ensure_ascii=False):
        raise AssertionError("UIA redaction probe exposed unallowlisted fixture suffix")
    if rows.get("present") is False:
        if allow_pending:
            return False
        raise AssertionError("UIA redaction probe pane missing")
    names = rows.get("probe_names")
    if rows.get("present") is not True or not isinstance(names, list):
        raise AssertionError("UIA redaction probe observation missing")
    if not names:
        if allow_pending:
            return False
        raise AssertionError("UIA redaction probe fixture suffix not observed")
    if any(name != allowed_prefix for name in names) or not any(
            node.get("name") == allowed_prefix for node in rows.get("nodes", [])):
        raise AssertionError("UIA redaction probe did not retain allowed fixture name")
    return True


def _screenshot_app_window(win, hwnd: int, pid: int, destination: Path):
    """Only grab a foreground HWND belonging to the spawned test application."""
    if os.name != "nt" or not win or not hwnd or not pid:
        return "skipped: no owned Windows app"
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        foreground = int(user32.GetForegroundWindow())
        owned_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(wintypes.HWND(hwnd),
                                        ctypes.byref(owned_pid))
        if owned_pid.value != pid or foreground != hwnd:
            return "skipped: test app does not own foreground HWND"
        rect = win.rectangle()
        width, height = rect.right - rect.left, rect.bottom - rect.top
        if not (100 <= width <= 5000 and 100 <= height <= 3000):
            return "skipped: invalid owned window bounds"
        from PIL import ImageGrab
        shot = ImageGrab.grab(bbox=(rect.left, rect.top, rect.right, rect.bottom),
                              include_layered_windows=True)
        shot.thumbnail((1600, 1000))
        shot.save(destination, format="PNG", optimize=True)
        if destination.stat().st_size > 4 * 1024 * 1024:
            destination.unlink()
            return "skipped: screenshot exceeds 4 MiB"
        return "application.png"
    except Exception as exc:
        return "failed: " + type(exc).__name__


def _startup_status_category(value):
    """Fixed status enums only; never store arbitrary app/status text."""
    if value is None:
        return "unavailable"
    for prefix, category in (
        ("독립 Shell 탐색 준비 중", "native-initializing"),
        ("폴더를 불러오는 중입니다.", "loading"),
        ("폴더를 불러왔습니다.", "loaded"),
        ("일시적인 오류 후 재시도하여 폴더를 불러왔습니다.", "recovered"),
        ("응답 지연 후 폴더를 불러왔습니다.", "recovered"),
        ("Shell 폴더가 4.5초씩 두 번", "helper-timeout"),
        ("Shell 폴더를 열지 못했습니다.", "shell-failed"),
        ("네트워크 폴더에 접근할 수 없거나", "network-failed"),
        ("이 위치로 이동할 수 없습니다.", "submit-failed"),
        ("기본 파일 작업 엔진을 연결하지 못했습니다.", "native-link-failed"),
    ):
        if value.startswith(prefix):
            return category
    return "other"


_STARTUP_STATUSES = frozenset({
    "native-initializing", "loading", "loaded", "recovered",
    "helper-timeout", "shell-failed", "network-failed", "submit-failed",
    "native-link-failed", "other", "unavailable",
})
_STARTUP_ADDRESSES = frozenset({"empty", "owned-left", "other"})


def _safe_startup_samples(samples):
    """Only fixed codes from a bounded, failure-only owned UIA poll."""
    if not isinstance(samples, (list, tuple)):
        return []
    safe = []
    for row in samples[-16:]:
        if not isinstance(row, dict):
            continue
        bucket = row.get("elapsed_bucket")
        if type(bucket) is not int or not (0 <= bucket <= 36):
            continue
        status = row.get("status")
        address = row.get("address")
        safe.append({
            "elapsed_bucket": bucket,
            "status": status if isinstance(status, str) and status in _STARTUP_STATUSES else "other",
            "address": address if isinstance(address, str) and address in _STARTUP_ADDRESSES else "other",
            "left_fixture_visible": row.get("left_fixture_visible") is True,
        })
    return safe


_G01_STARTUP_PHASE = re.compile(
    r"(?:(?:LEFT|RIGHT)_(?:SUBMIT_BEGIN|SUBMIT_ACCEPTED|SUBMIT_REJECTED|"
    r"APPLIED|FAILED|REJECTED|EXTENDED|NOCHANGE)|"
    r"RESULT_(?:CALLBACK|ENQUEUE_OK|ENQUEUE_REJECTED|IGNORED)|"
    r"LEFT_HRESULT_[89A-F][0-9A-F]{7}|"
    r"LEFT_(?:RETRY_)?HELPER_EXIT_(?:[0-7]|NTSTATUS|OTHER|UNKNOWN)|"
    r"LEFT_RETRY_(?:BROKEN_PIPE|TIMEOUT))"
)


# Same ordered fixed ids as app/winui/MainWindow.xaml.cpp's synthetic page.
G01_SHARED_MAGIC = 0x47303150
G01_SHARED_PHASES = (
    "LEFT_SUBMIT_BEGIN", "RIGHT_SUBMIT_BEGIN",
    "LEFT_SUBMIT_ACCEPTED", "LEFT_SUBMIT_REJECTED",
    "RIGHT_SUBMIT_ACCEPTED", "RIGHT_SUBMIT_REJECTED",
    "RESULT_CALLBACK", "RESULT_ENQUEUE_OK",
    "RESULT_ENQUEUE_REJECTED", "RESULT_IGNORED",
    "LEFT_APPLIED", "LEFT_FAILED", "LEFT_REJECTED",
    "LEFT_EXTENDED", "LEFT_NOCHANGE",
    "RIGHT_APPLIED", "RIGHT_FAILED", "RIGHT_REJECTED",
    "RIGHT_EXTENDED", "RIGHT_NOCHANGE",
    "LEFT_HELPER_EXIT_0", "LEFT_HELPER_EXIT_1",
    "LEFT_HELPER_EXIT_2", "LEFT_HELPER_EXIT_3",
    "LEFT_HELPER_EXIT_4", "LEFT_HELPER_EXIT_5",
    "LEFT_HELPER_EXIT_6", "LEFT_HELPER_EXIT_7",
    "LEFT_HELPER_EXIT_NTSTATUS", "LEFT_HELPER_EXIT_OTHER",
    "LEFT_HELPER_EXIT_UNKNOWN",
    "LEFT_RETRY_BROKEN_PIPE", "LEFT_RETRY_TIMEOUT",
    "LEFT_RETRY_HELPER_EXIT_0", "LEFT_RETRY_HELPER_EXIT_1",
    "LEFT_RETRY_HELPER_EXIT_2", "LEFT_RETRY_HELPER_EXIT_3",
    "LEFT_RETRY_HELPER_EXIT_4", "LEFT_RETRY_HELPER_EXIT_5",
    "LEFT_RETRY_HELPER_EXIT_6", "LEFT_RETRY_HELPER_EXIT_7",
    "LEFT_RETRY_HELPER_EXIT_NTSTATUS", "LEFT_RETRY_HELPER_EXIT_OTHER",
    "LEFT_RETRY_HELPER_EXIT_UNKNOWN",
)
G01_SHARED_FORMAT = "<III64II"


def decode_g01_owned_shared_phases(raw: bytes, child_pid: int) -> list[str]:
    """Accept only a fixed-layout, PID-matched synthetic status page."""
    import struct
    if (type(child_pid) is not int or child_pid <= 0 or
            child_pid > 0xFFFFFFFF or
            not isinstance(raw, bytes) or
            len(raw) != struct.calcsize(G01_SHARED_FORMAT)):
        return []
    magic, pid, count, *slots = struct.unpack(G01_SHARED_FORMAT, raw)
    if magic != G01_SHARED_MAGIC or pid != child_pid or count > 512:
        return []
    events = [G01_SHARED_PHASES[code - 1] for code in slots[:min(count, 64)]
              if 1 <= code <= len(G01_SHARED_PHASES)]
    # Only an actual left Failed event authorizes displaying this bounded
    # 32-bit HRESULT. No paths/strings or process memory escape this page.
    failure_hr = slots[64]
    if "LEFT_FAILED" in events and 0x80000000 <= failure_hr <= 0xFFFFFFFF:
        events.append(f"LEFT_HRESULT_{failure_hr:08X}")
    return events


def read_g01_owned_shared_phases(child_pid: int) -> list[str]:
    """Read one bounded page from this test's exact launched child.

    OpenFileMapping is named by the test-owned PID and never attaches a
    debugger, reads unrelated process memory, or enumerates other windows.
    """
    if os.name != "nt" or type(child_pid) is not int or not 1 <= child_pid <= 0xFFFFFFFF:
        return []
    import ctypes
    from ctypes import wintypes
    import struct
    handle = None
    view = None
    try:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenFileMappingW.argtypes = (
            wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
        kernel.OpenFileMappingW.restype = ctypes.c_void_p
        kernel.MapViewOfFile.argtypes = (
            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
            wintypes.DWORD, ctypes.c_size_t)
        kernel.MapViewOfFile.restype = ctypes.c_void_p
        kernel.UnmapViewOfFile.argtypes = (ctypes.c_void_p,)
        kernel.UnmapViewOfFile.restype = wintypes.BOOL
        kernel.CloseHandle.argtypes = (ctypes.c_void_p,)
        kernel.CloseHandle.restype = wintypes.BOOL
        size = struct.calcsize(G01_SHARED_FORMAT)
        name = f"Local\\flyExplorer-G01-startup-{child_pid}"
        handle = kernel.OpenFileMappingW(0x0004, False, name)
        if not handle:
            return []
        view = kernel.MapViewOfFile(handle, 0x0004, 0, 0, size)
        if not view:
            return []
        raw = ctypes.string_at(view, size)
        return decode_g01_owned_shared_phases(raw, child_pid)
    except (OSError, ValueError, AttributeError):
        return []
    finally:
        if view:
            kernel.UnmapViewOfFile(view)
        if handle:
            kernel.CloseHandle(handle)


def _safe_g01_startup_events(events):
    """Allow only a bounded set of path-free phases from the owned app."""
    if not isinstance(events, (list, tuple)):
        return []
    return [event for event in events[:64]
            if type(event) is str and _G01_STARTUP_PHASE.fullmatch(event)]


def _owned_startup_summary(win, ui: dict, left: Path, right: Path) -> dict:
    """Bounded, failure-only UIA categories for the synthetic startup route.

    Never emit raw StatusText/ActivePaneText or paths outside the owned fixture.
    This differentiates a still-loading route, failed route, wrong active pane,
    and the presence of known test-only child entries without native logging.
    """
    value = ui.get("AddressBox", {}).get("value")
    if not value:
        address = "empty" if value == "" else "unavailable"
    elif value == "[outside test-owned scope]":
        address = "outside-owned"
    else:
        normalized = os.path.normcase(os.path.normpath(str(value))).casefold()
        if normalized == os.path.normcase(os.path.normpath(str(left))).casefold():
            address = "owned-left"
        elif normalized == os.path.normcase(os.path.normpath(str(right))).casefold():
            address = "owned-right"
        else:
            address = "other-owned"
    observed = {}
    for control in ("StatusText", "ActivePaneText"):
        observed[control] = None
        if win is None:
            continue
        try:
            spec = win.child_window(auto_id=control)
            if spec.exists(timeout=0.25):
                observed[control] = str(spec.window_text())
        except Exception:
            pass
    active = {"활성: 왼쪽": "left", "활성: 오른쪽": "right"}.get(
        observed["ActivePaneText"], "other" if observed["ActivePaneText"] is not None
        else "unavailable"
    )
    def fixture_visible(pane: str, label: str) -> bool:
        return any(
            node.get("type") == "ListItem" and
            (node.get("name") == label or node.get("name", "").startswith(label + " "))
            for node in ui.get(pane, {}).get("nodes", [])
        )
    return {
        "address_route": address,
        "active_pane": active,
        "status_category": _startup_status_category(observed["StatusText"]),
        "left_expected_child_visible": fixture_visible("LeftFiles", "Nested"),
        "right_expected_child_visible": fixture_visible("RightFiles", "Secondary"),
        "left_uia_list_items": sum(
            node.get("type") == "ListItem"
            for node in ui.get("LeftFiles", {}).get("nodes", [])
        ),
        "right_uia_list_items": sum(
            node.get("type") == "ListItem"
            for node in ui.get("RightFiles", {}).get("nodes", [])
        ),
    }


def capture_failure(*, base: Path, owned: Path, left: Path, right: Path,
                    win, hwnd: int | None, pid: int | None, error: Exception,
                    startup_samples=None, startup_events=None):
    """Return evidence directory. A missing app/UIA peer is an evidence fact."""
    base, owned, left, right = map(Path, (base, owned, left, right))
    if not (_inside(owned, base) and _inside(left, owned)
            and _inside(right, owned)):
        raise ValueError("Refusing to collect outside the synthetic GUI fixture")
    output = base.parent / "remote-evidence" / "gui-failure" / uuid4().hex
    output.mkdir(parents=True, exist_ok=False)
    labels = _owned_labels(left, right)
    manifest = {"schema": 1, "result": "FAIL",
                "exception": type(error).__name__,
                "note": "Only synthetic fixture and launched app window inspected"}
    try:
        manifest["screenshot"] = _screenshot_app_window(
            win, hwnd, pid, output / "application.png")
        ui = {}
        for pane in ("LeftFiles", "RightFiles", "LeftTabs", "RightTabs"):
            ui[pane] = _uia_pane(win, pane, labels) if win is not None else {
                "present": False, "nodes": []}
        ui["AddressBox"] = {"present": False}
        if win is not None:
            try:
                spec = win.child_window(auto_id="AddressBox")
                if spec.exists(timeout=.25):
                    ui["AddressBox"] = {
                        "present": True,
                        "value": _safe_address(spec.get_value(), owned)}
            except Exception as exc:
                ui["AddressBox"] = {"error_type": type(exc).__name__}
        ui["Startup"] = _owned_startup_summary(win, ui, left, right)
        if str(error) == "UI-independent native core/helper was not active at startup":
            ui["Startup"]["sampled_transitions"] = _safe_startup_samples(
                startup_samples)
            ui["Startup"]["owned_native_events"] = _safe_g01_startup_events(
                startup_events)
        elif str(error) in (
            "native directory watcher did not refresh the real WinUI ListView",
            "native watcher failed to remove deleted owned file",
        ):
            # Fixed, bounded phase IDs and left HRESULT only. Never include
            # the global status string or a user's file/path contents.
            ui["Startup"]["owned_native_events"] = _safe_g01_startup_events(
                startup_events)
        (output / "panes.json").write_text(json.dumps(ui, ensure_ascii=False, indent=2),
                                             encoding="utf-8")
        disk = {"left": {"path": _safe_address(left, owned),
                         **_disk_rows(left, owned)},
                "right": {"path": _safe_address(right, owned),
                          **_disk_rows(right, owned)}}
        (output / "owned-files.json").write_text(
            json.dumps(disk, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as exc:
        manifest["collection_error"] = type(exc).__name__
    finally:
        # Traceback is from our harness, not a dump of UI contents or user data.
        trace = "".join(traceback.format_exception(
            type(error), error, error.__traceback__))[-16000:]
        (output / "failure-trace.txt").write_text(trace, encoding="utf-8")
        (output / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return output
