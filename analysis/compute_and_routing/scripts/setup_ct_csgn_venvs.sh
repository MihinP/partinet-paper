#!/bin/bash
# Rebuild CryoTransformer and CryoSegNet as Python 3.10 venvs plus pretrained weights, outside scratch.
# Replaces the apptainer images (and conda envs) lost in the 2026-11-11 scratch purge.
#   bash scripts/setup_ct_csgn_venvs.sh [venvs|weights|all]
# Layout under $TOOLS:
#   venvs/cryotransformer  torch 1.13.1 / torchvision 0.14.1 (repo pins these; repo's python 3.7 is not available)
#   venvs/cryosegnet       torch 2.0.1 / torchvision 0.15.2 + segment-anything 1.0
#   weights/cryotransformer/CryoTransformer_pretrained_model.pth (+ rest of pretrained_model.tar.gz)
#   weights/cryosegnet/...  (pretrained_models.tar.gz)
#   venvs/*.freeze.txt     exact versions installed
set -euo pipefail
TOOLS="${TOOLS:-/vast/projects/revisions_partinet/tools}"
WHAT="${1:-all}"
export PIP_CACHE_DIR="${PIP_CACHE_DIR:-/vast/scratch/users/perera.m/.cache/pip}"
mkdir -p "$TOOLS/venvs" "$TOOLS/weights" "$PIP_CACHE_DIR"

build() {
  local name="$1"; shift
  local venv="$TOOLS/venvs/$name"
  if [[ -x "$venv/bin/python" ]] && "$venv/bin/python" -c "import torch" 2>/dev/null; then
    echo "$name: venv exists"; return
  fi
  rm -rf "$venv"
  python3 -m venv "$venv"
  "$venv/bin/pip" install -q --upgrade pip wheel
  "$venv/bin/pip" install -q "$@"
  "$venv/bin/pip" freeze > "$TOOLS/venvs/$name.freeze.txt"
  "$venv/bin/python" -c "import torch, torchvision, cv2, mrcfile; print('$name', torch.__version__, torchvision.__version__)"
}

fetch() {
  local name="$1" url="$2"
  local dest="$TOOLS/weights/$name"
  if [[ -f "$dest/.done" ]]; then echo "$name weights present"; return; fi
  mkdir -p "$dest"
  curl -fsSL --retry 3 "$url" | tar -xz -C "$dest"
  find "$dest" -type f \( -name '*.pth' -o -name '*.pt' \) -exec ls -l {} +
  touch "$dest/.done"
}

if [[ "$WHAT" == venvs || "$WHAT" == all ]]; then
  module purge
  module load python/3.10.19
  build cryotransformer "torch==1.13.1" "torchvision==0.14.1" "numpy<1.24" "pandas<2" "opencv-python-headless<4.9" \
    "mrcfile==1.4.3" "matplotlib<3.8" "scipy<1.12" "pycocotools" "pillow<10" "packaging" "tqdm"
  build cryosegnet "torch==2.0.1" "torchvision==0.15.2" "numpy<1.25" "pandas==2.0.3" "opencv-python-headless<4.9" \
    "mrcfile==1.4.3" "matplotlib<3.8" "scipy<1.12" "segment-anything==1.0" "tqdm" "pyyaml"
fi
if [[ "$WHAT" == weights || "$WHAT" == all ]]; then
  fetch cryotransformer https://calla.rnet.missouri.edu/CryoTransformer/pretrained_model.tar.gz
  fetch cryosegnet https://calla.rnet.missouri.edu/CryoSegNet/pretrained_models.tar.gz
fi
