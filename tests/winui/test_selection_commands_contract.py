"""Owned selection menu wiring and safe current-projection mutation boundaries."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
APP=ROOT/'app'/'winui'


class SelectionCommandsContract(unittest.TestCase):
    def body(self):
        return (APP/'m22_transfers.cpp').read_text(encoding='utf-8').split(
            'void MainWindow::ChangeFileSelection(bool invert){',1)[1].split(
            'void MainWindow::HandleFileShortcut(',1)[0]

    def test_select_all_owns_current_projection_before_activation(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        handler = (APP / "m22_transfers.cpp").read_text(encoding="utf-8").split(
            "void MainWindow::HandleFileShortcut(", 1)[1]
        prefix = handler.split("args){", 1)[1].split(" // Explorer Backspace", 1)[0]
        if "VirtualKey::A" not in prefix:
            # Baseline still activates before reaching the old select-all arm.
            prefix += " auto view=side==0?LeftFiles():RightFiles();\n if(ctrl&&vk==" + handler.split(
                "if(ctrl&&vk==", 1)[1].split("\n if(ctrl&&shift", 1)[0]
        source = r"""
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
constexpr int VK_CONTROL=1,VK_SHIFT=2,VK_MENU=3;
bool shiftDown=false,altDown=false;
int GetKeyState(int code) {
 return (code==VK_CONTROL||(code==VK_SHIFT&&shiftDown)||
         (code==VK_MENU&&altDown))?0x8000:0;
}
namespace Windows::System {enum class VirtualKey{A};}
template<class T>T unbox_value(std::uint64_t n){return static_cast<T>(n);}
struct KeyArgs {
 mutable bool handled=false;
 auto Key()const{return Windows::System::VirtualKey::A;}
 void Handled(bool value)const{handled=value;}
};
struct View {
 std::uint64_t owner=9;
 int* selected;
 auto Tag()const{return owner;}
 void SelectAll(){++*selected;}
};
struct Window {
 int selected=0,activations=0;
 View views[2]={{9,&selected},{9,&selected}};
 bool mClosing=false,mPopulatingFileLists=false,activateChanges=false;
 struct Op { bool modal=false; bool pendingConfirmationToken()const{return modal;} } mFileOperations;
 struct Snapshot { std::wstring parsingName=L"folder"; };
 struct Nav { Snapshot data; auto const& snapshot()const{return data;} };
 struct Pane { unsigned active=0; std::vector<Nav> tabs{{}};
              std::vector<int> pending{0}; std::vector<int> routeIds{1}; };
 struct Present { unsigned visibleTab=0; int visibleRoute=1; std::wstring renderedFolder=L"folder"; };
 struct WindowTab { std::uint64_t identity=9;
   struct Model { bool split=true; int activePane=0; Pane panes[2]; } model;
   Present fileLists[2]; } tab;
 auto& ActiveWindowTab(){return tab;}
 auto LeftFiles(){return views[0];}
 auto RightFiles(){return views[1];}
 void ActivatePane(int side){
  ++activations;tab.model.activePane=side;
  if(activateChanges)tab.fileLists[side].renderedFolder=L"replaced";
 }
 void shortcut(int side,KeyArgs const& args){
""" + prefix + r"""
 (void)shift;(void)alt;
 }
};
int main(){
 int errors=0;
 auto exercise=[&](auto init,int side,int selections,int activations,char const* msg){
  Window w;KeyArgs args;init(w);w.shortcut(side,args);
  if(w.selected!=selections||w.activations!=activations||!args.handled){
   std::cerr<<msg<<'\n';++errors;
  }
 };
 auto none=[](Window&){};
 exercise(none,0,1,0,"live active");
 exercise(none,1,1,1,"live other pane");
 exercise([](Window& w){w.tab.model.split=false;},1,0,0,"hidden pane activated/selected");
 exercise([](Window& w){w.tab.model.panes[1].pending[0]=4;},1,0,0,"pending pane activated/selected");
 exercise([](Window& w){w.views[1].owner=3;},1,0,0,"previous window projection activated/selected");
 exercise([](Window& w){w.tab.fileLists[0].renderedFolder=L"previous";},0,0,0,"previous folder selected");
 exercise([](Window& w){w.tab.fileLists[0].visibleRoute=4;},0,0,0,"previous route selected");
 exercise([](Window& w){w.tab.fileLists[0].visibleTab=1;},0,0,0,"previous tab selected");
 exercise([](Window& w){w.activateChanges=true;},1,0,1,"activation replaced projection");
 for(unsigned extra=1;extra<=3;++extra){
  shiftDown=(extra&1)!=0;altDown=(extra&2)!=0;
  Window w;KeyArgs args;w.shortcut(1,args);
  if(args.handled||w.selected||w.activations){
   std::cerr<<"modified Ctrl+A dispatched: "<<extra<<'\n';++errors;
  }
 }
 shiftDown=altDown=false;
 exercise(none,1,1,1,"plain Ctrl+A after modified keys");
 return errors!=0;
}
"""
        with tempfile.TemporaryDirectory(prefix="fly-select-all-owner-") as tmp:
            path = Path(tmp)
            unit, exe = path / "owner.cpp", path / "owner.exe"
            unit.write_text(source, encoding="utf-8")
            built = subprocess.run([compiler, "-std=c++20", str(unit), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=40)
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)

    def test_menu_routes_clear_and_invert_without_reusing_background_click(self):
        x=ET.parse(APP/'FileToolbar.xaml').getroot()
        nodes={e.get('Click'):e for e in x.iter() if e.get('Click')}
        self.assertEqual(nodes['OnClearFileSelection'].get('Text'),'선택 해제')
        self.assertEqual(nodes['OnInvertFileSelection'].get('Text'),'표시된 항목 선택 반전')
        toolbar=(APP/'FileToolbar.xaml.cpp').read_text(encoding='utf-8')
        header=(APP/'FileToolbar.xaml.h').read_text(encoding='utf-8')
        window=(APP/'MainWindow.xaml.cpp').read_text(encoding='utf-8')
        for name,command,invert in [('OnClearFileSelection',18,'false'),
                                    ('OnInvertFileSelection',19,'true')]:
            self.assertIn('void '+name+'(',header)
            self.assertIn('FileToolbar::'+name+'(IInspectable const&,RoutedEventArgs const&){if(action_)action_('+str(command)+');}',toolbar)
            self.assertIn('command=='+str(command)+')ui->ChangeFileSelection('+invert+');',window)

    def test_stale_pending_or_modal_projection_cannot_change_selection(self):
        body=self.body();guard=body.split('std::vector<IInspectable> next;',1)[0]
        for token in ('mClosing||mPopulatingFileLists||mFileOperations.busy()',
                      'mFileOperations.pendingConfirmationToken()',
                      'side<0||side>1||(side==1&&!window.model.split)',
                      'pane.pending[tab]', 'shown.visibleTab!=tab',
                      'shown.visibleRoute!=pane.routeIds[tab]',
                      'shown.renderedFolder!=pane.tabs[tab].snapshot().parsingName',
                      'unbox_value<std::uint64_t>(view.Tag())!=window.identity'):
            self.assertIn(token,guard)
        self.assertNotIn('ActivatePane(',body)
        for forbidden in ('QueueNextFolderPage(', 'SelectAll(', 'RunTransfer(',
                          'PersistPreferences(', 'OpenFolder(', 'CreateFileW('):
            self.assertNotIn(forbidden,body)

    def test_complement_is_captured_before_clear_and_published_after_batch(self):
        body=self.body()
        before=body.split('view.SelectedItems().Clear();',1)[0]
        self.assertIn('if(invert){',before)
        self.assertIn('for(auto const& value:view.Items())',before)
        self.assertIn('if(!row||!row.Tag())continue;',before)
        self.assertIn('indexedItem(static_cast<std::size_t>(logical))',before)
        self.assertIn('if(!row.IsSelected())next.push_back(value);',before)
        self.assertIn('~Reset(){flag=false;}',before)
        self.assertIn('mPopulatingFileLists=true;',before)
        after=body.split('view.SelectedItems().Clear();',1)[1]
        self.assertTrue(after.lstrip().startswith('for(auto const& item:next)view.SelectedItems().Append(item);'))
        for token in ('UpdateSelectionChrome();','UpdateFooterSummary();',
                      'QueueTextPreview();','view.Focus('):
            self.assertEqual(after.count(token),1)
        self.assertLess(after.index('SelectedItems().Append(item)'),
                        after.index('UpdateFooterSummary();'))


if __name__=='__main__':
    unittest.main()
