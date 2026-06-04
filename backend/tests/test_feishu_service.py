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
                "测试报告",
                "正文",
            )
        finally:
            feishu._post_json = original_post_json

        create_call = next(call for call in calls if call["url"].endswith("/docx/v1/documents"))
        self.assertEqual(result.document_id, "doc_token")
        self.assertEqual(create_call["payload"]["folder_token"], "fldtarget123")
        self.assertIsNone(create_call["params"])


if __name__ == "__main__":
    unittest.main()
