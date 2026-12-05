"""Exercise the production Shell-menu status gate with two overlapping requests."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


class ExternalContextLatestRequest(unittest.TestCase):
    def test_only_latest_accepted_request_may_publish_status(self):
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source = (ROOT / "app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig")
        body = source.split("void MainWindow::ShowExternalWindowsContextMenu(", 1)[1]
        start = body.split(" auto weak=get_weak();\n", 1)[1].split(" StatusText().Text(propertiesOnly?", 1)[0]
        callback = body.split("if(auto ui=weak.get()){", 1)[1].split("const auto& live=", 1)[0]
        program = r'''
#include <cstdint>
#include <iostream>
struct Window {
    bool mClosing=false;
    std::uint64_t mExternalContextRequest=0;
    std::uint64_t accepted(bool ready) {
        if(!ready) return 0;
        [[maybe_unused]] auto request=mExternalContextRequest;
START
        return request;
    }
};
void complete(Window* ui, [[maybe_unused]] std::uint64_t request, int code, int& result) {
CALLBACK
    result=code;
}
int main() {
    Window w;
    int result=0, passed=0;
    auto first=w.accepted(true);
    complete(&w, first, 11, result);
    passed+=result==11;
    w.accepted(false);
    complete(&w, first, 12, result);
    passed+=result==12;
    auto second=w.accepted(true);
    complete(&w, first, 21, result);
    passed+=result==12;
    complete(&w, second, 22, result);
    passed+=result==22;
    complete(&w, first, 69, result);
    passed+=result==22;
    w.mClosing=true;
    complete(&w, second, 0, result);
    passed+=result==22;
    std::cout<<passed<<"/6";
    return passed==6 ? 0 : 1;
}
'''
        if start.strip():
            program = program.replace("[[maybe_unused]] auto request=mExternalContextRequest;", "")
        program = program.replace("START", start).replace("CALLBACK", callback)
        with tempfile.TemporaryDirectory() as temp:
            cpp, exe = Path(temp) / "host.cpp", Path(temp) / "host"
            cpp.write_text(program, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                    str(cpp), "-o", str(exe)], capture_output=True, text=True,
                                   timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_dispatch_carries_request_through_both_queues(self):
        body = (ROOT / "app/winui/m22_transfers.cpp").read_text(encoding="utf-8-sig").split(
            "void MainWindow::ShowExternalWindowsContextMenu(", 1
        )[1].split("void MainWindow::OnExternalWindowsContextMenu(", 1)[0]
        thread = body.split("std::thread([", 1)[1].split("]{", 1)[0]
        dispatch = body.split("dispatch.TryEnqueue([", 1)[1].split("]{", 1)[0]
        self.assertRegex(thread, r",request,")
        self.assertRegex(dispatch, r"request,expectedSelection")
        self.assertLess(body.index("if(!::GetCursorPos"), body.index("++mExternalContextRequest"))
