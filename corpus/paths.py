"""The corpus package's path spine: every derivation of a
package or repository path in one home. Consumers import the
derived paths; no module climbs for its own root."""

import pathlib

PACKAGE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parent
SCHEMA_PATH = PACKAGE_DIR / "schema.json"
