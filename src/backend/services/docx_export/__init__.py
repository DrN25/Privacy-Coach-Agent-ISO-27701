"""Paquete modular de generación de documentos Word (.docx) y Markdown PIMS."""

from .corrective_docs import (
    PIMS_TEMPLATES_CATALOG,
    export_blank_template_docx,
    export_corrective_action_docx,
    export_corrective_procedure_docx,
    export_management_review_d35_docx,
    export_management_review_d35_markdown,
)
from .incident_reports import (
    export_audit_nonconformities_docx,
    export_incident_dossier_docx,
)

__all__ = [
    "PIMS_TEMPLATES_CATALOG",
    "export_audit_nonconformities_docx",
    "export_blank_template_docx",
    "export_corrective_action_docx",
    "export_corrective_procedure_docx",
    "export_incident_dossier_docx",
    "export_management_review_d35_docx",
    "export_management_review_d35_markdown",
]
