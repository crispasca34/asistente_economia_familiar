"""Sincronización optimizada desde Excel hacia SQLite."""
import tkinter as tk
from tkinter import messagebox

import pandas as pd

import conectar_bd as bd
from config_gemini import EXCEL_PATH
from diccionarios import ORDEN_MESES


def importar_excel_a_db():
    """Lee el Excel con validación inteligente y vuelca los datos a SQLite."""
    if not EXCEL_PATH.exists():
        messagebox.showerror("Error", f"No se encuentra el archivo '{EXCEL_PATH.name}'.")
        return

    try:
        excel_file = pd.ExcelFile(EXCEL_PATH)
        hojas_disponibles = set(excel_file.sheet_names)
        meses_procesados = 0

        for mes in ORDEN_MESES:
            if mes not in hojas_disponibles:
                continue

            df_raw = pd.read_excel(excel_file, sheet_name=mes, header=None)
            fila_cabecera = next(
                (idx for idx, row in df_raw.iterrows() if "Fecha" in row.values),
                None,
            )
            if fila_cabecera is None:
                continue

            df = pd.read_excel(excel_file, sheet_name=mes, skiprows=fila_cabecera)
            columnas_deseadas = ["Fecha", "Categoría", "Subcategoría", "Descripción", "Importe (€)"]
            cols_presentes = [c for c in columnas_deseadas if c in df.columns]
            if "Fecha" not in cols_presentes or "Importe (€)" not in cols_presentes:
                continue

            df = df[cols_presentes].dropna(subset=["Fecha"]).copy()
            if df.empty:
                continue

            fechas_dt = pd.to_datetime(df["Fecha"], errors="coerce", dayfirst=True)
            fechas_validas = fechas_dt.dropna()
            if fechas_validas.empty:
                continue

            anio = int(fechas_validas.dt.year.mode()[0])
            df["Fecha_str"] = fechas_dt.dt.strftime("%Y-%m-%d")
            df = df.dropna(subset=["Fecha_str"]).copy()
            df["Importe (€)"] = pd.to_numeric(df["Importe (€)"], errors="coerce").fillna(0.0)

            for col in ("Categoría", "Subcategoría", "Descripción"):
                if col not in df.columns:
                    df[col] = ""
                else:
                    df[col] = df[col].fillna("").astype(str).str.strip()

            filas_db = [
                (
                    mes,
                    str(anio),
                    row["Fecha_str"],
                    row["Categoría"],
                    row["Subcategoría"],
                    row["Descripción"],
                    float(row["Importe (€)"]),
                )
                for _, row in df.iterrows()
            ]
            if not filas_db:
                continue

            if bd.existe_mes_en_db(mes, anio):
                decision = preguntar_conflicto_mes(mes, anio)
                if decision == "reescribir":
                    bd.reemplazar_o_anadir_mes_importado(mes, anio, filas_db, reescribir=True)
                    meses_procesados += 1
                elif decision == "añadir":
                    bd.reemplazar_o_anadir_mes_importado(mes, anio, filas_db, reescribir=False)
                    meses_procesados += 1
            else:
                bd.reemplazar_o_anadir_mes_importado(mes, anio, filas_db, reescribir=False)
                meses_procesados += 1

        messagebox.showinfo(
            "Proceso completado",
            f"¡Sincronización con SQLite finalizada! Se han procesado {meses_procesados} meses.",
        )

    except Exception as e:
        messagebox.showerror("Error crítico", f"Ocurrió un error con la base de datos: {e}")


def preguntar_conflicto_mes(mes: str, anio: int) -> str:
    """Ventana emergente para resolver conflictos cuando el mes ya existe en SQLite."""
    ventana_pop = tk.Toplevel()
    ventana_pop.title(f"Conflicto de datos: {mes} / {anio}")
    ventana_pop.geometry("400x180")
    ventana_pop.grab_set()

    resultado = {"accion": "nada"}

    tk.Label(
        ventana_pop,
        text=f"⚠️ El mes de '{mes}' del '{anio}' ya contiene información cargada.",
        font=("Arial", 11, "bold"),
        wraplength=340,
        justify="center",
    ).pack(pady=15, padx=15)
    tk.Label(ventana_pop, text="¿Qué deseas hacer con los nuevos datos leídos?", font=("Arial", 10)).pack(pady=5)

    frame_botones = tk.Frame(ventana_pop)
    frame_botones.pack(pady=15)

    def elegir(accion: str):
        resultado["accion"] = accion
        ventana_pop.destroy()

    tk.Button(frame_botones, text="Reescribir", command=lambda: elegir("reescribir"), bg="#e74c3c", fg="white", width=11).pack(side=tk.LEFT, padx=5)
    tk.Button(frame_botones, text="Añadir líneas", command=lambda: elegir("añadir"), bg="#f39c12", fg="white", width=11).pack(side=tk.LEFT, padx=5)
    tk.Button(frame_botones, text="No hacer nada", command=lambda: elegir("nada"), bg="#95a5a6", fg="white", width=11).pack(side=tk.LEFT, padx=5)

    ventana_pop.wait_window()
    return resultado["accion"]
