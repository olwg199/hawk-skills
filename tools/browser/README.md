# HawkBrowser

HawkBrowser lets local MCP clients work in dedicated tabs in your Chrome profile on macOS with Apple silicon and on Windows. It uses no open network ports. Only screenshots and uploads use the Chrome debugger.

[Installation and client setup](AGENT_INSTALL.md) · [Agent instructions](../../environment/tools/browser.md) · [MIT license](LICENSE)

## Architecture

| Component | Files | Responsibilities |
|---|---|---|
| MCP server | `src/mcp-server.js`, `src/rpc.js` | Each client runs a separate stdio process without OpenTelemetry. The server validates arguments with Zod, accepts one active request per client, and requires `tabs` as the first call. |
| Local connection | `src/channel.js`, `src/bridge.js` | Clients and the bridge exchange frames with a fixed size limit. On macOS they use the Unix socket `~/.hawkbrowser/control.sock` in a directory with mode `0700`. On Windows they use a named pipe with a new random name on every start, recorded in `~/.hawkbrowser/control.pipe`. Chrome starts the installed `native-host` launcher through Native Messaging. The bridge checks `chrome-extension://<ID>/`, assigns each client a session UUID, and forwards `cancel` and `leave`. |
| Extension and popup | `extension/background.js`, `extension/sessions.js`, `extension/permissions.js`, `extension/workspace.js`, `extension/popup.js` | The Manifest V3 extension uses the `debugger` permission for screenshots and uploads, the `downloads` permission to follow downloads, and has no persistent `content_scripts`. HawkBrowser accepts only HTTPS sites on the default port. HawkBrowser checks a shared local blocklist before acting. Clients run commands independently. Writes to saved decisions for the same site run in sequence. |
| Content script | `extension/content.js` | Runs in an isolated world in the top-level document. It checks for masking and verifies the document and element again before reading. |
| Read requests | `extension/decisions.js`, `extension/decision.html`, `extension/decision.js` | The prompt shows the field name or JSON path without its value. It displays Unicode formatting characters as escape sequences. Buttons become available after 400 ms of focus. Closing the prompt, losing site access, or reaching the 25-second timeout cancels the request. |

## Sessions

1. The host starts with your Chrome profile and whenever HawkBrowser is installed, reloads or updates. Call `tabs` first. A new session returns `[]`.
2. All current and future local clients can use HTTPS sites on the default port with your signed-in profile, including webmail. To block a domain, type it into **Block domain** and press **+** or Enter. Blocking `example.org` also blocks `mail.example.org`. Internationalized domains use Punycode.
3. The first `open` creates a shared 1280×800 Chrome window with `focused: false` and waits for the initial `about:blank` tab to load. Sessions track their own tabs by ID. The `useTabGroups` flag in `extension/workspace.js` optionally creates a colored group per session. Commands target a `tabId`. Additional tabs open in the background without changing the selected tab.
4. The popup lists connected agents and their tabs by domain. Hover over a row for the tab ID. Click **Take back tab** to release it. Tabs also leave the session when they change groups or leave the agent window or navigate to a blocked site. Agents cannot access your personal tabs.
5. Blocking releases matching tabs from every session without closing them. Click **×** to remove a block. Separate blocks on subdomains remain in effect. Released tabs stay yours.
6. Close temporary tabs when work ends, including after errors. When a client exits or the host disconnects, HawkBrowser tries to close remaining session tabs. It leaves released, pinned or moved tabs alone and skips unresolved navigation. Use **Take back tab** before disconnecting to keep a tab.
7. **Stop all** disconnects every client without closing tabs and pauses retries until you restart Chrome, reload or update HawkBrowser, or click **Start**. Blocks survive these actions.

If the host disconnects unexpectedly, HawkBrowser retries after 1 second and doubles the delay up to 20 seconds. After reconnection, call `tabs` again. Check the page before continuing an interrupted action.

## Local event journal

The native host keeps the latest 1,000 events in `~/.hawkbrowser/events.jsonl`. Filter by time, session or tab to trace commands, refusals, cancellations and cleanup. Screenshot events include the last capture step and debugger status when available. Requests rejected before reaching the host are outside this journal.

When a link opens a new tab, the event keeps the source tab and domain. Look under `opened` for the destination. During a host outage the extension keeps up to 1,000 cleanup results in memory and sends them with their original timestamps on reconnection. Restarting the extension clears unsent results.

When a page reload interrupts capture, HawkBrowser waits up to five seconds for two complete observations 250 ms apart. It retries once only if the same tab, URL and access remain valid. The journal marks the retry with `retried`.

Entries can identify the agent and domain. They exclude page content, images, URL paths, query strings, entered text and file names. Unknown errors get a generic reason.

## Tools

