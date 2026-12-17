"""Cliente unificado para todas las llamadas a la API de Google Gemini."""
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Type, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

import conectar_bd as bd
from config_gemini import MODELO_GEMINI, obtener_api_key_gemini

T = TypeVar("T", bound=BaseModel)

_CLIENTE_CACHE: genai.Client | None = None
_API_KEY_CACHE: str | None = None


def _obtener_cliente() -> genai.Client:
    """Reutiliza el cliente de Gemini mientras la API key no cambie."""
    global _CLIENTE_CACHE, _API_KEY_CACHE
    api_key = obtener_api_key_gemini()
    if not api_key:
        raise RuntimeError(
            "No se encontró la API key de Gemini. Configúrala en config_gemini.py o en el fichero .env."
        )
    if _CLIENTE_CACHE is None or _API_KEY_CACHE != api_key:
        _CLIENTE_CACHE = genai.Client(api_key=api_key)
        _API_KEY_CACHE = api_key
    return _CLIENTE_CACHE


def _ejecutar_con_reintentos(
    contents,
    config: types.GenerateContentConfig,
    reintentos: int = 3,
):
    """Ejecuta generate_content con reintentos exponenciales ante errores transitorios (503/429)."""
    client = _obtener_cliente()
    ultimo_error = None
    for intento in range(reintentos):
        try:
            return client.models.generate_content(
                model=MODELO_GEMINI,
                contents=contents,
                config=config,
            )
        except Exception as e:
            ultimo_error = e
            msg = str(e)
            if any(cod in msg for cod in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED")) and intento < reintentos - 1:
                time.sleep(2 ** intento)
                continue
            raise
    raise ultimo_error  # pragma: no cover


def generar_texto(
    prompt: str,
    *,
    temperatura: float = 0.4,
    max_tokens: int = 2048,
) -> str:
    """Realiza una llamada de generación de texto libre a Gemini."""
    config = types.GenerateContentConfig(
        temperature=temperatura,
        max_output_tokens=max_tokens,
    )
    response = _ejecutar_con_reintentos(prompt, config=config)
    return (response.text or "").strip() or "No se recibió respuesta del asistente."


def generar_estructurado(
    contents,
    schema: Type[T],
    *,
    temperatura: float = 0.2,
    max_tokens: int | None = None,
    thinking_minimo: bool = False,
) -> T:
    """Realiza una llamada estructurada (JSON Schema / Pydantic) a Gemini."""
    cfg_kwargs: dict = {
        "response_mime_type": "application/json",
        "response_schema": schema,
        "temperature": temperatura,
    }
    if max_tokens is not None:
        cfg_kwargs["max_output_tokens"] = max_tokens
    if thinking_minimo:
        cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_level="MINIMAL")

    response = _ejecutar_con_reintentos(
        contents,
        config=types.GenerateContentConfig(**cfg_kwargs),
    )
    if response.parsed is not None:
        return response.parsed
    return schema.model_validate_json(response.text)


# ==============================================================================
# ESQUEMAS PYDANTIC DE CASOS DE USO IA
# ==============================================================================

class GastoFijoDetectado(BaseModel):
    categoria: str
    subcategoria: str
    descripcion: str
    importe_aprox: float
    dia_aproximado: int


class ResultadoGastosFijos(BaseModel):
    explicacion: str
    gastos_fijos: list[GastoFijoDetectado]


class PresupuestoCategoria(BaseModel):
    categoria: str
    importe: float


class PropuestaPresupuesto(BaseModel):
    explicacion: str
    categorias: list[PresupuestoCategoria]


class MovimientoExtraido(BaseModel):
    fecha: str
    categoria: str
    subcategoria: str
    descripcion: str
    importe: float


class ResultadoExtracto(BaseModel):
    movimientos: list[MovimientoExtraido]


# ==============================================================================
# FUNCIONES DE NEGOCIO CON GEMINI
# ==============================================================================

def detectar_gastos_fijos_desde_historial(historial: list[dict]) -> ResultadoGastosFijos:
    """Analiza el historial de gastos y devuelve los gastos fijos recurrentes."""
    prompt = (
        "Eres un asistente financiero. Analiza este historial de gastos mensuales y detecta "
        "los GASTOS FIJOS recurrentes (aquellos que se repiten mensualmente o de forma periódica "
        "estable, como hipoteca/alquiler, luz, agua, comunidad, telefonía/fibra, seguros, gimnasio, etc.)."
        "- Devuelve UNA SOLA entrada por cada gasto fijo recurrente (sin duplicar conceptos)."
        "- NO incluyas ingresos, gastos variables ocasionales (restaurantes, compras puntuales) "
        "ni movimientos de la categoría 'Inversiones'."
        "- Campos por elemento:"
        "  * categoria: categoría exacta del historial"
        "  * subcategoria: subcategoría exacta del historial o '' si no tiene"
        "  * descripcion: concepto claro representativo"
        "  * importe_aprox: importe habitual más reciente (float)"
        "  * dia_aproximado: día del mes habitual (1 a 28)"
        f"Historial:{json.dumps(historial, ensure_ascii=False)}"
    )
    return generar_estructurado(prompt, ResultadoGastosFijos, temperatura=0.2)


