# Synthetic test corpus

A messy, fictional project folder for testing projectPedia. Every name, number, amount and contact is **fake**.

## Contents

- `project-docs/`: the folder the app will index (35 files in 6 sub-folders). Rebuilt by the generator.
- `generate.py`: rebuilds `project-docs/` from scratch. Safe to re-run.
- `answer_key.md`: expected answers and expected ingestion results (used in M5). Not indexed.

## What is in it

| Folder | Purpose |
|---|---|
| `01-kt` | Knowledge transfer notes, with two versions that disagree and a byte-identical duplicate |
| `02-developer-docs` | API reference, runbook, setup guide, release notes, schema |
| `03-escalation` | Escalation matrix v1 and v2 (conflicting), on-call rota, postmortem |
| `04-planning` | Slides, handover checklist, meeting notes (one contains a fake Aadhaar), an Office lock file |
| `05-hr-and-personal` | Sensitive files: leave plan, salary, payslip, health claims, bank form, KYC form. Should be excluded. |
| `06-misc` | Edge cases: empty file, corrupted PDF, scanned PDF with no text, email, zip, contacts, and a sensitive fact under a neutral file name |

Formats covered: PDF (text and scanned), DOCX, PPTX, XLSX, CSV, TXT, MD, EML, ZIP.

## Regenerate

From the backend virtual environment:

```powershell
cd projectPedia
backend\.venv\Scripts\python.exe test-corpus\generate.py
```

## Rules

- Never replace this with real company or employee data.
- If you add a file, add its expected result to `answer_key.md`.
