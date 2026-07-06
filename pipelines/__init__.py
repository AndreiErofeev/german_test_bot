"""BAMF Einbürgerungstest catalog ingestion pipeline.

See content/README.md for the source route, provenance, and JSON schema.
These modules pull from BAMF (PDF + interactive portal) and are run once to
produce the versioned data in content/. CI never runs them — it validates the
committed content/questions.json instead (tests/test_content.py).
"""
