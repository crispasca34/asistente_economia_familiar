"""Configuración centralizada de credenciales y modelo de Gemini."""
import os
import sys
from pathlib import Path


def obtener_carpeta_base() -> Path:
    """Devuelve la carpeta del ejecutable (PyInstaller) o del proyecto."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


CARPETA_BASE = obtener_carpeta_base()
DB_PATH = CARPETA_BASE / "finanzas.db"
EXCEL_PATH = CARPETA_BASE / "Gestion_Financiera_Familiar_Mensual.xlsx"
ENV_PATH = CARPETA_BASE / ".env"

# Token de Gemini (prioriza variable de entorno GEMINI_API_KEY o fichero .env junto al ejecutable)
GEMINI_API_KEY_DEFAULT = "modificar por tu clave"
MODELO_GEMINI = "models/gemini-3.1-flash-lite"


def obtener_api_key_gemini() -> str:
    """Obtiene la API key desde el entorno, un fichero .env local o el valor por defecto."""
    env_key = os.getenv("GEMINI_API_KEY", "").strip()
    if env_key:
        return env_key

    if ENV_PATH.exists():
        for linea in ENV_PATH.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if not linea or linea.startswith("#") or "=" not in linea:
                continue
            clave, valor = linea.split("=", 1)
            if clave.strip() == "GEMINI_API_KEY":
                valor_limpio = valor.strip().strip('"').strip("'")
                if valor_limpio:
                    return valor_limpio

    return GEMINI_API_KEY_DEFAULT
