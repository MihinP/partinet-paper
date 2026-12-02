#!/bin/bash
# Download pretrained crYOLO / JANNI weights into compute_ablation/models/.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=/dev/null
source "$ROOT/config.env"
mkdir -p "$ABLATION_ROOT/models"
cd "$ABLATION_ROOT/models"

fetch() {
  local dest="$1"
  shift
  if [[ -s "$dest" ]]; then
    echo "already present: $dest ($(du -h "$dest" | awk '{print $1}'))"
    return 0
  fi
  local url
  for url in "$@"; do
    echo "GET $url -> $dest"
    if curl -fL --retry 5 --retry-delay 5 -o "$dest.part" "$url"; then
      mv "$dest.part" "$dest"
      echo "ok $dest"
      return 0
    fi
    rm -f "$dest.part"
  done
  echo "FAILED to download $dest" >&2
  return 1
}

fetch gmodel_janni_20190703.h5 \
  https://github.com/MPI-Dortmund/sphire-janni/raw/master/janni_general_models/gmodel_janni_20190703.h5

fetch gmodel_phosnet_202005_N63_c17.h5 \
  https://ftp3.gwdg.de/pub/misc/sphire/crYOLO-GENERAL-MODELS/gmodel_phosnet_202005_N63_c17.h5 \
  https://owncloud.gwdg.de/index.php/s/AdVdYdcCg4XaNRw/download

fetch gmodel_phosnet_202005_nn_N63_c17.h5 \
  https://ftp3.gwdg.de/pub/misc/sphire/crYOLO-GENERAL-MODELS/gmodel_phosnet_202005_nn_N63_c17.h5 \
  https://owncloud.gwdg.de/index.php/s/RVEnx1t0t7DTbgA/download

ls -lh "$ABLATION_ROOT/models"
echo "download_models done"
