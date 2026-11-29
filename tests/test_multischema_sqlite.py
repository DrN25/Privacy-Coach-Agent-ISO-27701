import sqlite3
from pathlib import Path

import pytest

from backend.agents.sql_agent import execute_readonly_sql, validate_and_transpile_sql
from backend.core.paths import get_active_db_path, get_schema_db_paths
from backend.infrastructure.database import get_db_connection, init_db
from backend.infrastructure.repositories import repository


def test_multischema_databases_exist_with_integrity_and_zero_fk_errors():
    init_db()
    schema_paths = get_schema_db_paths(get_active_db_path())
    assert set(schema_paths.keys()) == {"main", "normativa", "unsa_info", "plataforma"}

    for schema_name, db_path in schema_paths.items():
        path = Path(db_path)
        assert path.exists(), f"Falta archivo de esquema {schema_name}: {path}"
        assert path.stat().st_size > 0
        with sqlite3.connect(path) as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            fk_errors = conn.execute("PRAGMA foreign_key_check").fetchall()
            journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
            assert integrity == "ok"
            assert fk_errors == [], f"FK rotas en {schema_name}: {fk_errors}"
            assert journal_mode.lower() == "wal"


def test_normativa_schema_populated_and_fts5_searchable():
    init_db()
    with get_db_connection() as conn:
        iso_count = conn.execute("SELECT COUNT(*) FROM normativa.iso27701_controls").fetchone()[0]
        iso29100_count = conn.execute("SELECT COUNT(*) FROM normativa.iso29100_principles").fetchone()[0]
        ley_count = conn.execute("SELECT COUNT(*) FROM normativa.ley29733_articles").fetchone()[0]
        anpd_count = conn.execute("SELECT COUNT(*) FROM normativa.anpd_sanctions").fetchone()[0]
        rules_count = conn.execute("SELECT COUNT(*) FROM normativa.dspm_rules_catalog").fetchone()[0]

        assert iso_count == 78
        assert iso29100_count == 11
        assert ley_count == 133
        assert anpd_count == 588
        assert rules_count == 7

        iso_fts = conn.execute(
            "SELECT COUNT(*) FROM normativa.iso27701_controls_fts WHERE iso27701_controls_fts MATCH 'transfer'"
        ).fetchone()[0]
        anpd_fts = conn.execute(
            "SELECT COUNT(*) FROM normativa.anpd_sanctions_fts WHERE anpd_sanctions_fts MATCH 'datos'"
        ).fetchone()[0]
        assert iso_fts > 0
        assert anpd_fts > 0


