"""Capa única de acceso a datos SQLite (finanzas.db)."""
from contextlib import contextmanager
import sqlite3

from config_gemini import DB_PATH
from diccionarios import ORDEN_MESES

UMBRAL_AVISO = 0.80  # 80% del presupuesto asignado
_DB_INICIALIZADA = False


def conectar_db() -> sqlite3.Connection:
    """Abre una conexión SQLite con timeout y PRAGMAs optimizados."""
    conexion = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conexion.execute("PRAGMA journal_mode = WAL")
    conexion.execute("PRAGMA synchronous = NORMAL")
    return conexion


@contextmanager
def _sesion_db(commit: bool = False):
    """Context manager que garantiza el cierre de la conexión y commit opcional."""
    inicializar_base_datos()
    conexion = conectar_db()
    try:
        yield conexion
        if commit:
            conexion.commit()
    finally:
        conexion.close()


def inicializar_base_datos():
    """Crea las tablas e índices si todavía no existen (se ejecuta una vez por sesión)."""
    global _DB_INICIALIZADA
    if _DB_INICIALIZADA:
        return

    conexion = conectar_db()
    try:
        cursor = conexion.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mes TEXT NOT NULL,
                anio TEXT NOT NULL,
                fecha TEXT NOT NULL,
                categoria TEXT,
                subcategoria TEXT,
                descripcion TEXT,
                importe REAL NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS presupuestos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                mes TEXT NOT NULL,
                anio INTEGER NOT NULL,
                categoria TEXT NOT NULL,
                importe REAL NOT NULL DEFAULT 0.0,
                UNIQUE(mes, anio, categoria)
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS gastos_fijos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                categoria TEXT NOT NULL DEFAULT '',
                subcategoria TEXT NOT NULL DEFAULT '',
                descripcion TEXT NOT NULL DEFAULT '',
                importe REAL NOT NULL DEFAULT 0.0,
                dia_aproximado INTEGER NOT NULL DEFAULT 1,
                activo INTEGER NOT NULL DEFAULT 1,
                UNIQUE(categoria, subcategoria, descripcion)
            )
        """)
        # Índices para acelerar consultas por mes/año y categoría
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_movimientos_anio_mes ON movimientos (anio, mes)"
        )
        cursor.execute(
            "CREATE INDEX IF NOT EXISTS idx_movimientos_categoria ON movimientos (categoria)"
        )
        conexion.commit()
        _DB_INICIALIZADA = True
    finally:
        conexion.close()


# ==============================================================================
# MOVIMIENTOS MENSUALES
# ==============================================================================

def gastos_mes(mes_seleccionado: str, anio_seleccionado) -> list[tuple]:
    """Devuelve los movimientos del mes y año indicados."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, fecha, categoria, subcategoria, descripcion, importe
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS TEXT) = ?
            ORDER BY fecha ASC, id ASC
            """,
            (mes_seleccionado, str(anio_seleccionado)),
        )
        return cursor.fetchall()


def obtener_meses_por_anio(anio_seleccionado) -> list[str]:
    """Devuelve los meses distintos registrados para un año."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT DISTINCT mes FROM movimientos WHERE CAST(anio AS TEXT) = ? AND mes IS NOT NULL",
            (str(anio_seleccionado),),
        )
        return [fila[0] for fila in cursor.fetchall() if fila[0]]


