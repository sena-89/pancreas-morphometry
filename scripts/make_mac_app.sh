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
  <key>LSMinimumSystemVersion</key><string>11.0</string>
  <key>NSHighResolutionCapable</key><true/>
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
  if ! cmp -s requirements.txt "\$ENV/installed.txt" || ! "\$ENV/bin/python" -c "import webview" 2>/dev/null; then
    osascript -e 'display notification "Installing the requirements (first start only)…" with title "Pancreas Morphometry"'
    "\$ENV/bin/python" -m pip install -r requirements.txt pywebview && cp requirements.txt "\$ENV/installed.txt"
  fi
  exec "\$ENV/bin/python" desktop.py
} >> "\$LOG" 2>&1 || osascript -e 'display alert "Pancreas Morphometry could not start" message "See ~/Library/Logs/pancreas-morphometry.log"'
EOF
chmod +x "$APP/Contents/MacOS/launch"
echo "Created: $APP"
