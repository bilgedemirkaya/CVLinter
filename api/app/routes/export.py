"""The ATS-safe PDF and the preview that shows exactly what it will be."""

import time

from fastapi import APIRouter, Depends, HTTPException, Response

from app.export.pdf import PreviewRender, render_pdf, render_preview
from app.models import ExportRequest, ParseResponse
from app.routes.limits import rate_limit
from app.telemetry import log_export_metrics

router = APIRouter()


def _require_exportable(cv: ParseResponse) -> None:
    if not (cv.contact.name or cv.work_experience or cv.education or cv.skills_flat):
        raise HTTPException(
            status_code=422,
            detail="There's too little in this CV to make a PDF from.",
        )


@router.post("/export/preview", dependencies=[Depends(rate_limit("preview"))])
def export_preview(body: ExportRequest) -> PreviewRender:
    """The export document for the report's preview pane: same builder AND
    same fit step as the PDF, plus page geometry for honest page edges.

    Plain `def`, as is /export: WeasyPrint blocks for seconds, so FastAPI
    runs these on its thread pool instead of stalling every other request."""
    _require_exportable(body.cv)
    return render_preview(body.cv, body.fixes, body.section_order, body.bullet_order)


@router.post("/export", dependencies=[Depends(rate_limit("export"))])
def export_pdf(body: ExportRequest) -> Response:
    _require_exportable(body.cv)
    started = time.perf_counter()
    pdf = render_pdf(body.cv, body.fixes, body.section_order, body.bullet_order)
    log_export_metrics(len(body.fixes), len(pdf), time.perf_counter() - started)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="cvlinter-ats-safe.pdf"'},
    )
