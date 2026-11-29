import io
import os
import sqlite3
from pathlib import Path

import docx
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.core.paths import get_active_db_path, get_writable_evidences_dir, get_writable_uploads_dir
from backend.infrastructure.clients.llm_client import LLMResponse, default_luna_client

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _cleanup_uploads_and_evidences(names: list[str]) -> None:
    for d in (get_writable_uploads_dir(), get_writable_evidences_dir()):
        for name in names:
            p = d / name
            if p.exists():
                p.unlink()


def test_e2e_import_preview_raw_reanalyze_and_delete():
    created_ids = []
    try:
        with TestClient(app) as client:
            assert client.post("/api/reset").status_code == 200

            # 1. Subir DDL SQL + verificar perfilado + preview + raw
            sql_bytes = (PROJECT_ROOT / "media" / "demos" / "demo_esquema_clinica_unsa.sql").read_bytes()
            r_sql = client.post("/api/upload", files={"file": ("e2e_clinica.sql", sql_bytes, "text/plain")})
            assert r_sql.status_code == 200
            sql_data = r_sql.json()
            assert sql_data["tipo"] == "SQL"
            assert sql_data["archivo_id"] > 0
            created_ids.append(sql_data["archivo_id"])

            prev_sql = client.get(f"/api/documents/{sql_data['archivo_id']}/preview")
            assert prev_sql.status_code == 200
            assert len(prev_sql.json()["columnas_sensibles"]) > 0

            raw_sql = client.get(f"/api/documents/{sql_data['archivo_id']}/raw")
            assert raw_sql.status_code == 200
            assert b"CREATE TABLE" in raw_sql.content

            # 2. Subir TXT + DOCX + reanalyze DSPM
            txt_bytes = (PROJECT_ROOT / "media" / "demos" / "demo_politica_portal_unsa.txt").read_bytes()
            r_txt = client.post("/api/upload", files={"file": ("e2e_politica.txt", txt_bytes, "text/plain")})
            assert r_txt.status_code == 200
            created_ids.append(r_txt.json()["archivo_id"])

            docx_bytes = (PROJECT_ROOT / "media" / "demos" / "demo_informe_auditoria_interna.docx").read_bytes()
            r_docx = client.post(
                "/api/upload",
                files={
                    "file": (
                        "e2e_auditoria.docx",
                        docx_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
            )
            assert r_docx.status_code == 200
            created_ids.append(r_docx.json()["archivo_id"])

            r_rean = client.post("/api/reanalyze")
            assert r_rean.status_code == 200
            view = client.get("/api/database-view").json()
            assert len(view["hallazgos"]) >= 3

            # 3. Exportar dictamen Markdown del primer hallazgo y remediar
            h_id = view["hallazgos"][0]["id"]
            md_resp = client.get(f"/api/export-dictamen/{h_id}")
            assert md_resp.status_code == 200
            assert "DICTAMEN" in md_resp.text.upper()

            rem_resp = client.post(
                "/api/remediate",
                json={"hallazgo_id": h_id, "parche_sql": "BEGIN; -- remediación E2E verificada\nCOMMIT;"},
            )
            assert rem_resp.status_code == 200

            # 4. Eliminar uno de los archivos importados
            del_resp = client.delete(f"/api/documents/{created_ids[-1]}")
            assert del_resp.status_code == 200
    finally:
        with TestClient(app) as client:
            client.post("/api/reset")
        _cleanup_uploads_and_evidences(["e2e_clinica.sql", "e2e_politica.txt", "e2e_auditoria.docx"])


def test_e2e_import_incident_and_d34_docx():
    with TestClient(app) as client:
        inc_docx = (PROJECT_ROOT / "media" / "demos" / "demo_reporte_incidente_qa.docx").read_bytes()
        r_inc = client.post(
            "/api/incidents/import-docx",
            files={"file": ("demo_reporte_incidente_qa.docx", inc_docx, "application/octet-stream")},
        )
        assert r_inc.status_code == 200
        draft = r_inc.json()["draft"]
        assert draft["title"]
        assert draft["iso27701_control_id"]

        d34_docx = (PROJECT_ROOT / "media" / "demos" / "demo_d34_medida_correctiva.docx").read_bytes()
        r_d34 = client.post(
            "/api/corrective-actions/import-docx",
            files={"file": ("demo_d34_medida_correctiva.docx", d34_docx, "application/octet-stream")},
        )
        assert r_d34.status_code == 200
        mc_draft = r_d34.json()["draft"]
        assert mc_draft["nonconformity_desc"] or mc_draft["action_to_implement"]


def test_e2e_incident_lifecycle_actions_attachments_close_and_exports():
    try:
        with TestClient(app) as client:
            # 1. Crear incidente + MC inicial
            r_create = client.post(
                "/api/incidents",
                headers={"X-Actor-Id": "601"},
                json={
                    "title": "Prueba E2E: Exposición temporal de actas de laboratorio VRI",
                    "description": "Endpoint de laboratorio expuso actas sin autenticación JWT.",
                    "severity": "A",
                    "impact": "A",
                    "incident_type": "BF",
                    "involves_personal_data": True,
                    "iso27701_control_id": "A.3.28",
                    "asset_id": 111,
                    "assigned_to_id": 602,
                    "affected_data_types": ["SALUD", "DNI"],
                    "num_affected_subjects": 75,
                    "initial_action_description": "Bloqueo temporal del endpoint en WAF OTI.",
                    "create_mc": True,
                },
            )
            assert r_create.status_code == 201
            inc = r_create.json()["incident"]
            inc_id = inc["id"]
            assert inc["incident_code"].startswith("INC-UNSA-")

            # 2. Actualizar evaluación e información ANPD/titulares
            r_patch = client.patch(
                f"/api/incidents/{inc_id}",
                headers={"X-Actor-Id": "601"},
                json={
                    "consequences_summary": "Afectación contenida tras bloqueo inmediato WAF.",
                    "data_recovered_status": "RECUPERADO_TOTAL",
                    "anpd_notified": True,
                    "anpd_official_ref": "Oficio E2E-2026-DPO",
                },
            )
            assert r_patch.status_code == 200
            assert r_patch.json()["incident"]["anpd_notified"] is True

            # 3. Reasignar responsable
            r_assign = client.patch(
                f"/api/incidents/{inc_id}/assign",
                headers={"X-Actor-Id": "601"},
                json={"assigned_to_id": 604},
            )
            assert r_assign.status_code == 200
            assert "Marcos Ruiz" in r_assign.json()["incident"]["assigned_to"]

            # 4. Agregar y eliminar acción operativa A.3.12
            r_act = client.post(
                f"/api/incidents/{inc_id}/actions",
                headers={"X-Actor-Id": "604"},
                json={
                    "action_type": "R",
                    "responsible": "Ing. Marcos Ruiz Benavente",
                    "description": "Despliegue de autenticación JWT obligatoria.",
                    "evidence": "PR #e2e-jwt",
                },
            )
            assert r_act.status_code == 201
            act_id = r_act.json()["action"]["id"]
            assert client.get(f"/api/incidents/{inc_id}/actions").status_code == 200

            r_temp_act = client.post(
                f"/api/incidents/{inc_id}/actions",
                headers={"X-Actor-Id": "604"},
                json={"action_type": "M", "description": "Acción temporal a eliminar"},
            )
            temp_act_id = r_temp_act.json()["action"]["id"]
            assert client.delete(f"/api/incidents/{inc_id}/actions/{temp_act_id}").status_code == 200
            assert act_id != temp_act_id

            # 5. Subir evidencia adjunta y descargarla
            r_att = client.post(
                f"/api/incidents/{inc_id}/attachments",
                headers={"X-Actor-Id": "604"},
                files={"file": ("e2e_evidencia.pdf", b"%PDF-1.4\n% E2E evidencia test\n%%EOF", "application/pdf")},
            )
            assert r_att.status_code == 201
            att_id = r_att.json()["attachment"]["id"]
            r_dl = client.get(f"/api/attachments/{att_id}/download")
            assert r_dl.status_code == 200
            assert b"%PDF-1.4" in r_dl.content

            # 6. Historial + Cierre formal + Exportaciones DOCX y Dictamen TXT
            assert len(client.get(f"/api/incidents/{inc_id}/history").json()["history"]) >= 2

            r_close = client.post(
                f"/api/incidents/{inc_id}/close",
                headers={"X-Actor-Id": "601"},
                json={"resolved_date": "2026-11-28"},
            )
            assert r_close.status_code == 200
            assert r_close.json()["incident"]["status"] == "C"

            exp_docx = client.get(f"/api/incidents/{inc_id}/export-docx")
            assert exp_docx.status_code == 200
            parsed_docx = docx.Document(io.BytesIO(exp_docx.content))
            full_text = "\n".join(p.text for p in parsed_docx.paragraphs) + "\n" + "\n".join(
                c.text for t in parsed_docx.tables for row in t.rows for c in row.cells
            )
            assert inc["incident_code"] in full_text

            exp_txt = client.get(f"/api/incidents/{inc_id}/export-dictamen")
            assert exp_txt.status_code == 200
            assert inc["incident_code"] in exp_txt.text
    finally:
        with TestClient(app) as client:
            client.post("/api/db/reset-demo-seed")
        _cleanup_uploads_and_evidences(["e2e_evidencia.pdf"])


def test_e2e_corrective_actions_and_all_docx_exports(monkeypatch):
    monkeypatch.setattr(
        default_luna_client,
        "generate",
        lambda **kwargs: LLMResponse(
            content=(
                '{"root_cause": "Causa raíz E2E", "action_to_implement": "Plan E2E cifrado",'
                ' "notify_who": "DPO, CISO", "doc_changes_required": "Directiva TI v2"}'
            ),
            mode="openrouter",
        ),
    )
    try:
        with TestClient(app) as client:
            # 1. Crear medida correctiva independiente y actualizarla
            r_mc = client.post(
                "/api/corrective-actions",
                headers={"X-Actor-Id": "601"},
                json={
                    "nonconformity_desc": "No conformidad E2E independiente",
                    "root_cause": "Falta de revisión periódica",
                    "action_to_implement": "Implementar checklist trimestral",
                    "status": "ABIERTA",
                },
            )
            assert r_mc.status_code == 201
            mc_id = r_mc.json()["corrective_action"]["id"]

            r_upd = client.put(
                f"/api/corrective-actions/{mc_id}",
                headers={"X-Actor-Id": "601"},
                json={"status": "EN_PROGRESO", "action_required": True},
            )
            assert r_upd.status_code == 200
            assert r_upd.json()["corrective_action"]["status"] == "EN_PROGRESO"

            # 2. Exportar D34 por ID
            r_mc_docx = client.get(f"/api/corrective-actions/{mc_id}/export-docx")
            assert r_mc_docx.status_code == 200
            assert len(docx.Document(io.BytesIO(r_mc_docx.content)).tables) >= 1

            # 3. Borrador IA para MC de incidente existente
            r_ai = client.post("/api/incidents/635/corrective-action/ai-draft")
            assert r_ai.status_code == 200
            assert r_ai.json()["draft"]["root_cause"] == "Causa raíz E2E"

            # 4. Reportes y plantillas DOCX institucionales
            for url in (
                "/api/reports/management-review-d35?format=json",
                "/api/reports/management-review-d35?format=markdown",
                "/api/reports/management-review-d35?format=docx",
                "/api/reports/corrective-procedure-docx",
                "/api/reports/audit-nonconformities-docx",
            ):
                resp = client.get(url)
                assert resp.status_code == 200

            tpls = client.get("/api/templates/pims").json()["templates"]
            assert len(tpls) >= 4
            r_blank = client.get(f"/api/templates/pims/{tpls[0]['id']}/blank")
            assert r_blank.status_code == 200
            assert len(docx.Document(io.BytesIO(r_blank.content)).paragraphs) >= 1
    finally:
        with TestClient(app) as client:
            client.post("/api/db/reset-demo-seed")


def test_e2e_chat_multischema_sql_queries(monkeypatch):
    def _mock_llm(**kwargs):
        msgs = kwargs.get("messages") or []
        sys_prompt = msgs[0]["content"] if msgs else ""
        user_msg = msgs[-1]["content"] if msgs else ""

        if "ESQUEMA RELACIONAL AUTORIZADO" in sys_prompt:
            if "normativa" in user_msg.lower():
                return LLMResponse(
                    content='{"sql": "SELECT id, title FROM normativa.iso27701_controls WHERE id = \'A.3.26\'"}',
                    mode="openrouter",
                )
            if "arco" in user_msg.lower():
                return LLMResponse(
                    content='{"sql": "SELECT case_code, right_type, status FROM unsa_info.core_arcorequest ORDER BY id"}',
                    mode="openrouter",
                )
            if "licencia" in user_msg.lower():
                return LLMResponse(
                    content='{"sql": "SELECT id, status, start_date, end_date FROM plataforma.customer_license"}',
                    mode="openrouter",
                )
            return LLMResponse(
                content='{"sql": "SELECT incident_code, status FROM core_incident WHERE is_deleted = 0 ORDER BY id LIMIT 10"}',
                mode="openrouter",
            )

        # Nodo coach: confirmar con suficiente longitud para que pase reflection (>= 25 chars)
        return LLMResponse(
            content=(
                "Según las filas SQL verificadas en el sistema multi-esquema de la UNSA, "
                "los registros consultados cumplen con la estructura normativa y operativa vigente."
            ),
            mode="openrouter",
        )

    monkeypatch.setattr(default_luna_client, "generate", _mock_llm)

    with TestClient(app) as client:
        for pregunta, schema_marker in (
            ("¿Cuántos incidentes abiertos hay por código?", "core_incident"),
            ("¿Cuántos controles hay en normativa para PII Controller?", "normativa.iso27701_controls"),
            ("¿Cuántas solicitudes ARCO hay registradas?", "unsa_info.core_arcorequest"),
            ("¿Cuántas licencias hay vigentes en plataforma?", "plataforma.customer_license"),
        ):
            r = client.post(
                "/api/chat",
                json={
                    "mensaje_usuario": pregunta,
                    "incident_id": 601,
                    "ui_context": {"active_module": "incidentes"},
                    "historial": [],
                },
            )
            assert r.status_code == 200
            payload = r.json()
            assert schema_marker.lower() in (payload.get("sql_executed") or "").lower()
            assert len(payload.get("trazabilidad") or []) >= 2
            assert len(payload.get("mensaje") or "") >= 25


def test_e2e_checkpoint_restore_and_reset_resilience():
    snap_path = Path(f"{get_active_db_path()}.checkpoint.bak")
    if snap_path.exists():
        snap_path.unlink()

    try:
        with TestClient(app) as client:
            # 1. Sin checkpoint -> /restore-checkpoint responde 404 limpio
            r_no_snap = client.post("/api/db/restore-checkpoint")
            assert r_no_snap.status_code == 404

            # 2. Guardar respaldo actual (36 incidentes, 24 MC, RUC original)
            orig_cfg = client.get("/api/config").json()["config"]
            r_snap = client.post("/api/db/checkpoint")
            assert r_snap.status_code == 200
            assert r_snap.json()["info"]["has_checkpoint"] is True
            assert r_snap.json()["info"]["incidents_count"] == 36
            assert snap_path.exists()

            # 3. Mutar estado completo: config + destinatario + nuevo incidente + nueva MC
            assert (
                client.put("/api/config", json={"org_name": "UNSA MODIFICADO TEMPORAL"}).status_code == 200
            )
            assert (
                client.post(
                    "/api/recipients",
                    json={"email": "temp.e2e@unsa.edu.pe", "label": "Temporal E2E"},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/incidents",
                    headers={"X-Actor-Id": "601"},
                    json={"title": "Incidente Temporal Checkpoint", "severity": "M"},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/corrective-actions",
                    headers={"X-Actor-Id": "601"},
                    json={"nonconformity_desc": "MC Temporal Checkpoint"},
                ).status_code
                == 201
            )

            info_mut = client.get("/api/db/info").json()
            assert info_mut["incidents_count"] == 37
            assert info_mut["corrective_actions_count"] == 26

            # 4. Restaurar respaldo -> revierte config, destinatario, incidente y MC
            r_rest = client.post("/api/db/restore-checkpoint")
            assert r_rest.status_code == 200
            info_rest = r_rest.json()["info"]
            assert info_rest["incidents_count"] == 36
            assert info_rest["corrective_actions_count"] == 24
            assert client.get("/api/config").json()["config"]["org_name"] == orig_cfg["org_name"]
            emails = {rec["email"] for rec in client.get("/api/recipients?include_inactive=true").json()["recipients"]}
            assert "temp.e2e@unsa.edu.pe" not in emails

            # 5. Validar integridad y 0 FKs rotas en archivo físico tras restauración WAL
            with sqlite3.connect(get_active_db_path()) as conn:
                assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

            # 6. Simular respaldo corrupto -> devuelve HTTP 400 sin sobrescribir la BD activa
            snap_path.write_bytes(b"corrupted-checkpoint-header")
            r_bad_snap = client.post("/api/db/restore-checkpoint")
            assert r_bad_snap.status_code == 400

            # 7. Restablecer datos iniciales tras mutar nuevamente
            assert (
                client.post(
                    "/api/incidents",
                    headers={"X-Actor-Id": "601"},
                    json={"title": "Incidente antes de reset semilla", "severity": "B"},
                ).status_code
                == 201
            )
            r_reset = client.post("/api/db/reset-demo-seed")
            assert r_reset.status_code == 200
            reset_info = r_reset.json()["info"]
            assert reset_info["incidents_count"] == 36
            assert reset_info["corrective_actions_count"] == 24
            assert "36 incidentes" in r_reset.json()["mensaje"]
    finally:
        if os.path.exists(snap_path):
            os.remove(snap_path)


def test_e2e_normative_controls_subgraph_and_legal_references():
    with TestClient(app) as client:
        r_ctrl = client.get("/api/controls/iso27701?table=A.3&q=crypto")
        assert r_ctrl.status_code == 200
        assert any(c["id"] == "A.3.26" for c in r_ctrl.json()["controls"])

        r_sub = client.get("/api/subgraph/A.3.26")
        assert r_sub.status_code == 200
        assert r_sub.json()["control"] == "A.3.26"

        assert client.get("/api/legal-reference/control/A.3.26").status_code == 200
        assert client.get("/api/legal-reference/articulo/9").status_code == 200
        assert client.get("/api/legal-reference/sancion/1").status_code == 200
