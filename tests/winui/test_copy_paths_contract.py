"""Copy-as-path has explicit input, current ownership and a text-only writer."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/'app/winui'


class CopyPathsContract(unittest.TestCase):
    def test_path_copy_during_rebuild_stops_before_reading_the_list(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(APP/"m22_transfers.cpp").read_text(encoding="utf-8-sig")
        begin=source.index("bool MainWindow::CopySelectedToWindowsClipboard(")
        end=source.index(" auto const& window=ActiveWindowTab();",begin)
        shim=r"""
#include <iostream>
struct Operation {
 bool running=false,confirmation=false;
 bool busy() const{return running;}
 unsigned pendingConfirmationToken() const{return confirmation?1:0;}
};
struct MainWindow {
 bool mClosing=false,mPopulatingFileLists=false;
 Operation mFileOperations;
 int readOrPublish=0;
 bool CopySelectedToWindowsClipboard(int,bool,bool);
};
""" + source[begin:end] + r"""
 ++readOrPublish;
 return true;
}
int main(){
 int failures=0;
 for(int i=0;i<10;++i){
  MainWindow w;
  w.mPopulatingFileLists=i==1||i==2||i==3||i==9;
  w.mClosing=i==4;
  w.mFileOperations.running=i==5;
  w.mFileOperations.confirmation=i==6;
  int side=i==7?-1:i==8?2:i==9?1:0;
  bool cut=i==3,pathsOnly=i!=2;
  bool allowed=i==0||i==2;
  bool pass=w.CopySelectedToWindowsClipboard(side,cut,pathsOnly)==allowed&&
            w.readOrPublish==(allowed?1:0);
  if(i==1){
   w.mPopulatingFileLists=false;
   const bool retry=w.CopySelectedToWindowsClipboard(side,false,true);
   pass=pass&&retry&&w.readOrPublish==1;
  }
  failures+=!pass;
  std::cout<<(pass?"PASS ":"FAIL ")<<i<<'\n';
 }
 return failures?1:0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-copy-rebuild-") as tmp:
            root=Path(tmp)
            cpp=root/"copy-rebuild.cpp"
            cpp.write_text(shim,encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),10)

    def test_path_menu_does_not_capture_a_different_row_from_the_display(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        source=(APP/"m22_transfers.cpp").read_text(encoding="utf-8-sig")
        menu_end=source.index(' menu.Items().Append(make(L"경로 복사"')
        guard_start=source.rfind(" const bool canCopyPaths=",0,menu_end)
        guard="" if guard_start<0 else source[guard_start:menu_end]
        enable=source[menu_end:].split(",",3)[2].strip()
        shim=r"""
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>
#include <utility>
#include <vector>
using Entries=std::vector<std::pair<std::uint64_t,std::wstring>>;
struct Visible {
 std::wstring renderedFolder=L"C:/owned";
 std::vector<std::uint64_t> renderedLogical{0,1};
 std::vector<std::wstring> renderedPaths{L"A",L"B"};
};
bool enabled(bool localSelection,Visible const& visible,Entries const* expectedPaths,
             std::wstring const& sourceShellFolder){
""" + guard + " return " + enable + r""";
}
int main(){
 int failed=0;
 for(int i=0;i<8;++i){
  Visible visible;
  Entries expected{{0,L"A"},{1,L"B"}};
  if(i==1)expected[0].second=L"NEW";
  if(i==2)expected[1].first=8;
  if(i==3)visible.renderedPaths.resize(1);
  if(i==4)visible.renderedFolder=L"C:/old";
  if(i==7)std::reverse(expected.begin(),expected.end());
  const bool ok=enabled(i!=5,visible,&expected,L"C:/owned")==
                (i==0||i==6||i==7);
  failed+=!ok;
  std::cout<<(ok?"PASS ":"FAIL ")<<i<<'\n';
 }
 return failed?1:0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-copy-menu-owner-") as tmp:
            root=Path(tmp)
            cpp=root/"copy-menu-owner.cpp"
            cpp.write_text(shim,encoding="utf-8")
            exe=root/"probe.exe"
            built=subprocess.run([compiler,"-std=c++20",str(cpp),"-o",str(exe)],
                                 capture_output=True,text=True,timeout=45)
            self.assertEqual(built.returncode,0,built.stdout+built.stderr)
            ran=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            self.assertEqual(ran.returncode,0,ran.stdout+ran.stderr)
            self.assertEqual(ran.stdout.count("PASS "),8)

    def test_explicit_file_menu_and_ctrl_shift_c_are_distinct_from_file_copy(self):
        code=(APP/'m22_transfers.cpp').read_text(encoding='utf-8')
        menu=code.split('menu.Items().Append(make(L"경로 복사"',1)[1].split('menu.Items().Append(make',1)[0]
        self.assertIn('canCopyPaths',menu)
        self.assertIn('CopySelectedToWindowsClipboard(side,false,true)',menu)
        keys=code.split('void MainWindow::HandleFileShortcut(',1)[1]
        self.assertLess(keys.index('if(ctrl&&shift&&!alt&&vk==Windows::System::VirtualKey::C)'),
                        keys.index('if(ctrl&&(vk==Windows::System::VirtualKey::C||'))
        self.assertIn('CopySelectedToWindowsClipboard(side,false,true);args.Handled(true);return;',keys)

    def test_copy_rechecks_exact_presentation_and_live_app_window(self):
        body=(APP/'m22_transfers.cpp').read_text(encoding='utf-8').split(
            'bool MainWindow::CopySelectedToWindowsClipboard(',1)[1].split(
            'void MainWindow::PasteFromWindowsClipboard()',1)[0]
        for token in ('mFileOperations.pendingConfirmationToken()',
                      'window.model.activePane!=side','shown.visibleTab!=tab',
                      'shown.visibleRoute!=pane.routeIds[tab]',
                      'shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName',
                      'unbox_value<std::uint64_t>(view.Tag())!=window.identity',
                      'ownerPid!=::GetCurrentProcessId()',
                      'pathsOnly?fxfile::shellclipboard::writePathsText(hwnd,item,clearedBeforeFailure):',
                      'fxfile::shellclipboard::write(hwnd,item)'):
            self.assertIn(token,body)
        self.assertLess(body.index('ownerPid!=::GetCurrentProcessId()'),
                        body.index('writePathsText(hwnd,item,clearedBeforeFailure)'))
        self.assertNotIn('EmptyClipboard(',body)

    def test_path_copy_rejects_stale_or_reused_rows_before_clipboard_access(self):
        body=(APP/'m22_transfers.cpp').read_text(encoding='utf-8').split(
            'bool MainWindow::CopySelectedToWindowsClipboard(',1)[1].split(
            'void MainWindow::PasteFromWindowsClipboard()',1)[0]
        self.assertIn('catch(...){return rejectRow();}',body)
        checks=body.split('if(pathsOnly){',1)[1].split('const auto pathUnits',1)[0]
        self.assertIn('view.Items().IndexOf(selected,rowIndex)',checks)
        self.assertIn('shown.renderedPaths[position]!=indexed->parsingName',checks)
        self.assertIn('return rejectRow();',checks)
        self.assertLess(body.index('shown.renderedPaths[position]!='),body.index('writePathsText(hwnd,item,clearedBeforeFailure)'))

    def test_clipboard_budget_failure_displays_reason_before_access(self):
        body=(APP/'m22_transfers.cpp').read_text(encoding='utf-8').split(
            'bool MainWindow::CopySelectedToWindowsClipboard(',1)[1].split(
            'void MainWindow::PasteFromWindowsClipboard()',1)[0]
        notice=body.split('auto rejectLimit=',1)[1].split('};',1)[0]
        self.assertIn('StatusText().Text(',notice)
        self.assertIn('전체 경로 크기 제한',notice)
        count_check=body.split('if(item.paths.size()>=',1)[1].split('clipboardPathUnits+=',1)[0]
        self.assertIn('return rejectLimit();',count_check)
        self.assertIn('if(!fxfile::shellclipboard::valid(item))return rejectLimit();',body)
        self.assertLess(body.index('return rejectLimit();'),body.index('writePathsText(hwnd,item,clearedBeforeFailure)'))

    def test_failed_publish_distinguishes_clipboard_already_cleared(self):
        writer=(ROOT/'src/base/shell_clipboard_core.cpp').read_text(encoding='utf-8')
        body=writer.split('DWORD writePathsText(',1)[1].split('DWORD read(',1)[0]
        self.assertIn('clearedBeforeFailure=false;',body)
        failed=body.split('else if(!::SetClipboardData(CF_UNICODETEXT,memory)){',1)[1].split('}',1)[0]
        self.assertIn('clearedBeforeFailure=true;',failed)
        main=(APP/'m22_transfers.cpp').read_text(encoding='utf-8')
        notice=main.split('const auto err=pathsOnly?',1)[1].split('return true;',1)[0]
        self.assertIn('clearedBeforeFailure?',notice)
        self.assertIn('이전 클립보드 내용은 이미 지워졌습니다.',notice)

    def test_path_writer_respects_clipboard_failure_stages_without_os_access(self):
        compiler=shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        writer=(ROOT/'src/base/shell_clipboard_core.cpp').read_text(encoding='utf-8')
        begin=writer.index("DWORD writePathsText(")
        end=writer.index("DWORD read(",begin)
        fixture=r"""
#include <cassert>
#include <cstddef>
#include <cstring>
#include <string>
#include <vector>
using DWORD=unsigned;
using HWND=int;
using HGLOBAL=void*;
constexpr DWORD ERROR_SUCCESS=0,ERROR_INVALID_PARAMETER=87,
    ERROR_NOT_ENOUGH_MEMORY=8,ERROR_BUSY=170,ERROR_ACCESS_DENIED=5,ERROR_WRITE_FAULT=29;
constexpr int GMEM_MOVEABLE=2, CF_UNICODETEXT=13, MaxItems=3;
namespace shelltransfer { constexpr int kMaxSourcePathUnits=80; }
struct Payload { std::vector<std::wstring> paths{L"default"}; bool move=false; };
bool valid(Payload const&) {return true;}
bool formatQuotedPaths(std::vector<std::wstring> const&,int,std::wstring& out) {
    out=L"\"test\"";return true;
}
enum class Phase { Alloc, Lock, Open, Empty, Set, Success };
Phase phase;
bool oldContents=false;
int opened=0,closed=0,freed=0,stored=0;
wchar_t allocation[128];
bool IsWindow(HWND owner){return owner==1;}
HGLOBAL GlobalAlloc(int,std::size_t){return phase==Phase::Alloc?nullptr:allocation;}
void* GlobalLock(HGLOBAL ptr){return phase==Phase::Lock?nullptr:ptr;}
void GlobalUnlock(HGLOBAL){}
void GlobalFree(HGLOBAL){++freed;}
bool OpenClipboard(HWND){++opened;return phase!=Phase::Open;}
bool EmptyClipboard(){
    if(phase==Phase::Empty)return false;
    oldContents=false;return true;
}
HGLOBAL SetClipboardData(int type,HGLOBAL ptr){
    assert(type==CF_UNICODETEXT && !oldContents);
    assert(std::wstring(static_cast<wchar_t*>(ptr))==L"\"test\"");
    if(phase==Phase::Set)return nullptr;
    ++stored;return ptr;
}
DWORD GetLastError(){return ERROR_SUCCESS;} // Verify the error fallback too.
void CloseClipboard(){++closed;}

""" + writer[begin:end] + r"""
int main(){
    auto check=[](Phase value,int owner,DWORD error,bool cleared,int nOpen,int nClose,
                  int nFree,int nStored,bool stillPresent){
        phase=value;oldContents=true;opened=closed=freed=stored=0;
        bool clearedBeforeFailure=true;
        assert(writePathsText(owner,Payload{},clearedBeforeFailure)==error);
        assert(clearedBeforeFailure==cleared && oldContents==stillPresent);
        assert(opened==nOpen && closed==nClose && freed==nFree && stored==nStored);
    };
    check(Phase::Success,0,ERROR_INVALID_PARAMETER,false,0,0,0,0,true);
    check(Phase::Alloc,1,ERROR_NOT_ENOUGH_MEMORY,false,0,0,0,0,true);
    check(Phase::Lock,1,ERROR_NOT_ENOUGH_MEMORY,false,0,0,1,0,true);
    check(Phase::Open,1,ERROR_BUSY,false,1,0,1,0,true);
    check(Phase::Empty,1,ERROR_ACCESS_DENIED,false,1,1,1,0,true);
    check(Phase::Set,1,ERROR_WRITE_FAULT,true,1,1,1,0,false);
    check(Phase::Success,1,ERROR_SUCCESS,false,1,1,0,1,false);
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-clipboard-publish-") as folder:
            temp=Path(folder)
            unit,exe=temp/"probe.cpp",temp/"probe.exe"
            unit.write_text(fixture,encoding="utf-8")
            build=subprocess.run([compiler,"-std=c++20",str(unit),"-o",str(exe)],
                                 text=True,capture_output=True,timeout=45)
            self.assertEqual(build.returncode,0,build.stdout+build.stderr)
            run=subprocess.run([str(exe)],cwd=temp,text=True,capture_output=True,timeout=10)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)

    def test_text_writer_prepares_payload_before_mutation_and_transfers_ownership(self):
        code=(ROOT/'src/base/shell_clipboard_core.cpp').read_text(encoding='utf-8')
        body=code.split('DWORD writePathsText(',1)[1].split('DWORD read(',1)[0]
        for token in ('payload.move||!valid(payload)', 'formatQuotedPaths(',
                      'GlobalAlloc(GMEM_MOVEABLE,bytes)', 'text.size()+1',
                      'SetClipboardData(CF_UNICODETEXT,memory)', 'else memory=nullptr;',
                      'if(memory)::GlobalFree(memory)', 'ERROR_WRITE_FAULT'):
            self.assertIn(token,body)
        self.assertLess(body.index('std::memcpy(dest,text.c_str(),bytes)'),
                        body.index('::OpenClipboard(owner)'))
        self.assertNotIn('CF_HDROP',body)
        self.assertNotIn('DROPEFFECT',body)
        tree=ET.parse(APP/'flyExplorer.project-template.xml')
        self.assertTrue(any(e.get('Include','').replace('\\','/').endswith('/quoted_paths_text.h') for e in tree.iter()))


if __name__=='__main__':
    unittest.main()
