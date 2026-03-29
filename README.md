## TL;DR
git clone https://github.com/AliceNewsum/outlook-config-backup.git && cd outlook-config-backup && ./install.sh

# Mail Backup Tool

A simple macOS utility to backup and restore **Microsoft Outlook** and **Proton Mail Bridge** configurations.

Perfect for developers who regularly rebuild their machines or anyone migrating to a new Mac.

![Icon](icon_1024.png)

## Features

- ✅ **Backup Outlook account settings** (without the huge email database)
- ✅ **Backup Proton Mail Bridge** configuration
- ✅ **One-click iCloud Drive backup** option
- ✅ **Machine name in backups** — know which Mac it came from
- ✅ **Real-time progress** — see files and MB as they copy
- ✅ **Restore to any Mac** — just re-enter your passwords
- ✅ **Web-based UI** — works in Firefox, Chrome, or Safari
- ✅ **No dependencies** — uses only Python 3 (included on macOS)

## Why?

When you rebuild your Mac or migrate to a new one, you lose your mail client configurations. Your emails are safe on the server, but setting up accounts again is tedious.

This tool backs up just the **settings and account configurations** (not gigabytes of cached emails), so backup is fast and restore is painless.

## Installation

```bash
# Clone the repo
git clone https://github.com/AliceNewsum/outlook-config-backup.git
cd outlook-config-backup

# Run the installer (installs app + icon)
./install.sh
```

That's it! The installer:
- Creates the app bundle in `/Applications/`
- Creates a double-clickable launcher
- Installs the custom icon
- Clears the icon cache so Finder shows it immediately

## Usage

### Backup

1. **Close Outlook and Proton Mail Bridge**
2. Double-click `Mail Backup Tool.command` in Applications
3. Select what to include (keep defaults for fast backup)
4. Click **Backup** → choose Desktop or iCloud Drive
5. Done! Backup folder: `MailBackup_[MacName]_[Date]`

### Restore

1. Copy the backup folder to your new Mac
2. Install the tool (see above)
3. Double-click the launcher
4. Click **Restore** → select your backup folder
5. Open Outlook and Proton Bridge — re-enter passwords when prompted

## What Gets Backed Up

| Component | Description | Typical Size |
|-----------|-------------|--------------|
| Proton Mail Bridge | Account settings, certificates | ~400 MB |
| Outlook Preferences | App preferences | < 1 MB |
| Outlook Account Settings | Account config (no emails) | < 50 MB |
| Outlook Email Data | Full database (optional) | 1+ GB |

**Recommendation:** Skip "Outlook Email Data" — emails re-sync from the server anyway.

## Changing the Browser

By default, the UI opens in Firefox. To use Chrome or Safari:

```bash
# Edit the launcher
nano /Applications/Mail\ Backup\ Tool.command

# Change 'firefox' to 'chrome' or 'safari'
```

## Log File

If something seems stuck, check the log:

```bash
cat ~/Desktop/MailBackupTool.log

# Or watch it live
tail -f ~/Desktop/MailBackupTool.log
```

## Requirements

- macOS 10.15 (Catalina) or later
- Python 3 (included on macOS)
- Firefox, Chrome, or Safari

## File Locations

The tool backs up from these locations:

```
Proton Mail Bridge:
~/Library/Application Support/protonmail/bridge-v3/

Outlook Preferences:
~/Library/Preferences/com.microsoft.Outlook*

Outlook Profiles:
~/Library/Group Containers/UBF8T346G9.Office/Outlook/Outlook 15 Profiles/
```

## Limitations

- **Passwords don't transfer** — they're stored in macOS Keychain, which is unique to each Mac
- **macOS only** — this tool uses macOS-specific paths and APIs
- **Outlook for Mac only** — Windows Outlook stores data differently

## Contributing

Pull requests welcome! Please:

1. Fork the repo
2. Create a feature branch
3. Submit a PR

## License

MIT License — see [LICENSE](LICENSE)
