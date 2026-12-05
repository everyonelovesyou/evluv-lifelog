"""P1 検証 Task 5 Step 3 (履歴の表示) 用に、ローカルへ過去35日分の記録を入れる。

履歴ページは30日単位でページングするため、今日と合わせて36日分の記録があれば
「もっと見る」で31日目以降が読み込まれることを確かめられる。

入れる記録 (1日あたり):
    純アルコール量: 10g と 15g の2件 (履歴では合計 25g と表示されるはず)
    歯磨き: 3点 と 5点 の2件 (履歴では各回が並ぶはず)
    外出: 偶数日前だけ「外出した=はい」

ローカル専用。接続先とテストユーザーの設定は local_api.py を参照。
二重に入れないよう、35日前に記録が既にあれば何もせず終了する。

使い方 (リポジトリのルートから):
    python scripts/p1/step3_seed_history.py
"""

import datetime
import sys

from local_api import EMAIL, URL, load_ids, login, request, save

DAYS = 35


def main():
    token = login()
    items, fields = load_ids(token)
    today = datetime.date.today()
    oldest = (today - datetime.timedelta(days=DAYS)).isoformat()

    status, existing = request(
        "GET", f"/rest/v1/records?select=id&recorded_on=eq.{oldest}", token=token
    )
    if status != 200:
        sys.exit(f"既存記録を確認できませんでした: {status} {existing}")
    if existing:
        print(f"{oldest} に記録が既にあるため、投入済みとみなして終了します。")
        return

    print(f"接続先: {URL} / ユーザー: {EMAIL}")
    print(f"{oldest} から {DAYS}日分の記録を入れます。")
    failures = []
    for n in range(1, DAYS + 1):
        day = (today - datetime.timedelta(days=n)).isoformat()
        calls = [
            (items["alcohol"], [{"field_id": fields["amount"], "value_number": 10}]),
            (items["alcohol"], [{"field_id": fields["amount"], "value_number": 15}]),
            (items["toothbrushing"], [{"field_id": fields["score"], "value_number": 3}]),
            (items["toothbrushing"], [{"field_id": fields["score"], "value_number": 5}]),
        ]
        if n % 2 == 0:
            calls.append((items["outing"], [{"field_id": fields["done"], "value_bool": True}]))
        for item_id, values in calls:
            s, b = save(token, item_id, values, day)
            if s != 200:
                failures.append((day, s, b))

    if failures:
        for day, s, b in failures:
            print(f"失敗: {day} status={s} body={b}")
        sys.exit(1)
    print("完了しました。")


if __name__ == "__main__":
    main()
