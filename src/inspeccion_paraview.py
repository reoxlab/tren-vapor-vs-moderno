#!/usr/bin/env python3
"""Inspección ParaView de ambos casos antes del render (en HAL).

Sigue la receta de ~/workspace/reoxlab/parafoam-flujo-cfd.md: módulo
paraview del python3 del sistema con Xvfb propio, corte central
coloreado por |U| con escala común 0-45 m/s y fondo carbón. Genera
resultados/paraview-vapor.png y resultados/paraview-moderno.png, que
sirven de inspección y de toma «solver por dentro» en el vídeo.
"""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def generar_corte(caso, salida):
    """Lee un caso, corta por el plano central y guarda el PNG.

    Parámetros: caso, nombre en casos/; salida, ruta del PNG.
    Devuelve: rango de |U| del corte en m/s, impreso por consola.
    """
    from paraview.simple import (ColorBy, GetActiveViewOrCreate,
                                 GetColorTransferFunction, GetScalarBar,
                                 OpenFOAMReader, Render, SaveScreenshot,
                                 Show, Slice)
    ruta_foam = f"{RAIZ}/casos/{caso}/{caso}.foam"
    open(ruta_foam, "a").close()
    lector = OpenFOAMReader(FileName=ruta_foam)
    lector.MeshRegions = ["internalMesh"]
    lector.CellArrays = ["U", "p"]
    lector.SkipZeroTime = 1
    lector.UpdatePipeline()
    corte = Slice(Input=lector)
    corte.SliceType = "Plane"
    corte.SliceType.Normal = [0, 1, 0]
    corte.UpdatePipeline()
    vista = GetActiveViewOrCreate("RenderView")
    vista.ViewSize = [1400, 700]
    vista.BackgroundColorMode = "Single Color"
    vista.Background = [0.075, 0.075, 0.082]
    vista.UseColorPaletteForBackground = 0
    vista.OrientationAxesVisibility = 0
    pantalla = Show(corte, vista)
    ColorBy(pantalla, ("CELLS", "U", "Magnitude"))
    funcion = GetColorTransferFunction("U")
    funcion.RescaleTransferFunction(0.0, 45.0)
    barra = GetScalarBar(funcion, vista)
    barra.Title = "|U| [m/s]"
    barra.ComponentTitle = ""
    barra.Visibility = 1
    vista.CameraPosition = [11, -42, 4.5]
    vista.CameraFocalPoint = [11, 0, 4.5]
    vista.CameraViewUp = [0, 0, 1]
    vista.ResetCamera()
    Render()
    SaveScreenshot(salida, vista, ImageResolution=[1400, 700])
    info = corte.GetCellDataInformation().GetArray("U")
    print(caso, "RANGO_U", info.GetRange(-1) if info else None)


def main():
    """Genera los cortes de inspección de vapor y moderno.

    Sin parámetros. Devuelve: nada.
    """
    import sys
    os.makedirs(f"{RAIZ}/resultados", exist_ok=True)
    # Un proceso por caso: la vista de ParaView no se refresca bien
    # al cambiar de lector dentro del mismo proceso.
    casos = sys.argv[1:] or ["vapor", "moderno"]
    for caso in casos:
        generar_corte(caso, f"{RAIZ}/resultados/paraview-{caso}.png")


if __name__ == "__main__":
    main()
