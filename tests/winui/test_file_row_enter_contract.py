"""Delayed Enter keeps file row identity, without changing list navigation."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class FileRowEnterContract(unittest.TestCase):
    def test_discarded_row_cannot_activate_new_selection(self):
        main = (ROOT / "app/winui/MainWindow.xaml.cpp").read_text(encoding="utf-8")
        handler = main.split("row.KeyDown([weak,side](IInspectable const& sender,", 1)
        self.assertEqual(len(handler), 2)
        handler = handler[1].split("row.CanDrag(true);", 1)[0]
        consume = handler.index("args.Handled(true);")
        owns = handler.index("if(!view.Items().IndexOf(sender,currentIndex))return;")
        self.assertLess(handler.index("if(control||shift)return;"), consume)
        self.assertLess(consume, owns)
        self.assertLess(owns, handler.index("ui->OpenSelectedFolder(side);"))
        self.assertLess(owns, handler.index("ui->ShowExternalWindowsContextMenu(side,true);"))
        self.assertIn("if(!ui||ui->mClosing)return;", handler)


if __name__ == "__main__":
    unittest.main()
