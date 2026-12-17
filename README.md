# Tren de vapor contra tren moderno — Reox Lab

Vídeo corto de Reox Lab: la misma vía, dos trenes a 120 km/h. Una
locomotora de vapor de frente plano contra un tren moderno de morro
afilado. ¿Cuánto arrastre ahorró un siglo de diseño?

Modelado con OpenFOAM 14 (`simpleFoam`, k-omega SST) en HAL, con
geometrías simplificadas declaradas y la misma sección máxima
(2,8 m × 3,4 m, área frontal 9,52 m²), el mismo dominio, suelo móvil
y el mismo cierre trasero truncado para aislar el efecto del frente.
Inspección previa con ParaView y toma «solver por dentro» en el vídeo.

## Cifras medidas

| Tren | Cd (media iter. 700–900) | Fuerza a 120 km/h | Celdas |
|---|---|---|---|
| Vapor, frente plano | 0,87 | 5,6 kN | 265 061 |
| Moderno, morro afilado | 0,16 | 1,0 kN | 266 475 |

Cociente: el vapor arrastra ×5,6 más; el moderno ahorra un 82 % de
fuerza de arrastre. Valores sin redondear en
`resultados/resultados.json`.

## Cómo reproducir

```sh
python3 src/preparar_casos.py   # geometrías STL y casos OpenFOAM
./correr.sh                     # malla y solver en HAL (OpenFOAM 14)
python3 src/extraer_resultados.py
python3 src/inspeccion_paraview.py vapor    # un proceso por caso
python3 src/inspeccion_paraview.py moderno
python3 src/render.py           # vídeo 45,0 s 1080×1920 con tema CC0
python3 -m pytest tests -q
```

Música propia CC0 1.0, variante épica (md5 del slug módulo 3 = 0).
Toda función comentada en español.
