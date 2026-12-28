"""Shared locations for the report, application, and previously recorded evidence."""
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
DOCUMENT = SCRIPTS.parent
REPOSITORY = DOCUMENT.parent
PROJECT = REPOSITORY / 'now'
ASSETS = DOCUMENT / 'report-assets'


def evidence_path(name):
    """Read archived manifest paths without rewriting the original evidence."""
    name = name.replace('\\', '/')
    if name.startswith('docs/report-assets/'):
        return ASSETS / name.removeprefix('docs/report-assets/')
    if name.startswith('scripts/report/'):
        return SCRIPTS / name.removeprefix('scripts/report/')
    if name.startswith(('frontend/', 'backend/')):
        return PROJECT / name
    return REPOSITORY / name
