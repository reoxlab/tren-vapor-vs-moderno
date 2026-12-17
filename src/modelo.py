#!/usr/bin/env python3
"""Cifras derivadas del vídeo tren-vapor-vs-moderno.

Convierte los coeficientes de arrastre medidos con OpenFOAM en fuerza
de arrastre a 120 km/h y en el cociente entre ambos trenes, con el
formato español de coma decimal usado en pantalla.
"""
RHO = 1.225          # densidad del aire en kg/m3
U_KMH = 120.0        # velocidad común en km/h
A_REF = 2.8 * 3.4    # área frontal común en m2


def fuerza_arrastre(cd, u_kmh=U_KMH, area=A_REF, rho=RHO):
    """Devuelve la fuerza de arrastre en newtons.

    Parámetros: cd coeficiente medido; u_kmh velocidad en km/h;
    area área frontal en m2; rho densidad en kg/m3.
    Devuelve: F = Cd · ½ρU²A en N.
    """
    u = u_kmh / 3.6
    return cd * 0.5 * rho * u * u * area


def cociente(cd_vapor, cd_moderno):
    """Devuelve cuántas veces arrastra más el vapor que el moderno.

    Parámetros: coeficientes medidos de ambos trenes.
    Devuelve: cociente adimensional Cd_vapor / Cd_moderno.
    """
    if cd_moderno <= 0:
        raise ValueError("Cd moderno debe ser positivo")
    return cd_vapor / cd_moderno


def ahorro_pct(cd_vapor, cd_moderno):
    """Devuelve el porcentaje de arrastre ahorrado por el moderno.

    Parámetros: coeficientes medidos de ambos trenes.
    Devuelve: porcentaje entre 0 y 100.
    """
    return 100.0 * (1.0 - cd_moderno / cd_vapor)


def fmt(valor, decimales=2):
    """Formatea un número con coma decimal para pantalla.

    Parámetros: valor numérico; decimales a mostrar.
    Devuelve: texto con coma decimal, p. ej. «0,85».
    """
    return f"{valor:.{decimales}f}".replace(".", ",")


def variante_musical(slug="tren-vapor-vs-moderno"):
    """Devuelve la variante del tema CC0 según el hash del slug.

    Parámetros: slug del proyecto. Devuelve: «epica», «ambiente» o
    «pulso» según md5(slug) módulo 3, en ese orden (regla de marca).
    """
    import hashlib
    indice = int(hashlib.md5(slug.encode()).hexdigest(), 16) % 3
    return ("epica", "ambiente", "pulso")[indice]
