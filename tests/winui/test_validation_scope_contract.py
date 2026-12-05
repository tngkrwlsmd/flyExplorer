from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "tools/winui/resolve_validation_scope.py"
SPEC = spec_from_file_location("resolve_validation_scope", MODULE_PATH)
assert SPEC and SPEC.loader
SCOPE = module_from_spec(SPEC)
SPEC.loader.exec_module(SCOPE)


class ValidationScopeContractTests(unittest.TestCase):
    def classify(self, paths):
        return SCOPE.classify(paths, "fix: change behavior")[0]

    def areas(self, paths):
        return SCOPE.affected_areas(paths)

    def test_metadata_and_contracts_remain_source_only(self):
        self.assertEqual(
            "source",
            self.classify([
                "AGENTS.md",
                "docs/development/AGENT_EFFICIENCY.md",
                "tests/winui/test_arch_contract.py",
                "docs/operations/windows-runner-retirement.md",
            ]),
        )

    def test_product_and_build_paths_require_one_release_build_scope(self):
        for path in (
            "src/base/model.cpp",
            "packaging/package.py",
            "build.bat",
            "app/winui/MainWindow.xaml.cpp",
            "app/winui/MainWindow.xaml",
        ):
            self.assertEqual("release", self.classify([path]), path)

    def test_search_session_shell_and_file_operation_changes_are_narrow(self):
        self.assertEqual(
            {"search"},
            self.areas(["app/winui/search_controller.cpp"]),
        )
        self.assertEqual(
            {"session"},
            self.areas(["app/winui/session_coordinator.cpp"]),
        )
        self.assertEqual(
            {"shell"},
            self.areas(["app/winui/shell_navigation_controller.cpp"]),
        )
        self.assertEqual(
            {"file-operations"},
            self.areas(["src/base/shell_transfer_core.cpp"]),
        )

    def test_packaging_accessibility_large_folder_and_settings_are_narrow(self):
        self.assertEqual({"packaging"}, self.areas(["packaging/package.py"]))
        self.assertEqual(
            {"accessibility"},
            self.areas(["tests/winui/test_high_contrast_contract.py"]),
        )
        self.assertEqual(
            {"large-folder"},
            self.areas(["tests/winui/test_large_folder_streaming_contract.py"]),
        )
        self.assertEqual(
            {"identity-settings"},
            self.areas(["src/base/ui_preferences.cpp"]),
        )

    def test_recent_history_and_file_open_contracts_follow_both_call_sites(self):
        with patch.object(sys, "path", [str(MODULE_PATH.parent), *sys.path]):
            import run_checks
        contracts = [
            "tests/winui/test_file_open_association_contract.py",
            "tests/winui/test_recent_activity_contract.py",
            "tests/winui/test_home_overview_contract.py",
        ]
        for path in (
            "app/winui/MainWindow.xaml.cpp",
            "app/winui/m19_features.cpp",
            "app/winui/m22_transfers.cpp",
            "app/winui/recent_activity_controller.h",
            "app/winui/file_open_controller.h",
            *contracts,
        ):
            with self.subTest(path=path):
                selected = run_checks.product_contracts(self.areas([path]))
                for contract in contracts:
                    self.assertEqual(selected.count(contract), 1)
                self.assertEqual(self.classify([path]),
                                 "source" if path in contracts else "release")
        selected = run_checks.product_contracts({"core", "file-operations"})
        for contract in contracts:
            self.assertEqual(selected.count(contract), 1)

    def test_restore_and_watcher_contracts_are_registered_in_their_product_areas(self):
        with patch.object(sys, "path", [str(MODULE_PATH.parent), *sys.path]):
            import run_checks
        restore = [("tests/winui/" + path.name) for path in
                   sorted((ROOT / "tests/winui").glob("test_r07_*_contract.py"))]
        self.assertIn("tests/winui/test_r07_restore_entry_boundary_contract.py", restore)
        for contract in restore:
            with self.subTest(contract=contract):
                self.assertEqual(self.classify([contract]), "source")
                self.assertEqual(self.areas([contract]), {"file-operations"})
                self.assertEqual(run_checks.product_contracts({"file-operations"}).count(contract), 1)
        watcher = "tests/winui/test_directory_watch_refresh_contract.py"
        for path in (watcher, "tests/winui/native_hidden_pane_watch.cpp",
                     "app/winui/shell_navigation_controller.cpp"):
            with self.subTest(path=path):
                self.assertEqual(self.areas([path]), {"shell"})
        self.assertEqual(run_checks.product_contracts({"shell"}).count(watcher), 1)

    def test_transfer_cancel_contracts_run_with_file_operations(self):
        with patch.object(sys, "path", [str(MODULE_PATH.parent), *sys.path]):
            import run_checks
        for contract in ("tests/winui/test_staged_copy_cancel_contract.py",
                         "tests/winui/test_transfer_completion_cancel_contract.py"):
            with self.subTest(contract=contract):
                self.assertEqual(self.classify([contract]), "source")
                self.assertEqual(self.areas([contract]), {"file-operations"})
                self.assertEqual(run_checks.product_contracts({"file-operations"}).count(contract), 1)

    def test_private_profile_preservation_follows_both_stores(self):
        with patch.object(sys, "path", [str(MODULE_PATH.parent), *sys.path]):
            import run_checks
        contract = "tests/winui/test_rule_store_profile_preservation.py"
        for path, expected in (
            ("src/base/filter_rule_store.cpp", {"search"}),
            ("src/base/bookmark_store.cpp", {"identity-settings"}),
            (contract, {"search", "identity-settings"}),
        ):
            with self.subTest(path=path):
                self.assertEqual(self.areas([path]), expected)
                self.assertEqual(run_checks.product_contracts(expected).count(contract), 1)

    def test_unknown_base_source_fails_conservatively_to_all_product_areas(self):
        self.assertEqual(
            set(SCOPE.PRODUCT_AREAS),
            self.areas(["src/base/new_cross_cutting_model.cpp"]),
        )

    def test_infra_only_change_does_not_expand_to_product_contracts(self):
        paths = [
            "tools/winui/resolve_validation_scope.py",
            "tools/winui/validate_remote_request.py",
        ]
        self.assertEqual(set(), self.areas(paths))
        self.assertEqual({"infra"}, SCOPE.change_families(paths))

    def test_gui_harness_is_harness_family_without_product_expansion(self):
        paths = ["tests/winui/test_shell_gui.py"]
        self.assertEqual(set(), self.areas(paths))
        self.assertEqual({"harness"}, SCOPE.change_families(paths))


if __name__ == "__main__":
    unittest.main()
