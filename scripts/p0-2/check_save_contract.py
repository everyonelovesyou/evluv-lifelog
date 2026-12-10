"""P0-2 (PR #3 指摘3) 検証: 保存時のフィールド構成の照合を確かめる。

save_record は、画面が読み込んだ有効フィールドの ID の一覧 (p_field_ids) を受け取り、
保存の時点の有効フィールドの集合と違えば保存を断る。追加・無効化・再有効化のあとに
古い構成のまま保存すると、構成のメッセージで拒否されることを確かめる。
拒否のあとは、既存の値が残っていることも読み直して確かめる。

新しいテストユーザーとして REST API で操作する。記録対象日は場面ごとに別の日付にする。
ローカル専用。接続先の設定は scripts/p1/local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p0-2/check_save_contract.py
"""

import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "p1"))

from local_api import Checker, insert, load_ids, message_of, new_user, patch, request, save  # noqa: E402

MSG_CONTRACT = "項目の設定が変わりました。画面を読み込み直してから保存してください"
MSG_FIELD_IDS_REQUIRED = "p_field_ids is required"


def run():
    c = Checker("P0-2: 保存時のフィールド構成の照合")
    token, user_id, _ = new_user("p0-2-contract")
    items, fields = load_ids(token)
    today = datetime.date.today()

    def day(n):
        return (today - datetime.timedelta(days=n)).isoformat()

    def get_values(record_id):
        s, b = request(
            "GET",
            f"/rest/v1/record_values?select=field_id,value_text,value_bool,value_number&record_id=eq.{record_id}",
            token=token,
        )
        return b if s == 200 else []

    def add_field(item_id, key, value_type, is_required=False, sort_order=1):
        s, field = insert(
            token,
            "record_fields",
            {
                "item_id": item_id,
                "user_id": user_id,
                "field_key": key,
                "label": key,
                "value_type": value_type,
                "is_required": is_required,
                "sort_order": sort_order,
            },
        )
        assert s == 201, f"フィールド {key} を作れません: {s} {field}"
        return field["id"]

    def set_active(field_id, active):
        s, b = patch(token, "record_fields", field_id, {"is_active": active})
        assert s == 200 and isinstance(b, list) and len(b) == 1, f"有効/無効を切り替えられません: {s} {b}"

    def prepared(name, status, body):
        """場面の準備の保存が通ったかを返す。通らなければ NG として記録する。"""
        if status == 200:
            return True
        c.check(name, False, f"準備の保存に失敗: status={status} message={message_of(body)!r}")
        return False

    outing = items["outing"]
    alcohol = items["alcohol"]
    done, note, amount = fields["done"], fields["note"], fields["amount"]

    # 1. 読み込んだ構成のままなら保存できる
    s, rid = save(
        token,
        outing,
        [{"field_id": done, "value_bool": True}, {"field_id": note, "value_text": "メモ"}],
        day(1),
        field_ids=[done, note],
    )
    c.check(
        "読み込んだ構成のままなら保存できる",
        s == 200 and isinstance(rid, str),
        f"status={s} body={rid}",
    )

    # 2. 任意の「はい / いいえ」を外すと値が消える
    s, item = insert(
        token,
        "record_items",
        {"user_id": user_id, "name": "読書", "item_key": "reading", "frequency": "daily", "sort_order": 10},
    )
    assert s == 201, f"項目 reading を作れません: {s} {item}"
    reading = item["id"]
    pages = add_field(reading, "pages", "number", is_required=True, sort_order=1)
    finished = add_field(reading, "finished", "boolean", sort_order=2)
    s1, r1 = save(
        token,
        reading,
        [{"field_id": pages, "value_number": 10}, {"field_id": finished, "value_bool": True}],
        day(2),
        field_ids=[pages, finished],
    )
    s2, r2 = save(token, reading, [{"field_id": pages, "value_number": 12}], day(2), field_ids=[pages, finished])
    vals = get_values(r1) if s1 == 200 else []
    c.check(
        "任意の「はい / いいえ」を外すと値が消える",
        s1 == 200
        and s2 == 200
        and r1 == r2
        and len(vals) == 1
        and vals[0]["field_id"] == pages
        and vals[0]["value_number"] == 12,
        f"status={s1},{s2} id={r1},{r2} 値={vals}",
    )

    # 3. 再有効化のあとは古い構成での保存が断られる
    s, r3 = save(
        token,
        outing,
        [{"field_id": done, "value_bool": True}, {"field_id": note, "value_text": "メモ"}],
        day(3),
        field_ids=[done, note],
    )
    name = "再有効化のあとは古い構成での保存が断られる"
    if prepared(name, s, r3):
        set_active(note, False)
        stale = [done]
        set_active(note, True)
        s, b = save(token, outing, [{"field_id": done, "value_bool": False}], day(3), field_ids=stale)
        c.expect_error(name, s, b, MSG_CONTRACT)
        vals = get_values(r3)
        c.check(
            f"{name} (note の値が残っている)",
            any(v["field_id"] == note and v["value_text"] == "メモ" for v in vals)
            and any(v["field_id"] == done and v["value_bool"] is True for v in vals),
            f"値={vals}",
        )

    # 4. 追加のあとは古い構成での保存が断られる
    stale = [pages, finished]
    s, r4 = save(
        token,
        reading,
        [{"field_id": pages, "value_number": 20}, {"field_id": finished, "value_bool": True}],
        day(4),
        field_ids=stale,
    )
    memo = None
    name = "追加のあとは古い構成での保存が断られる"
    if prepared(name, s, r4):
        memo = add_field(reading, "memo", "text", sort_order=3)
        s, b = save(token, reading, [{"field_id": pages, "value_number": 21}], day(4), field_ids=stale)
        c.expect_error(name, s, b, MSG_CONTRACT)
        vals = get_values(r4)
        c.check(
            f"{name} (既存の値が残っている)",
            len(vals) == 2
            and any(v["field_id"] == pages and v["value_number"] == 20 for v in vals)
            and any(v["field_id"] == finished and v["value_bool"] is True for v in vals),
            f"値={vals}",
        )

    # 5. 無効化のあとは古い構成での保存が断られる
    name = "無効化のあとは古い構成での保存が断られる"
    if memo is None:
        c.check(name, False, "前の場面で memo を追加できていないため確かめられません")
    else:
        stale = [pages, finished, memo]
        set_active(memo, False)
        s, b = save(token, reading, [{"field_id": pages, "value_number": 30}], day(5), field_ids=stale)
        c.expect_error(name, s, b, MSG_CONTRACT)

    # 6. 複数回の項目でも照合される
    stale = [amount]
    add_field(alcohol, "glass", "number", sort_order=2)
    s, b = save(token, alcohol, [{"field_id": amount, "value_number": 20}], day(6), field_ids=stale)
    c.expect_error("複数回の項目でも照合される", s, b, MSG_CONTRACT)

    # 7. 構成の一覧がないと断られる
    s, b = request(
        "POST",
        "/rest/v1/rpc/save_record",
        {
            "p_item_id": outing,
            "p_recorded_on": day(7),
            "p_field_ids": None,
            "p_values": [{"field_id": done, "value_bool": True}],
        },
        token=token,
    )
    c.check(
        "構成の一覧がないと断られる",
        400 <= s < 500 and MSG_FIELD_IDS_REQUIRED in (message_of(b) or ""),
        f"status={s} message={message_of(b)!r} (期待: 400 番台で {MSG_FIELD_IDS_REQUIRED!r} を含む)",
    )
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
