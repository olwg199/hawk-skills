# Hawk Browser Extension for macOS

## Install the local runtime

You need Node.js 22+, npm and the Chrome profile owner’s approval. Windows is not supported yet. The Hawk Skills installer links the tools directory but does not register the Chrome host.

**Host unavailable?** If the runtime is installed, go to [Chrome](#chrome). Run commands from `tools/browser` in the checkout or `~/.hawk-tools/browser` after installing Hawk Skills. Keep the runtime outside Documents.

```sh
runtime="$HOME/.local/share/hawk-tools/browser"
mkdir -p -m 700 "$runtime"
cp -R src extension package.json package-lock.json LICENSE "$runtime/"
npm ci --prefix "$runtime" --ignore-scripts --no-fund --no-audit
```

For development, run `npm ci --ignore-scripts --no-fund --no-audit` and `npm test` in `tools/browser`. The source checkout and the installed runtime have separate dependencies.

## Chrome

1. Open `chrome://extensions` and enable **Developer mode**. On the Hawk Browser Extension card, click **Reload**. If the card is missing, click **Load unpacked**, press **⌘⇧G** and select `~/.local/share/hawk-tools/browser/extension`.
2. Confirm HTTPS access and the debugger permission for [screenshots](README.md#tools) if Chrome asks. Copy the ID from the card. Run this command, replacing `ID` with the copied value.

   ```sh
   node scripts/install-host.mjs ID
   ```

3. After **host registered**, click **Start** once if the extension is off. Check for **Connected**, then [configure a new client](#mcp-clients) or [verify an existing one](#verification-and-maintenance).

Hawk reconnects automatically after a failure. **Stop all** pauses it until you restart Chrome, reload or update Hawk, or click **Start**. On macOS, closing a window does not quit Chrome.

Repeating registration checks the [Native Messaging host](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) and creates missing files. It accepts the old description `BeatBrowser Local` and stops on any other mismatch without overwriting files.

## MCP clients

Each client runs its own stdio process. Keep your existing server entries. Replace `/ABS/HOME` with the absolute path to your home directory. If Node is installed elsewhere, use `node -p "process.execPath"` to find its path.

For [Codex](https://developers.openai.com/codex/mcp/), add this section to the TOML configuration.

```toml
[mcp_servers.beatbrowser_local]
command = "/opt/homebrew/bin/node"
args = ["/ABS/HOME/.local/share/hawk-tools/browser/src/mcp-server.js", "--agent", "Codex"]
```

For [Claude Code](https://code.claude.com/docs/en/mcp/), add the `beatbrowser_local` entry under `mcpServers` in the project’s `.mcp.json`. For [Antigravity](https://antigravity.google/docs/mcp), use the local `mcp_config.json`.

```json
{
  "mcpServers": {
    "beatbrowser_local": {
      "command": "/opt/homebrew/bin/node",
      "args": ["/ABS/HOME/.local/share/hawk-tools/browser/src/mcp-server.js", "--agent", "Claude Code"]
    }
  }
}
```

For Antigravity, change the last argument from `Claude Code` to `Antigravity`. If you omit `--agent`, the extension uses the client name from MCP.

## Verification and maintenance

- Restart the MCP client. Call `tabs` (a new session returns `[]`). Open a public HTTPS page. If Chrome restricts site access, check the extension’s **Site access** setting or ask the agent to use `request_access` for that domain.
- To check `screenshot`, open a second public page through Hawk. Leave the agent window behind your own window without minimizing it. Capture the second tab by ID. Check that the image shows that page, the original agent tab stays selected and your window keeps focus.
- The popup shows each connected agent with its tabs underneath. **+** [blocks the domain and its subdomains](README.md#sessions) for all agents. **×** removes the block. **•••** shows saved read decisions.
- **Host unavailable** — repeat [Chrome registration](#chrome). Check the Node path, executable `~/.local/share/hawk-tools/browser/native-host` and extension ID in `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/local.beatbrowser.json`. If tools are missing, check the client’s path to `src/mcp-server.js`.
- To update, click **Stop all** and close the MCP clients. Repeat [the runtime installation](#install-the-local-runtime), reload the extension in `chrome://extensions` and confirm any new permissions. Verify that **Connected** appears automatically, then restart the clients.
- When migrating from a checkout, back up this project’s old manifest outside `NativeMessagingHosts` if it points directly to `src/bridge.js` or to `~/.beatbrowser-local/native-host`. Remove the old launcher, load the installed extension, and repeat [host registration](#chrome) even if the ID stayed the same. Update both client paths.
- If the extension ID or Node path changes, click **Stop all**, back up this project’s manifest and launcher outside their installation directories, and repeat host registration.
- To uninstall, click **Stop all**, close the clients, and remove the extension, its `beatbrowser_local` entries, its host manifest and the installed runtime. You can remove `~/.beatbrowser-local` if empty. The tabs stay open.
