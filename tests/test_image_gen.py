#!/usr/bin/env python3
"""Unit tests for Gemini Web generated-image extraction, download, MCP blocks & CLI summary."""

from __future__ import annotations

import base64
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import agx_cli as ga  # noqa: E402
import image_gen as ig  # noqa: E402
import mcp_server as ms  # noqa: E402


def _make_png(width: int = 16, height: int = 12) -> bytes:
    """Minimal valid-header PNG bytes for sniffing and dimension tests."""
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00" + struct.pack(">I", 0) + b"IEND\xaeB`\x82"


def _make_gif(width: int = 20, height: int = 10) -> bytes:
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00;"


def _make_jpeg(width: int = 640, height: int = 480) -> bytes:
    sof0 = b"\xff\xc0" + struct.pack(">HBHH", 11, 8, height, width) + b"\x01\x01\x11\x00"
    return b"\xff\xd8" + sof0 + b"\xff\xd9"


def _make_webp_vp8x(width: int = 512, height: int = 384) -> bytes:
    payload = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    return b"RIFF" + struct.pack("<I", 4 + 8 + len(payload)) + b"WEBP" + b"VP8X" + struct.pack("<I", len(payload)) + payload


class ImageGenUnitTests(unittest.TestCase):
    def test_url_allowlist_and_placeholders(self) -> None:
        self.assertTrue(ig.is_placeholder_url("https://googleusercontent.com/image_generation_content/0"))
        self.assertTrue(ig.is_placeholder_url("https://googleusercontent.com/image_content/12_34/"))
        self.assertFalse(ig.is_allowed_google_image_url("https://googleusercontent.com/image_generation_content/0"))

        self.assertTrue(ig.is_allowed_google_image_url("https://lh3.googleusercontent.com/rd-gg/abc=s0"))
        self.assertTrue(ig.is_allowed_google_image_url("https://lh3.ggpht.com/abc"))
        self.assertTrue(ig.is_allowed_google_image_url("https://contribution.usercontent.google.com/download?c=1"))
        self.assertTrue(ig.is_allowed_google_image_url("https://photos.fife.usercontent.google.com/pw/abc"))
        self.assertTrue(ig.is_allowed_google_image_url("https://drive.google.com/drive-usercontent/abc"))

        self.assertFalse(ig.is_allowed_google_image_url("http://lh3.googleusercontent.com/abc"))
        self.assertFalse(ig.is_allowed_google_image_url("https://evil.example.com/a.png"))
        self.assertFalse(ig.is_allowed_google_image_url("https://127.0.0.1/secret.png"))
        self.assertFalse(ig.is_allowed_google_image_url("https://user:pass@lh3.googleusercontent.com/abc"))
        self.assertFalse(ig.is_allowed_google_image_url("https://drive.google.com/file/d/123"))

    def test_dimension_parsers(self) -> None:
        self.assertEqual(ig.read_image_dimensions(_make_png(1024, 768), "image/png"), (1024, 768))
        self.assertEqual(ig.read_image_dimensions(_make_gif(320, 240), "image/gif"), (320, 240))
        self.assertEqual(ig.read_image_dimensions(_make_jpeg(800, 600), "image/jpeg"), (800, 600))
        self.assertEqual(ig.read_image_dimensions(_make_webp_vp8x(512, 384), "image/webp"), (512, 384))

    def test_extract_inline_image_generation_output_and_nested_carousel(self) -> None:
        png = _make_png(32, 24)
        b64 = base64.b64encode(png).decode("ascii")
        resp = {
            "selectedParsedResponse": {
                "constrainedChildren": [
                    {
                        "__typename": "assistant_boq_bard_application_ast_Carousel",
                        "constrainedChildren": [
                            {
                                "__typename": "assistant_boq_bard_application_ast_ImageGenerationOutput",
                                "generatedImageContent": [
                                    {
                                        "imageId": "img_001",
                                        "image": {
                                            "imageBytes": b64,
                                            "fileAttachment": {
                                                "referenceId": "ref_001",
                                                "name": "red_mug.png",
                                                "mimeType": "image/png",
                                                "servingUrls": {
                                                    "downloadUrl": "https://lh3.googleusercontent.com/rd-gg/red_mug=d",
                                                    "previewUrl": "https://lh3.googleusercontent.com/rd-gg/red_mug=s1024",
                                                },
                                            },
                                        },
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        }
        imgs = ig.extract_generated_images_from_response(resp)
        self.assertEqual(len(imgs), 1)
        self.assertEqual(imgs[0]["image_id"], "img_001")
        self.assertEqual(imgs[0]["reference_id"], "ref_001")
        self.assertEqual(imgs[0]["mime_type"], "image/png")
        self.assertTrue(imgs[0]["inline_base64"])
        self.assertEqual(imgs[0]["url_candidates"][0]["source"], "download_url")

    def test_extract_image_file_and_dedupe_across_stream_frames(self) -> None:
        frame1 = {
            "data": {
                "generate": {
                    "phase": "STREAMING",
                    "conversationId": "c_1234567890abcdef",
                    "requestId": "r_1111111111111111",
                    "turn": {
                        "response": {
                            "selectedResponseId": "rc_2222222222222222",
                            "selectedParsedResponse": {
                                "constrainedChildren": [
                                    {
                                        "__typename": "assistant_boq_bard_application_ast_ImageGenerationOutput",
                                        "generatedImageContent": [
                                            {
                                                "imageId": "img_stream",
                                                "image": {
                                                    "fileAttachment": {
                                                        "servingUrl": "https://googleusercontent.com/image_generation_content/0",
                                                    }
                                                },
                                            }
                                        ],
                                    }
                                ]
                            },
                        }
                    },
                }
            }
        }
        frame2 = {
            "data": {
                "generate": {
                    "phase": "COMPLETED",
                    "conversationId": "c_1234567890abcdef",
                    "requestId": "r_1111111111111111",
                    "turn": {
                        "response": {
                            "selectedResponseId": "rc_2222222222222222",
                            "selectedParsedResponse": {
                                "constrainedChildren": [
                                    {
                                        "__typename": "assistant_boq_bard_application_ast_ImageGenerationOutput",
                                        "generatedImageContent": [
                                            {
                                                "imageId": "img_stream",
                                                "image": {
                                                    "fileAttachment": {
                                                        "mimeType": "image/jpeg",
                                                        "servingUrls": {
                                                            "downloadUrl": "https://lh3.googleusercontent.com/rd-gg/final=d",
                                                        },
                                                    }
                                                },
                                            }
                                        ],
                                    },
                                    {
                                        "__typename": "assistant_boq_bard_application_ast_ImageFile",
                                        "renderableFile": {
                                            "fileAttachment": {
                                                "name": "variant.png",
                                                "mimeType": "image/png",
                                                "servingUrl": "https://lh3.googleusercontent.com/rd-gg/variant=s0",
                                            }
                                        },
                                    },
                                ]
                            },
                        }
                    },
                }
            }
        }
        summary = ga.summarize_graphql_items([frame1, frame2], {}, persist_conversation=False)
        imgs = summary["generated_images"]
        self.assertEqual(len(imgs), 2)
        self.assertEqual(imgs[0]["image_id"], "img_stream")
        self.assertEqual(imgs[0]["placeholder_urls"], ["https://googleusercontent.com/image_generation_content/0"])
        self.assertEqual(imgs[0]["url_candidates"][0]["url"], "https://lh3.googleusercontent.com/rd-gg/final=d")
        self.assertEqual(imgs[1]["kind"], "image_file")

    def test_materialize_inline_and_download_fallback_and_html_rejection(self) -> None:
        png = _make_png(48, 36)
        jpg = _make_jpeg(640, 480)
        with tempfile.TemporaryDirectory() as td:
            out_dir = Path(td)
            entries = [
                {
                    "kind": "image_generation_output",
                    "image_id": "inline_1",
                    "inline_base64": base64.b64encode(png).decode("ascii"),
                    "mime_type": "image/png",
                    "url_candidates": [],
                    "placeholder_urls": [],
                },
                {
                    "kind": "image_generation_output",
                    "image_id": "dl_1",
                    "inline_base64": "",
                    "mime_type": "image/jpeg",
                    "url_candidates": [
                        {"url": "https://lh3.googleusercontent.com/rd-gg/bad=d", "source": "download_url"},
                        {"url": "https://lh3.googleusercontent.com/rd-gg/good=s0", "source": "preview_url"},
                    ],
                    "placeholder_urls": [],
                },
            ]

            def fake_download(url: str, *, cookie_str: str = "", mime_hint: str = "", timeout: int = 30):
                if "bad=" in url:
                    raise ValueError("Response is not a valid raster image (Content-Type: text/html).")
                return jpg, "image/jpeg"

            with mock.patch.object(ig, "download_google_image_bytes", side_effect=fake_download):
                mat = ig.materialize_generated_images(entries, cookie_str="SID=fake", conversation_id="c_test", out_dir=out_dir)

            self.assertEqual(len(mat), 2)
            self.assertTrue(Path(mat[0]["path"]).is_file())
            self.assertEqual((mat[0]["width"], mat[0]["height"]), (48, 36))
            self.assertEqual(mat[0]["source"], "inline_bytes")

            self.assertTrue(Path(mat[1]["path"]).is_file())
            self.assertEqual((mat[1]["width"], mat[1]["height"]), (640, 480))
            self.assertEqual(mat[1]["source"], "preview_url")
            self.assertNotIn("inline_base64", mat[0])

            # summary_is_failure must accept image-only turns with empty text
            self.assertFalse(ga.summary_is_failure({"text": "", "generated_images": mat, "phases": ["COMPLETED"]}, http_status="200"))

            # MCP image block loader
            blocks = ig.load_mcp_image_blocks(mat)
            self.assertEqual(len(blocks), 2)
            self.assertEqual(blocks[0]["type"], "image")
            self.assertEqual(blocks[0]["mimeType"], "image/png")
            self.assertEqual(base64.b64decode(blocks[0]["data"]), png)

    def test_mcp_handle_tools_call_appends_generated_image_blocks(self) -> None:
        png = _make_png(10, 10)
        with tempfile.TemporaryDirectory() as td:
            img_path = Path(td) / "gen_test.png"
            img_path.write_bytes(png)
            fake_result = {
                "task_id": "gt_1",
                "status": "completed",
                "display_text": "",
                "generated_images": [
                    {
                        "index": 1,
                        "mime_type": "image/png",
                        "bytes": len(png),
                        "path": str(img_path),
                    }
                ],
            }
            req = {
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": "agx_task_status", "arguments": {"task_id": "gt_1"}},
            }
            with mock.patch.dict(ms._TOOL_HANDLERS, {"agx_task_status": lambda _args: fake_result}):
                resp = ms._handle_jsonrpc_message(req)
            content = resp["result"]["content"]
            self.assertEqual(len(content), 2)
            self.assertEqual(content[0]["type"], "text")
            self.assertEqual(content[1]["type"], "image")
            self.assertEqual(content[1]["mimeType"], "image/png")
            self.assertEqual(base64.b64decode(content[1]["data"]), png)

    def test_build_graphql_payloads_image_mode_disables_is_agent_chat(self) -> None:
        import argparse

        args = argparse.Namespace(
            model="auto",
            mode_id=None,
            effort="standard",
            feature_mode="image_gen",
            routing_variant_id=None,
            dm=False,
            cont=False,
            conversation_id=None,
            parent_request_id=None,
            parent_response_id=None,
        )
        req_obj, _vars, meta = ga.build_graphql_payloads("Draw a red mug", "turn-1", args, {})
        self.assertEqual(req_obj["userSelectedFeatureMode"], "FEATURE_MODE_IMAGE_GENERATION")
        self.assertFalse(req_obj["isAgentChat"])
        self.assertEqual(meta["feature_enum"], "FEATURE_MODE_IMAGE_GENERATION")

    def test_slim_cookie_strips_osid_and_prefers_fullres_ggdl(self) -> None:
        raw_ck = "SID=aaa; OSID=secret1; __Secure-OSID=secret2; COMPASS=xyz; __Secure-1PSID=bbb; SAPISID=ccc"
        slim = ig._slim_google_image_cookie(raw_ck)
        self.assertIn("SID=aaa", slim)
        self.assertIn("__Secure-1PSID=bbb", slim)
        self.assertIn("SAPISID=ccc", slim)
        self.assertNotIn("OSID=", slim)
        self.assertNotIn("__Secure-OSID=", slim)
        self.assertNotIn("COMPASS=", slim)

        ggdl = "https://lh3.googleusercontent.com/gg-dl/AHlF8ZtestToken"
        self.assertEqual(ig._prefer_fullres_google_image_url(ggdl), [ggdl + "=s0", ggdl])
        self.assertEqual(
            ig._prefer_fullres_google_image_url(ggdl, authuser="3"),
            [ggdl + "=s0?authuser=3", ggdl + "=s0", ggdl + "?authuser=3", ggdl],
        )
        self.assertEqual(ig._prefer_fullres_google_image_url(ggdl + "=s512"), [ggdl + "=s512"])
        self.assertEqual(
            ig._prefer_fullres_google_image_url("https://lh3.googleusercontent.com/rd-gg/other=d"),
            ["https://lh3.googleusercontent.com/rd-gg/other=d"],
        )


if __name__ == "__main__":
    unittest.main()
