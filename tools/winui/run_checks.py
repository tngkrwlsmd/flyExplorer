"""Bounded WinUI checks with change-scoped FAST and targeted GUI selection."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time

from resolve_validation_scope import PRODUCT_AREAS, affected_areas, change_families
from check_r07_runtime_variant import check_variant

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app" / "winui"
TESTS = ROOT / "tests" / "winui"
LOGS = ROOT / "logs" / "winui-scoped"
DEFAULT_RESULT = ROOT / "logs" / "remote-evidence" / "check-result.json"
_ACTIVE_STAGE = ""
_RESULT_PATH = DEFAULT_RESULT

# Only the complete CI chain can use a measured slowdown allowance.
# #45747093372: four focused GUI probes took 64.2s, the chain 300.4s.
# #45753475919: focused probes took 164.8s and the chain exhausted 350s.
# Bound the full GUI stage to 19min for the central 35min worker; preserve
# the existing 40s cooperative cleanup reserve and per-wait assertions.
FULL_GUI_TIMEOUT_SECONDS = 260
FULL_GUI_CI_TIMEOUT_SECONDS = 390
FULL_GUI_CLEANUP_RESERVE_SECONDS = 40
FULL_GUI_CI_FOCUSED_REFERENCE_SECONDS = 65
FULL_GUI_CI_MAX_TIMEOUT_SECONDS = 940
FULL_GUI_CI_FOCUSED_PLUS_CHAIN_SECONDS = 1140
GUI_CHAIN_BUDGET_ENV = "FLY_OWNED_GUI_CHAIN_BUDGET_SECONDS"

FILE_OPEN_ACTIVITY_CONTRACTS = [
    "tests/winui/test_file_open_association_contract.py",
    "tests/winui/test_recent_activity_contract.py",
    "tests/winui/test_home_overview_contract.py",
]

R07_RESTORE_CONTRACTS = [
    path.relative_to(ROOT).as_posix()
    for path in sorted(TESTS.glob("test_r07_*_contract.py"))
]

PRODUCT_SUITES = {
    "core": [
        *FILE_OPEN_ACTIVITY_CONTRACTS,
        "tests/winui/test_arch_contract.py",
        "tests/winui/test_m26_fluent_contract.py",
        "tests/winui/test_file_display_options_contract.py",
        "tests/winui/test_r11_menu_shortcut_hints_contract.py",
        "tests/winui/test_r18_details_shortcut_contract.py",
        "tests/winui/test_r12a_details_view_contract.py",
        "tests/winui/test_shortcut_semantics_contract.py",
        "tests/winui/test_window_tab_navigation_chrome_contract.py",
        "tests/winui/test_breadcrumb_owner_contract.py",
        "tests/winui/test_navigation_submit_chrome_contract.py",
        "tests/winui/test_file_metadata_controller_contract.py",
        "tests/winui/test_localization_contract.py",
    ],
    "shell": [
        "tests/winui/helper/test_contract.py",
        "tests/winui/helper/test_winui_integration_contract.py",
        "tests/winui/test_directory_watch_refresh_contract.py",
        "tests/winui/test_external_context_contract.py",
        "tests/winui/test_file_detail_controller_contract.py",
        "tests/winui/test_f03_preview_policy_contract.py",
        "tests/winui/test_f05_group_projection_contract.py",
        "tests/winui/test_f05_winui_group_integration_contract.py",
        "tests/winui/test_f05_extended_group_contract.py",
        "tests/winui/test_f05_extended_winui_contract.py",
        "tests/winui/test_f05_modes_gui_harness_contract.py",
        "tests/winui/test_f03_preview_reader_contract.py",
        "tests/winui/test_f03_safe_open_contract.py",
        "tests/winui/test_f03_worker_wire_contract.py",
        "tests/winui/test_f03_supervisor_contract.py",
        "tests/winui/test_f03_winui_controller_contract.py",
        "tests/winui/test_known_folder_artwork_contract.py",
        "tests/winui/test_sidebar_known_folder_artwork_contract.py",
        "tests/winui/test_f04_tree_path_contract.py",
        "tests/winui/test_f04_sidebar_tree_contract.py",
        "tests/winui/test_thumbnail_contract.py",
    ],
    "search": [
        "tests/winui/test_search_controller_contract.py",
        "tests/winui/test_filter_preset_contract.py",
        "tests/winui/test_filter_rule_editor_owner_contract.py",
        "tests/winui/test_rule_store_profile_preservation.py",
    ],
    "file-operations": [
        *FILE_OPEN_ACTIVITY_CONTRACTS,
        *R07_RESTORE_CONTRACTS,
        "tests/winui/test_file_operation_controller_contract.py",
        "tests/winui/test_staged_copy_cancel_contract.py",
        "tests/winui/test_transfer_completion_cancel_contract.py",
        "tests/winui/test_transfer_confirmation_identity_contract.py",
        "tests/winui/test_shell_explorer_delegate_contract.py",
        "tests/winui/test_f2_rename_selection_contract.py",
        "tests/winui/test_command_availability_contract.py",
        "tests/winui/test_file_command_feedback_contract.py",
        "tests/winui/test_r04_shortcut_creation_contract.py",
        "tests/winui/test_csv_creation_contract.py",
        "tests/winui/test_clipboard_manual_contract.py",
        "tests/winui/test_owned_explorer_clipboard_contract.py",
        "tests/winui/test_recycle_owned_contract.py",
    ],
    "session": [
        "tests/winui/test_session_coordinator_contract.py",
        "tests/winui/test_workspace_restore_coordinator_contract.py",
    ],
    "accessibility": [
        "tests/winui/test_accessibility_scope_contract.py",
        "tests/winui/test_high_contrast_contract.py",
        "tests/winui/test_manual_accessibility_contract.py",
    ],
    "packaging": [
        "tests/winui/test_installer_contract.py",
        "tests/winui/test_lifecycle_safety_contract.py",
        "tests/winui/test_portable_safety_contract.py",
        "tests/winui/test_registered_file_type_contract.py",
        "tests/winui/test_release_payload_contract.py",
    ],
    "large-folder": [
        "tests/winui/test_large_folder_streaming_contract.py",
    ],
    "identity-settings": [
        "tests/winui/test_bookmark_contract.py",
        "tests/winui/test_rule_store_profile_preservation.py",
        "tests/winui/test_preferences_coordinator_contract.py",
        "tests/winui/test_product_identity_contract.py",
    ],
}
HARNESS_CONTRACTS = [
    "tests/winui/test_owned_process_dump.py",
    "tests/winui/test_source_contract_loader.py",
    "tests/winui/helper/test_page_benchmark.py",
    "tests/winui/test_build_environment_contract.py",
    "tests/winui/test_gui_harness_contract.py",
    "tests/winui/test_gui_failure_evidence_contract.py",
    "tests/winui/test_l08_winui_projection_preflight_contract.py",
]
INFRA_CONTRACTS = [
    "tests/winui/test_dev_entrypoint_contract.py",
    "tests/winui/test_remote_failure_classifier.py",
    "tests/winui/test_remote_request_preflight_contract.py",
    "tests/winui/test_remote_windows_task_contract.py",
    "tests/winui/test_remote_evidence_archive_contract.py",
    "tests/winui/test_validation_scope_contract.py",
]
STRUCTURE_CONTRACT = "tests/winui/test_structure_contract.py"

OWNED_FLAGS = (
    "FLY_V7_WINDOW_TABS",
    "FLY_V7_WINDOW_TABS_SESSION",
    "FLY_M19_OWNED_FEATURES",
    "FLY_M20_OWNED_SHELL",
    "FLY_M21_OWNED_FEATURES",
    "FLY_M22_OWNED_FEATURES",
    "FLY_M23_OWNED_FEATURES",
)
FAULT_FLAGS = (
    "FLY_M18_OWNED_COM_HANG",
    "FLY_M18_EXHAUST_TIMEOUT",
    "FLY_M18_OWNED_SHELL_NOTIFY",
    "FLY_M18_LOOPBACK_UNC",
    "FLY_M23_OWNED_DRAG_TEST",
    "FLY_M23_OWNED_DRAG_TRACE",
    "FLY_M20_OWNED_COLLAPSE_M19_PANELS",
)
GUI_AREAS = (
    "core",
    "startup-integrated",
    "shortcuts",
    "shell",
    "search",
    "search-content-regex",
    "unc-copy-move",
    "file-operations",
    "file-open-no-association",
    "session",
    "session-restore-missing",
    "session-restore-corrupt",
    "window-tabs",
    "bookmark",
    "filter-preset",
    "accessibility",
    "large-folder",
    "column-resize",
    "column-resize-right",
    "context-selection",
    "home-overview",
    "search-cancel",
    "search-usability",
    "share-menu",
    "selection-projection",
    "address-candidate-chrome",
    "address-visual-compare",
    "folder-tree",
    "all",
)


def unique(paths):
    return list(dict.fromkeys(paths))


def begin_result(stage):
    global _ACTIVE_STAGE, _RESULT_PATH
    _ACTIVE_STAGE = stage
    configured = os.environ.get("FLYEXPLORER_CHECK_RESULT_PATH", "").strip()
    _RESULT_PATH = Path(configured) if configured else DEFAULT_RESULT
    _RESULT_PATH.unlink(missing_ok=True)
    _RESULT_PATH.with_suffix(_RESULT_PATH.suffix + ".tmp").unlink(missing_ok=True)


def write_failure_result(category, code):
    payload = {
        "failure_category": category,
        "exit_code": int(code),
        "stage": _ACTIVE_STAGE,
    }
    _RESULT_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = _RESULT_PATH.with_suffix(_RESULT_PATH.suffix + ".tmp")
    temp.write_text(
        json.dumps(payload, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, _RESULT_PATH)


def execute(label, command, timeout, env, tag):
    LOGS.mkdir(parents=True, exist_ok=True)
    path = LOGS / (tag + "-" + label + ".log")
    start = time.monotonic()
    with path.open("w", encoding="utf-8", newline="\n") as output:
        try:
            result = subprocess.run(
                command,
                cwd=ROOT,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                timeout=timeout,
                check=False,
            )
            code = result.returncode
        except subprocess.TimeoutExpired:
            code = 124
            output.write("\nTIMEOUT: bounded local subprocess terminated\n")
            output.write(f"HARD_TIMEOUT_SECONDS={timeout} CLEANUP_NOT_CONFIRMED\n")

    body = path.read_text(encoding="utf-8", errors="replace")
    summary = re.findall(r"Ran \d+ tests.*|^OK(?: \([^\n]*\))?$|^FAILED.*", body, re.M)
    first_error = next(
        (
            line.strip()[:240]
            for line in body.splitlines()
            if re.search(
                r"error C\d+|error LNK\d+|error MSB\d+|fatal error|"
                r"AssertionError:|RuntimeError:|ElementNotFoundError:|"
                r"TimeoutError|TypeError:|AttributeError:|COMError:|^FAIL:|^ERROR:",
                line,
            )
        ),
        "",
    )
    print(
        f"{label}: EXIT={code} SECONDS={time.monotonic()-start:.1f} "
        f"LOG={path.relative_to(ROOT)}",
        flush=True,
    )
    if summary:
        print("RESULT=" + " / ".join(summary[-3:])[:280], flush=True)
    if code and first_error:
        print("FIRST_RELEVANT_ERROR=" + first_error, flush=True)
    if code and label.startswith("gui-folder-tree-"):
        # Surface only bounded F04 diagnostic stage tokens in the central
        # Actions log. Full test logs stay inside ignored owned evidence.
        allowed = (
            "F04_FOCUSED_PANE=", "F04_FOCUSED_READY_PANE=",
            "F04_CLICK_DIAG_ROOT_STILL_ACTIVE=",
            "F04_TREE_SELECTION_STAGE=", "F04_TREE_UIA_SELECTED=",
            "F04_DIAG_UIA_SELECTION_NAVIGATED=",
            "F04_FAILURE_CAPTURE_SKIPPED=",
        )
        for line in body.splitlines():
            if line.startswith(allowed):
                print("F04_FAILURE_DIAGNOSTIC=" + line[:180], flush=True)
    return code


def run_contracts(label, paths, env, tag):
    paths = unique(paths)
    if not paths:
        print(f"{label}: SKIPPED empty suite", flush=True)
        return 0
    return execute(
        label,
        [sys.executable, str(ROOT / "tools/winui/run_source_contracts.py"), *paths],
        120,
        env,
        tag,
    )


def fail(category, code):
    print(f"FAILURE_CATEGORY={category}", flush=True)
    write_failure_result(category, code)
    return code


def git_lines(*args):
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="strict",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "git command failed")
    return [line for line in result.stdout.splitlines() if line.strip()]


def product_contracts(areas):
    return unique(
        path
        for area in PRODUCT_AREAS
        if area in areas
        for path in PRODUCT_SUITES[area]
    )


def run_fast(before, head, env, tag):
    diff = subprocess.run(
        ["git", "diff", "--check", before, head],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if diff.returncode:
        print(diff.stdout, end="", flush=True)
        return fail("STATIC_DIFF_FAILURE", diff.returncode)

    paths = git_lines("diff", "--name-only", before, head)
    areas = affected_areas(paths)
    families = change_families(paths)
    print("FAST_CHANGED_PATHS=" + str(len(paths)), flush=True)
    print("FAST_AREAS=" + (",".join(sorted(areas)) or "-"), flush=True)
    print("FAST_FAMILIES=" + (",".join(sorted(families)) or "-"), flush=True)

    python_files = [
        ROOT / path
        for path in paths
        if path.endswith(".py")
        and path.startswith(("tools/winui/", "tests/winui/"))
        and (ROOT / path).is_file()
    ]
    if python_files:
        rc = execute(
            "changed-python-static",
            [
                sys.executable,
                "-X",
                "utf8",
                str(ROOT / "tools/winui/check_python_static.py"),
                *map(str, python_files),
            ],
            45,
            env,
            tag,
        )
        if rc:
            return fail("HELPER_STATIC_FAILURE", rc)

    if areas:
        rc = run_contracts(
            "canonical-structure-preflight",
            [STRUCTURE_CONTRACT],
            env,
            tag,
        )
        if rc:
            return fail("STRUCTURE_CONTRACT_FAILURE", rc)

    selected = product_contracts(areas)
    changed_contracts = [
        path
        for path in paths
        if path.endswith("_contract.py") and (ROOT / path).is_file()
    ]
    selected.extend(
        path
        for path in changed_contracts
        if path not in HARNESS_CONTRACTS
        and path not in INFRA_CONTRACTS
        and path != STRUCTURE_CONTRACT
    )
    rc = run_contracts("fast-product-contracts", selected, env, tag)
    if rc:
        return fail("PRODUCT_SOURCE_CONTRACT_FAILURE", rc)

    if "harness" in families:
        rc = run_contracts("fast-harness-contracts", HARNESS_CONTRACTS, env, tag)
        if rc:
            return fail("HARNESS_CONTRACT_FAILURE", rc)

    if "infra" in families:
        rc = run_contracts("fast-infra-contracts", INFRA_CONTRACTS, env, tag)
        if rc:
            return fail("INFRA_POLICY_CONTRACT_FAILURE", rc)

    print("FAST_CHECKS_COMPLETE=PASS", flush=True)
    return 0


def full_gui_ci_timeout(focused_elapsed_seconds=None):
    """Scale only the chain budget from this run's successful focused probes."""
    if focused_elapsed_seconds is None:
        return FULL_GUI_CI_TIMEOUT_SECONDS
    if not math.isfinite(focused_elapsed_seconds) or focused_elapsed_seconds < 0:
        raise ValueError("invalid focused GUI elapsed time")
    remaining = (FULL_GUI_CI_FOCUSED_PLUS_CHAIN_SECONDS
                 - math.ceil(focused_elapsed_seconds))
    if remaining < FULL_GUI_CI_TIMEOUT_SECONDS:
        raise ValueError("insufficient bounded GUI stage budget")
    chain_floor = FULL_GUI_CI_TIMEOUT_SECONDS - FULL_GUI_CLEANUP_RESERVE_SECONDS
    scaled = math.ceil(chain_floor * max(
        1.0, focused_elapsed_seconds / FULL_GUI_CI_FOCUSED_REFERENCE_SECONDS))
    return min(FULL_GUI_CI_MAX_TIMEOUT_SECONDS, remaining,
               scaled + FULL_GUI_CLEANUP_RESERVE_SECONDS)


