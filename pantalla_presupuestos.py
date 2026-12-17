"""Pantalla de configuración y ajuste inteligente de presupuestos mensuales."""
import tkinter as tk
from tkinter import messagebox, ttk

import conectar_bd as bd
from diccionarios import ORDEN_MESES
from servicio_gemini import proponer_presupuesto_mensual


def abrir_pantalla_presupuestos(
    ventana_padre,
    categorias: list[str],
    mes_inicial: str | None = None,
    anio_inicial: int | None = None,
):
    ventana = tk.Toplevel(ventana_padre)
    ventana.title("Establecer Presupuestos")
    ventana.geometry("560x640")
    ventana.transient(ventana_padre)

    cats_presupuesto = [c for c in categorias if c not in ("Ingresos", "Inversiones")] or list(categorias)

    frame_top = tk.Frame(ventana, padx=15, pady=12)
    frame_top.pack(fill=tk.X)

    tk.Label(frame_top, text="Año:", font=("Arial", 10, "bold")).grid(row=0, column=0, padx=(0, 4))
    combo_anio = ttk.Combobox(
        frame_top,
        values=[str(a) for a in range(2025, 2036)],
        state="readonly",
        width=8,
        font=("Arial", 10),
    )
    combo_anio.grid(row=0, column=1, padx=(0, 12))
    combo_anio.set(str(anio_inicial or 2026))

    tk.Label(frame_top, text="Mes:", font=("Arial", 10, "bold")).grid(row=0, column=2, padx=(0, 4))
    combo_mes = ttk.Combobox(
        frame_top,
        values=ORDEN_MESES,
        state="readonly",
        width=14,
        font=("Arial", 10),
    )
    combo_mes.grid(row=0, column=3, padx=(0, 12))
    combo_mes.set(mes_inicial if mes_inicial in ORDEN_MESES else "Enero")

    tk.Label(frame_top, text="Ahorro meta (€):", font=("Arial", 10, "bold")).grid(
        row=1, column=0, columnspan=2, sticky="w", pady=(10, 0)
    )
    entry_ahorro = tk.Entry(frame_top, font=("Arial", 10), width=12)
    entry_ahorro.grid(row=1, column=2, sticky="w", pady=(10, 0))

    entries_cat: dict[str, tk.Entry] = {}

    def rellenar_entries(valores: dict[str, float]):
        for cat, entry in entries_cat.items():
            entry.delete(0, tk.END)
            if cat in valores:
                entry.insert(0, f"{valores[cat]:.2f}")

    def cargar_en_pantalla(event=None):
        mes_sel = combo_mes.get()
        anio_sel = combo_anio.get()
        if mes_sel and anio_sel:
            rellenar_entries(bd.obtener_presupuestos_guardados(mes_sel, int(anio_sel)))

    combo_mes.bind("<<ComboboxSelected>>", cargar_en_pantalla)
    combo_anio.bind("<<ComboboxSelected>>", cargar_en_pantalla)

    frame_cats = tk.LabelFrame(ventana, text="Presupuesto por categoría (€)", padx=15, pady=10)
    frame_cats.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)

    for idx, cat in enumerate(cats_presupuesto):
        tk.Label(frame_cats, text=cat, font=("Arial", 10, "bold")).grid(row=idx, column=0, sticky="w", pady=5)
        ent = tk.Entry(frame_cats, font=("Arial", 10), width=16, justify="right")
        ent.grid(row=idx, column=1, padx=15, pady=5)
        entries_cat[cat] = ent

    frame_btns = tk.Frame(ventana, padx=15, pady=12)
    frame_btns.pack(fill=tk.X)

    def copiar():
        mes_sel = combo_mes.get()
        anio_sel = combo_anio.get()
        if not mes_sel or not anio_sel:
            return

        if mes_sel == "Enero":
            anio_ant = int(anio_sel) - 1
            mes_ant = "Diciembre"
        else:
            mes_ant = ORDEN_MESES[ORDEN_MESES.index(mes_sel) - 1]
            anio_ant = int(anio_sel)

        guardados = bd.obtener_presupuestos_guardados(mes_ant, anio_ant)
        if not guardados:
            messagebox.showinfo(
                "Sin datos",
                f"No hay presupuestos guardados para {mes_ant} {anio_ant}.",
                parent=ventana,
            )
            return

        rellenar_entries(guardados)
        messagebox.showinfo(
            "Copiado",
            f"Se han cargado los presupuestos de {mes_ant} {anio_ant}. Revísalos y pulsa 'Guardar presupuestos'.",
            parent=ventana,
        )

    def guardar():
        mes_sel = combo_mes.get()
        anio_sel = combo_anio.get()
        if not mes_sel or not anio_sel:
            return

        valores_a_guardar: dict[str, float] = {}
        for cat, entry in entries_cat.items():
            texto = entry.get().strip().replace(",", ".")
            if not texto:
                continue
            try:
                val = float(texto)
                if val < 0:
                    messagebox.showerror("Valor inválido", f"El importe de '{cat}' no puede ser negativo.", parent=ventana)
                    return
                valores_a_guardar[cat] = val
            except ValueError:
                messagebox.showerror("Formato inválido", f"Importe no válido en '{cat}': '{texto}'.", parent=ventana)
                return

        bd.guardar_presupuestos_db(mes_sel, int(anio_sel), valores_a_guardar)
        messagebox.showinfo("Guardado", f"Presupuestos guardados para {mes_sel} {anio_sel}.", parent=ventana)

    def ajustar_con_gemini():
        mes_sel = combo_mes.get()
        anio_sel = combo_anio.get()
        if not mes_sel or not anio_sel:
            return

        ahorro_str = entry_ahorro.get().strip().replace(",", ".")
        ahorro_val = None
        if ahorro_str:
            try:
                ahorro_val = float(ahorro_str)
            except ValueError:
                messagebox.showerror("Error", "El ahorro meta debe ser un número válido.", parent=ventana)
                return

        ventana.config(cursor="watch")
        ventana.update()
        try:
            propuesta = proponer_presupuesto_mensual(
                mes=mes_sel,
                anio=int(anio_sel),
                categorias=cats_presupuesto,
                ahorro_deseado=ahorro_val,
            )
        except Exception as e:
            messagebox.showerror("Error con Gemini", f"No se pudo generar la propuesta:{e}", parent=ventana)
            return
        finally:
            ventana.config(cursor="")

        mapa_ia = {item.categoria: item.importe for item in propuesta.categorias}
        for cat, entry in entries_cat.items():
            if cat in mapa_ia:
                entry.delete(0, tk.END)
                entry.insert(0, f"{mapa_ia[cat]:.2f}")

        messagebox.showinfo(
            "Propuesta de Gemini",
            f"{propuesta.explicacion}Revisa los importes y pulsa 'Guardar presupuestos' para confirmar.",
            parent=ventana,
        )

    tk.Button(
        frame_btns,
        text="✨ Ajustar con Gemini",
        command=ajustar_con_gemini,
        bg="#d97706",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=6,
        pady=6,
    ).pack(side=tk.LEFT, padx=(0, 6))

    tk.Button(
        frame_btns,
        text="📋 Copiar mes anterior",
        command=copiar,
        bg="#80156c",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=6,
        pady=6,
    ).pack(side=tk.LEFT, padx=(0, 6))

    tk.Button(
        frame_btns,
        text="💾 Guardar presupuestos",
        command=guardar,
        bg="#15803d",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=6,
        pady=6,
    ).pack(side=tk.LEFT)

    cargar_en_pantalla()
