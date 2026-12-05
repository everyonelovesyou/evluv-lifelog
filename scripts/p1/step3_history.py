"""P1 検証 Task 5 Step 3 (履歴の取得) をローカル Supabase で確かめる。

新しいテストユーザーに今日を含む36日分の記録を入れ、履歴 RPC (get_record_history) が
30日単位でページングすること、無効にした項目の過去記録も返すこと (P1-8) を確かめる。

合計・各回の表示の組み立ては、クライアントの buildHistoryCards の Vitest が担う。
画面の見た目は対象外 (履歴ページを一度眺めて確かめる)。

ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/step3_history.py
"""

import datetime
import sys

from local_api import Checker, history, load_ids, new_user, patch, save

DAYS = 36  # 今日を含む日数。1ページ30日 + 続き6日


def run():
    c = Checker("Step 3: 履歴の取得")
    token, _, _ = new_user("step3")
    items, fields = load_ids(token)
    today = datetime.date.today()

    failures = []
    for n in range(DAYS):
        day = (today - datetime.timedelta(days=n)).isoformat()
        for item_key, field_key, value in [
            ("alcohol", "amount", 10),
            ("alcohol", "amount", 15),
            ("toothbrushing", "score", 3),
            ("toothbrushing", "score", 5),
        ]:
            s, b = save(token, items[item_key], [{"field_id": fields[field_key], "value_number": value}], day)
            if s != 200:
                failures.append((day, item_key, s, b))
    if not c.check("36日分の記録を入れられる", not failures, f"失敗 {len(failures)}件 {failures[:3]}"):
        return c

    # 1ページ目: 30日分と has_more = true
    s, rows = history(token)
    days = sorted({r["recorded_on"] for r in rows}, reverse=True) if s == 200 else []
    expected_first = [(today - datetime.timedelta(days=n)).isoformat() for n in range(30)]
    c.check(
        "1ページ目は今日から30日分",
        s == 200 and days == expected_first,
        f"status={s} 日数={len(days)} 範囲={days[-1] if days else None}〜{days[0] if days else None}",
    )
    c.check(
        "1ページ目は has_more = true",
        s == 200 and rows and all(r["has_more"] for r in rows),
        f"has_more={sorted({r['has_more'] for r in rows}) if s == 200 else None}",
    )
    c.check(
        "1ページ目の各日に純アルコール量2件・歯磨き2件が入っている",
        s == 200 and len(rows) == 30 * 4,
        f"行数={len(rows) if s == 200 else None} (期待 120)",
    )

    # 2ページ目: 残り6日分と has_more = false
    oldest = days[-1] if days else None
    s, rows2 = history(token, before=oldest)
    days2 = sorted({r["recorded_on"] for r in rows2}, reverse=True) if s == 200 else []
    expected_second = [(today - datetime.timedelta(days=n)).isoformat() for n in range(30, DAYS)]
    c.check(
        "2ページ目 (もっと見る) は残りの6日分",
        s == 200 and days2 == expected_second,
        f"status={s} 日数={len(days2)} 範囲={days2[-1] if days2 else None}〜{days2[0] if days2 else None}",
    )
    c.check(
        "2ページ目は has_more = false",
        s == 200 and rows2 and not any(r["has_more"] for r in rows2),
        f"has_more={sorted({r['has_more'] for r in rows2}) if s == 200 else None}",
    )

    # 無効にした項目の過去記録も返る (P1-8)
    s, _ = patch(token, "record_items", items["toothbrushing"], {"is_active": False})
    c.check("歯磨きを無効にできる", s == 200, f"status={s}")
    s, rows3 = history(token)
    tooth = [r for r in rows3 if r["item_key"] == "toothbrushing"] if s == 200 else []
    c.check(
        "無効にした歯磨きの過去記録も履歴に返る",
        len(tooth) == 30 * 2,
        f"歯磨きの行数={len(tooth)} (期待 60)",
    )
    return c


if __name__ == "__main__":
    checker = run()
    print("\n" + checker.summary())
    sys.exit(0 if checker.ok else 1)
