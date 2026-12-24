# HR Portal

A single-user HR web app that runs locally on a Windows PC. It is built with Python, Flask and SQLite.

## Features
- Dashboard for expired and expiring documents
- Employee records with photos and colour-coded status
- Leave and flight ticket tracking
- Vehicle and company registrations
- Salary slips (PDF) for Mega, Oxy and Outside employees
- Excel import and export
- Pop-up notifications and daily database backup

## Setup
1. Install Python 3.9 or later.
2. Double-click `build_exe.bat`.
3. Run `dist\HR_Tracker.exe`.

The portal opens at http://127.0.0.1:5000.

## Data
Records are stored in `%APPDATA%\HR_Tracker\hr.db`, not in this repository. Never commit database files or backups.

## Guide
See `Doc/HR_Portal_README.docx`.
