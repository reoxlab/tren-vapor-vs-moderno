#!/bin/bash
# Corre malla y solver de ambos casos en HAL (OpenFOAM 14).
# Malla en serie (snappyHexMesh), solver en paralelo con 8 procesos:
# así decomposePar reparte malla y campos ya con el parche tren.
# Sin parámetros. Falla en cuanto un paso devuelve error.
source /opt/openfoam14/etc/bashrc
for caso in ${CASOS:-vapor moderno}; do
  cd ~/tren-vapor-vs-moderno/casos/$caso || exit 1
  rm -rf processor* postProcessing [1-9]*
  if [ -z "$SALTAR_MALLA" ]; then
    rm -rf constant/polyMesh
    blockMesh > log.blockMesh 2>&1 || exit 1
    snappyHexMesh -overwrite > log.snappy 2>&1 || exit 1
    checkMesh > log.checkMesh 2>&1
  fi
  echo "== $caso malla"
  grep -E "cells:|Mesh OK|Failed|non-orthogonality Max" log.checkMesh | head -5
  decomposePar -force > log.decomposePar 2>&1 || exit 1
  mpirun --oversubscribe -np 8 simpleFoam -parallel > log.simpleFoam 2>&1 || exit 1
  reconstructPar -latestTime > log.reconstruct 2>&1 || exit 1
  postProcess -func sampleDict -latestTime > log.sample 2>&1 || exit 1
  echo "== $caso solver listo"
done
echo TODO_LISTO
