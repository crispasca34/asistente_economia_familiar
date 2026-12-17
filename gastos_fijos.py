"""Lógica y UI auxiliar para la detección, apertura y gestión de gastos fijos."""
import calendar
import tkinter as tk
from tkinter import messagebox, ttk

import conectar_bd as bd
from diccionarios import ORDEN_MESES
from servicio_gemini import detectar_gastos_fijos_desde_historial


def _mes_a_numero(mes_texto: str) -> int:
    try:
        return ORDEN_MESES.index(mes_texto) + 1
    except ValueError:
        return 1


def _construir_fecha_aproximada(anio: int, mes_texto: str, dia_aprox: int) -> str:
    mes_num = _mes_a_numero(mes_texto)
    ultimo_dia = calendar.monthrange(int(anio), mes_num)[1]
    dia_seguro = max(1, min(int(dia_aprox or 1), ultimo_dia))
    return f"{int(anio):04d}-{mes_num:02d}-{dia_seguro:02d}"


def detectar_y_marcar_gastos_fijos_ia(ventana_padre=None) -> dict:
    """Analiza el historial con Gemini y guarda cada gasto fijo como plantilla única."""
    filas = bd.obtener_historial_gastos_fijos()
    if not filas:
        return {
            "marcados": 0,
            "gastos_fijos": [],
            "explicacion": "No hay movimientos históricos para analizar.",
        }

    historial = [
        {
            "id": f[0],
            "mes": f[1],
            "anio": f[2],
            "fecha": f[3],
            "categoria": f[4],
            "subcategoria": f[5] or "",
            "descripcion": f[6] or "",
            "importe": float(f[7] or 0.0),
        }
        for f in filas
    ]

    if ventana_padre is not None:
        ventana_padre.config(cursor="watch")
        ventana_padre.update()

    try:
        resultado = detectar_gastos_fijos_desde_historial(historial)
    finally:
        if ventana_padre is not None:
            ventana_padre.config(cursor="")

    guardados = 0
    for gf in resultado.gastos_fijos:
        guardados += bd.guardar_plantilla_gasto_fijo(
            categoria=gf.categoria,
            subcategoria=gf.subcategoria,
            descripcion=gf.descripcion,
            importe=gf.importe_aprox,
            dia_aproximado=gf.dia_aproximado,
            activo=1,
        )

    return {
        "marcados": guardados,
        "gastos_fijos": [g.model_dump() for g in resultado.gastos_fijos],
        "explicacion": resultado.explicacion,
    }


def abrir_mes_con_gastos_fijos(
    mes_objetivo: str,
    anio_objetivo: int,
    ventana_padre=None,
) -> dict:
    """Inserta en el mes objetivo los gastos fijos activos que aún no existan."""
    anio_int = int(anio_objetivo)
    plantillas = bd.obtener_gastos_fijos_activos()

    if not plantillas:
        info_ia = detectar_y_marcar_gastos_fijos_ia(ventana_padre=ventana_padre)
        plantillas = [
            {
                "categoria": (gf.get("categoria") or "").strip(),
                "subcategoria": (gf.get("subcategoria") or "").strip(),
                "descripcion": (gf.get("descripcion") or "").strip(),
                "importe": float(gf.get("importe_aprox") or 0.0),
                "dia_aproximado": int(gf.get("dia_aproximado") or 1),
            }
            for gf in info_ia["gastos_fijos"]
        ]

    if not plantillas:
        return {"insertados": 0, "omitidos": 0}

    items = [
        {
            "fecha_aprox": _construir_fecha_aproximada(anio_int, mes_objetivo, p["dia_aproximado"]),
            "categoria": p["categoria"],
            "subcategoria": p["subcategoria"],
            "descripcion": p["descripcion"],
            "importe": p["importe"],
        }
        for p in plantillas
    ]

    insertados, omitidos = bd.aplicar_gastos_fijos_a_mes(mes_objetivo, anio_int, items)
    return {"insertados": insertados, "omitidos": omitidos}


