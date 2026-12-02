#!/bin/bash
# Run ChimeraX 1.10.1 container with writable /vast binds (module wrapper leaves /vast/scratch read-only on CPU nodes)
SIF=/stornext/System/data/software/rhel/9/base/structbio/chimerax/1.10.1/chimerax-1.10.1.sif
APPT=/stornext/System/data/software/rhel/9/base/tools/apptainer/1.4.1/bin/apptainer
exec $APPT exec -B /vast -B /vast/scratch -B /stornext $SIF chimerax "$@"
