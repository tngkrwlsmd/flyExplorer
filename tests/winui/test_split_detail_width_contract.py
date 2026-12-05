"""Exercise the real width estimator against the shell grid's fixed widths."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class SplitDetailWidth(unittest.TestCase):
    def test_split_does_not_charge_the_fixed_divider_twice(self):
        cc = shutil.which("g++")
        if not cc:
            self.skipTest("host C++ compiler unavailable")
        xaml = (ROOT / "app/winui/MainWindow.xaml").read_text(encoding="utf-8")
        self.assertIn('<Grid Grid.Row="7" Padding="8,0,8,4" ColumnSpacing="0">', xaml)
        self.assertIn('<ColumnDefinition Width="1"/>', xaml)
        source = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        start = source.index("    double MainWindow::DetailPaneWidth(")
        end = source.index("    std::array<GridLength,4> MainWindow::DetailColumnWidths(", start)
        code = r"""
#include <algorithm>
#include <cmath>
#include <iostream>
struct MainWindow {
 struct Window {bool fileInfoPaneVisible=false;struct Model{bool split=false;} model;unsigned splitPermille=500;} state;
 double mShellWidth=0.0;
 auto const& ActiveWindowTab() const{return state;}
 double DetailPaneWidth(int side) const;
 int DetailLayoutProfile(int side) const;
};
""" + source[start:end] + r"""
int main(){
 MainWindow w;
 int fails=0;
 auto expect=[&](double a,double b,const char* label){
  bool pass=std::abs(a-b)<1e-8;
  if(!pass)std::cout<<"FAIL "<<label<<": "<<a<<" != "<<b<<'\n';fails+=!pass;
 };
 expect(w.DetailPaneWidth(0),0,"unmeasured");
 w.mShellWidth=900;
 expect(w.DetailPaneWidth(0),727,"single pane");
 expect(w.DetailPaneWidth(1),0,"hidden pane");
 w.state.model.split=true;
 w.mShellWidth=853; // 853 - 156 sidebar - 16 padding - 1 divider = 680
 expect(w.DetailPaneWidth(0),340,"left threshold");
 expect(w.DetailPaneWidth(1),340,"right threshold");
 expect(w.DetailLayoutProfile(0),2,"profile at exact width threshold");
 w.state.splitPermille=300;
 expect(w.DetailPaneWidth(0),204,"30 percent");
 expect(w.DetailPaneWidth(1),476,"70 percent");
 w.state.fileInfoPaneVisible=true;
 expect(w.DetailPaneWidth(0)+w.DetailPaneWidth(1),420,"details column budget");
 return fails?1:0;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            unit = Path(tmp) / "main.cpp"
            exe = Path(tmp) / "check"
            unit.write_text(code, encoding="utf-8")
            build = subprocess.run([cc, "-std=c++17", str(unit), "-o", str(exe)],
                                   capture_output=True, text=True, timeout=30)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
