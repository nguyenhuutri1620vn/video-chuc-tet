import json
import tempfile
import unittest
from pathlib import Path

import validate as v

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


class TestList(unittest.TestCase):
    def test_sample_ok(self):
        res = v.validate_list(SAMPLES / "danh_sach.csv")
        self.assertEqual(res.errors, [])
        self.assertEqual(len(res.recipients), 6)
        r = res.recipients[3]
        self.assertEqual((r.xung_ho, r.ten), ("chú", "Đạt"))
        self.assertEqual([x.stt for x in res.recipients], list(range(1, 7)))

    def test_errors_and_warnings(self):
        res = v.validate_list(SAMPLES / "danh_sach_loi.csv")
        err_rows = {i.where for i in res.errors}
        self.assertEqual(err_rows, {"dòng 3", "dòng 4", "dòng 7", "dòng 8", "dòng 9"})
        warns = " | ".join(str(i) for i in res.issues if i.level == v.WARN)
        self.assertIn("trùng với dòng 2", warns)
        self.assertIn("NFD", warns)
        self.assertIn("ghi_chu", warns)

    def test_sensitive_column_blocks(self):
        res = v.validate_list(SAMPLES / "danh_sach_loi_cot.csv")
        self.assertTrue(res.errors)
        self.assertEqual(res.recipients, [])

    def test_missing_audio(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ds.csv"
            p.write_text("xung_ho,ten,audio\nchị,Lan,audio/khong_co.wav\n", encoding="utf-8")
            res = v.validate_list(p)
            self.assertIn("audio", str(res.errors[0]))


class TestConfig(unittest.TestCase):
    def _cfg(self, **over):
        cfg = json.loads((SAMPLES / "config.json").read_text(encoding="utf-8"))
        cfg.update(over)
        d = tempfile.mkdtemp()
        p = Path(d) / "config.json"
        p.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
        return v.validate_config(p)[0]

    def test_sample_ok(self):
        self.assertEqual(self._cfg().errors, [])

    def test_wish_count(self):
        self.assertTrue(self._cfg(wishes=["a", "b"]).errors)

    def test_wish_unknown_placeholder(self):
        res = self._cfg(wishes=["Chào {ten}", "b", "c"])
        self.assertIn("{ten}", str(res.errors[0]))

    def test_wish_too_long_after_substitution(self):
        res = self._cfg(wishes=["Chúc {xung_ho} " + "x" * 35, "b", "c"])
        self.assertTrue(res.errors)

    def test_missing_photo(self):
        self.assertTrue(self._cfg(photo="khong_co.png").errors)


if __name__ == "__main__":
    unittest.main()
