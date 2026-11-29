"""Motor GraphRAG local: 78 controles ISO/IEC 27701:2025, 11 principios ISO 29100 y 588 casos ANPD."""

import json
import os
from typing import Any, Dict, List, Optional

from ...core.paths import KB_DATASETS_DIR

DATASETS_DIR = str(KB_DATASETS_DIR)
ISO27701_FILE = os.path.join(DATASETS_DIR, "iso27701_2025_graph.json")
ISO29100_FILE = os.path.join(DATASETS_DIR, "iso29100_2024_principles.json")
SANCTIONS_FILE = os.path.join(DATASETS_DIR, "anpd_sanciones_dataset.json")

DSPM_RULE_ROUTER: Dict[str, List[str]] = {
    "RULE_SENSITIVE_DATA_MISSING_CONSENT": ["A.1.2.4", "A.1.2.5"],
    "RULE_UNENCRYPTED_SENSITIVE_STORAGE": ["A.3.26"],
    "RULE_UNLIMITED_DATA_RETENTION": ["A.1.4.8", "A.1.4.6"],
    "RULE_CROSS_BORDER_EXPOSURE": ["A.1.5.2"],
    "RULE_MISSING_PRIVACY_NOTICE": ["A.1.2.2"],
    "RULE_MISSING_ARCO_PROCEDURE": ["A.1.3.7", "A.1.3.10"],
    "RULE_WEAK_ACCESS_CONTROL": ["A.3.21", "A.3.23"],
    "RULE_MISSING_ACCESS_AUDIT_TRAIL": ["A.3.25"],
    "RULE_MISSING_BACKUP_POLICY": ["A.3.24"],
    "RULE_REAL_PII_IN_TESTING_ENV": ["A.3.31"],
    "RULE_MISSING_INCIDENT_MANAGEMENT_PLAN": ["A.3.11", "A.3.12"],
    "RULE_PROCESSOR_WITHOUT_DPA_CONTRACT": ["A.2.1.1"],
    "RULE_HIGH_RISK_PROCESSING_WITHOUT_PIA": ["A.1.2.6"],
}

_KEYWORDS_MAP = {
    "A.3.26": (["seguridad", "cifrado", "sensible", "salud", "diagnostico", "medico", "historia clinica"], "Salud / Clínica"),
    "A.3.24": (["backup", "respaldo", "copia", "disponibilidad", "pérdida", "restauración"], None),
    "A.3.23": (["seguridad", "credenciales", "contraseña", "autenticación", "hash", "password"], None),
    "A.3.11": (["incidente", "brecha", "plan", "csirt", "seguridad"], None),
    "A.3.12": (["brecha", "incidente", "notificación", "exfiltración", "seguridad"], None),
    "A.1.4.5": (["tarjeta", "cvv", "pago", "proporcional", "retenci", "desproporcion", "financier"], "Financiero / Banca"),
    "A.1.2.4": (["consentimiento", "autorización", "tácito", "presunto", "speech", "publicidad"], None),
    "A.1.2.5": (["consentimiento", "autorización", "tácito", "presunto", "speech"], None),
    "A.1.4.8": (["conservación", "plazo", "retención", "cancelación", "purga"], None),
    "A.1.5.2": (["transfronterizo", "transferencia", "exterior", "nube", "internacional"], None),
    "A.1.3.7": (["arco", "acceso", "rectificación", "cancelación", "oposición", "traba", "cobro", "tasa"], None),
}


