"""Formulario para registrar nuevos movimientos (manuales, aplazados o desde foto)."""
from datetime import datetime
import tkinter as tk
from tkinter import messagebox, ttk

import conectar_bd as bd
from diccionarios import ESTRUCTURA_CATEGORIAS, ORDEN_MESES, anios_lista
from importar_extracto_foto import iniciar_carga_desde_foto


def abrir_pantalla_nuevo_cargo(ventana_cargo, cola_movimientos: list[dict] | None = None):
    for widget in ventana_cargo.winfo_children():
        widget.destroy()

    canvas = tk.Canvas(ventana_cargo, highlightthickness=0)
    scrollbar = ttk.Scrollbar(ventana_cargo, orient="vertical", command=canvas.yview)
    contenedor_scroll = tk.Frame(canvas)

    contenedor_scroll.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all")),
    )
    ventana_canvas_id = canvas.create_window((0, 0), window=contenedor_scroll, anchor="nw")

    canvas.bind("<Configure>", lambda e: canvas.itemconfig(ventana_canvas_id, width=e.width))
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    def _on_mousewheel(event):
        if canvas.winfo_exists():
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    canvas.bind_all("<MouseWheel>", _on_mousewheel)
    ventana_cargo.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"), add="+")

    tk.Label(
        contenedor_scroll,
        text="Registrar Nuevo Gasto / Ingreso",
        font=("Arial", 14, "bold"),
        fg="#2c3e50",
    ).pack(pady=(15, 5))

    lbl_cola = tk.Label(contenedor_scroll, text="", font=("Arial", 10, "bold"), fg="#2980b9")
    lbl_cola.pack(pady=(0, 8))

    frame_form = tk.Frame(contenedor_scroll, padx=20, pady=10)
    frame_form.pack(fill=tk.BOTH, expand=True)

    tk.Label(frame_form, text="Fecha (YYYY-MM-DD):", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", pady=8)
    entry_fecha = tk.Entry(frame_form, font=("Arial", 11), width=25)
    entry_fecha.grid(row=0, column=1, pady=8, padx=10)
    entry_fecha.insert(0, datetime.today().strftime("%Y-%m-%d"))

    tk.Label(frame_form, text="Categoría:", font=("Arial", 10, "bold")).grid(row=1, column=0, sticky="w", pady=8)
    combo_categoria = ttk.Combobox(
        frame_form,
        values=list(ESTRUCTURA_CATEGORIAS.keys()),
        state="readonly",
        font=("Arial", 11),
        width=23,
    )
    combo_categoria.grid(row=1, column=1, pady=8, padx=10)

    tk.Label(frame_form, text="Subcategoría:", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky="w", pady=8)
    combo_subcategoria = ttk.Combobox(frame_form, state="readonly", font=("Arial", 11), width=23)
    combo_subcategoria.grid(row=2, column=1, pady=8, padx=10)

    tk.Label(frame_form, text="Descripción (opcional):", font=("Arial", 10, "bold")).grid(row=3, column=0, sticky="w", pady=8)
    entry_descripcion = tk.Entry(frame_form, font=("Arial", 11), width=25)
    entry_descripcion.grid(row=3, column=1, pady=8, padx=10)

    tk.Label(frame_form, text="Importe (€):", font=("Arial", 10, "bold")).grid(row=4, column=0, sticky="w", pady=8)
    entry_importe = tk.Entry(frame_form, font=("Arial", 11), width=25)
    entry_importe.grid(row=4, column=1, pady=8, padx=10)

    var_es_fijo = tk.BooleanVar(value=False)
    chk_es_fijo = tk.Checkbutton(
        frame_form,
        text="Gasto fijo mensual",
        variable=var_es_fijo,
        font=("Arial", 10, "bold"),
        state=tk.DISABLED,
    )
    chk_es_fijo.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 8))

    frame_botones = tk.Frame(contenedor_scroll, pady=15)
    frame_botones.pack()

    def validar_campos(event=None):
        campos_ok = bool(
            entry_fecha.get().strip()
            and combo_categoria.get().strip()
            and entry_importe.get().strip()
        )
        btn_aplazar_cargo.config(state=tk.NORMAL if campos_ok else tk.DISABLED)
        if campos_ok:
            chk_es_fijo.config(state=tk.NORMAL)
        else:
            var_es_fijo.set(False)
            chk_es_fijo.config(state=tk.DISABLED)

    def actualizar_subcategorias(event=None):
        subcats = ESTRUCTURA_CATEGORIAS.get(combo_categoria.get(), [])
        combo_subcategoria["values"] = subcats
        if subcats:
            combo_subcategoria.set(subcats[0])
            combo_subcategoria.config(state="readonly")
        else:
            combo_subcategoria.set("N/A (Sin subcategoría)")
            combo_subcategoria.config(state="disabled")
        validar_campos()

    combo_categoria.bind("<<ComboboxSelected>>", actualizar_subcategorias)
    for w in (entry_fecha, entry_importe, entry_descripcion):
        w.bind("<KeyRelease>", validar_campos)

    def cargar_movimiento_en_formulario(mov: dict):
        entry_fecha.delete(0, tk.END)
        entry_fecha.insert(0, mov.get("fecha", datetime.today().strftime("%Y-%m-%d")))

        cat = mov.get("categoria", "")
        subcat = mov.get("subcategoria", "")
        if cat in ESTRUCTURA_CATEGORIAS:
            combo_categoria.set(cat)
            actualizar_subcategorias()
            subcats_validas = ESTRUCTURA_CATEGORIAS.get(cat, [])
            if subcats_validas and subcat in subcats_validas:
                combo_subcategoria.set(subcat)
        else:
            combo_categoria.set("")
            combo_subcategoria.set("")
            combo_subcategoria.config(state="disabled")

        entry_descripcion.delete(0, tk.END)
        entry_descripcion.insert(0, mov.get("descripcion", ""))

        entry_importe.delete(0, tk.END)
        imp = mov.get("importe", "")
        if imp != "" and imp is not None:
            entry_importe.insert(0, f"{float(imp):.2f}")

        validar_campos()

    def avanzar_cola_o_limpiar(fecha_guardada: str):
        if cola_movimientos:
            siguiente = cola_movimientos.pop(0)
            lbl_cola.config(
                text=f"📷 Extracto: cargando movimiento (quedan {len(cola_movimientos) + 1} por revisar)"
            )
            cargar_movimiento_en_formulario(siguiente)
        else:
            lbl_cola.config(text="")
            entry_descripcion.delete(0, tk.END)
            entry_importe.delete(0, tk.END)
            combo_categoria.set("")
            combo_subcategoria.set("")
            combo_subcategoria.config(state="disabled")
            entry_fecha.delete(0, tk.END)
            entry_fecha.insert(0, fecha_guardada)
            var_es_fijo.set(False)
            validar_campos()

    def guardar_cargo(numero_cargos: int, mes: str = "", anio: str = ""):
        fecha = entry_fecha.get().strip()
        categoria = combo_categoria.get().strip()
        subcat_val = combo_subcategoria.get().strip()
        subcategoria = "" if "N/A" in subcat_val else subcat_val
        descripcion = entry_descripcion.get().strip()
        importe_str = entry_importe.get().strip().replace(",", ".")

        if not fecha or not categoria or not importe_str:
            messagebox.showerror("Error", "Los campos Fecha, Categoría e Importe son obligatorios.", parent=ventana_cargo)
            return

        try:
            importe = float(importe_str)
        except ValueError:
            messagebox.showerror("Error de formato", "El importe debe ser un número válido (ej. 15.50).", parent=ventana_cargo)
            return

        try:
            obj_fecha = datetime.strptime(fecha, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error de fecha", "El formato de la fecha debe ser AAAA-MM-DD (ej. 2026-03-01).", parent=ventana_cargo)
            return

        mes_texto = ORDEN_MESES[obj_fecha.month - 1] if mes == "" else mes
        anio_texto = obj_fecha.year if mes == "" else int(anio)

        try:
            bd.insertar_movimientos_cargo(
                meses_lista=ORDEN_MESES,
                mes_texto=mes_texto,
                anio_texto=int(anio_texto),
                numero_cargos=numero_cargos,
                fecha=fecha,
                categoria=categoria,
                subcategoria=subcategoria,
                descripcion=descripcion,
                importe=importe,
            )
            if var_es_fijo.get():
                bd.guardar_plantilla_gasto_fijo(
                    categoria=categoria,
                    subcategoria=subcategoria,
                    descripcion=descripcion,
                    importe=importe / numero_cargos,
                    dia_aproximado=obj_fecha.day,
                    activo=1,
                )
        except Exception as e:
            messagebox.showerror("Error de Base de Datos", f"No se pudo guardar el registro:{e}", parent=ventana_cargo)
            return

        messagebox.showinfo("¡Éxito!", "Movimiento guardado correctamente.", parent=ventana_cargo)
        avanzar_cola_o_limpiar(fecha)

    tk.Button(
        frame_botones,
        text="Guardar Movimiento",
        command=lambda: guardar_cargo(1),
        bg="#27ae60",
        fg="white",
        font=("Arial", 11, "bold"),
        padx=10,
        pady=5,
    ).pack(side=tk.LEFT, padx=10)

    def aplazar_cargo():
        fecha = entry_fecha.get().strip()
        try:
            obj_fecha = datetime.strptime(fecha, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error", "La fecha del gasto no es válida.", parent=ventana_cargo)
            return

        ventana_aplazar = tk.Toplevel(ventana_cargo)
        ventana_aplazar.geometry("650x260")
        ventana_aplazar.title("Dividir/Aplazar Cargo")
        ventana_aplazar.transient(ventana_cargo)
        ventana_aplazar.grab_set()

        frame_aplazar = tk.Frame(ventana_aplazar, pady=15, padx=15)
        frame_aplazar.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame_aplazar, text="Mes y año de inicio:", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", pady=8)

        combo_mes_inicio = ttk.Combobox(frame_aplazar, values=ORDEN_MESES, state="readonly", font=("Arial", 11), width=18)
        combo_mes_inicio.grid(row=0, column=1, pady=8, padx=8)
        combo_mes_inicio.set(ORDEN_MESES[obj_fecha.month - 1])

        combo_anio_inicio = ttk.Combobox(frame_aplazar, values=anios_lista, state="readonly", font=("Arial", 11), width=12)
        combo_anio_inicio.grid(row=0, column=2, pady=8, padx=8)
        combo_anio_inicio.set(str(obj_fecha.year))

        tk.Label(frame_aplazar, text="Dividir en (meses):", font=("Arial", 10, "bold")).grid(row=1, column=0, sticky="w", pady=8)

        combo_num_meses = ttk.Combobox(
            frame_aplazar,
            values=["1 Pago", "2 meses", "3 meses", "6 meses", "12 meses"],
            state="readonly",
            font=("Arial", 11),
            width=18,
        )
        combo_num_meses.grid(row=1, column=1, pady=8, padx=8)
        combo_num_meses.set("1 Pago")

        def confirmar_aplazamiento():
            numero_meses = int(combo_num_meses.get().split()[0])
            guardar_cargo(numero_meses, combo_mes_inicio.get(), combo_anio_inicio.get())
            ventana_aplazar.destroy()

        tk.Button(
            frame_aplazar,
            text="Aplazar",
            command=confirmar_aplazamiento,
            bg="#c0392b",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=10,
            pady=5,
        ).grid(row=2, column=1, pady=15)

        tk.Button(
            frame_aplazar,
            text="Cancelar",
            command=ventana_aplazar.destroy,
            bg="#7f8c8d",
            fg="white",
            font=("Arial", 11, "bold"),
            padx=10,
            pady=5,
        ).grid(row=2, column=2, pady=15)

    btn_aplazar_cargo = tk.Button(
        frame_botones,
        text="Aplazar/Dividir Gasto",
        command=aplazar_cargo,
        bg="#c0392b",
        fg="white",
        font=("Arial", 11, "bold"),
        padx=10,
        pady=5,
        state=tk.DISABLED,
    )
    btn_aplazar_cargo.pack(side=tk.LEFT, padx=10)
    
    def no_guardar():
        fecha_actual = entry_fecha.get().strip() or datetime.today().strftime("%Y-%m-%d")
        avanzar_cola_o_limpiar(fecha_actual)

    tk.Button(
        frame_botones,
        text="No guardar",
        command=no_guardar,
        bg="#7f8c8d",
        fg="white",
        font=("Arial", 11, "bold"),
        padx=10,
        pady=5,
    ).pack(side=tk.LEFT, padx=10)
        
    tk.Button(
        contenedor_scroll,
        text="📷 Cargar desde foto de extracto",
        command=lambda: iniciar_carga_desde_foto(
            ventana_padre=ventana_cargo,
            abrir_pantalla_nuevo_cargo_fn=abrir_pantalla_nuevo_cargo,
            estructura_categorias=ESTRUCTURA_CATEGORIAS,
            anio_defecto=datetime.today().year,
        ),
        bg="#2980b9",
        fg="white",
        font=("Arial", 10, "bold"),
        padx=10,
        pady=5,
    ).pack(pady=(0, 15))

    if cola_movimientos:
        avanzar_cola_o_limpiar(entry_fecha.get())
