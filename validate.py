"""Kiểm tra config.json + danh sách người nhận trước khi dựng nền / render (FR9).

    python validate.py --list samples/danh_sach.csv --config samples/config.json

Mã thoát: 0 = hợp lệ (có thể có cảnh báo), 1 = có lỗi, phải sửa trước khi render.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import common as c

ERROR, WARN = "LỖI", "CẢNH BÁO"


@dataclass
class Issue:
    level: str
    where: str   # "dòng 5", "config.wishes[2]", "cột sdt"
    message: str

    def __str__(self) -> str:
        return f"[{self.level}] {self.where}: {self.message}"


@dataclass
class Recipient:
    stt: int
    row: int     # số dòng trong file (tính cả dòng tiêu đề) để báo lỗi cho khách
    xung_ho: str
    ten: str
    nhom: str = ""
    audio: str = ""
    doc_la: str = ""


@dataclass
class Result:
    issues: list[Issue] = field(default_factory=list)
    recipients: list[Recipient] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == ERROR]

    def add(self, level: str, where: str, message: str) -> None:
        self.issues.append(Issue(level, where, message))


# ---- Đọc file ----
def read_rows(path: Path) -> tuple[list[str], list[dict]]:
    """Trả về (tên cột, các dòng) từ .csv (UTF-8) hoặc .xlsx."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            return list(reader.fieldnames or []), rows
    if suffix in (".xlsx", ".xlsm"):
        try:
            import openpyxl
        except ImportError:
            sys.exit("Cần cài openpyxl để đọc .xlsx: pip install openpyxl")
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
        it = ws.iter_rows(values_only=True)
        header = [c.clean_text(h) for h in next(it, [])]
        rows = [dict(zip(header, r)) for r in it]
        return header, rows
    sys.exit(f"Định dạng không hỗ trợ: {path.suffix} (dùng .xlsx hoặc .csv)")


def _is_valid_name(ten: str) -> bool:
    return all(ch.isalpha() or ch in " -'." for ch in ten)


# ---- Kiểm tra danh sách ----
def validate_list(path: Path, config: dict | None = None) -> Result:
    res = Result()
    header, rows = read_rows(path)
    columns = [c.clean_text(h).lower() for h in header]

    for col in c.REQUIRED_COLUMNS:
        if col not in columns:
            res.add(ERROR, f"cột {col}", "thiếu cột bắt buộc")
    ignored = set()
    for raw, col in zip(header, columns):
        if c.SENSITIVE_COLUMN_RE.search(col):
            res.add(ERROR, f"cột {raw}", "có vẻ là dữ liệu cá nhân (SĐT/email/địa chỉ) – "
                    "xóa cột này khỏi file trước khi gửi, tool không lưu dữ liệu này")
            ignored.add(raw)
        elif col and col not in c.REQUIRED_COLUMNS + c.OPTIONAL_COLUMNS:
            res.add(WARN, f"cột {raw}", "cột lạ, sẽ bỏ qua")
            ignored.add(raw)
    if res.errors:
        return res

    groups = set((config or {}).get("wishes_by_group") or {})
    base_dir = path.parent
    seen: dict[tuple[str, str], int] = {}

    for i, raw_row in enumerate(rows):
        row_no = i + 2
        row = {c.clean_text(k).lower(): v for k, v in raw_row.items()
               if k is not None and k not in ignored}
        raw_values = [str(v) for v in row.values() if v not in (None, "")]
        if not raw_values:
            continue  # dòng trống
        where = f"dòng {row_no}"
        if any(unicodedata.normalize("NFC", v) != v for v in raw_values):
            res.add(WARN, where, "chữ ở dạng Unicode NFD (thường do Excel trên Mac) – đã tự chuẩn hóa")

        xh = c.normalize_xung_ho(row.get("xung_ho"))
        ten = c.clean_text(row.get("ten"))
        ok = True
        if not xh:
            res.add(ERROR, where, "thiếu xưng hô"); ok = False
        elif xh not in c.XUNG_HO:
            res.add(ERROR, where, f"xưng hô '{xh}' không hợp lệ (dùng: {', '.join(c.XUNG_HO)})"); ok = False
        if not ten:
            res.add(ERROR, where, "thiếu tên"); ok = False
        elif any(ch.isdigit() for ch in ten):
            res.add(ERROR, where, f"tên '{ten}' có chữ số"); ok = False
        elif not _is_valid_name(ten):
            res.add(ERROR, where, f"tên '{ten}' có ký tự lạ"); ok = False
        elif len(ten) > c.MAX_NAME_LEN:
            res.add(ERROR, where, f"tên dài {len(ten)} ký tự (tối đa {c.MAX_NAME_LEN})"); ok = False
        elif ten.lower().startswith(tuple(x + " " for x in c.XUNG_HO)):
            res.add(WARN, where, f"tên '{ten}' có vẻ đã chứa xưng hô – video sẽ hiện "
                    f"'{c.display_name(xh or 'chị', ten)}'")

        nhom = c.clean_text(row.get("nhom"))
        if nhom and groups and nhom not in groups:
            res.add(WARN, where, f"nhóm '{nhom}' không có trong wishes_by_group – dùng lời chúc chung")

        audio = c.clean_text(row.get("audio"))
        if audio and not (base_dir / audio).is_file():
            res.add(ERROR, where, f"không tìm thấy file audio '{audio}'"); ok = False

        if ok:
            key = (xh, c.title_name(ten).lower())
            if key in seen:
                res.add(WARN, where, f"trùng với dòng {seen[key]} ({c.display_name(xh, ten)})")
            else:
                seen[key] = row_no
            res.recipients.append(Recipient(
                stt=len(res.recipients) + 1, row=row_no, xung_ho=xh, ten=c.title_name(ten),
                nhom=nhom, audio=audio, doc_la=c.clean_text(row.get("doc_la")),
            ))

    if not res.recipients and not res.errors:
        res.add(ERROR, "danh sách", "không có người nhận nào")
    return res


