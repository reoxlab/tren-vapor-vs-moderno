#!/usr/bin/env python3
"""Tests del modelo y de la geometría de tren-vapor-vs-moderno."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from modelo import ahorro_pct, cociente, fmt, fuerza_arrastre, variante_musical
from preparar_casos import (seccion, secciones_moderno, secciones_vapor,
                            triangular_loft)


def test_fuerza():
    """Comprueba F = Cd·½ρU²A a 120 km/h con Cd = 1.

    Sin parámetros. Devuelve: nada; falla si el valor se desvía.
    """
    assert abs(fuerza_arrastre(1.0) - 6478.0) < 5.0


def test_cociente_y_ahorro():
    """Comprueba cociente y porcentaje de ahorro con valores conocidos.

    Sin parámetros. Devuelve: nada.
    """
    assert cociente(0.9, 0.3) == 3.0
    assert abs(ahorro_pct(0.9, 0.3) - 66.6667) < 0.01


def test_formato_coma():
    """Comprueba la coma decimal en pantalla.

    Sin parámetros. Devuelve: nada.
    """
    assert fmt(0.85) == "0,85"
    assert fmt(3.14159, 1) == "3,1"


def test_musica_por_slug():
    """Comprueba la variante musical derivada del slug.

    Sin parámetros. Devuelve: nada. md5 del slug módulo 3 = 0.
    """
    assert variante_musical() == "epica"


def test_seccion_maxima_comun():
    """Comprueba que ambos trenes comparten sección máxima y suelo.

    Sin parámetros. Devuelve: nada. Ancho 2,8 m, techo 3,7 m.
    """
    for secs in (secciones_vapor(), secciones_moderno()):
        ancho = max(abs(p[1]) for s in secs for p in s)
        techo = max(p[2] for s in secs for p in s)
        suelo = min(p[2] for s in secs for p in s)
        assert abs(ancho - 1.4) < 0.01
        assert abs(techo - 3.7) < 0.01
        assert suelo >= 0.28


def test_frente_plano_vs_morro():
    """Comprueba el contraste: vapor plano, moderno afilado.

    Sin parámetros. Devuelve: nada.
    """
    vapor = secciones_vapor()[0]
    moderno = secciones_moderno()[0]
    assert max(abs(p[1]) for p in vapor) > 1.39
    assert max(abs(p[1]) for p in moderno) < 0.15
    assert moderno[0][0] == -4.0


def test_triangulacion_cerrada():
    """Comprueba que el loft produce triángulos y tapas.

    Sin parámetros. Devuelve: nada.
    """
    tris = triangular_loft([seccion(0, 1.4, 1.7, 2.0),
                            seccion(5, 1.4, 1.7, 2.0)])
    assert len(tris) == 48 * 4
