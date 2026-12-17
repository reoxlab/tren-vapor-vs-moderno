#!/usr/bin/env python3
"""Genera las geometrías STL y los casos OpenFOAM de tren-vapor-vs-moderno.

Dos cuerpos simplificados declarados con la misma sección máxima
(2,8 m de ancho por 3,4 m de alto, base a 0,3 m del suelo): locomotora
de vapor de frente plano con chimenea y cúpula, y tren moderno de morro
afilado. Ambos comparten el cierre trasero truncado para aislar el
efecto del frente. Misma velocidad (120 km/h), mismo dominio y misma
receta de malla: solo cambia la geometría.
"""
import math
import os
import shutil

U = 120.0 / 3.6            # velocidad del aire en m/s (120 km/h)
A_REF = 2.8 * 3.4          # área frontal de referencia en m2
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def seccion(x, escala_y, escala_z, centro_z, n=48):
    """Devuelve los puntos (x, y, z) de una sección superelíptica.

    Parámetros: x posición axial; escala_y/escala_z semiejes en m;
    centro_z altura del centro; n puntos del contorno.
    Devuelve: lista de tuplas (x, y, z) en orden antihorario visto
    desde +x. El exponente 0,55 da esquinas redondeadas tipo caja.
    """
    puntos = []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        y = escala_y * math.copysign(abs(c) ** 0.55, c)
        z = centro_z + escala_z * math.copysign(abs(s) ** 0.55, s)
        puntos.append((x, y, max(z, 0.28)))
    return puntos


