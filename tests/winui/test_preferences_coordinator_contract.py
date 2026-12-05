"""Preferences coordinator ownership and async persistence contracts."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

R=Path(__file__).resolve().parents[2]
A=R/"app/winui"

def text(name):
    return (A/name).read_text(encoding="utf-8-sig")

class PreferencesCoordinatorContract(unittest.TestCase):
    def test_coordinator_owns_preferences_revision_and_write_serialization(self):
        header=text("preferences_coordinator.h")
        impl=text("preferences_coordinator.cpp")
        window=text("MainWindow.xaml.h")
        main=text("MainWindow.xaml.cpp")
        surface=text("m20_shell.cpp")
        for token in ("Preferences preferences_","writeMutex_","revision_",
                      "setTheme(","setDefaultViewMode(","persist("):
            self.assertIn(token,header)
        self.assertNotIn("Microsoft::UI::Xaml",header)
        self.assertNotIn("DispatcherQueue",header)
        for token in ("std::thread(","std::lock_guard<std::mutex>",
                      "ticket!=revision->load()","fxfile::uisettings::save(snapshot)"):
            self.assertIn(token,impl)
        for forbidden in ("mPreferencesWriteMutex","mPreferencesRevision",
                          "fxfile::uisettings::Preferences mPreferences"):
            self.assertNotIn(forbidden,window)
        self.assertIn("mPreferencesCoordinator.load()",main)
        self.assertIn("mPreferencesCoordinator.current()",main)
        self.assertIn("mPreferencesCoordinator.persist(",surface)
        self.assertIn("mPreferencesCoordinator.setTheme(chosen)",surface)
        self.assertIn("mPreferencesCoordinator.setDefaultViewMode(selection)",surface)
        self.assertNotIn("std::thread(",surface)

    def test_queued_failure_rechecks_revision_on_ui_delivery(self):
        impl=text("preferences_coordinator.cpp")
        delivery=impl.split("post([revision,ticket,failure=std::move(failure)]() mutable {",1)[1].split("});",1)[0]
        self.assertIn("if(ticket==revision->load())failure();",delivery)

    def test_project_registers_coordinator(self):
        project=text("flyExplorer.project-template.xml")
        self.assertIn('ClInclude Include="preferences_coordinator.h"',project)
        self.assertIn('ClCompile Include="preferences_coordinator.cpp"',project)

    def test_owned_theme_gui_expects_current_serialized_schema(self):
        harness=(R/"tests/winui/test_m21_gui.py").read_text(encoding="utf-8")
        writer=(R/"src/base/ui_preferences.cpp").read_text(encoding="utf-8")
        self.assertIn('schema=3\\r\\nlanguage=ko-KR',harness)
        self.assertIn('address-shortcut=0\\r\\nsearch-shortcut=2',harness)
        self.assertIn("text3(pref.theme,pref.defaultViewMode",writer)
        self.assertNotIn('expected=b"schema=2',harness)
        self.assertNotIn('light_expected=b"schema=2',harness)

    def test_shortcut_notice_distinguishes_apply_from_async_persistence(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        main=text("MainWindow.xaml.cpp")
        surface=text("m20_shell.cpp")
        handlers=main[main.index("void MainWindow::OnApplyShortcuts("):
                      main.index("void MainWindow::RefreshWindowTabs()")]
        persist=surface[surface.index("void MainWindow::PersistPreferences()"):
                        surface.index("void MainWindow::UpdateCaptionButtonTheme(")]
        fixture=Path(__file__).with_name("native_shortcut_persistence_notice.cpp")
        with tempfile.TemporaryDirectory(prefix="fly-preferences-notice-") as tmp:
            scratch=Path(tmp)
            (scratch/"shortcut-persistence-notice.inc").write_text(handlers+persist,encoding="utf-8")
            exe=scratch/"probe.exe"
            build=subprocess.run(
                [compiler,"-std=c++20","-I",str(scratch),str(fixture),"-o",str(exe)],
                text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),14)
        update_view=surface.split("void MainWindow::UpdateView(",1)[1]
        self.assertLess(update_view.index("StatusText().Text("),
                        update_view.index("PersistPreferences();"))

    def test_preferences_save_does_not_replace_an_unreadable_profile(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        base=R/"src/base"
        fixture=Path(__file__).with_name("ui_preferences_save_fixture")
        with tempfile.TemporaryDirectory(prefix="fly-preferences-save-") as tmp:
            exe=Path(tmp)/"probe.exe"
            build=subprocess.run(
                [compiler,"-std=c++20","-I",str(fixture),"-I",str(base),
                 str(base/"ui_preferences.cpp"),str(fixture/"probe.cpp"),"-o",str(exe)],
                text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),6)

    def test_startup_read_failure_never_replaces_the_recovered_profile(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        base=R/"src/base"
        fixture=Path(__file__).with_name("ui_preferences_save_fixture")
        with tempfile.TemporaryDirectory(prefix="fly-preferences-startup-") as tmp:
            scratch=Path(tmp)
            coordinator=text("preferences_coordinator.cpp")
            self.assertEqual(coordinator.count("std::thread("),1)
            (scratch/"coordinator.inc").write_text(
                coordinator.replace("std::thread(","FixtureThread("),encoding="utf-8")
            exe=scratch/"probe.exe"
            build=subprocess.run(
                [compiler,"-std=c++20","-I",str(scratch),"-I",str(fixture),"-I",str(base),
                 "-I",str(A),str(base/"ui_preferences.cpp"),str(fixture/"startup.cpp"),
                 "-o",str(exe)],text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
            self.assertEqual(run.stdout.count("PASS "),4)

    def test_private_preferences_store_is_korean_default_atomic_and_legacy_isolated(self):
        body=(R/"src/base/ui_preferences.cpp").read_text(encoding="utf-8-sig")
        header=(R/"src/base/ui_preferences.h").read_text(encoding="utf-8-sig")
        for token in ("flyExplorer","ui-preferences-v1.txt","ko-KR",
                      "GetTempFileNameW","MOVEFILE_WRITE_THROUGH",
                      "MOVEFILE_REPLACE_EXISTING"):
            self.assertIn(token,body+header)
        self.assertNotIn("fxfile\\\\conf",body+header)
        self.assertIn("schema=3", body)
        self.assertIn("schema=2", body)
        self.assertIn("validFocusShortcuts(pref.addressShortcut,pref.searchShortcut)", body)

if __name__=="__main__":
    unittest.main()
