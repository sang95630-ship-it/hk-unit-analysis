#!/bin/bash
# usage: run.sh <case dir>. Can be stopped and started again: finished steps are skipped and simpleFoam resumes from the last saved iteration (every 100).
cd "$1" || exit 1; exec 9> .lock; flock -n 9 || { echo "already running: $1"; exit 1; }; source /usr/lib/openfoam/openfoam2412/etc/bashrc; export OMPI_ALLOW_RUN_AS_ROOT=1 OMPI_ALLOW_RUN_AS_ROOT_CONFIRM=1; set -e; M="mpirun -np 4"
step(){ [ -f ".$1" ] || { local n=$1; shift; "$@" > "log.$n" 2>&1; touch ".$n"; date +"%T $n"; }; }
start=$SECONDS
step block blockMesh
if [ -f system/snappyHexMeshDict ]; then
  step feat surfaceFeatureExtract; step dec decomposePar -force; step snappy $M snappyHexMesh -overwrite -parallel; step check $M checkMesh -parallel
  step init bash -c 'for d in processor*; do cp -r 0.orig $d/0; done'; step pot $M potentialFoam -parallel; $M simpleFoam -parallel >> log.simple 2>&1
else step check checkMesh; step init cp -r 0.orig 0; simpleFoam >> log.simple 2>&1; fi
echo "$((SECONDS-start))" >> wall.txt; echo "finished $1 $((SECONDS-start)) s"