def ejecutar_abrir_mes(ventana_padre, mes_seleccionado: str, anio_seleccionado: str, on_completado=None):
    if not mes_seleccionado or not anio_seleccionado:
        messagebox.showwarning("Aviso", "Selecciona primero un mes y un año.", parent=ventana_padre)
        return

    try:
        res = abrir_mes_con_gastos_fijos(
            mes_objetivo=mes_seleccionado,
            anio_objetivo=int(anio_seleccionado),
            ventana_padre=ventana_padre,
        )
    except Exception as e:
        messagebox.showerror("Error al abrir mes", f"No se pudieron cargar los gastos fijos:{e}", parent=ventana_padre)
        return

    if on_completado:
        on_completado()

    sufijo = f" ({res['omitidos']} ya existían)." if res["omitidos"] else "."
    messagebox.showinfo(
        "Mes abierto",
        f"Se han añadido {res['insertados']} gasto(s) fijo(s) con fecha aproximada para "
        f"{mes_seleccionado} {anio_seleccionado}{sufijo}",
        parent=ventana_padre,
    )


def abrir_gestor_gastos_fijos(ventana_padre):
    """Ventana emergente para activar/pausar o eliminar gastos fijos guardados."""
    ventana = tk.Toplevel(ventana_padre)
    ventana.title("Gastos fijos guardados")
    ventana.geometry("680x340")
    ventana.transient(ventana_padre)
    ventana.grab_set()

    columnas = ("Estado", "Día", "Categoría", "Subcategoría", "Descripción", "Importe (€)")
    tabla = ttk.Treeview(ventana, columns=columnas, show="headings", height=10)

    anchos = {
        "Estado": 85,
        "Día": 50,
        "Categoría": 115,
        "Subcategoría": 120,
        "Descripción": 185,
        "Importe (€)": 95,
    }
    for col in columnas:
        tabla.heading(col, text=col)
        tabla.column(col, width=anchos[col], anchor=tk.W if col == "Descripción" else tk.CENTER)

    tabla.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 8))

    def cargar_lista():
        tabla.delete(*tabla.get_children())
        for gf in bd.obtener_todos_gastos_fijos():
            estado = "Activo" if gf["activo"] else "Pausado"
            tabla.insert(
                "",
                tk.END,
                iid=str(gf["id"]),
                values=(
                    estado,
                    gf["dia_aproximado"],
                    gf["categoria"],
                    gf["subcategoria"],
                    gf["descripcion"],
                    f"{gf['importe']:.2f}",
                ),
            )

    def alternar_activo():
        sel = tabla.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un gasto fijo de la lista.", parent=ventana)
            return
        gf_id = int(sel[0])
        estado_actual = tabla.item(sel[0], "values")[0]
        bd.cambiar_estado_gasto_fijo(gf_id, 0 if estado_actual == "Activo" else 1)
        cargar_lista()

    def quitar_fijo():
        sel = tabla.selection()
        if not sel:
            messagebox.showwarning("Aviso", "Selecciona un gasto fijo para quitarlo.", parent=ventana)
            return
        gf_id = int(sel[0])
        vals = tabla.item(sel[0], "values")
        if messagebox.askyesno(
            "Quitar de gastos fijos",
            f"¿Quitar '{vals[4] or vals[2]}' ({vals[5]} €) de la lista de gastos fijos?"
            "(No borra movimientos ya registrados en meses anteriores.)",
            parent=ventana,
        ):
            bd.eliminar_gasto_fijo(gf_id)
            cargar_lista()

    frame_btns = tk.Frame(ventana, padx=12, pady=8)
    frame_btns.pack(fill=tk.X)

    tk.Button(
        frame_btns,
        text="⏸️ Activar / Pausar",
        command=alternar_activo,
        font=("Arial", 10, "bold"),
        padx=10,
        pady=4,
    ).pack(side=tk.LEFT, padx=(0, 8))

    tk.Button(
        frame_btns,
        text="🗑️ Quitar de fijos",
        command=quitar_fijo,
        bg="#c0392b",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=10,
        pady=4,
    ).pack(side=tk.LEFT)

    tk.Button(
        frame_btns,
        text="Cerrar",
        command=ventana.destroy,
        font=("Arial", 10),
        padx=10,
        pady=4,
    ).pack(side=tk.RIGHT)

    cargar_lista()
