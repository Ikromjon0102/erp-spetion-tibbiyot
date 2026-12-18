#!/bin/bash
# isp_ranges.txt dagi har tarmoqqa 7091/tcp ni ochadi («hikgw-isp» izohi bilan), ro'yxatda yo'q eski «hikgw-isp» qoidalarini olib tashlaydi.
set -euo pipefail
LIST="${1:-$(dirname "$0")/isp_ranges.txt}"
want=$(grep -vE '^\s*(#|$)' "$LIST" | sort -u)
have=$(ufw status | awk '/^7091\/tcp/ && /# hikgw-isp/ {print $3}' | sort -u)
for n in $want; do grep -qxF "$n" <<<"$have" || { ufw allow from "$n" to any port 7091 proto tcp comment hikgw-isp >/dev/null; echo "ochildi $n"; }; done
for n in $have; do grep -qxF "$n" <<<"$want" || { ufw delete allow from "$n" to any port 7091 proto tcp >/dev/null; echo "yopildi $n"; }; done
