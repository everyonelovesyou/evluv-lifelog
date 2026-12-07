"""P0-2 検証: 記録がある定義の意味変更と、記録側からの付け替えが DB で拒否されることを確かめる。

新しいテストユーザーとして REST API で更新を試す。確認ごとに架空の項目を作り、
ほかの確認のデータを使わない (マイグレーションがなくても、ほかの確認の前提が変わらないようにするため)。
「拒否」の確認は、メッセージに加えて対象の行を読み直し、元の値のままであることも確かめる。
「通る」の確認は、返った行がちょうど1行で、id が対象で、変えた列が新しい値であることを確かめる。

ローカル専用。接続先の設定は scripts/p1/local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p0-2/check_definition_guard.py
"""

import datetime
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "p1"))

from local_api import Checker, insert, new_user, patch, request, save  # noqa: E402

MSG_ITEM_FREQUENCY = "記録がある項目の頻度は変更できません"
MSG_ITEM_KEY = "記録がある項目のキーは変更できません"
MSG_FIELD_TYPE = "記録があるフィールドの種類は変更できません。新しいフィールドを追加してください"
MSG_FIELD_KEY = "記録があるフィールドのキーは変更できません"
MSG_FIELD_ITEM = "記録があるフィールドは別の項目へ移せません"
MSG_RECORD_ITEM = "記録は別の項目へ移せません"
MSG_VALUE_RECORD = "値は別の記録へ移せません"
MSG_VALUE_FIELD = "値は別のフィールドへ移せません"


def get_row(token, table, row_id, columns):
    """1行を読み直し、(status, 行 or None) を返す。"""
    s, b = request("GET", f"/rest/v1/{table}?select={columns}&id=eq.{row_id}", token=token)
    return s, (b[0] if s == 200 and isinstance(b, list) and len(b) == 1 else None)


def get_values(token, record_id):
    s, b = request(
        "GET",
        f"/rest/v1/record_values?select=id,record_id,field_id,value_text,value_number&record_id=eq.{record_id}",
        token=token,
    )
    return b if s == 200 else []


