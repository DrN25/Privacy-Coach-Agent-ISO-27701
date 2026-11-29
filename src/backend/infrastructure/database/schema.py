"""Esquema SQLite unificado e idempotente (Inspector DSPM + PIMS UNSA) y migraciones."""

from datetime import datetime
import sqlite3

from .seed import seed_pims_data

MAIN_SCHEMA_VERSION = 2


def init_dspm_tables(conn: sqlite3.Connection) -> None:
    """Crea tablas del Inspector SQL/PDF y repara restricciones legadas de forma segura."""
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        applied_at TEXT NOT NULL
    ) STRICT;
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS archivos_cargados (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nombre_archivo TEXT NOT NULL,
        tipo_archivo TEXT NOT NULL,
        fecha_carga TEXT NOT NULL,
        tamano_bytes INTEGER,
        resumen_analisis TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS inventario_activos_datos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        archivo_id INTEGER,
        nombre_tabla TEXT NOT NULL,
        nombre_columna TEXT NOT NULL,
        tipo_sql TEXT NOT NULL,
        es_clave_primaria INTEGER DEFAULT 0,
        es_clave_foranea INTEGER DEFAULT 0,
        categoria_sensible TEXT NOT NULL,
        es_dato_sensible INTEGER DEFAULT 0,
        nivel_confianza REAL DEFAULT 1.0,
        candado_deteccion TEXT,
        recomendacion_seguridad TEXT,
        FOREIGN KEY (archivo_id) REFERENCES archivos_cargados(id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS clausulas_documentales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        archivo_id INTEGER,
        documento TEXT NOT NULL,
        numero_clausula TEXT,
        titulo_clausula TEXT,
        texto_clausula TEXT NOT NULL,
        tipo_clausula TEXT,
        estado_cumplimiento TEXT DEFAULT 'OBSERVADO',
        alerta_legal TEXT,
        FOREIGN KEY (archivo_id) REFERENCES archivos_cargados(id)
    );
    """)

    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='hallazgos_dspm'")
    old_schema = cursor.fetchone()
    if old_schema and "UNIQUE" in old_schema[0]:
        cursor.execute("ALTER TABLE hallazgos_dspm RENAME TO _hallazgos_dspm_old")
        cursor.execute("""
        CREATE TABLE hallazgos_dspm (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_regla TEXT NOT NULL,
            titulo TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            nivel_riesgo TEXT NOT NULL,
            elemento_afectado TEXT NOT NULL,
            origen_archivo TEXT NOT NULL,
            control_iso27701 TEXT NOT NULL,
            principio_iso29100 TEXT NOT NULL,
            articulo_ley29733 TEXT NOT NULL,
            directiva_seguridad TEXT NOT NULL,
            multa_estimada_uit REAL NOT NULL,
            multa_estimada_pen REAL NOT NULL,
            precedente_anpd TEXT NOT NULL,
            estado TEXT DEFAULT 'PENDIENTE',
            fecha_deteccion TEXT NOT NULL
        );
        """)
        cursor.execute("INSERT INTO hallazgos_dspm SELECT * FROM _hallazgos_dspm_old")
        cursor.execute("DROP TABLE _hallazgos_dspm_old")
    else:
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS hallazgos_dspm (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo_regla TEXT NOT NULL,
            titulo TEXT NOT NULL,
            descripcion TEXT NOT NULL,
            nivel_riesgo TEXT NOT NULL,
            elemento_afectado TEXT NOT NULL,
            origen_archivo TEXT NOT NULL,
            control_iso27701 TEXT NOT NULL,
            principio_iso29100 TEXT NOT NULL,
            articulo_ley29733 TEXT NOT NULL,
            directiva_seguridad TEXT NOT NULL,
            multa_estimada_uit REAL NOT NULL,
            multa_estimada_pen REAL NOT NULL,
            precedente_anpd TEXT NOT NULL,
            estado TEXT DEFAULT 'PENDIENTE',
            fecha_deteccion TEXT NOT NULL
        );
        """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_hallazgos_codigo ON hallazgos_dspm(codigo_regla);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_inventario_archivo_cat ON inventario_activos_datos(archivo_id, categoria_sensible);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_clausulas_archivo_estado ON clausulas_documentales(archivo_id, estado_cumplimiento);")

    # Reparar FK legado o roto en interacciones_coach (que impedía hallazgo_id=0 o limpiado de hallazgos_dspm)
    cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='interacciones_coach'")
    coach_schema = cursor.fetchone()
    if coach_schema and ("_hallazgos_dspm_old" in coach_schema[0] or "FOREIGN KEY" in coach_schema[0].upper()):
        conn.execute("PRAGMA foreign_keys = OFF;")
        cursor.execute("""
        CREATE TABLE _interacciones_coach_v2 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hallazgo_id INTEGER DEFAULT 0,
            timestamp TEXT NOT NULL,
            rol TEXT NOT NULL,
            mensaje TEXT NOT NULL,
            pensamiento_reasoning TEXT,
            parche_sql TEXT
        );
        """)
        cursor.execute("""
            INSERT INTO _interacciones_coach_v2 (id, hallazgo_id, timestamp, rol, mensaje, pensamiento_reasoning, parche_sql)
            SELECT id, hallazgo_id, timestamp, rol, mensaje, pensamiento_reasoning, parche_sql FROM interacciones_coach
        """)
        cursor.execute("DROP TABLE interacciones_coach")
        cursor.execute("ALTER TABLE _interacciones_coach_v2 RENAME TO interacciones_coach")
        conn.commit()
        conn.execute("PRAGMA foreign_keys = ON;")
    else:
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS interacciones_coach (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hallazgo_id INTEGER DEFAULT 0,
            timestamp TEXT NOT NULL,
            rol TEXT NOT NULL,
            mensaje TEXT NOT NULL,
            pensamiento_reasoning TEXT,
            parche_sql TEXT
        );
        """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_interacciones_hallazgo ON interacciones_coach(hallazgo_id, id);")
    conn.commit()


def ensure_pims_migrations(conn: sqlite3.Connection) -> None:
    """Agrega de forma idempotente columnas nuevas a tablas PIMS ya existentes."""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(a6_corrective_action)").fetchall()}
    if not cols:
        return
    changed = False
    if "source_type" not in cols:
        conn.execute("ALTER TABLE a6_corrective_action ADD COLUMN source_type TEXT NOT NULL DEFAULT 'INCIDENTE'")
        changed = True
    if "iso27701_control_id" not in cols:
        conn.execute("ALTER TABLE a6_corrective_action ADD COLUMN iso27701_control_id TEXT DEFAULT 'A.3.12'")
        changed = True
    if changed:
        conn.commit()


def init_pims_tables(conn: sqlite3.Connection) -> None:
    """Crea tablas core_* y a6_* si no existen y ejecuta semilla determinista 2023-2026."""
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS auth_user (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        password TEXT NOT NULL DEFAULT '!unusable',
        last_login TEXT,
        is_superuser INTEGER NOT NULL DEFAULT 0,
        username TEXT NOT NULL UNIQUE,
        first_name TEXT NOT NULL DEFAULT '',
        last_name TEXT NOT NULL DEFAULT '',
        email TEXT NOT NULL DEFAULT '',
        is_staff INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1,
        date_joined TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS core_userprofile (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        area TEXT,
        position TEXT,
        user_id INTEGER NOT NULL REFERENCES auth_user(id),
        is_platform_admin INTEGER NOT NULL DEFAULT 0,
        must_change_password INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS core_process (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        is_deleted INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        type TEXT NOT NULL,
        area TEXT NOT NULL,
        responsible TEXT NOT NULL,
        objective TEXT NOT NULL,
        status TEXT NOT NULL,
        created_by_id INTEGER NOT NULL DEFAULT 1,
        deleted_by_id INTEGER,
        updated_by_id INTEGER
    );

    CREATE TABLE IF NOT EXISTS core_asset (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        is_deleted INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        code TEXT NOT NULL,
        name TEXT NOT NULL,
        description TEXT,
        owner TEXT,
        custodians TEXT,
        location TEXT,
        is_data_asset INTEGER NOT NULL DEFAULT 1,
        category TEXT,
        classification TEXT,
        usage_frequency TEXT,
        confidentiality TEXT,
        integrity TEXT,
        availability TEXT,
        weight_confidentiality REAL NOT NULL DEFAULT 1.0,
        weight_integrity REAL NOT NULL DEFAULT 1.0,
        weight_availability REAL NOT NULL DEFAULT 1.0,
        purpose TEXT,
        data_categories TEXT NOT NULL DEFAULT '[]',
        role TEXT,
        pii_controls TEXT NOT NULL DEFAULT '[]',
        legal_basis TEXT,
        purpose_detail TEXT,
        collection_origin TEXT,
        collection_procedure TEXT,
        data_usage TEXT,
        retention_period TEXT,
        disposal_method TEXT,
        third_party_transfer INTEGER NOT NULL DEFAULT 0,
        national_transfers TEXT NOT NULL DEFAULT '[]',
        cross_border_flow INTEGER NOT NULL DEFAULT 0,
        international_flows TEXT NOT NULL DEFAULT '[]',
        times_compromised INTEGER DEFAULT 0,
        processes_affected TEXT,
        loss_range TEXT,
        relevance TEXT,
        created_by_id INTEGER NOT NULL DEFAULT 1,
        deleted_by_id INTEGER,
        updated_by_id INTEGER,
        process_id INTEGER,
        asset_value REAL DEFAULT 3.0,
        cid_method TEXT NOT NULL DEFAULT 'A',
        legacy_code TEXT
    );

    CREATE TABLE IF NOT EXISTS core_incident (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        is_deleted INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        incident_code TEXT NOT NULL UNIQUE,
        rep_document_number TEXT,
        rep_document_expiry TEXT,
        rep_first_name TEXT,
        rep_last_name_p TEXT,
        rep_last_name_m TEXT,
        rep_position TEXT,
        rep_phone TEXT,
        rep_email TEXT,
        entity_type TEXT DEFAULT 'P',
        entity_ruc TEXT DEFAULT '20140798781',
        entity_name TEXT DEFAULT 'Universidad Nacional de San Agustín de Arequipa',
        entity_phone TEXT DEFAULT '054-282828',
        entity_extension TEXT DEFAULT '101',
        entity_department TEXT DEFAULT 'Arequipa',
        entity_province TEXT DEFAULT 'Arequipa',
        entity_district TEXT DEFAULT 'Arequipa',
        involves_personal_data INTEGER NOT NULL DEFAULT 1,
        incident_date TEXT NOT NULL,
        incident_time TEXT,
        detection_date TEXT,
        detection_time TEXT,
        incident_type TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'I',
        severity TEXT DEFAULT 'M',
        impact TEXT DEFAULT 'M',
        title TEXT NOT NULL,
        description TEXT,
        reported_by TEXT,
        assigned_to TEXT,
        affected_treatment TEXT,
        dpo_contact_name TEXT,
        dpo_contact_email TEXT,
        dpo_contact_phone TEXT,
        affected_data_types TEXT NOT NULL DEFAULT '[]',
        num_affected_subjects INTEGER DEFAULT 0,
        compromised_system TEXT,
        affected_url TEXT,
        evidence_refs TEXT,
        measure_updated_registry TEXT DEFAULT 'N',
        measure_new_security TEXT DEFAULT 'N',
        measure_improved_policies TEXT DEFAULT 'N',
        measure_considered_resolved TEXT DEFAULT 'N',
        measure_reported_authorities TEXT DEFAULT 'N',
        security_measures_adopted TEXT NOT NULL DEFAULT '{}',
        resolved_date TEXT,
        affected_cid TEXT NOT NULL DEFAULT '{}',
        created_by_id INTEGER NOT NULL DEFAULT 601,
        deleted_by_id INTEGER,
        updated_by_id INTEGER
    );

    CREATE TABLE IF NOT EXISTS core_incidentaction (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        action_type TEXT NOT NULL,
        responsible TEXT,
        action_date TEXT,
        description TEXT NOT NULL,
        evidence TEXT,
        position INTEGER NOT NULL DEFAULT 1,
        incident_id INTEGER NOT NULL REFERENCES core_incident(id)
    );

    CREATE TABLE IF NOT EXISTS core_incidenthistory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT NOT NULL,
        changed_at TEXT NOT NULL,
        actor TEXT,
        description TEXT NOT NULL,
        recipients_snapshot TEXT,
        changed_by_id INTEGER,
        incident_id INTEGER NOT NULL REFERENCES core_incident(id)
    );

    CREATE TABLE IF NOT EXISTS core_incidentattachment (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file TEXT NOT NULL,
        file_name TEXT NOT NULL,
        uploaded_at TEXT NOT NULL,
        incident_id INTEGER NOT NULL REFERENCES core_incident(id),
        uploaded_by_id INTEGER
    );

    CREATE TABLE IF NOT EXISTS core_incidentrecipient (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT NOT NULL,
        label TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS core_securitylog (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        action TEXT NOT NULL,
        module TEXT NOT NULL,
        object_type TEXT,
        object_id INTEGER,
        detail TEXT,
        ip_address TEXT,
        created_at TEXT NOT NULL,
        user_id INTEGER
    );

    CREATE TABLE IF NOT EXISTS core_auditfinding (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        classification TEXT NOT NULL,
        description TEXT NOT NULL,
        evidence TEXT,
        position INTEGER NOT NULL DEFAULT 1,
        audit_id INTEGER NOT NULL
    );

    CREATE TABLE IF NOT EXISTS a6_system_config (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        org_name TEXT NOT NULL,
        org_ruc TEXT NOT NULL,
        legal_rep_name TEXT NOT NULL,
        dpo_user_id INTEGER,
        dpo_name TEXT NOT NULL,
        dpo_email TEXT NOT NULL,
        ciso_user_id INTEGER,
        uit_value_pen REAL NOT NULL DEFAULT 5150.0,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS a6_incident_ext (
        incident_id INTEGER PRIMARY KEY REFERENCES core_incident(id),
        involves_personal_data INTEGER NOT NULL DEFAULT 1,
        iso27701_control_id TEXT NOT NULL DEFAULT 'A.3.12',
        regla_codigo TEXT,
        asset_id INTEGER,
        source_finding_id INTEGER,
        consequences_summary TEXT,
        data_recovered_status TEXT NOT NULL DEFAULT 'NO_APLICA',
        data_recovered_detail TEXT,
        anpd_notified INTEGER NOT NULL DEFAULT 0,
        anpd_notified_at TEXT,
        anpd_official_ref TEXT,
        anpd_delay_justification TEXT,
        subjects_notified INTEGER NOT NULL DEFAULT 0,
        subjects_notified_at TEXT,
        subjects_notice_channel TEXT,
        multa_estimada_uit REAL DEFAULT 0.0,
        precedente_anpd TEXT,
        updated_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS a6_corrective_action (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        incident_id INTEGER UNIQUE REFERENCES core_incident(id),
        mc_code TEXT UNIQUE NOT NULL,
        nonconformity_desc TEXT,
        identified_on TEXT,
        identified_by_id INTEGER,
        identified_by_name TEXT,
        identified_signature TEXT,
        root_cause TEXT,
        similar_mc_ref TEXT,
        action_required INTEGER NOT NULL DEFAULT 1,
        action_to_implement TEXT,
        notify_who TEXT,
        approved_by_name TEXT,
        due_date TEXT,
        responsible_id INTEGER,
        responsible_name TEXT,
        implemented_on TEXT,
        implemented_signature TEXT,
        effectiveness_reviewed_on TEXT,
        effectiveness_signature TEXT,
        doc_changes_required TEXT,
        doc_changes_signature TEXT,
        status TEXT NOT NULL DEFAULT 'ABIERTA',
        source_type TEXT NOT NULL DEFAULT 'INCIDENTE',
        iso27701_control_id TEXT DEFAULT 'A.3.12',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );

    CREATE INDEX IF NOT EXISTS idx_core_incident_status ON core_incident(status);
    CREATE INDEX IF NOT EXISTS idx_core_incident_status_sev ON core_incident(is_deleted, status, severity);
    CREATE INDEX IF NOT EXISTS idx_core_incident_detdate ON core_incident(detection_date);
    CREATE INDEX IF NOT EXISTS idx_a6_ext_control ON a6_incident_ext(iso27701_control_id);
    CREATE INDEX IF NOT EXISTS idx_a6_mc_status ON a6_corrective_action(status);
    """)
    conn.commit()
    ensure_pims_migrations(conn)
    seed_pims_data(conn)


def _record_main_migrations(conn: sqlite3.Connection) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.executemany(
        "INSERT OR IGNORE INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
        [
            (1, "initial_dspm_and_pims_core", now),
            (2, "fix_interacciones_fk_composite_indexes_and_multi_schema", now),
        ],
    )
    conn.execute(f"PRAGMA user_version = {MAIN_SCHEMA_VERSION};")
    conn.commit()


def init_core_and_dspm_tables(conn: sqlite3.Connection) -> None:
    """Inicializa en orden ambas capas del esquema SQLite principal y registra migración."""
    init_dspm_tables(conn)
    init_pims_tables(conn)
    _record_main_migrations(conn)
