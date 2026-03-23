# Changelog

---

## Version [0.2.1]
Released: 2026-03-23

### Added
- Added a log panel to display logging messages directly to the user.
- When scanning the FASTA directory, existing FASTA files are automatically checked for non-ASCII characters. The presence of non-ASCII characters triggers a logged warning.

### Chore
- Switch to profasta version 0.1.1

---

## Version [0.2.0]
Released: 2026-03-19

### Added
- Added a user config file that is stored in the appdata directory and overrides the  default config.

### Changed
- Removed hardcoded network-specific paths from the config file.

### Chore
- Migrate build system from Nuitka to PyApp for avoiding issues with Windows Defender.

---