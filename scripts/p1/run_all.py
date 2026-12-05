"""P1 検証 Task 5 の Step 2〜7 をまとめて実行し、Step ごとの結果を出す。

Step 1 (db reset) と、画面の見た目・本番での確認は対象外。
ローカル専用。接続先の設定は local_api.py を参照。

使い方 (リポジトリのルートから):
    python scripts/p1/run_all.py
"""

import sys

import step2_save_record
import step3_history
import step4_field_deactivation
import step5_delete_protection
import step6_rls
import step7_concurrent_daily

STEPS = [
    step2_save_record,
    step3_history,
    step4_field_deactivation,
    step5_delete_protection,
    step6_rls,
    step7_concurrent_daily,
]


def main():
    checkers = [step.run() for step in STEPS]
    print("\n=== まとめ ===")
    for checker in checkers:
        print(f"[{'OK' if checker.ok else 'NG'}] {checker.summary()}")
    sys.exit(0 if all(c.ok for c in checkers) else 1)


if __name__ == "__main__":
    main()
