# 項目定義の編集画面と P0-2 実装計画

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** DB が表せる項目の形をすべて画面から作れるようにし (項目は名前・キー・頻度で作成し、詳細画面 `/items/:id` でフィールドを1つずつ追加する)、記録済み定義の意味が変わる更新を DB で拒否する。

**Architecture:** DB はトリガー4つを足すマイグレーションで、記録がある定義の意味変更 (`record_items` / `record_fields` の `before update`) と、記録側からの付け替え (`records` / `record_values` の `before update`、PR #3 指摘2) を拒否する。もう1本のマイグレーションで、保存と定義の変更を行ロックで直列化し、`save_record` に画面が読み込んだフィールド構成の照合を足す (PR #3 指摘1・3)。フロントは入力検証と insert 値の組み立てを純粋関数に切り出して vitest で固め、Supabase への書き込みはすべて1回の insert / update で完結させる。記録画面は `buildSaveValues` の「はい / いいえ」の扱いと、保存時に読み込んだ有効フィールドの ID を渡すことだけを変える。

**Tech Stack:** React 19 + TypeScript + Vite + react-router-dom 7 / Supabase (PostgreSQL・PostgREST・RLS) / vitest / biome / Python 標準ライブラリ (DB 検証スクリプト) / Node.js + `pg` (2接続を操る同時実行の検証)

**Spec:** `docs/superpowers/specs/2026-12-06-item-definition-editor-design.md`

## Global Constraints

- 作業ブランチは `feature/item-definition-editor` (`develop` から作成済み)。コミットはエージェントが行う。push は、そのたびにユーザーの許可を得てからエージェントが行う。
- `develop` への取り込みは、設計と計画のレビューに使った既存の draft PR #3 を経由する (新しい PR は作らない)。PR の本文の更新と draft の解除はユーザーの許可を得てから行い、マージはユーザーが行う。PR のマージで `develop` が更新されると、マイグレーションが本番へ適用される。
- ローカル Supabase の起動・停止 (`npm run db:start` / `npm run db:stop`) と `npm run db:reset` はエージェントが行ってよい。それ以外の docker CLI の直接操作はユーザーに依頼する。
- DB は `text + CHECK` の流儀 (enum は使わない)。関数は `set search_path = ''` を付ける。トリガー関数は `security definer` にしない。
- テーブルの形は変えない。`save_record` の引数追加 (Task 1B) に伴い、`src/types/database.ts` を `npm run db:types` で再生成する。それ以外の再生成は不要。
- 作成後に画面で変更できるのは、項目の名前と、フィールドの表示名・単位だけ。項目のキー・頻度、フィールドのキー・種類・必須・下限上限・文字数上限・集約方法の編集欄は、記録の有無にかかわらず出さない。
- 書き込みはすべて1回の insert / update で完結させる (半端な定義を残さない)。
- 公開リポジトリのため、コード・テスト・コメント・コミットに個人の記録項目名を書かない。例は初期3項目 (外出 `outing` / 純アルコール量 `alcohol` / 歯磨き `tooth_brushing`) か、架空の例 (「読書」`reading` など) に限る。
- 日本語表記: 丸括弧は半角 `()`、日本語と数字の間にスペースを入れない、英字と日本語の間に半角スペース。
- コミットメッセージの末尾に `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` を付ける。

## Review Focus

- 種類を数値から切り替えたとき: フォームで「数値」にして下限・単位・集約を入れた後に「テキスト」へ切り替えると、隠れた入力値が送信に残りうる。送信値では対象外の種類の設定が null / `none` になること (Task 3 のテスト `drops numeric settings when value type is text`)。
- 0 や空白だけの入力: 下限 `"0"` は有効な値として送られ、空白だけ `"  "` は未入力 (null) として扱われること (Task 3 のテスト `keeps zero as a bound` / `treats blank bounds as null`)。
- 範囲の端の入力: `1e309` のように無限大になる下限・上限は不正とし、文字数の上限は `2147483647` まで通して `2147483648` を断ること (Task 3 のテスト `rejects bounds that overflow to infinity` / `accepts max length up to the integer limit`)。
- 項目キーの書式: 項目キーも送信時に `parseKey` で確かめること。入力欄の `pattern` は `v` フラグで文法エラーにならない形であること (Task 3 のテスト `input pattern accepts the same keys under the v flag`、Task 5 Step 2)。前後に空白のあるキーは、`parseKey` もブラウザの `pattern` も同じく拒否すること (Task 3 のテスト `rejects surrounding spaces like the input pattern`、PR #3 再レビュー指摘7′)。
- 合否は結果で判定する: 「通る」の確認は、返った1行の `id` と列の値で判定し、何も更新されない `[]` を成功と数えないこと。「拒否」の確認は、拒否のあとに元の値のままであることまで確かめること。負例は確認ごとに独立したデータで行うこと (Task 1 Step 2、PR #3 指摘9)。
- 値を変えない更新: 記録がある項目に、頻度を同じ値で PATCH しても拒否されないこと。画面の名前変更などで PostgREST が同値を送っても壊れないため (Task 1 の検証 `同じ頻度での更新は通る`)。
- 記録があるフィールドの再有効化: 一度無効にしたフィールドを再び有効にできること (Task 1 の検証 `記録があるフィールドの有効/無効は切り替えられる`)。
- 付け替えの拒否と日次の再保存: 記録の項目、値の記録・フィールドの付け替えは拒否されるが、1日1回の項目を同じ日に保存し直す通常の操作は通ること (Task 1 の検証 `値は別のフィールドへ移せない` / `1日1回の記録は同じ日に保存し直せる`)。
- 1日1回の項目で任意の「はい / いいえ」を外して保存し直す: 送信値にそのフィールドが含まれず、`save_record` によって以前の「はい」が消えること (Task 2 のテスト `omits optional boolean when unchecked`)。照合で断られないこと (Task 1B の検証 `任意の「はい / いいえ」を外すと値が消える`)。
- ロックのあとで読む: `save_record` の頻度の分岐と構成の照合は、ロックを取ったあとに読んだ値で行うこと。保存と定義の変更のどちらが先でも、定義と記録が食い違わないこと (Task 1B の検証 `保存が先なら定義の変更は拒否される` / `定義の変更が先なら新しい頻度で保存される`)。定義の変更が先の場面では、結果の頻度だけでなく、保存が入口で待っていたこと (`records` のロックを持たずに待っていたこと) まで確かめていること。`save_record` を経由しない値の直接書き込みも、`validate_record_value` のロックで種類の変更と直列化されること (Task 1B の検証 `値の直接書き込みが先なら種類の変更は拒否される`、PR #3 再レビュー指摘1′)。
- 照合のあとのフィールド追加・移動: 保存が照合を通って確定する前に、その項目へフィールドを追加したり、別の項目から移したりすると、保存の確定まで待たされること。新しいフィールドの行は保存の入口でロックできないので、親の項目の行で止めていること (Task 1B の検証 `照合のあとのフィールド追加は保存の確定まで待たされる` / `照合のあとの移し先への移動は保存の確定まで待たされる`、PR #3 再レビュー指摘3′)。
- 古い画面からの保存: 読み込んだあとでフィールドを再有効化すると、古い構成での保存が断られ、過去の値が残ること (Task 1B の検証 `再有効化のあとは古い構成での保存が断られる`)。
- 値のない記録の履歴: フィールドが0個の項目の記録が、履歴に項目名と「記録あり」で出ること。値のある記録と同じ日に混ざっても「記録あり」を足さないこと (Task 2B のテスト)。
- 詳細画面の読み込みの失敗: 定義の取得に失敗したときに「項目が見つかりません」と出さないこと。保存後の取り直しの失敗は、保存の失敗と区別して出すこと (Task 4 Step 4)。
- DB のエラーの文言が画面に届く: supabase-js の RPC・insert・update は、失敗をただのオブジェクト (`Error` ではない) で返す。そのまま投げると、画面の `err instanceof Error` を通らず、汎用のメッセージになる。この計画で足す・変える書き込みの関数は、`toError` で `Error` に包み直してから投げること。構成の不一致で断られた保存に、再読み込みの案内が出ること (Task 1B Step 10、Task 6 Step 5、PR #3 3巡目指摘15)。

---

## ファイル構成

| ファイル | 役割 | 操作 |
|---|---|---|
| `supabase/migrations/<timestamp>_guard_recorded_definition_changes.sql` | 記録済み定義の意味変更と、記録側からの付け替えを拒否するトリガー | 新規 (`npm run db:migration guard_recorded_definition_changes`) |
| `scripts/p0-2/check_definition_guard.py` | トリガーの検証 (ローカル専用) | 新規 |
| `supabase/migrations/<timestamp>_serialize_record_saves.sql` | 保存と定義の変更の直列化 (フィールドの追加・移動を含む)、`save_record` のフィールド構成の照合 | 新規 (`npm run db:migration serialize_record_saves`) |
| `scripts/p0-2/check_save_contract.py` | フィールド構成の照合の検証 (ローカル専用) | 新規 |
| `scripts/p0-2/check_concurrent_save.mjs` | 保存と定義の変更の直列化の検証 (2接続、ローカル専用) | 新規 |
| `scripts/p1/local_api.py` | `save()` が `p_field_ids` を渡す | 変更 |
| `package.json` / `package-lock.json` | `pg` を devDependency に追加 | 変更 |
| `src/types/database.ts` | `save_record` の引数追加に伴う再生成 | 変更 (`npm run db:types`) |
| `src/lib/supabase/toError.ts` | supabase-js が返すエラー (ただのオブジェクト) を `Error` に包み直す | 新規 |
| `src/lib/supabase/toError.test.ts` | 上記のテスト | 新規 |
| `src/features/records/api.ts` / `useTodayRecords.ts` / `RecordItemCard.tsx` | 保存時に、読み込んだ有効フィールドの ID を渡す。保存のエラーを `toError` で包み直す | 変更 |
| `src/features/records/buildSaveValues.ts` | 任意の「はい / いいえ」はチェック時だけ送る | 変更 |
| `src/features/records/buildSaveValues.test.ts` | 上記のテスト | 新規 |
| `src/features/records/buildHistoryCards.ts` | 値のない記録を履歴に「記録あり」と出す | 変更 |
| `src/features/records/buildHistoryCards.test.ts` | 上記のテスト (既存のテストの期待値を書き換える) | 変更 |
| `src/features/record-items/keyRules.ts` | 項目とフィールドで共通のキーの確かめ、入力欄の `pattern` の値 | 新規 |
| `src/features/record-items/keyRules.test.ts` | 上記のテスト | 新規 |
| `src/features/record-items/buildFieldInsert.ts` | フィールド追加フォームの検証と insert 値の組み立て、表示名・単位の正規化、並び順の採番 | 新規 |
| `src/features/record-items/buildFieldInsert.test.ts` | 上記のテスト | 新規 |
| `src/features/record-items/api.ts` | 項目作成の簡素化、名前変更、フィールド追加・表示変更・有効切替 | 変更 |
| `src/features/record-items/useRecordItems.ts` | 上記の操作をフックに追加 | 変更 |
| `src/features/record-items/NewFieldForm.tsx` | フィールド追加フォーム | 新規 |
| `src/features/record-items/FieldTable.tsx` | フィールド一覧 (表示名・単位の編集、有効切替) | 新規 |
| `src/pages/RecordItemDetailPage.tsx` | 項目の詳細画面 `/items/:id` | 新規 |
| `src/App.tsx` | `/items/:id` のルート追加 | 変更 |
| `src/features/record-items/NewRecordItemForm.tsx` | 名前・キー・頻度だけのフォームへ | 変更 |
| `src/features/record-items/RecordItemTable.tsx` | 詳細画面へのリンク列を追加 | 変更 |
| `src/pages/RecordItemsPage.tsx` | 作成後に詳細画面へ移る | 変更 |
| `README.md` / `docs/reviews/database-design-review.md` | 仕様と P0-2 の対応状況 | 変更 |

---

## Task 1: 記録済み定義の意味変更を DB で拒否する

記録側からの付け替えの拒否 (PR #3 指摘2) も、同じマイグレーションと検証スクリプトで行う。背景と方針は、設計書の「DB: 意味が変わる変更の拒否」「DB: 記録側からの付け替えの拒否」のとおり。

**Files:**
- Create: `supabase/migrations/<timestamp>_guard_recorded_definition_changes.sql`
- Create: `scripts/p0-2/check_definition_guard.py`

**Interfaces:**
- Consumes: `scripts/p1/local_api.py` の `Checker`, `new_user`, `load_ids`, `save`, `patch`, `insert`, `request` (シグネチャは同ファイルのとおり。`patch(token, table, row_id, values) -> (status, body)`、`expect_error(name, status, body, expected_message)` は message の部分一致)。
- Produces: 次の例外メッセージ (日本語、部分一致で検証される)。
  - `record_items.frequency`: `記録がある項目の頻度は変更できません`
  - `record_items.item_key`: `記録がある項目のキーは変更できません`
  - `record_fields.value_type`: `記録があるフィールドの種類は変更できません。新しいフィールドを追加してください`
  - `record_fields.field_key`: `記録があるフィールドのキーは変更できません`
  - `record_fields.item_id`: `記録があるフィールドは別の項目へ移せません`
  - `records.item_id`: `記録は別の項目へ移せません`
  - `record_values.record_id`: `値は別の記録へ移せません`
  - `record_values.field_id`: `値は別のフィールドへ移せません`

- [ ] **Step 1: ローカル Supabase を起動する**

Run: `npm run db:start`
Expected: 起動済みまたは起動完了の表示。失敗したらフォールバックせずユーザーに報告する。

- [ ] **Step 2: 検証スクリプトを書く**

`scripts/p0-2/check_definition_guard.py` を `scripts/p1/step5_delete_protection.py` と同じ形 (`run() -> Checker`、`__main__` で summary と終了コード) で書く。`local_api` は `sys.path.insert(0, <このファイルから見た ../p1>)` で読み込む。`new_user("p0-2")` で新しいユーザーを作り、確認する場面は下の表のとおり (名前はそのまま Checker の表示名にする)。

合否の判定は次の規則で行う (PR #3 指摘9)。

- データは確認ごとに独立させる。各確認は、その確認のためだけに `insert` した架空の項目 (名前「読書A」・キー `reading_a` のように、表の英字を付ける) を使い、初期3項目や、ほかの確認のデータを使わない。マイグレーションがない状態で更新が通ってしまっても、ほかの確認の前提が変わらないようにするため。
- 架空の項目のフィールドは、表に断りがなければ任意の number `pages` (単位 `p`) を1つ持つ。
- 「拒否」の確認: `expect_error` でメッセージを確かめたうえで、対象の行を `request("GET", ...)` で読み直し、変えようとした列が元の値のままであることを `check` で確かめる。
- 「通る」の確認: status 200 だけでは OK にしない。`patch` は `return=representation` で更新後の行を返すので、返った行がちょうど1行で、その `id` が対象の行の id で、変えた列が新しい値であることを確かめる。RLS などで対象が見えず、何も更新されないとき (`[]` が返る) を成功と数えないため。
- 値の id と中身は `request("GET", f"/rest/v1/record_values?select=id,record_id,field_id,value_text,value_number&record_id=eq.{record_id}", token=token)` で取る。

| 確認名 | 準備 (この確認だけのデータ) | 操作 | 期待 |
|---|---|---|---|
| 記録がある項目の頻度は変えられない | 項目 A (multiple)。`pages` = 1 で1件記録 | A の `frequency` を `daily` に PATCH | 頻度のメッセージで拒否。A の `frequency` は `multiple` のまま |
| 記録がある項目のキーは変えられない | 項目 B (multiple)。1件記録 | B の `item_key` を `reading_b_x` に PATCH | 項目キーのメッセージで拒否。キーは `reading_b` のまま |
| 記録があるフィールドの種類は変えられない | 項目 C (multiple)。`pages` = 1 で1件記録 | C の `pages` の `value_type` を `score` に PATCH | 種類のメッセージで拒否。`number` のまま |
| 記録があるフィールドのキーは変えられない | 項目 D (multiple)。`pages` = 1 で1件記録 | D の `pages` の `field_key` を `pages_x` に PATCH | フィールドキーのメッセージで拒否。`pages` のまま |
| 記録があるフィールドは別の項目へ移せない | 項目 E (multiple)。`pages` = 1 で1件記録。移し先の項目 F (記録なし) | E の `pages` の `item_id` を F の id に PATCH | 所属項目のメッセージで拒否。`item_id` は E のまま |
| 記録は別の項目へ移せない | 項目 G (multiple)。`pages` = 1 で1件記録。移し先の項目 H (記録なし) | G の記録の `item_id` を H の id に PATCH | 記録の項目のメッセージで拒否。記録の `item_id` は G のまま |
| 値は別の記録へ移せない | 項目 I (multiple)。`pages` = 1 と `pages` = 2 で2件記録 | 1件目の値の `record_id` を2件目の記録の id に PATCH (同じ項目の中なので、既存の所属確認には掛からない) | 値の記録のメッセージで拒否。値の `record_id` は1件目のまま |
| 値は別のフィールドへ移せない | 項目 J (daily)。フィールドは任意の text `note` と `note2`。`note` = 「メモ」で1件記録 | 値の `field_id` を `note2` の id に PATCH (同じ項目・同じ種類なので、既存の所属確認と種類の確認には掛からない) | 値のフィールドのメッセージで拒否。値の `field_id` は `note` のまま |
| 同じ頻度での更新は通る | 項目 K (multiple)。1件記録 | K の `frequency` を `multiple` (現在値) に PATCH | 1行が返り、`id` が K、`frequency` が `multiple` |
| 記録がある項目の名前は変えられる | 項目 K | K の `name` を「読書K2」に PATCH | 1行が返り、`id` が K、`name` が「読書K2」 |
| 記録があるフィールドの表示名と単位は変えられる | 項目 K の `pages` | `label` を「頁数」、`unit` を「ページ」に PATCH | 1行が返り、`id` が `pages`、`label` と `unit` が新しい値 |
| 記録があるフィールドの有効/無効は切り替えられる | 項目 K の `pages` | `is_active` を false に、続けて true に PATCH | どちらも1行が返り、`is_active` がそれぞれ false・true |
| 記録がない項目の頻度とキーは変えられる | 項目 L (multiple、記録なし) | L の `frequency` を `daily`、`item_key` を `reading_l_x` に PATCH | 1行が返り、`id` が L、2列が新しい値 |
| 記録がないフィールドの種類とキーは変えられる | 項目 L の `pages` | `value_type` を `score`、`field_key` を `pages_x` に PATCH | 1行が返り、2列が新しい値 |
| 値のないフィールドの種類は変えられる | 項目 M (multiple)。フィールドは `pages` と任意の text `memo`。`pages` = 1 だけで1件記録 | `memo` の `value_type` を `number` に PATCH | 1行が返り、`value_type` が `number` |
| 値のないフィールドは別の項目へ移せる | 項目 N (multiple)。フィールドは `pages` と任意の text `memo`。`pages` = 1 だけで1件記録。移し先の項目 P (記録なし、フィールドなし) | `memo` の `item_id` を P の id に PATCH | 1行が返り、`item_id` が P (PR #3 指摘9。ガードは値の有無で判定するため、値がなければ移せる) |
| 1日1回の記録は同じ日に保存し直せる | 項目 O (daily)。フィールドは任意の text `note`。`note` = 「メモ」で1件記録 | 同じ日に `note` = 「メモ2」で `save` し直す | 200、1回目と同じ記録 ID。その記録の値は `note` の「メモ2」の1件だけ |

- [ ] **Step 3: マイグレーションがない状態で実行し、失敗を確かめる**

Run: `python scripts/p0-2/check_definition_guard.py`
Expected: 期待が「拒否」の8場面 (「〜は変えられない」「〜へ移せない」) で、メッセージの確認と、元の値のままかの確認の両方が NG (更新が通ってしまう)。「通る」の9場面は OK。終了コード1。

- [ ] **Step 4: マイグレーションを書く**

`npm run db:migration guard_recorded_definition_changes` でファイルを作り、次を定義する。

- `public.guard_recorded_item_changes()` returns trigger、`language plpgsql`、`set search_path = ''`。`new.frequency is distinct from old.frequency` または `new.item_key is distinct from old.item_key` で、かつ `exists (select 1 from public.records where item_id = old.id)` のとき、上の Produces のメッセージで `raise exception`。どちらに当たるかで別メッセージにする。
- `public.guard_recorded_field_changes()` returns trigger、同じ設定。`value_type` / `field_key` / `item_id` のいずれかが変わり、かつ `exists (select 1 from public.record_values where field_id = old.id)` のとき、該当するメッセージで拒否。
- `create trigger guard_recorded_item_changes before update on public.record_items for each row execute function public.guard_recorded_item_changes();` と、`record_fields` 側の同様のトリガー。
- 各関数に `comment on function` で目的 (P0-2: 記録済み定義の意味変更の禁止。意味を変えたいときは新しいフィールドを作る) を書く。
- `public.guard_record_reassign()` returns trigger、同じ設定。`new.item_id is distinct from old.item_id` のとき、記録の有無を問わず `records.item_id` のメッセージで拒否。`create trigger guard_record_reassign before update on public.records ...`。
- `public.guard_record_value_reassign()` returns trigger、同じ設定。`record_id` / `field_id` のどちらかが変わったとき、該当するメッセージで拒否。`create trigger guard_record_value_reassign before update on public.record_values ...`。
- この2つの関数の `comment on function` には、目的 (PR #3 指摘2: 記録側から所属を付け替えて、定義のガードを外すことを防ぐ。付け直したいときは記録し直して元を消す) を書く。

- [ ] **Step 5: DB を作り直して適用する**

Run: `npm run db:reset`
Expected: 全マイグレーションがエラーなく適用される。

- [ ] **Step 6: 検証スクリプトが通ることを確かめる**

Run: `python scripts/p0-2/check_definition_guard.py`
Expected: 全件 OK、終了コード0。

- [ ] **Step 7: 既存の P1 検証が壊れていないことを確かめる**

Run: `python scripts/p1/run_all.py`
Expected: まとめの全 Step が OK。

- [ ] **Step 8: コミットする**

```bash
git add supabase/migrations/*_guard_recorded_definition_changes.sql scripts/p0-2/check_definition_guard.py
git commit -m "feat: 記録がある定義の意味が変わる更新と、記録側からの付け替えを DB で拒否する (P0-2)"
```

---

## Task 1B: 保存と定義の変更の直列化と、保存時のフィールド構成の照合 (PR #3 指摘1・3)

Task 1 の直後に行う (Task 1 のガードがあることを前提に検証する)。PR #3 のレビューで足した Task で、既存の Task 番号を変えないために 1B とする。背景と方針は、設計書の「DB: 保存と定義変更の直列化」「DB: 保存時のフィールド構成の照合」のとおり。要点は次の3つ。

- 保存側は共有ロック (`for share`) を2か所で取る。`save_record` の入口 (項目行と、その項目のフィールド行すべて) と、既存トリガー `sync_record_frequency` / `validate_record_value` (定義の行)。定義の変更のガードにはロックを足さない。
- `save_record` に必須の引数 `p_field_ids uuid[]` を足し、ロック取得後の有効フィールドの集合と違えば保存を断る。
- フィールドの追加と別の項目からの移動では、新設トリガー `lock_item_for_field_change` が追加先・移し先の項目の行を `for no key update` でロックし、照合を通った保存の確定まで待たせる (PR #3 再レビュー指摘3′)。
- 記録画面は、読み込んだ有効フィールドの ID を保存時に渡す。断られたときは、DB の例外の文言 (再読み込みの案内) をカードのエラー欄に出す (PR #3 3巡目指摘15)。

**Files:**
- Create: `supabase/migrations/<timestamp>_serialize_record_saves.sql`
- Create: `scripts/p0-2/check_save_contract.py`
- Create: `scripts/p0-2/check_concurrent_save.mjs`
- Modify: `scripts/p1/local_api.py` (`save()`)
- Modify: `package.json` / `package-lock.json` (`pg` を devDependency に追加)
- Modify: `src/types/database.ts` (`npm run db:types` で再生成)
- Create: `src/lib/supabase/toError.ts`、`src/lib/supabase/toError.test.ts`
- Modify: `src/features/records/api.ts` (`saveRecord`)、`src/features/records/useTodayRecords.ts` (`save`)、`src/features/records/RecordItemCard.tsx` (`onSave` の呼び出しと型)

**Interfaces:**
- Consumes: Task 1 のガードと、頻度のメッセージ `記録がある項目の頻度は変更できません`。`scripts/p1/local_api.py` の `Checker` / `new_user` / `load_ids` / `save` / `patch` / `insert` / `request`。
- Produces:
  - `public.save_record(p_item_id uuid, p_recorded_on date, p_field_ids uuid[], p_values jsonb default '[]'::jsonb, p_recorded_at timestamptz default now()) returns uuid`。旧シグネチャ `save_record(uuid, date, jsonb, timestamptz)` は削除する。
  - 構成が違うときの例外メッセージ: `項目の設定が変わりました。画面を読み込み直してから保存してください`
  - `saveRecord(itemId: string, recordedOn: string, fieldIds: string[], values: SaveValueInput[]): Promise<string>`
  - `useTodayRecords` の `save(itemId: string, fieldIds: string[], values: SaveValueInput[]): Promise<void>`、`RecordItemCard` の `onSave` も同じ形。
  - `local_api.save(token, item_id, values, recorded_on, field_ids=None)`: `field_ids` を省くと、その時点の項目の有効フィールドを取り直して渡す (既存の22か所の呼び出しは変えずに済む)。
  - `toError(error: { message: string }): Error` (`src/lib/supabase/toError.ts`): `new Error(error.message, { cause: error })` を返す。`code` などの元の情報は `cause` に残る。Task 4・5 の書き込みの関数も使う。

- [ ] **Step 1: `pg` を入れる**

Run: `npm install --save-dev pg`
Expected: `package.json` の devDependencies に `pg` が入り、`package-lock.json` が更新される。sandbox でネットワークを拒否されたら、フォールバックせずユーザーに報告する。

- [ ] **Step 2: `local_api.save()` に `field_ids` を足す**

`field_ids` が None なら、`request("GET", f"/rest/v1/record_fields?select=id&item_id=eq.{item_id}&is_active=eq.true", token=token)` で有効フィールドの ID を取り、`p_field_ids` として渡す。取得に失敗したら `sys.exit` で止める (`load_ids` と同じ扱い)。他人の項目や存在しない項目では空の一覧になるが、`save_record` は照合の前に項目の存在を確かめるので、従来どおり `not found` で断られる。

- [ ] **Step 3: 照合の検証スクリプトを書く**

`scripts/p0-2/check_save_contract.py` を `check_definition_guard.py` と同じ形 (`run() -> Checker`、`__main__` で summary と終了コード) で書く。`new_user("p0-2-contract")` で新しいユーザーを作る。確認する場面は次のとおり (名前はそのまま Checker の表示名にする)。記録対象日は、場面ごとに別の日付にする。

| 確認名 | 操作 | 期待 |
|---|---|---|
| 読み込んだ構成のままなら保存できる | `outing` の有効フィールド (`done` / `note`) の ID を `field_ids` に渡し、`done` = true・`note` = 「メモ」で `save` | 200、記録 ID が返る |
| 任意の「はい / いいえ」を外すと値が消える | 架空の項目 `reading` (daily、記録なし) を `insert` し、必須の number `pages` と任意の boolean `finished` を `insert`。`pages` = 10・`finished` = true で `save` した後、`pages` = 12 だけで同じ日に `save` し直す | 2回とも 200、同じ記録 ID。`finished` の値が消え、`pages` は 12 |
| 再有効化のあとは古い構成での保存が断られる | `outing` で `done`・`note` を `save` → `note` を無効化 → 構成 `[done]` を控える → `note` を再有効化 → 控えた `[done]` で同じ日に `save` | 構成のメッセージで拒否。`note` の値が残っている |
| 追加のあとは古い構成での保存が断られる | `reading` の構成 `[pages, finished]` を控え、任意の text `memo` を `insert` した後、控えた構成で `save` | 構成のメッセージで拒否。既存の値が残っている |
| 無効化のあとは古い構成での保存が断られる | `reading` の構成 `[pages, finished, memo]` を控え、`memo` を無効化した後、控えた構成で `save` | 構成のメッセージで拒否 |
| 複数回の項目でも照合される | `alcohol` の構成 `[amount]` を控え、任意の number `glass` を `insert` した後、控えた構成で `save` | 構成のメッセージで拒否 |
| 構成の一覧がないと断られる | `request` で `p_field_ids` を null にして `save_record` を呼ぶ | 400 番台で拒否 |

値が残っていることは、`request("GET", f"/rest/v1/record_values?select=field_id,value_text,value_bool,value_number&record_id=eq.{record_id}", token=token)` で確かめる。

- [ ] **Step 4: 同時実行の検証スクリプトを書く**

`scripts/p0-2/check_concurrent_save.mjs` を、`pg` の `Client` で書く。ローカル専用。

- 接続先は `postgresql://postgres:postgres@127.0.0.1:54322/postgres` (ポートは `supabase/config.toml` の `[db] port`)。ホストが `127.0.0.1` 以外なら実行を止める。
- 各接続に `lock_timeout = '10s'` と `statement_timeout = '15s'` を設定し、待ちが解けないときに止まらないようにする。
- 準備 (管理用の接続): `insert into auth.users (id, aud, role, email) values (gen_random_uuid(), 'authenticated', 'authenticated', 'p0-2-concurrency-<時刻>@example.com') returning id` でテスト用ユーザーを作る (既存トリガー `on_auth_user_created` が初期3項目を作る)。場面ごとに、記録なしの架空の項目を `insert` する。この insert が失敗したら、フォールバックせず報告する。
  - 「読書A」`reading_a` / 「読書B」`reading_b` (`multiple`、フィールドなし): 頻度の2場面に1つずつ。
  - 「読書C」`reading_c` (`daily`、フィールドなし): フィールド追加の場面。
  - 「読書D」`reading_d` (`daily`、フィールドなし) と、移し元の「読書E」`reading_e` (`daily`、任意の text フィールド `memo` を1つ、値なし): 移動の場面。
  - 「読書F」`reading_f` (`daily`、任意の number フィールド `pages` を1つ) と、その項目の記録1件 (`current_date`、値なし。管理用の接続で `records` に直接 `insert`): 値の直接書き込みの場面。値がないので、この時点では `pages` の種類の変更はガードに断られない。
- 本人の権限で動かす接続は、トランザクションの中で `set local role authenticated` と `select set_config('request.jwt.claims', json_build_object('sub', <ユーザー id>, 'role', 'authenticated')::text, true)` をしてから操作する。以下「本人の権限で」と書く。
- 保存する接続 (A) は、本人の権限で `select public.save_record($1, current_date, '{}'::uuid[], '[]'::jsonb)` を呼ぶ。対象の項目はどれもフィールドがないので、構成は空の一覧で照合を通る。記録 ID が返った時点で、照合は済んでいる。
- 定義を変える接続 (B) は、場面ごとに次のとおり。
  - 頻度の場面: `postgres` のまま (SQL エディタからの変更に当たる) `update public.record_items set frequency = 'daily' where id = $1`。
  - フィールド追加の場面: 本人の権限で (画面からの追加に当たる)、`record_fields` に `reading_c` のフィールドを1行 `insert` する。列は画面の追加と同じ (`buildFieldInsert` の値に `item_id` / `user_id` / `sort_order` を足したもの。キーは `pages`、種類は `number`、任意)。
  - 移動の場面: `postgres` のまま `update public.record_fields set item_id = <reading_d の id> where id = <memo の id>`。
  - 値の直接書き込みの場面: `postgres` のまま `update public.record_fields set value_type = 'text' where id = <pages の id>`。
- 値の直接書き込みの場面では、A は `save_record` を使わず、本人の権限で `insert into public.record_values (record_id, field_id, user_id, value_number) values (<reading_f の記録の id>, <pages の id>, <ユーザー id>, 10)` をする (RLS の `record_values_insert_own` で許されている、`save_record` を経由しない書き込み)。`validate_record_value` のロックを確かめるため (PR #3 再レビュー指摘1′)。
- 待たされたことは、監視用の接続 (C) で `select wait_event_type from pg_stat_activity where pid = $1` が `Lock` になるのを、最大5秒、100ms 間隔で確かめる。pid は各接続で `select pg_backend_pid()` で控える。
- 保存が入口で待っていることは、A が `Lock` で待っているあいだに、C で `select count(*) from pg_locks l join pg_class c on c.oid = l.relation where l.pid = $1 and c.relname = 'records' and c.relnamespace = 'public'::regnamespace` が0であることで確かめる (PR #3 再レビュー指摘1′)。入口の項目行のロックで待っていれば、A はまだ `records` に触れていない。入口がロックを取らないと、A は古い頻度で分岐して記録を `insert` し (`records` のロックを持つ)、そのあとで `sync_record_frequency` のロックで待つ。この場合も最後に `daily` が転記されるので、頻度の値だけでは見分けられない。頻度を変えられるのは記録のない項目だけなので、どちらの分岐に進んでも記録の `insert` になり、結果の値で見分けるデータも作れない。

| 確認名 | 手順 | 期待 |
|---|---|---|
| 保存が先なら定義の変更は拒否される | A: `begin` → `save_record` (確定しない) → B: `begin` → `update` を投げる (完了を待たない) → C: B が `Lock` で待っている → A: `commit` → B の `update` の結果を待つ → B: `rollback` | B は頻度のメッセージで拒否される。項目の `frequency` と、できた記録の `records.frequency` がどちらも `multiple` |
| 定義の変更が先なら新しい頻度で保存される | B: `begin` → `update` (確定しない) → A: `begin` → `save_record` を投げる (完了を待たない) → C: A が `Lock` で待っていて、`records` のロックを持っていない → B: `commit` → A の結果を待つ → A: `commit` | A は記録 ID を返す。項目の `frequency` と `records.frequency` がどちらも `daily`。待っているあいだの `records` のロックは0件 |
| 値の直接書き込みが先なら種類の変更は拒否される | A: `begin` → 値の `insert` (確定しない) → B: `begin` → 種類の `update` を投げる (完了を待たない) → C: B が `Lock` で待っている → A: `commit` → B の結果を待つ → B: `rollback` | B は種類のメッセージで拒否される。`pages` の `value_type` は `number` のまま、値 10 が残っている (PR #3 再レビュー指摘1′) |
| 照合のあとのフィールド追加は保存の確定まで待たされる | A: `begin` → `reading_c` に `save_record` (記録 ID が返る。確定しない) → B: `begin` → フィールドの `insert` を投げる (完了を待たない) → C: B が `Lock` で待っている → A: `commit` → B の結果を待つ → B: `commit` | B は待たされたあとで成功する。`reading_c` に `pages` が有効なフィールドとしてある (PR #3 再レビュー指摘3′) |
| 照合のあとの移し先への移動は保存の確定まで待たされる | A: `begin` → `reading_d` に `save_record` (記録 ID が返る。確定しない) → B: `begin` → `memo` の移動の `update` を投げる (完了を待たない) → C: B が `Lock` で待っている → A: `commit` → B の結果を待つ → B: `commit` | B は待たされたあとで成功する。`memo` の `item_id` が `reading_d` (同上) |

各確認名と OK / NG を表示し、NG が1件でもあれば終了コード1にする。テスト用ユーザーと項目は消さない (ローカル専用で、`npm run db:reset` で消える)。

- [ ] **Step 5: マイグレーションがない状態で実行し、失敗を確かめる**

Run: `python scripts/p0-2/check_save_contract.py`、`node scripts/p0-2/check_concurrent_save.mjs`
Expected: どちらも NG があり、終了コード1 (`p_field_ids` を受け取る `save_record` がない、または待たされずに変更が通るため)。

- [ ] **Step 6: マイグレーションを書く**

`npm run db:migration serialize_record_saves` でファイルを作り、次を定義する。

- `save_record`:
  - `drop function public.save_record(uuid, date, jsonb, timestamptz);` で旧シグネチャを消す。例外だけを投げる関数としても残さない (本番の画面の切替は Task 6 Step 9。PR #3 3巡目指摘13)。
  - 新しいシグネチャ (Interfaces のとおり) で作り直す。本体は `20261107131505_protect_history_from_definition_delete.sql` の `save_record` を写し、次だけ変える。
    1. `p_field_ids is null` なら `raise exception 'p_field_ids is required'`。
    2. 入口の項目の読み取りを `select * into v_item from public.record_items where id = p_item_id for share;` にする。`not found` と無効の判定は従来どおり。
    3. その直後に `perform 1 from public.record_fields where item_id = p_item_id for share;` で、その項目のフィールド行を有効・無効を問わずロックする (`is_active` で絞ると、再有効化の途中の行を待たずに素通りするため)。
    4. 次の文で、現在の有効フィールドの ID の集合と `p_field_ids` の集合を比べ (`except` を両方向に取る等。並び順と重複は問わない)、違えば `raise exception '項目の設定が変わりました。画面を読み込み直してから保存してください'`。
    5. 以降 (頻度による分岐、値の削除と挿入、必須の確認) は変えない。頻度の分岐は 2 で読んだ `v_item.frequency` を使う。
  - `grant execute on function public.save_record(uuid, date, uuid[], jsonb, timestamptz) to authenticated;` を付け直す。
  - `comment on function` に、入口でロックを取る理由 (頻度の分岐と構成の照合を、確定した定義に対して行うため。トリガー側のロックは直接書き込みを守るためで、どちらも消さないこと) を書く。
- `sync_record_frequency`: `create or replace` で、頻度の読み取りを `select frequency into v_frequency from public.record_items where id = new.item_id for share;` にする。ほかは変えない。`comment on function` に、`save_record` を経由しない直接書き込みでも定義の変更と直列化するためにロックを取ること、`save_record` の入口のロックと両方が要ることを書く。
- `validate_record_value`: `create or replace` で、フィールドの読み取りを `select * into v_field from public.record_fields where id = new.field_id for share;` にする。本体の残りは `20260711000000_init.sql` のとおり写す。`comment on function` は `sync_record_frequency` と同じ趣旨。
- `lock_item_for_field_change` (新設、PR #3 再レビュー指摘3′): `returns trigger`、`language plpgsql`、`security invoker`、`set search_path = ''`。
  - `tg_op = 'UPDATE'` で `new.item_id is not distinct from old.item_id` なら、何もせず `return new`。
  - それ以外は `perform 1 from public.record_items where id = new.item_id for no key update;` をしてから `return new`。
  - `create trigger lock_item_for_field_change before insert or update of item_id on public.record_fields for each row execute function public.lock_item_for_field_change();`
  - `comment on function` に、新しいフィールドの行は `save_record` の入口でロックできないため、親の項目の行で止めること、入口の `for share` と競合させて照合を通った保存の確定まで追加・移動を待たせること、を書く。

- [ ] **Step 7: DB を作り直して適用する**

Run: `npm run db:reset`
Expected: 全マイグレーションがエラーなく適用される。

- [ ] **Step 8: 検証スクリプトが通ることを確かめる**

Run: `python scripts/p0-2/check_save_contract.py`、`node scripts/p0-2/check_concurrent_save.mjs`
Expected: どちらも全件 OK、終了コード0。

- [ ] **Step 9: 型を再生成する**

Run: `npm run db:types`
Expected: `src/types/database.ts` の差分が、`save_record` の `Args` に `p_field_ids: string[]` が入ることだけ。ほかの差分が出たら、コミットせずにユーザーに報告する。

- [ ] **Step 10: 記録画面から構成を渡す**

- `saveRecord` に引数 `fieldIds: string[]` を足し (Interfaces の順)、`p_field_ids: fieldIds` を RPC に渡す。
- `useTodayRecords` の `save` に `fieldIds` を足し、`saveRecord` へ渡す。
- `RecordItemCard` の `onSave` の型に `fieldIds` を足し、`handleSubmit` で `item.record_fields.map((f) => f.id)` を渡す (`item.record_fields` は `fetchActiveItemsWithFields` が読んだ有効フィールドだけ)。
- 保存のエラーを `Error` に包み直す (PR #3 3巡目指摘15)。
  - 背景: `supabase.rpc(...)` は、`throwOnError` を使わない限り、失敗を `Error` ではないただのオブジェクトで返す (postgrest-js 2.110.2 の `PostgrestBuilder` は、応答の本文を `JSON.parse` した値を `error` に入れる。`PostgrestError` を作るのは `throwOnError` のときだけ)。現行の `saveRecord` はこれをそのまま `throw error` するので、`RecordItemCard` の `err instanceof Error` を通らず、どのエラーでも「保存に失敗しました」と出る。構成の不一致で断られても、再読み込みの案内が出ない。
  - まず `src/lib/supabase/toError.test.ts` を書き、失敗を確かめてから `toError.ts` を作る。テスト: `wraps a plain error object`: `{ message: "項目の設定が変わりました。画面を読み込み直してから保存してください", code: "P0001" }` を渡すと、`instanceof Error` が true、`message` が同じ文言、`cause` が渡したオブジェクト。
  - `saveRecord` は `if (error) throw toError(error);` にする。`RecordItemCard` の `catch` は変えない (`err.message` に DB の例外の文言が届く)。
  - 構成の不一致を SQLSTATE などで見分けて画面側で文言を差し替えることはしない。例外の文言がそのまま利用者向けの案内になっているため。
  - `src/features/records/api.ts` の読み込みの関数と、`src/features/auth/api.ts` は変えない (この計画の範囲外。認証のエラーは `AuthError` で、もとから `Error` を継承している)。

- [ ] **Step 11: 型・lint・テストを通す**

Run: `npm run build`、`npm run lint`、`npm run format:check`、`npm test`
Expected: すべてエラーなし。

- [ ] **Step 12: 既存の検証が壊れていないことを確かめる**

Run: `python scripts/p0-2/check_definition_guard.py`、`python scripts/p1/run_all.py`
Expected: どちらも全件 OK。

- [ ] **Step 13: コミットする**

```bash
git add supabase/migrations/*_serialize_record_saves.sql scripts/p0-2/check_save_contract.py scripts/p0-2/check_concurrent_save.mjs scripts/p1/local_api.py package.json package-lock.json src/types/database.ts src/lib/supabase/toError.ts src/lib/supabase/toError.test.ts src/features/records/api.ts src/features/records/useTodayRecords.ts src/features/records/RecordItemCard.tsx
git commit -m "feat: 保存と定義の変更を直列化し、保存時にフィールド構成を照合する (PR #3 指摘1・3)"
```

---

## Task 2: 任意の「はい / いいえ」はチェックしたときだけ送る

**Files:**
- Modify: `src/features/records/buildSaveValues.ts` (`case "boolean"` の分岐)
- Test: `src/features/records/buildSaveValues.test.ts`

**Interfaces:**
- Consumes: `buildSaveValues(fields: RecordField[], draft: DraftValues): SaveValueInput[]` (既存、シグネチャは変えない)。
- Produces: なし (振る舞いの変更のみ)。

- [ ] **Step 1: 失敗するテストを書く**

テスト用の `RecordField` を作るヘルパー `field(overrides)` を `buildHistoryCards.test.ts` と同じ要領で用意し (既定は `value_type: "boolean"`、`is_required: false`、`is_active: true`)、次を書く。

- `sends required boolean as false when unchecked`: 必須・`draft` に値なし → `[{ field_id: "f1", value_bool: false }]`
- `sends required boolean as true when checked`: 必須・`true` → `[{ field_id: "f1", value_bool: true }]`
- `sends optional boolean only when checked`: 任意・`true` → `[{ field_id: "f1", value_bool: true }]`
- `omits optional boolean when unchecked`: 任意・`false` と `undefined` のどちらでも → `[]`

このテストが確かめるのは「送らない」ことまで。送らなかった結果、DB で以前の値が消え、同じ記録 ID が残ることは、Task 1B の検証 `任意の「はい / いいえ」を外すと値が消える` で確かめる (PR #3 指摘9)。

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `npx vitest run src/features/records/buildSaveValues.test.ts`
Expected: `omits optional boolean when unchecked` が FAIL (`[{ value_bool: false }]` が返る)。

- [ ] **Step 3: `case "boolean"` を直す**

必須なら現状どおり `raw === true` を常に送り、任意なら `raw === true` のときだけ `{ field_id, value_bool: true }` を送る。ファイル先頭のコメントに、任意の「はい / いいえ」はチェック時だけ記録する旨を1行足す。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `npx vitest run src/features/records/buildSaveValues.test.ts`
Expected: 4件 PASS。

- [ ] **Step 5: コミットする**

```bash
git add src/features/records/buildSaveValues.ts src/features/records/buildSaveValues.test.ts
git commit -m "feat: 任意の「はい/いいえ」はチェックしたときだけ記録する"
```

---

## Task 2B: 値のない記録を履歴に「記録あり」と出す (PR #3 指摘5)

Task 2 の直後に行う。PR #3 のレビューで足した Task で、既存の Task 番号を変えないために 2B とする。背景と方針は、設計書の「履歴への影響」のとおり。フィールドが0個の項目の記録は、いまは履歴に出ない。`buildItemSummaries` が表示する値のない項目を飛ばし (`if (entries.length === 0) continue;`)、表示する項目がなければ日付のカードも落とすため。履歴の RPC は値のない記録も `fields: []` で返しているので、直すのは組み立てだけ。

**Files:**
- Modify: `src/features/records/buildHistoryCards.ts` (`buildItemSummaries`)
- Test: `src/features/records/buildHistoryCards.test.ts`

**Interfaces:**
- Consumes: `buildHistoryCards(rows: HistoryRecordRow[]): HistoryDayCard[]` (既存、シグネチャは変えない)。
- Produces: なし (振る舞いの変更のみ)。値のない項目の要約は `{ itemId, itemName, lines: ["記録あり"] }`。

- [ ] **Step 1: 失敗するテストを書く**

既存のヘルパー `row` / `field` を使う。既存のテスト `値が空のフィールドは行を出さず、全て空なら項目を出さない` は、名前を `値が一つもない記録は項目名と「記録あり」を出す` に変え、期待値を次のとおり書き換える。ほかに3件を足す。

- `値が一つもない記録は項目名と「記録あり」を出す`: `item_id: "out"`・`item_name: "外出"`・`fields: []` の1行 → カード1枚、`items` が `[{ itemId: "out", itemName: "外出", lines: ["記録あり"] }]`
- `値のない項目と値のある項目が同じ日にあれば両方出す`: 同じ日に、値のある `外出` (`done` = true) と、値のない架空の項目 `読書` (`item_id: "reading"`、`fields: []`) → 1枚のカードに、`外出` の `["はい"]` と `読書` の `["記録あり"]` が、行の出現順で並ぶ
- `同じ日の同じ項目で値のない記録が複数あっても「記録あり」は1行`: `読書` の値のない記録2件 (`record_id` だけ違う) → `lines` が `["記録あり"]`
- `同じ日の同じ項目に値のある記録があれば「記録あり」を足さない`: `読書` の値のない記録1件と、`pages` = 10 (number、`unit: "p"`) の記録1件 → `lines` が `["10p"]`。未入力の任意の「はい / いいえ」を「いいえ」と表示しないことも、この場面で `lines` に `いいえ` が含まれないことで確かめる

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `npx vitest run src/features/records/buildHistoryCards.test.ts`
Expected: 値のない記録を含む3件 (`値が一つもない記録は…` / `値のない項目と値のある項目が…` / `…「記録あり」は1行`) が FAIL。

- [ ] **Step 3: `buildItemSummaries` を直す**

`if (entries.length === 0) continue;` をやめ、`entries.length === 0` なら `lines` を `["記録あり"]` にする。表示文字列は定数 `RECORDED_WITHOUT_VALUES = "記録あり"` として置く。`buildHistoryCards` の「項目がなければカードを出さない」分岐は、値のない記録も項目として出るようになるため、空の日 (行がない日) にしか当たらなくなる。分岐はそのまま残す。直した箇所のコメントに、フィールド0個の項目や何も入力しなかった記録でも「記録したこと」を見せるため、と1行書く。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `npx vitest run src/features/records/buildHistoryCards.test.ts`
Expected: 全件 PASS (既存の7件と、書き換え・追加の4件)。

- [ ] **Step 5: コミットする**

```bash
git add src/features/records/buildHistoryCards.ts src/features/records/buildHistoryCards.test.ts
git commit -m "feat: 値のない記録を履歴に「記録あり」と出す (PR #3 指摘5)"
```

---

## Task 3: フィールド追加の入力検証と insert 値の組み立て

キーの確かめは項目とフィールドで共通にするため、`keyRules.ts` に分ける (PR #3 指摘7)。項目キーでの利用は Task 5 で行う。

**Files:**
- Create: `src/features/record-items/keyRules.ts`
- Test: `src/features/record-items/keyRules.test.ts`
- Create: `src/features/record-items/buildFieldInsert.ts`
- Test: `src/features/record-items/buildFieldInsert.test.ts`

**Interfaces:**
- Consumes: `ValueType`, `HistoryAggregation`, `RecordField` (`src/types/app.ts`)。
- Produces (`keyRules.ts`):

```ts
// 入力欄の pattern 属性に渡す値。ブラウザは v フラグで解釈するため、ハイフンをエスケープする
export const KEY_INPUT_PATTERN = "[a-z0-9_\\-]+";
// 入力のまま ^[a-z0-9_-]+$ に合えばその値を返す (前後の空白も除かない)。合わなければ Error を投げる
export function parseKey(raw: string): string;
```

- Produces (`buildFieldInsert.ts`):

```ts
// フォームの生の入力 (数値系も文字列のまま持つ)
export type NewFieldForm = {
  label: string;
  fieldKey: string;
  valueType: ValueType;
  isRequired: boolean;
  minValue: string;
  maxValue: string;
  unit: string;
  historyAggregation: HistoryAggregation;
  maxLength: string;
};

// record_fields への insert 値 (item_id / user_id / sort_order は api 側で付ける)
export type NewFieldValues = {
  label: string;
  field_key: string;
  value_type: ValueType;
  is_required: boolean;
  min_value: number | null;
  max_value: number | null;
  unit: string | null;
  history_aggregation: HistoryAggregation;
  max_length: number | null;
};

export const initialNewFieldForm: NewFieldForm; // label "", fieldKey "", valueType "boolean", isRequired false, 数値系 "", unit "", historyAggregation "none", maxLength ""

export function buildFieldInsert(form: NewFieldForm): NewFieldValues; // 不正なら Error を投げる
export function normalizeFieldDisplay(label: string, unit: string): { label: string; unit: string | null }; // 表示名・単位の変更用
export function nextFieldSortOrder(fields: Pick<RecordField, "sort_order">[]): number;
```

エラーメッセージ (テストで完全一致を確かめる):
- 表示名が空 (前後の空白を除いて): `表示名を入力してください`
- キーが (入力のまま) `^[a-z0-9_-]+$` に合わない: `キーは半角英小文字・数字・_・- で入力してください` (`parseKey` が投げる。項目キーでも同じ)
- 下限が有限の数でない: `下限は数値で入力してください` / 上限も同様に `上限は数値で入力してください`
- 下限 > 上限: `下限は上限以下にしてください`
- 文字数の上限が1以上2147483647以下の整数でない: `文字数の上限は1以上2147483647以下の整数で入力してください`

- [ ] **Step 1: 失敗するテストを書く**

`keyRules.test.ts` に次を書く (PR #3 指摘7)。

- `accepts lowercase, digits, underscore and hyphen`: `"a-b_1"` → `"a-b_1"`
- `rejects surrounding spaces like the input pattern`: `" pages "` と `"pages "` で、キーのメッセージの `Error` が投げられる。`new RegExp(`^(?:${KEY_INPUT_PATTERN})$`, "v")` も同じ2つに合わない (ブラウザの `pattern` と共通関数が同じ入力を受け入れること。PR #3 再レビュー指摘7′)
- `rejects uppercase, blank and other characters`: `"Pages"`、`""`、`"  "`、`"a b"`、`"ページ"` で、キーのメッセージの `Error` が投げられる
- `input pattern accepts the same keys under the v flag`: `new RegExp(`^(?:${KEY_INPUT_PATTERN})$`, "v")` が文法エラーにならず、`"a-b_1"` に合い、`"Pages"` に合わない (ブラウザの `pattern` と同じ解釈で確かめる)

`buildFieldInsert.test.ts` に次を書く (フォームは `{ ...initialNewFieldForm, ...overrides }` で作る)。

- `builds a numeric field with bounds, unit and aggregation`: `{ label: " ページ数 ", fieldKey: "pages", valueType: "number", minValue: "0", maxValue: "1000", unit: "p", historyAggregation: "sum" }` → `{ label: "ページ数", field_key: "pages", value_type: "number", is_required: false, min_value: 0, max_value: 1000, unit: "p", history_aggregation: "sum", max_length: null }`
- `keeps zero as a bound`: `valueType: "score", minValue: "0"` → `min_value: 0`
- `treats blank bounds as null`: `valueType: "number", minValue: "  ", unit: "  "` → `min_value: null, unit: null`
- `drops numeric settings when value type is text`: `valueType: "text", minValue: "1", unit: "p", historyAggregation: "sum", maxLength: "100"` → `min_value: null, max_value: null, unit: null, history_aggregation: "none", max_length: 100`
- `drops max length when value type is boolean`: `valueType: "boolean", maxLength: "100", isRequired: true` → `max_length: null, is_required: true`
- 各エラーメッセージ: 表示名 `"  "`、キー `"Pages"`、下限 `"abc"`、上限 `"x"`、下限 `"10"` 上限 `"1"`、文字数 `"0"` と `"1.5"` で、上のメッセージの `Error` が投げられる
- `rejects bounds that overflow to infinity` (PR #3 指摘7): 下限 `"1e309"`・`"Infinity"`、上限 `"-1e309"` で、それぞれ下限・上限のメッセージの `Error` が投げられる
- `accepts max length up to the integer limit` (PR #3 指摘7): 文字数 `"2147483647"` → `max_length: 2147483647`。`"2147483648"` は文字数のメッセージの `Error`
- `uses parseKey for field key`: キー `"pages"` → `field_key: "pages"`。キー `" pages "` は、キーのメッセージの `Error` が投げられる (フィールドの作成でも前後の空白を拒否する。PR #3 再レビュー指摘14)
- `normalizeFieldDisplay trims label and nulls blank unit`: `(" メモ ", " ")` → `{ label: "メモ", unit: null }`。`("  ", "g")` は `表示名を入力してください`
- `nextFieldSortOrder`: `[]` → 1、`[{ sort_order: 2 }, { sort_order: 5 }]` → 6

- [ ] **Step 2: テストが失敗することを確かめる**

Run: `npx vitest run src/features/record-items/keyRules.test.ts src/features/record-items/buildFieldInsert.test.ts`
Expected: モジュールが見つからず FAIL。

- [ ] **Step 3: `keyRules.ts` と `buildFieldInsert.ts` を実装する**

- `parseKey` は `raw` を前後の空白を除かずに `/^[a-z0-9_-]+$/` で確かめる (JS の通常の正規表現なので、ここではエスケープは要らない)。
- `buildFieldInsert` のキーは `parseKey` を通す。数値・点数のときだけ下限・上限・単位・集約を読み、テキストのときだけ文字数上限を読む。それ以外は null / `"none"`。
- 数値の解釈は `Number(text.trim())` で、`Number.isFinite` でないものを不正とする (空白だけは未入力)。`Number.isNaN` では `1e309` や `Infinity` が通り、JSON にすると `null` に化けるため (PR #3 指摘7)。
- 文字数の上限は `Number.isInteger(n) && n >= 1 && n <= 2147483647` を満たすものだけ通す (DB の列が `integer` のため)。

- [ ] **Step 4: テストが通ることを確かめる**

Run: `npx vitest run src/features/record-items/keyRules.test.ts src/features/record-items/buildFieldInsert.test.ts`
Expected: 全件 PASS。

- [ ] **Step 5: コミットする**

```bash
git add src/features/record-items/keyRules.ts src/features/record-items/keyRules.test.ts src/features/record-items/buildFieldInsert.ts src/features/record-items/buildFieldInsert.test.ts
git commit -m "feat: フィールド追加の入力検証と insert 値の組み立てを追加"
```

---

## Task 4: 項目の詳細画面 `/items/:id`

**Files:**
- Modify: `src/features/record-items/api.ts`
- Modify: `src/features/record-items/useRecordItems.ts`
- Create: `src/features/record-items/NewFieldForm.tsx`
- Create: `src/features/record-items/FieldTable.tsx`
- Create: `src/pages/RecordItemDetailPage.tsx`
- Modify: `src/App.tsx` (`<Route path="/items/:id" element={<RecordItemDetailPage />} />` を `RequireAuth` の内側、`/items` の隣に追加)

**Interfaces:**
- Consumes: Task 3 の `NewFieldForm` 型, `initialNewFieldForm`, `buildFieldInsert`, `normalizeFieldDisplay`, `nextFieldSortOrder`, `NewFieldValues`。Task 1B の `toError`。
- Produces (`api.ts`):

```ts
export async function renameItem(itemId: string, name: string): Promise<void>;
export async function addField(item: RecordItemWithFields, values: NewFieldValues): Promise<void>; // user_id は supabase.auth.getUser()、sort_order は nextFieldSortOrder(item.record_fields)
export async function updateFieldDisplay(fieldId: string, label: string, unit: string | null): Promise<void>; // label と unit を1回の update で
export async function setFieldActive(fieldId: string, isActive: boolean): Promise<void>;
```

- Produces (`useRecordItems` の戻り値に追加):

```ts
loaded: boolean; // 一度でも定義の取得に成功したら true (PR #3 指摘8)
renameItem: (itemId: string, name: string) => Promise<void>;
addField: (itemId: string, values: NewFieldValues) => Promise<void>;
updateFieldDisplay: (fieldId: string, label: string, unit: string | null) => Promise<void>;
toggleFieldActive: (fieldId: string) => Promise<void>;
```

いずれも書き込み後に `reload()` する (既存の `toggleActive` と同じ形)。書き込みが失敗したら Error を投げ (呼び出し側がその場に表示する。`api.ts` では supabase-js の `error` を Task 1B の `toError` で包み直して投げる。PR #3 3巡目指摘15)、取り直しが失敗したら投げずに `error` に入れる (既存の `reload()` のまま)。

- [ ] **Step 1: `api.ts` と `useRecordItems.ts` に上の関数を追加する**

`renameItem` は前後の空白を除き、空なら `項目名を入力してください` の Error を投げる。

`useRecordItems` に状態 `loaded` (初期値 false) を足し、`reload()` で取得に成功したときに true にする。失敗では false に戻さない。これで、詳細画面は「初回の読み込みの失敗 (`!loaded && error`)」と「保存後の取り直しの失敗 (`loaded && error`)」を区別できる。既存の `/items` 画面は `loaded` を使わないので変えない。

- [ ] **Step 2: `NewFieldForm.tsx` を作る**

Props は `{ onSubmit: (values: NewFieldValues) => Promise<void> }`。状態は `NewFieldForm` 型で持ち、送信時に `buildFieldInsert` を通す。種類が `number` / `score` のときだけ下限・上限・単位・集約 (`なし` / `合計`) を、`text` のときだけ文字数の上限を表示する。成功したら `initialNewFieldForm` に戻す。エラーと送信中の扱いは既存の `NewRecordItemForm` と同じ (メッセージ表示、送信中はボタン無効)。送信中は `onSubmit` の完了までで、`addField` は取り直しまで待つので、取り直しが終わるまで押せない (PR #3 指摘8 の二重送信の防止)。種類の選択肢の表示名は既存どおり `はい / いいえ`・`数値`・`テキスト`・`点数`。

- [ ] **Step 3: `FieldTable.tsx` を作る**

Props は `{ fields: RecordField[]; onSaveDisplay: (fieldId: string, label: string, unit: string | null) => Promise<void>; onToggleActive: (fieldId: string) => Promise<void> }`。列は 表示名 (入力欄) / キー / 種類 / 必須 / 範囲 / 文字数 / 単位 (数値・点数のみ入力欄) / 集約 / 状態 / 操作 (`保存`・`無効にする` または `有効にする`)。保存時に `normalizeFieldDisplay` を通し、エラーは行の下に出す。無効なフィールドの行には既存の `inactive` クラスを付ける。フィールドが0個なら `フィールドはありません。` と表示する。

二重送信の防止 (PR #3 指摘8): 処理中の行の ID を状態に持ち、`onSaveDisplay` / `onToggleActive` の完了 (成功・失敗とも、`finally`) まで、その行の `保存` と切り替えのボタンを両方とも `disabled` にする。ほかの行のボタンは押せるままにする。

- [ ] **Step 4: `RecordItemDetailPage.tsx` を作る**

`useParams` の `id` と `useRecordItems()` の `items` から項目を探す。表示は `useRecordItems()` の `loading` / `loaded` / `error` で次のとおり分ける (PR #3 指摘8)。どの場合も `/items` へのリンクを出す。

| 状態 | 表示 |
|---|---|
| `loading` | `読み込み中…` |
| `!loaded && error` (初回の読み込みの失敗) | `項目を読み込めませんでした。画面を読み込み直してください。` と `error` の内容。「項目が見つかりません」は出さない |
| `loaded` で項目がない | `項目が見つかりません。` |
| `loaded` で項目がある | 下の本体。`error` があれば (保存後の取り直しの失敗)、本体の上に `保存しましたが、最新の状態を読み込めませんでした。画面を読み込み直してください。` と `error` の内容を出す。本体は取り直しの前の内容のまま |

本体は、`/items` へ戻るリンク、名前の入力欄と `名前を保存`、キーと頻度の表示 (`(作成後は変更できません)` を添える)、`FieldTable`、次の注記、`NewFieldForm` を並べる。`名前を保存` は、`renameItem` の完了 (`finally`) まで `disabled` にする。別のタブとの同時更新は後勝ちとし、版の照合はしない (設計書のとおり)。

注記の文言 (そのまま使う):

```text
作成後に変えられるのは、フィールドの表示名と単位だけです。単位を変えると、過去の記録の履歴にも新しい単位が付きます。表記の言い換え (例: グラム → g) にだけ使ってください。意味を変えたいときは、新しいフィールドを追加して、古いフィールドを無効にしてください。古いフィールドの値を引き継ぎたいときは、SQL で行ってください。
```

- [ ] **Step 5: 型・lint・テストを通す**

Run: `npm run build`、`npm run lint`、`npm test`
Expected: すべてエラーなし。

- [ ] **Step 6: コミットする**

```bash
git add src/features/record-items src/pages/RecordItemDetailPage.tsx src/App.tsx
git commit -m "feat: 項目の詳細画面でフィールドの追加・表示変更・有効切替をできるようにする"
```

---

## Task 5: 一覧と項目作成を新しい流れにつなぐ

**Files:**
- Modify: `src/features/record-items/api.ts` (`NewItemInput`, `createItem`)
- Modify: `src/features/record-items/useRecordItems.ts` (`addItem`)
- Modify: `src/features/record-items/NewRecordItemForm.tsx`
- Modify: `src/features/record-items/RecordItemTable.tsx`
- Modify: `src/pages/RecordItemsPage.tsx`

**Interfaces:**
- Consumes: Task 4 の `/items/:id`。
- Produces:

```ts
export type NewItemInput = { name: string; itemKey: string; frequency: Frequency };
export async function createItem(input: NewItemInput): Promise<string>; // record_items に1行 insert し、作った id を返す。フィールドは作らない
// useRecordItems: addItem: (input: NewItemInput) => Promise<string>
```

- [ ] **Step 1: `createItem` と `addItem` を変える**

`createItem` からフィールドの insert と `RecordFieldInsert` の利用を取り除き (使われなくなった型の別名は消す)、insert した項目の `id` を返す。insert の失敗は Task 1B の `toError` で包み直して投げる (PR #3 3巡目指摘15)。`sort_order` の採番は現状のまま。

使われなくなる import も消す (PR #3 指摘11)。`tsconfig.app.json` の `noUnusedLocals: true` により、残すと `npm run build` が止まるため。

- `src/features/record-items/api.ts`: `import type { Database } from "../../types/database";` の行と、`../../types/app` からの import の `ValueType`。
- `src/features/record-items/NewRecordItemForm.tsx` (Step 2): `../../types/app` からの import の `ValueType`。
- ほかにも使われなくなったものがあれば、Step 4 の `npm run build` が指すので、合わせて消す。

- [ ] **Step 2: `NewRecordItemForm.tsx` を名前・キー・頻度だけにする**

値の種類・値のラベル・メモの入力欄と初期値を削る。Props を `{ onSubmit: (input: NewItemInput) => Promise<void> }` のまま保つ。

項目キーの確かめ (PR #3 指摘7):

- キーの入力欄の `pattern="[a-z0-9_-]+"` を `pattern={KEY_INPUT_PATTERN}` に替える (Task 3 の `keyRules.ts`)。今の値はブラウザが `v` フラグで解釈して文法エラーになり、無視されている。
- 送信時に、`onSubmit` を呼ぶ前に `parseKey(form.itemKey)` を通し、その戻り値を `itemKey` として渡す。投げられたら、既存の `catch` がそのメッセージを表示する。ブラウザの `pattern` は補助で、こちらを正とする。

- [ ] **Step 3: 一覧に詳細へのリンク列を足し、作成後に詳細画面へ移す**

`RecordItemTable` の最後に見出し `詳細` の列を足し、各行に `<Link to={`/items/${item.id}`}>詳細</Link>` を置く (無効な項目も含む)。`RecordItemsPage` は `addItem` の戻り値の id で `navigate(`/items/${id}`)` する。

- [ ] **Step 4: 型・lint・テストを通す**

Run: `npm run build`、`npm run lint`、`npm test`
Expected: すべてエラーなし。

- [ ] **Step 5: コミットする**

```bash
git add src/features/record-items src/pages/RecordItemsPage.tsx
git commit -m "feat: 項目は名前・キー・頻度で作り、詳細画面でフィールドを足す流れにする"
```

---

## Task 6: ドキュメントの更新と通しの確認

**Files:**
- Modify: `README.md` (「現時点で未実装の内容」の「記録項目の名前変更・削除、フィールド定義の編集UI」の行と、記録項目管理の説明)
- Modify: `docs/reviews/database-design-review.md` (「2. 記録済み定義の意味を変える更新を禁止する」の対応候補)
- Modify: `docs/superpowers/plans/2026-12-06-item-definition-editor.md` (この計画。末尾に「実施記録」を足す。PR #3 指摘12)

**Interfaces:**
- Consumes: Task 1〜5 (1B・2B を含む) の成果。既存の draft PR #3 (`feature/item-definition-editor` → `develop`)。
- Produces: なし。

- [ ] **Step 1: README を更新する**

未実装の行を「記録項目の削除、フィールドの削除・並べ替え、作成後の種類・必須・範囲・集約の変更」に改める。記録項目管理の説明に、作成後に変えられる範囲 (項目名、フィールドの表示名・単位)、単位の変更は過去の記録の履歴にも反映されるため表記の言い換えに使うこと (言い換えかどうかは利用者が判断する)、意味を変えたいときの手順 (新しいフィールドを追加して古いものを無効化)、値の引き継ぎは SQL で行うこと、任意の「はい / いいえ」はチェックしたときだけ記録されること、記録がある定義の頻度・種類・キーの変更は DB が拒否することを書く。

- [ ] **Step 2: 設計レビューの P0-2 を更新する**

対応候補のうち `frequency` と `value_type` の拒否にチェックを入れ、`item_key` / `field_key` は「記録がある場合は DB で拒否する」と明記してチェックを入れる。「定義更新を RPC 経由に寄せるか」は「寄せない (2026-12-06 判断。直接 UPDATE をトリガーで守る)」と書いてチェックを入れる。条件付き許可の列 (下限上限・文字数・必須・集約) は「DB では縛らず、画面では作成時のみ設定」と書き添える。

- [ ] **Step 3: 全体の検証を通す**

Run: `npm run build`、`npm run lint`、`npm run format:check`、`npm test`、`python scripts/p0-2/check_definition_guard.py`、`python scripts/p0-2/check_save_contract.py`、`node scripts/p0-2/check_concurrent_save.mjs`、`python scripts/p1/run_all.py`
Expected: すべてエラーなし・全件 OK。

- [ ] **Step 4: コミットする**

```bash
git add README.md docs/reviews/database-design-review.md
git commit -m "docs: 項目定義の編集範囲と P0-2 の対応状況を記録"
```

- [ ] **Step 5: ユーザーに画面での確認を依頼する**

ローカルの Supabase を起動したまま、ユーザーに `npm --prefix ~/Personal/develop/evluv-lifelog run dev` で次を確かめてもらう。

- 架空の項目「読書」(`reading`、1日1回) を作ると、詳細画面へ移る。
- 項目名を変更でき、一覧と記録画面に反映される。
- 詳細画面で、数値のフィールド (下限0・単位 `p`・集約 合計) と任意の「はい / いいえ」とテキスト (文字数上限100) を追加できる。種類を切り替えると、対象外の入力欄が消える。
- 表示名を変更でき、一覧と記録画面に反映される。
- 単位を変更でき、詳細画面と履歴に反映される (一覧と記録画面は単位を表示しない)。
- 名前の保存、行の保存、有効・無効の切り替え、フィールドの追加のボタンは、押してから処理が終わるまで押せない。
- フィールドを無効にすると記録画面から消え、有効に戻すと再び出る。
- 記録画面で、任意の「はい / いいえ」をチェックして保存すると履歴に出て、外して保存し直すと消える。
- フィールドが0個の架空の項目 (「水分補給」`hydration`、1日に複数回) を作って記録画面で保存すると、履歴に「水分補給」と「記録あり」が出る。
- 記録画面を開いたまま、別のタブの詳細画面でその項目のフィールドを無効化または再有効化し、元のタブで保存すると、「項目の設定が変わりました。画面を読み込み直してから保存してください」と出て保存されない (「保存に失敗しました」ではないこと。PR #3 3巡目指摘15)。読み込み直すと保存できる。
- 存在しない id (`/items/00000000-0000-0000-0000-000000000000`) を開くと「項目が見つかりません。」と出る。
- 他人の項目の id を開くと「項目が見つかりません。」と出る。id は、検証スクリプトが作ったユーザー (例: `p0-2`) の項目を、ローカルの Studio (`http://127.0.0.1:54323`) の `record_items` から控える (PR #3 指摘9)。
- 一覧で無効にした項目も、一覧のリンクから詳細画面を開け、名前の変更・フィールドの追加・フィールドの無効化ができる (PR #3 指摘9)。
- 同じ項目にすでにあるキーでフィールドを追加しようとすると、エラーが表示され、追加されない (PR #3 指摘9)。

結果 (場面ごとの OK / NG と、NG ならその様子) を、この計画の末尾に「## 実施記録」の節として足し、次のとおりコミットする (PR #3 指摘12)。

```bash
git add docs/superpowers/plans/2026-12-06-item-definition-editor.md
git commit -m "docs: 項目定義の編集画面の画面確認の実施記録を追加"
```

- [ ] **Step 6: push して、既存の draft PR #3 を更新する**

PR は新しく作らない。設計と計画のレビューに使った draft PR #3 (`feature/item-definition-editor` → `develop`) に、実装を積む (PR #3 指摘12)。

1. ユーザーに push の許可を求め、許可を得てから `git push origin feature/item-definition-editor` をする。
2. PR #3 の本文を、実装を含む内容 (Task ごとのコミット、検証の結果、画面確認の実施記録、マージで本番にマイグレーション2本が適用されること) に書き換える案をユーザーに見せ、許可を得てから `gh pr edit 3 --body-file <本文のファイル>` で更新する。
3. draft を外してよいかをユーザーに尋ね、許可を得てから `gh pr ready 3` をする。
4. マージはユーザーが行う。マージの前に Step 7 を済ませる。PR #3 の3巡目 (指摘13) では、本番の記録画面で入力途中の内容をマージの前に保存しておくよう伝える手順をここに置いていた。2026-12-10 に、本番につないで使っている画面がまだないことを確かめたので、この手順は外した (理由は Step 9)。

- [ ] **Step 7: マージ前に、本番の既存データの件数を確かめる**

今回のトリガーは既存の不整合を直さない。また、ガードは親子の所有者の一致を前提にしている (設計書「DB: 意味が変わる変更の拒否」、PR #3 指摘4)。さらに、本番には SQL で足した項目があり、初期3項目にない任意の「はい / いいえ」があるかもしれない。その `false` の値は、新しい画面で1日1回の記録を保存し直すと消える (PR #3 指摘10)。そのため、マージの前に本番で次の件数を確かめる。

エージェントは本番の DB に接続しない。次の SQL をユーザーに渡し、本番の Supabase のダッシュボードの SQL エディタで実行してもらう (読むだけの SQL。SQL エディタは RLS を通らないので、全ユーザーの行を数える)。

```sql
select '頻度の不一致 (記録と項目)' as check_name, count(*) as n
  from public.records r join public.record_items i on i.id = r.item_id
  where r.frequency <> i.frequency
union all
select '任意の「はい / いいえ」の false', count(*)
  from public.record_values v join public.record_fields f on f.id = v.field_id
  where f.value_type = 'boolean' and not f.is_required and v.value_bool = false
union all
select '所有者の不一致 (フィールドと項目)', count(*)
  from public.record_fields f join public.record_items i on i.id = f.item_id
  where f.user_id <> i.user_id
union all
select '所有者の不一致 (記録と項目)', count(*)
  from public.records r join public.record_items i on i.id = r.item_id
  where r.user_id <> i.user_id
union all
select '所有者の不一致 (値と記録)', count(*)
  from public.record_values v join public.records r on r.id = v.record_id
  where v.user_id <> r.user_id
union all
select '所有者の不一致 (値とフィールド)', count(*)
  from public.record_values v join public.record_fields f on f.id = v.field_id
  where v.user_id <> f.user_id;
```

Expected: 6行すべて `n` が0。

- ユーザーに渡す前に、エージェントがローカルの DB で同じ SQL を実行し、文法エラーなく6行が返ることを確かめる。Task 1B で入れた `pg` を使い、`check_concurrent_save.mjs` と同じ接続先 (`127.0.0.1:54322`、`postgres` ユーザー) に `node -e` で流す。
- 0件でない行があれば、マージせずにユーザーに報告し、対処を決める。エージェントは本番のデータを直さない。
- 結果 (各行の件数と実施日) は、PR #3 にコメントで残す (投稿の前にユーザーの許可を得る)。

- [ ] **Step 8: マージ後に、本番への適用を確かめる**

ユーザーが PR #3 をマージすると、`develop` への `supabase/migrations/**` の変更により、`.github/workflows/supabase-deploy.yml` が動く。流れは、空の DB での `db reset` による検証 (ジョブ `verify-empty-db`) → `db push` → 型の再生成とビルドの確認 → 型の差分があれば `develop` へコミット、の順 (PR #3 指摘10)。次のコマンドで確かめる (`gh` は単独で打ち、パイプでつながない)。

1. `gh run list --workflow supabase-deploy.yml --branch develop --limit 1` で、マージで動いた run の id を控える。
2. `gh run watch <run-id>` で終わるまで待つ。
3. `gh run view <run-id> --json conclusion,jobs --jq '.conclusion, (.jobs[] | .name + ": " + .conclusion)'` で、run とジョブの結果を読む。
4. `gh run view <run-id> --log` の「Migrations after push」の出力で、この PR の2本 (`*_guard_recorded_definition_changes` / `*_serialize_record_saves`) の Remote 欄が埋まっていることを読む。出力が長いので、必要な部分だけを読む。
5. 「Commit regenerated types」の結果を読む。Task 1B で型を再生成してあるので、`types unchanged` が期待。`committed` なら、`git fetch origin develop` のあと `git diff origin/develop~1 origin/develop -- src/types/database.ts` で差分を読み、ユーザーに報告する。

完了条件 (すべて満たしたら、Step 9 に進む):

- run の結果が `success` で、ジョブ `verify-empty-db` と `deploy` (本番適用) がどちらも `success`。
- 「Migrations after push」で、この PR の2本が本番に適用済み。
- 「Verify build with regenerated types」が `success`。
- 型が `unchanged`、または `committed` の差分をユーザーが確かめた。

結果は PR #3 にコメントで残す (投稿の前にユーザーの許可を得る)。満たさない条件があれば、フォールバックせずにユーザーに報告する。

- [ ] **Step 9: 本番の画面の切替が要らないことを確かめて記録する (PR #3 3巡目指摘13)**

Task 1B のマイグレーションは、旧シグネチャ `save_record(uuid, date, jsonb, timestamptz)` を消す。本番に適用されると、`p_field_ids` を送らない画面からの保存は、関数が見つからずに失敗する。PR #3 の3巡目では、本番の記録画面を開いたままのタブがあることを想定し、新しい画面の配信と、開いていたタブの読み込み直しの手順をここに置いていた。

2026-12-10 に、この切替は要らないとユーザーと判断した。理由は次のとおり。

- 本番の Supabase につないで日々使っている画面はない。React の画面は手元で動かすだけで、本番には配信していない。
- 旧 `save_record` を本番で呼ぶ画面は、Muse のスペースで作った疎通確認用の試作だけである。前の計画 (`2026-11-07-cloud-deploy-and-space-prototype.md`) でのログインと保存の確認のほかには使っていない。マージ後、この試作からは保存できなくなるが、引退扱いとして直さない。
- 本番につないで使う画面は、この PR の次の段階で初めて登場する。手元の React を本番の Supabase につなぎ、スペース用の項目を画面から作る段階である。その画面はマージの後に開くので、最初から新しい `save_record` を呼ぶ。読み込み直しの要る古いタブはない。

このため、この Step では次だけを行う。

1. Step 8 の完了条件を満たしていることを確かめる。満たしていなければ、先に進まない。
2. 新しい `save_record` で本番に保存できることは、次の段階で確かめる。その段階の計画に、項目を作った後に記録画面から1件保存し、成功して履歴に出ることを確かめる手順を入れる。エージェントは本番のデータに触れない。

結果 (Step 8 の完了条件を確かめた日と、試作を引退扱いにしたこと) は、Step 8 の結果と一緒に PR #3 にコメントで残す (投稿の前にユーザーの許可を得る)。この Step まで済んだら、この PR の作業は完了とする。

## 実施記録

### Task 6 Step 1〜4 (2026-12-13)

- Step 1: README に「記録項目の管理」の節を新設し、「現時点で未実装の内容」の行を改めた (`0e67943`)。計画の文言に加え、実装に合わせて次を書いた。DB が拒否する変更にフィールドのキー・所属項目の変更を含めた。必須の「はい / いいえ」はチェックなしでも保存されることを書いた。画面には値の引き継ぎ機能がないことを書いた。
- Step 2: `docs/reviews/database-design-review.md` の「2. 記録済み定義の意味を変える更新を禁止する」の対応候補4つにチェックを入れ、計画どおりの注記を書いた (`19b5b42`)。
- Step 3: ローカルの Supabase を起動して、次をすべて通した。

| 検証 | 結果 |
|---|---|
| `npm run build` | 成功 |
| `npm run lint` | 指摘なし |
| `npm run format:check` | 指摘なし |
| `npm test` | 31/31 件成功 |
| `python scripts/p0-2/check_definition_guard.py` | 25/25 OK |
| `python scripts/p0-2/check_save_contract.py` | 9/9 OK |
| `node scripts/p0-2/check_concurrent_save.mjs` | 5/5 OK |
| `python scripts/p1/run_all.py` | 46/46 OK (Step 2〜7) |

- Step 4: README と設計レビューは、別々のコミットにした (上記の2件)。

### Task 6 Step 5: 画面での確認 (2026-12-13、ユーザーが実施)

ローカルの Supabase と `npm run dev` の画面で、14場面すべて OK だった。

| # | 場面 | 結果 |
|---|---|---|
| 1 | 架空の項目「読書」(`reading`、1日1回) を作ると、詳細画面へ移る | OK |
| 2 | 項目名を変更でき、一覧と記録画面に反映される | OK |
| 3 | 数値 (下限0・単位 `p`・集約 合計)、任意の「はい / いいえ」、テキスト (文字数上限100) のフィールドを追加できる。種類を切り替えると、対象外の入力欄が消える | OK |
| 4 | 表示名を変更でき、項目一覧のフィールド列と記録画面に反映される | OK |
| 5 | 単位を変更でき、詳細画面と履歴 (変更前の記録を含む) に反映される。項目一覧と記録画面は単位を表示しない | OK |
| 6 | 名前の保存・行の保存・有効と無効の切替・フィールドの追加のボタンは、処理が終わるまで押せない (開発者ツールで通信を遅くして確認) | OK |
| 7 | フィールドを無効にすると記録画面から消え、有効に戻すと再び出る | OK |
| 8 | 任意の「はい / いいえ」は、チェックして保存すると履歴に出て、外して保存し直すと消える | OK |
| 9 | フィールドが0個の項目「水分補給」(`hydration`、1日に複数回) を保存すると、履歴に「水分補給」と「記録あり」が出る | OK |
| 10 | 記録画面を開いたまま別のタブでフィールドを無効化・再有効化すると、保存時に「項目の設定が変わりました。画面を読み込み直してから保存してください」と出て保存されない。読み込み直すと保存できる | OK |
| 11 | 存在しない id を開くと「項目が見つかりません。」と出る | OK |
| 12 | 他人の項目の id (検証スクリプトが作ったユーザーの項目) を開くと「項目が見つかりません。」と出る | OK |
| 13 | 一覧で無効にした項目も、詳細画面を開けて、名前の変更・フィールドの追加・フィールドの無効化ができる | OK |
| 14 | 同じ項目にあるキーでフィールドを追加しようとすると、エラーが出て追加されない | OK |

場面14で出たエラーは、DB の英語のメッセージ (`duplicate key value violates unique constraint "record_fields_item_id_field_key_key"`) がそのまま画面に出るものだった。動きは計画どおりだが、ほかの日本語のメッセージと揃っていない。ユーザーと相談し、この PR では直さず、先送りにした「英語の内部メッセージが画面に出る」課題と一緒に、あとで検討することにした。