def obtener_anios_disponibles() -> list[str]:
    """Devuelve los años distintos registrados ordenados de mayor a menor."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT DISTINCT CAST(anio AS TEXT) FROM movimientos WHERE anio IS NOT NULL ORDER BY CAST(anio AS INTEGER) DESC"
        )
        return [fila[0] for fila in cursor.fetchall() if fila[0]]


def insertar_movimientos_cargo(
    meses_lista: list[str],
    mes_texto: str,
    anio_texto: int,
    numero_cargos: int,
    fecha: str,
    categoria: str,
    subcategoria: str,
    descripcion: str,
    importe: float,
):
    """Inserta uno o varios cargos (si está aplazado/dividido) en 'movimientos'."""
    try:
        indice_mes_inicial = meses_lista.index(mes_texto)
    except ValueError:
        indice_mes_inicial = 0

    anio_inicial = int(anio_texto)
    importe_por_mes = importe / numero_cargos
    registros = []

    for i in range(numero_cargos):
        total_meses = indice_mes_inicial + i
        mes_a_guardar = meses_lista[total_meses % 12]
        anio_a_guardar = str(anio_inicial + (total_meses // 12))
        desc_final = f"{descripcion} (Parte {i + 1}/{numero_cargos})" if numero_cargos > 1 else descripcion
        registros.append(
            (mes_a_guardar, anio_a_guardar, fecha, categoria, subcategoria, desc_final, importe_por_mes)
        )

    with _sesion_db(commit=True) as conn:
        conn.executemany(
            """
            INSERT INTO movimientos (mes, anio, fecha, categoria, subcategoria, descripcion, importe)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            registros,
        )


def guardar_cambio(nueva_fecha: str, nueva_cat: str, nueva_subcat: str, nueva_desc: str, nuevo_imp: float, mov_id):
    with _sesion_db(commit=True) as conn:
        conn.execute(
            """
            UPDATE movimientos
            SET fecha = ?, categoria = ?, subcategoria = ?, descripcion = ?, importe = ?
            WHERE id = ?
            """,
            (nueva_fecha, nueva_cat, nueva_subcat, nueva_desc, float(nuevo_imp), int(mov_id)),
        )


def eliminar_gasto(idMov):
    with _sesion_db(commit=True) as conn:
        conn.execute("DELETE FROM movimientos WHERE id = ?", (int(idMov),))