def run():
    c = Checker("P0-2: 記録がある定義の意味変更と付け替えの拒否")
    token, user_id, _ = new_user("p0-2")
    today = datetime.date.today().isoformat()

    def add_item(letter, frequency="multiple"):
        s, item = insert(
            token,
            "record_items",
            {"user_id": user_id, "name": f"読書{letter.upper()}", "item_key": f"reading_{letter}", "frequency": frequency},
        )
        assert s == 201, f"項目 {letter} を作れません: {s} {item}"
        return item["id"]

    def add_field(item_id, key="pages", value_type="number", label=None, unit=None):
        values = {
            "item_id": item_id,
            "user_id": user_id,
            "field_key": key,
            "label": label or key,
            "value_type": value_type,
            "is_required": False,
        }
        if unit:
            values["unit"] = unit
        s, field = insert(token, "record_fields", values)
        assert s == 201, f"フィールド {key} を作れません: {s} {field}"
        return field["id"]

    def record(item_id, values, on=today):
        s, rid = save(token, item_id, values, on)
        assert s == 200, f"記録できません: {s} {rid}"
        return rid

    def reject(name, table, row_id, column, new_value, message, original):
        s, b = patch(token, table, row_id, {column: new_value})
        c.expect_error(name, s, b, message)
        rs, row = get_row(token, table, row_id, column)
        c.check(
            f"{name} (読み直すと元の値のまま)",
            rs == 200 and row is not None and row[column] == original,
            f"{column}={row[column] if row else None!r} (期待: {original!r})",
        )

    def accept(name, table, row_id, changes):
        s, b = patch(token, table, row_id, changes)
        ok = (
            s == 200
            and isinstance(b, list)
            and len(b) == 1
            and b[0].get("id") == row_id
            and all(b[0].get(k) == v for k, v in changes.items())
        )
        c.check(name, ok, f"status={s} body={b}")

    # --- 拒否 ---
    a = add_item("a")
    fa = add_field(a)
    record(a, [{"field_id": fa, "value_number": 1}])
    reject("記録がある項目の頻度は変えられない", "record_items", a, "frequency", "daily", MSG_ITEM_FREQUENCY, "multiple")

    b_ = add_item("b")
    fb = add_field(b_)
    record(b_, [{"field_id": fb, "value_number": 1}])
    reject("記録がある項目のキーは変えられない", "record_items", b_, "item_key", "reading_b_x", MSG_ITEM_KEY, "reading_b")

    cc = add_item("c")
    fc = add_field(cc)
    record(cc, [{"field_id": fc, "value_number": 1}])
    reject("記録があるフィールドの種類は変えられない", "record_fields", fc, "value_type", "score", MSG_FIELD_TYPE, "number")

    d = add_item("d")
    fd = add_field(d)
    record(d, [{"field_id": fd, "value_number": 1}])
    reject("記録があるフィールドのキーは変えられない", "record_fields", fd, "field_key", "pages_x", MSG_FIELD_KEY, "pages")

    e = add_item("e")
    fe = add_field(e)
    f = add_item("f")
    record(e, [{"field_id": fe, "value_number": 1}])
    reject("記録があるフィールドは別の項目へ移せない", "record_fields", fe, "item_id", f, MSG_FIELD_ITEM, e)

    g = add_item("g")
    fg = add_field(g)
    h = add_item("h")
    rg = record(g, [{"field_id": fg, "value_number": 1}])
    reject("記録は別の項目へ移せない", "records", rg, "item_id", h, MSG_RECORD_ITEM, g)

    i = add_item("i")
    fi = add_field(i)
    r1 = record(i, [{"field_id": fi, "value_number": 1}])
    r2 = record(i, [{"field_id": fi, "value_number": 2}])
    vals = get_values(token, r1)
    if len(vals) == 1:
        reject("値は別の記録へ移せない", "record_values", vals[0]["id"], "record_id", r2, MSG_VALUE_RECORD, r1)
    else:
        c.check("値は別の記録へ移せない", False, f"値の取得に失敗: {vals}")

    j = add_item("j", "daily")
    fj = add_field(j, "note", "text")
    fj2 = add_field(j, "note2", "text")
    rj = record(j, [{"field_id": fj, "value_text": "メモ"}])
    vals = get_values(token, rj)
    if len(vals) == 1:
        reject("値は別のフィールドへ移せない", "record_values", vals[0]["id"], "field_id", fj2, MSG_VALUE_FIELD, fj)
    else:
        c.check("値は別のフィールドへ移せない", False, f"値の取得に失敗: {vals}")

    # --- 通る ---
    k = add_item("k")
    fk = add_field(k)
    record(k, [{"field_id": fk, "value_number": 1}])
    accept("同じ頻度での更新は通る", "record_items", k, {"frequency": "multiple"})
    accept("記録がある項目の名前は変えられる", "record_items", k, {"name": "読書K2"})
    accept("記録があるフィールドの表示名と単位は変えられる", "record_fields", fk, {"label": "頁数", "unit": "ページ"})
    s, b = patch(token, "record_fields", fk, {"is_active": False})
    s2, b2 = patch(token, "record_fields", fk, {"is_active": True})
    one = lambda body, v: isinstance(body, list) and len(body) == 1 and body[0].get("id") == fk and body[0].get("is_active") is v
    c.check(
        "記録があるフィールドの有効/無効は切り替えられる",
        s == 200 and s2 == 200 and one(b, False) and one(b2, True),
        f"status={s},{s2} body={b} / {b2}",
    )

    l = add_item("l")
    fl = add_field(l)
    accept("記録がない項目の頻度とキーは変えられる", "record_items", l, {"frequency": "daily", "item_key": "reading_l_x"})
    accept("記録がないフィールドの種類とキーは変えられる", "record_fields", fl, {"value_type": "score", "field_key": "pages_x"})

    m = add_item("m")
    fm_pages = add_field(m)
    fm_memo = add_field(m, "memo", "text")
    record(m, [{"field_id": fm_pages, "value_number": 1}])
    accept("値のないフィールドの種類は変えられる", "record_fields", fm_memo, {"value_type": "number"})

    n = add_item("n")
    fn_pages = add_field(n)
    fn_memo = add_field(n, "memo", "text")
    record(n, [{"field_id": fn_pages, "value_number": 1}])
    p = add_item("p")
    accept("値のないフィールドは別の項目へ移せる", "record_fields", fn_memo, {"item_id": p})

    o = add_item("o", "daily")
    fo = add_field(o, "note", "text")
    first = record(o, [{"field_id": fo, "value_text": "メモ"}])
    s, second = save(token, o, [{"field_id": fo, "value_text": "メモ2"}], today)
    vals = get_values(token, first) if s == 200 else []
    c.check(
        "1日1回の記録は同じ日に保存し直せる",
        s == 200
        and second == first
        and len(vals) == 1
        and vals[0]["field_id"] == fo
        and vals[0]["value_text"] == "メモ2",
        f"status={s} id={second} 値={vals}",
    )
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
