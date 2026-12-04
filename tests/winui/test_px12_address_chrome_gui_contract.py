"""Bounded PX12 GUI acceptance must have positive real-Shell markers."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
def source(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class Px12GuiChromeContract(unittest.TestCase):
    def test_dedicated_scoped_owned_shell_path(self):
        s = source("tests/winui/test_shell_gui.py")
        runner = source("tools/winui/run_checks.py")
        self.assertIn('FLY_PX12_ADDRESS_CHROME_ONLY', s)
        self.assertIn('from test_px12_address_chrome_gui import run', s)
        self.assertIn('PX12_ADDRESS_CANDIDATE_CHROME_GUI_PASS=True', s)
        self.assertIn('"address-candidate-chrome"', runner)
        self.assertIn('PX12_REQUIRED_OWNED_GUI_EVIDENCE_MISSING', runner)
        self.assertIn('OWNED_SYNTHETIC_FIXTURE_REMOVED True', runner)
    def test_real_candidate_and_failed_navigation_oracle(self):
        s = source("tests/winui/test_px12_address_chrome_gui.py")
        for fragment in ('stale.rmdir()', 'candidate(stale) is not None',
                         'item.iface_invoke.Invoke()', 'assert committed(left)',
                         '기존 폴더는 유지됩니다', 'PX12_GUI_VALID_CANDIDATE_NAVIGATED=PASS',
                         'PX12_GUI_FAILED_CANDIDATE_PANE_RETAINED=PASS',
                         'PX12_GUI_VALID_CANDIDATE_IMMEDIATE_CHROME=PASS',
                         'PX12_GUI_KEYBOARD_CANDIDATE_UP_DOWN=PASS',
                         'PX12_GUI_CANDIDATE_FOCUS_EXIT=PASS',
                         'outside.wrapper_object().element_info.process_id == pid',
                         'candidate(first).has_keyboard_focus()',
                         'candidate(second).has_keyboard_focus()'):
            self.assertIn(fragment, s)
        for banned in ('ImageGrab', 'SetFileAttributesW', 'net share',
                       'shutil.rmtree', 'os.system('):
            self.assertNotIn(banned, s)


    def test_stale_candidate_does_not_mutate_a_watched_parent(self):
        s = source("tests/winui/test_px12_address_chrome_gui.py")
        fixture = source("tests/winui/test_shell_gui.py")
        self.assertIn('(inner/"PX12CachedVanishing").mkdir()', fixture)
        deletion = s.split('stale = left / "Nested" / "PX12CachedVanishing"', 1)[1]
        before = s.split('    stale = left / "Nested"', 1)[0]
        self.assertIn('len(left_tabs()) == 2', before)
        self.assertIn('committed(cache_folder)', before)
        self.assertIn('committed(left) and has_row("readme.txt")', before)
        self.assertIn('left_tabs()[0].iface_selection_item.CurrentIsSelected', before)
        self.assertLess(deletion.index('offer('), deletion.index('stale.rmdir()'))
        self.assertLess(deletion.index('stale.rmdir()'), deletion.index('invoke_candidate(stale)'))
        self.assertLess(deletion.index('invoke_candidate(stale)'), deletion.index('기존 폴더는 유지됩니다'))
        self.assertIn('open(entry.second.path.c_str(),false,kFilesAndFolders)',
                      source("src/base/directory_watcher.cpp"))

if __name__ == "__main__":
    unittest.main()