def test_postgres_full_schema_and_unsa_teams_migrated():
    init_db()
    with get_db_connection() as conn:
        unsa_tables = conn.execute(
            "SELECT COUNT(*) FROM unsa_info.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        plat_tables = conn.execute(
            "SELECT COUNT(*) FROM plataforma.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]

        # 58 tablas demo.* + migration_metadata; 15 tablas public.* + migration_metadata
        assert unsa_tables == 59
        assert plat_tables == 16

        arco_count = conn.execute("SELECT COUNT(*) FROM unsa_info.core_arcorequest").fetchone()[0]
        dpia_count = conn.execute("SELECT COUNT(*) FROM unsa_info.core_personaldataimpactassessment").fetchone()[0]
        gap_count = conn.execute("SELECT COUNT(*) FROM unsa_info.core_gapannexaassessment").fetchone()[0]
        lic_count = conn.execute("SELECT COUNT(*) FROM plataforma.customer_license").fetchone()[0]

        assert arco_count >= 1
        assert dpia_count >= 1
        assert gap_count >= 1
        assert lic_count >= 1


def test_sql_agent_supports_attached_schemas_and_legacy_mappings():
    init_db()

    # Tablas exclusivas de PG demo.* ahora viven en unsa_info.*, public.* en plataforma.*
    sql_arco = validate_and_transpile_sql("SELECT COUNT(*) AS total FROM demo.core_arcorequest")
    assert "unsa_info." in sql_arco.lower()
    rows_arco = execute_readonly_sql(sql_arco)
    assert rows_arco[0]["total"] >= 1

    sql_lic = validate_and_transpile_sql("SELECT status FROM public.customer_license")
    assert "plataforma." in sql_lic.lower()
    rows_lic = execute_readonly_sql(sql_lic)
    assert len(rows_lic) >= 1

    sql_norm = validate_and_transpile_sql(
        "SELECT id, title FROM normativa.iso27701_controls WHERE role = 'PII Controller'"
    )
    rows_norm = execute_readonly_sql(sql_norm)
    assert len(rows_norm) > 0


def test_sql_agent_blocks_password_across_attached_schemas_and_unknown_schemas():
    with pytest.raises(ValueError):
        validate_and_transpile_sql("SELECT username, password FROM unsa_info.auth_user")
    with pytest.raises(ValueError):
        validate_and_transpile_sql("SELECT * FROM plataforma.auth_user")
    with pytest.raises(ValueError):
        validate_and_transpile_sql("SELECT * FROM schema_inexistente.tabla")


def test_organization_info_reports_all_four_schemas():
    init_db()
    info = repository.obtener_info_bd()
    assert info["db_name"].endswith(".db")
    assert info["schema_version"] >= 2
    assert set(info["schemas"].keys()) == {"main", "normativa", "unsa_info", "plataforma"}
    assert info["schemas"]["normativa"]["tables"] >= 8
    assert info["schemas"]["unsa_info"]["tables"] >= 58
    assert info["schemas"]["plataforma"]["tables"] >= 15


def test_vps_volume_migrates_sibling_empresa_conocimiento_db(tmp_path, monkeypatch):
    from backend.infrastructure.database import init_db

    vol = tmp_path / "var_data"
    vol.mkdir(parents=True)
    legacy = vol / "empresa_conocimiento.db"
    with sqlite3.connect(legacy) as conn:
        conn.executescript("""
            CREATE TABLE archivos_cargados (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre_archivo TEXT NOT NULL, tipo_archivo TEXT NOT NULL, fecha_carga TEXT NOT NULL, tamano_bytes INTEGER, resumen_analisis TEXT);
            CREATE TABLE inventario_activos_datos (id INTEGER PRIMARY KEY AUTOINCREMENT, archivo_id INTEGER, nombre_tabla TEXT NOT NULL, nombre_columna TEXT NOT NULL, tipo_sql TEXT NOT NULL, es_clave_primaria INTEGER DEFAULT 0, es_clave_foranea INTEGER DEFAULT 0, categoria_sensible TEXT NOT NULL, es_dato_sensible INTEGER DEFAULT 0, nivel_confianza REAL DEFAULT 1.0, candado_deteccion TEXT, recomendacion_seguridad TEXT);
            CREATE TABLE clausulas_documentales (id INTEGER PRIMARY KEY AUTOINCREMENT, archivo_id INTEGER, documento TEXT NOT NULL, numero_clausula TEXT, titulo_clausula TEXT, texto_clausula TEXT NOT NULL, tipo_clausula TEXT, estado_cumplimiento TEXT DEFAULT 'OBSERVADO', alerta_legal TEXT);
            CREATE TABLE hallazgos_dspm (id INTEGER PRIMARY KEY AUTOINCREMENT, codigo_regla TEXT NOT NULL, titulo TEXT NOT NULL, descripcion TEXT NOT NULL, nivel_riesgo TEXT NOT NULL, elemento_afectado TEXT NOT NULL, origen_archivo TEXT NOT NULL, control_iso27701 TEXT NOT NULL, principio_iso29100 TEXT NOT NULL, articulo_ley29733 TEXT NOT NULL, directiva_seguridad TEXT NOT NULL, multa_estimada_uit REAL NOT NULL, multa_estimada_pen REAL NOT NULL, precedente_anpd TEXT NOT NULL, estado TEXT DEFAULT 'PENDIENTE', fecha_deteccion TEXT NOT NULL);
            CREATE TABLE interacciones_coach (id INTEGER PRIMARY KEY AUTOINCREMENT, hallazgo_id INTEGER, timestamp TEXT NOT NULL, rol TEXT NOT NULL, mensaje TEXT NOT NULL, pensamiento_reasoning TEXT, parche_sql TEXT);
            INSERT INTO archivos_cargados (nombre_archivo, tipo_archivo, fecha_carga, tamano_bytes, resumen_analisis) VALUES ('vps_doc.pdf', 'PDF', '2026-11-01', 999, 'vps');
        """)
        conn.commit()

    target = vol / "unsa_pims.db"
    monkeypatch.setenv("DATABASE_PATH", str(target))
    init_db()

    with sqlite3.connect(target) as conn:
        assert conn.execute("SELECT COUNT(*) FROM archivos_cargados WHERE nombre_archivo='vps_doc.pdf'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM core_incident").fetchone()[0] == 36
    assert (vol / "unsa_pims_normativa.db").exists()
    assert (vol / "unsa_pims_unsa_info.db").exists()
    assert (vol / "unsa_pims_plataforma.db").exists()