def proponer_presupuesto_mensual(
    mes: str,
    anio: int,
    categorias: list[str],
    ahorro_deseado: float | None,
) -> PropuestaPresupuesto:
    """Genera una propuesta de presupuesto mensual basada en el historial de SQLite."""
    historial = bd.obtener_historial_para_ia(mes, anio)
    objetivo_txt = (
        f"{ahorro_deseado:.2f} €"
        if ahorro_deseado is not None
        else "No especificado (optimiza de forma realista)"
    )
    prompt = (
        f"Eres un asesor financiero personal. Calcula una propuesta de presupuesto mensual "        
        f"para {mes} de {anio} en las categorías indicadas."
        f"Ten en cuenta la estacionalidad del mes (agosto, septiembre, diciembre, etc.) y compara "
        f"tanto los meses recientes como el mismo mes de otros años si existen datos."
        f"Ahorro objetivo para el mes: {objetivo_txt}."
        f"Categorías a presupuestar (devuelve exactamente estas): {categorias}"
        f"Historial desde SQLite:{json.dumps(historial, ensure_ascii=False)}"
    )
    return generar_estructurado(
        prompt,
        PropuestaPresupuesto,
        temperatura=0.3,
        max_tokens=1024,
        thinking_minimo=True,
    )


def extraer_movimientos_desde_imagen(
    ruta_imagen: str,
    estructura_categorias: dict,
    anio_defecto: int | None = None,
) -> list[dict]:
    """Extrae movimientos bancarios desde una captura de pantalla."""
    ruta = Path(ruta_imagen)
    mime_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    mime_type = mime_map.get(ruta.suffix.lower(), "image/jpeg")
    anio_ref = anio_defecto or datetime.today().year

    prompt = (
        "Eres un asistente que lee capturas de pantalla de extractos bancarios en español."
        "Extrae ÚNICAMENTE los movimientos reales (cargos o abonos), ignorando cabeceras, "
        "saldos de cuenta, botones como 'Fraccionar pago', buscadores o días vacíos."
        "Reglas de formato:"
        f"- 'fecha': formato 'YYYY-MM-DD'. Si aparece mes y día sin año, usa el año {anio_ref}."
        f"- 'categoria': elige una de esta lista exacta: {list(estructura_categorias.keys())}."
        f"- 'subcategoria': elige una subcategoría válida de {json.dumps(estructura_categorias, ensure_ascii=False)}; "        "si la categoría tiene lista vacía [], devuelve ''."
        "- 'descripcion': concepto claro y limpio del movimiento."
        "- 'importe': número positivo (float) con punto decimal, sin '-' ni '€'."
    )

    resultado = generar_estructurado(
        [types.Part.from_bytes(data=ruta.read_bytes(), mime_type=mime_type), prompt],
        ResultadoExtracto,
        temperatura=0.1,
    )
    return [m.model_dump() for m in resultado.movimientos]


def generar_valoracion_global_familiar(datos: dict) -> str:
    """Elabora el diagnóstico financiero global y plan de ahorro de la familia."""
    prompt = (
        "Eres un especialista en economía y ahorro familiar, cercano, práctico y directo."
        "Analiza el histórico completo de esta familia y elabora una valoración global clara y accionable."
        "Contexto importante:"
        "- La categoría 'Inversiones' NO es un gasto: es dinero apartado cada mes hacia otra cuenta de inversión "
        "(principalmente fondos indexados tipo MSCI World y productos conservadores a largo plazo), "
        "por lo que cuenta como ahorro/inversión patrimonial."
        "- Los gastos fijos mensuales están identificados en el resumen."
        "Estructura tu análisis en 4 bloques claros usando viñetas y negritas (sin tablas complejas):"
        "1. **Diagnóstico general y tasa de ahorro/inversión**: salud financiera global y equilibrio entre ingresos, gastos corrientes e inversiones."
        "2. **Dónde se va realmente el dinero**: categorías, subcategorías o hábitos que más pesan."
        "3. **Dónde se puede recortar sin perder calidad de vida**: mejoras concretas y realistas."
        "4. **Plan práctico para ahorrar más**: 4 o 5 consejos específicos adaptados a sus números y perfil inversor a largo plazo."
        f"Datos completos de la base de datos:{json.dumps(datos, ensure_ascii=False)}"
    )
    return generar_texto(prompt, temperatura=0.4, max_tokens=2048)


def generar_informe_cierre_mes(mes: str, anio: int, datos_mes: dict) -> str:
    """Genera la revisión de cierre de un mes y consejos prácticos para el siguiente."""
    prompt = (
        f"Eres un asesor de economía familiar. El usuario da por cerrado el mes de {mes} de {anio} "
        f"y quiere tu revisión de cierre y recomendaciones para el mes siguiente."
        "Contexto:"
        "- La categoría 'Inversiones' es ahorro apartado a largo plazo (MSCI World e inversiones conservadoras), NO un gasto corriente."
        "- Compara el mes con sus presupuestos (si existen) y con el historial reciente."
        "Redacta un informe breve, claro y motivador con estas 3 secciones:"
        f"1. **Balance de cierre de {mes} {anio}**: valoración de ingresos, gastos corrientes, inversiones y ahorro neto."
        "2. **Lo mejor del mes y desviaciones**: categorías controladas y partidas donde se fue más dinero."
        "3. **3 consejos concretos para el mes siguiente**: ajustes prácticos teniendo en cuenta la época del año."
        f"Datos del mes a cerrar:{json.dumps(datos_mes, ensure_ascii=False)}"
    )
    return generar_texto(prompt, temperatura=0.4, max_tokens=1600)