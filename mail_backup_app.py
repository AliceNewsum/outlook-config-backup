#!/usr/bin/env python3
"""
Mail Backup Tool
Backup and restore Outlook and Proton Mail Bridge configurations on macOS.

Repository: https://github.com/YOUR_USERNAME/mail-backup-tool
License: MIT
"""

import os
import shutil
import datetime
import sys
import glob
import webbrowser
import threading
import json
import logging
import socket
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
import subprocess

__version__ = "5.2.0"

PORT = 8765
HOME = Path.home()
HOSTNAME = socket.gethostname().replace('.local', '')

# Backup locations
ICLOUD_PATH = HOME / "Library/Mobile Documents/com~apple~CloudDocs"
DESKTOP_PATH = HOME / "Desktop"

# Log file
LOG_FILE = HOME / "Desktop" / "MailBackupTool.log"
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Status tracking
status_log = []
current_progress = {"files": 0, "mb": 0, "current_file": "", "done": False}


def log(message):
    status_log.append(message)
    logger.info(message)


def clear_log():
    global status_log, current_progress
    status_log = []
    current_progress = {"files": 0, "mb": 0, "current_file": "", "done": False}
    logger.info("=" * 50)
    logger.info("NEW OPERATION STARTED")
    logger.info("=" * 50)


def get_size_mb(path):
    """Get size in MB."""
    try:
        if path.is_file():
            return path.stat().st_size / (1024 * 1024)
        total = sum(f.stat().st_size for f in path.rglob('*') if f.is_file())
        return total / (1024 * 1024)
    except Exception as e:
        logger.error(f"Error getting size of {path}: {e}")
        return 0


def copy_with_progress(src, dst, description):
    """Copy a folder with progress tracking."""
    global current_progress
    
    logger.info(f"Starting copy: {src} -> {dst}")
    
    if not src.exists():
        log(f"   ⚠️ Not found - skipping")
        logger.warning(f"Source not found: {src}")
        return False
    
    dst.parent.mkdir(parents=True, exist_ok=True)
    
    logger.info("Counting files...")
    all_files = list(src.rglob('*'))
    file_list = [f for f in all_files if f.is_file()]
    total_files = len(file_list)
    
    log(f"   📂 Found {total_files} files...")
    logger.info(f"Found {total_files} files to copy")
    
    copied_files = 0
    copied_mb = 0
    last_log_time = datetime.datetime.now()
    
    for item in all_files:
        try:
            rel_path = item.relative_to(src)
            dest_path = dst / rel_path
            
            if item.is_dir():
                dest_path.mkdir(parents=True, exist_ok=True)
            else:
                dest_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest_path)
                
                copied_files += 1
                file_mb = item.stat().st_size / (1024 * 1024)
                copied_mb += file_mb
                
                current_progress["files"] = copied_files
                current_progress["mb"] = copied_mb
                current_progress["current_file"] = str(rel_path)[-50:]
                
                now = datetime.datetime.now()
                if copied_files % 50 == 0 or (now - last_log_time).seconds >= 2:
                    log(f"   📄 {copied_files}/{total_files} files ({copied_mb:.1f} MB)")
                    logger.info(f"Progress: {copied_files}/{total_files} files ({copied_mb:.1f} MB)")
                    last_log_time = now
                    
        except Exception as e:
            logger.error(f"Error copying {item}: {e}")
    
    log(f"   ✅ {description}: {copied_files} files ({copied_mb:.1f} MB)")
    logger.info(f"Completed {description}: {copied_files} files ({copied_mb:.1f} MB)")
    return True


