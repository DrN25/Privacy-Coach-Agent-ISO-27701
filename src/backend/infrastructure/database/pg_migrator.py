"""Migrador determinista de esquemas PostgreSQL (BD/) a esquemas SQLite (`unsa_info` y `plataforma`)."""

from datetime import datetime
import logging
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Tuple

from ...core.paths import BD_SQL_DIR

logger = logging.getLogger("pims.pg_migrator")

PG_SCHEMA_MIGRATION_VERSION = 1

_UNESCAPE_MAP = {"n": "\n", "r": "\r", "t": "\t", "\\": "\\", "b": "\b", "f": "\f"}


def _configure_rw(conn: sqlite3.Connection) -> None:
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 5000;")
    conn.execute("PRAGMA synchronous = NORMAL;")


def _map_pg_type(raw_type: str) -> str:
    low = re.sub(r"\s+CONSTRAINT\s+\S+.*$", "", raw_type.strip(), flags=re.I)
    low = re.sub(r"\s+(?:NOT NULL|NULL|DEFAULT\b.*)$", "", low, flags=re.I).strip().lower()
    if any(t in low for t in ("bigint", "integer", "smallint", "boolean")):
        return "INTEGER"
    if any(t in low for t in ("numeric", "real", "double", "float", "decimal")):
        return "REAL"
    if "bytea" in low:
        return "BLOB"
    return "TEXT"


def _unescape_copy_field(raw: str, is_bool: bool) -> Any:
    if raw == r"\N":
        return None
    out: List[str] = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and i + 1 < len(raw):
            nxt = raw[i + 1]
            out.append(_UNESCAPE_MAP.get(nxt, nxt))
            i += 2
        else:
            out.append(ch)
            i += 1
    val = "".join(out)
    if is_bool:
        if val in ("t", "true", "TRUE", "1"):
            return 1
        if val in ("f", "false", "FALSE", "0"):
            return 0
    return val


def _extract_pg_constraints(dump_txt: str) -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    pks: Dict[str, str] = {}
    uniques: Dict[str, List[str]] = {}
    for m in re.finditer(
        r"ALTER TABLE ONLY\s+([a-zA-Z0-9_.]+)\s+ADD CONSTRAINT\s+\S+\s+PRIMARY KEY\s*\(([^)]+)\);",
        dump_txt,
        re.I,
    ):
        pks[m.group(1).lower()] = m.group(2).strip()
    for m in re.finditer(
        r"ALTER TABLE ONLY\s+([a-zA-Z0-9_.]+)\s+ADD CONSTRAINT\s+\S+\s+UNIQUE\s*\(([^)]+)\);",
        dump_txt,
        re.I,
    ):
        uniques.setdefault(m.group(1).lower(), []).append(m.group(2).strip())
    return pks, uniques


