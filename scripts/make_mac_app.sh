#!/bin/bash
# Creates "Pancreas Morphometry.app" in this folder. Double-click it to open the tool in its own window.
# The app runs the code in this folder, so keep the folder where it is (or run this script again after moving it).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="$ROOT/Pancreas Morphometry.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
cat > "$APP/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Pancreas Morphometry</string>
  <key>CFBundleDisplayName</key><string>Pancreas Morphometry</string>
  <key>CFBundleIdentifier</key><string>org.research.pancreas-morphometry</string>
  <key>CFBundleVersion</key><string>0.1</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleExecutable</key><string>launch</string>
  <key>CFBundleIconFile</key><string>icon</string>
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSAppTransportSecurity</key><dict>
    <key>NSAllowsLocalNetworking</key><true/>
  </dict>
</dict></plist>
EOF
cat > "$APP/Contents/MacOS/launch" <<EOF
#!/bin/bash
# Uses the same environment as run_mac.command; installs the requirements on first start.
cd "$ROOT" || exit 1
ENV="\$HOME/.pancreas-morphometry"
[ -x .venv/bin/python ] && ENV="\$PWD/.venv"
LOG="\$HOME/Library/Logs/pancreas-morphometry.log"
{
  [ -x "\$ENV/bin/python" ] || /usr/bin/env python3 -m venv "\$ENV"
  # install only if something is missing (macOS may not let the app write to an external drive)
  if ! "\$ENV/bin/python" -c "import streamlit, webview, nibabel, skimage, scipy, pandas, matplotlib" 2>/dev/null; then
    osascript -e 'display notification "Installing the requirements (first start only)…" with title "Pancreas Morphometry"'
    "\$ENV/bin/python" -m pip install -r requirements.txt pywebview
  fi
  exec "\$ENV/bin/python" desktop.py
} >> "\$LOG" 2>&1 || osascript -e 'display alert "Pancreas Morphometry could not start" message "See ~/Library/Logs/pancreas-morphometry.log"'
EOF
chmod +x "$APP/Contents/MacOS/launch"
# application icon from assets/icon.png
if [ -f "$ROOT/assets/icon.png" ]; then
  SET="$(mktemp -d)/icon.iconset"; mkdir -p "$SET"
  for n in 16 32 128 256 512; do
    sips -z $n $n "$ROOT/assets/icon.png" --out "$SET/icon_${n}x${n}.png" >/dev/null
    sips -z $((n*2)) $((n*2)) "$ROOT/assets/icon.png" --out "$SET/icon_${n}x${n}@2x.png" >/dev/null
  done
  iconutil -c icns "$SET" -o "$APP/Contents/Resources/icon.icns"
fi
echo "Created: $APP"