def reemplazar_o_anadir_mes_importado(mes: str, anio: int, filas: list[tuple], reescribir: bool = False):
    """Inserta filas importadas de Excel en una única transacción (opcionalmente borrando antes el mes)."""
    with _sesion_db(commit=True) as conn:
        cursor = conn.cursor()
        if reescribir:
            cursor.execute(
                "DELETE FROM movimientos WHERE mes = ? AND CAST(anio AS TEXT) = ?",
                (mes, str(anio)),
            )
        cursor.executemany(
            """
            INSERT INTO movimientos (mes, anio, fecha, categoria, subcategoria, descripcion, importe)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            filas,
        )


def existe_mes_en_db(mes: str, anio: int) -> bool:
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM movimientos WHERE mes = ? AND CAST(anio AS TEXT) = ? LIMIT 1",
            (mes, str(anio)),
        )
        return cursor.fetchone() is not None


# ==============================================================================
# CÁLCULOS Y RESÚMENES FINANCIEROS (UNIFICADOS EN UNA SOLA CONSULTA)
# ==============================================================================

def obtener_resumen_financiero_mes(mes_seleccionado: str, anio_seleccionado) -> dict[str, float]:
    """Calcula ingresos, gastos corrientes, inversiones y ahorro neto del mes en una sola query."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN categoria = 'Ingresos' THEN importe ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN categoria NOT IN ('Ingresos', 'Inversiones') THEN importe ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN categoria = 'Inversiones' THEN importe ELSE 0 END), 0)
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS TEXT) = ?
            """,
            (mes_seleccionado, str(anio_seleccionado)),
        )
        ingresos, gastos, inversiones = cursor.fetchone()
        ingresos_f = float(ingresos or 0.0)
        gastos_f = float(gastos or 0.0)
        inversiones_f = float(inversiones or 0.0)
        return {
            "ingresos": ingresos_f,
            "gastos": gastos_f,
            "inversiones": inversiones_f,
            "ahorro": ingresos_f - gastos_f,
        }


def sumar_ingresos(mes_seleccionado, anio_seleccionado) -> float:
    return obtener_resumen_financiero_mes(mes_seleccionado, anio_seleccionado)["ingresos"]


def restar_gastos(mes_seleccionado, anio_seleccionado) -> float:
    return obtener_resumen_financiero_mes(mes_seleccionado, anio_seleccionado)["gastos"]


def sumar_inversiones(mes_seleccionado, anio_seleccionado) -> float:
    return obtener_resumen_financiero_mes(mes_seleccionado, anio_seleccionado)["inversiones"]


def total_gastos(mes_seleccionado, anio_seleccionado) -> float:
    return obtener_resumen_financiero_mes(mes_seleccionado, anio_seleccionado)["ahorro"]


def gastos_principales(mes_seleccionado, anio_seleccionado) -> list[tuple[str, float]]:
    """Top 3 categorías de gasto corriente del mes (excluye Ingresos e Inversiones)."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT categoria, SUM(importe) AS total
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS TEXT) = ?
              AND categoria NOT IN ('Ingresos', 'Inversiones')
            GROUP BY categoria
            ORDER BY total DESC
            LIMIT 3
            """,
            (mes_seleccionado, str(anio_seleccionado)),
        )
        return cursor.fetchall()


# ==============================================================================
# PRESUPUESTOS
# ==============================================================================

def obtener_presupuestos_guardados(mes: str, anio: int) -> dict[str, float]:
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT categoria, importe FROM presupuestos WHERE mes = ? AND anio = ?",
            (mes, int(anio)),
        )
        return {fila[0]: float(fila[1]) for fila in cursor.fetchall() if fila[1] is not None}


def guardar_presupuestos_db(mes: str, anio: int, valores: dict[str, float]):
    filas = [(mes, int(anio), cat, float(imp)) for cat, imp in valores.items()]
    with _sesion_db(commit=True) as conn:
        conn.executemany(
            """
            INSERT INTO presupuestos (mes, anio, categoria, importe)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(mes, anio, categoria)
            DO UPDATE SET importe = excluded.importe
            """,
            filas,
        )


def obtener_alertas_presupuesto(
    mes: str,
    anio: int,
    umbral: float = UMBRAL_AVISO,
) -> dict:
    """Detecta categorías cerca o por encima del presupuesto en el mes y año indicados."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT categoria, importe FROM presupuestos WHERE mes = ? AND anio = ?",
            (mes, int(anio)),
        )
        presupuestos = {cat: float(imp) for cat, imp in cursor.fetchall() if float(imp or 0) > 0}
        if not presupuestos:
            return {"tiene_presupuesto": False, "alertas": []}

        cursor.execute(
            """
            SELECT categoria, SUM(importe)
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS TEXT) = ?
              AND categoria NOT IN ('Ingresos', 'Inversiones')
            GROUP BY categoria
            """,
            (mes, str(anio)),
        )
        gastos_por_cat = {cat: float(total or 0) for cat, total in cursor.fetchall()}

    alertas = []
    for categoria, tope in presupuestos.items():
        gastado = gastos_por_cat.get(categoria, 0.0)
        ratio = gastado / tope
        if ratio >= umbral:
            alertas.append(
                {
                    "categoria": categoria,
                    "gastado": gastado,
                    "presupuesto": tope,
                    "porcentaje": ratio * 100,
                    "estado": "SUPERADO" if ratio >= 1.0 else "CERCA",
                }
            )

    alertas.sort(key=lambda x: x["porcentaje"], reverse=True)
    return {"tiene_presupuesto": True, "alertas": alertas}


# ==============================================================================
# PLANTILLAS DE GASTOS FIJOS
# ==============================================================================

def obtener_historial_gastos_fijos(limite: int = 250) -> list[tuple]:
    """Obtiene movimientos de gasto recientes (sin Ingresos ni Inversiones) para detectar fijos."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, mes, anio, fecha, categoria, subcategoria, descripcion, importe
            FROM movimientos
            WHERE categoria NOT IN ('Ingresos', 'Inversiones')
            ORDER BY fecha DESC
            LIMIT ?
            """,
            (int(limite),),
        )
        return cursor.fetchall()


