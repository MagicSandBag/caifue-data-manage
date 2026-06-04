import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import services.feishu as feishu


class FeishuServiceTest(unittest.TestCase):
    def test_normalize_folder_token_extracts_token_from_url(self):
        token = feishu.normalize_folder_token(
            "https://example.feishu.cn/drive/folder/HSkjfCum0lDl68doCuocZHBjnAd?from=space"
        )

        self.assertEqual(token, "HSkjfCum0lDl68doCuocZHBjnAd")

    def test_create_document_passes_folder_token_in_body(self):
        calls = []
        original_post_json = feishu._post_json

        def fake_post_json(url, payload, headers=None, params=None):
            calls.append({
                "url": url,
                "payload": payload,
                "headers": headers,
                "params": params,
            })
            if url.endswith("/auth/v3/tenant_access_token/internal"):
                return {"tenant_access_token": "tenant-token"}
            if url.endswith("/docx/v1/documents"):
                return {
                    "data": {
                        "document": {
                            "document_id": "doc_token",
                            "url": "https://example.feishu.cn/docx/doc_token",
                        }
                    }
                }
            if "/children" in url:
                return {"data": {}}
            return {}

        feishu._post_json = fake_post_json
        try:
            result = feishu.create_report_document(
                "cli_xxx",
                "secret",
                "https://example.feishu.cn/drive/folder/fldtarget123",
                "Report",
                "Body",
            )
        finally:
            feishu._post_json = original_post_json

        create_call = next(call for call in calls if call["url"].endswith("/docx/v1/documents"))
        self.assertEqual(result.document_id, "doc_token")
        self.assertEqual(create_call["payload"]["folder_token"], "fldtarget123")
        self.assertIsNone(create_call["params"])

    def test_create_document_writes_rendered_markdown_blocks(self):
        calls = []
        original_post_json = feishu._post_json

        def fake_post_json(url, payload, headers=None, params=None):
            calls.append({
                "url": url,
                "payload": payload,
                "headers": headers,
                "params": params,
            })
            if url.endswith("/docx/v1/documents"):
                return {
                    "data": {
                        "document": {
                            "document_id": "doc_token",
                            "url": "https://example.feishu.cn/docx/doc_token",
                        }
                    }
                }
            return {"data": {}}

        feishu._post_json = fake_post_json
        try:
            feishu.create_report_document_with_access_token(
                "user-token",
                "",
                "Report",
                "# Weekly\n\n- Completion improved",
            )
        finally:
            feishu._post_json = original_post_json

        append_call = next(call for call in calls if "/children" in call["url"])
        children = append_call["payload"]["children"]
        self.assertEqual(children[0]["block_type"], 3)
        self.assertEqual(children[1]["block_type"], 12)
        self.assertNotIn("# Weekly", str(children))

    def test_render_markdown_blocks_removes_markdown_syntax(self):
        blocks = feishu._render_markdown_blocks(
            "# Weekly\n\n"
            "## Summary\n\n"
            "- Completion improved\n"
            "1. Follow high-risk students\n\n"
            "> Focus on low-attendance students\n\n"
            "| Metric | Value |\n"
            "| --- | --- |\n"
            "| Completion | 80% |\n"
        )
        contents = []
        for block in blocks:
            if block["block_type"] == 31:
                continue
            rich_text = next(value for key, value in block.items() if key != "block_type")
            contents.append(rich_text["elements"][0]["text_run"]["content"])

        self.assertEqual(contents, [
            "Weekly",
            "Summary",
            "Completion improved",
            "Follow high-risk students",
            "Focus on low-attendance students",
        ])
        self.assertEqual(blocks[0]["block_type"], 3)
        self.assertEqual(blocks[1]["block_type"], 4)
        self.assertEqual(blocks[2]["block_type"], 12)
        self.assertEqual(blocks[3]["block_type"], 13)
        self.assertEqual(blocks[4]["block_type"], 15)
        self.assertEqual(blocks[5]["block_type"], 31)

    def test_render_markdown_table_as_feishu_table_blocks(self):
        blocks = feishu._render_markdown_blocks(
            "| Metric | Value |\n"
            "| --- | --- |\n"
            "| Completion | 80% |\n"
        )

        self.assertEqual(len(blocks), 1)
        table = blocks[0]
        self.assertEqual(table["block_type"], 31)
        self.assertEqual(table["table"]["property"]["row_size"], 2)
        self.assertEqual(table["table"]["property"]["column_size"], 2)
        self.assertEqual(len(table["children"]), 4)
        first_cell = table["_descendants"][0]
        first_cell_text = table["_descendants"][1]
        self.assertEqual(first_cell["block_type"], 32)
        self.assertEqual(first_cell["children"], [first_cell_text["block_id"]])
        self.assertEqual(first_cell_text["text"]["elements"][0]["text_run"]["content"], "Metric")

    def test_create_document_writes_tables_with_descendant_api(self):
        calls = []
        original_post_json = feishu._post_json

        def fake_post_json(url, payload, headers=None, params=None):
            calls.append({
                "url": url,
                "payload": payload,
                "headers": headers,
                "params": params,
            })
            if url.endswith("/docx/v1/documents"):
                return {
                    "data": {
                        "document": {
                            "document_id": "doc_token",
                            "url": "https://example.feishu.cn/docx/doc_token",
                        }
                    }
                }
            return {"data": {}}

        feishu._post_json = fake_post_json
        try:
            feishu.create_report_document_with_access_token(
                "user-token",
                "",
                "Report",
                "| Metric | Value |\n| --- | --- |\n| Completion | 80% |\n",
            )
        finally:
            feishu._post_json = original_post_json

        append_call = next(call for call in calls if call["url"].endswith("/descendant"))
        self.assertEqual(len(append_call["payload"]["children_id"]), 1)
        self.assertEqual(append_call["payload"]["descendants"][0]["block_type"], 31)
        self.assertEqual(append_call["payload"]["descendants"][1]["block_type"], 32)


if __name__ == "__main__":
    unittest.main()
