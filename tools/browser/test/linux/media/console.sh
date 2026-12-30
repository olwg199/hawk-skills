[ -f /lab/console.sh ] && [ "$(hostname)" = lab ] && [ "$PWD" = /tmp ] || return 1
launch() {
  if pidof chromium >/dev/null; then echo busy; return 1; fi
  mode=$1
  shift
  date +%s > "$mode.start"
  echo $((1+$(wc -l <fixture.log))) >"$mode.first"
  su-exec guest chromium --no-first-run --no-default-browser-check --window-size=1120,800 --window-position=0,0 "$@" https://alpha.test/ >"$mode.log" 2>&1 &
  browser=$!
}
x() { su-exec guest xdotool "$@"; }
report() {
  echo "$mode" $(($(date +%s)-$(cat "$mode.start")))
  tail -n +$(cat "$mode.first") fixture.log | awk '/unsolicitedDOMChange/{n++} /"(unsolicitedDOMChange|fetchReplaced|xhrReplaced)":true/{bad++} /fileSelected":true/{f++} /inputMatches":true/{m++} END{print "reports",n,"mutations",bad+0,"file",f+0,"typed",m+0}'
  tcpdump -tt -nnr test.pcap 'not host 127.0.0.1 and not host ::1' 2>/dev/null | awk -v start="$(cat "$mode.start")" '$1>=start {if($0 ~ / A\? | AAAA\? | HTTPS\? /) {n[$(NF-1)]++}else {m[$7]++}} END{for(i in n)print i,n[i];for(i in m)print "other",i,m[i]}' | sort
  ss -H -lnt
  ip -s link show dummy0 | tail -4
}
close_browser() {
  kill -TERM "$browser"
  sleep 3
  if pidof chromium; then echo busy; return 1; fi
}
fresh() {
  close_browser || return 1
  mv /home/guest "/profile-$mode" && cp -a /fresh /home/guest && launch "$1" --load-extension=/lab/extension
}
clients() {
  mkfifo ctl || return 1
  exec 3<>ctl
  su-exec guest node /lab/exercise.mjs 3>&- <ctl >results 2>&1 &
  driver=$!
  echo init >&3
}
step() {
  echo "$1" >&3
  sleep "${2:-1}"
  tail -10 results
}
export PS1='G> '
