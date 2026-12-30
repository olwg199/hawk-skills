# Hawk Browser Extension for macOS

## Install the local runtime

You need Node.js 22 or later, npm, and the Chrome profile owner’s approval. From `tools/browser` in the Hawk Skills checkout, run the following commands. Keep the installed files outside Documents so Chrome can launch the bridge without access to the checkout.

```sh
runtime="$HOME/.local/share/hawk-tools/browser"
mkdir -p -m 700 "$runtime"
cp -R src extension package.json package-lock.json LICENSE "$runtime/"
npm ci --prefix "$runtime" --ignore-scripts --no-fund --no-audit
```

For development, run `npm ci --ignore-scripts --no-fund --no-audit` and `npm test` in `tools/browser`. The source checkout and the installed runtime have separate dependencies.

## Chrome

1. Open `chrome://extensions`, enable **Developer mode**, and click **Load unpacked**. Select `~/.local/share/hawk-tools/browser/extension`. Copy the ID from the Hawk Browser Extension card.
2. From `tools/browser`, run `node scripts/install-host.mjs ID` with that ID. This registers the [Native Messaging host](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging) for the current macOS user. The launcher at `~/.local/share/hawk-tools/browser/native-host` starts the installed bridge. The manifest at `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/local.beatbrowser.json` allows only that extension ID to connect.
3. Click **Start** in the extension. Chrome launches the host automatically.

When you register the host again, the installer accepts the previous manifest description, `BeatBrowser Local`. If the manifest or launcher differs in any other way, the installer stops without overwriting either file.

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

- Restart the client and check that the [tools](README.md#tools) appear. Start the host, call `tabs`, and match the returned code to the one in the extension. Allow a domain and call `tabs` again. A new session returns `[]`.
- If you see **Host unavailable**, check the Node path, execute permissions on the installed `native-host`, and the extension ID in `local.beatbrowser.json`. If tools are missing, check the client’s path to the installed `src/mcp-server.js`.
- To update, click **Stop all** and close the MCP clients. Repeat [the runtime installation](#install-the-local-runtime), reload the extension, and restart the clients.
- When migrating from a checkout, back up this project’s old manifest outside `NativeMessagingHosts` if it points directly to `src/bridge.js` or to `~/.beatbrowser-local/native-host`. Remove the old launcher, load the installed extension, and repeat [host registration](#chrome) even if the ID stayed the same. Update both client paths.
- If the extension ID or Node path changes, click **Stop all**, back up this project’s manifest and launcher outside their installation directories, and repeat host registration.
- To uninstall, click **Stop all**, close the clients, and remove the extension, its `beatbrowser_local` entries, its host manifest and the installed runtime. You can remove `~/.beatbrowser-local` if empty. The tabs stay open.
