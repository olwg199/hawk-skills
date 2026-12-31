# HawkBrowser for macOS and Windows

## Install the local runtime

You need Node.js 22+, npm and the Chrome profile owner’s approval. The Hawk Skills installer links the tools directory but does not register the Chrome host.

**Host unavailable?** If the runtime is installed, go to [Chrome](#chrome). Run commands from `tools/browser` in the checkout or `~/.hawk-tools/browser` after installing Hawk Skills. Keep the runtime outside Documents.

macOS:

```sh
runtime="$HOME/.local/share/hawk-tools/browser"
mkdir -p -m 700 "$runtime"
cp -R src extension package.json package-lock.json LICENSE "$runtime/"
npm ci --prefix "$runtime" --ignore-scripts --no-fund --no-audit
```

Windows (PowerShell):

```powershell
$runtime = "$HOME\.local\share\hawk-tools\browser"
New-Item -ItemType Directory -Force $runtime | Out-Null
Copy-Item -Recurse -Force src, extension, package.json, package-lock.json, LICENSE $runtime
npm.cmd ci --prefix $runtime --ignore-scripts --no-fund --no-audit
```

For development, run `npm ci --ignore-scripts --no-fund --no-audit` and `npm test` in `tools/browser`. The source checkout and the installed runtime have separate dependencies.

## Chrome

1. Open `chrome://extensions` and enable **Developer mode**. On the HawkBrowser card, click **Reload**. If the card is missing, click **Load unpacked** and select `~/.local/share/hawk-tools/browser/extension`. On macOS, press **⌘⇧G** to enter the path. On Windows, paste `%USERPROFILE%\.local\share\hawk-tools\browser\extension` into the **Folder** field.
2. Confirm HTTPS access and the debugger and downloads permissions for [screenshots, uploads and downloads](README.md#tools) if Chrome asks. To let agents upload files, click **Details** on the card and turn on **Allow access to file URLs**. Copy the ID from the card. Run this command in your own terminal, replacing `ID` with the copied value. On Windows, registration from an agent’s shell can land in that app’s private copy of the registry, which Chrome does not see.

   ```sh
   node scripts/install-host.mjs ID
   ```

3. After **host registered**, the extension connects within 20 seconds. If it is off, click **Start**. Check for **Connected**, then [configure a new client](#mcp-clients) or [verify an existing one](#verification-and-maintenance).

HawkBrowser reconnects automatically after a failure. **Stop all** pauses it until you restart Chrome, reload or update HawkBrowser, or click **Start**. On macOS, closing a window does not quit Chrome.

Repeating registration checks the [Native Messaging host](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) and creates what is missing. It stops on any mismatch without overwriting files or registry values.

| Host part | macOS | Windows |
|---|---|---|
| Launcher in `~/.local/share/hawk-tools/browser` | `native-host` | `native-host.cmd` |
| Manifest `local.hawkbrowser.json` | `~/Library/Application Support/Google/Chrome/NativeMessagingHosts` | `~/.local/share/hawk-tools/browser` |
| Registry key | none | `HKCU\Software\Google\Chrome\NativeMessagingHosts\local.hawkbrowser` |

## MCP clients

Each client runs its own stdio process. Keep your existing server entries. Replace `/ABS/HOME` with the absolute path to your home directory and `/ABS/NODE` with the output of `node -p "process.execPath"`. On macOS with Homebrew, use `/opt/homebrew/bin/node`. Forward slashes also work on Windows.

For [Codex](https://developers.openai.com/codex/mcp/), add this section to the TOML configuration.

```toml
[mcp_servers.hawkbrowser]
command = "/ABS/NODE"
args = ["/ABS/HOME/.local/share/hawk-tools/browser/src/mcp-server.js", "--agent", "Codex"]
```

For [Claude Code](https://code.claude.com/docs/en/mcp/), add the `hawkbrowser` entry under `mcpServers` in the project’s `.mcp.json`. For [Antigravity](https://antigravity.google/docs/mcp), use the local `mcp_config.json`.

```json
{
  "mcpServers": {
    "hawkbrowser": {
      "command": "/ABS/NODE",
      "args": ["/ABS/HOME/.local/share/hawk-tools/browser/src/mcp-server.js", "--agent", "Claude Code"]
    }
  }
}
```

For Antigravity, change the last argument from `Claude Code` to `Antigravity`. If you omit `--agent`, the extension uses the client name from MCP.

## Verification and maintenance

- Restart the MCP client. Call `tabs` (a new session returns `[]`). Open a public HTTPS page. If Chrome restricts site access, check the extension’s **Site access** setting or ask the agent to use `request_access` for that domain.
- To check `screenshot`, open a second public page through HawkBrowser. Leave the agent window behind your own window without minimizing it. Capture the second tab by ID. Check that the image shows that page, the original agent tab stays selected and your window keeps focus.
- The popup shows each connected agent with its tabs underneath. **+** [blocks the domain and its subdomains](README.md#sessions) for all agents. **×** removes the block. **•••** shows saved read decisions.
- **Host unavailable** — repeat [Chrome registration](#chrome). Check the Node path in the launcher, the extension ID in the manifest and, on Windows, the registry key. If all of them are correct on Windows and HawkBrowser is not connected in another Chrome profile, close the MCP clients, delete `~/.hawkbrowser/control.pipe` and click **Start**: another account may have [taken the pipe name](README.md#limitations). If tools are missing, check the client’s path to `src/mcp-server.js`.
- To update, click **Stop all** and close the MCP clients. Repeat [the runtime installation](#install-the-local-runtime), reload the extension in `chrome://extensions` and confirm any new permissions. Verify that **Connected** appears automatically, then restart the clients.
- To move from the old BeatBrowser name, click **Stop all**, update the runtime, reload the extension and repeat [host registration](#chrome) even if the ID stayed the same. Rename the `beatbrowser_local` client entries to `hawkbrowser` and check their paths. Then remove the old `local.beatbrowser.json` manifest and `~/.beatbrowser-local`.
- If the extension ID or Node path changes, click **Stop all**, back up this project’s manifest and launcher outside their installation directories, and repeat host registration.
- To uninstall, click **Stop all**, close the clients, and remove the extension, its `hawkbrowser` entries, its host manifest, the registry key on Windows, and the installed runtime. You can remove `~/.hawkbrowser` if empty. The tabs stay open.
