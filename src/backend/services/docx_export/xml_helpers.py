"""Utilidades compartidas de manipulación XML y tablas para python-docx."""

import os
from typing import Any, List, Tuple

import docx

from ...core.paths import resolve_docx_template


def resolve_template(filename: str) -> str:
    """Resuelve la ruta de una plantilla .docx en src/backend/templates/ o temp/."""
    return resolve_docx_template(filename)


def set_cell_value(cell, value: str, replace_placeholder: str = "", inline: bool = False) -> None:
    """Rellena una celda de formulario .docx preservando la etiqueta del campo."""
    clean_val = (value or "—").strip()
    p0 = cell.paragraphs[0]
    if replace_placeholder and replace_placeholder in p0.text:
        new_text = p0.text.replace(replace_placeholder, f" {clean_val}")
        for r in p0.runs:
            r.text = ""
        if p0.runs:
            p0.runs[0].text = new_text
        else:
            p0.add_run(new_text)
        return

    if inline:
        run = p0.add_run(f" {clean_val}")
        run.bold = False
        return

    while len(cell.paragraphs) > 2:
        last_p = cell.paragraphs[-1]
        if not last_p.text.strip():
            last_p._element.getparent().remove(last_p._element)
        else:
            break

    target_p = cell.paragraphs[1] if len(cell.paragraphs) > 1 else cell.add_paragraph()
    target_p.text = clean_val


def replace_paragraph_text(paragraph, new_text: str) -> None:
    if paragraph.runs:
        paragraph.runs[0].text = new_text
        for r in paragraph.runs[1:]:
            r.text = ""
    else:
        paragraph.text = new_text


def adapt_sgsi_to_pims(
    text: str,
    org_name: str,
    cargo_default: str = "Oficial de Datos Personales (DPO)",
) -> str:
    """Adapta marcadores de plantillas ISO 27001/22301 hacia PIMS ISO/IEC 27701:2025."""
    return (
        text.replace(
            "Sistema de Gestión de Seguridad de la Información (SGSI) Sistema de Gestión de Continuidad del Negocio (SGCN)]",
            "Sistema de Gestión de Información de Privacidad (PIMS - ISO/IEC 27701:2025)",
        )
        .replace(
            "Sistema de Gestión de Seguridad de la Información (SGSI)",
            "Sistema de Gestión de Información de Privacidad (PIMS)",
        )
        .replace("(SGSI)", "(PIMS - ISO/IEC 27701:2025)")
        .replace("SGSI", "PIMS (ISO/IEC 27701:2025)")
        .replace("[nombre de la organización]", org_name)
        .replace("[nombre del organismo]", org_name)
        .replace("[cargo]", cargo_default)
    )


def add_kv_table(doc: docx.Document, pairs: List[Tuple[str, Any]]) -> None:
    """Agrega una tabla Campo | Valor con encabezado en negrita en la primera columna."""
    tbl = doc.add_table(rows=len(pairs), cols=2)
    tbl.style = "Table Grid"
    for idx, (k, v) in enumerate(pairs):
        c0 = tbl.rows[idx].cells[0]
        c1 = tbl.rows[idx].cells[1]
        c0.text = str(k)
        if c0.paragraphs and c0.paragraphs[0].runs:
            c0.paragraphs[0].runs[0].bold = True
        c1.text = str(v if v is not None and str(v).strip() != "" else "—")


def template_exists(filename: str) -> bool:
    return os.path.exists(resolve_template(filename))
