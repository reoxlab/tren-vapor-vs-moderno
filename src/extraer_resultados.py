#!/usr/bin/env python3
"""Extrae Cd, malla y perfiles de los casos OpenFOAM terminados.

Lee postProcessing/coeficientes de cada caso, promedia el Cd de las
últimas 200 iteraciones (ventana declarada), cuenta celdas de
checkMesh y guarda resultados/resultados.json con las cifras que usa
el render. Sin cifras del reel: todo sale de la corrida propia.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from modelo import ahorro_pct, cociente, fuerza_arrastre

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer_cd(caso):
    """Devuelve (Cd medio, Cd último, desviación) de un caso.

    Parámetros: caso, nombre de la carpeta en casos/.
    Devuelve: tupla con la media de las iteraciones 700-900, el
    último valor y la desviación típica de esa ventana.
    """
    rutas = glob.glob(f"{RAIZ}/casos/{caso}/postProcessing/coeficientes/*/forceCoeffs.dat")
    if not rutas:
        raise FileNotFoundError(f"sin forceCoeffs en {caso}")
    filas = []
    with open(sorted(rutas)[-1]) as f:
        for linea in f:
            if linea.startswith("#") or not linea.strip():
                continue
            partes = linea.split()
            filas.append((float(partes[0]), float(partes[2])))
    ventana = [cd for t, cd in filas if t >= 700]
    media = sum(ventana) / len(ventana)
    desv = (sum((c - media) ** 2 for c in ventana) / len(ventana)) ** 0.5
    return media, filas[-1][1], desv


def leer_celdas(caso):
    """Devuelve el número de celdas según log.checkMesh.

    Parámetros: caso, nombre de la carpeta. Devuelve: entero o None.
    """
    ruta = f"{RAIZ}/casos/{caso}/log.checkMesh"
    if not os.path.exists(ruta):
        return None
    with open(ruta) as f:
        m = re.search(r"cells:\s+(\d+)", f.read())
    return int(m.group(1)) if m else None


def main():
    """Escribe resultados/resultados.json con ambas cifras.

    Sin parámetros. Devuelve: nada; imprime el resumen.
    """
    datos = {"velocidad_kmh": 120, "area_ref_m2": 9.52}
    for caso in ("vapor", "moderno"):
        media, ultimo, desv = leer_cd(caso)
        datos[caso] = {"cd_media_700_900": media, "cd_ultimo": ultimo,
                       "cd_desv": desv, "celdas": leer_celdas(caso),
                       "fuerza_n": fuerza_arrastre(media)}
    datos["cociente"] = cociente(datos["vapor"]["cd_media_700_900"],
                                 datos["moderno"]["cd_media_700_900"])
    datos["ahorro_pct"] = ahorro_pct(datos["vapor"]["cd_media_700_900"],
                                     datos["moderno"]["cd_media_700_900"])
    os.makedirs(f"{RAIZ}/resultados", exist_ok=True)
    with open(f"{RAIZ}/resultados/resultados.json", "w") as f:
        json.dump(datos, f, indent=2, ensure_ascii=False)
    print(json.dumps(datos, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
