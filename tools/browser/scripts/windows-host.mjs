import { spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { createFiles, hostManifest, hostName } from './host-files.mjs';

const reg = (...args) =>
  spawnSync(join(process.env.SystemRoot, 'System32', 'reg.exe'), args, { stdio: 'ignore' }).status === 0;

export function installWindowsHost({ id, runtime, node, key }) {
  if (/[^\x20-\x7e]/.test(node)) throw Error('The Node.js path must contain only ASCII characters: ' + node);
  const launcher = join(runtime, 'native-host.cmd');
  const manifest = join(runtime, hostName + '.json');
  const registered = reg('query', key);
  if (registered && !reg('query', key, '/f', manifest, '/d', '/e')) {
    throw Error('Existing registry value differs. No replacement: ' + key);
  }
  const rollback = createFiles([
    { path: launcher, content: '@echo off\r\n"' + node.replaceAll('%', '%%') + '" "%~dp0src\\bridge.js" %*\r\n' },
    { path: manifest, content: hostManifest(id, launcher) },
  ]);
  if (!registered && !reg('add', key, '/ve', '/t', 'REG_SZ', '/d', manifest, '/f')) {
    rollback();
    throw Error('Could not write the registry key: ' + key);
  }
}