class PIMSGraphEngine:
    """Índice determinista en memoria que vincula controles ISO, principios ISO 29100 y sanciones ANPD."""

    def __init__(
        self,
        iso27701_path: str = ISO27701_FILE,
        iso29100_path: str = ISO29100_FILE,
        sanctions_path: str = SANCTIONS_FILE,
    ):
        self.iso27701_path = iso27701_path
        self.iso29100_path = iso29100_path
        self.sanctions_path = sanctions_path

        self.controls_map: Dict[str, Dict[str, Any]] = {}
        self.principles_map: Dict[str, Dict[str, Any]] = {}
        self.sanctions_dataset: List[Dict[str, Any]] = []
        self.adj: Dict[str, List[str]] = {}

        self._load_datasets()
        self._build_graph()

    def _load_datasets(self) -> None:
        if not os.path.exists(self.iso27701_path):
            raise FileNotFoundError(f"Missing {self.iso27701_path}")
        with open(self.iso27701_path, "r", encoding="utf-8") as fh:
            for ctrl in json.load(fh).get("controls", []):
                self.controls_map[ctrl["id"]] = ctrl

        if os.path.exists(self.iso29100_path):
            with open(self.iso29100_path, "r", encoding="utf-8") as fh:
                for princ in json.load(fh).get("principles", []):
                    self.principles_map[princ["id"]] = princ

        if os.path.exists(self.sanctions_path):
            with open(self.sanctions_path, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
                self.sanctions_dataset = raw if isinstance(raw, list) else raw.get("sanciones", [])

    def _build_graph(self) -> None:
        for cid, ctrl in self.controls_map.items():
            self.adj[cid] = []
            for p_str in ctrl.get("iso29100_principles", []):
                p_key = p_str.split(":")[0].strip()
                if p_key in self.principles_map and p_key not in self.adj[cid]:
                    self.adj[cid].append(p_key)

    def get_control(self, control_id: str) -> Optional[Dict[str, Any]]:
        return self.controls_map.get(control_id)

    def get_principle(self, principle_id: str) -> Optional[Dict[str, Any]]:
        return self.principles_map.get(principle_id)

    def filter_by_role(self, role: str) -> List[Dict[str, Any]]:
        role_lower = role.lower()
        return [
            c for c in self.controls_map.values()
            if "shared" in c.get("role", "").lower() or role_lower in c.get("role", "").lower()
        ]

    def find_sanctions_for_control(self, control_id: str, limit: int = 2) -> List[Dict[str, Any]]:
        if control_id not in self.controls_map:
            return []

        keywords, pref_sector = _KEYWORDS_MAP.get(control_id.strip(), (["seguridad", "protección"], None))
        scored = []
        for s in self.sanctions_dataset:
            score = 0
            sec = str(s.get("sector", ""))
            ent = str(s.get("entidad", ""))
            inf_tokens = []
            for inf in s.get("infracciones", []):
                if isinstance(inf, dict):
                    inf_tokens.append(f"{inf.get('articulo_referencia', '')} {inf.get('texto_infraccion', '')}")
                elif isinstance(inf, str):
                    inf_tokens.append(inf)
            inf_tokens.extend(s.get("medidas_correctivas", []))
            inf_str = " ".join(inf_tokens).lower()

            kw_hits = 0
            for kw in keywords:
                kw_l = kw.lower()
                if kw_l in inf_str:
                    score += 10
                    kw_hits += 1
                if kw_l in ent.lower():
                    score += 3
            if pref_sector and pref_sector.lower() in sec.lower():
                score += 2
            if kw_hits > 0 or (not keywords and score > 0):
                scored.append((score, s))

        scored.sort(key=lambda x: x[0], reverse=True)
        matched = [item[1] for item in scored[:limit]]
        if not matched and self.sanctions_dataset:
            return [self.sanctions_dataset[0]]
        return matched

    def get_subgraph(self, control_ids: List[str]) -> Dict[str, Any]:
        """Extrae el subgrafo exacto para uno o más controles, sus principios y precedentes ANPD."""
        extracted_controls = []
        linked_principles = {}
        relevant_sanctions = []

        for cid in control_ids:
            ctrl = self.controls_map.get(cid)
            if not ctrl:
                continue
            extracted_controls.append({
                "id": cid,
                "title": ctrl["title"],
                "role": ctrl["role"],
                "peru_legal": ctrl.get("peru_legal_bridge", {}),
                "gdpr_mapping": ctrl.get("gdpr_mapping", []),
            })
            for p_key in self.adj.get(cid, []):
                if p_key in self.principles_map:
                    linked_principles[p_key] = self.principles_map[p_key]

            for sc in self.find_sanctions_for_control(cid, limit=1):
                res_list = sc.get("resoluciones", [])
                clean_infr = []
                for inf in sc.get("infracciones", [])[:2]:
                    if isinstance(inf, dict):
                        clean_infr.append(f"{inf.get('articulo_referencia', '')} - {inf.get('texto_infraccion', '')[:90]}")
                    elif isinstance(inf, str):
                        clean_infr.append(inf[:90])

                clean_s = {
                    "id": sc.get("id", 0),
                    "resolucion": res_list[0] if res_list else "",
                    "entidad": sc.get("entidad", ""),
                    "infracciones": clean_infr,
                    "total_uit": sc.get("multa_total_uit", 0.0),
                    "medidas_correctivas": sc.get("medidas_correctivas", [])[:2],
                }
                if clean_s not in relevant_sanctions:
                    relevant_sanctions.append(clean_s)

        return {
            "requested_control_ids": control_ids,
            "controls_count": len(extracted_controls),
            "controls": extracted_controls,
            "iso29100_principles": list(linked_principles.values()),
            "anpd_precedents": relevant_sanctions,
        }

    def resolve_dspm_rule(self, rule_id: str) -> Dict[str, Any]:
        controls = DSPM_RULE_ROUTER.get(rule_id, [])
        if not controls:
            return {"error": f"Unknown rule ID: {rule_id}", "controls": []}
        subgraph = self.get_subgraph(controls)
        subgraph["triggered_rule_id"] = rule_id
        return subgraph

    def search_controls(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        q = query.lower()
        matches = []
        for cid, c in self.controls_map.items():
            if q in cid.lower() or q in c["title"].lower() or q in c.get("category", "").lower():
                matches.append(c)
                if len(matches) >= limit:
                    break
        return matches
