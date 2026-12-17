"""Importación de movimientos bancarios a partir de una captura de pantalla."""
from tkinter import filedialog, messagebox

from servicio_gemini import extraer_movimientos_desde_imagen


def iniciar_carga_desde_foto(
    ventana_padre,
    abrir_pantalla_nuevo_cargo_fn,
    estructura_categorias: dict,
    anio_defecto: int | None = None,
):
    ruta_imagen = filedialog.askopenfilename(
        parent=ventana_padre,
        title="Seleccionar captura del extracto bancario",
        filetypes=[
            ("Imágenes", "*.png *.jpg *.jpeg *.webp"),
            ("Todos los archivos", "*.*"),
        ],
    )
    if not ruta_imagen:
        return

    ventana_padre.config(cursor="watch")
    ventana_padre.update()
    try:
        movimientos = extraer_movimientos_desde_imagen(
            ruta_imagen=ruta_imagen,
            estructura_categorias=estructura_categorias,
            anio_defecto=anio_defecto,
        )
    except Exception as e:
        messagebox.showerror(
            "Error al leer la imagen",
            f"No se pudieron extraer los cargos:{e}",
            parent=ventana_padre,
        )
        return
    finally:
        ventana_padre.config(cursor="")

    if not movimientos:
        messagebox.showinfo(
            "Sin movimientos",
            "No se detectaron movimientos claros en la imagen.",
            parent=ventana_padre,
        )
        return

    messagebox.showinfo(
        "Movimientos detectados",
        f"Se han detectado {len(movimientos)} movimiento(s)."
        "Se cargarán uno a uno en la pantalla de nuevo cargo para que los revises y guardes.",
        parent=ventana_padre,
    )

    abrir_pantalla_nuevo_cargo_fn(ventana_padre, cola_movimientos=movimientos)
