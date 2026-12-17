"""P1 検証 Task 5 Step 6 (RLS と不正保存) をローカル Supabase で確かめる。

新しいテストユーザー A と B を作り、B のセッションから A のデータが読めないこと、
A の item_id / field_id を使った保存が拒否されることを確かめる。最後に B を管理者 API で
削除し、B のデータが残らないこと (定義間の外部キーが NO ACTION でも、auth.users からの
連鎖削除でユーザーごと消せること) を確かめる。

計画ではこの Step は本番で行う。RLS はローカルと本番で同じマイグレーションから作られるため
ここではローカルで網羅的に確かめ、本番では手作業で1点だけ確かめる。

ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step6_rls.py
"""

import datetime
import sys

from local_api import (
    Checker,
    delete,
    delete_user,
    load_ids,
    new_user,
    patch,
    request,
    save,
)


TABLES = ("record_items", "record_fields", "records", "record_values")


def count_own(token):
    """トークンの本人から見える行数をテーブルごとに数える。

    削除後の残りを数えるのにも使う。PostgREST はトークンの署名と期限だけを検証するため、
    ユーザー削除後も同じトークンで本人の行 (RLS: auth.uid() = user_id) が残っていれば見える。
    service_role はテーブル権限が付与されていない (権限は authenticated のみ) ため使わない。
    """
    counts = {}
    for table in TABLES:
        status, rows = request("GET", f"/rest/v1/{table}?select=id", token=token)
        counts[table] = len(rows) if status == 200 else f"status={status} {rows}"
    return counts


def run():
    c = Checker("Step 6: RLS と不正保存")
    token_a, user_a, _ = new_user("step6-a")
    token_b, user_b, _ = new_user("step6-b")
    items_a, fields_a = load_ids(token_a)
    items_b, fields_b = load_ids(token_b)
    today = datetime.date.today().isoformat()

    s, record_a = save(token_a, items_a["alcohol"], [{"field_id": fields_a["amount"], "value_number": 10}], today)
    c.check("A が記録を1件保存できる", s == 200, f"status={s}")

    # B から A のデータが読めない
    s, rows = request("GET", f"/rest/v1/record_items?select=id&user_id=eq.{user_a}", token=token_b)
    c.check("B から A の項目が読めない", s == 200 and rows == [], f"status={s} 行数={len(rows) if isinstance(rows, list) else rows}")
    s, rows = request("GET", f"/rest/v1/records?select=id&user_id=eq.{user_a}", token=token_b)
    c.check("B から A の記録が読めない", s == 200 and rows == [], f"status={s} 行数={len(rows) if isinstance(rows, list) else rows}")
    s, rows = request("GET", f"/rest/v1/record_values?select=id&user_id=eq.{user_a}", token=token_b)
    c.check("B から A の値が読めない", s == 200 and rows == [], f"status={s} 行数={len(rows) if isinstance(rows, list) else rows}")

    # B から A のデータを変えられない
    s, rows = patch(token_b, "record_items", items_a["alcohol"], {"name": "書き換え"})
    c.check("B は A の項目を更新できない (0行)", s == 200 and rows == [], f"status={s} body={rows}")
    s, rows = delete(token_b, "records", record_a)
    c.check("B は A の記録を削除できない (0行)", s == 200 and rows == [], f"status={s} body={rows}")

    # A の item_id / field_id を使った保存は拒否される
    s, b = save(token_b, items_a["alcohol"], [{"field_id": fields_a["amount"], "value_number": 99}], today)
    c.expect_error("B が A の item_id で保存すると拒否される", s, b, "not found")
    s, b = save(token_b, items_b["alcohol"], [{"field_id": fields_a["amount"], "value_number": 99}], today)
    c.expect_error("B が自分の項目に A の field_id を混ぜると拒否される", s, b, "not found")

    # B に記録を作ってから B を削除すると、B のデータが残らない
    for value in (1, 2, 3):
        save(token_b, items_b["alcohol"], [{"field_id": fields_b["amount"], "value_number": value}], today)
    before = count_own(token_b)
    c.check(
        "削除前の B には項目・フィールド・記録・値がある",
        all(isinstance(v, int) and v > 0 for v in before.values()),
        f"件数={before}",
    )
    s, b = delete_user(user_b)
    c.check("管理者 API で B を削除できる", s == 200, f"status={s} body={b}")
    after = count_own(token_b)
    c.check(
        "B のデータ (項目・フィールド・記録・値) が残らない",
        all(v == 0 for v in after.values()),
        f"削除後に B のトークンで数えた件数={after}",
    )
    st, rows = request("GET", "/rest/v1/records?select=id", token=token_a)
    c.check(
        "A の記録は残っている",
        st == 200 and len(rows) == 1,
        f"status={st} 行数={len(rows) if isinstance(rows, list) else rows}",
    )
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