def gui_command(area, configuration, env, *, focused_elapsed_seconds=None):
    gui_env = env.copy()
    gui_env["FLY_MIGRATION_CONFIGURATION"] = configuration
    gui_env.pop(GUI_CHAIN_BUDGET_ENV, None)
    gui_env.pop("FLY_OWNED_UIA_REDACTION_PROBE", None)
    for key in OWNED_FLAGS + FAULT_FLAGS + (
        "FLY_V7_WINDOW_TABS_ONLY",
        "FLY_M19_OWNED_FEATURES_ONLY",
        "FLY_G01_INTEGRATED_STARTUP_ONLY",
        "FLY_M23_MISSING_SESSION_ONLY",
        "FLY_M23_CORRUPT_SESSION_ONLY",
        "FLY_FILE_OPEN_NO_ASSOCIATION_ONLY",
    ):
        gui_env.pop(key, None)

    if area == "shortcuts":
        return [
            sys.executable, "-u", str(TESTS / "test_shortcut_gui.py"),
        ], gui_env, 150
    if area == "search-content-regex":
        return [
            sys.executable,
            "-u",
            str(TESTS / "test_content_regex_gui.py"),
        ], gui_env, 120
    if area == "unc-copy-move":
        return [
            sys.executable,
            "-u",
            str(TESTS / "test_unc_transfer_gui.py"),
        ], gui_env, 120
    if area == "bookmark":
        return [sys.executable, "-u", str(TESTS / "test_bookmark_gui.py")], gui_env, 150
    if area == "filter-preset":
        return [sys.executable, "-u", str(TESTS / "test_filter_preset_gui.py")], gui_env, 150
    if area == "context-selection":
        return [
            sys.executable,
            "-u",
            str(TESTS / "test_owned_context_properties_gui.py"),
            configuration,
        ], gui_env, 180
    if area in ("session-restore-missing", "session-restore-corrupt"):
        case = "MISSING" if area == "session-restore-missing" else "CORRUPT"
        gui_env[f"FLY_M23_{case}_SESSION_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 120
    if area == "file-open-no-association":
        gui_env["FLY_FILE_OPEN_NO_ASSOCIATION_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 120
    if area == "home-overview":
        return [sys.executable, "-u", str(TESTS / "test_home_overview_gui.py"),
                configuration], gui_env, 180
    if area == "search-cancel":
        return [sys.executable, "-u", str(TESTS / "test_px06_search_cancel_gui.py"),
                configuration], gui_env, 240
    if area == "search-usability":
        gui_env["FLY_SA_SEARCH_USABILITY_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 160
    if area == "share-menu":
        gui_env["FLY_R06_SHARE_MENU_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 160
    if area == "selection-projection":
        gui_env["FLY_PX10_SELECTION_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 160
    if area == "address-candidate-chrome":
        gui_env["FLY_PX12_ADDRESS_CHROME_ONLY"] = "YES"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 160
    if area == "address-visual-compare":
        gui_env["FLY_PX12_VISUAL_COMPARE_ONLY"] = "YES"
        gui_env["FLY_F05_VISUAL_CAPTURE"] = "NO"
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 160
    if area in ("column-resize","column-resize-right"):
        command=[
            sys.executable,
            "-u",
            str(TESTS / "test_owned_column_resize_gui.py"),
            configuration,
        ]
        if area=="column-resize-right":
            command.append("right")
        return command,gui_env,150
    if area == "accessibility":
        return [
            sys.executable,
            "-u",
            str(TESTS / "test_owned_accessibility_layout_gui.py"),
            configuration,
        ], gui_env, 160
    if area == "folder-tree":
        gui_env["FLY_F04_TREE_ONLY"] = "YES"
        gui_env["FLY_F04_TREE_VISUAL_CAPTURE"] = "YES"
        gui_env["FLY_F04_TREE_THEME"] = os.environ.get("FLY_F04_TREE_THEME", "light")
        return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, 150
    if area == "large-folder":
        return [
            sys.executable,
            "-u",
            str(TESTS / "test_large_owned_folder_gui.py"),
            "--items",
            "1100",
            "--configuration",
            configuration,
        ], gui_env, 180

    flags = {
        "core": ("FLY_M20_OWNED_SHELL",),
        "startup-integrated": OWNED_FLAGS,
        "shell": ("FLY_M20_OWNED_SHELL",),
        "search": ("FLY_M19_OWNED_FEATURES", "FLY_M19_OWNED_FEATURES_ONLY"),
        "file-operations": ("FLY_M21_OWNED_FEATURES", "FLY_M22_OWNED_FEATURES"),
        "session": ("FLY_M23_OWNED_FEATURES",),
        "window-tabs": (
            "FLY_V7_WINDOW_TABS", "FLY_V7_WINDOW_TABS_SESSION",
            "FLY_V7_WINDOW_TABS_ONLY",
        ),
        "all": OWNED_FLAGS,
    }[area]
    for key in flags:
        gui_env[key] = "YES"
    if area in ("all", "startup-integrated"):
        # M19 leaves test-owned Search/Workspace panels expanded. Restore
        # native file-list visibility before M20 retemplates its WinUI peers.
        # Keep the handoff scoped to the chained complete GUI profile.
        gui_env["FLY_M20_OWNED_COLLAPSE_M19_PANELS"] = "YES"
        # Explicit P0 acceptance: only the test-owned synthetic folder
        # can spawn new native Explorer HWNDs. Previous user windows untouched.
        gui_env["FLY_EP05_EXPLORER_HANDOFF"] = "YES"
    if area == "all":
        gui_env["FLY_OWNED_UIA_REDACTION_PROBE"] = "YES"
    if area == "startup-integrated":
        # Exactly the all-profile startup configuration, without replaying
        # already accepted GUI interactions after initial route observation.
        gui_env["FLY_G01_INTEGRATED_STARTUP_ONLY"] = "YES"
    timeout = FULL_GUI_TIMEOUT_SECONDS
    if area == "all" and gui_env.get("GITHUB_ACTIONS") == "true":
        timeout = full_gui_ci_timeout(focused_elapsed_seconds)
        gui_env[GUI_CHAIN_BUDGET_ENV] = str(timeout - FULL_GUI_CLEANUP_RESERVE_SECONDS)
    return [sys.executable, "-u", str(TESTS / "test_shell_gui.py")], gui_env, timeout


def r06_share_menu_evidence_ok(body: str) -> bool:
    """Require all test-owned Share-menu checks without invoking a Share sheet."""
    lines = set(body.splitlines())
    required = (
        "R06_GUI_SINGLE_FILE_DIRECT_AND_FALLBACK_ENABLED=PASS",
        "R06_GUI_FOLDER_DIRECT_DISABLED_FALLBACK_ENABLED=PASS",
        "R06_GUI_FOLDER_SHIFT_F10_MENU=PASS",
        "R06_GUI_MULTI_SELECTION_DIRECT_DISABLED_FALLBACK_ENABLED=PASS",
        "R06_GUI_MULTI_SHIFT_F10_MENU=PASS",
        "R06_GUI_OWNED_ORIGINALS_PRESERVED_NO_SHARE_ACTION_INVOKED=PASS",
        "R06_GUI_FOCUSED_OWNED_MENU_PASS=True",
        "OWNED_WINUI_SHELL_EXIT 0",
        "ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL True",
        "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
    )
    prefix = "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT "
    return (
        all(item in lines for item in required)
        and any(line.startswith(prefix) and line[len(prefix):].isdigit()
                for line in lines)
        and "Traceback (most recent call last)" not in body
    )


def sa_search_usability_evidence_ok(body: str) -> bool:
    """Require all scoped GUI markers plus the real counted legacy sentinel.

    The test-owned exit line includes "PRESENT N"; it is not an exact bare
    "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True" line.
    """
    lines = set(body.splitlines())
    required = (
        "SA01_GUI_DIRECT_GUIDANCE=PASS",
        "SA01_GUI_INDEXED_LIMITS_BEFORE_SUBMIT=PASS",
        "SA01_GUI_UNSUPPORTED_OPTIONS_LIVE=PASS",
        "SA01_GUI_MODE_RESTORE_WITHOUT_SEARCH=PASS",
        "SA02_GUI_EXPANDED_PRESERVED_RESULT=PASS",
        "SA02_GUI_COLLAPSED_PRESERVED_SELECTION=PASS",
        "SA_SEARCH_USABILITY_FOCUSED_GUI_PASS=True",
        "OWNED_WINUI_SHELL_EXIT 0",
        "ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL True",
        "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
    )
    profile_prefix = "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT "
    return (
        all(marker in lines for marker in required)
        and any(
            line.startswith(profile_prefix)
            and line[len(profile_prefix):].isdigit()
            for line in lines
        )
        and "Traceback (most recent call last)" not in body
    )


def g01_startup_evidence_ok(body: str) -> bool:
    """Accept exact owned-exit markers and the real bounded profile sentinel."""
    lines = set(body.splitlines())
    required = (
        "G01_INTEGRATED_STARTUP_GUI_PASS=True",
        "G01_FINAL_WINDOW_ADDRESS_FOCUS=PASS",
        "G01_FINAL_WINDOW_CTRL_W_EXIT=0",
        "OWNED_WINUI_SHELL_EXIT 0",
        "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
    )
    profile_prefix = "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT "
    return (
        all(marker in lines for marker in required)
        and any(
            line.startswith(profile_prefix)
            and line[len(profile_prefix):].isdigit()
            for line in lines
        )
        and "Traceback (most recent call last)" not in body
    )


def full_gui_evidence_ok(body: str, configuration: str) -> bool:
    """Require the real redaction probe, owned shutdown and Release isolation."""
    if configuration not in ("Debug", "Release"):
        return False
    lines = set(body.splitlines())
    required = (
        "OWNED_GUI_FAILURE_UIA_REDACTION=PASS",
        "OWNED_WINUI_SHELL_EXIT 0",
        "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
    )
    if configuration == "Release":
        required += ("R07_NORMAL_RELEASE_MARKERS_ABSENT=PASS",)
    profile_prefix = "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT "
    return (
        all(marker in lines for marker in required)
        and any(line.startswith(profile_prefix) and line[len(profile_prefix):].isdigit()
                for line in lines)
        and "Traceback (most recent call last)" not in body
    )


def run_gui(area, configuration, env, tag):
    # Focused probes execute before the integrated shell's own marker guard.
    # Reject a stale or diagnostic executable before any ordinary GUI launch.
    try:
        check_variant(ROOT / "out" / "winui" / configuration / "flyExplorer.exe",
                      "normal")
    except (OSError, ValueError):
        print("R07_NORMAL_GUI_PREFLIGHT=FAIL", flush=True)
        return fail("GUI_ACCEPTANCE_FAILURE", 1)
    dep_rc = execute(
        "gui-python-dependencies",
        [
            sys.executable,
            "-X",
            "utf8",
            str(ROOT / "tools/winui/check_python_deps.py"),
            "--gui",
        ],
        30,
        env,
        tag,
    )
    if dep_rc:
        return fail("HARNESS_DEPENDENCY_FAILURE", dep_rc)
    focused_elapsed_seconds = None
    if area == "all":
        focused_started = time.monotonic()
        # Fail early on exact session-history cleanup before long GUI coverage.
        # Keep standalone focused probes independently runnable.
        for focused in ("window-tabs", "shortcuts", "filter-preset"):
            cmd, gui_env, timeout = gui_command(
                focused, configuration, env
            )
            rc = execute(
                f"gui-{focused}-{configuration}",
                cmd, timeout, gui_env, tag,
            )
            if rc:
                return fail("GUI_ACCEPTANCE_FAILURE", rc)
        # F04 is additive: keep the pre-existing shortcut acceptance order.
        cmd, gui_env, timeout = gui_command("folder-tree", configuration, env)
        rc = execute(
            f"gui-folder-tree-{configuration}",
            cmd, timeout, gui_env, tag,
        )
        if rc:
            return fail("GUI_ACCEPTANCE_FAILURE", rc)
        focused_elapsed_seconds = time.monotonic() - focused_started
    try:
        cmd, gui_env, timeout = gui_command(
            area, configuration, env, focused_elapsed_seconds=focused_elapsed_seconds)
    except ValueError:
        print("OWNED_GUI_CI_TIMING_BUDGET_UNAVAILABLE", flush=True)
        return fail("GUI_ACCEPTANCE_FAILURE", 1)
    if area == "all" and gui_env.get("GITHUB_ACTIONS") == "true":
        print(f"OWNED_GUI_CI_FOCUSED_SECONDS={focused_elapsed_seconds:.1f} "
              f"HARD_SECONDS={timeout} CHAIN_SECONDS={gui_env[GUI_CHAIN_BUDGET_ENV]}",
              flush=True)
    label = f"gui-{area}-{configuration}"
    rc = execute(label, cmd, timeout, gui_env, tag)
    if not rc and area == "all":
        try:
            body = (LOGS / (tag + "-" + label + ".log")).read_text(
                encoding="utf-8", errors="replace")
        except OSError:
            body = ""
        if full_gui_evidence_ok(body, configuration):
            # Relay only exact fixed positive markers, never raw UIA text.
            print("OWNED_GUI_FAILURE_UIA_REDACTION=PASS", flush=True)
            if configuration == "Release":
                print("R07_NORMAL_RELEASE_MARKERS_ABSENT=PASS", flush=True)
            print("OWNED_GUI_EXIT_PROFILE_CLEANUP=PASS", flush=True)
        else:
            print("OWNED_FULL_GUI_EVIDENCE_MISSING", flush=True)
            rc = 1
    if not rc and area == "startup-integrated":
        # A Python early exit is not proof of native startup success.
        # Require the positive marker emitted only after the real left-pane
        # test-owned fixture and canonical startup address are visible.
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        if not g01_startup_evidence_ok(body):
            print("G01_INTEGRATED_STARTUP_MARKER_MISSING", flush=True)
            rc = 1
    if not rc and area == "selection-projection":
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        markers = (
            "PX10_GUI_FILTER_TWO_SELECTED=PASS",
            "PX10_GUI_FILTER_EDITOR_FOCUS=PASS",
            "PX10_GUI_GROUP_TWO_SELECTED=PASS",
            "PX10_GUI_GROUPED_FILE_FOCUSABLE=PASS",
            "PX10_GUI_GROUPED_EDITOR_FOCUS=PASS",
            "PX10_GUI_UNGROUP_TWO_SELECTED=PASS",
            "PX10_GUI_EXCLUDED_NO_GHOST_SELECTION=PASS",
            "PX10_GUI_ORIGINAL_FILE_HASHES_UNCHANGED=PASS",
            "PX10_SELECTION_PROJECTION_GUI_PASS=True",
            "OWNED_WINUI_SHELL_EXIT 0",
            "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True",
            "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
        )
        if not all(marker in body for marker in markers) or (
                "Traceback (most recent call last)" in body):
            print("PX10_OWNED_GUI_MARKERS_MISSING_OR_ERROR", flush=True)
            rc = 1
    if not rc and area == "search-usability":
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        if not sa_search_usability_evidence_ok(body):
            print("SA_REQUIRED_GUI_EVIDENCE_MISSING", flush=True)
            rc = 1
    if not rc and area == "share-menu":
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        if not r06_share_menu_evidence_ok(body):
            print("R06_REQUIRED_OWNED_SHARE_MENU_EVIDENCE_MISSING", flush=True)
            rc = 1
    if not rc and area == "address-candidate-chrome":
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        markers = (
            "SA03_GUI_EMPTY_GUIDANCE_VISIBLE_NONINTERACTIVE=PASS",
            "SA03_GUI_ESCAPE_RESTORES_COMMITTED_PANE=PASS",
            "SA03_GUI_HINT_HIDDEN_FOR_REAL_CANDIDATES=PASS",
            "PX12_GUI_KEYBOARD_CANDIDATE_UP_DOWN=PASS",
            "PX12_GUI_CANDIDATE_FOCUS_EXIT=PASS",
            "PX12_GUI_STALE_CANDIDATE_OFFERED=PASS",
            "PX12_GUI_FAILED_CANDIDATE_COMMITTED_ADDRESS=PASS",
            "PX12_GUI_FAILED_CANDIDATE_PANE_RETAINED=PASS",
            "PX12_GUI_VALID_CANDIDATE_IMMEDIATE_CHROME=PASS",
            "PX12_GUI_VALID_CANDIDATE_NAVIGATED=PASS",
            "PX12_ADDRESS_CANDIDATE_CHROME_GUI_PASS=True",
            "OWNED_WINUI_SHELL_EXIT 0",
            "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True",
            "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
        )
        if not all(marker in body for marker in markers) or (
            "Traceback (most recent call last)" in body
        ):
            print("PX12_REQUIRED_OWNED_GUI_EVIDENCE_MISSING", flush=True)
            rc = 1
    if not rc and area == "address-visual-compare":
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        markers = (
            "PX12_VISUAL_FLY_CANDIDATE_CAPTURE=PASS",
            "PX12_VISUAL_EXPLORER_SAFE_HEADER_CAPTURE=PASS",
            "PX12_VISUAL_FLY_COMMITTED_CAPTURE=PASS",
            "PX12_EXPLORER_ADDRESS_EDIT_ESCAPE=OBSERVED",
            "PX12_EXPLORER_MATCHED_COMPARISON_CAPTURE=PASS",
            "PX12_VISUAL_CAPTURE_HARNESS_FINISHED=True",
            "OWNED_WINUI_SHELL_EXIT 0",
            "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True",
            "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
        )
        if not all(marker in body for marker in markers) or (
            "Traceback (most recent call last)" in body
        ):
            print("PX12_VISUAL_PROOF_MISSING_OR_INVALID", flush=True)
            rc = 1
        else:
            # Emit only bounded synthetic-window PNGs and metadata,
            # never full desktop or personal Explorer history.
            for line in body.splitlines():
                if line.startswith("PX12_VISUAL_METADATA="):
                    print(line[:4000], flush=True)
                if line.startswith("PX12_VISUAL_IMAGE_"):
                    _,_,encoded=line.partition("=")
                    if (len(encoded)>325000 or len(encoded)<250 or
                            any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=" for c in encoded)):
                        print("PX12_VISUAL_IMAGE_ENVELOPE_INVALID", flush=True)
                        rc = 1
                        break
                    print(line,flush=True)
    if not rc and area in ("column-resize","column-resize-right"):
        # A Windows wrapper previously reported exit=0 despite a Python
        # traceback. Require positive, independent owned-GUI evidence.
        body = (LOGS / (tag + "-" + label + ".log")).read_text(
            encoding="utf-8", errors="replace"
        )
        required = (
            "OWNED_DETAIL_COLUMN_RESULT PASS",
            "OWNED_DETAIL_COLUMN_NAME_RESIZE True",
            "OWNED_DETAIL_COLUMN_TYPE_RESIZE True",
            "OWNED_DETAIL_COLUMN_SIZE_RESIZE True",
            "PX10_COLUMN_RAPID_TAIL_COMMITTED=True",
            "OWNED_DETAIL_COLUMN_WINDOW_TAB_RESTORED True",
            "OWNED_DETAIL_COLUMN_EXIT 0",
            "SIX_ORIGINAL_MFC_SETTINGS_IDENTICAL True",
            "OWNED_COLUMN_RESIZE_FIXTURE_REMOVED True",
        )
        if area=="column-resize":
            required+=("L08_NARROW_DETAIL_COLUMNS_FIT True",
                       "L08_WIDE_DETAIL_PREFERENCES_RESTORED True")
        if area=="column-resize-right":
            required+=(
                "L08_OWNED_PANE right",
                "PX10_RIGHT_OPPOSITE_WIDTH_UNCHANGED True",
            )
        lines = set(body.splitlines())
        if not all(marker in lines for marker in required) or (
            "OWNED_DETAIL_COLUMN_RESULT FAIL" in lines or
            "Traceback (most recent call last)" in body
        ):
            print("L08_REQUIRED_GUI_MARKERS_MISSING_OR_ERROR", flush=True)
            rc = 1
    return fail("GUI_ACCEPTANCE_FAILURE", rc) if rc else 0


def run_build(configuration, env, tag):
    # This orchestrator owns normal builds only. The central diagnostic scope
    # calls the explicit build entry point separately.
    if env.get("FLYEXPLORER_R07_OWNED_RUNTIME_BUILD") == "1":
        print("R07_DIAGNOSTIC_BUILD_REQUIRES_EXPLICIT_ENTRY", flush=True)
        return fail("PRODUCT_BUILD_FAILURE", 1)
    rc = execute(
        "build-" + configuration,
        ["cmd", "/c", str(APP / "build.cmd"), configuration],
        240,
        env,
        tag,
    )
    return fail("PRODUCT_BUILD_FAILURE", rc) if rc else 0


def retire_full_intermediates():
    """Drop only ignored, reproducible intermediates after full GUI PASS.

    The Release runtime, setup, source ZIP, failure evidence, and user data
    are never cleanup targets. Explicit .keep and reparse links block an item.
    """
    targets = [ROOT / ".cache", ROOT / "out" / "obj"]
    for milestone in ("m19", "m20", "m21", "m22", "m23"):
        for name in ("obj", "bin"):
            targets.append(TESTS / milestone / name)

    for path in targets:
        if not path.exists() and not path.is_symlink():
            continue
        if not path.is_dir() or path.is_symlink():
            raise RuntimeError(f"unexpected cleanup target: {path}")
        relative = path.relative_to(ROOT).as_posix()
        ignored = subprocess.run(
            ["git", "check-ignore", "-q", "--", relative],
            cwd=ROOT, check=False,
        )
        if ignored.returncode:
            raise RuntimeError(f"refusing nonignored target: {relative}")
        tracked = subprocess.run(
            ["git", "ls-files", "--", relative], cwd=ROOT,
            text=True, capture_output=True, check=False,
        )
        if tracked.returncode or tracked.stdout.strip():
            raise RuntimeError(f"tracked target: {relative}")
        for current, dirs, files in os.walk(path, followlinks=False):
            for filename in [*dirs, *files]:
                candidate = Path(current) / filename
                flags = candidate.lstat()
                if (filename == ".keep" or stat.S_ISLNK(flags.st_mode)
                    or getattr(flags, "st_file_attributes", 0) & 0x400):
                    raise RuntimeError(
                        f"protected file in {relative}: {filename}"
                    )

    for path in targets:
        if path.is_dir():
            shutil.rmtree(path)
            print(f"VALIDATION_RETIRED={path.relative_to(ROOT).as_posix()}",
                  flush=True)
    print("FULL_INTERMEDIATE_RETIREMENT=PASS", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=(
            "fast",
            "source",
            "product-source",
            "harness",
            "infra",
            "build",
            "gui",
            "full",
        ),
    )
    parser.add_argument("--before")
    parser.add_argument("--head")
    parser.add_argument("--area", default="all")
    parser.add_argument(
        "--configuration",
        choices=("Debug", "Release"),
        default="Release",
    )
    parser.add_argument(
        "--include-debug",
        action="store_true",
        help="FINAL-only opt-in for configuration-specific Debug coverage.",
    )
    parser.add_argument(
        "--retain-generated",
        action="store_true",
        help="Explicitly keep generated full-test intermediates for diagnosis.",
    )
    args = parser.parse_args()

    if args.stage not in {"fast", "source", "product-source", "harness", "infra"}:
        assert os.name == "nt", "Build and owned GUI stages require Windows"
    if args.stage == "fast" and (not args.before or not args.head):
        parser.error("fast requires --before and --head")
    if args.stage == "product-source" and args.area not in ("all", *PRODUCT_AREAS):
        parser.error("product-source --area must name a product area or all")
    if args.stage == "gui" and args.area not in GUI_AREAS:
        parser.error("gui --area must name a supported targeted GUI area")

    begin_result(args.stage)
    tag = time.strftime("%Y%m%d-%H%M%S")
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(TESTS)

    if args.stage == "fast":
        return run_fast(args.before, args.head, env, tag)

    if args.stage in {"source", "product-source", "harness", "infra"}:
        if args.stage in {"source", "product-source"}:
            rc = run_contracts(
                "canonical-structure-preflight",
                [STRUCTURE_CONTRACT],
                env,
                tag,
            )
            if rc:
                return fail("STRUCTURE_CONTRACT_FAILURE", rc)

        if args.stage in {"source", "product-source"}:
            areas = PRODUCT_AREAS if args.area == "all" else (args.area,)
            rc = run_contracts(
                "product-source-contracts",
                product_contracts(areas),
                env,
                tag,
            )
            if rc:
                return fail("PRODUCT_SOURCE_CONTRACT_FAILURE", rc)
        if args.stage in {"source", "harness"}:
            rc = run_contracts("harness-contracts", HARNESS_CONTRACTS, env, tag)
            if rc:
                return fail("HARNESS_CONTRACT_FAILURE", rc)
        if args.stage in {"source", "infra"}:
            rc = run_contracts("infra-contracts", INFRA_CONTRACTS, env, tag)
            if rc:
                return fail("INFRA_POLICY_CONTRACT_FAILURE", rc)
        print("SOURCE_CHECKS_COMPLETE=PASS", flush=True)
        return 0

    if args.stage == "build":
        return run_build(args.configuration, env, tag)

    if args.stage == "gui":
        return run_gui(args.area, args.configuration, env, tag)

    configurations = ["Release"]
    if args.include_debug:
        configurations.insert(0, "Debug")
    for configuration in configurations:
        rc = run_build(configuration, env, tag)
        if rc:
            return rc
        rc = run_gui("all", configuration, env, tag)
        if rc:
            return rc
    if args.retain_generated:
        print("FULL_INTERMEDIATE_RETIREMENT=EXPLICITLY_RETAINED", flush=True)
    else:
        try:
            retire_full_intermediates()
        except (OSError, RuntimeError) as error:
            print(f"FULL_INTERMEDIATE_RETIREMENT=FAIL: {error}", flush=True)
            return fail("VALIDATION_CLEANUP_FAILURE", 1)
    print(
        "FULL_CHECKS_COMPLETE=PASS; high-cost installer, High Contrast, "
        "8k/20k large-folder and visual review remain explicit FINAL gates",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
