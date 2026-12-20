import unicodedata
import unittest

import common as c


class TestText(unittest.TestCase):
    def test_strip_accents(self):
        self.assertEqual(c.strip_accents("Ngọc Hương"), "Ngoc Huong")
        self.assertEqual(c.strip_accents("Đức đạt"), "Duc dat")

    def test_nfd_input_normalized(self):
        nfd = unicodedata.normalize("NFD", "Hương")
        self.assertEqual(c.title_name(nfd), "Hương")
        self.assertEqual(len(c.title_name(nfd)), 5)

    def test_title_name(self):
        self.assertEqual(c.title_name("  ngọc   HƯƠNG "), "Ngọc Hương")

    def test_display_and_greeting(self):
        self.assertEqual(c.display_name("CHỊ", "lan"), "Chị Lan")
        self.assertEqual(c.greeting_line("Chị", "lan"), "Gửi chị Lan,")

    def test_voice_text(self):
        self.assertEqual(c.voice_text("cô", "Ngọc Hương"), "Chúc mừng năm mới cô Ngọc Hương")
        self.assertEqual(c.voice_text("em", "Khuê", "Khuê ê"), "Chúc mừng năm mới em Khuê ê")

    def test_new_xung_ho(self):
        for xh in ("dì", "dượng", "thím", "mợ"):
            self.assertIn(xh, c.XUNG_HO)
        self.assertEqual(c.display_name("dượng", "Tư"), "Dượng Tư")
        self.assertEqual(c.output_filename(5, "dượng", "Tư"), "005_duong_Tu.mp4")

    def test_render_wish(self):
        self.assertEqual(c.render_wish("Chúc {xung_ho} mạnh khỏe", "Chị"), "Chúc chị mạnh khỏe")
        self.assertEqual(c.render_wish("{xung_ho} luôn vui", "anh"), "Anh luôn vui")
        self.assertEqual(c.unknown_placeholders("Chào {ten} và {xung_ho}"), ["{ten}"])


class TestLayout(unittest.TestCase):
    def test_font_size_thresholds(self):
        self.assertEqual(c.font_size_for("x" * 12), 88)
        self.assertEqual(c.font_size_for("x" * 13), 70)
        self.assertEqual(c.font_size_for("x" * 18), 70)
        self.assertEqual(c.font_size_for("x" * 19), 56)

    def test_short_name_one_line(self):
        lines, size = c.name_layout("chị", "Lan")
        self.assertEqual(lines, ["Chị Lan"])
        self.assertEqual(size, 88)

    def test_long_name_wraps(self):
        lines, size = c.name_layout("bác", "Nguyễn Thị Ngọc Hương")
        self.assertEqual(len(lines), 2)
        self.assertEqual(" ".join(lines), "Bác Nguyễn Thị Ngọc Hương")
        self.assertTrue(all(len(l) <= c.NAME_WRAP_AT for l in lines))
        self.assertEqual(size, c.font_size_for(max(lines, key=len)))


class TestFilename(unittest.TestCase):
    def test_output_filename(self):
        self.assertEqual(c.output_filename(3, "Cô", "ngọc hương"), "003_co_Ngoc_Huong.mp4")
        self.assertEqual(c.output_filename(12, "chú", "Đạt"), "012_chu_Dat.mp4")
        self.assertEqual(c.output_filename(1, "anh", "O'Neil"), "001_anh_O_neil.mp4")

    def test_timeline_consistent(self):
        self.assertEqual(c.T_NAME[0], 0.0)
        self.assertLess(c.T_NAME[1], c.T_WISH[0])
        self.assertLess(c.T_WISH[1], c.T_SIGN[0])
        self.assertEqual(c.T_SIGN[1], c.DURATION)


if __name__ == "__main__":
    unittest.main()
