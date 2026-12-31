import { lstatSync, readFileSync, unlinkSync, writeFileSync } from 'node:fs';

export const hostName = 'local.hawkbrowser';

export function hostManifest(id, launcher) {
  return JSON.stringify({
    name: hostName,
    description: 'HawkBrowser',
    path: launcher,
    type: 'stdio',
    allowed_origins: ['chrome-extension://' + id + '/']
  }, null, 2) + '\n';
}

function needsCreation({ path, content }) {
  const file = lstatSync(path, { throwIfNoEntry: false });
  if (!file) return true;
  const foreign = process.platform !== 'win32' && file.uid !== process.getuid();
  if (!file.isFile() || foreign || readFileSync(path, 'utf8') !== content) {
    throw Error('Existing file differs. No replacement: ' + path);
  }
  return false;
}

export function createFiles(files) {
  const missing = files.filter(needsCreation);
  const created = [];
  const rollback = () => {
    for (const path of created) unlinkSync(path);
  };
  try {
    for (const { path, content, mode } of missing) {
      writeFileSync(path, content, { flag: 'wx', mode });
      created.push(path);
    }
  } catch (error) {
    rollback();
    throw error;
  }
  return rollback;
}
