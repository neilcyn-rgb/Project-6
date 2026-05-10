"""Source adapters and the ingest pipeline.

Each adapter implements `SourceAdapter` (see base.py): a three-stage
fetch → parse → normalize discipline. Failures at each stage are
isolated and DLQ'd so a single broken feed never silently corrupts the
rest of ingest.
"""
