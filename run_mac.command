#!/bin/bash
# Double-click to start. The first start needs internet access to install the requirements.
# They are installed in the home folder, because external drives can need far more space for many small files.
cd "$(dirname "$0")" || exit 1
ENV="$HOME/.pancreas-morphometry"
[ -x .venv/bin/python ] && ENV="$PWD/.venv"   # use an environment already in this folder
[ -x "$ENV/bin/python" ] || python3 -m venv "$ENV" || { echo "Please install Python 3.10 or later from python.org"; read -r; exit 1; }
if ! cmp -s requirements.txt "$ENV/installed.txt"; then
  echo "Installing the requirements. This is needed only once and can take a few minutes..."
  "$ENV/bin/python" -m pip install -r requirements.txt && cp requirements.txt "$ENV/installed.txt" || { echo "Installation failed. Please check the internet connection."; read -r; exit 1; }
fi
echo "Starting. The interface opens in your browser. Close this window to stop it."
"$ENV/bin/python" -m streamlit run app.py