def _build_sqlite_ddl_from_dump(
    dump_txt: str,
) -> Tuple[Dict[str, List[Tuple[str, str, Dict[str, str]]]], Dict[str, Dict[str, str]]]:
    pks, uniques = _extract_pg_constraints(dump_txt)
    ddls: Dict[str, List[Tuple[str, str, Dict[str, str]]]] = {"demo": [], "public": []}
    col_types_by_table: Dict[str, Dict[str, str]] = {}

    for m in re.finditer(
        r"CREATE TABLE\s+([a-zA-Z0-9_.]+)\s*\((.*?)\);",
        dump_txt,
        re.S | re.I,
    ):
        full_name = m.group(1).lower()
        body = m.group(2)
        if "." not in full_name:
            continue
        pg_schema, table_name = full_name.split(".", 1)
        if pg_schema not in ddls:
            continue

        pk_cols = pks.get(full_name, "")
        pk_parts = [c.strip().strip('"') for c in pk_cols.split(",") if c.strip()]
        col_defs: List[str] = []
        raw_col_map: Dict[str, str] = {}

        for raw_line in body.splitlines():
            line = raw_line.strip().rstrip(",")
            if not line or line.upper().startswith(("CONSTRAINT", "PRIMARY", "FOREIGN", "UNIQUE", "CHECK")):
                continue
            col_name, rest = line.split(None, 1)
            col_clean = col_name.strip('"')
            sq_type = _map_pg_type(rest)
            raw_col_map[col_clean] = "boolean" if "boolean" in rest.lower() else sq_type
            not_null = " NOT NULL" if re.search(r"\bNOT NULL\b", rest, re.I) else ""
            if len(pk_parts) == 1 and pk_parts[0] == col_clean:
                col_defs.append(f'"{col_clean}" {sq_type} PRIMARY KEY')
            else:
                col_defs.append(f'"{col_clean}" {sq_type}{not_null}')

        if len(pk_parts) > 1:
            cols_joined = ", ".join(f'"{c}"' for c in pk_parts)
            col_defs.append(f"PRIMARY KEY ({cols_joined})")
        for ucols in uniques.get(full_name, []):
            u_joined = ", ".join(f'"{c.strip().strip(chr(34))}"' for c in ucols.split(",") if c.strip())
            col_defs.append(f"UNIQUE ({u_joined})")

        ddl_sql = f'CREATE TABLE IF NOT EXISTS "{table_name}" (\n    ' + ",\n    ".join(col_defs) + "\n);"
        ddls[pg_schema].append((table_name, ddl_sql, raw_col_map))
        col_types_by_table[full_name] = raw_col_map

    return ddls, col_types_by_table


def _replace_outside_quotes(sql: str) -> str:
    """Convierte expresiones PG a SQLite respetando literales entre comillas simples."""
    out: List[str] = []
    i = 0
    in_quote = False
    buf: List[str] = []

    def _transform_unquoted(chunk: str) -> str:
        c = re.sub(r"::[a-zA-Z0-9_\[\]]+", "", chunk)
        c = re.sub(
            r"\bNOW\s*\(\s*\)\s*-\s*INTERVAL\s*'([^']+)'",
            lambda match: f"datetime('now', '-{match.group(1)}')",
            c,
            flags=re.I,
        )
        c = re.sub(
            r"\bNOW\s*\(\s*\)\s*\+\s*INTERVAL\s*'([^']+)'",
            lambda match: f"datetime('now', '+{match.group(1)}')",
            c,
            flags=re.I,
        )
        c = re.sub(r"\bNOW\s*\(\s*\)", "datetime('now')", c, flags=re.I)
        c = re.sub(r"\btrue\b", "1", c, flags=re.I)
        c = re.sub(r"\bfalse\b", "0", c, flags=re.I)
        return c

    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            if not in_quote:
                if buf:
                    out.append(_transform_unquoted("".join(buf)))
                    buf.clear()
                in_quote = True
                buf.append(ch)
            else:
                buf.append(ch)
                if i + 1 < n and sql[i + 1] == "'":
                    buf.append(sql[i + 1])
                    i += 1
                else:
                    out.append("".join(buf))
                    buf.clear()
                    in_quote = False
        else:
            buf.append(ch)
        i += 1

    if buf:
        out.append("".join(buf) if in_quote else _transform_unquoted("".join(buf)))
    return "".join(out)


def _split_sql_statements(raw_sql: str) -> List[str]:
    clean_lines = [line for line in raw_sql.splitlines() if not line.lstrip().startswith("--")]
    cleaned = "\n".join(clean_lines)
    stmts: List[str] = []
    buf: List[str] = []
    in_quote = False
    i = 0
    while i < len(cleaned):
        ch = cleaned[i]
        buf.append(ch)
        if ch == "'":
            if in_quote and i + 1 < len(cleaned) and cleaned[i + 1] == "'":
                buf.append(cleaned[i + 1])
                i += 1
            else:
                in_quote = not in_quote
        elif ch == ";" and not in_quote:
            stmt = "".join(buf).strip()
            if stmt:
                stmts.append(stmt)
            buf.clear()
        i += 1
    if buf and "".join(buf).strip():
        stmts.append("".join(buf).strip())
    return stmts


