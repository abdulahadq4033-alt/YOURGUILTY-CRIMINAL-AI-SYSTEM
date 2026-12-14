# Dataset Access and Schema Audit

**Status:** PENDING RESEARCH / ACCESS VERIFICATION.

No dataset is approved for use merely because a URL or Kaggle listing exists. For each candidate, verify the source, license, access terms, redistribution restrictions, personal-data implications, download method, and schema.

## Dataset inventory

| Dataset | Canonical source URL | Owner/publisher | License/terms | Access verified | Schema inspected | Intended use | Decision |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Required checks

- Confirm the canonical publisher and dataset version.
- Read the actual license and platform terms; record attribution and redistribution obligations.
- Confirm whether login, API token, competition acceptance, or manual approval is required.
- Inspect representative records and document fields, formats, encodings, and missing values.
- Identify personal, sensitive, copyrighted, or otherwise restricted content.
- Determine whether the data can be stored, transformed, embedded, and redistributed in the intended product.
- Keep source provenance and dataset version with every ingested artifact.

## Decision states

`UNREVIEWED`, `ACCESS_PENDING`, `LICENSE_REVIEW`, `SCHEMA_REVIEW`, `APPROVED_FOR_INTERNAL_TESTING`, `APPROVED_FOR_DISTRIBUTION`, `REJECTED`.

Do not train on, package, or redistribute a dataset until the applicable permission and license checks are complete.