def guardar_plantilla_gasto_fijo(
    categoria: str,
    subcategoria: str,
    descripcion: str,
    importe: float,
    dia_aproximado: int = 1,
    activo: int = 1,
) -> int:
    """Inserta o actualiza una plantilla en la tabla 'gastos_fijos'."""
    cat_limpia = (categoria or "").strip()
    subcat_limpia = (subcategoria or "").strip()
    desc_limpia = (descripcion or "").strip()
    dia_seguro = max(1, min(int(dia_aproximado or 1), 28))

    with _sesion_db(commit=True) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO gastos_fijos
                (categoria, subcategoria, descripcion, importe, dia_aproximado, activo)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(categoria, subcategoria, descripcion)
            DO UPDATE SET
                importe = excluded.importe,
                dia_aproximado = excluded.dia_aproximado,
                activo = excluded.activo
            """,
            (cat_limpia, subcat_limpia, desc_limpia, float(importe), dia_seguro, int(activo)),
        )
        return cursor.rowcount


def obtener_gastos_fijos_activos() -> list[dict]:
    """Devuelve las plantillas activas de 'gastos_fijos'."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, categoria, subcategoria, descripcion, importe, dia_aproximado
            FROM gastos_fijos
            WHERE activo = 1
            ORDER BY dia_aproximado ASC, id ASC
            """
        )
        return [
            {
                "id": r[0],
                "categoria": r[1] or "",
                "subcategoria": r[2] or "",
                "descripcion": r[3] or "",
                "importe": float(r[4] or 0.0),
                "dia_aproximado": int(r[5] or 1),
            }
            for r in cursor.fetchall()
        ]


def obtener_todos_gastos_fijos() -> list[dict]:
    """Devuelve todas las plantillas de 'gastos_fijos' (activas e inactivas)."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT id, categoria, subcategoria, descripcion, importe, dia_aproximado, activo
            FROM gastos_fijos
            ORDER BY activo DESC, dia_aproximado ASC, id ASC
            """
        )
        return [
            {
                "id": r[0],
                "categoria": r[1] or "",
                "subcategoria": r[2] or "",
                "descripcion": r[3] or "",
                "importe": float(r[4] or 0.0),
                "dia_aproximado": int(r[5] or 1),
                "activo": int(r[6] if r[6] is not None else 1),
            }
            for r in cursor.fetchall()
        ]


def cambiar_estado_gasto_fijo(gasto_fijo_id: int, activo: int):
    with _sesion_db(commit=True) as conn:
        conn.execute(
            "UPDATE gastos_fijos SET activo = ? WHERE id = ?",
            (1 if activo else 0, int(gasto_fijo_id)),
        )


def eliminar_gasto_fijo(gasto_fijo_id: int):
    with _sesion_db(commit=True) as conn:
        conn.execute("DELETE FROM gastos_fijos WHERE id = ?", (int(gasto_fijo_id),))


def aplicar_gastos_fijos_a_mes(mes: str, anio: int, items: list[dict]) -> tuple[int, int]:
    """Inserta en bloque los gastos fijos que aún no existan en el mes destino. Devuelve (insertados, omitidos)."""
    anio_str = str(int(anio))
    with _sesion_db(commit=True) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT COALESCE(categoria, ''), COALESCE(subcategoria, ''), LOWER(TRIM(COALESCE(descripcion, '')))
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS TEXT) = ?
            """,
            (mes, anio_str),
        )
        existentes = set(cursor.fetchall())

        a_insertar = []
        omitidos = 0
        for item in items:
            clave = (
                item["categoria"],
                item["subcategoria"],
                item["descripcion"].strip().lower(),
            )
            if clave in existentes:
                omitidos += 1
                continue
            existentes.add(clave)
            a_insertar.append(
                (
                    mes,
                    anio_str,
                    item["fecha_aprox"],
                    item["categoria"],
                    item["subcategoria"],
                    item["descripcion"],
                    float(item["importe"]),
                )
            )

        if a_insertar:
            cursor.executemany(
                """
                INSERT INTO movimientos (mes, anio, fecha, categoria, subcategoria, descripcion, importe)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                a_insertar,
            )
        return len(a_insertar), omitidos


# ==============================================================================
# CONSULTAS DE CONTEXTO PARA GEMINI
# ==============================================================================

def obtener_historial_para_ia(mes_objetivo: str, anio_objetivo: int) -> dict:
    """Resume gastos/ingresos de meses anteriores y del mismo mes en otros años."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT anio, categoria, SUM(importe)
            FROM movimientos
            WHERE mes = ? AND CAST(anio AS INTEGER) != ?
            GROUP BY anio, categoria
            ORDER BY CAST(anio AS INTEGER) DESC
            """,
            (mes_objetivo, int(anio_objetivo)),
        )
        mismo_mes_otros_anios = [
            {"anio": r[0], "categoria": r[1], "total": round(float(r[2] or 0), 2)}
            for r in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT anio, mes, categoria, SUM(importe)
            FROM movimientos
            GROUP BY anio, mes, categoria
            """
        )
        resumen_periodos: dict[str, dict[str, float]] = {}
        for anio_f, mes_f, cat_f, imp_f in cursor.fetchall():
            clave = f"{anio_f}-{mes_f}"
            resumen_periodos.setdefault(clave, {})[cat_f] = round(float(imp_f or 0), 2)

    claves_ordenadas = sorted(
        resumen_periodos.keys(),
        key=lambda c: (
            int(c.split("-")[0]),
            ORDEN_MESES.index(c.split("-")[1]) if c.split("-")[1] in ORDEN_MESES else 99,
        ),
    )[-12:]

    return {
        "mes_objetivo": mes_objetivo,
        "anio_objetivo": int(anio_objetivo),
        "mismo_mes_otros_anios": mismo_mes_otros_anios,
        "ultimos_meses": {k: resumen_periodos[k] for k in claves_ordenadas},
    }