def _apply_team_sql_file(
    sql_path: Path,
    conns: Dict[str, sqlite3.Connection],
) -> int:
    raw = sql_path.read_text(encoding="utf-8", errors="ignore")
    applied = 0
    for stmt in _split_sql_statements(raw):
        upper = stmt.lstrip().upper()
        if upper.startswith(("SET SEARCH_PATH", "\\")):
            continue

        stmt_norm = re.sub(
            r"\bNOW\s*\(\s*\)\s*([+-])\s*INTERVAL\s*'([^']+)'",
            lambda m: f"datetime('now', '{m.group(1)}{m.group(2)}')",
            stmt,
            flags=re.I,
        )
        stmt_norm = re.sub(
            r"\bCURRENT_DATE\s*([+-])\s*INTERVAL\s*'([^']+)'",
            lambda m: f"date('now', '{m.group(1)}{m.group(2)}')",
            stmt_norm,
            flags=re.I,
        )
        stmt_norm = re.sub(r"\bCURRENT_DATE\b", "date('now')", stmt_norm, flags=re.I)
        stmt_sq = _replace_outside_quotes(stmt_norm)

        target_schema = "demo"
        if re.search(r"\bINTO\s+public\.", stmt_sq, re.I):
            target_schema = "public"
            stmt_sq = re.sub(r"\bpublic\.", "", stmt_sq, flags=re.I)
        else:
            stmt_sq = re.sub(r"\bdemo\.", "", stmt_sq, flags=re.I)

        target_conn = conns[target_schema]
        try:
            target_conn.execute(stmt_sq)
            applied += 1
        except sqlite3.IntegrityError as exc:
            # Si choca un UNIQUE secundario (p. ej. username/email en demo), reintentar ignorando conflicto
            if "INSERT INTO" in stmt_sq.upper():
                stmt_ignore = re.sub(r"\bON CONFLICT\b.*$", "", stmt_sq.rstrip(";"), flags=re.S | re.I)
                stmt_ignore = re.sub(r"^INSERT INTO", "INSERT OR IGNORE INTO", stmt_ignore, count=1, flags=re.I)
                target_conn.execute(stmt_ignore)
                applied += 1
            else:
                logger.warning("Omitiendo conflicto en %s: %s", sql_path.name, exc)
    return applied