def copy_files_with_progress(src_dir, pattern, dst_dir, description):
    """Copy matching files with progress."""
    global current_progress
    
    logger.info(f"Copying files matching {pattern} from {src_dir}")
    
    if not src_dir.exists():
        log(f"   ⚠️ Not found - skipping")
        return False
    
    files = glob.glob(str(src_dir / pattern))
    if not files:
        log(f"   ⚠️ No files found")
        return False
    
    dst_dir.mkdir(parents=True, exist_ok=True)
    
    copied = 0
    for f in files:
        try:
            shutil.copy2(f, dst_dir)
            copied += 1
            current_progress["files"] += 1
            logger.info(f"Copied: {f}")
        except Exception as e:
            logger.error(f"Error copying {f}: {e}")
    
    log(f"   ✅ {description}: {copied} files")
    return True


def do_backup(backup_dir, options):
    """Perform backup with selected options."""
    global current_progress
    clear_log()
    
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    folder_name = f"MailBackup_{HOSTNAME}_{timestamp}"
    backup_path = Path(backup_dir) / folder_name
    
    logger.info(f"Backup started to: {backup_path}")
    logger.info(f"Hostname: {HOSTNAME}")
    logger.info(f"Options: {options}")
    
    try:
        log(f"📁 Creating backup: {folder_name}")
        log(f"💻 Machine: {HOSTNAME}")
        backup_path.mkdir(parents=True, exist_ok=True)
        
        # 1. Proton Mail Bridge
        if options.get("proton"):
            log("")
            log("🔵 Proton Mail Bridge...")
            src = HOME / "Library/Application Support/protonmail/bridge-v3"
            copy_with_progress(src, backup_path / "proton_bridge", "Proton Bridge")
        
        # 2. Outlook Preferences
        if options.get("outlook_prefs"):
            log("")
            log("🔵 Outlook Preferences...")
            copy_files_with_progress(
                HOME / "Library/Preferences",
                "com.microsoft.Outlook*",
                backup_path / "outlook_prefs",
                "Outlook Preferences"
            )
        
        # 3. Outlook Account Settings (small files only)
        if options.get("outlook_accounts"):
            log("")
            log("🔵 Outlook Account Settings...")
            profile_path = HOME / "Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles"
            
            if profile_path.exists():
                dst = backup_path / "outlook_accounts"
                dst.mkdir(parents=True, exist_ok=True)
                
                copied = 0
                total_mb = 0
                
                logger.info(f"Scanning profiles in {profile_path}")
                
                for profile_dir in profile_path.iterdir():
                    if profile_dir.is_dir():
                        logger.info(f"Processing profile: {profile_dir.name}")
                        profile_dst = dst / profile_dir.name
                        profile_dst.mkdir(parents=True, exist_ok=True)
                        
                        for item in profile_dir.iterdir():
                            try:
                                if item.is_file():
                                    size_mb = item.stat().st_size / (1024 * 1024)
                                    if size_mb > 10:
                                        logger.info(f"Skipping large file ({size_mb:.1f} MB): {item.name}")
                                        continue
                                    
                                    shutil.copy2(item, profile_dst)
                                    copied += 1
                                    total_mb += size_mb
                                    current_progress["files"] = copied
                                    current_progress["mb"] = total_mb
                                    
                                elif item.is_dir() and item.name not in ['Data', 'Container', 'Attachments', 'Caches']:
                                    dir_size = get_size_mb(item)
                                    if dir_size < 50:
                                        shutil.copytree(item, profile_dst / item.name)
                                        file_count = len(list(item.rglob('*')))
                                        copied += file_count
                                        total_mb += dir_size
                            except Exception as e:
                                logger.error(f"Error processing {item}: {e}")
                
                log(f"   ✅ Outlook Account Settings: {copied} files ({total_mb:.1f} MB)")
            else:
                log("   ⚠️ Outlook profiles not found")
        
        # 4. Outlook Email Data (full backup - large!)
        if options.get("outlook_emails"):
            log("")
            log("🔵 Outlook Email Data (this may take a while)...")
            src = HOME / "Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles"
            
            if src.exists():
                total_size = get_size_mb(src)
                log(f"   📊 Total size: {total_size:.1f} MB")
                copy_with_progress(src, backup_path / "outlook_full_profiles", "Outlook Full Data")
            else:
                log("   ⚠️ Outlook profiles not found")
        
        # Create README in backup
        readme = f"""Mail Configuration Backup
========================================
Machine:  {HOSTNAME}
Created:  {datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

What's included:
{chr(10).join([f"  - {k}" for k, v in options.items() if v])}

To restore:
1. Copy this folder to the target Mac
2. Run Mail Backup Tool
3. Click Restore and select this folder
4. Re-enter passwords when prompted
"""
        (backup_path / "README.txt").write_text(readme)
        
        # Save metadata
        metadata = {
            "hostname": HOSTNAME,
            "timestamp": timestamp,
            "options": options,
            "version": __version__
        }
        with open(backup_path / "backup_info.json", "w") as f:
            json.dump(metadata, f, indent=2)
        
        log("")
        log("=" * 45)
        log("✅ BACKUP COMPLETE!")
        log(f"💻 Machine: {HOSTNAME}")
        log(f"📁 Saved to: {backup_path}")
        log(f"📊 Total: {current_progress['files']} files, {current_progress['mb']:.1f} MB")
        
        logger.info(f"BACKUP COMPLETE: {current_progress['files']} files, {current_progress['mb']:.1f} MB")
        
        current_progress["done"] = True
        return {"success": True, "path": str(backup_path)}
        
    except Exception as e:
        log(f"❌ Error: {e}")
        logger.exception(f"Backup failed with error: {e}")
        current_progress["done"] = True
        return {"success": False, "error": str(e)}


