"""Validation tests for hand-authored golden case data files (TRU-003)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from yourguilty.truth.publish import verify_no_hidden_fields
from yourguilty.truth.schemas import HIDDEN_ONLY_FIELD_NAMES, CaseBundle, TruthPackage
from yourguilty.truth.validators import assert_truth_package_valid

GOLDEN_DIR = Path(__file__).resolve().parents[2] / "cases" / "golden_001"


def test_golden_case_files_exist_and_validate() -> None:
    truth_path = GOLDEN_DIR / "truth" / "truth_package.json"
    bundle_path = GOLDEN_DIR / "bundle" / "case_bundle.json"
    labels_path = GOLDEN_DIR / "labels" / "eval_labels.json"

    assert truth_path.is_file()
    assert bundle_path.is_file()
    assert labels_path.is_file()

    truth_pkg = TruthPackage.model_validate_json(truth_path.read_text(encoding="utf-8"))
    report = assert_truth_package_valid(truth_pkg)
    assert report.is_valid
    assert report.errors == ()

    bundle = CaseBundle.model_validate_json(bundle_path.read_text(encoding="utf-8"))
    verify_no_hidden_fields(bundle, label="golden_case_bundle")

    # Every bundle evidence item has a matching EvidenceOrigin with >=1 origin_event_id.
    origins_by_id = {origin.evidence_id: origin for origin in truth_pkg.evidence_origins}
    assert {item.evidence_id for item in bundle.evidence} == set(origins_by_id.keys())
    assert all(len(origin.origin_event_ids) >= 1 for origin in origins_by_id.values())

    # Composition matches TRU-003 objective.
    roles = [c.role for c in bundle.characters]
    assert roles.count("witness") == 3
    assert roles.count("suspect") == 1
    assert len(bundle.evidence) == 10
    assert sum(1 for item in bundle.evidence if item.media_type.value == "image") == 2
    assert len(truth_pkg.planted_contradictions) == 3

    # Belief-vs-truth coverage includes accurate, mistaken, partial, and fabricated.
    relations = {b.relation_to_truth for b in truth_pkg.belief_records}
    assert {"accurate", "mistaken", "partial", "fabricated"} <= relations


def test_golden_bundle_hashes_match_and_contain_zero_truth_fields() -> None:
    bundle_dir = GOLDEN_DIR / "bundle"
    raw_bundle = json.loads((bundle_dir / "case_bundle.json").read_text(encoding="utf-8"))
    bundle = CaseBundle.model_validate(raw_bundle)

    # Raw JSON keys must never include any hidden-only field name.
    verify_no_hidden_fields(raw_bundle)
    raw_text = json.dumps(raw_bundle)
    for field_name in HIDDEN_ONLY_FIELD_NAMES:
        assert f'"{field_name}"' not in raw_text

    # Every file hash in manifest matches the exact file bytes on disk.
    for rel_path, expected_sha in bundle.manifest.file_hashes.items():
        data = (bundle_dir / rel_path).read_bytes()
        assert hashlib.sha256(data).hexdigest() == expected_sha

    for item in bundle.evidence:
        assert bundle.manifest.file_hashes[item.file_path] == item.sha256

    bundle_hash_input = json.dumps(bundle.manifest.file_hashes, sort_keys=True).encode("utf-8")
    assert hashlib.sha256(bundle_hash_input).hexdigest() == bundle.manifest.bundle_sha256
    assert (bundle_dir / "evidence" / "ev_09_gate_cctv.png").read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )
    assert (bundle_dir / "evidence" / "ev_10_locker_photo.png").read_bytes().startswith(
        b"\x89PNG\r\n\x1a\n"
    )