def suavizar(t):
    """Devuelve el suavizado cúbico de t en [0, 1] (smoothstep).

    Parámetros: t fracción entre 0 y 1. Devuelve: valor entre 0 y 1
    con derivada nula en ambos extremos.
    """
    t = min(max(t, 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def secciones_vapor():
    """Devuelve las secciones axiales de la locomotora de vapor.

    Sin parámetros. Devuelve: lista de secciones; frente plano en
    x = 0 con la sección completa desde el primer punto, cuerpo hasta
    x = 20 m y cierre trasero común hasta x = 24 m.
    """
    secs = [seccion(0.0, 1.4, 1.7, 2.0), seccion(0.4, 1.4, 1.7, 2.0),
            seccion(6.0, 1.4, 1.7, 2.0), seccion(14.0, 1.4, 1.7, 2.0),
            seccion(20.0, 1.4, 1.7, 2.0)]
    for x in (21.5, 23.0, 24.0):
        f = 1.0 - 0.75 * suavizar((x - 20.0) / 4.0)
        secs.append(seccion(x, 1.4 * f, 1.7 * f, 2.0))
    return secs


def secciones_moderno():
    """Devuelve las secciones axiales del tren moderno.

    Sin parámetros. Devuelve: lista de secciones; morro afilado de
    x = -4 m (punta baja) a x = 3 m (sección completa), cuerpo hasta
    x = 20 m y el mismo cierre trasero que el vapor.
    """
    secs = []
    for x in (-4.0, -3.4, -2.6, -1.6, -0.4, 0.8, 2.0, 3.0):
        f = 0.06 + 0.94 * suavizar((x + 4.0) / 7.0) ** 0.8
        secs.append(seccion(x, 1.4 * f, 1.7 * f, 1.15 + 0.85 * f))
    secs += [seccion(8.0, 1.4, 1.7, 2.0), seccion(14.0, 1.4, 1.7, 2.0),
             seccion(20.0, 1.4, 1.7, 2.0)]
    for x in (21.5, 23.0, 24.0):
        f = 1.0 - 0.75 * suavizar((x - 20.0) / 4.0)
        secs.append(seccion(x, 1.4 * f, 1.7 * f, 2.0))
    return secs


def cilindro_vertical(cx, radio, z0, z1, n=24):
    """Devuelve las secciones de un cilindro vertical (chimenea/cúpula).

    Parámetros: cx posición axial del eje; radio en m; z0/z1 alturas
    de base y tapa. Devuelve: dos secciones circulares en planos
    horizontales, listas para triangular como sólido cerrado aparte.
    """
    base, tapa = [], []
    for i in range(n):
        t = 2.0 * math.pi * i / n
        base.append((cx + radio * math.cos(t), radio * math.sin(t), z0))
        tapa.append((cx + radio * math.cos(t), radio * math.sin(t), z1))
    return base, tapa


def triangular_loft(secciones):
    """Triangula un sólido por secciones axiales con tapas planas.

    Parámetros: secciones, lista de contornos con igual nº de puntos.
    Devuelve: lista de triángulos (p1, p2, p3) con normales salientes
    (contorno antihorario visto desde +x y avance en +x).
    """
    tris = []
    for a, b in zip(secciones, secciones[1:]):
        n = len(a)
        for i in range(n):
            j = (i + 1) % n
            tris.append((a[i], b[i], b[j]))
            tris.append((a[i], b[j], a[j]))
    for contorno, signo in ((secciones[0], -1), (secciones[-1], 1)):
        n = len(contorno)
        centro = tuple(sum(p[k] for p in contorno) / n for k in range(3))
        for i in range(n):
            j = (i + 1) % n
            if signo < 0:
                tris.append((centro, contorno[j], contorno[i]))
            else:
                tris.append((centro, contorno[i], contorno[j]))
    return tris


def triangular_cilindro(base, tapa):
    """Triangula un cilindro vertical cerrado.

    Parámetros: base y tapa, contornos circulares horizontales.
    Devuelve: lista de triángulos con normales salientes.
    """
    tris, n = [], len(base)
    for i in range(n):
        j = (i + 1) % n
        tris.append((base[i], base[j], tapa[j]))
        tris.append((base[i], tapa[j], tapa[i]))
    cb = tuple(sum(p[k] for p in base) / n for k in range(3))
    ct = tuple(sum(p[k] for p in tapa) / n for k in range(3))
    for i in range(n):
        j = (i + 1) % n
        tris.append((cb, base[j], base[i]))
        tris.append((ct, tapa[i], tapa[j]))
    return tris


def normal(tri):
    """Devuelve la normal unitaria de un triángulo.

    Parámetros: tri, tupla de tres puntos. Devuelve: tupla (nx, ny, nz).
    """
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    ux, uy, uz = bx - ax, by - ay, bz - az
    vx, vy, vz = cx - ax, cy - ay, cz - az
    nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
    m = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return nx / m, ny / m, nz / m


def escribir_stl(ruta, tris, nombre):
    """Escribe un STL ASCII con los triángulos dados.

    Parámetros: ruta de salida; tris lista de triángulos; nombre del
    sólido. Devuelve: nada.
    """
    with open(ruta, "w") as f:
        f.write(f"solid {nombre}\n")
        for tri in tris:
            nx, ny, nz = normal(tri)
            f.write(f" facet normal {nx:.6g} {ny:.6g} {nz:.6g}\n"
                    "  outer loop\n")
            for p in tri:
                f.write(f"   vertex {p[0]:.6g} {p[1]:.6g} {p[2]:.6g}\n")
            f.write("  endloop\n endfacet\n")
        f.write(f"endsolid {nombre}\n")


def cabecera(clase, objeto):
    """Devuelve la cabecera FoamFile de un diccionario OpenFOAM.

    Parámetros: clase y objeto del diccionario. Devuelve: texto.
    """
    return ("FoamFile\n{\n    version 2.0;\n    format ascii;\n"
            f"    class {clase};\n    object {objeto};\n}}\n")


def escribir(ruta, texto):
    """Escribe texto creando las carpetas necesarias.

    Parámetros: ruta completa y texto. Devuelve: nada.
    """
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w") as f:
        f.write(texto)


def diccionarios_caso(caso):
    """Escribe todos los diccionarios de un caso simpleFoam.

    Parámetros: caso, carpeta del caso (ya contiene constant/triSurface).
    Devuelve: nada. Dominio x[-10,32] y[-7,7] z[0,9]; suelo móvil a la
    velocidad del aire (marco del tren); k-omega SST; forceCoeffs
    sobre el parche tren con el área frontal común.
    """
    escribir(f"{caso}/system/blockMeshDict", cabecera("dictionary", "blockMeshDict") + """
scale 1;
vertices
(
    (-10 -7 0) (32 -7 0) (32 7 0) (-10 7 0)
    (-10 -7 9) (32 -7 9) (32 7 9) (-10 7 9)
);
blocks ( hex (0 1 2 3 4 5 6 7) (84 28 18) simpleGrading (1 1 1) );
edges ();
boundary
(
    entrada { type patch; faces ( (0 4 7 3) ); }
    salida  { type patch; faces ( (1 2 6 5) ); }
    suelo   { type wall;  faces ( (0 3 2 1) ); }
    techo   { type patch; faces ( (4 5 6 7) ); }
    lados   { type patch; faces ( (0 1 5 4) (3 7 6 2) ); }
);
mergePatchPairs ();
""")
    escribir(f"{caso}/system/snappyHexMeshDict", cabecera("dictionary", "snappyHexMeshDict") + """
castellatedMesh true;
snap true;
addLayers true;
geometry
{
    tren { type triSurfaceMesh; file "tren.stl"; }
    cajaEstela { type searchableBox; min (-6 -2.6 0); max (28 2.6 5.2); }
    cajaFrente { type searchableBox; min (-6 -2.2 0); max (6 2.2 5.0); }
}
castellatedMeshControls
{
    maxLocalCells 400000;
    maxGlobalCells 1200000;
    minRefinementCells 10;
    maxLoadUnbalance 0.10;
    nCellsBetweenLevels 3;
    features ();
    refinementSurfaces
    {
        tren { level (2 2); patchInfo { type wall; } }
    }
    resolveFeatureAngle 30;
    refinementRegions
    {
        cajaEstela { mode inside; level 1; }
        cajaFrente { mode inside; level 2; }
    }
    locationInMesh (-9 0 4.5);
    allowFreeStandingZoneFaces true;
}
snapControls
{
    nSmoothPatch 3;
    tolerance 2.0;
    nSolveIter 60;
    nRelaxIter 5;
    nFeatureSnapIter 10;
    implicitFeatureSnap false;
    explicitFeatureSnap true;
    multiRegionFeatureSnap false;
}
addLayersControls
{
    relativeSizes true;
    layers { tren { nSurfaceLayers 3; } }
    expansionRatio 1.25;
    finalLayerThickness 0.35;
    minThickness 0.05;
    nGrow 0;
    featureAngle 60;
    slipFeatureAngle 30;
    nRelaxIter 5;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    minMedianAxisAngle 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
    nRelaxedIter 20;
}
meshQualityControls
{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol 1e-13;
    minTetQuality 1e-30;
    minArea -1;
    minTwist 0.02;
    minDeterminant 0.001;
    minFaceWeight 0.02;
    minVolRatio 0.01;
    minTriangleTwist -1;
    nSmoothScale 4;
    errorReduction 0.75;
    relaxed { maxNonOrtho 75; }
}
writeFlags ( scalarLevels layerSets layerFields );
mergeTolerance 1E-6;
""")
    escribir(f"{caso}/system/controlDict", cabecera("dictionary", "controlDict") + f"""
application simpleFoam;
startFrom startTime;
startTime 0;
stopAt endTime;
endTime 900;
deltaT 1;
writeControl timeStep;
writeInterval 900;
purgeWrite 0;
writeFormat ascii;
writePrecision 8;
writeCompression off;
timeFormat general;
timePrecision 6;
runTimeModifiable true;
functions
{{
    coeficientes
    {{
        type forceCoeffs;
        libs ("libforces.so");
        writeControl timeStep;
        writeInterval 10;
        patches (tren);
        rho rhoInf;
        rhoInf 1.225;
        CofR (0 0 2);
        liftDir (0 0 1);
        dragDir (1 0 0);
        pitchAxis (0 1 0);
        magUInf {U:.6f};
        lRef {math.sqrt(A_REF):.6f};
        Aref {A_REF:.6f};
    }}
}}
""")
    escribir(f"{caso}/system/fvSchemes", cabecera("dictionary", "fvSchemes") + """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    div(phi,k) bounded Gauss upwind;
    div(phi,omega) bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
wallDist { method meshWave; }
""")
    escribir(f"{caso}/system/fvSolution", cabecera("dictionary", "fvSolution") + """
solvers
{
    p { solver GAMG; tolerance 1e-7; relTol 0.01; smoother GaussSeidel; }
    U { solver smoothSolver; smoother GaussSeidel; tolerance 1e-8; relTol 0.1; }
    "(k|omega)" { solver smoothSolver; smoother GaussSeidel; tolerance 1e-8; relTol 0.1; }
}
SIMPLE
{
    nNonOrthogonalCorrectors 1;
    consistent yes;
    residualControl { p 1e-5; U 1e-6; "(k|omega)" 1e-6; }
}
relaxationFactors
{
    equations { U 0.9; "(k|omega)" 0.7; }
}
""")
    escribir(f"{caso}/system/decomposeParDict", cabecera("dictionary", "decomposeParDict") + """
numberOfSubdomains 8;
method scotch;
""")
    escribir(f"{caso}/system/sampleDict", cabecera("dictionary", "sampleDict") + """
type surfaces;
libs ("libsampling.so");
surfaceFormat raw;
fields (U p);
interpolationScheme cellPoint;
surfaces
{
    corteCentral
    {
        type cutPlane;
        planeType pointAndNormal;
        pointAndNormalDict { point (0 0 0); normal (0 1 0); }
        interpolate true;
    }
}
""")
    escribir(f"{caso}/constant/physicalProperties",
             cabecera("dictionary", "physicalProperties") +
             "\nviscosityModel constant;\nnu 1.5e-05;\n")
    escribir(f"{caso}/constant/momentumTransport",
             cabecera("dictionary", "momentumTransport") + """
simulationType RAS;
RAS { model kOmegaSST; turbulence on; printCoeffs on; }
""")
    campos = {
        "U": ("volVectorField", "[0 1 -1 0 0 0 0]", f"uniform ({U:.6f} 0 0)",
              f"""entrada {{ type fixedValue; value uniform ({U:.6f} 0 0); }}
    salida {{ type inletOutlet; inletValue uniform (0 0 0); value uniform ({U:.6f} 0 0); }}
    suelo {{ type fixedValue; value uniform ({U:.6f} 0 0); }}
    techo {{ type slip; }}
    lados {{ type slip; }}
    tren {{ type noSlip; }}"""),
        "p": ("volScalarField", "[0 2 -2 0 0 0 0]", "uniform 0",
              """entrada { type zeroGradient; }
    salida { type fixedValue; value uniform 0; }
    suelo { type zeroGradient; }
    techo { type slip; }
    lados { type slip; }
    tren { type zeroGradient; }
    ".*" { type calculated; value uniform 0; }"""),
        "k": ("volScalarField", "[0 2 -2 0 0 0 0]", "uniform 0.167",
              """entrada { type fixedValue; value uniform 0.167; }
    salida { type inletOutlet; inletValue uniform 0.167; value uniform 0.167; }
    suelo { type kqRWallFunction; value uniform 0.167; }
    techo { type slip; }
    lados { type slip; }
    tren { type kqRWallFunction; value uniform 0.167; }
    ".*" { type calculated; value uniform 0; }"""),
        "omega": ("volScalarField", "[0 0 -1 0 0 0 0]", "uniform 6.0",
                  """entrada { type fixedValue; value uniform 6.0; }
    salida { type inletOutlet; inletValue uniform 6.0; value uniform 6.0; }
    suelo { type omegaWallFunction; value uniform 6.0; }
    techo { type slip; }
    lados { type slip; }
    tren { type omegaWallFunction; value uniform 6.0; }
    ".*" { type calculated; value uniform 0; }"""),
        "nut": ("volScalarField", "[0 2 -1 0 0 0 0]", "uniform 0",
                """entrada { type calculated; value uniform 0; }
    salida { type calculated; value uniform 0; }
    suelo { type nutkWallFunction; value uniform 0; }
    techo { type slip; }
    lados { type slip; }
    tren { type nutkWallFunction; value uniform 0; }
    ".*" { type calculated; value uniform 0; }"""),
    }
    for nombre, (clase, dims, interno, frontera) in campos.items():
        escribir(f"{caso}/0/{nombre}", cabecera(clase, nombre) +
                 f"\ndimensions {dims};\n"
                 f"internalField {interno};\nboundaryField\n{{\n    {frontera}\n}}\n")


def preparar(nombre, tris):
    """Crea un caso completo con su STL en casos/<nombre>.

    Parámetros: nombre del caso; tris triángulos del cuerpo.
    Devuelve: ruta del caso creado.
    """
    caso = os.path.join(RAIZ, "casos", nombre)
    if os.path.isdir(caso):
        shutil.rmtree(caso)
    os.makedirs(f"{caso}/constant/triSurface")
    escribir_stl(f"{caso}/constant/triSurface/tren.stl", tris, "tren")
    diccionarios_caso(caso)
    return caso


def main():
    """Genera ambos casos y resume triángulos y parámetros.

    Sin parámetros. Devuelve: nada; imprime el resumen por consola.
    """
    vapor = triangular_loft(secciones_vapor())
    vapor += triangular_cilindro(*cilindro_vertical(1.3, 0.30, 3.35, 4.40))
    vapor += triangular_cilindro(*cilindro_vertical(4.2, 0.48, 3.45, 4.00))
    moderno = triangular_loft(secciones_moderno())
    for nombre, tris in (("vapor", vapor), ("moderno", moderno)):
        caso = preparar(nombre, tris)
        print(nombre, caso, "triangulos", len(tris))
    print(f"U={U:.4f} m/s  Aref={A_REF:.3f} m2")


if __name__ == "__main__":
    main()
