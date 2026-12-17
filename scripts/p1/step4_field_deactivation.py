"""P1 検証 Task 5 Step 4 (フィールド無効化の動作) をローカル Supabase で確かめる。

計画の手順1〜8を、新しいテストユーザーとして API で順に実施する。
SQL での is_active 更新は、本人としての REST の更新 (RLS で許可されている) で代える。
手順3 (入力画面で消える) は、入力画面と同じ条件の取得 (fetchActiveItemsWithFields と同じ
フィルタ) で、無効フィールドが返らないことを確かめる。

ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step4_field_deactivation.py
"""

import datetime
import sys

from local_api import Checker, history, load_ids, new_user, patch, request, save

# src/features/records/api.ts の fetchActiveItemsWithFields と同じ条件
INPUT_QUERY = (
    "/rest/v1/record_items?select=item_key,record_fields(field_key)"
    "&is_active=eq.true&record_fields.is_active=eq.true"
)


def values_of(token, record_id):
    status, rows = request(
        "GET",
        f"/rest/v1/record_values?select=field_id,value_bool,value_text&record_id=eq.{record_id}",
        token=token,
    )
    return {r["field_id"]: r for r in rows} if status == 200 else {}


def run():
    c = Checker("Step 4: フィールド無効化")
    token, _, _ = new_user("step4")
    items, fields = load_ids(token)
    today = datetime.date.today().isoformat()

    # 1. daily 項目 (外出) に複数フィールドの値を保存する
    s, record_id = save(
        token,
        items["outing"],
        [
            {"field_id": fields["done"], "value_bool": True},
            {"field_id": fields["note"], "value_text": "無効化前のメモ"},
        ],
        today,
    )
    c.check("1. 外出に「外出した=はい」とメモを保存できる", s == 200, f"status={s}")

    # 2. 値が存在するフィールド (メモ) を無効化する
    s, _ = patch(token, "record_fields", fields["note"], {"is_active": False})
    c.check("2. メモを無効にできる", s == 200, f"status={s}")

    # 3. 入力画面と同じ条件の取得で、メモだけが消えている
    s, rows = request("GET", INPUT_QUERY, token=token)
    outing_fields = next(
        ([f["field_key"] for f in r["record_fields"]] for r in rows if r["item_key"] == "outing"), None
    ) if s == 200 else None
    c.check(
        "3. 入力用の取得で、外出のフィールドはメモが消えて「外出した」だけになる",
        outing_fields == ["done"],
        f"status={s} 外出のフィールド={outing_fields}",
    )

    # 4. 同じ記録対象日で、有効フィールドだけを更新して保存する
    s, record_id2 = save(token, items["outing"], [{"field_id": fields["done"], "value_bool": False}], today)
    c.check(
        "4. 有効フィールドだけで再保存でき、同じ記録が更新される",
        s == 200 and record_id2 == record_id,
        f"status={s} id={record_id2} (期待 {record_id})",
    )

    # 5. 無効化したフィールドの既存値が DB と履歴の両方に残っている
    vals = values_of(token, record_id)
    c.check(
        "5. 無効にしたメモの値が record_values に残り、「外出した」は更新されている",
        vals.get(fields["note"], {}).get("value_text") == "無効化前のメモ"
        and vals.get(fields["done"], {}).get("value_bool") is False,
        f"values={list(vals.values())}",
    )
    s, rows = history(token)
    hist_fields = next((r["fields"] for r in rows if r["record_id"] == record_id), []) if s == 200 else []
    c.check(
        "5. 無効にしたメモの値が履歴にも返る",
        any(f["field_key"] == "note" and f["value_text"] == "無効化前のメモ" for f in hist_fields),
        f"status={s} 履歴のフィールド={[(f['field_key'], f['value_bool'], f['value_text']) for f in hist_fields]}",
    )

    # 6. 必須フィールドを無効化しても、必須チェックで失敗しない
    #    (メモを有効に戻し、必須の「外出した」を無効にして、メモだけで保存する)
    patch(token, "record_fields", fields["note"], {"is_active": True})
    s, _ = patch(token, "record_fields", fields["done"], {"is_active": False})
    s, b = save(token, items["outing"], [{"field_id": fields["note"], "value_text": "必須を無効化した後のメモ"}], today)
    c.check(
        "6. 必須の「外出した」を無効にすると、メモだけで保存できる",
        s == 200,
        f"status={s} body={b}",
    )
    patch(token, "record_fields", fields["done"], {"is_active": True})

    # 7. 無効フィールドの値を含む p_values で直接呼んでも、一意制約違反にならず既存値が保持される
    s, _ = patch(token, "record_fields", fields["note"], {"is_active": False})
    before = values_of(token, record_id).get(fields["note"], {}).get("value_text")
    s, b = save(
        token,
        items["outing"],
        [
            {"field_id": fields["done"], "value_bool": True},
            {"field_id": fields["note"], "value_text": "無効化前の画面からの再送"},
        ],
        today,
    )
    after = values_of(token, record_id).get(fields["note"], {}).get("value_text")
    c.check(
        "7. 無効なメモの値を含めて再送しても成功し、メモの既存値は変わらない",
        s == 200 and before is not None and after == before,
        f"status={s} body={b} メモ: 送信前={before!r} 送信後={after!r}",
    )
    patch(token, "record_fields", fields["note"], {"is_active": True})

    # 8. 存在しない field_id、別項目の field_id はエラーになる
    s, b = save(
        token,
        items["outing"],
        [{"field_id": "00000000-0000-0000-0000-000000000000", "value_bool": True}],
        today,
    )
    c.expect_error("8. 存在しない field_id はエラー", s, b, "not found")
    s, b = save(token, items["outing"], [{"field_id": fields["amount"], "value_number": 1}], today)
    c.expect_error("8. 別項目 (純アルコール量) の field_id はエラー", s, b, "does not belong to item")
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
