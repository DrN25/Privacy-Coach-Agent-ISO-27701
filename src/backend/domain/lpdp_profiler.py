"""Perfilador determinista de columnas SQL según sensibilidad LPDP (Candado 1)."""

import re
from pydantic import BaseModel, Field

from .enums import CategoriaDatoLPDP


class PerfiladoColumna(BaseModel):
    nombre_columna: str
    nombre_tabla: str
    tipo_sql: str
    categoria: CategoriaDatoLPDP
    es_sensible: bool
    nivel_confianza: float = Field(ge=0.0, le=1.0)
    candado: str
    recomendacion: str


PATRONES_CANONICOS = {
    CategoriaDatoLPDP.DATOS_SALUD: [
        r"diagnostico", r"cie10", r"cie_10", r"vih", r"enfermedad", r"patolog",
        r"alergia", r"historia_clinica", r"tratamiento", r"serologia", r"grupo_sanguineo",
        r"receta", r"farmaco", r"examen_medico",
    ],
    CategoriaDatoLPDP.DATOS_BIOMETRICOS: [
        r"huella", r"facial", r"iris", r"biometr", r"voz", r"adn",
    ],
    CategoriaDatoLPDP.DATOS_ECONOMICOS: [
        r"tarjeta", r"cvv", r"tarjeta_credito", r"cuenta_bancaria", r"cci",
        r"salario", r"sueldo", r"ingreso", r"monto",
    ],
    CategoriaDatoLPDP.CREDENCIALES_ACCESO: [
        r"password", r"passwd", r"pwd", r"token", r"secret", r"hash", r"clave", r"pin",
    ],
    CategoriaDatoLPDP.DATOS_IDENTIFICACION: [
        r"dni", r"documento", r"numero_documento", r"nombres", r"apellidos",
        r"telefono", r"correo", r"email", r"direccion", r"fecha_nacimiento", r"sexo",
    ],
}

_CATEGORIAS_SENSIBLES = frozenset({
    CategoriaDatoLPDP.DATOS_SALUD,
    CategoriaDatoLPDP.DATOS_BIOMETRICOS,
    CategoriaDatoLPDP.DATOS_IDEOLOGIA_RELIGION,
    CategoriaDatoLPDP.DATOS_VIDA_SEXUAL,
    CategoriaDatoLPDP.DATOS_ORIGEN_RACIAL,
    CategoriaDatoLPDP.CREDENCIALES_ACCESO,
    CategoriaDatoLPDP.DATOS_ECONOMICOS,
    CategoriaDatoLPDP.DATOS_FINANCIEROS,
})

_RECOMENDACIONES_POR_CATEGORIA = {
    CategoriaDatoLPDP.DATOS_SALUD: "Exige cifrado en reposo obligatorio (Directiva de Seguridad Nivel Complejo) y control B.2.2.1 ISO 27701.",
    CategoriaDatoLPDP.CREDENCIALES_ACCESO: "Requiere función hash robusta con sal única (Argon2id o bcrypt); prohibido MD5/SHA1.",
    CategoriaDatoLPDP.DATOS_ECONOMICOS: "Prohibido almacenar CVV de tarjeta tras procesar autorización (PCI-DSS y LPDP).",
}


def perfilar_columna(columna: str, tabla: str, tipo_sql: str) -> PerfiladoColumna:
    """Clasifica una columna SQL usando la taxonomía cerrada LPDP (Candado 1)."""
    col_lower = columna.lower()

    for categoria, regex_list in PATRONES_CANONICOS.items():
        if any(re.search(pattern, col_lower) for pattern in regex_list):
            es_sensible = categoria in _CATEGORIAS_SENSIBLES
            recomendacion = _RECOMENDACIONES_POR_CATEGORIA.get(categoria, "Dato conforme.")
            return PerfiladoColumna(
                nombre_columna=columna,
                nombre_tabla=tabla,
                tipo_sql=tipo_sql,
                categoria=categoria,
                es_sensible=es_sensible,
                nivel_confianza=0.98,
                candado="Candado 1: Taxonomía Canónica + Regex Cerrada",
                recomendacion=recomendacion,
            )

    return PerfiladoColumna(
        nombre_columna=columna,
        nombre_tabla=tabla,
        tipo_sql=tipo_sql,
        categoria=CategoriaDatoLPDP.DATOS_COMUNES,
        es_sensible=False,
        nivel_confianza=0.85,
        candado="Candado 1: Regla General",
        recomendacion="Tratamiento estándar conforme a finalidad informada.",
    )
