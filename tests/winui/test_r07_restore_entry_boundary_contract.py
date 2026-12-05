"""R07/B20: 복원 조합은 명시적 폴더 메뉴와 소유 검증 경계만 사용할 수 있다.

이 검사는 소스 연결 범위만 확인한다. WinUI 런타임·실제 파일 복원을 실행하지 않는다.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
HEADER = ROOT / "app/winui/MainWindow.xaml.h"
SOURCE = ROOT / "app/winui/m21_commands.cpp"
XAML = ROOT / "app/winui/MainWindow.xaml"
NAME = "StartPendingRenameRestoreForCurrentOwner"


class RestoreEntryBoundaryContract(unittest.TestCase):
    def test_composition_is_private_and_not_a_xaml_event(self):
        header = HEADER.read_text(encoding="utf-8-sig")
        declaration = header.index(NAME + "(")
        self.assertLess(header.rfind("private:", 0, declaration), declaration)
        self.assertNotIn("public:", header[header.rfind("private:", 0, declaration):declaration])
        self.assertNotIn(NAME, XAML.read_text(encoding="utf-8-sig"))

    def test_composition_has_one_explicit_user_command_call_site(self):
        source = SOURCE.read_text(encoding="utf-8-sig")
        calls = [match.start() for match in re.finditer(r"\b" + NAME + r"\s*\(", source)]
        definition = source.index("MainWindow::" + NAME + "(") + len("MainWindow::")
        self.assertEqual(calls.count(definition), 1)
        explicit = source.index("StartPendingRenameRestoreForCurrentOwner(live,expectedTicket)")
        self.assertEqual(calls.count(explicit), 1)
        user_start = source.index("void MainWindow::UndoLastFileRename(")
        user_end = source.index("void MainWindow::OnCreateFolder(", user_start)
        self.assertLess(user_start, explicit)
        self.assertLess(explicit, user_end)
        guarded_calls = [call for call in calls if call != definition and call != explicit]
        # Immediate and deferred restore are both owned-runtime probes.
        self.assertEqual(len(guarded_calls), 2)
        for call in guarded_calls:
            guard = source.rfind("#if defined(FLYEXPLORER_R07_OWNED_RUNTIME_TEST)", 0, call)
            self.assertGreater(guard, 0)
            branch_end = re.search(r"(?m)^#(?:else|elif|endif)\b", source[guard:])
            self.assertIsNotNone(branch_end)
            self.assertLess(call, guard + branch_end.start())
        body = source.split("MainWindow::" + NAME + "(", 1)[1].split(
            "bool MainWindow::RestoreCompletionContextCurrent(", 1
        )[0]
        self.assertIn("mFileOperations.takeRenameRestoreCandidate(liveContext,expectedTicket)", body)
        self.assertIn("mFileOperations.startTakenRenameRestoreAsync(", body)
        self.assertLess(
            body.index("takeRenameRestoreCandidate(liveContext,expectedTicket)"),
            body.index("startTakenRenameRestoreAsync("),
        )
        self.assertIn("std::move(*taken)", body)
        self.assertNotIn("Ctrl+Z", source)
        self.assertNotIn("OnRedo", source)


if __name__ == "__main__":
    unittest.main()
