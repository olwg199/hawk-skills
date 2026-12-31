import { accessSync, constants, existsSync, mkdirSync, realpathSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';
import { createFiles, hostManifest, hostName } from './host-files.mjs';
import { installWindowsHost } from './windows-host.mjs';

const id = process.argv[2];
if (!['darwin', 'win32'].includes(process.platform) || process.argv.length !== 3 || !/^[a-p]{32}$/.test(id)) {
  console.error('macOS or Windows: node scripts/install-host.mjs <Chrome extension ID>');
  process.exit(1);
}

const runtime = join(homedir(), '.local/share/hawk-tools/browser');
const bridge = join(runtime, 'src/bridge.js');
accessSync(bridge, constants.R_OK);

function installMacHost() {
  const launcher = join(runtime, 'native-host');
  const directory = join(homedir(), 'Library/Application Support/Google/Chrome/NativeMessagingHosts');
  const quote = value => "'" + value.replaceAll("'", "'\\''") + "'";
  const brewNode = '/opt/homebrew/bin/node';
  const node = existsSync(brewNode) && realpathSync(brewNode) === process.execPath ? brewNode : process.execPath;
  const command = '#!/bin/sh\nexec ' + quote(node) + ' ' + quote(bridge) + ' "$@"\n';
  mkdirSync(directory, { recursive: true, mode: 0o700 });
  const rollback = createFiles([
    { path: launcher, content: command, mode: 0o700 },
    { path: join(directory, hostName + '.json'), content: hostManifest(id, launcher), mode: 0o600 },
  ]);
  try {
    accessSync(launcher, constants.X_OK);
  } catch (error) {
    rollback();
    throw error;
  }
}

if (process.platform === 'win32') {
  installWindowsHost({
    id, runtime, node: process.execPath,
    key: 'HKCU\\Software\\Google\\Chrome\\NativeMessagingHosts\\' + hostName,
  });
} else {
  installMacHost();
}
console.log('HawkBrowser: host registered. The extension connects within 20 seconds.');
