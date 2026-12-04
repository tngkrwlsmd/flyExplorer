"""SA01/SA02 focused GUI wiring and test-owned safety contract."""
import ast
from types import SimpleNamespace
from unittest.mock import Mock
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "winui"))
from run_checks import sa_search_usability_evidence_ok


def src(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class SearchUsabilityGuiContract(unittest.TestCase):
    def test_gui_sources_parse_and_use_owned_shell_lifecycle(self):
        paths = (
            "tests/winui/test_sa_search_usability_gui.py",
            "tests/winui/test_shell_gui.py",
            "tools/winui/run_checks.py",
        )
        for path in paths:
            with self.subTest(path=path):
                ast.parse(src(path), filename=path)
        shell = src(paths[1])
        self.assertIn('if os.environ.get("FLY_SA_SEARCH_USABILITY_ONLY")=="YES":', shell)
        self.assertIn('from test_sa_search_usability_gui import run as sa_search_probe', shell)
        self.assertIn("expected_pid=p.pid", shell.split("sa_search_probe(", 1)[1].split(")", 1)[0])
        self.assertIn("SA_SEARCH_USABILITY_FOCUSED_GUI_PASS=True", shell)
        self.assertIn("OWNED_SYNTHETIC_FIXTURE_REMOVED", shell)
        self.assertIn("LEGACY_USER_PROFILE_SENTINEL_UNCHANGED", shell)

    def test_sa01_sa02_real_controls_and_focused_oracle(self):
        gui = src("tests/winui/test_sa_search_usability_gui.py")
        for label in (
            "SearchPanelButton", "SearchModeBox", "SearchModeGuidanceText",
            "SearchRegexBox", "SearchCaseBox", "SearchContentBox",
            "SearchTargetBox", "SearchMatches", "SearchResultsSizeButton",
            "SearchCountText", "SearchLocateButton",
        ):
            with self.subTest(label=label):
                self.assertIn(label, gui)
        self.assertIn("left.is_relative_to(owned)", gui)
        self.assertIn('owned_element("SearchRunButton").iface_invoke.Invoke()', gui)
        self.assertIn('select_mode("Windows 검색 인덱스")', gui)
        self.assertIn('select_mode("직접 탐색 (기존)")', gui)
        self.assertIn('label.iface_invoke.Invoke()', gui)
        self.assertIn("baseline + 55", gui)
        self.assertIn("검색 결과 1개", gui)
        self.assertIn("len(results()) == 1", gui)
        # A compact 960x519 owned window clips the SearchPanel's results.
        # Demand real ScrollPattern movement, not relaxed result assertions.
        self.assertIn('scroll.CurrentVerticallyScrollable', gui)
        self.assertIn('scroll.SetScrollPercent(-1, percent)', gui)
        self.assertIn('scroll_to("SearchMatches")', gui)
        self.assertIn('scroll_to("SearchCountText")', gui)
        self.assertIn('"검색 완료" in element("StatusText").window_text()', gui)
        self.assertIn('assert "검색 결과 1개" in count_text', gui)
        self.assertNotIn("indexer.exe", gui)
        self.assertNotIn("os.system(", gui)

    def test_foreground_is_not_needed_for_process_bound_uia(self):
        from test_sa_search_usability_gui import _owned, _select_combo_item

        pid = 41
        window = SimpleNamespace(element_info=SimpleNamespace(process_id=pid))
        self.assertIs(window, _owned(window, pid))
        choice = SimpleNamespace(
            element_info=SimpleNamespace(process_id=pid, name="Expected"),
            iface_selection_item=SimpleNamespace(Select=Mock()),
        )
        choice.click_input = Mock(side_effect=AssertionError("no physical input"))
        combo = SimpleNamespace(
            element_info=SimpleNamespace(process_id=pid),
            iface_expand_collapse=SimpleNamespace(
                Expand=Mock(), Collapse=Mock(), CurrentExpandCollapseState=1,
            ),
            descendants=Mock(return_value=[choice]),
        )
        _select_combo_item(combo, pid, "Expected", lambda check, *_: check())
        choice.iface_selection_item.Select.assert_called_once_with()
        choice.click_input.assert_not_called()
        combo.iface_expand_collapse.Collapse.assert_called_once_with()

        choice.iface_selection_item.Select.reset_mock()
        choice.element_info.process_id = 42
        with self.assertRaisesRegex(AssertionError, "not owned"):
            _select_combo_item(combo, pid, "Expected", lambda check, *_: check())
        choice.iface_selection_item.Select.assert_not_called()
        with self.assertRaisesRegex(AssertionError, "not owned"):
            _owned(window, 42)


    def test_owned_scroll_waits_for_its_layout_before_probing_next_position(self):
        from test_sa_search_usability_gui import _scroll_to_owned

        pid=41
        frame={"requested":0,"current":0}
        def set_percent(horizontal,percent):
            self.assertEqual(horizontal,-1)
            frame["requested"]=percent

        scroll=SimpleNamespace(SetScrollPercent=Mock(side_effect=set_percent))
        control=SimpleNamespace(element_info=SimpleNamespace(process_id=pid))
        def element(name):
            self.assertEqual(name,"SearchLocateButton")
            return SimpleNamespace(
                exists=lambda **kw: frame["current"]==100,
                is_visible=lambda: frame["current"]==100,
                wrapper_object=lambda: control)
        def eventually(check, message, _timeout):
            for _ in range(24):
                result=check()
                if result:
                    return result
                frame["current"]=frame["requested"]
            raise AssertionError(message)

        args=("SearchLocateButton",element,scroll,pid,eventually)
        self.assertIs(_scroll_to_owned(*args),control)
        scroll.SetScrollPercent.assert_called_once_with(-1,100)
        control.element_info.process_id=42
        with self.assertRaisesRegex(AssertionError,"not owned"):
            _scroll_to_owned(*args)


    def test_height_probe_rejects_a_clipped_owned_list(self):
        from test_sa_search_usability_gui import _scroll_to_owned

        pid=41
        panel_rect=SimpleNamespace(top=20,bottom=220)
        bounds=SimpleNamespace(top=125,bottom=270)
        control=SimpleNamespace(element_info=SimpleNamespace(process_id=pid),
                                rectangle=lambda: bounds)
        def set_percent(_horizontal, _vertical):
            bounds.top,bounds.bottom=30,190
        scroll=SimpleNamespace(SetScrollPercent=Mock(side_effect=set_percent))
        peer=SimpleNamespace(exists=lambda **_: True,is_visible=lambda: True,
                             wrapper_object=lambda: control)
        def eventually(probe,label,_):
            for i in range(12):
                result=probe()
                if result:
                    return result
            raise AssertionError(label)
        result=_scroll_to_owned("SearchMatches",lambda _: peer,scroll,pid,eventually,
                                vertical_viewport=lambda: panel_rect)
        self.assertIs(result,control)
        self.assertEqual(result.rectangle().bottom-result.rectangle().top,160)
        scroll.SetScrollPercent.assert_called_once_with(-1,100)
        bounds.top,bounds.bottom=125,270
        scroll.SetScrollPercent.side_effect=None
        with self.assertRaisesRegex(AssertionError,"unreachable"):
            _scroll_to_owned("SearchMatches",lambda _: peer,scroll,pid,eventually,
                             vertical_viewport=lambda: panel_rect)

    def test_search_only_does_not_use_global_input(self):
        gui = ast.parse(src("tests/winui/test_sa_search_usability_gui.py"))
        forbidden = {"focus", "set_focus", "click_input", "type_keys",
                     "send_keys", "click", "select", "collapse", "expand"}
        names = {node.func.attr if isinstance(node.func, ast.Attribute)
                 else node.func.id for node in ast.walk(gui)
                 if isinstance(node, ast.Call)
                 and isinstance(node.func, (ast.Attribute, ast.Name))}
        self.assertFalse(forbidden & names)

    def test_dispatch_requires_independent_success_evidence(self):
        runner = src("tools/winui/run_checks.py")
        self.assertIn('"search-usability",', runner)
        self.assertIn('if area == "search-usability":', runner)
        self.assertIn('gui_env["FLY_SA_SEARCH_USABILITY_ONLY"] = "YES"', runner)
        self.assertIn('if not rc and area == "search-usability":', runner)
        for marker in (
            "SA01_GUI_DIRECT_GUIDANCE=PASS",
            "SA01_GUI_INDEXED_LIMITS_BEFORE_SUBMIT=PASS",
            "SA01_GUI_UNSUPPORTED_OPTIONS_LIVE=PASS",
            "SA01_GUI_MODE_RESTORE_WITHOUT_SEARCH=PASS",
            "SA02_GUI_EXPANDED_PRESERVED_RESULT=PASS",
            "SA02_GUI_COLLAPSED_PRESERVED_SELECTION=PASS",
            "SA_SEARCH_USABILITY_FOCUSED_GUI_PASS=True",
            "OWNED_WINUI_SHELL_EXIT 0",
            "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True",
            "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
        ):
            self.assertIn(marker, runner)
            self.assertIn(marker, src("tests/winui/test_sa_search_usability_gui.py") +
                          src("tests/winui/test_shell_gui.py") if marker.startswith("SA")
                          else runner)
        self.assertIn("def sa_search_usability_evidence_ok(body: str) -> bool:", runner)
        self.assertIn("if not sa_search_usability_evidence_ok(body):", runner)
        self.assertIn("LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT ", runner)
        self.assertIn("ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL True", runner)


    def test_replays_real_20261103_gui_proof_without_loosening_evidence(self):
        # Exact bounded markers observed in archived owned GUI #41628765731.
        # No screenshots, private paths or user-profile bytes are embedded.
        observed = (
            "REAL_WINUI_SHELL_CONTROLS 12 DUAL_PANES_AND_TABS=True",
            "ACTUAL_CPP_NATIVE_CORE_NULL_CONTRACT_LINKED True",
            "REAL_FILE_LIST_IN_LEFT_PANE True",
            "SA01_GUI_DIRECT_GUIDANCE=PASS",
            "SA02_GUI_EXPANDED_PRESERVED_RESULT=PASS",
            "SA02_GUI_COLLAPSED_PRESERVED_SELECTION=PASS",
            "SA01_GUI_INDEXED_LIMITS_BEFORE_SUBMIT=PASS",
            "SA01_GUI_UNSUPPORTED_OPTIONS_LIVE=PASS",
            "SA01_GUI_MODE_RESTORE_WITHOUT_SEARCH=PASS",
            "SA_SEARCH_USABILITY_FOCUSED_GUI_PASS=True",
            "OWNED_WINUI_SHELL_EXIT 0",
            "LEGACY_USER_PROFILE_SENTINEL_UNCHANGED True PRESENT 6",
            "ORIGINAL_SIX_USER_CONFIG_SHA256_IDENTICAL True",
            "OWNED_SYNTHETIC_FIXTURE_REMOVED True",
        )
        body = "\n".join(observed) + "\n"
        self.assertTrue(sa_search_usability_evidence_ok(body))
        for line in observed[3:]:
            with self.subTest(missing=line):
                self.assertFalse(sa_search_usability_evidence_ok(
                    body.replace(line + "\n", "", 1)))
        self.assertFalse(sa_search_usability_evidence_ok(
            body.replace("PRESENT 6", "PRESENT not-a-count")))
        self.assertFalse(sa_search_usability_evidence_ok(
            body.replace("PRESENT 6", "")))
        self.assertFalse(sa_search_usability_evidence_ok(
            body + "Traceback (most recent call last)\n"))


if __name__ == "__main__":
    unittest.main()