| Tools | Behavior |
|---|---|
| `request_access` | Use only if Chrome withholds site access. Pass a bare domain such as `x.com`. Allowed sites return immediately. HawkBrowser blocks cannot be overridden. Requests expire after 25 seconds. |
| `tabs`, `open`, `close_tab` | List the session’s tabs, open an unblocked HTTPS URL in the agent window, or close a session tab with no pending navigation (`pendingUrl`). Paths that appear to contain credentials are rejected. |
| `read`, `snapshot`, `find` | Read visible text and controls, get a JSON snapshot of interactive elements with roles and states, or search by role and partial name. `read` reserves space for `Controls:` and uses the remaining response budget for text. |
| X composer | On x.com, `snapshot` adds `state.editorText` for supported editable textboxes. It preserves spaces and blank lines between editor blocks. An empty string means empty. A missing field means unavailable or over 2,400 UTF-16 code units. The normalized `state.value` cannot verify exact text. |
| `screenshot` | Returns a JPEG of the visible area of one session tab, or with `fullPage` of the whole page down to 8,000 CSS pixels. HawkBrowser attaches the debugger to that tab, calls `Page.captureScreenshot` without activating it and detaches before returning the image. If capture fails or is cancelled, HawkBrowser still attempts to detach. On cancellation, MCP ends the request without waiting for Chrome to confirm detachment. Chrome may display a debugging notice across the profile. HawkBrowser keeps targeting the requested tab even if the window is focused or minimized, or you switch tabs. Visible content, including embedded frames, is sent without redaction. |
| `click`, `type`, `select`, `press` | Hover and click at a random point within an element using screen coordinates and a brief hold. Replace text in fields, including numbers, dates, times, and `contenteditable` elements. Choose a native `select` option or press `Enter` or `Escape`. `Enter` requires a `selector` and checks the destination origin for forms. |
| `upload` | Attach up to 10 local files by absolute path without asking for confirmation. Pass the file input, even a hidden one, or the button that opens the file picker. If the selector covers several file inputs, nothing is attached and the reply lists their labels, `id`, `name` and `accept`. HawkBrowser intercepts the picker, so no window opens. Chrome reads the files from disk itself, so their size is not limited by the local connection. Paths such as `\\server\folder` are rejected. The site receives the files as soon as it handles the selection, which can start sending them before any submit button. |
| `download` | Save what a link points to, or click a button and wait for its file. Links that point to the current page, such as `#`, are clicked like buttons. A link to a web page saves its HTML. Returns the state, local path and size of the saved file. Files go to Chrome’s download folder. A download still running after about 15 seconds is returned as `in_progress` and continues. `danger` appears when Chrome holds the file for your decision. |
| `history` | Go `back` or `forward` between pages of the same site. |
| `scroll`, `wait` | Scroll the document, a specific container, or the largest scrollable panel selected automatically. The result includes `top` and `delta`. For `wait`, provide exactly one of `selector` or `text`. It waits for the tab to load and the requested element or text to become visible. |
| `hidden` | Read a hidden field by its exact `name`. The name must be unique across all `input`, `textarea`, and `select` elements in the document. |
| `json` | Read a JSON or JSON-LD block by zero-based index and key path. Omitting the path requests the entire block. The command rejects results containing integers outside JavaScript’s safe range or numbers that overflow to infinity. A path can have up to 64 keys of up to 256 UTF-16 code units each. The serialized JSON array must fit within 2,048 UTF-8 bytes. |

- `tabs` and the first line of `read` return the origin, URL without query or fragment, and page title. HTTPS links with `target="_blank"` or a different unblocked domain open in a new tab in the same session.
- Short `@` selectors from `read`, `snapshot`, and `find` persist across reads. Before acting, the extension checks the DOM node, tree position, role, name, and `href`. Arbitrary CSS selectors skip this check.
- After `open`, `click`, `type`, `select`, `press`, `scroll`, `upload`, `download`, or `history`, a one-second delay applies to that client. During the delay, `tabs`, `close_tab` and `request_access` start immediately, `read`, `screenshot` and `wait` wait, and other commands are rejected.
- The MCP client waits up to 45 seconds for `request_access`, `hidden`, `json`, `upload` and `download` and 30 seconds for other commands. A timeout cancels only the request. The browser may already have performed the action. The client never retries automatically.

## Saved read decisions

- Chrome saves **Allow** and **Deny** decisions in your profile by HTTPS site and field name or by site, block index, and JSON path. It stores no field or JSON values. Open **•••** and click **Reset** next to a site to clear its decisions.
- Each decision applies to every page on that site and every client with site access. Decisions survive domain blocks and restarts. Denying a JSON path also blocks its ancestors and descendants.
- Field values and approved JSON may contain secrets. The extension does not filter them by key name or content. It excludes detected password fields and values masked with `-webkit-text-security`. It cannot recognize copies in JSON or plain text. The controls list omits `href` for URLs whose paths appear to contain credentials.

## Limitations

- The blocklist restricts agent commands. It does not stop a page from making network requests or redirecting to a blocked site.
- Sessions share the sign-ins of one Chrome profile. The MCP client and its model provider can access the data it reads. Processes running under the same user account share access to `~/.hawkbrowser`.
- On Windows, administrators and the system can also send commands through the pipe. Other accounts can open it only for reading, receive no session data, and can use up its 12 connections. If file sharing is on, Windows also exposes the pipe to the network with the same access rights. If the host crashes, another account that saw the pipe name can create its own pipe with that name before the host restarts. Clients then send their commands to that account and trust its replies.
- In hidden tabs, the extension skips artificial delays between mouse and keyboard events. Chrome can throttle background tabs, and sites may pause until visible. You can select the tab manually if needed.
- DOM commands work only in the top-level document. It cannot interact with iframes, even on the same site.
- `upload` needs [access to file URLs](AGENT_INSTALL.md#chrome). An agent can send any file your account can read to any unblocked site: only the [agent instructions](../../environment/tools/browser.md) limit it to files you asked for. File pickers inside iframes, folder selection and pages that use `showOpenFilePicker` are not supported.
- After the first file that a page generates itself, such as a CSV export, Chrome can hold the next ones in that tab until you select it and allow several downloads. `download` then reports that nothing started. Opening the page in a new tab also worked in testing. Links to files are not affected.
- You handle passwords, masked fields, cross-origin form submissions, and prompts marked `Manual verification required` yourself. HawkBrowser exposes no general debugger commands, traffic interception or shadow DOM traversal.
