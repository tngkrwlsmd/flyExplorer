"""Owned Windows file-list activation with a confirmed missing default app."""
from pathlib import Path
import subprocess


QUERY_SUPPORT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$storageFile = [Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime]
$launcher = [Windows.System.Launcher, Windows.System, ContentType=WindowsRuntime]
$status = [Windows.System.LaunchQuerySupportStatus, Windows.System, ContentType=WindowsRuntime]
$asTask = @([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.IsGenericMethodDefinition -and
    $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})
if ($asTask.Count -ne 1) { throw 'Cannot resolve the Windows Runtime async adapter' }
$fileOperation = $storageFile::GetFileFromPathAsync($env:FLY_OWNED_FILE_OPEN_PATH)
$task = $asTask[0].MakeGenericMethod($storageFile).Invoke($null, @($fileOperation))
$file = $task.GetAwaiter().GetResult()
$queryOperation = $launcher::QueryFileSupportAsync($file)
$task = $asTask[0].MakeGenericMethod($status).Invoke($null, @($queryOperation))
$task.GetAwaiter().GetResult().ToString()
"""


def require_missing_handler(file, env):
    # This is the same broker query the product uses. Do not press Enter
    # if the interactive user's broker returns anything other than no handler.
    probe = subprocess.run(
        ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
         "-Command", QUERY_SUPPORT],
        env={**env, "FLY_OWNED_FILE_OPEN_PATH": str(file)},
        capture_output=True, encoding="ascii", errors="replace", timeout=15,
        check=False,
    )
    assert probe.returncode == 0, (
        "Owned file association query failed; no activation attempted",
        probe.returncode,
        probe.stderr.strip()[-350:],
    )
    result = probe.stdout.strip()
    assert result in {"AppNotInstalled", "NotSupported"}, (
        "Windows did not confirm a missing handler; no activation attempted",
        result[:120],
    )
    print(f"OWNED_FILE_OPEN_BROKER={result}", flush=True)


def run(file, env, pid, element, eventually, safe_click, foreground_owned, send_keys):
    original = file.read_bytes()
    require_missing_handler(file, env)
    names = {file.name, file.stem}

    def owned_row():
        rows = [row for row in element("LeftFiles").descendants(control_type="ListItem")
                if row.element_info.process_id == pid and row.is_visible()
                and row.window_text().partition("|")[0].removeprefix("[파일]").strip() in names]
        return rows[0] if len(rows) == 1 else None

    row = eventually(owned_row, "Owned unassociated file was not visible", 12)
    safe_click(row)
    row = eventually(owned_row, "Owned unassociated file disappeared", 5)
    assert row.is_selected()
    assert row.has_keyboard_focus() or any(child.has_keyboard_focus()
                                            for child in row.descendants())
    assert foreground_owned(), "Refusing Enter outside the owned window"
    address = element("AddressBox").get_value()
    assert Path(address) == file.parent
    notice = "이 파일 유형을 열 기본 앱이 없습니다."
    assert notice not in element("StatusText").window_text()
    send_keys("{ENTER}")
    eventually(lambda: notice in element("StatusText").window_text(),
               "The owned file activation did not report a missing default app", 12)
    assert element("AddressBox").get_value() == address
    assert file.read_bytes() == original
    print("REAL_FILE_OPEN_NO_ASSOCIATION_NOTICE_AND_FILE=PASS", flush=True)
