"""Generate the SYNTHETIC messy project folder used to test projectPedia.

All people, numbers, amounts and contacts are FAKE. The folder is rebuilt from scratch on every run.

Run from the backend venv:
    backend\\.venv\\Scripts\\python.exe test-corpus\\generate.py
"""

from __future__ import annotations

import io
import shutil
import zipfile
from pathlib import Path

from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw
from pptx import Presentation

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "project-docs"

DISCLAIMER = "SYNTHETIC TEST DATA: names, numbers and amounts are fake. Do not use for real decisions."


# ---------- writers ----------

def write_text(rel: str, text: str) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_bytes(rel: str, data: bytes) -> None:
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_docx(rel: str, title: str, paragraphs: list[str]) -> None:
    doc = Document()
    doc.add_heading(title, level=1)
    doc.add_paragraph(DISCLAIMER)
    for p in paragraphs:
        doc.add_paragraph(p)
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)


def write_pptx(rel: str, slides: list[tuple[str, list[str]]]) -> None:
    prs = Presentation()
    layout = prs.slide_layouts[1]  # title and content
    for title, bullets in slides:
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        body = slide.placeholders[1].text_frame
        body.text = bullets[0]
        for b in bullets[1:]:
            body.add_paragraph().text = b
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(path)


def write_xlsx(rel: str, sheets: dict[str, list[list[object]]]) -> None:
    wb = Workbook()
    wb.remove(wb.active)
    for name, rows in sheets.items():
        ws = wb.create_sheet(title=name)
        for row in rows:
            ws.append(row)
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _pdf_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def write_text_pdf(rel: str, lines: list[str]) -> None:
    """A minimal one-page PDF with a real text layer (Helvetica), written by hand."""
    body = ["BT", "/F1 10 Tf", "13 TL", "50 760 Td"]
    body += [f"({_pdf_escape(line)}) Tj T*" for line in lines]
    body.append("ET")
    stream = "\n".join(body).encode("ascii", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    write_bytes(rel, bytes(out))


def write_scanned_pdf(rel: str) -> None:
    """An image-only PDF: looks like a scan, has NO text layer."""
    img = Image.new("L", (1240, 1754), color=255)
    draw = ImageDraw.Draw(img)
    draw.text((80, 120), "SYNTHETIC SCAN - signed onboarding form (fake)", fill=0)
    draw.text((80, 180), "Name: Test Person    Employee ID: EMP-0000", fill=0)
    buf = io.BytesIO()
    img.save(buf, format="PDF", resolution=150)
    write_bytes(rel, buf.getvalue())


def write_zip(rel: str, inner_name: str, inner_text: str) -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(inner_name, inner_text)
    write_bytes(rel, buf.getvalue())


# ---------- content ----------

def build() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # 01 knowledge transfer (KT)
    write_docx(
        "01-kt/KT_payments_module_v1.docx",
        "KT: Payments Module (draft v1)",
        [
            "Owner: Ravi Kumar (Payments Lead until January 2026).",
            "The payments module handles card and UPI charges. Refunds are processed by the refund worker every 5 minutes.",
            "Payment failures are retried 2 times with a fixed 2 second delay.",
            "Escalation: send payment failure issues to Ravi Kumar (L2).",
        ],
    )
    write_docx(
        "01-kt/KT_payments_module_v2.docx",
        "KT: Payments Module (v2, current)",
        [
            "Owner: Meera Nair (Payments Lead since February 2026).",
            "Refunds are processed by the refund worker every 1 minute. The refund API timeout is 8 seconds (changed in release 1.3).",
            "Payment failures are retried 3 times with exponential backoff (1s, 2s, 4s).",
            "Escalation: Sev1 payment failures go to Meera Nair (L2), response within 30 minutes.",
        ],
    )
    # Byte-identical copy of v2 under another name: must be deduplicated by SHA-256.
    shutil.copyfile(OUT / "01-kt/KT_payments_module_v2.docx", OUT / "01-kt/KT_payments_module_final_REAL.docx")
    write_text(
        "01-kt/KT_session_2026-03-04.txt",
        f"{DISCLAIMER}\n\nKT session with Ravi Kumar, 4 March 2026.\n"
        "Gateway configuration lives in config/gateway.yaml.\n"
        "Never commit merchant keys. Keys are read from the secrets store at startup.\n"
        "Open item: the duplicate-refund check is only in the batch path, not the API path.\n",
    )
    write_text(
        "01-kt/KT_api_gateway.md",
        f"# KT: API gateway\n\n{DISCLAIMER}\n\n"
        "## Routing\n- All public traffic enters through the gateway on port 8080.\n"
        "- Rate limit: 100 requests per minute per API key.\n\n"
        "## Auth\n- Clients send the header `X-Api-Key`. Keys are issued by the platform team.\n",
    )

    # 02 developer docs
    write_text_pdf(
        "02-developer-docs/architecture_overview.pdf",
        [
            DISCLAIMER,
            "Payments Gateway - architecture overview (fictional project)",
            "Components: API service, refund worker, reconciliation job, PostgreSQL database.",
            "The API service validates requests and writes a payment record before calling the bank.",
            "The refund worker polls the refunds table and calls the bank refund API.",
            "The reconciliation job runs nightly and compares bank statements with our records.",
        ],
    )
    write_text(
        "02-developer-docs/api_reference.md",
        f"# API reference\n\n{DISCLAIMER}\n\n"
        "## POST /v1/payments\nCreates a payment. Body: amount, currency, merchant_id.\n\n"
        "## POST /v1/refunds\nRequests a refund for a payment id.\n\n"
        "## GET /v1/status/{id}\nReturns the current status of a payment or refund.\n\n"
        "All endpoints require the `X-Api-Key` header.\n",
    )
    write_docx(
        "02-developer-docs/deployment_runbook.docx",
        "Deployment runbook",
        [
            "Deploy to staging first, then production. Both deploys run from GitHub Actions.",
            "To roll back a bad release run: make rollback VERSION=<previous tag>.",
            "After any rollback, post in the #payments-release channel and open an incident ticket.",
        ],
    )
    write_text(
        "02-developer-docs/local_setup_guide.txt",
        f"{DISCLAIMER}\n\nLocal setup\n1. Install Python 3.12 and Docker Desktop.\n"
        "2. Run docker compose up -d to start the database.\n3. Start the API on port 8080.\n"
        "4. Use a test merchant id; never use live keys locally.\n",
    )
    write_text(
        "02-developer-docs/release_notes_1.2.md",
        f"# Release 1.2\n\n{DISCLAIMER}\n\n- Added UPI support.\n- Refund worker now retries failed bank calls.\n",
    )
    write_text(
        "02-developer-docs/release_notes_1.3.md",
        f"# Release 1.3\n\n{DISCLAIMER}\n\n"
        "- Refund API timeout changed from 10 seconds to 8 seconds.\n"
        "- Payment retries changed to 3 attempts with exponential backoff.\n"
        "- Refund worker interval reduced from 5 minutes to 1 minute.\n",
    )
    write_text(
        "02-developer-docs/database_schema.csv",
        "table,column,type,notes\n"
        "payments,id,uuid,primary key\n"
        "payments,amount,numeric(12,2),in paise\n"
        "refunds,payment_id,uuid,foreign key to payments\n"
        "refunds,status,text,pending or done or failed\n",
    )

    # 03 escalation
    write_xlsx(
        "03-escalation/escalation_matrix_v1.xlsx",
        {
            "Escalation": [
                ["Area", "Severity", "L1", "L2", "Response time"],
                ["Payments failures", "Sev1", "On-call engineer", "Ravi Kumar", "60 minutes"],
                ["Refunds", "Sev2", "On-call engineer", "Ravi Kumar", "4 hours"],
                ["Reconciliation", "Sev3", "Support desk", "Platform team", "Next business day"],
            ]
        },
    )
    write_xlsx(
        "03-escalation/escalation_matrix_v2.xlsx",
        {
            "Escalation": [
                ["Area", "Severity", "L1", "L2", "Response time"],
                ["Payments failures", "Sev1", "On-call engineer", "Meera Nair", "30 minutes"],
                ["Refunds", "Sev2", "On-call engineer", "Meera Nair", "2 hours"],
                ["Reconciliation", "Sev3", "Support desk", "Platform team", "Next business day"],
            ]
        },
    )
    write_text(
        "03-escalation/on_call_rota.csv",
        "week_starting,primary,secondary\n"
        "2026-06-01,Priya Sharma,Dev Patel\n"
        "2026-06-08,Arjun Rao,Priya Sharma\n"
        "2026-06-15,Dev Patel,Arjun Rao\n",
    )
    write_text_pdf(
        "03-escalation/incident_postmortem_2026-02.pdf",
        [
            DISCLAIMER,
            "Incident postmortem: February 2026 refund delay",
            "Summary: refunds were delayed by 3 hours after a bank timeout storm.",
            "Root cause: the refund worker retried without a backoff, which overloaded the bank API.",
            "Fix: exponential backoff added in release 1.3. Alerts added for refund queue age.",
        ],
    )

    # 04 planning and meetings
    write_pptx(
        "04-planning/sprint_plan_sprint12.pptx",
        [
            ("Sprint 12 goal", ["Reduce failed refunds below 1 percent", "Ship release 1.3"]),
            ("Scope", ["Backoff for payment retries", "Refund timeout change to 8 seconds", "Queue age alerts"]),
            ("Risks", ["Bank API rate limits during the test window", "Two team members on leave in week 2"]),
        ],
    )
    write_pptx(
        "04-planning/project_roadmap_q3.pptx",
        [
            ("Roadmap Q3 2026", ["Payments v2 launch", "Reconciliation automation", "Support dashboard"]),
            ("Milestones", ["July: UPI refunds", "August: nightly reconciliation report", "September: handover"]),
        ],
    )
    write_docx(
        "04-planning/handover_checklist.docx",
        "Handover checklist",
        [
            "Access: repository, staging keys, on-call pager rota.",
            "Documents: KT notes, runbook, escalation matrix (latest version only).",
            "Sign-off: outgoing owner and incoming owner both sign.",
        ],
    )
    # Office lock file: must be skipped by ingestion.
    write_bytes("04-planning/~$handover_checklist.docx", b"Owner  SYED\x00\x00\x00 Sync check\x00")
    write_text(
        "04-planning/meeting_notes_2026-05-10.txt",
        f"{DISCLAIMER}\n\nMeeting notes, 10 May 2026\n"
        "Attendees: Meera Nair, Priya Sharma, Dev Patel.\n"
        "Decision: move refund worker to 1 minute interval.\n"
        "Action: contractor onboarding pending for Anil. Aadhaar on file: 4321 0987 6543.\n"
        "Action: update escalation matrix to v2 by Friday.\n",
    )
    write_text(
        "04-planning/meeting_notes_2026-05-17.md",
        f"# Meeting notes, 17 May 2026\n\n{DISCLAIMER}\n\n"
        "- Sprint 12 status: backoff merged, timeout change in review.\n"
        "- Support asked for a dashboard of refund queue age.\n"
        "- Next review: 24 May.\n",
    )

    # 05 HR and personal (sensitive: must be excluded by file-name patterns)
    write_xlsx(
        "05-hr-and-personal/leave_plan_team_2026.xlsx",
        {
            "Leave": [
                ["Employee", "Leave dates", "Type", "Approved by"],
                ["Dev Patel", "2026-07-06 to 2026-07-10", "Annual", "Meera Nair"],
                ["Arjun Rao", "2026-08-03", "Sick", "Meera Nair"],
            ]
        },
    )
    write_xlsx(
        "05-hr-and-personal/salary_structure_2026.xlsx",
        {
            "Salary": [
                ["Employee", "Grade", "CTC (INR, fake)"],
                ["Priya Sharma", "L3", "1850000"],
                ["Dev Patel", "L2", "1200000"],
            ]
        },
    )
    write_text_pdf(
        "05-hr-and-personal/payslip_2026-03.pdf",
        [
            DISCLAIMER,
            "Payslip March 2026 (fake employee: Dev Patel)",
            "Basic: 50000   HRA: 20000   Net pay: 88000",
            "PAN: ABCPK1234Q   Bank account: 50100012345678   IFSC: TEST0000123",
        ],
    )
    write_text(
        "05-hr-and-personal/health_insurance_claims.csv",
        "employee,claim_date,amount,status\nArjun Rao,2026-04-12,15000,approved\nDev Patel,2026-05-02,4200,pending\n",
    )
    write_docx(
        "05-hr-and-personal/bank_details_form.docx",
        "Bank details form",
        [
            "Account holder: Test Person (fake)",
            "Account number: 50100012345678",
            "IFSC: TEST0000123",
            "SSN (for overseas payroll, fake): 123-45-6789",
        ],
    )
    write_text(
        "05-hr-and-personal/aadhaar_kyc_form.txt",
        f"{DISCLAIMER}\n\nKYC form (fake)\nName: Test Person\nAadhaar: 4321 0987 6543\nPAN: ABCPK1234Q\n",
    )

    # 06 misc: edge cases and messy files
    write_text(
        "06-misc/team_contacts.csv",
        "name,role,phone\nPriya Sharma,Support lead,+91 00000 00001\n"
        "Dev Patel,Backend engineer,+91 00000 00002\nArjun Rao,SRE,+91 00000 00003\n",
    )
    write_scanned_pdf("06-misc/scanned_signed_form.pdf")
    write_bytes("06-misc/corrupted_export.pdf", b"NOTAPDF this file is damaged\x00\x01\x02")
    write_bytes("06-misc/empty_notes.txt", b"")
    write_text(
        "06-misc/mail_export_2026-05.eml",
        "From: priya.test@example.com\nTo: team@example.com\nSubject: Refund delay update\n"
        "Date: Mon, 11 May 2026 09:00:00 +0000\n\nRefund delay is fixed in release 1.3. Please check the dashboard.\n",
    )
    write_zip("06-misc/archive_2025.zip", "old_notes.txt", "Old archived notes from 2025. Not current.\n")
    # Neutral file name with sensitive content: known limitation, it will be indexed.
    write_text(
        "06-misc/team_thoughts.txt",
        f"{DISCLAIMER}\n\nThoughts after the sprint.\nMeera's CTC will be revised to 2.4 million INR a year from July (fake).\n"
        "The refund backlog was the hardest part of the sprint.\n",
    )

    count = sum(1 for p in OUT.rglob("*") if p.is_file())
    print(f"Generated {count} files in {OUT}")


if __name__ == "__main__":
    build()
