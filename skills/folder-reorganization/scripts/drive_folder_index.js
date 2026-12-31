// Keeps one index document per Google Drive folder, rebuilt every hour by Google Apps Script.
// Setup: skills/folder-reorganization/SKILL.md, "Drive folder index".
// Put the folder list in a second file of the Apps Script project (config.gs), never here:
//   const FOLDERS = [{ folderId: '...', docId: '...', title: 'My folder' }];
// Run `install` once. Plain text written after a link is kept. So is everything from a line
// that starts with "Notas (escritas à mão)" or "Notes (written by hand)".
// A document with other content is left alone unless its entry has `replaceExisting: true`.
const MARKS = ['Notas (escritas à mão)', 'Notes (written by hand)'];
const INDEX_NAME = /^(00 - Índice|INDEX - )/;
const HANDLER = 'updateIndexes';
// Raise it when the layout changes, so that every index is rebuilt once.
const VERSION = 1;

function install() {
  ScriptApp.getProjectTriggers()
    .filter(t => t.getHandlerFunction() === HANDLER)
    .forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger(HANDLER).timeBased().everyHours(1).create();
  const props = PropertiesService.getScriptProperties();
  props.getKeys().filter(key => key.indexOf('sig:') === 0).forEach(key => props.deleteProperty(key));
  updateIndexes();
}

function updateIndexes() {
  // Two overlapping runs would edit the same document twice.
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(1000)) return;
  const failures = [];
  FOLDERS.forEach(entry => {
    try {
      updateIndex(entry);
    } catch (error) {
      failures.push(entry.title + ': ' + error.message);
    }
  });
  lock.releaseLock();
  if (failures.length) throw new Error(failures.join(' | '));
}

function listFolder(folder, level, seen, rows) {
  if (seen[folder.getId()]) return rows;
  seen[folder.getId()] = true;
  const items = [];
  const folders = folder.getFolders();
  while (folders.hasNext()) {
    const child = folders.next();
    if (child.isTrashed()) continue;
    items.push({ name: child.getName() + '/', id: child.getId(), url: child.getUrl(), folder: child });
  }
  const files = folder.getFiles();
  while (files.hasNext()) {
    const file = files.next();
    if (file.isTrashed() || INDEX_NAME.test(file.getName())) continue;
    if (file.getMimeType() !== MimeType.SHORTCUT) {
      items.push({ name: file.getName(), id: file.getId(), url: file.getUrl() });
      continue;
    }
    try {
      if (file.getTargetMimeType() === MimeType.FOLDER) {
        const target = DriveApp.getFolderById(file.getTargetId());
        items.push({ name: file.getName() + ' (atalho)/', id: target.getId(), url: target.getUrl(), folder: target });
      } else {
        const target = DriveApp.getFileById(file.getTargetId());
        items.push({ name: file.getName() + ' (atalho)', id: target.getId(), url: target.getUrl() });
      }
    } catch (error) {
      items.push({ name: file.getName() + ' (atalho sem acesso)', id: file.getId(), url: file.getUrl() });
    }
  }
  items.sort((a, b) => (b.folder ? 1 : 0) - (a.folder ? 1 : 0) || a.name.localeCompare(b.name, 'pt-BR', { numeric: true }));
  items.forEach(item => {
    rows.push({ level: level, name: item.name, id: item.id, url: item.url });
    if (item.folder) listFolder(item.folder, level + 1, seen, rows);
  });
  return rows;
}

function plain(text) {
  return text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim().toLowerCase();
}

function isText(child) {
  const type = child.getType();
  return type === DocumentApp.ElementType.PARAGRAPH || type === DocumentApp.ElementType.LIST_ITEM;
}

function findMark(body) {
  for (let i = 0; i < body.getNumChildren(); i++) {
    const child = body.getChild(i);
    if (!isText(child)) continue;
    const text = plain(child.editAsText().getText());
    if (MARKS.some(mark => text.indexOf(plain(mark)) === 0)) return i;
  }
  return -1;
}

