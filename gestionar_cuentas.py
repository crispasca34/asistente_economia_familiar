"""Pantalla de consulta, edición, presupuestos, apertura y cierre de meses."""
from datetime import date
import tkinter as tk
from tkinter import messagebox, ttk

import conectar_bd as bd
from asesor_gemini import ejecutar_cierre_mes_ia
from diccionarios import ESTRUCTURA_CATEGORIAS, ORDEN_MESES
from gastos_fijos import (
    abrir_gestor_gastos_fijos,
    detectar_y_marcar_gastos_fijos_ia,
    ejecutar_abrir_mes,
)
from pantalla_presupuestos import abrir_pantalla_presupuestos


def pantalla_cuentas(ventana_secundaria):
    def abrir_ventana_editar(event=None):
        seleccion = tabla.selection()
        if not seleccion:
            messagebox.showwarning("Aviso", "Selecciona primero un cargo para editar.", parent=ventana_secundaria)
            return

        mov_id = seleccion[0]
        fecha_act, cat_act, subcat_act, desc_act, imp_act = tabla.item(mov_id, "values")

        ventana_edit = tk.Toplevel(ventana_secundaria)
        ventana_edit.title("Editar movimiento")
        ventana_edit.geometry("360x280")
        ventana_edit.transient(ventana_secundaria)
        ventana_edit.grab_set()

        tk.Label(ventana_edit, text="Fecha (AAAA-MM-DD):", font=("Segoe UI", 10)).grid(row=0, column=0, padx=10, pady=8, sticky="e")
        entry_fecha = tk.Entry(ventana_edit, font=("Segoe UI", 10), width=22)
        entry_fecha.insert(0, fecha_act)
        entry_fecha.grid(row=0, column=1, padx=10, pady=8)

        tk.Label(ventana_edit, text="Categoría:", font=("Segoe UI", 10)).grid(row=1, column=0, padx=10, pady=8, sticky="e")
        combo_categoria = ttk.Combobox(
            ventana_edit,
            values=list(ESTRUCTURA_CATEGORIAS.keys()),
            state="readonly",
            font=("Arial", 11),
            width=18,
        )
        combo_categoria.grid(row=1, column=1, pady=5, padx=5)
        combo_categoria.set(cat_act)

        tk.Label(ventana_edit, text="Subcategoría:", font=("Segoe UI", 10)).grid(row=2, column=0, padx=10, pady=8, sticky="e")
        combo_subcategoria = ttk.Combobox(ventana_edit, state="readonly", font=("Arial", 11), width=18)
        combo_subcategoria.grid(row=2, column=1, pady=5, padx=5)

        def actualizar_subcategoria(event=None, valor_inicial: str | None = None):
            subcats = ESTRUCTURA_CATEGORIAS.get(combo_categoria.get(), [])
            combo_subcategoria["values"] = subcats
            if subcats:
                combo_subcategoria.config(state="readonly")
                if valor_inicial and valor_inicial in subcats:
                    combo_subcategoria.set(valor_inicial)
                else:
                    combo_subcategoria.set(subcats[0])
            else:
                combo_subcategoria.set("N/A (Sin subcategoría)")
                combo_subcategoria.config(state="disabled")

        actualizar_subcategoria(valor_inicial=subcat_act)
        combo_categoria.bind("<<ComboboxSelected>>", actualizar_subcategoria)

        tk.Label(ventana_edit, text="Descripción:", font=("Segoe UI", 10)).grid(row=3, column=0, padx=10, pady=8, sticky="e")
        entry_desc = tk.Entry(ventana_edit, font=("Segoe UI", 10), width=22)
        entry_desc.insert(0, desc_act)
        entry_desc.grid(row=3, column=1, padx=10, pady=8)

        tk.Label(ventana_edit, text="Importe (€):", font=("Segoe UI", 10)).grid(row=4, column=0, padx=10, pady=8, sticky="e")
        entry_imp = tk.Entry(ventana_edit, font=("Segoe UI", 10), width=22)
        entry_imp.insert(0, imp_act)
        entry_imp.grid(row=4, column=1, padx=10, pady=8)

        def guardar_cambios():
            try:
                nueva_fecha = entry_fecha.get().strip()
                nueva_cat = combo_categoria.get().strip()
                sub_val = combo_subcategoria.get().strip()
                nueva_subcat = "" if "N/A" in sub_val else sub_val
                nueva_desc = entry_desc.get().strip()
                nuevo_imp = float(entry_imp.get().replace(",", ".").strip())
            except ValueError:
                messagebox.showerror("Error", "El importe debe ser un número válido.", parent=ventana_edit)
                return

            bd.guardar_cambio(nueva_fecha, nueva_cat, nueva_subcat, nueva_desc, nuevo_imp, mov_id)
            ventana_edit.destroy()
            al_seleccionar_mes(None)

        def eliminar_gasto():
            bd.eliminar_gasto(mov_id)
            ventana_edit.destroy()
            al_seleccionar_mes(None)

        frame_acciones_edit = tk.Frame(ventana_edit, bg=ventana_edit["bg"])
        frame_acciones_edit.grid(row=5, column=0, columnspan=2, pady=15)

        tk.Button(
            frame_acciones_edit,
            text="💾 Guardar cambios",
            command=guardar_cambios,
            bg="#27ae60",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
        ).pack(side=tk.LEFT, padx=8)

        tk.Button(
            frame_acciones_edit,
            text="🗑️ Eliminar Gasto",
            command=eliminar_gasto,
            bg="#c0392b",
            fg="white",
            font=("Segoe UI", 10, "bold"),
            padx=12,
            pady=6,
        ).pack(side=tk.LEFT, padx=8)

    def actualizar_apartado_presupuesto(mes_seleccionado: str, anio_seleccionado: str):
        resultado = bd.obtener_alertas_presupuesto(mes_seleccionado, int(anio_seleccionado))
        if not resultado["tiene_presupuesto"] or not resultado["alertas"]:
            frame_alertas.pack_forget()
            return

        lineas = [
            f"{'🔴' if item['estado'] == 'SUPERADO' else '🟡'} {item['categoria']}: "
            f"{item['gastado']:,.2f} € / {item['presupuesto']:,.2f} € "
            f"({item['porcentaje']:.0f}% — {'presupuesto superado' if item['estado'] == 'SUPERADO' else 'cerca del límite'})"
            for item in resultado["alertas"]
        ]
        lbl_alertas.config(text="".join(lineas))
        if not frame_alertas.winfo_manager():
            frame_alertas.pack(fill=tk.X, padx=20, pady=(0, 8), before=frame_down)

    def al_seleccionar_mes(event):
        mes_seleccionado = combo_meses.get()
        anio_seleccionado = combo_anios.get()
        if not mes_seleccionado or not anio_seleccionado:
            return

        tabla.delete(*tabla.get_children())
        for mov_id, fecha, cat, subcat, desc, imp in bd.gastos_mes(mes_seleccionado, anio_seleccionado):
            desc_limpia = str(desc).strip() if desc else ""
            tabla.insert("", tk.END, iid=str(mov_id), values=[fecha, cat, subcat, desc_limpia, imp])

        resumen = bd.obtener_resumen_financiero_mes(mes_seleccionado, anio_seleccionado)
        lbl_ingresos.config(text=f"📥 Ingresos: {resumen['ingresos']:,.2f} €")
        lbl_gastos.config(text=f"📤 Gastos: {resumen['gastos']:,.2f} €")
        lbl_ahorro.config(text=f"💰 Ahorrado: {resumen['ahorro']:,.2f} €")

        labels = [lbl_categoria_1, lbl_categoria_2, lbl_categoria_3]
        for lbl in labels:
            lbl.config(text="")

        for i, (categoria, importe) in enumerate(bd.gastos_principales(mes_seleccionado, anio_seleccionado)):
            if i < len(labels) and importe > 0:
                labels[i].config(text=f"{categoria}: {importe:,.2f} €")

        actualizar_apartado_presupuesto(mes_seleccionado, anio_seleccionado)

    def actualizar_desplegable_meses(event=None):
        anio_sel = combo_anios.get()
        if not anio_sel:
            combo_meses["values"] = []
            combo_meses.set("")
            return

        hoy = date.today()
        mes_actual = ORDEN_MESES[hoy.month - 1]
        meses_set = set(bd.obtener_meses_por_anio(anio_sel))
        meses_ordenados = [m for m in ORDEN_MESES if m in meses_set]

        if meses_ordenados:
            combo_meses["values"] = meses_ordenados
            if str(hoy.year) == str(anio_sel) and mes_actual in meses_ordenados:
                combo_meses.set(mes_actual)
            else:
                combo_meses.current(0)
            al_seleccionar_mes(None)
        else:
            combo_meses["values"] = []
            combo_meses.set("")

    def actualizar_desplegable_anios():
        hoy = date.today()
        anio_actual_str = str(hoy.year)
        anios = bd.obtener_anios_disponibles()

        if anios:
            combo_anios["values"] = anios
            if anio_actual_str in anios:
                combo_anios.set(anio_actual_str)
            else:
                combo_anios.current(0)
            actualizar_desplegable_meses()
        else:
            combo_anios["values"] = []
            combo_anios.set("")
            combo_meses["values"] = []
            combo_meses.set("")

    def ordenar_columna(tv, col, reverse):
        filas = [(tv.set(k, col), k) for k in tv.get_children("")]
        try:
            filas.sort(key=lambda t: float(t[0].replace("€", "").strip()), reverse=reverse)
        except ValueError:
            filas.sort(reverse=reverse)

        for idx, (_, k) in enumerate(filas):
            tv.move(k, "", idx)
        tv.heading(col, command=lambda: ordenar_columna(tv, col, not reverse))

    # --- 1. MARCO SUPERIOR ---
    frame_top = tk.Frame(ventana_secundaria)
    combo_meses = ttk.Combobox(frame_top, state="readonly", font=("Arial", 11), width=16)
    combo_anios = ttk.Combobox(frame_top, state="readonly", font=("Arial", 11), width=10)

    categorias_lista = list(ESTRUCTURA_CATEGORIAS.keys())

    tk.Button(
        frame_top,
        text="🎯 Presupuestos",
        command=lambda: abrir_pantalla_presupuestos(
            ventana_secundaria,
            categorias=categorias_lista,
            mes_inicial=combo_meses.get() or None,
            anio_inicial=int(combo_anios.get()) if combo_anios.get().isdigit() else None,
        ),
        font=("Arial", 10, "bold"),
    ).pack(side=tk.LEFT, padx=6)

    def marcar_fijos_ia():
        try:
            res = detectar_y_marcar_gastos_fijos_ia(ventana_padre=ventana_secundaria)
            al_seleccionar_mes(None)
            messagebox.showinfo(
                "Gastos fijos detectados",
                f"{res['explicacion']}Plantillas de gastos fijos guardadas: {res['marcados']}.",
                parent=ventana_secundaria,
            )
        except Exception as e:
            messagebox.showerror("Error con IA", f"No se pudieron detectar los gastos fijos:{e}", parent=ventana_secundaria)

    tk.Button(
        frame_top,
        text="📌 Detectar fijos (IA)",
        command=marcar_fijos_ia,
        font=("Arial", 10, "bold"),
    ).pack(side=tk.LEFT, padx=4)

    def abrir_selector_mes_a_abrir():
        hoy = date.today()
        anios_base = bd.obtener_anios_disponibles()
        anios_candidatos = sorted(
            {str(a) for a in anios_base} | {str(hoy.year), str(hoy.year + 1)},
            reverse=True,
        )

        dialogo = tk.Toplevel(ventana_secundaria)
        dialogo.title("Abrir mes")
        dialogo.resizable(False, False)
        dialogo.transient(ventana_secundaria)
        dialogo.grab_set()

        frame = tk.Frame(dialogo, padx=16, pady=14)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text="Mes:", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 8))
        combo_mes_abrir = ttk.Combobox(frame, values=ORDEN_MESES, state="readonly", width=16, font=("Arial", 10))
        combo_mes_abrir.set(ORDEN_MESES[hoy.month - 1])
        combo_mes_abrir.grid(row=0, column=1, padx=(8, 0), pady=(0, 8))

        tk.Label(frame, text="Año:", font=("Arial", 10, "bold")).grid(row=1, column=0, sticky="w", pady=(0, 12))
        combo_anio_abrir = ttk.Combobox(frame, values=anios_candidatos, state="readonly", width=16, font=("Arial", 10))
        combo_anio_abrir.set(str(hoy.year))
        combo_anio_abrir.grid(row=1, column=1, padx=(8, 0), pady=(0, 12))

        def confirmar():
            mes_elegido = combo_mes_abrir.get()
            anio_elegido = combo_anio_abrir.get()
            if not mes_elegido or not anio_elegido:
                messagebox.showwarning("Aviso", "Selecciona un mes y un año.", parent=dialogo)
                return

            dialogo.destroy()
            ejecutar_abrir_mes(
                ventana_padre=ventana_secundaria,
                mes_seleccionado=mes_elegido,
                anio_seleccionado=anio_elegido,
                on_completado=lambda: al_seleccionar_mes(None),
            )

            actualizar_desplegable_anios()
            if anio_elegido in combo_anios["values"]:
                combo_anios.set(anio_elegido)
                actualizar_desplegable_meses()
            if mes_elegido in combo_meses["values"]:
                combo_meses.set(mes_elegido)
                al_seleccionar_mes(None)

        btn_frame = tk.Frame(frame)
        btn_frame.grid(row=2, column=0, columnspan=2, sticky="ew")
        tk.Button(
            btn_frame,
            text="⚙️ Fijos...",
            command=lambda: abrir_gestor_gastos_fijos(dialogo),
        ).pack(side=tk.LEFT)
        tk.Button(btn_frame, text="Abrir", command=confirmar).pack(side=tk.RIGHT)
        tk.Button(btn_frame, text="Cancelar", command=dialogo.destroy).pack(side=tk.RIGHT, padx=(0, 8))

    tk.Button(
        frame_top,
        text="🔓 Abrir mes",
        command=abrir_selector_mes_a_abrir,
        bg="#15803d",
        fg="white",
        font=("Arial", 10, "bold"),
    ).pack(side=tk.LEFT, padx=4)

    tk.Button(
        frame_top,
        text="🔒 Cerrar mes",
        command=lambda: ejecutar_cierre_mes_ia(ventana_secundaria, combo_meses.get(), combo_anios.get()),
        bg="#b45309",
        fg="white",
        font=("Arial", 10, "bold"),
    ).pack(side=tk.LEFT, padx=4)

    combo_meses.bind("<<ComboboxSelected>>", al_seleccionar_mes)
    combo_anios.bind("<<ComboboxSelected>>", actualizar_desplegable_meses)
    combo_meses.pack(side=tk.LEFT, padx=4)
    combo_anios.pack(side=tk.LEFT, padx=4)

    # --- TABLA DE MOVIMIENTOS ---
    frame_tabla = tk.Frame(ventana_secundaria)
    lista_columnas = ["Fecha", "Categoria", "Subcategoria", "Descripcion", "Importe"]
    tabla = ttk.Treeview(frame_tabla, columns=lista_columnas, show="headings")

    for col in lista_columnas:
        tabla.heading(col, text=col, command=lambda c=col: ordenar_columna(tabla, c, False))
        tabla.column(col, width=120, anchor=tk.CENTER)

    tabla.bind("<Double-1>", abrir_ventana_editar)

    scrollbar = ttk.Scrollbar(frame_tabla, orient=tk.VERTICAL, command=tabla.yview)
    tabla.configure(yscroll=scrollbar.set)

    # --- RESUMEN ---
    frame_resumen = tk.Frame(ventana_secundaria, bg="#ecf0f1", bd=2, relief=tk.GROOVE)
    lbl_ingresos = tk.Label(frame_resumen, text="📥 Ingresos: 0.00 €", font=("Arial", 11, "bold"), fg="#27ae60", bg="#ecf0f1")
    lbl_ingresos.pack(side=tk.LEFT, expand=True)

    lbl_gastos = tk.Label(frame_resumen, text="📤 Gastos: 0.00 €", font=("Arial", 11, "bold"), fg="#c0392b", bg="#ecf0f1")
    lbl_gastos.pack(side=tk.LEFT, expand=True)

    lbl_ahorro = tk.Label(frame_resumen, text="💰 Ahorrado: 0.00 €", font=("Arial", 11, "bold"), fg="#2980b9", bg="#ecf0f1")
    lbl_ahorro.pack(side=tk.LEFT, expand=True)

    # --- TOP CATEGORÍAS ---
    frame_down = tk.Frame(ventana_secundaria, bg="#ecf0f1", bd=2, relief=tk.GROOVE)
    lbl_categoria_1 = tk.Label(frame_down, text="", font=("Arial", 11, "bold"), fg="#b92929", bg="#ecf0f1")
    lbl_categoria_1.pack(side=tk.LEFT, expand=True)

    lbl_categoria_2 = tk.Label(frame_down, text="", font=("Arial", 11, "bold"), fg="#b92973", bg="#ecf0f1")
    lbl_categoria_2.pack(side=tk.LEFT, expand=True)

    lbl_categoria_3 = tk.Label(frame_down, text="", font=("Arial", 11, "bold"), fg="#a829b9", bg="#ecf0f1")
    lbl_categoria_3.pack(side=tk.LEFT, expand=True)

    # --- EMPAQUETADO ---
    frame_top.pack(pady=10)
    frame_resumen.pack(fill=tk.X, padx=20, pady=10, ipady=10)
    frame_tabla.pack(expand=True, fill=tk.BOTH, padx=20, pady=10)
    tabla.pack(side=tk.LEFT, expand=True, fill=tk.BOTH)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    frame_down.pack(fill=tk.X, padx=20, pady=10, ipady=10)

    # --- ALERTAS DE PRESUPUESTO ---
    frame_alertas = tk.LabelFrame(
        ventana_secundaria,
        text="⚠️ Avisos de presupuesto",
        font=("Arial", 10, "bold"),
        bg="#fff8e7",
        fg="#92400e",
        bd=2,
        relief=tk.GROOVE,
        padx=12,
        pady=8,
    )
    lbl_alertas = tk.Label(
        frame_alertas,
        text="",
        justify=tk.LEFT,
        anchor="w",
        font=("Arial", 10),
        bg="#fff8e7",
        fg="#78350f",
    )
    lbl_alertas.pack(fill=tk.X)

    actualizar_desplegable_anios()
