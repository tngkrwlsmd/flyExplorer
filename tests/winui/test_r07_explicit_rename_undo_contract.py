"""B20: explicit single-rename Undo; no native filesystem mutation in this host test."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


def source(name):
    return (ROOT / name).read_text(encoding="utf-8-sig")


class ExplicitRenameUndo(unittest.TestCase):
    def test_native_controller_ticket_gate_is_read_only_then_consumes_exactly_once(self):
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        body = source("app/winui/file_operation_controller.cpp").split(
            "std::uint64_t FileOperationController::currentRenameRestoreTicket(", 1
        )[1].split(
            "FileOperationController::RestoreOutcomeClass", 1
        )[0]
        program = r'''
#include <cassert>
#include <cstdint>
#include <mutex>
#include <optional>
#include <utility>

struct FileOperationController{
    struct Context{int value;};
    struct RenameRestoreCandidate{std::uint64_t ticket;Context context;};
    struct State{
        std::mutex mutex;
        std::uint64_t epoch=17;
        bool closing=false,busy=false,pending=false;
        std::optional<RenameRestoreCandidate> renameCandidate={{17,{1}}};
        std::optional<RenameRestoreCandidate> pendingRestoreCheck{};
    };
    static bool sameContext(Context a,Context b){return a.value==b.value;}
    State storage;
    State* state_=&storage;
    std::uint64_t currentRenameRestoreTicket(Context const&) const noexcept;
    std::optional<RenameRestoreCandidate> takeRenameRestoreCandidate(Context const&,std::uint64_t);
};

std::uint64_t FileOperationController::currentRenameRestoreTicket(
''' + body + r'''
int main(){
    FileOperationController ctrl;
    assert(ctrl.currentRenameRestoreTicket({1})==17);
    assert(ctrl.currentRenameRestoreTicket({2})==0);
    assert(ctrl.currentRenameRestoreTicket({1})==17);
    // An old menu item is not allowed to consume an otherwise valid new receipt.
    assert(!ctrl.takeRenameRestoreCandidate({1},16));
    assert(ctrl.currentRenameRestoreTicket({1})==17);
    ctrl.storage.busy=true;
    assert(!ctrl.takeRenameRestoreCandidate({1},17));
    assert(ctrl.currentRenameRestoreTicket({1})==0);
    ctrl.storage.busy=false;
    ctrl.storage.pending=true;
    assert(!ctrl.takeRenameRestoreCandidate({1},17));
    assert(ctrl.currentRenameRestoreTicket({1})==0);
    ctrl.storage.pending=false;
    assert(ctrl.takeRenameRestoreCandidate({1},17)->ticket==17);
    assert(ctrl.currentRenameRestoreTicket({1})==0);
    assert(!ctrl.takeRenameRestoreCandidate({1},17));
    assert(ctrl.storage.pendingRestoreCheck->ticket==17);
    ctrl.storage.renameCandidate.emplace(FileOperationController::RenameRestoreCandidate{19,{2}});
    ctrl.storage.epoch=19;
    assert(ctrl.currentRenameRestoreTicket({2})==19);
    assert(!ctrl.takeRenameRestoreCandidate({1},19)); // wrong owner retires it
    assert(ctrl.currentRenameRestoreTicket({2})==0);
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-rename-undo-") as temp:
            cpp, exe = Path(temp) / "host.cpp", Path(temp) / "host"
            cpp.write_text(program, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                    str(cpp), "-o", str(exe)], capture_output=True, text=True,
                                   timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_timer_release_survives_a_dropped_restore_completion(self):
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        start = source("app/winui/m21_commands.cpp").split(
            "void MainWindow::UndoLastFileRename(", 1
        )[1].split("void MainWindow::OnCreateFolder(", 1)[0]
        tick = start.split("timer.Tick(", 1)[1].split("  mUserRenameRestoreTimer=timer;", 1)[0]
        program = r'''
#include <cassert>
#include <cstddef>
struct Timer{
    mutable bool stopped=false;
    int id;
    bool operator==(Timer const& other)const{return id==other.id;}
    void Stop() const {stopped=true;}
    Timer& operator=(std::nullptr_t){id=0;return *this;}
};
struct Operations{
    bool running=true;
    unsigned pending=0;
    bool busy(){return running;}
    unsigned pendingConfirmationToken(){return pending;}
};
struct Window{
    Timer mUserRenameRestoreTimer{false,1};
    bool mClosing=false;
    Operations mFileOperations;
    int enables=0;
    void SetFileButtonsBusy(bool busy,bool cancellable){
        assert(!busy&&!cancellable);
        ++enables;
    }
};
struct Weak{Window* win;Window* get()const{return win;}};
template<class Callback>auto make(Callback f){return f;}
int main(){
    Window window;
    Weak weak{&window};
    auto tick=make(''' + tick + r'''
    Timer old{false,2};tick(old,0);
    assert(!old.stopped&&window.enables==0);
    Timer active{false,1};tick(active,0);
    assert(!active.stopped&&window.enables==0);
    window.mFileOperations.running=false;
    window.mFileOperations.pending=23;
    tick(active,0);
    assert(!active.stopped&&window.enables==0);
    window.mFileOperations.pending=0;
    // No normal completion callback delivered. The idle poll alone must heal.
    tick(active,0);
    assert(active.stopped&&window.enables==1&&window.mUserRenameRestoreTimer.id==0);
    tick(active,0);
    assert(window.enables==1);
    window.mUserRenameRestoreTimer.id=1;
    window.mClosing=true;
    tick(active,0);
    assert(window.enables==1&&window.mUserRenameRestoreTimer.id==0);
}
'''
        with tempfile.TemporaryDirectory(prefix="fly-rename-undo-idle-") as temp:
            cpp, exe = Path(temp) / "timer.cpp", Path(temp) / "timer"
            cpp.write_text(program, encoding="utf-8")
            build = subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                                    str(cpp), "-o", str(exe)], capture_output=True, text=True,
                                   timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            result = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_background_menu_captures_exact_candidate_not_keyboard_or_reload(self):
        transfer = source("app/winui/m22_transfers.cpp")
        menu = transfer.split("const auto renameTicket=", 1)[1].split(
            "MenuFlyoutSubItem create;", 1
        )[0]
        self.assertIn("mFileOperations.currentRenameRestoreTicket(FileOperationContext(side))", menu)
        self.assertIn("if(renameTicket)", menu)
        self.assertIn("[side,renameTicket]", menu)
        self.assertIn("ui.UndoLastFileRename(side,renameTicket);", menu)
        screen = source("app/winui/MainWindow.xaml.cpp")
        self.assertNotIn("UndoLastFileRename(", screen)
        self.assertNotIn("UndoLastFileRename(", source("app/winui/MainWindow.xaml"))
        self.assertEqual(transfer.count("UndoLastFileRename("), 1)

    def test_owner_guard_idle_timer_and_refresh_are_separate(self):
        commands = source("app/winui/m21_commands.cpp")
        start = commands.split("void MainWindow::UndoLastFileRename(", 1)[1].split(
            "void MainWindow::OnCreateFolder(", 1
        )[0]
        self.assertIn("RestoreCompletionContextCurrent(live)", start)
        self.assertIn("currentRenameRestoreTicket(live)!=expectedTicket", start)
        self.assertIn("mPendingNameEdit", start)
        self.assertLess(start.index("timer.Start();"), start.index("StartPendingRenameRestoreForCurrentOwner"))
        self.assertIn("ui->mFileOperations.busy()||", start)
        self.assertIn("ui->mFileOperations.pendingConfirmationToken()))return;", start)
        self.assertIn("ui->SetFileButtonsBusy(false,false)", start)
        complete = commands.split("void MainWindow::OnRenameRestoreCompleted(", 1)[1].split(
            "void MainWindow::UndoLastFileRename(", 1
        )[0]
        block = complete.split("if(completion.ticket==mUserRenameRestoreTicket)", 1)[1]
        self.assertLess(block.index("completion.outcome==Outcome::VerifiedCommitted"),
                        block.index("QueuePidl("))
        self.assertLess(block.index("ActiveWindowTab().identity==completion.context.windowTabIdentity"),
                        block.index("QueuePidl("))
        self.assertIn("if(mUserRenameRestoreTimer)mUserRenameRestoreTimer.Stop();",
                      source("app/winui/MainWindow.xaml.cpp"))


if __name__ == "__main__":
    unittest.main()
