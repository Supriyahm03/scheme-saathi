"""Seed loader for exactly 30 verified Government Schemes (20 Central + 10 Karnataka)."""

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database.seed.central_schemes import CENTRAL_SCHEMES
from database.seed.karnataka_schemes import KARNATAKA_SCHEMES
from app.extensions import db
from app.models import (
    Scheme,
    SchemeEligibilityRule,
    SchemeDocument,
    SchemeSource,
    SchemeVersion,
)

ALL_SEED_SCHEMES = CENTRAL_SCHEMES + KARNATAKA_SCHEMES


def seed_schemes(force_update: bool = False) -> dict:
    """Insert or optionally update the 30 official seed schemes."""
    created = 0
    skipped = 0

    for item in ALL_SEED_SCHEMES:
        existing = Scheme.query.filter_by(scheme_code=item["scheme_code"]).first()
        if existing and not force_update:
            skipped += 1
            continue

        if existing and force_update:
            db.session.delete(existing)
            db.session.flush()

        scheme = Scheme(
            scheme_code=item["scheme_code"],
            name_en=item["name_en"],
            name_kn=item["name_kn"],
            short_description_en=item["short_description_en"],
            short_description_kn=item["short_description_kn"],
            detailed_description_en=item["detailed_description_en"],
            detailed_description_kn=item["detailed_description_kn"],
            government_level=item["government_level"],
            state_applicability=item["state_applicability"],
            category=item["category"],
            department_en=item["department_en"],
            department_kn=item["department_kn"],
            target_beneficiaries_en=item["target_beneficiaries_en"],
            target_beneficiaries_kn=item["target_beneficiaries_kn"],
            purpose_en=item["purpose_en"],
            purpose_kn=item["purpose_kn"],
            benefits_en=item["benefits_en"],
            benefits_kn=item["benefits_kn"],
            short_benefits_en=item["short_benefits_en"],
            short_benefits_kn=item["short_benefits_kn"],
            application_procedure_en=item["application_procedure_en"],
            application_procedure_kn=item["application_procedure_kn"],
            application_mode=item["application_mode"],
            official_application_url=item["official_application_url"],
            official_info_url=item["official_info_url"],
            official_guideline_url=item["official_guideline_url"],
            helpline_info=item.get("helpline_info"),
            verified_deadline=item.get("verified_deadline"),
            deadline_notes=item.get("deadline_notes"),
            source_publication_date=item.get("source_publication_date"),
            last_verified_date=item.get("last_verified_date"),
            verification_status=item.get("verification_status", "Pending Verification"),
            current_status=item.get("current_status", "Active"),
            status_notes=item.get("status_notes"),
            verified_by_name="SchemeSaathi Official Verification Team",
            version=1,
        )
        db.session.add(scheme)
        db.session.flush()

        elig = item["eligibility"]
        rule = SchemeEligibilityRule(
            scheme_id=scheme.id,
            min_age=elig.get("min_age"),
            max_age=elig.get("max_age"),
            max_annual_income=elig.get("max_annual_income"),
            allowed_genders_json=json.dumps(elig.get("allowed_genders", [])),
            allowed_occupations_json=json.dumps(elig.get("allowed_occupations", [])),
            allowed_states_json=json.dumps(elig.get("allowed_states", ["All India"])),
            allowed_residence_types_json=json.dumps(elig.get("allowed_residence_types", [])),
            requires_bpl=bool(elig.get("requires_bpl", False)),
            requires_disability=bool(elig.get("requires_disability", False)),
            min_disability_pct=elig.get("min_disability_pct"),
            requires_student=bool(elig.get("requires_student", False)),
            requires_farmer=bool(elig.get("requires_farmer", False)),
            requires_pregnant_or_lactating=bool(elig.get("requires_pregnant_or_lactating", False)),
            requires_unmarried_or_widow_or_divorced=elig.get("requires_unmarried_or_widow_or_divorced"),
            conditions_text_en=elig["conditions_text_en"],
            conditions_text_kn=elig["conditions_text_kn"],
            age_criteria_text_en=elig.get("age_criteria_text_en"),
            income_criteria_text_en=elig.get("income_criteria_text_en"),
            occupation_criteria_text_en=elig.get("occupation_criteria_text_en"),
            other_conditions_text_en=elig.get("other_conditions_text_en"),
        )
        db.session.add(rule)

        for doc in item.get("documents", []):
            db.session.add(
                SchemeDocument(
                    scheme_id=scheme.id,
                    document_name_en=doc["document_name_en"],
                    document_name_kn=doc["document_name_kn"],
                    category=doc["category"],
                    why_required_en=doc["why_required_en"],
                    why_required_kn=doc["why_required_kn"],
                    is_mandatory=bool(doc.get("is_mandatory", True)),
                    accepted_formats=doc.get("accepted_formats", "PDF, JPG, JPEG, PNG"),
                    issuing_authority=doc.get("issuing_authority"),
                    where_to_get_en=doc.get("where_to_get_en"),
                    where_to_get_kn=doc.get("where_to_get_kn"),
                    can_expire=bool(doc.get("can_expire", False)),
                )
            )

        for src in item.get("sources", []):
            db.session.add(
                SchemeSource(
                    scheme_id=scheme.id,
                    source_name=src["source_name"],
                    source_url=src["source_url"],
                    guideline_url=item.get("official_guideline_url"),
                    source_priority=src.get("source_priority", "Primary Official"),
                    publication_date=item.get("source_publication_date"),
                    is_available=True,
                    verification_notes=src.get("verification_notes"),
                )
            )

        db.session.add(
            SchemeVersion(
                scheme_id=scheme.id,
                version_number=1,
                snapshot_json=json.dumps({"name_en": scheme.name_en, "benefits_en": scheme.benefits_en, "verification_status": scheme.verification_status}),
                change_summary="Initial verified seed version",
            )
        )
        created += 1

    db.session.commit()
    return {"created": created, "skipped": skipped, "total_seed": len(ALL_SEED_SCHEMES)}
