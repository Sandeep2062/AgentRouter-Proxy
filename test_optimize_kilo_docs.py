import os
import shutil
import tempfile
import unittest

import optimize_kilo_docs as o


class OptimizeKiloDocsTests(unittest.TestCase):
    def test_extract_clean_url(self):
        self.assertEqual(
            o.extract_clean_url("https://kilo.ai/docs"),
            "https://kilo.ai/docs"
        )
        self.assertEqual(
            o.extract_clean_url("[https://kilo.ai/docs](https://kilo.ai/docs)"),
            "https://kilo.ai/docs"
        )
        self.assertEqual(
            o.extract_clean_url("[Getting Started](https://kilo.ai/docs/getting-started)"),
            "https://kilo.ai/docs/getting-started"
        )
        self.assertEqual(
            o.extract_clean_url("   https://kilo.ai/docs/code-with-ai   \n"),
            "https://kilo.ai/docs/code-with-ai"
        )

    def test_slugify(self):
        self.assertEqual(o.slugify("https://kilo.ai/docs"), "overview-index")
        self.assertEqual(o.slugify("https://kilo.ai/docs/"), "overview-index")
        self.assertEqual(
            o.slugify("https://kilo.ai/docs/getting-started"),
            "source-getting-started"
        )
        # Should also work if url is wrapped in markdown link
        self.assertEqual(
            o.slugify("[https://kilo.ai/docs/getting-started](https://kilo.ai/docs/getting-started)"),
            "source-getting-started"
        )
        self.assertEqual(
            o.slugify("[Setup](https://kilo.ai/docs/getting-started/setup)"),
            "source-getting-started-setup"
        )

    def test_clean_title(self):
        self.assertEqual(o.clean_title("# Introduction to Kilo Code"), "Introduction to Kilo Code")
        self.assertEqual(o.clean_title("## [Using Modes](https://kilo.ai/docs/modes)"), "Using Modes")
        self.assertEqual(o.clean_title("### ✨ Features"), "✨ Features")

    def test_categorize(self):
        self.assertEqual(o.categorize("https://kilo.ai/docs"), "0. Overview & Core Documentation")
        self.assertEqual(
            o.categorize("https://kilo.ai/docs/getting-started/installing"),
            "1. Getting Started & Setup"
        )
        self.assertEqual(
            o.categorize("https://kilo.ai/docs/automate/mcp/overview"),
            "5. Automation & MCP Tools"
        )
        # Markdown link input should not break categorization
        self.assertEqual(
            o.categorize("[https://kilo.ai/docs/gateway/quickstart](https://kilo.ai/docs/gateway/quickstart)"),
            "8. Kilo AI Gateway"
        )
        self.assertEqual(
            o.categorize("https://kilo.ai/docs/unknown-section/page"),
            "11. Other Guides"
        )

    def test_idempotent_multi_run_and_backup(self):
        sample_scrape = """
Crawl header noise

# Source: https://kilo.ai/docs

# Kilo Documentation
Welcome to Kilo documentation.
Copy page
Footer noise

# Source: https://kilo.ai/docs/getting-started

# Introduction to Kilo Code
Getting started guide.
Open markdown
Footer noise

# Source: https://kilo.ai/docs/gateway/quickstart

# Gateway Quickstart
Fast setup for gateway.
Copy page
Footer noise
"""
        with tempfile.TemporaryDirectory() as td:
            doc_path = os.path.join(td, "docs_kilo.md")
            raw_path = os.path.join(td, "docs_kilo.raw.md")

            with open(doc_path, "w", encoding="utf-8") as f:
                f.write(sample_scrape)

            # First run: should backup raw to raw_path and write optimized doc_path
            self.assertFalse(os.path.exists(raw_path))
            o.process(output_path=doc_path, raw_backup_path=raw_path)
            self.assertTrue(os.path.exists(raw_path))
            self.assertTrue(os.path.exists(doc_path))

            with open(raw_path, "r", encoding="utf-8") as f:
                raw_backup_content = f.read()
            self.assertEqual(raw_backup_content, sample_scrape)

            with open(doc_path, "r", encoding="utf-8") as f:
                first_run_content = f.read()

            self.assertIn("### 0. Overview & Core Documentation", first_run_content)
            self.assertIn("### 1. Getting Started & Setup", first_run_content)
            self.assertIn("### 8. Kilo AI Gateway", first_run_content)
            self.assertNotIn("11. Other Guides", first_run_content)

            # Second run: must use raw_path, leave raw_path unchanged, and produce identical result
            o.process(output_path=doc_path, raw_backup_path=raw_path)
            with open(doc_path, "r", encoding="utf-8") as f:
                second_run_content = f.read()

            self.assertEqual(first_run_content, second_run_content)

            # Third run: verify ongoing idempotency
            o.process(output_path=doc_path, raw_backup_path=raw_path)
            with open(doc_path, "r", encoding="utf-8") as f:
                third_run_content = f.read()

            self.assertEqual(first_run_content, third_run_content)

    def test_run_on_already_optimized_input(self):
        """Even if run on an already-optimized file, URLs, anchors, and categories remain clean."""
        with tempfile.TemporaryDirectory() as td:
            doc_path = os.path.join(td, "docs_kilo.md")
            raw_path = os.path.join(td, "docs_kilo.raw.md")

            # Simulate starting with an already-optimized file format
            optimized_sample = """# Kilo Code Official Documentation (Knowledge Base)

## Table of Contents

### 1. Getting Started & Setup
- [Introduction to Kilo Code](#source-getting-started) — `https://kilo.ai/docs/getting-started`

---

<a id="source-getting-started"></a>
# Source: [https://kilo.ai/docs/getting-started](https://kilo.ai/docs/getting-started)

# Introduction to Kilo Code
Getting started body text.

---
"""
            with open(doc_path, "w", encoding="utf-8") as f:
                f.write(optimized_sample)

            o.process(output_path=doc_path, raw_backup_path=raw_path)

            with open(doc_path, "r", encoding="utf-8") as f:
                content = f.read()

            self.assertIn("### 1. Getting Started & Setup", content)
            self.assertNotIn("11. Other Guides", content)
            self.assertIn("# Source: [https://kilo.ai/docs/getting-started](https://kilo.ai/docs/getting-started)", content)
            # Ensure anchor tags are not duplicated
            self.assertEqual(content.count('<a id="source-getting-started"></a>'), 1)


if __name__ == "__main__":
    unittest.main()
