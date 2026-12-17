"""Interfaz de informes financieros generados con Gemini (valoración global y cierre de mes)."""
import tkinter as tk
from tkinter import messagebox, scrolledtext

import conectar_bd as bd
from servicio_gemini import generar_informe_cierre_mes, generar_valoracion_global_familiar


def _mostrar_informe_ventana(ventana_padre, titulo: str, contenido: str):
    """Muestra la valoración de Gemini en una ventana legible con scroll."""
    ventana = tk.Toplevel(ventana_padre)
    ventana.title(titulo)
    ventana.geometry("680x520")
    ventana.transient(ventana_padre)

    tk.Label(
        ventana,
        text=titulo,
        font=("Segoe UI", 13, "bold"),
        fg="#1e293b",
        pady=10,
    ).pack(fill=tk.X, padx=16)

    caja_texto = scrolledtext.ScrolledText(
        ventana,
        wrap=tk.WORD,
        font=("Segoe UI", 10),
        padx=14,
        pady=12,
        bg="#f8fafc",
        fg="#0f172a",
        relief=tk.FLAT,
    )
    caja_texto.pack(fill=tk.BOTH, expand=True, padx=16, pady=(0, 10))
    caja_texto.insert(tk.END, contenido.strip())
    caja_texto.config(state=tk.DISABLED)

    frame_btns = tk.Frame(ventana, pady=8, padx=16)
    frame_btns.pack(fill=tk.X)

    def copiar_texto():
        ventana.clipboard_clear()
        ventana.clipboard_append(contenido.strip())
        messagebox.showinfo("Copiado", "Informe copiado al portapapeles.", parent=ventana)

    tk.Button(
        frame_btns,
        text="📋 Copiar informe",
        command=copiar_texto,
        font=("Segoe UI", 9, "bold"),
        padx=10,
        pady=4,
    ).pack(side=tk.LEFT)

    tk.Button(
        frame_btns,
        text="Cerrar",
        command=ventana.destroy,
        bg="#334155",
        fg="white",
        font=("Segoe UI", 9, "bold"),
        padx=14,
        pady=4,
    ).pack(side=tk.RIGHT)


def ejecutar_valoracion_global_ia(ventana_padre):
    """Analiza toda la economía familiar registrada y ofrece diagnóstico y consejos de ahorro."""
    datos = bd.obtener_resumen_global_para_ia()
    if not datos["evolucion_mensual"]:
        messagebox.showinfo(
            "Sin datos",
            "Todavía no hay movimientos registrados para hacer una valoración.",
            parent=ventana_padre,
        )
        return

    ventana_padre.config(cursor="watch")
    ventana_padre.update()
    try:
        informe = generar_valoracion_global_familiar(datos)
    except Exception as e:
        messagebox.showerror(
            "Error con Gemini",
            f"No se pudo generar la valoración global:{e}",
            parent=ventana_padre,
        )
        return
    finally:
        ventana_padre.config(cursor="")

    _mostrar_informe_ventana(
        ventana_padre,
        "🧠 Valoración Global de Economía Familiar",
        informe,
    )


def ejecutar_cierre_mes_ia(ventana_padre, mes: str, anio: str):
    """Genera una revisión de cierre del mes seleccionado con consejos para el mes siguiente."""
    if not mes or not anio:
        messagebox.showwarning(
            "Aviso",
            "Selecciona primero un mes y un año para revisar su cierre.",
            parent=ventana_padre,
        )
        return

    datos_mes = bd.obtener_datos_cierre_mes(mes, int(anio))
    if not datos_mes["movimientos_del_mes"]:
        messagebox.showinfo(
            "Mes sin movimientos",
            f"No hay movimientos registrados en {mes} {anio} para hacer el cierre.",
            parent=ventana_padre,
        )
        return

    ventana_padre.config(cursor="watch")
    ventana_padre.update()
    try:
        informe = generar_informe_cierre_mes(mes, int(anio), datos_mes)
    except Exception as e:
        messagebox.showerror(
            "Error con Gemini",
            f"No se pudo generar el cierre del mes:{e}",
            parent=ventana_padre,
        )
        return
    finally:
        ventana_padre.config(cursor="")

    _mostrar_informe_ventana(
        ventana_padre,
        f"🔒 Cierre de {mes} {anio} — Análisis y Consejos",
        informe,
    )
