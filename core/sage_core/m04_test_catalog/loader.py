"""Imports the catalog data files when core-api starts (SDD 5.4).

The import adds and updates tests. It never deletes a test and never changes
the enabled flag of a test that is already in the database.
"""

import logging
import uuid
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from sage_core.models import Tactic, Technique, TechniqueTactic, Test

logger = logging.getLogger(__name__)


def import_catalog(db: Session, folder: Path) -> int:
    attack = yaml.safe_load((folder / "attack.yaml").read_text(encoding="utf-8"))
    version = f"ART {attack['atomic_red_team_commit'][:12]}, ATT&CK {attack['attack_version']}"

    for order, (tactic_id, name) in enumerate(attack["tactics"].items(), start=1):
        db.merge(Tactic(tactic_id=tactic_id, name=name, matrix_order=order))
    # Parents first, because a sub-technique refers to its parent.
    for technique_id, data in sorted(attack["techniques"].items()):
        parent = technique_id.split(".")[0] if "." in technique_id else None
        db.merge(Technique(technique_id=technique_id, name=data["name"], parent_id=parent))
        db.flush()
        for tactic_id in data["tactics"]:
            db.merge(TechniqueTactic(technique_id=technique_id, tactic_id=tactic_id))

    files = sorted((folder / "tests").glob("*.yaml"))
    for file in files:
        data = yaml.safe_load(file.read_text(encoding="utf-8"))
        db.merge(Test(**data | {"test_guid": uuid.UUID(data["test_guid"]), "catalog_version": version}))
    db.commit()
    logger.info("catalog imported: %d tests (%s)", len(files), version)
    return len(files)
