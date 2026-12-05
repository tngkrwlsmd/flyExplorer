"""Run the actual TextChanged handler against a synthetic suggestion owner."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AddressSuggestionDuplicate(unittest.TestCase):
    def test_only_same_visible_draft_skips_rebuilding(self):
        compiler = shutil.which("g++")
        if not compiler:
            self.skipTest("host C++ compiler unavailable")
        app = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8-sig")
        a = app.index("    void MainWindow::OnAddressTextChanged(")
        b = app.index("    void MainWindow::OnAddressSuggestionClicked(", a)
        fixture = r'''
enum class Visibility {Visible,Collapsed};
struct TextChangedEventArgs {};
struct IInspectable {};
struct Panel{
 bool visible;
 auto Visibility() const -> ::Visibility {
  return visible?::Visibility::Visible : ::Visibility::Collapsed;
 }
};
struct MainWindow{
 bool visible,same,mClosing=false;
 int calls=0;
 Panel AddressSuggestionPanel(){return {visible};}
 bool AddressSuggestionsMatchEdit(){return same;}
 void UpdateAddressSuggestions(){++calls;}
 void OnAddressTextChanged(IInspectable const&,TextChangedEventArgs const&);
};
''' + app[a:b] + r'''
int main(){
 MainWindow x{true,true}, y{true,false}, z{false,true}, closed{false,false,true};
 x.OnAddressTextChanged({},{});
 y.OnAddressTextChanged({},{});
 z.OnAddressTextChanged({},{});
 closed.OnAddressTextChanged({},{});
 if(x.calls!=0)return 1;
 if(y.calls!=1)return 2;
 if(z.calls!=1)return 3;
 if(closed.calls!=0)return 4;
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as folder:
            src, exe = Path(folder) / "probe.cpp", Path(folder) / "probe"
            src.write_text(fixture, encoding="utf-8")
            subprocess.run([compiler, "-std=c++20", str(src), "-o", str(exe)],
                           check=True, capture_output=True, text=True)
            result = subprocess.run([str(exe)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, "host case %s" % result.returncode)


if __name__ == "__main__":
    unittest.main()