def migrate_postgres_bd_to_sqlite(
    unsa_info_db: Path,
    plataforma_db: Path,
    bd_dir: Path = BD_SQL_DIR,
) -> Dict[str, Any]:
    """Migra las 73 tablas de BD/gestitel_base_de_datos.sql + BD/equipos/ a SQLite."""
    dump_path = bd_dir / "gestitel_base_de_datos.sql"
    if not dump_path.exists():
        return {"migrated": False, "reason": f"No encontrado {dump_path}", "demo_tables": 0, "public_tables": 0}

    unsa_info_db.parent.mkdir(parents=True, exist_ok=True)
    plataforma_db.parent.mkdir(parents=True, exist_ok=True)

    conn_demo = sqlite3.connect(str(unsa_info_db), timeout=5.0)
    conn_pub = sqlite3.connect(str(plataforma_db), timeout=5.0)
    try:
        _configure_rw(conn_demo)
        _configure_rw(conn_pub)

        ver_demo = conn_demo.execute("PRAGMA user_version;").fetchone()[0]
        ver_pub = conn_pub.execute("PRAGMA user_version;").fetchone()[0]
        if ver_demo >= PG_SCHEMA_MIGRATION_VERSION and ver_pub >= PG_SCHEMA_MIGRATION_VERSION:
            demo_cnt = conn_demo.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT IN ('migration_metadata')"
            ).fetchone()[0]
            pub_cnt = conn_pub.execute(
                "SELECT COUNT(*) FROM sqlite_master WHERE type='table' AND name NOT IN ('migration_metadata')"
            ).fetchone()[0]
            if demo_cnt >= 50 and pub_cnt >= 10:
                return {"migrated": True, "demo_tables": demo_cnt, "public_tables": pub_cnt, "cached": True}

        dump_txt = dump_path.read_text(encoding="utf-8", errors="ignore")
        ddls, col_types_by_table = _build_sqlite_ddl_from_dump(dump_txt)
        conns = {"demo": conn_demo, "public": conn_pub}

        with conn_demo, conn_pub:
            for pg_schema, items in ddls.items():
                c = conns[pg_schema]
                for table_name, ddl_sql, _ in items:
                    c.execute(ddl_sql)
                    c.execute(f'DELETE FROM "{table_name}"')  # nosec B608

            # Cargar bloques COPY FROM stdin mediante escáner línea por línea (inmune a bloques vacíos)
            copy_rows_total = 0
            copy_header_re = re.compile(r"^COPY\s+([a-zA-Z0-9_.]+)\s*\(([^)]+)\)\s+FROM stdin;$")
            lines = dump_txt.splitlines()
            li = 0
            while li < len(lines):
                hm = copy_header_re.match(lines[li].strip())
                if not hm:
                    li += 1
                    continue
                full_name = hm.group(1).lower()
                cols_raw = [c.strip().strip('"') for c in hm.group(2).split(",")]
                li += 1
                data_lines: List[str] = []
                while li < len(lines) and lines[li] != r"\.":
                    if lines[li]:
                        data_lines.append(lines[li])
                    li += 1
                li += 1
                if not data_lines or "." not in full_name:
                    continue
                pg_schema, table_name = full_name.split(".", 1)
                if pg_schema not in conns:
                    continue
                col_types = col_types_by_table.get(full_name, {})
                bool_flags = [col_types.get(col) == "boolean" for col in cols_raw]
                placeholders = ", ".join("?" for _ in cols_raw)
                cols_quoted = ", ".join(f'"{col}"' for col in cols_raw)
                insert_sql = f'INSERT INTO "{table_name}" ({cols_quoted}) VALUES ({placeholders})'  # nosec B608

                parsed_rows = []
                for line in data_lines:
                    parts = line.split("\t")
                    parsed_rows.append(
                        tuple(_unescape_copy_field(parts[idx], bool_flags[idx]) for idx in range(len(cols_raw)))
                    )
                conns[pg_schema].executemany(insert_sql, parsed_rows)
                copy_rows_total += len(parsed_rows)

            # Ejecutar scripts UNSA (Fase 0 + 8 equipos) sobre los esquemas migrados
            team_files: List[Path] = []
            base_unsa = bd_dir / "00_cimientos_unsa.sql"
            if base_unsa.exists():
                team_files.append(base_unsa)
            equipos_dir = bd_dir / "equipos"
            if equipos_dir.exists():
                team_files.extend(sorted(equipos_dir.glob("*.sql")))

            team_stmts = 0
            for tf in team_files:
                team_stmts += _apply_team_sql_file(tf, conns)

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for schema_label, c in (("unsa_info", conn_demo), ("plataforma", conn_pub)):
                c.execute(
                    """
                    CREATE TABLE IF NOT EXISTS migration_metadata (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    ) STRICT;
                    """
                )
                c.executemany(
                    "INSERT OR REPLACE INTO migration_metadata (key, value) VALUES (?, ?)",
                    [
                        ("schema_name", schema_label),
                        ("source_dump", "BD/gestitel_base_de_datos.sql"),
                        ("team_scripts_applied", str(len(team_files))),
                        ("migrated_at", now),
                    ],
                )

        conn_demo.execute(f"PRAGMA user_version = {PG_SCHEMA_MIGRATION_VERSION};")
        conn_pub.execute(f"PRAGMA user_version = {PG_SCHEMA_MIGRATION_VERSION};")
        return {
            "migrated": True,
            "cached": False,
            "demo_tables": len(ddls["demo"]),
            "public_tables": len(ddls["public"]),
            "copy_rows": copy_rows_total,
            "team_stmts": team_stmts,
        }
    finally:
        conn_demo.close()
        conn_pub.close()
