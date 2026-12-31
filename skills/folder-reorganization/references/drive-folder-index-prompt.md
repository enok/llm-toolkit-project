# Prompt: set up a Drive folder with the shared index

Paste into a new session and fill in the `<...>` values. The procedure it points to is in
[SKILL.md](../SKILL.md#drive-folder-index).

```text
Set up a Google Drive folder for <project> to hold information that is not saved in Git.
Folder: <folder name or link>. Account that owns it: <email>. Copy from: <sources>.

Storage
1. Use only that account. Check which account the browser and connector are on before reading or writing, and stop if it differs. Never share the folder or move its content to another account. If the folder is already shared, list who has access and ask me before copying anything into it.
2. Copy what Git does not hold from the sources above, never move or delete originals. Leave out secrets, live database files, personal, finance, tax and legal content, other organizations' matters, and raw logs or generated output. Ask me when unsure.
3. Add a short README saying where each kind of information lives.

Index
4. One index per folder, one approach everywhere. Follow "Drive folder index" in the toolkit's folder-reorganization skill and use its drive_folder_index.js unchanged. Do not write another script or index file, and do not edit the index by hand.
5. One Apps Script project per account. Reuse it if it exists, or create it with the unchanged script and a config.gs file, and add one { folderId, docId, title } entry to FOLDERS in config.gs, keeping the others.
6. The index is a Google Doc in the folder named "INDEX - <folder>". Reuse an existing one. If it has hand-written text, show me what would be replaced and wait. If you create it, type one character, erase it, and check that the folder lists it before "install".
7. First list any older index script, trigger or job that writes this folder's index and ask me to remove it. Do not run "install" while one is still writing. Then run "install" once. If Google asks for authorization, tell me and wait.
8. Verify that the run had no errors, the hourly trigger exists and the Doc matches the folder. A separate agent checks the last point.

Finish
9. Do not delete anything, including older index files, scripts or jobs, without my yes. Tell me which ones are now duplicates.
10. Report the folder, the index link and what you verified.
```
