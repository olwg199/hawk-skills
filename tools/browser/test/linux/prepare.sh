#!/bin/sh
set -eu
root=$(cd "$(dirname "$0")/../.." && pwd)
lab=$(mktemp -d /private/tmp/beatlab.XXXXXXXX)
echo "$lab"
cd "$lab"
for n in build.py linux.swift start init vm.plist; do cp "$root/test/linux/$n" .; done
cp -R "$root/test/linux/media" .
mkdir -p media/extension/icons media/src media/test
for n in extension/background.js extension/permissions.js extension/protocol.js extension/sessions.js extension/workspace.js extension/content.js extension/manifest.json extension/popup.html extension/popup.js extension/decisions.js extension/decision.html extension/decision.js extension/icons/icon16.png extension/icons/icon32.png extension/icons/icon48.png extension/icons/icon128.png src/bridge.js src/channel.js src/journal.js src/mcp-server.js src/rpc.js package.json package-lock.json LICENSE test/journal.test.js test/local-content.test.js test/local-mcp.test.js test/local-workspace.test.js; do
  cp "$root/$n" "media/$n"
done
npm ci --prefix media --ignore-scripts --no-audit --no-fund --cache "$lab/npm-cache"
container=$(docker create --entrypoint /bin/sh alpine:3.24 -c 'set -e; mkdir -p /lab/etc/apk; cp -r /etc/apk/keys /etc/apk/repositories /lab/etc/apk/; apk --root /lab --initdb --no-cache add alpine-baselayout busybox alpine-keys linux-virt tcpdump iproute2 xvfb xdotool xwininfo xprop chromium nodejs nss-tools openssl ca-certificates font-dejavu su-exec dbus xkeyboard-config openbox')
trap 'docker rm -f "$container" >/dev/null' EXIT
docker start -a "$container"
docker cp "$container":/lab/boot/vmlinuz-virt linux-kernel
docker cp "$container":/lab/. - >guest.tar
python3 build.py
swiftc -module-cache-path ./cache linux.swift -o linux
codesign --force --sign - --entitlements vm.plist linux