def do_restore(backup_dir, options):
    """Perform restore with selected options."""
    global current_progress
    clear_log()
    backup_path = Path(backup_dir)
    
    # Try to read backup info
    info_file = backup_path / "backup_info.json"
    source_hostname = "Unknown"
    if info_file.exists():
        try:
            with open(info_file) as f:
                info = json.load(f)
                source_hostname = info.get("hostname", "Unknown")
        except:
            pass
    
    logger.info(f"Restore started from: {backup_path}")
    logger.info(f"Source machine: {source_hostname}")
    logger.info(f"Options: {options}")
    
    try:
        log("📥 Starting restore...")
        log(f"📂 From backup: {backup_path.name}")
        log(f"💻 Source machine: {source_hostname}")
        
        # 1. Proton Mail Bridge
        if options.get("proton"):
            log("")
            log("🔵 Restoring Proton Mail Bridge...")
            src = backup_path / "proton_bridge"
            dst = HOME / "Library/Application Support/protonmail/bridge-v3"
            
            if src.exists():
                if dst.exists():
                    logger.info(f"Removing existing: {dst}")
                    shutil.rmtree(dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                copy_with_progress(src, dst, "Proton Bridge")
            else:
                log("   ⚠️ Not in backup")
        
        # 2. Outlook Preferences
        if options.get("outlook_prefs"):
            log("")
            log("🔵 Restoring Outlook Preferences...")
            src = backup_path / "outlook_prefs"
            dst = HOME / "Library/Preferences"
            
            if src.exists():
                for f in src.iterdir():
                    if f.is_file():
                        shutil.copy2(f, dst)
                        current_progress["files"] += 1
                        logger.info(f"Restored: {f.name}")
                log(f"   ✅ Restored preferences")
            else:
                log("   ⚠️ Not in backup")
        
        # 3. Outlook Account Settings
        if options.get("outlook_accounts"):
            log("")
            log("🔵 Restoring Outlook Account Settings...")
            src = backup_path / "outlook_accounts"
            dst = HOME / "Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles"
            
            if src.exists():
                dst.mkdir(parents=True, exist_ok=True)
                copy_with_progress(src, dst, "Outlook Settings")
            else:
                log("   ⚠️ Not in backup")
        
        # 4. Outlook Full Data
        if options.get("outlook_emails"):
            log("")
            log("🔵 Restoring Outlook Email Data...")
            src = backup_path / "outlook_full_profiles"
            dst = HOME / "Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles"
            
            if src.exists():
                if dst.exists():
                    shutil.rmtree(dst)
                dst.parent.mkdir(parents=True, exist_ok=True)
                copy_with_progress(src, dst, "Outlook Full Data")
            else:
                log("   ⚠️ Not in backup")
        
        log("")
        log("=" * 45)
        log("✅ RESTORE COMPLETE!")
        log("")
        log("Next steps:")
        log("1. Open Proton Mail Bridge - sign in if prompted")
        log("2. Open Outlook - re-enter password if prompted")
        log("3. Wait for emails to sync from server")
        
        logger.info("RESTORE COMPLETE")
        
        current_progress["done"] = True
        return {"success": True}
        
    except Exception as e:
        log(f"❌ Error: {e}")
        logger.exception(f"Restore failed with error: {e}")
        current_progress["done"] = True
        return {"success": False, "error": str(e)}


def open_in_browser(browser, url):
    """Open URL in specified browser."""
    browser_apps = {
        "firefox": "Firefox",
        "chrome": "Google Chrome", 
        "safari": "Safari"
    }
    
    app_name = browser_apps.get(browser, "Firefox")
    logger.info(f"Opening {url} in {app_name}")
    
    try:
        subprocess.run(["open", "-a", app_name, url], check=True)
    except Exception as e:
        logger.error(f"Failed to open {app_name}: {e}")
        webbrowser.open(url)


def get_html_page():
    """Generate HTML page with current hostname."""
    return f"""
<!DOCTYPE html>
<html>
<head>
    <title>Mail Backup Tool</title>
    <meta charset="UTF-8">
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            max-width: 650px;
            margin: 0 auto;
            padding: 30px 20px;
            background: #f5f5f7;
            color: #1d1d1f;
        }}
        h1 {{ font-size: 28px; font-weight: 600; text-align: center; margin-bottom: 5px; }}
        .subtitle {{ text-align: center; color: #86868b; margin-bottom: 20px; font-size: 14px; }}
        .machine-name {{
            text-align: center;
            background: #e8f4fd;
            border: 1px solid #007aff;
            border-radius: 8px;
            padding: 8px 14px;
            margin-bottom: 15px;
            font-size: 14px;
            color: #007aff;
        }}
        .warning {{
            background: #fff3cd;
            border: 1px solid #ffc107;
            border-radius: 8px;
            padding: 10px 14px;
            margin-bottom: 15px;
            text-align: center;
            font-size: 14px;
        }}
        .log-notice {{
            background: #d1ecf1;
            border: 1px solid #17a2b8;
            border-radius: 8px;
            padding: 8px 14px;
            margin-bottom: 20px;
            text-align: center;
            font-size: 12px;
        }}
        .log-notice code {{ background: #fff; padding: 2px 6px; border-radius: 4px; }}
        .section {{
            background: white;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.1);
        }}
        .section h3 {{ margin: 0 0 15px 0; font-size: 16px; }}
        .checkbox-group {{ margin: 10px 0; }}
        .checkbox-group label {{
            display: flex;
            align-items: flex-start;
            cursor: pointer;
            padding: 8px 0;
        }}
        .checkbox-group input[type="checkbox"] {{
            margin-right: 12px;
            margin-top: 3px;
            width: 18px;
            height: 18px;
        }}
        .checkbox-info {{ display: flex; flex-direction: column; }}
        .checkbox-title {{ font-weight: 500; }}
        .checkbox-desc {{ font-size: 12px; color: #86868b; margin-top: 2px; }}
        .size-info {{ font-size: 11px; color: #007aff; margin-top: 2px; font-weight: 500; }}
        .buttons {{ display: flex; gap: 12px; justify-content: center; margin: 20px 0; }}
        button {{
            font-size: 16px;
            padding: 12px 32px;
            border: none;
            border-radius: 10px;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.2s;
        }}
        button:hover {{ transform: scale(1.02); }}
        button:disabled {{ background: #ccc; cursor: not-allowed; transform: none; }}
        .backup-btn {{ background: #007aff; color: white; }}
        .restore-btn {{ background: #34c759; color: white; }}
        .log-container {{
            background: #1d1d1f;
            border-radius: 10px;
            padding: 15px;
            min-height: 200px;
            max-height: 300px;
            overflow-y: auto;
        }}
        .log {{
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 12px;
            color: #fff;
            white-space: pre-wrap;
            margin: 0;
        }}
        .progress-text {{
            font-size: 12px;
            color: #34c759;
            margin-bottom: 10px;
            font-weight: 500;
        }}
        .location-buttons {{
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }}
        .location-btn {{
            flex: 1;
            padding: 12px;
            font-size: 14px;
            border-radius: 8px;
            border: 2px solid #ddd;
            background: white;
            cursor: pointer;
            transition: all 0.2s;
        }}
        .location-btn:hover {{ border-color: #007aff; }}
        .location-btn.selected {{ border-color: #007aff; background: #e8f4fd; }}
        .location-btn .icon {{ font-size: 24px; display: block; margin-bottom: 5px; }}
        .location-btn .label {{ font-weight: 500; }}
        .location-btn .path {{ font-size: 10px; color: #86868b; margin-top: 3px; }}
        .icloud-unavailable {{ opacity: 0.5; cursor: not-allowed; }}
        .folder-row {{
            display: flex;
            gap: 10px;
            margin-bottom: 15px;
        }}
        .folder-row input {{
            flex: 1;
            padding: 10px;
            border: 1px solid #ddd;
            border-radius: 8px;
            font-size: 14px;
        }}
        .browse-btn {{ background: #5856d6; color: white; padding: 10px 16px; font-size: 14px; }}
        .action-buttons {{ display: flex; gap: 10px; justify-content: center; }}
        .start-btn {{ background: #34c759; color: white; }}
        .cancel-btn {{ background: #ff3b30; color: white; }}
        .quit-btn {{
            display: block;
            margin: 15px auto 0;
            background: #8e8e93;
            color: white;
            font-size: 13px;
            padding: 8px 20px;
        }}
        .hidden {{ display: none; }}
        .spinner {{
            display: inline-block;
            width: 16px;
            height: 16px;
            border: 2px solid #fff;
            border-top-color: transparent;
            border-radius: 50%;
            animation: spin 1s linear infinite;
            margin-right: 8px;
            vertical-align: middle;
        }}
        @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    </style>
</head>
<body>
    <h1>📬 Mail Backup Tool</h1>
    <p class="subtitle">v{__version__} - Backup & Restore Outlook + Proton Mail Bridge</p>
    
    <div class="machine-name">💻 This Mac: <strong>{HOSTNAME}</strong></div>
    
    <div class="warning">⚠️ Close Outlook and Proton Mail Bridge before proceeding</div>
    
    <div class="log-notice">📝 Log: <code>~/Desktop/MailBackupTool.log</code></div>
    
    <div class="section" id="optionsSection">
        <h3>What to include:</h3>
        
        <div class="checkbox-group">
            <label>
                <input type="checkbox" id="opt_proton" checked>
                <div class="checkbox-info">
                    <span class="checkbox-title">Proton Mail Bridge</span>
                    <span class="checkbox-desc">Account settings and configuration</span>
                    <span class="size-info" id="size_proton">Checking...</span>
                </div>
            </label>
        </div>
        
        <div class="checkbox-group">
            <label>
                <input type="checkbox" id="opt_outlook_prefs" checked>
                <div class="checkbox-info">
                    <span class="checkbox-title">Outlook Preferences</span>
                    <span class="checkbox-desc">App settings and preferences</span>
                    <span class="size-info" id="size_prefs">Checking...</span>
                </div>
            </label>
        </div>
        
        <div class="checkbox-group">
            <label>
                <input type="checkbox" id="opt_outlook_accounts" checked>
                <div class="checkbox-info">
                    <span class="checkbox-title">Outlook Account Settings</span>
                    <span class="checkbox-desc">Account config only (emails sync from server)</span>
                    <span class="size-info">Recommended ✓</span>
                </div>
            </label>
        </div>
        
        <div class="checkbox-group">
            <label>
                <input type="checkbox" id="opt_outlook_emails">
                <div class="checkbox-info">
                    <span class="checkbox-title">Outlook Email Data</span>
                    <span class="checkbox-desc">Full email database (usually not needed)</span>
                    <span class="size-info" id="size_emails" style="color: #ff9500;">Checking...</span>
                </div>
            </label>
        </div>
    </div>
    
    <div class="buttons" id="mainButtons">
        <button class="backup-btn" onclick="showBackupForm()">📦 Backup</button>
        <button class="restore-btn" onclick="showRestoreForm()">📥 Restore</button>
    </div>
    
    <div class="section hidden" id="backupForm">
        <h3>Save backup to:</h3>
        
        <div class="location-buttons">
            <button class="location-btn selected" id="btn_desktop" onclick="selectLocation('desktop')">
                <span class="icon">🖥️</span>
                <span class="label">Desktop</span>
                <span class="path">~/Desktop</span>
            </button>
            <button class="location-btn" id="btn_icloud" onclick="selectLocation('icloud')">
                <span class="icon">☁️</span>
                <span class="label">iCloud Drive</span>
                <span class="path" id="icloud_status">Checking...</span>
            </button>
            <button class="location-btn" id="btn_custom" onclick="selectLocation('custom')">
                <span class="icon">📁</span>
                <span class="label">Other...</span>
                <span class="path">Choose folder</span>
            </button>
        </div>
        
        <div class="folder-row hidden" id="customPathRow">
            <input type="text" id="customPath" placeholder="Enter path or click Browse">
            <button class="browse-btn" onclick="browseFolder()">Browse</button>
        </div>
        
        <div class="action-buttons">
            <button class="start-btn" onclick="startBackup()">Start Backup</button>
            <button class="cancel-btn" onclick="hideForm()">Cancel</button>
        </div>
    </div>
    
    <div class="section hidden" id="restoreForm">
        <h3>Select backup folder:</h3>
        <div class="folder-row">
            <input type="text" id="restorePath" placeholder="~/Desktop/MailBackup_MacName_2025-...">
            <button class="browse-btn" onclick="browseRestoreFolder()">Browse</button>
        </div>
        <div class="action-buttons">
            <button class="start-btn" onclick="startRestore()">Start Restore</button>
            <button class="cancel-btn" onclick="hideForm()">Cancel</button>
        </div>
    </div>
    
    <div class="log-container">
        <div class="progress-text" id="progressText"></div>
        <pre class="log" id="logArea">Ready. Select options and click Backup or Restore.

Backups will be named: MailBackup_{HOSTNAME}_[date]</pre>
    </div>
    
    <button class="quit-btn" onclick="quitApp()">Quit</button>

<script>
    let polling = false;
    let selectedLocation = 'desktop';
    let icloudAvailable = false;
    
    fetch('/sizes').then(r => r.json()).then(data => {{
        document.getElementById('size_proton').textContent = data.proton;
        document.getElementById('size_prefs').textContent = data.prefs;
        document.getElementById('size_emails').textContent = data.emails;
    }});
    
    fetch('/check_icloud').then(r => r.json()).then(data => {{
        icloudAvailable = data.available;
        const btn = document.getElementById('btn_icloud');
        const status = document.getElementById('icloud_status');
        if (icloudAvailable) {{
            status.textContent = 'Available ✓';
        }} else {{
            status.textContent = 'Not available';
            btn.classList.add('icloud-unavailable');
        }}
    }});
    
    function getOptions() {{
        return {{
            proton: document.getElementById('opt_proton').checked,
            outlook_prefs: document.getElementById('opt_outlook_prefs').checked,
            outlook_accounts: document.getElementById('opt_outlook_accounts').checked,
            outlook_emails: document.getElementById('opt_outlook_emails').checked
        }};
    }}
    
    function selectLocation(loc) {{
        if (loc === 'icloud' && !icloudAvailable) return;
        selectedLocation = loc;
        document.querySelectorAll('.location-btn').forEach(b => b.classList.remove('selected'));
        document.getElementById('btn_' + loc).classList.add('selected');
        const customRow = document.getElementById('customPathRow');
        if (loc === 'custom') {{
            customRow.classList.remove('hidden');
        }} else {{
            customRow.classList.add('hidden');
        }}
    }}
    
    function showBackupForm() {{
        document.getElementById('backupForm').classList.remove('hidden');
        document.getElementById('restoreForm').classList.add('hidden');
        document.getElementById('mainButtons').classList.add('hidden');
    }}
    
    function showRestoreForm() {{
        document.getElementById('restoreForm').classList.remove('hidden');
        document.getElementById('backupForm').classList.add('hidden');
        document.getElementById('mainButtons').classList.add('hidden');
    }}
    
    function hideForm() {{
        document.getElementById('backupForm').classList.add('hidden');
        document.getElementById('restoreForm').classList.add('hidden');
        document.getElementById('mainButtons').classList.remove('hidden');
    }}
    
    function browseFolder() {{
        fetch('/browse').then(r => r.json()).then(data => {{
            if (data.path) document.getElementById('customPath').value = data.path;
        }});
    }}
    
    function browseRestoreFolder() {{
        fetch('/browse').then(r => r.json()).then(data => {{
            if (data.path) document.getElementById('restorePath').value = data.path;
        }});
    }}
    
    function getBackupPath() {{
        if (selectedLocation === 'desktop') return '~/Desktop';
        if (selectedLocation === 'icloud') return '~/Library/Mobile Documents/com~apple~CloudDocs';
        return document.getElementById('customPath').value;
    }}
    
    function startBackup() {{
        const path = getBackupPath();
        if (!path) return alert('Please select or enter a backup location');
        const options = getOptions();
        if (!Object.values(options).some(v => v)) return alert('Please select at least one item to backup');
        
        hideForm();
        document.getElementById('optionsSection').classList.add('hidden');
        document.getElementById('logArea').textContent = 'Starting backup...';
        document.getElementById('progressText').innerHTML = '<span class="spinner"></span> Working...';
        polling = true;
        pollStatus();
        
        fetch('/backup', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{path: path, options: options}})
        }});
    }}
    
    function startRestore() {{
        const path = document.getElementById('restorePath').value;
        if (!path) return alert('Please enter the backup folder path');
        if (!confirm('This will replace your current mail configurations. Continue?')) return;
        
        const options = getOptions();
        hideForm();
        document.getElementById('optionsSection').classList.add('hidden');
        document.getElementById('logArea').textContent = 'Starting restore...';
        document.getElementById('progressText').innerHTML = '<span class="spinner"></span> Working...';
        polling = true;
        pollStatus();
        
        fetch('/restore', {{
            method: 'POST',
            headers: {{'Content-Type': 'application/json'}},
            body: JSON.stringify({{path: path, options: options}})
        }});
    }}
    
    function pollStatus() {{
        fetch('/status').then(r => r.json()).then(data => {{
            document.getElementById('logArea').textContent = data.log || 'Working...';
            document.getElementById('logArea').scrollTop = document.getElementById('logArea').scrollHeight;
            const pText = `<span class="spinner"></span> ${{data.files}} files (${{data.mb.toFixed(1)}} MB)`;
            document.getElementById('progressText').innerHTML = data.done ? '' : pText;
            
            if (data.done) {{
                polling = false;
                document.getElementById('optionsSection').classList.remove('hidden');
                document.getElementById('mainButtons').classList.remove('hidden');
            }} else if (polling) {{
                setTimeout(pollStatus, 500);
            }}
        }}).catch(err => {{
            if (polling) setTimeout(pollStatus, 1000);
        }});
    }}
    
    function quitApp() {{
        fetch('/quit').then(() => {{
            document.body.innerHTML = '<h1 style="text-align:center;margin-top:100px;">✅ You can close this tab</h1>';
        }});
    }}
</script>
</body>
</html>
"""


class RequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html')
            self.end_headers()
            self.wfile.write(get_html_page().encode())
        
        elif self.path == '/status':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "log": "\n".join(status_log),
                "files": current_progress["files"],
                "mb": current_progress["mb"],
                "done": current_progress["done"]
            }).encode())
        
        elif self.path == '/sizes':
            proton = HOME / "Library/Application Support/protonmail/bridge-v3"
            outlook = HOME / "Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles"
            prefs = HOME / "Library/Preferences"
            
            proton_size = get_size_mb(proton) if proton.exists() else 0
            outlook_size = get_size_mb(outlook) if outlook.exists() else 0
            prefs_files = glob.glob(str(prefs / "com.microsoft.Outlook*"))
            prefs_size = sum(os.path.getsize(f) for f in prefs_files) / (1024*1024) if prefs_files else 0
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "proton": f"{proton_size:.1f} MB" if proton_size > 0 else "Not found",
                "prefs": f"{prefs_size:.2f} MB" if prefs_size > 0 else "Not found",
                "emails": f"⚠️ {outlook_size:.0f} MB" if outlook_size > 100 else f"{outlook_size:.1f} MB"
            }).encode())
        
        elif self.path == '/check_icloud':
            available = ICLOUD_PATH.exists()
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"available": available}).encode())
        
        elif self.path == '/browse':
            script = '''
            tell application "Finder" to activate
            set f to choose folder with prompt "Select folder"
            return POSIX path of f
            '''
            try:
                result = subprocess.run(['osascript', '-e', script], capture_output=True, text=True, timeout=120)
                path = result.stdout.strip()
            except:
                path = ""
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"path": path}).encode())
        
        elif self.path == '/quit':
            self.send_response(200)
            self.end_headers()
            logger.info("App quit by user")
            threading.Thread(target=lambda: os._exit(0)).start()
        
        else:
            self.send_response(404)
            self.end_headers()
    
    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode()
        data = json.loads(body) if body else {}
        
        if self.path == '/backup':
            path = os.path.expanduser(data.get('path', '').strip())
            options = data.get('options', {})
            threading.Thread(target=do_backup, args=(path, options)).start()
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"success":true}')
        
        elif self.path == '/restore':
            path = os.path.expanduser(data.get('path', '').strip())
            options = data.get('options', {})
            threading.Thread(target=do_restore, args=(path, options)).start()
            
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(b'{"success":true}')
        
        else:
            self.send_response(404)
            self.end_headers()


def main():
    if sys.platform != "darwin":
        print("This app is for macOS only.")
        sys.exit(1)
    
    browser = "firefox"
    if len(sys.argv) > 1 and sys.argv[1].lower() in ["firefox", "chrome", "safari"]:
        browser = sys.argv[1].lower()
    
    url = f"http://localhost:{PORT}"
    
    logger.info(f"Starting Mail Backup Tool v{__version__}")
    logger.info(f"Hostname: {HOSTNAME}")
    logger.info(f"URL: {url}")
    logger.info(f"Browser: {browser}")
    
    print(f"\n{'='*50}")
    print(f"Mail Backup Tool v{__version__}")
    print(f"{'='*50}")
    print(f"Machine: {HOSTNAME}")
    print(f"Browser: {browser.title()}")
    print(f"URL: {url}")
    print(f"Log: {LOG_FILE}")
    print(f"{'='*50}\n")
    
    open_in_browser(browser, url)
    
    server = HTTPServer(('localhost', PORT), RequestHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Server stopped")
        server.shutdown()


if __name__ == "__main__":
    main()
