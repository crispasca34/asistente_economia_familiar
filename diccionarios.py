"""Constantes y diccionarios de categorías, meses y años de la aplicación."""

ESTRUCTURA_CATEGORIAS: dict[str, list[str]] = {
    "Ingresos": ["Nómina", "Bizum", "Extras"],
    "Casa": ["Hipoteca", "Luz", "Agua", "Comunidad", "Seguros", "Impuestos", "Mantenimiento"],
    "Coche": ["Garaje", "Gasolina", "Seguro", "Mantenimiento", "Parking", "Impuestos/ITV", "Peajes"],
    "Gastos Personales": ["Regalos", "Ropa", "Salidas", "Chorradas", "Psicólogo", "Running", "Gimnasios", "Nutrición"],
    "Acontecimientos": ["Cumpleaños", "Navidad", "Comunión"],
    "Restaurantes": [],
    "Supermercados": [],
    "Inversiones": [],
    "Educación": ["Excursiones", "Material", "Colegios"],
    "Salud": ["Seguro", "Farmacias", "Médicos Privadas"],
    "Telefonia": ["Apps", "Móvil", "Fibra"],
    "Viajes": ["Hoteles", "Actividades"],
}

ORDEN_MESES: list[str] = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]

# Alias de compatibilidad con módulos existentes
meses_lista = ORDEN_MESES
anios_lista: list[str] = [str(a) for a in range(2026, 2038)]