def obtener_resumen_global_para_ia() -> dict:
    """Extrae el resumen completo por año, mes, categoría, subcategoría y gastos fijos."""
    with _sesion_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT anio, mes, categoria, SUM(importe)
            FROM movimientos
            GROUP BY anio, mes, categoria
            ORDER BY CAST(anio AS INTEGER) ASC
            """
        )
        por_mes_cat = [
            {
                "anio": r[0],
                "mes": r[1],
                "categoria": r[2] or "Sin categoría",
                "total": round(float(r[3] or 0.0), 2),
            }
            for r in cursor.fetchall()
        ]

        cursor.execute(
            """
            SELECT categoria, COALESCE(subcategoria, ''), COALESCE(descripcion, ''),
                   COUNT(*) AS veces, SUM(importe) AS total
            FROM movimientos
            WHERE categoria NOT IN ('Ingresos', 'Inversiones')
            GROUP BY categoria, COALESCE(subcategoria, ''), LOWER(TRIM(COALESCE(descripcion, '')))
            ORDER BY total DESC
            LIMIT 40
            """
        )
        top_gastos = [
            {
                "categoria": r[0],
                "subcategoria": r[1],
                "descripcion": r[2],
                "veces": r[3],
                "total": round(float(r[4] or 0.0), 2),
            }
            for r in cursor.fetchall()
        ]

    return {
        "evolucion_mensual": por_mes_cat,
        "top_gastos_recurrentes_y_mayores": top_gastos,
        "gastos_fijos_configurados": obtener_gastos_fijos_activos(),
    }


def obtener_datos_cierre_mes(mes: str, anio: int) -> dict:
    """Recopila todos los datos del mes seleccionado, su presupuesto y contexto histórico."""
    anio_int = int(anio)
    movimientos = [
        {
            "fecha": f[1],
            "categoria": f[2] or "",
            "subcategoria": f[3] or "",
            "descripcion": f[4] or "",
            "importe": round(float(f[5] or 0.0), 2),
        }
        for f in gastos_mes(mes, anio_int)
    ]
    resumen = obtener_resumen_financiero_mes(mes, anio_int)

    return {
        "mes": mes,
        "anio": anio_int,
        "resumen": {
            "ingresos": round(resumen["ingresos"], 2),
            "gastos_corrientes": round(resumen["gastos"], 2),
            "inversiones_apartadas": round(resumen["inversiones"], 2),
            "ahorro_total_incluyendo_inversiones": round(resumen["ahorro"], 2),
        },
        "presupuestos_mes": obtener_presupuestos_guardados(mes, anio_int),
        "alertas_presupuesto": obtener_alertas_presupuesto(mes, anio_int).get("alertas", []),
        "movimientos_del_mes": movimientos,
        "contexto_otros_meses": obtener_historial_para_ia(mes, anio_int),
    }
