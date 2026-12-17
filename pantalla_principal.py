"""Punto de entrada principal de la aplicación financiera familiar."""
import tkinter as tk
from tkinter import ttk
import warnings

from asesor_gemini import ejecutar_valoracion_global_ia
import gestionar_cuentas as cuentas
import importar_excel as excel
import pantalla_nuevo_cargo as cargo


class MiAplicacionFinanciera(tk.Tk):
    def __init__(self):
        super().__init__()
        warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")

        style = ttk.Style()
        style.theme_use("clam")

        estilos = {
            "Azul.TButton": ("#2563EB", "#1D4ED8"),
            "Verde.TButton": ("#15966B", "#087A55"),
            "Rojo.TButton": ("#EB2525", "#C81E1E"),
            "Amarillo.TButton": ("#D97706", "#B45309"),
        }
        for nombre_estilo, (color_normal, color_activo) in estilos.items():
            style.configure(
                nombre_estilo,
                background=color_normal,
                foreground="white",
                font=("Segoe UI", 11, "bold"),
                padding=(20, 12),
                borderwidth=0,
                width=32,
            )
            style.map(nombre_estilo, background=[("active", color_activo)])

        self.title("Mi Asistente Financiero")
        self.geometry("650x500")

        tk.Label(self, text="🧠 Gestor Inteligente de Meses", font=("Arial", 14, "bold")).pack(pady=15)

        frame_botones = tk.Frame(self)
        frame_botones.pack(pady=5)

        ttk.Button(
            frame_botones,
            text="📂 Sincronizar Excel con Base de Datos",
            style="Azul.TButton",
            command=excel.importar_excel_a_db,
        ).pack(fill=tk.X, pady=10)

        ttk.Button(
            frame_botones,
            text="📅 Cargar meses",
            style="Verde.TButton",
            command=self.cargar_base_datos,
        ).pack(fill=tk.X, pady=10)

        ttk.Button(
            frame_botones,
            text="➕ Meter Cargos Nuevos",
            style="Rojo.TButton",
            command=self.meter_nuevos_cargos,
        ).pack(fill=tk.X, pady=10)

        ttk.Button(
            frame_botones,
            text="🧠 Valoración IA Familiar",
            style="Amarillo.TButton",
            command=lambda: ejecutar_valoracion_global_ia(self),
        ).pack(fill=tk.X, pady=10)

    def _abrir_ventana_secundaria(self, titulo: str, inicializar_fn):
        self.withdraw()
        ventana = tk.Toplevel(self)
        ventana.geometry("920x580")
        ventana.title(titulo)

        def al_cerrar():
            self.deiconify()
            ventana.destroy()

        ventana.protocol("WM_DELETE_WINDOW", al_cerrar)
        inicializar_fn(ventana)

    def meter_nuevos_cargos(self):
        self._abrir_ventana_secundaria("Registrar Nuevo Cargo", cargo.abrir_pantalla_nuevo_cargo)

    def cargar_base_datos(self):
        self._abrir_ventana_secundaria("Gestión de Cuentas", cuentas.pantalla_cuentas)


if __name__ == "__main__":
    app = MiAplicacionFinanciera()
    app.mainloop()
