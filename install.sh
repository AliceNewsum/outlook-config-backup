#!/bin/bash

###########################################
# Mail Backup Tool - Installer
# 
# Installs the app and icon to /Applications
# Repo: https://github.com/AliceNewsum/outlook-config-backup
###########################################

set -e

clear
echo "========================================"
echo "   Mail Backup Tool - Installer"
echo "========================================"
echo ""

SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
APP_DIR="/Applications/Mail Backup Tool.app"
LAUNCHER="/Applications/Mail Backup Tool.command"

# Check if Python script exists
if [ ! -f "$SCRIPT_DIR/mail_backup_app.py" ]; then
    echo "❌ Error: mail_backup_app.py not found"
    echo "   Make sure you're running this from the repo directory."
    exit 1
fi

echo "📦 Installing Mail Backup Tool..."
echo ""

# Create app structure
echo "→ Creating app bundle..."
mkdir -p "$APP_DIR/Contents/Resources"

# Copy Python script
echo "→ Copying files..."
cp "$SCRIPT_DIR/mail_backup_app.py" "$APP_DIR/Contents/Resources/"

# Create launcher
echo "→ Creating launcher..."
cat > "$LAUNCHER" << 'EOF'
#!/bin/bash
/usr/bin/python3 "/Applications/Mail Backup Tool.app/Contents/Resources/mail_backup_app.py" firefox
EOF
chmod +x "$LAUNCHER"

# Remove quarantine if present
xattr -cr "$APP_DIR" 2>/dev/null || true
xattr -cr "$LAUNCHER" 2>/dev/null || true

# Install icon if PNG exists
if [ -f "$SCRIPT_DIR/icon_1024.png" ]; then
    echo "→ Installing icon..."
    
    ICONSET_DIR="$SCRIPT_DIR/.iconset_temp"
    ICNS_FILE="$APP_DIR/Contents/Resources/AppIcon.icns"
    
    # Create iconset directory
    rm -rf "$ICONSET_DIR"
    mkdir -p "$ICONSET_DIR"
    
    # Generate all required sizes
    sips -z 16 16     "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_16x16.png" > /dev/null 2>&1
    sips -z 32 32     "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_16x16@2x.png" > /dev/null 2>&1
    sips -z 32 32     "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_32x32.png" > /dev/null 2>&1
    sips -z 64 64     "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_32x32@2x.png" > /dev/null 2>&1
    sips -z 128 128   "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_128x128.png" > /dev/null 2>&1
    sips -z 256 256   "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_128x128@2x.png" > /dev/null 2>&1
    sips -z 256 256   "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_256x256.png" > /dev/null 2>&1
    sips -z 512 512   "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_256x256@2x.png" > /dev/null 2>&1
    sips -z 512 512   "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_512x512.png" > /dev/null 2>&1
    sips -z 1024 1024 "$SCRIPT_DIR/icon_1024.png" --out "$ICONSET_DIR/icon_512x512@2x.png" > /dev/null 2>&1
    
    # Convert to icns (rename temp folder to .iconset for iconutil)
    mv "$ICONSET_DIR" "$SCRIPT_DIR/MailBackupTool.iconset"
    iconutil -c icns "$SCRIPT_DIR/MailBackupTool.iconset" -o "$ICNS_FILE" 2>/dev/null
    
    # Clean up
    rm -rf "$SCRIPT_DIR/MailBackupTool.iconset"
    
    # Create Info.plist with icon reference
    cat > "$APP_DIR/Contents/Info.plist" << 'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>Mail Backup Tool</string>
    <key>CFBundleDisplayName</key>
    <string>Mail Backup Tool</string>
    <key>CFBundleIdentifier</key>
    <string>com.mailbackup.tool</string>
    <key>CFBundleVersion</key>
    <string>5.2.0</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
</dict>
</plist>
PLIST
    
    # Clear icon cache
    sudo rm -rf /Library/Caches/com.apple.iconservices.store 2>/dev/null || true
    killall Finder 2>/dev/null || true
    
    echo "   ✅ Icon installed"
else
    echo "→ No icon found (icon_1024.png) - skipping"
fi

echo ""
echo "========================================"
echo "   ✅ Installation Complete!"
echo "========================================"
echo ""
echo "To run the app:"
echo "  Double-click 'Mail Backup Tool.command' in Applications"
echo ""
echo "Or from Terminal:"
echo "  /Applications/Mail\\ Backup\\ Tool.command"
echo ""

# Ask to launch
read -p "Launch now? (y/n): " LAUNCH
if [ "$LAUNCH" == "y" ] || [ "$LAUNCH" == "Y" ]; then
    echo ""
    echo "🚀 Launching..."
    "$LAUNCHER"
fi
