"""P1 検証 Task 5 Step 5 (定義の物理削除が拒否されること) をローカル Supabase で確かめる。

新しいテストユーザーとして、REST API で項目・フィールドの削除を試す (RLS で本人の削除は
許可されているため、拒否するのは外部キー NO ACTION だけになる)。

ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step5_delete_protection.py
"""

import datetime
import sys

from local_api import Checker, delete, insert, load_ids, new_user, save

FK_VIOLATION = "violates foreign key constraint"


def run():
    c = Checker("Step 5: 定義の物理削除の拒否")
    token, user_id, _ = new_user("step5")
    items, fields = load_ids(token)
    today = datetime.date.today().isoformat()

    s, _ = save(token, items["alcohol"], [{"field_id": fields["amount"], "value_number": 10}], today)
    c.check("純アルコール量に記録を1件入れる", s == 200, f"status={s}")

    # 記録のある項目・フィールドは削除できない
    s, b = delete(token, "record_items", items["alcohol"])
    c.expect_error("記録のある項目 (純アルコール量) の削除は拒否される", s, b, FK_VIOLATION)
    s, b = delete(token, "record_fields", fields["amount"])
    c.expect_error("値のあるフィールド (摂取量) の削除は拒否される", s, b, FK_VIOLATION)

    # 記録のない項目でも、フィールドが残っていれば削除できない
    s, item = insert(
        token,
        "record_items",
        {"user_id": user_id, "name": "削除テスト", "item_key": "p1_delete_test", "frequency": "multiple"},
    )
    c.check("記録のない項目を追加できる", s == 201, f"status={s} body={item}")
    s, field = insert(
        token,
        "record_fields",
        {
            "item_id": item["id"],
            "user_id": user_id,
            "field_key": "value",
            "label": "値",
            "value_type": "number",
        },
    )
    c.check("その項目にフィールドを追加できる", s == 201, f"status={s} body={field}")
    s, b = delete(token, "record_items", item["id"])
    c.expect_error("フィールドが残る項目の削除は拒否される", s, b, FK_VIOLATION)

    # 後片付けを兼ねて、フィールド → 項目の順なら削除できることを確かめる
    s, b = delete(token, "record_fields", field["id"])
    c.check("記録のないフィールドは削除できる", s == 200 and len(b) == 1, f"status={s} 削除行数={len(b) if isinstance(b, list) else b}")
    s, b = delete(token, "record_items", item["id"])
    c.check("フィールドのなくなった項目は削除できる", s == 200 and len(b) == 1, f"status={s} 削除行数={len(b) if isinstance(b, list) else b}")
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
