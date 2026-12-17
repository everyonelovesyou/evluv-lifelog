"""P1 検証 Task 5 Step 7 (daily の同時保存、P1-5) をローカル Supabase で確かめる。

同じ daily 項目 (外出) の同じ記録対象日へ、2本の保存をほぼ同時に送る。これを日を変えて
数回くり返し、どの回も記録が1件だけで、値が壊れていないことを確かめる。
片方が失敗した場合はそのエラー文を表示する (利用者に見せて理解できるかの判断材料)。
失敗そのものは NG にしない。計画の判断基準は「重複行が作られないこと」と
「理解不能な状態を残さないこと」のため。

ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step7_concurrent_daily.py
"""

import datetime
import sys
import threading

from local_api import Checker, load_ids, message_of, new_user, request, save

ROUNDS = 10


def run():
    c = Checker("Step 7: daily の同時保存")
    token, _, _ = new_user("step7")
    items, fields = load_ids(token)
    today = datetime.date.today()

    errors = []
    bad_rounds = []
    for n in range(ROUNDS):
        day = (today - datetime.timedelta(days=n)).isoformat()
        barrier = threading.Barrier(2)
        results = [None, None]

        def send(i, note):
            barrier.wait()
            results[i] = save(
                token,
                items["outing"],
                [
                    {"field_id": fields["done"], "value_bool": True},
                    {"field_id": fields["note"], "value_text": note},
                ],
                day,
            )

        threads = [threading.Thread(target=send, args=(i, f"同時保存{i}")) for i in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        for s, b in results:
            if s != 200:
                errors.append((day, s, message_of(b)))

        st, rows = request(
            "GET",
            f"/rest/v1/records?select=id,record_values(field_id,value_bool,value_text)"
            f"&item_id=eq.{items['outing']}&recorded_on=eq.{day}",
            token=token,
        )
        values = rows[0]["record_values"] if st == 200 and len(rows) == 1 else []
        by_field = {v["field_id"]: v for v in values}
        intact = (
            st == 200
            and len(rows) == 1
            and len(values) == 2
            and by_field.get(fields["done"], {}).get("value_bool") is True
            and by_field.get(fields["note"], {}).get("value_text") in ("同時保存0", "同時保存1")
        )
        if not intact:
            bad_rounds.append((day, st, rows))

    c.check(
        f"{ROUNDS}回の同時保存のどれも、記録は1件で値 (外出した・メモ) が揃っている",
        not bad_rounds,
        f"崩れた回={bad_rounds[:3]}",
    )
    print(f"      保存に失敗した側: {len(errors)}件 / {ROUNDS * 2}件")
    for day, s, message in errors:
        print(f"        {day} status={s} message={message!r}")
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
