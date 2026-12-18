#!/usr/bin/env bash
# Build the Manifold arithmetic used by the Cadrille replay (ADR-0059).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
: "${UV_PROJECT_ENVIRONMENT:?Set UV_PROJECT_ENVIRONMENT to the Cadrille replay environment}"

uv --version
c++ --version
cmake --version
ninja --version
uv sync --locked --no-install-package manifold3d

build_dir=$(mktemp -d)
trap 'rm -rf -- "$build_dir"' EXIT

# Manifold's Python binding needs Clipper2, including for 3D-only grading.
clipper_version=Clipper2_1.5.2
clipper_sha=61b60a8a668958dafcd39443f8e0973693425666161e3ca24227097617c4d288
clipper_archive="$build_dir/clipper.tar.gz"
clipper_source="$build_dir/Clipper2-$clipper_version"
curl --fail --silent --show-error --location \
  "https://codeload.github.com/AngusJohnson/Clipper2/tar.gz/refs/tags/$clipper_version" \
  --output "$clipper_archive"
printf '%s  %s\n' "$clipper_sha" "$clipper_archive" | sha256sum --check
tar --extract --gzip --directory "$build_dir" --file "$clipper_archive"

# Install the exact source archive listed in the root lock.
uv run --offline --no-sync python - > "$build_dir/manifold.txt" <<'PY'
import tomllib
from pathlib import Path

lock = tomllib.loads(Path("uv.lock").read_text(encoding="utf-8"))
source, = (package["sdist"] for package in lock["package"] if package["name"] == "manifold3d")
print(f"manifold3d @ {source['url']} --hash={source['hash']}")
PY
cat "$build_dir/manifold.txt"

# Replace the sdist's CMake argument list, which enables the TBB backend.
# The dependency guard uses Clipper2 while FetchContent uses CLIPPER2.
cmake_args=(
  -DMANIFOLD_PYBIND=ON
  -DMANIFOLD_CBIND=OFF
  -DMANIFOLD_TEST=OFF
  -DMANIFOLD_PAR=OFF
  -DMANIFOLD_DOWNLOADS=OFF
  -DMANIFOLD_STRICT=OFF
  -DBUILD_SHARED_LIBS=OFF
  -DCMAKE_CXX_FLAGS=-ffp-contract=off
  "-DFETCHCONTENT_SOURCE_DIR_CLIPPER2=$clipper_source"
  "-DFETCHCONTENT_SOURCE_DIR_Clipper2=$clipper_source"
)
printf -v cmake_settings '%s;' "${cmake_args[@]}"
uv pip install --python "$UV_PROJECT_ENVIRONMENT/bin/python" --reinstall-package manifold3d \
  --no-deps --require-hashes --build-constraints tools/cadrille-replay-build.txt \
  --config-setting "cmake.args=${cmake_settings%;}" --requirements "$build_dir/manifold.txt"
