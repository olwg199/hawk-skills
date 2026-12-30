import { accessSync, constants, existsSync, lstatSync, mkdirSync, readFileSync, realpathSync, unlinkSync, writeFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

const id = process.argv[2];
if (process.platform !== 'darwin' || process.argv.length !== 3 || !/^[a-p]{32}$/.test(id)) {
  console.error('macOS: node scripts/install-host.mjs <Chrome extension ID>');
  process.exit(1);
}

const runtime = join(homedir(), '.local/share/hawk-tools/browser');
const bridge = join(runtime, 'src/bridge.js');
accessSync(bridge, constants.R_OK);
const launcher = join(runtime, 'native-host');
const directory = join(homedir(), 'Library/Application Support/Google/Chrome/NativeMessagingHosts');
const manifest = join(directory, 'local.beatbrowser.json');
const quote = value => "'" + value.replaceAll("'", "'\\''") + "'";
const brewNode = '/opt/homebrew/bin/node';
const node = existsSync(brewNode) && realpathSync(brewNode) === process.execPath ? brewNode : process.execPath;
const command = '#!/bin/sh\nexec ' + quote(node) + ' ' + quote(bridge) + ' "$@"\n';
const hostManifest = description => JSON.stringify({
  name: 'local.beatbrowser',
  description,
  path: launcher,
  type: 'stdio',
  allowed_origins: ['chrome-extension://' + id + '/']
}, null, 2) + '\n';

function needsCreation(path, ...accepted) {
  const file = lstatSync(path, { throwIfNoEntry: false });
  if (!file) return true;
  if (!file.isFile() || file.uid !== process.getuid() || !accepted.includes(readFileSync(path, 'utf8'))) {
    throw Error('Existing file differs. No replacement: ' + path);
  }
  return false;
}

const createLauncher = needsCreation(launcher, command);
const config = hostManifest('Hawk Browser Extension');
const createManifest = needsCreation(manifest, config, hostManifest('BeatBrowser Local'));
mkdirSync(directory, { recursive: true, mode: 0o700 });
if (createLauncher) writeFileSync(launcher, command, { flag: 'wx', mode: 0o700 });
try {
  accessSync(launcher, constants.X_OK);
  if (createManifest) writeFileSync(manifest, config, { flag: 'wx', mode: 0o600 });
} catch (error) {
  if (createLauncher) unlinkSync(launcher);
  throw error;
}
console.log('Hawk Browser Extension: host registered. Click Start in the extension.');
