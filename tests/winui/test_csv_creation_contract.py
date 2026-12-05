"""B27 CSV: accessible commands, anchored naming, and the native suffix policy."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "app/winui"


def read(path):
    return (ROOT / path).read_text(encoding="utf-8-sig")


class CsvCreationContract(unittest.TestCase):
    def test_edit_and_commit_use_the_existing_command_ownership(self):
        entries = ET.parse(APP / "FileToolbar.xaml").iter()
        menu = next(n for n in entries if n.get("Click") == "OnNewCsvFileMenu")
        self.assertEqual(menu.get("Text"), "CSV 문서 (.csv)")
        self.assertEqual(menu.get("AutomationProperties.Name"), "현재 폴더에 빈 CSV 문서 만들기")
        bar = read("app/winui/FileToolbar.xaml.cpp")
        self.assertIn("OnNewCsvFileMenu(IInspectable const&,RoutedEventArgs const&){if(action_)action_(25);}", bar)
        self.assertIn("pendingNameAction_==5?24:", bar)
        self.assertIn("||action==5)&&dot", bar)
        window = read("app/winui/MainWindow.xaml.cpp")
        for action, invoke in ((24, "ExecuteFileCommand"), (25, "BeginFileNameCommand")):
            command = window.split(f"else if(command=={action})", 1)[1].split("else if", 1)[0]
            self.assertIn(f"{invoke}(\n                    fxfile::filecommand::Kind::CreateCsvFile)", command)
        edit = read("app/winui/m21_commands.cpp")
        self.assertIn('initial=L"새 CSV 문서.csv";', edit)
        self.assertIn('request.name=L"새 CSV 문서.csv";', edit)
        self.assertIn("Kind::CreateCsvFile?5:", edit)
        self.assertIn('L"새 CSV 문서를 만들었습니다."', edit)
        checks = ["sameScope(editContext,liveContext)", "validCsvDocumentLeaf(request.name)"]
        for check in checks:
            self.assertLess(edit.index(check), edit.index("mFileOperations.startFileCommand("))
        background = read("app/winui/m22_transfers.cpp").split(
            'make(L"CSV 문서 (.csv)"', 1)[1].split("menu.Items().Append(create)", 1)[0]
        for guard in ("localFolder", "*focusNameEditAfterClose=true;", "BeginFileNameCommand(fxfile::filecommand::Kind::CreateCsvFile)"):
            self.assertIn(guard, background)

    def test_csv_uses_only_the_existing_empty_no_overwrite_branch(self):
        core = read("src/base/file_command_core.cpp")
        branch = core.split("task.kind==Kind::CreateCsvFile){", 1)[1].split(
            "if(task.kind==Kind::CreateShortcut){", 1)[0]
        for token in ("validCsvDocumentLeaf(task.name)", "target.c_str()", "CREATE_NEW",
                      "FILE_ATTRIBUTE_REPARSE_POINT", "drive!=DRIVE_FIXED&&drive!=DRIVE_REMOVABLE"):
            self.assertIn(token, branch)
        for forbidden in ("CREATE_ALWAYS", "OPEN_ALWAYS", "WriteFile(", "DeleteFileW("):
            self.assertNotIn(forbidden, branch)
        fixture = read("tests/winui/m21/m21_native_fixture.cpp")
        for marker in ("create_empty_unicode_csv_uppercase_extension", "csv_never_overwrites_existing",
                       "csv_rejects_unsafe_or_other_suffix_names", "csv_rejects_virtual_parent"):
            self.assertIn(marker, fixture)

    def test_production_csv_filename_validator_on_host(self):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            self.skipTest("C++ host compiler not available")
        core = read("src/base/file_command_core.cpp")
        validator = core[core.index("bool validLeaf("):core.index("bool validShortcutLeaf(")]
        harness = r'''
#include <array>
#include <cwctype>
#include <string>
constexpr int CSTR_EQUAL=2, TRUE=1;
int CompareStringOrdinal(const wchar_t* left,int ln,const wchar_t* right,int rn,int ignore){
    if(ln!=rn)return 1;
    for(int i=0;i<ln;++i)
        if((ignore?std::towupper(left[i]):left[i])!=(ignore?std::towupper(right[i]):right[i]))return 1;
    return CSTR_EQUAL;
}
''' + validator + r'''
int main(){
    for(auto name:{L"표.csv",L"table.CSV",L"a.b.CsV",L"notes.final.csv"})
        if(!validCsvDocumentLeaf(name))return 1;
    for(auto name:{L".csv",L"report.txt",L"../escape.csv",L"../name.csv",
                  L"sub\\name.csv",L"CON.csv",L"CONIN$.CSV",L"COM\u00B3.csv",
                  L"name.csv ",L"name.csv.",L"name.csv.exe",L"report.csv:ads"})
        if(validCsvDocumentLeaf(name))return 2;
    if(validCsvDocumentLeaf(std::wstring(237,L'x')+L".csv"))return 3;
    return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-csv-name-") as scratch:
            path = Path(scratch) / "probe.cpp"
            exe = path.with_suffix("")
            path.write_text(harness, encoding="utf-8")
            build = subprocess.run([cc, "-std=c++17", str(path), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=35)
            self.assertEqual(build.returncode, 0, build.stderr)
            outcome = subprocess.run([str(exe)], capture_output=True, timeout=5)
            self.assertEqual(outcome.returncode, 0)


if __name__ == "__main__":
    unittest.main()
