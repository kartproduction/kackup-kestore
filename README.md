# Kackup & Kestore

Installable Web App (PWA), GitHub Pages portal, Android APK, and Windows ADB companion for Split-APK backup and missing-app restore — with full **English & Nepali (`EN • ने`)** support across the entire UI.

## What works today

- **Windows app:** real backup and restore over ADB.
- **Web app:** manifest editor and restore *preview*. A browser cannot install APKs.
- **Android app:** backup and restore of APKs (`release/kackup-kestore.apk`).

**Only APK files are backed up, not app data, logins or chats. Back those up separately before wiping a phone.** Split APKs may not install on a phone with a different CPU type, screen density or Android version.

## Setup on GitHub

1. Create a repository and push these files, including the `.github` folder, to branch `main`.
2. Open **Settings > Pages** and set **Source** to **GitHub Actions**.
3. Open **Actions** and run the workflow. It builds the Windows EXE and publishes the site with it.

## License

MIT License — see `LICENSE`.
