"""
Pytest configuration for URL Shortener API.

Sets test environment variables before any application module is imported,
so test collection works regardless of test file order.
"""

import os

os.environ.setdefault("GRIST_API_KEY", "test_api_key")
os.environ.setdefault("GRIST_DOC_ID", "test_doc_id")
os.environ.setdefault("GRIST_TABLE_NAME", "test_table")
