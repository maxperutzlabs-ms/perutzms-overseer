# Changelog

## [0.5.0] - 2027-01-01

**If you update from an earlier version:**

- **The old executable stays installed.** Installing version 0.5, with uv or as an executable, does not remove it. To remove version 0.4, run `.\perutzms-overseer-0.4.0.exe self remove` in the folder of the file, and then delete the file.
- **Version 0.5 starts with a new settings file** with the default settings, `%LOCALAPPDATA%\perutzms\perutzms-overseer\0.5\config.yaml`. Your settings of version 0.4 are not transferred: copy your own values, such as folder paths, from `config.yaml` in the folder `0.4`.
- **Check archives that were created with version 0.3.0 or earlier**, especially before you delete a project, because they can be incomplete. The notes of version 0.4.0 in the [changelog](https://github.com/maxperutzlabs-ms/perutzms-overseer/blob/main/CHANGELOG.md) explain what to check.

### Added
- The buttons of the project bar and of all tools now have tooltips that explain what they do.

### Changed
- The recommended way to install the app is now uv, see the README. The executable is still available.
- **Breaking:** Removed the field "Regex for FASTA selection" from the Fasta Manager. To change which files are listed, edit `regex_pattern` under `fasta_manager` in the settings file and restart the app.
- The dialog for copying notebooks from the repository now shows only `.ipynb` files.
- Combining FASTA files now keeps only one copy of identical duplicate entries (same identifier, header and sequence) and reports how many were dropped. Conflicting duplicates (different header or sequence, also within one file) now stop the combination with an error naming the identifiers and files. Creating a FragPipe FASTA with decoys is now refused if an input already contains `rev_` decoy entries.
- The Fasta Manager now updates its file list after a combined FASTA file was created. The combined file and new files that contain `rev_` decoy entries are listed without a tick mark.
- Creating a project now loads it automatically. If a tool cannot load it, an error message names the tool. If the chosen folder already exists and is not empty, the app asks before adding the project folders.
- The "Active project" box now states when the selected folder is not the loaded project and shows the full path of the loaded project as a tooltip.
- When a loaded project lacks a folder that a tool uses (by default `data/fasta`, `notebooks` or `data/raw`), the app now lists all missing folders in one question and offers to create them. Before, the tools used the project folder without a message. They still do if you choose "Load without them".

### Fixed
- An error while a combined FASTA file is written or the contaminants FASTA is downloaded no longer leaves a partly written file, and an existing combined FASTA file stays unchanged.
- When files are copied from the repository in the Fasta Manager or Notebook Manager, a file that is missing or cannot be read no longer stops the others. One message names the files that were copied and those that were not, with the reason, for example because a file exists already. A failed copy no longer leaves a partly written file.
- The Notebook Manager no longer reports copied notebooks if the file dialog was cancelled or nothing was copied.
- Downloading the contaminants FASTA now checks the destination folder and for an existing file before accessing the network, uses a timeout so a stalled connection does not freeze the window, and explains whether the file was not found (404), the connection failed or timed out, or the file could not be saved. An unreachable FASTA repository path now logs a warning.
- With no FASTA file ticked, the combine buttons now ask the user to tick a file instead of opening a save dialog and reporting success without writing a file. Errors while reading or saving a combined FASTA are now shown as a clear message naming the file.
- Combining FASTA files now stops with an error that names the files if a ticked file contains no protein entries, for example after a failed download. Before, the combined file was created without these proteins.
- The Fasta Manager now keeps the tick marks when its file list is updated. Before, all files were ticked again as soon as a file was added or removed.
- The Rawfile Analyzer no longer fails on `timsHT` file names without a trailing number, ending in `.D` or `.raw`, or containing `.d` earlier in the name. Run numbers from file names are now used only when every file in the table has one; otherwise all files are numbered by acquisition time.
- A `regex_percentage_pattern` setting without a capturing group in parentheses is now ignored with a warning instead of failing when creating the metadata table.
- If `regex_percentage_pattern` finds text in a file name that is not a number, the Rawfile Analyzer now shows an error that names the setting, the pattern and the file name, instead of an unexpected error. If an optional group in the pattern finds nothing, the percentage stays empty.
- The Rawfile Analyzer now asks before overwriting an existing metadata table and writes it via a temporary file so the old table stays unchanged if writing fails. If writing fails because of missing permission, it tells the user to close the file (for example in Excel) or check folder permissions.
- Unreadable raw files or folders are now skipped with a warning and listed with the reason in the final error message, instead of stopping the whole table. If no file can be read, no table is written and the user is not asked to overwrite.
- Fixed the typo in the Rawfile Analyzer button text ("Create rawfile metadata table").
- Creating a project without a selected folder now shows an error message instead of doing nothing. Relative project paths are now refused when creating or loading a project.
- After "Create Project Directory", the button "Reveal in file explorer" next to the project path is now enabled. Before, it stayed disabled until the path was entered again.
- After the project path field was cleared, "Create Project Directory" and "Load Project" no longer use the previous path.
- Entering a path that does not exist or has the wrong type (a file instead of a folder) in the tools' folder fields now explains why it was not accepted, instead of silently restoring the previous path. Clicking "Reveal in file explorer" on a folder or file that no longer exists or cannot be reached now shows a short message instead of an unexpected error dialog.
- The tool that is shown at startup is now also highlighted in the list of tools.
- Surrounding double quotes pasted into path fields (for example from Explorer's "Copy as path") are now removed.

## [0.4.0] - 2026-12-25

**Check archives that were created with version 0.3.0 or earlier**, especially before you delete a project. They can be incomplete, in some cases although the app reported success:

- **No zip file in the archive folder:** the archiving stopped before it was finished, and at least the content of the `data` folder is missing, except for `.sne` files. If the zip file cannot be opened, copying it was interrupted. Archive the project again.
- **Single files or folders are missing without a message:** the rules for skipping raw data and temporary files also matched longer names. Compare these places with the project:
  - `data/raw`, including its subfolders: names that contain `.d`, `.raw`, `.mgf`, `.mzml` or `.mzbin` anywhere, for example `sample_list.docx`, `run.design.tsv`, `x.raw.tsv` or a folder `2026.december`.
  - Subfolders of `data/processed`: names that start with `p0` or `n0`, for example `p01_table.txt`.
  - `data/fasta`, including its subfolders: names that contain `.pepindex` or `.fasta.fas` anywhere, for example `human.fasta.fasta`.
  - The whole project: names that contain `venv`, for example a folder `myvenv`. Folders that could not be read are missing too.
- **Archives with the same name:** archiving into an existing archive folder replaced its zip file and all files with the same name.

### Added
- The project is now licensed under the Apache License 2.0.
- Scanning the FASTA directory now also checks for empty sequences and characters outside ASCII `A-Z` and logs warnings when found.
- Unexpected errors are now shown in a dialog and written to the log panel and the log file. Before, they only appeared in the console window.
- Added the buttons "Open settings" and "Open log folder" below the log panel. The location of the settings file is now logged at each start.
- Each project archive now contains the file `archive_summary.txt` with the source, the date, the app version, the number and size of the files, the skipped files and folders, and the notebooks without an HTML version.
- Before a project is archived, a dialog now shows the project, the folder of the new archive, the number and size of the files, and the skipped files and folders. Archiving starts only after a click on "Start archiving". Before, it also started when the message was closed.
- Archiving now runs in the background, so the window stays usable. The Project Archivist shows the progress and has a "Cancel" button. A cancelled archive stays in its `.incomplete` folder. If the app is closed during archiving, it asks first.

### Changed
- Renamed the project to `perutzms-overseer` (repository, package and executable). The window is now titled PerutzMS Overseer. Before you use the new executable, run `.\perutz-ms-overseer-<version>.exe self remove` on the old one.
- Require `profasta>=0.2.0`.
- New installations no longer use untested minor versions of PySide6, pandas and profasta, so that a new release of these packages cannot break the app.
- Each minor version of the app now has its own settings file, for example `%LOCALAPPDATA%\perutzms\perutzms-overseer\0.4\config.yaml`, and creates it with the current defaults on its first start. This way, corrected defaults also reach existing users. Settings of earlier versions are not transferred: copy your own values, such as folder paths, from the old `config.yaml` in `%LOCALAPPDATA%\perutzms\perutzms-overseer`, but not the whole file, because it contains the old defaults.
- The app now installs only the part of PySide6 that it needs (`pyside6-essentials`), so the first start downloads less and the installation takes up less disk space.
- The app now runs on Python 3.15, with updated dependencies (PySide6 6.12, pandas 3, qt-material 2.17).
- On its first start, the executable now installs the app and its dependencies with uv instead of pip.
- Release tags now start with a `v`, for example `v0.3.0`. The tags of earlier releases were renamed.

### Fixed
- If a tool fails while a project is loaded, the other tools now still switch to the new project, and a message names the tool that failed. Before, the Project Archivist could archive the previous project while the window showed the new one.
- The Fasta Manager now empties its file list when the destination changes, so that a failed scan can no longer combine proteins of the previous project.
- An invalid regular expression in the Fasta Manager is now rejected with a message, and the last valid one stays in use. A FASTA file that cannot be read gives a warning and no longer stops the scan.
- A mistake in the settings file no longer prevents the app from starting. The app uses the default settings, leaves the file unchanged and shows the file, the line and the problem. Sections without content are accepted, and unknown sections give a warning in the log panel.
- Invalid regular expressions in the settings file are now ignored with a warning in the log panel, and the default is used instead. If one pattern in an exclusion list of the Project Archivist is invalid, the whole default list is used.
- The Project Archivist no longer overwrites or mixes with an existing archive. If the folder exists, the new archive gets the date in its name, for example `project_2026-12-24`, and also a number if that name is taken too.
- The Project Archivist now refuses a destination where the archive would be written into the project itself, for example the project's parent folder.
- "Archive Project" can now only be clicked when a project and a destination are selected, and the message at the end names the folder of the new archive.
- The Project Archivist now names the cause when archiving fails.
- An unfinished project archive can no longer be mistaken for a finished one. It is written into a folder with the ending `.incomplete`, which gets its final name only after the size of each copied file and the content of the zip file were checked. The folder stays there if archiving fails, and is deleted when the same archive is started again and the user confirms it.
- Archiving a project now stops and names the file or folder if something cannot be read. Before, folders that could not be read were left out without a message.
- A damaged notebook no longer stops the archiving. The archive then contains the notebook without an HTML version, and a warning is logged.
- Files with a date before 1980 no longer stop the archiving.
- Archiving a project no longer writes temporary files into the project folder or the zip file to the system drive, and is faster for projects with many files.
- A zip file in the project folder that is named like the project is no longer overwritten in the archive.
- Links to other folders, whose content was never archived, are now listed as skipped and give a warning in the log panel.
- Removed an unused signal that made PySide6 print a `RuntimeWarning` at startup.
- Log a warning instead of failing when a scanned FASTA file cannot be parsed or is not UTF-8 encoded.
- The project archive no longer leaves out files and folders whose names only resemble those of raw data or temporary files, for example `data/raw/sample_list.docx`, `data/raw/x.raw.tsv` or `data/processed/mq/p01_table.txt`. Files derived from raw files, such as `run.raw.gz`, are now archived too.
- The project archive now excludes zipped Bruker files (`.d.zip`) in `data/raw` and automatic notebook backups (`.ipynb_checkpoints`).
- Files next to the `data` folder whose names start with `data`, for example `database.xlsx`, are now copied to the archive instead of being added to the zip.
- The project archive now excludes `.htrms` files in `data/raw`, so converted Spectronaut files are no longer copied or zipped.
- The default contaminants FASTA now comes from the `2026_01` release tag of `perutz-ms-contaminants`. The previous default URL on `main` no longer exists.

## [0.3.0] - 2026-03-23

### Added
- Added a log panel to display logging messages directly to the user.
- When scanning the FASTA directory, existing FASTA files are automatically checked for non-ASCII characters. The presence of non-ASCII characters triggers a logged warning.

### Changed
- Switch to profasta version 0.1.1

## [0.2.0] - 2026-03-19

### Added
- Added a user config file that is stored in the appdata directory and overrides the default config.

### Changed
- Removed hardcoded network-specific paths from the config file.
- Migrate build system from Nuitka to PyApp for avoiding issues with Windows Defender.
