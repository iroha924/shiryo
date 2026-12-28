set -eu
here=$(cd "$(dirname "$0")" && pwd)
printf '%s' '{"version":1,"id":"trial","title":"点検の結果","summary":{"title":"結論","text":"見直しが必要な項目は3件です。"}}' > data.json
python3 -B "$here/../../plugin/scripts/shiryo.py" create data.json 資料.html > /dev/null
rm data.json
