# Waits for new recordings and puts them on the site. It touches only static/audio/tests and data/tests.
B=https://raw.githubusercontent.com/tgb885/Bronze-Ielts-Website/transfer
cd ~/bronze-ielts || exit
for i in $(seq 1 400); do
  for n in "$@"; do
    [ -e ~/got/$n ] && continue
    sum=$(curl -sfL $B/$n.md5) || continue
    curl -sfL $B/$n.bin | openssl enc -d -aes-256-cbc -pbkdf2 -pass file:$HOME/.voicepass 2>/dev/null | tar xvf - --wildcards 'static/audio/tests/*.mp3' 'data/tests/*.json' > ~/got/list 2>/dev/null
    have=$(tr '\n' '\0' < ~/got/list | xargs -0 cat | md5sum | cut -d' ' -f1)
    if [ "$have" = "$sum" ]; then touch ~/got/$n /var/www/bronzeielts_pythonanywhere_com_wsgi.py; echo "$(date -u +%H:%M) $n OK $(wc -l < ~/got/list) files"; else echo "$(date -u +%H:%M) $n again"; fi
  done
  left=0; for n in "$@"; do [ -e ~/got/$n ] || left=1; done
  [ $left = 0 ] && { echo ALL DONE; break; }
  sleep 300
done
