#!/bin/bash
# Build and install KivEnt into the current Python environment.
# Set PYTHON to use another Python, such as PYTHON=python3.
# Set KIVY=2 or KIVY=3 to install that version of Kivy and build with it.
set -euo pipefail

PYTHON=${PYTHON:-python}
cd "$(dirname "${BASH_SOURCE[0]}")/.."

case ${KIVY:-} in
    "") ;;
    2) "$PYTHON" -m pip install "kivy>=2.3.1,<3" ;;
    # Kivy 3 isn't on PyPI yet, so this gets its development version.
    3) "$PYTHON" -m pip install --pre --only-binary kivy \
        --extra-index-url https://kivy.org/downloads/simple/ \
        "kivy>=3.0.0.dev0,<4" ;;
    *) echo "KIVY must be 2 or 3, not '$KIVY'" >&2; exit 1 ;;
esac

# Rebuild everything, even files that haven't changed.
export CYTHON_FORCE_REGEN=1

"$PYTHON" -m pip install "setuptools>=84.0.0" "wheel~=0.47.0" \
    -r requirements.txt

# Built in this environment instead of in isolation, so that KivEnt is compiled
# against the Kivy and the Cymunk that it will run with.
"$PYTHON" -m pip install --no-build-isolation ".[maps]"
