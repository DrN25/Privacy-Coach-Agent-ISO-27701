"""Constructor del esquema SQLite `normativa` (RAG determinista ISO 27701, ISO 29100, Ley 29733, ANPD y DSPM)."""

from datetime import datetime
import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

from ...core.paths import KB_DATASETS_DIR
from ...core.rules_catalog import CATALOGO_REGLAS

NORMATIVA_SCHEMA_VERSION = 1


def _configure_sqlite_rw(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA synchronous = NORMAL;")


def _load_json(path: Path) -> Any:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def init_normativa_schema_db(db_path: Path, datasets_dir: Path = KB_DATASETS_DIR) -> Dict[str, int]:
    """Crea e indexa (tablas STRICT + FTS5) el archivo SQLite del esquema `normativa`."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        _configure_sqlite_rw(conn)
        current_ver = conn.execute("PRAGMA user_version;").fetchone()[0]
        has_controls = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='iso27701_controls'"
        ).fetchone()
        if current_ver >= NORMATIVA_SCHEMA_VERSION and has_controls:
            cnt_ctrl = conn.execute("SELECT COUNT(*) FROM iso27701_controls").fetchone()[0]
            if cnt_ctrl > 0:
                return {
                    "controls": cnt_ctrl,
                    "principles": conn.execute("SELECT COUNT(*) FROM iso29100_principles").fetchone()[0],
                    "anpd_sanctions": conn.execute("SELECT COUNT(*) FROM anpd_sanctions").fetchone()[0],
                    "ley29733_articles": conn.execute("SELECT COUNT(*) FROM ley29733_articles").fetchone()[0],
                    "rules": conn.execute("SELECT COUNT(*) FROM dspm_rules_catalog").fetchone()[0],
                }

        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS iso27701_controls (
                id TEXT PRIMARY KEY,
                standard TEXT NOT NULL DEFAULT 'ISO/IEC 27701:2025',
                table_ref TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL DEFAULT '',
                title TEXT NOT NULL,
                annex_b_guidance TEXT NOT NULL DEFAULT '',
                peru_legal_bridge_json TEXT NOT NULL DEFAULT '{}',
                gdpr_mapping_json TEXT NOT NULL DEFAULT '[]'
            ) STRICT;

            CREATE TABLE IF NOT EXISTS iso29100_principles (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                ley_29733_principle TEXT NOT NULL DEFAULT ''
            ) STRICT;

            CREATE TABLE IF NOT EXISTS control_principle_edges (
                control_id TEXT NOT NULL REFERENCES iso27701_controls(id) ON DELETE CASCADE,
                principle_id TEXT NOT NULL REFERENCES iso29100_principles(id) ON DELETE CASCADE,
                PRIMARY KEY (control_id, principle_id)
            ) STRICT;

            CREATE TABLE IF NOT EXISTS ley29733_articles (
                id TEXT PRIMARY KEY,
                articulo TEXT NOT NULL,
                titulo TEXT NOT NULL DEFAULT '',
                texto TEXT NOT NULL DEFAULT ''
            ) STRICT;

            CREATE TABLE IF NOT EXISTS anpd_sanctions (
                id INTEGER PRIMARY KEY,
                entidad TEXT NOT NULL DEFAULT '',
                sector TEXT NOT NULL DEFAULT '',
                resolucion_principal TEXT NOT NULL DEFAULT '',
                multa_total_uit REAL NOT NULL DEFAULT 0.0,
                infracciones_json TEXT NOT NULL DEFAULT '[]',
                medidas_correctivas_json TEXT NOT NULL DEFAULT '[]',
                raw_json TEXT NOT NULL DEFAULT '{}'
            ) STRICT;

            CREATE TABLE IF NOT EXISTS dspm_rules_catalog (
                codigo TEXT PRIMARY KEY,
                titulo TEXT NOT NULL,
                nivel_riesgo TEXT NOT NULL,
                control_iso27701 TEXT NOT NULL,
                principio_iso29100 TEXT NOT NULL,
                articulo_ley29733 TEXT NOT NULL,
                directiva_seguridad TEXT NOT NULL,
                multa_estimada_uit REAL NOT NULL,
                multa_estimada_pen REAL NOT NULL,
                precedente_anpd TEXT NOT NULL,
                tipo_hallazgo TEXT NOT NULL,
                remediacion_sugerida TEXT NOT NULL DEFAULT ''
            ) STRICT;

            CREATE TABLE IF NOT EXISTS schema_metadata (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            ) STRICT;

            CREATE VIRTUAL TABLE IF NOT EXISTS iso27701_controls_fts USING fts5(
                id UNINDEXED,
                title,
                category,
                annex_b_guidance,
                peru_legal_bridge_json,
                tokenize = 'unicode61 remove_diacritics 2'
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS anpd_sanctions_fts USING fts5(
                id UNINDEXED,
                entidad,
                sector,
                resolucion_principal,
                infracciones_json,
                medidas_correctivas_json,
                tokenize = 'unicode61 remove_diacritics 2'
            );

            CREATE INDEX IF NOT EXISTS idx_norm_edges_principle ON control_principle_edges(principle_id);
            CREATE INDEX IF NOT EXISTS idx_norm_anpd_sector ON anpd_sanctions(sector);
            CREATE INDEX IF NOT EXISTS idx_norm_anpd_uit ON anpd_sanctions(multa_total_uit DESC);
            """
        )

        iso27701 = _load_json(datasets_dir / "iso27701_2025_graph.json")
        iso29100 = _load_json(datasets_dir / "iso29100_2024_principles.json")
        ley29733 = _load_json(datasets_dir / "ley_29733_articulos.json")
        raw_sanctions = _load_json(datasets_dir / "anpd_sanciones_dataset.json")
        sanctions_list = raw_sanctions if isinstance(raw_sanctions, list) else raw_sanctions.get("sanciones", [])

        principles = iso29100.get("principles", []) if isinstance(iso29100, dict) else []
        controls = iso27701.get("controls", []) if isinstance(iso27701, dict) else []
        articles = (ley29733.get("articulos", {}) if isinstance(ley29733, dict) else {}).items()

        with conn:
            conn.execute("DELETE FROM control_principle_edges")
            conn.execute("DELETE FROM iso27701_controls")
            conn.execute("DELETE FROM iso29100_principles")
            conn.execute("DELETE FROM ley29733_articles")
            conn.execute("DELETE FROM anpd_sanctions")
            conn.execute("DELETE FROM dspm_rules_catalog")
            conn.execute("DELETE FROM iso27701_controls_fts")
            conn.execute("DELETE FROM anpd_sanctions_fts")

            principle_ids = set()
            for p in principles:
                pid = str(p["id"])
                principle_ids.add(pid)
                conn.execute(
                    """
                    INSERT INTO iso29100_principles (id, name, description, ley_29733_principle)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        pid,
                        str(p.get("name") or p.get("title") or pid),
                        str(p.get("description") or ""),
                        str(p.get("ley_29733_principle") or ""),
                    ),
                )

            edges_rows: List[tuple[str, str]] = []
            for c in controls:
                cid = str(c["id"])
                bridge_json = json.dumps(c.get("peru_legal_bridge") or {}, ensure_ascii=False)
                gdpr_json = json.dumps(c.get("gdpr_mapping") or [], ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO iso27701_controls (
                        id, standard, table_ref, role, category, title,
                        annex_b_guidance, peru_legal_bridge_json, gdpr_mapping_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        str(c.get("standard") or "ISO/IEC 27701:2025"),
                        str(c.get("table") or ""),
                        str(c.get("role") or ""),
                        str(c.get("category") or ""),
                        str(c.get("title") or ""),
                        str(c.get("annex_b_guidance") or ""),
                        bridge_json,
                        gdpr_json,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO iso27701_controls_fts (id, title, category, annex_b_guidance, peru_legal_bridge_json)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        cid,
                        str(c.get("title") or ""),
                        str(c.get("category") or ""),
                        str(c.get("annex_b_guidance") or ""),
                        bridge_json,
                    ),
                )
                for p_str in c.get("iso29100_principles", []):
                    p_key = str(p_str).split(":")[0].strip()
                    if p_key in principle_ids and (cid, p_key) not in edges_rows:
                        edges_rows.append((cid, p_key))

            conn.executemany(
                "INSERT OR IGNORE INTO control_principle_edges (control_id, principle_id) VALUES (?, ?)",
                edges_rows,
            )

            for key, art in articles:
                conn.execute(
                    "INSERT INTO ley29733_articles (id, articulo, titulo, texto) VALUES (?, ?, ?, ?)",
                    (
                        str(key),
                        str(art.get("articulo") or key),
                        str(art.get("titulo") or ""),
                        str(art.get("texto") or ""),
                    ),
                )

            for idx, s in enumerate(sanctions_list, 1):
                sid = int(s.get("id") or idx)
                res_list = s.get("resoluciones") or []
                res_main = str(res_list[0] if res_list else s.get("resolucion") or "")
                infrac_json = json.dumps(s.get("infracciones") or [], ensure_ascii=False)
                mc_json = json.dumps(s.get("medidas_correctivas") or [], ensure_ascii=False)
                raw_json = json.dumps(s, ensure_ascii=False)
                conn.execute(
                    """
                    INSERT INTO anpd_sanctions (
                        id, entidad, sector, resolucion_principal, multa_total_uit,
                        infracciones_json, medidas_correctivas_json, raw_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sid,
                        str(s.get("entidad") or ""),
                        str(s.get("sector") or ""),
                        res_main,
                        float(s.get("multa_total_uit") or s.get("multa_uit") or 0.0),
                        infrac_json,
                        mc_json,
                        raw_json,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO anpd_sanctions_fts (id, entidad, sector, resolucion_principal, infracciones_json, medidas_correctivas_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (sid, str(s.get("entidad") or ""), str(s.get("sector") or ""), res_main, infrac_json, mc_json),
                )

            for code, rule in CATALOGO_REGLAS.items():
                conn.execute(
                    """
                    INSERT INTO dspm_rules_catalog (
                        codigo, titulo, nivel_riesgo, control_iso27701, principio_iso29100,
                        articulo_ley29733, directiva_seguridad, multa_estimada_uit, multa_estimada_pen,
                        precedente_anpd, tipo_hallazgo, remediacion_sugerida
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        code,
                        str(rule["titulo"]),
                        str(rule["nivel_riesgo"]),
                        str(rule["control_iso27701"]),
                        str(rule["principio_iso29100"]),
                        str(rule["articulo_ley29733"]),
                        str(rule["directiva_seguridad"]),
                        float(rule["multa_estimada_uit"]),
                        float(rule["multa_estimada_pen"]),
                        str(rule["precedente_anpd"]),
                        str(rule["tipo_hallazgo"]),
                        str(rule.get("remediacion_sugerida") or ""),
                    ),
                )

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.executemany(
                "INSERT OR REPLACE INTO schema_metadata (key, value) VALUES (?, ?)",
                [
                    ("schema_name", "normativa"),
                    ("version", str(NORMATIVA_SCHEMA_VERSION)),
                    ("synced_at", now),
                ],
            )
        conn.execute(f"PRAGMA user_version = {NORMATIVA_SCHEMA_VERSION};")
        return {
            "controls": len(controls),
            "principles": len(principles),
            "anpd_sanctions": len(sanctions_list),
            "ley29733_articles": len(ley29733.get("articulos", {}) if isinstance(ley29733, dict) else {}),
            "rules": len(CATALOGO_REGLAS),
        }
    finally:
        conn.close()
