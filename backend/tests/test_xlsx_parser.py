import os
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from importers.xlsx_parser import match_students, parse_xlsx


LIVE_HEADERS = [
    "用户ID",
    "用户昵称",
    "备注名",
    "注册时间",
    "账户绑定手机号",
    "最近采集手机号",
    "来源渠道",
    "姓名",
    "微信",
    "最近访问店铺时间",
    "加入方式",
    "加入时间",
    "状态",
    "直播间停留时长(秒)",
    "直播间停留时长",
    "累计观看时长(秒)",
    "累计观看时长",
    "直播观看时长(秒)",
    "直播观看时长",
    "回放观看时长(秒)",
    "回放观看时长",
    "首次进入时间",
    "最近进入时间",
    "进出次数",
    "是否预约",
    "是否到课",
    "评论次数",
    "直播间成交金额",
]


class XlsxParserTest(unittest.TestCase):
    def _write_live_xlsx(self, row: list[object]) -> str:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(LIVE_HEADERS)
        ws.append(row)
        handle = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        handle.close()
        wb.save(handle.name)
        wb.close()
        return handle.name

    def test_parse_xlsx_reads_current_xiaoe_live_columns_by_header(self):
        path = self._write_live_xlsx([
            "u_1",
            "小鹅昵称",
            "内部",
            "2026-05-01 10:00",
            "\t15157120645",
            "",
            "微信",
            "真实姓名",
            "",
            "2026-06-03 16:58",
            "-",
            "",
            "其它关联权益",
            13402,
            "03:43:22",
            4384,
            "01:13:04",
            4141,
            "01:09:01",
            243,
            "00:04:03",
            "\t2026-05-18 20:58:34",
            "\t2026-05-19 13:00:36",
            "暂不支持筛选",
            "否",
            "是",
            "2",
            "0.00",
        ])
        try:
            rows = parse_xlsx(path)
        finally:
            os.unlink(path)

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "小鹅昵称")
        self.assertEqual(rows[0]["real_name"], "真实姓名")
        self.assertEqual(rows[0]["phone"], "15157120645")
        self.assertEqual(rows[0]["status"], "其它关联权益")
        self.assertEqual(rows[0]["stay_sec"], 13402)
        self.assertEqual(rows[0]["total_sec"], 4384)
        self.assertEqual(rows[0]["live_sec"], 4141)
        self.assertEqual(rows[0]["replay_sec"], 243)
        self.assertEqual(rows[0]["is_attended"], "是")
        self.assertEqual(rows[0]["comments"], 2)

    def test_match_students_uses_bound_phone_account_no_before_order_phone(self):
        parsed_rows = [{"name": "小鹅昵称", "real_name": "", "phone": "15157120645"}]
        existing_students = [
            {
                "id": 1,
                "phone": "13800000000",
                "account_no": "15157120645",
                "parent_name": "家长A",
            }
        ]

        rows = match_students(parsed_rows, existing_students)

        self.assertEqual(rows[0]["match_status"], "matched")
        self.assertEqual(rows[0]["matched_student_id"], 1)


if __name__ == "__main__":
    unittest.main()
