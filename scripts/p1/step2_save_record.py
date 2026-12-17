"""P1 検証 Task 5 Step 2 (記録保存の基本動作) をローカル Supabase で確かめる。

実行のたびに新しいテストユーザーを作って確かめる。
ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step2_save_record.py
"""

import datetime
import sys

from local_api import Checker, load_ids, new_user, request, save


def run():
    c = Checker("Step 2: 記録保存の基本動作")
    token, _, _ = new_user("step2")
    items, fields = load_ids(token)
    today = datetime.date.today().isoformat()

    # daily: 初回保存と再保存で同じ record が更新される
    s1, id1 = save(token, items["outing"], [{"field_id": fields["done"], "value_bool": True}], today)
    s2, id2 = save(
        token,
        items["outing"],
        [
            {"field_id": fields["done"], "value_bool": True},
            {"field_id": fields["note"], "value_text": "P1 検証の再保存"},
        ],
        today,
    )
    c.check(
        "daily (外出) の再保存で同じ record が更新される",
        s1 == 200 and s2 == 200 and id1 == id2,
        f"1回目 status={s1} id={id1} / 2回目 status={s2} id={id2}",
    )
    status, values = request(
        "GET", f"/rest/v1/record_values?select=field_id,value_text&record_id=eq.{id2}", token=token
    )
    c.check(
        "再保存で追加したメモが保存されている",
        status == 200
        and any(
            v["field_id"] == fields["note"] and v["value_text"] == "P1 検証の再保存" for v in values
        ),
        f"status={status} values={values}",
    )

    # multiple: 同日に複数保存できる
    s1, id1 = save(token, items["alcohol"], [{"field_id": fields["amount"], "value_number": 10}], today)
    s2, id2 = save(token, items["alcohol"], [{"field_id": fields["amount"], "value_number": 20}], today)
    c.check(
        "multiple (純アルコール量) を同日に2件保存できる",
        s1 == 200 and s2 == 200 and id1 != id2,
        f"1件目 status={s1} id={id1} / 2件目 status={s2} id={id2}",
    )

    # 拒否されるべき保存
    s, b = save(token, items["alcohol"], [], today)
    c.expect_error("必須フィールド不足は拒否される", s, b, "required field amount is missing")

    s, b = save(token, items["alcohol"], [{"field_id": fields["amount"], "value_text": "abc"}], today)
    c.expect_error("値型不一致は拒否される", s, b, "field amount (number) requires value_number")

    s, b = save(token, items["alcohol"], [{"field_id": fields["amount"], "value_number": -1}], today)
    c.expect_error("最小値未満は拒否される", s, b, "is below minimum 0")

    s, b = save(
        token,
        items["outing"],
        [
            {"field_id": fields["done"], "value_bool": True},
            {"field_id": fields["note"], "value_text": "あ" * 101},
        ],
        today,
    )
    c.expect_error("文字数上限超過は拒否される", s, b, "text exceeds max length 100")

    print("(最大値超過は、初期3項目に max_value を持つフィールドがないため対象外)")
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
