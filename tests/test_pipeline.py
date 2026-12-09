import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from src.ai_extractor import AIExtractor, ExtractedResource
from src.config import CATEGORIES
from src.link_resolver import LinkResolver
from src.obsidian_writer import ObsidianWriter
from src.reel_downloader import ReelData, ReelDownloader
from src.web_extractor import WebExtractor


class TestLinkResolver(unittest.TestCase):
    def test_unshorten_skips_non_http_and_empty_inputs(self):
        resolver = LinkResolver()
        self.assertEqual(resolver.unshorten_url(""), "")
        self.assertEqual(resolver.unshorten_url("not-a-url"), "not-a-url")

    def test_unshorten_resolves_redirect_via_session(self):
        resolver = LinkResolver()
        mock_resp = MagicMock(url="https://github.com/example/repo")
        resolver.session.head = MagicMock(return_value=mock_resp)

        resolved = resolver.unshorten_url("https://bit.ly/demo-link")
        self.assertEqual(resolved, "https://github.com/example/repo")
        resolver.session.head.assert_called_once_with(
            "https://bit.ly/demo-link", allow_redirects=True, timeout=8
        )

    def test_search_official_link_rejects_generic_names(self):
        resolver = LinkResolver()
        self.assertIsNone(resolver.search_official_link(""))
        self.assertIsNone(resolver.search_official_link("unknown"))
        self.assertIsNone(resolver.search_official_link("This Tool"))


class TestWebExtractor(unittest.TestCase):
    def test_select_primary_and_bonus_urls_handles_empty_and_single(self):
        extractor = WebExtractor()
        self.assertEqual(extractor.select_primary_and_bonus_urls([]), ("", []))
        self.assertEqual(
            extractor.select_primary_and_bonus_urls(["https://example.com"]),
            ("https://example.com", []),
        )

    def test_unshorten_preserves_twitter_and_x_links(self):
        extractor = WebExtractor()
        x_url = "https://x.com/builder/status/1234567890"
        self.assertEqual(extractor.unshorten(x_url), x_url)


class TestObsidianWriterAndModels(unittest.TestCase):
    def test_sanitize_filename_removes_windows_invalid_chars(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            writer = ObsidianWriter(vault_path=Path(tmpdir))
            sanitized = writer._sanitize_filename('AI: Agent / Framework? <v2> *Test*')
            self.assertEqual(sanitized, "AI Agent  Framework v2 Test")
            self.assertEqual(writer._sanitize_filename("///"), "Untitled Resource")

    def test_format_badges_with_values_and_fallback(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            writer = ObsidianWriter(vault_path=Path(tmpdir))
            self.assertEqual(writer._format_badges([]), "`General`")
            self.assertEqual(
                writer._format_badges(["CLI", "Agent", "Python", "Extra"]),
                "`CLI` `Agent` `Python`",
            )

    def test_save_resource_writes_note_into_expected_category_folder(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            writer = ObsidianWriter(vault_path=Path(tmpdir))
            resource = ExtractedResource(
                category="AI-Agents",
                resource_name="Open Agent Spec",
                website_url="https://example.com/open-agent-spec",
                summary="Open standard for reproducible AI agent workflows.",
                humanized_use_case="Standardize agent workflows with portable markdown definitions.",
                sub_categories=["Agent", "Spec"],
                key_features=["Portable format", "Open source"],
                actionable_steps=["Clone repo", "Run test suite"],
                tags=["ai agents", "tooling"],
                confidence="High",
            )
            reel = ReelData(
                url="https://www.instagram.com/reel/ABC123/",
                creator="test_creator",
                caption="Check out Open Agent Spec",
            )
            self.assertEqual(ReelDownloader().extract_shortcode(reel.url), "ABC123")

            out_path = writer.save_resource(resource, reel)
            self.assertTrue(out_path.exists())
            self.assertEqual(out_path.parent.name, CATEGORIES["AI-Agents"])
            content = out_path.read_text(encoding="utf-8")
            self.assertIn('title: "Open Agent Spec"', content)
            self.assertIn("Standardize agent workflows", content)

    def test_ai_extractor_post_process_normalizes_unknown_category(self):
        extractor = AIExtractor()
        extractor.gemini_key = ""
        extractor.nvidia_key = ""
        extractor.resolver.search_official_link = MagicMock(return_value=None)

        resource = ExtractedResource(
            category="InvalidCategory",
            resource_type="Course",
            resource_name="Systems Engineering 101",
            website_url="https://example.edu/course",
            summary="Structured systems curriculum.",
        )
        processed = extractor._post_process(resource)
        self.assertEqual(processed.category, "Roadmaps")
        self.assertIn("Course", processed.sub_categories)


if __name__ == "__main__":
    unittest.main()