# ---- Kiểm tra config ----
def _check_wishes(res: Result, where: str, wishes) -> None:
    if not isinstance(wishes, list):
        res.add(ERROR, where, "phải là danh sách các dòng"); return
    lo, hi = c.WISH_LINES
    if not lo <= len(wishes) <= hi:
        res.add(ERROR, where, f"có {len(wishes)} dòng, cần {lo}–{hi} dòng")
    longest_xh = max(c.XUNG_HO, key=len)
    for j, line in enumerate(wishes):
        w = f"{where}[{j + 1}]"
        bad = c.unknown_placeholders(str(line))
        if bad:
            res.add(ERROR, w, f"biến không hỗ trợ {bad} (chỉ dùng {c.WISH_PLACEHOLDER})")
            continue
        rendered = c.render_wish(str(line), longest_xh)
        if len(rendered) > c.MAX_WISH_LEN:
            res.add(ERROR, w, f"dài {len(rendered)} ký tự (tối đa {c.MAX_WISH_LEN}): '{rendered}'")


def validate_config(path: Path) -> tuple[Result, dict]:
    res = Result()
    try:
        cfg = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        res.add(ERROR, str(path), f"không đọc được: {e}")
        return res, {}

    for key in ("sender_name", "wishes"):
        if not c.clean_text(cfg.get(key)):
            res.add(ERROR, f"config.{key}", "bắt buộc")
    if cfg.get("wishes"):
        _check_wishes(res, "config.wishes", cfg["wishes"])
    for group, wishes in (cfg.get("wishes_by_group") or {}).items():
        _check_wishes(res, f"config.wishes_by_group.{group}", wishes)

    base_dir = path.parent
    for key in ("photo", "bg_video", "music"):
        val = c.clean_text(cfg.get(key))
        if val and not (base_dir / val).is_file():
            res.add(ERROR, f"config.{key}", f"không tìm thấy file '{val}'")
    if not c.clean_text(cfg.get("photo")) and len(c.clean_text(cfg.get("initials"))) > 3:
        res.add(WARN, "config.initials", "nên ≤ 3 ký tự")

    for role, font in (cfg.get("fonts") or {}).items():
        if font and not Path(font).is_file():
            res.add(ERROR, f"config.fonts.{role}", f"không tìm thấy font '{font}'")
    if not c.find_font():
        res.add(WARN, "font", "không tìm thấy font mặc định cho hệ điều hành này – khai báo config.fonts")

    name_y = cfg.get("name_y")
    if name_y is not None and not (isinstance(name_y, int) and 200 <= name_y <= c.H - 200):
        res.add(ERROR, "config.name_y", f"phải là số nguyên trong khoảng 200–{c.H - 200}")
    return res, cfg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Kiểm tra config + danh sách người nhận")
    ap.add_argument("--list", required=True, type=Path, help="danh_sach.xlsx hoặc .csv")
    ap.add_argument("--config", type=Path, help="config.json của đơn")
    args = ap.parse_args(argv)

    issues: list[Issue] = []
    cfg: dict = {}
    if args.config:
        cres, cfg = validate_config(args.config)
        issues += cres.issues
    lres = validate_list(args.list, cfg)
    issues += lres.issues

    for issue in issues:
        print(issue)
    n_err = sum(i.level == ERROR for i in issues)
    n_warn = len(issues) - n_err
    print(f"\n{len(lres.recipients)} người nhận hợp lệ · {n_err} lỗi · {n_warn} cảnh báo")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main())