// A shortcut links to its target, so its note is keyed by the target id and the line text.
function noteKey(docId, id, name) {
  return 'note:' + docId + ':' + id + (name.indexOf(' (atalho)') >= 0 ? ':' + name : '');
}

// Saves the text that follows the first link of each line before anything is removed,
// so a note survives a failed run and an item that leaves the folder for a while.
function saveNotes(body, end, docId, props) {
  // The same target can be on two lines: a key is dropped only if none of them has a note.
  const notes = {};
  for (let i = 0; i < end; i++) {
    const child = body.getChild(i);
    if (!isText(child)) continue;
    const text = child.editAsText();
    const value = text.getText();
    if (!value) continue;
    const url = text.getLinkUrl(0);
    const match = url && url.match(/(?:\/d\/|\/folders\/|[?&]id=)([\w-]+)/);
    if (!match) continue;
    let stop = 1;
    while (stop < value.length && text.getLinkUrl(stop) === url) stop++;
    const key = noteKey(docId, match[1], value.substring(0, stop));
    notes[key] = notes[key] || value.substring(stop);
  }
  Object.keys(notes).forEach(key => {
    if (notes[key]) props.setProperty(key, notes[key]);
    else props.deleteProperty(key);
  });
}

function updateIndex(entry) {
  const rows = listFolder(DriveApp.getFolderById(entry.folderId), 0, {}, []);
  const signature = Utilities.base64Encode(Utilities.computeDigest(
    Utilities.DigestAlgorithm.SHA_256, JSON.stringify([VERSION, entry.title, rows]), Utilities.Charset.UTF_8));
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty('sig:' + entry.docId) === signature) return;

  const doc = DocumentApp.openById(entry.docId);
  if (!INDEX_NAME.test(doc.getName())) {
    throw new Error('"' + doc.getName() + '" is not named as an index; nothing was changed');
  }
  const body = doc.getBody();
  const mark = findMark(body);
  const generated = props.getProperty('own:' + entry.docId) === 'yes';
  const empty = body.getText().trim() === '';
  if (mark < 0 && !generated && !empty && !entry.replaceExisting) {
    throw new Error('the document has its own content; add a "' + MARKS[1] + '" line or set replaceExisting');
  }
  saveNotes(body, mark < 0 ? body.getNumChildren() : mark, entry.docId, props);
  props.setProperty('own:' + entry.docId, 'yes');
  // A run that dies from here on must be repaired by the next one, even if the folder is as before.
  props.deleteProperty('sig:' + entry.docId);
  // Without a hand-written section the whole document is generated. A blank last
  // paragraph is added first, because Docs refuses to remove the last one.
  if (mark < 0) body.appendParagraph('');
  const end = mark < 0 ? body.getNumChildren() - 1 : mark;
  for (let i = end - 1; i >= 0; i--) body.removeChild(body.getChild(i));

  const now = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'dd/MM/yyyy HH:mm');
  let pos = 0;
  body.insertParagraph(pos++, 'Índice: ' + entry.title).setHeading(DocumentApp.ParagraphHeading.HEADING1);
  body.insertParagraph(pos++, 'Atualizado em ' + now + '.').setHeading(DocumentApp.ParagraphHeading.NORMAL);
  rows.forEach(row => {
    const note = props.getProperty(noteKey(entry.docId, row.id, row.name)) || '';
    const item = body.insertListItem(pos++, row.name + note);
    item.setNestingLevel(Math.min(row.level, 8)).setGlyphType(DocumentApp.GlyphType.BULLET);
    const text = item.editAsText();
    text.setLinkUrl(null);
    text.setLinkUrl(0, row.name.length - 1, row.url);
  });
  doc.saveAndClose();
  props.setProperty('sig:' + entry.docId, signature);
}
