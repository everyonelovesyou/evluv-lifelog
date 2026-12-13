// P0-2 (PR #3 指摘1・3) 検証: 保存と定義の変更が直列化されることを、2本の接続で確かめる。
//
// 保存する接続 (A) と定義を変える接続 (B) を同時に開き、片方の確定を待たずにもう片方を投げる。
// 監視用の接続 (C) で、後から来た側がロック待ち (wait_event_type = 'Lock') になることを確かめ、
// 先の側を確定させたあとの結果を見る。
//
// ローカル専用。接続先はローカル Supabase の DB (supabase/config.toml の [db] port)。
// テスト用のユーザーと項目は消さない (npm run db:reset で消える)。
//
// 使い方 (リポジトリのルートから):
//     node scripts/p0-2/check_concurrent_save.mjs

import pg from "pg";

const CONNECTION = "postgresql://postgres:postgres@127.0.0.1:54322/postgres";
const MSG_ITEM_FREQUENCY = "記録がある項目の頻度は変更できません";
const MSG_FIELD_TYPE =
  "記録があるフィールドの種類は変更できません。新しいフィールドを追加してください";

if (new URL(CONNECTION).hostname !== "127.0.0.1") {
  console.error(`ローカル以外の接続先は拒否します: ${CONNECTION}`);
  process.exit(1);
}

const results = [];

function check(name, ok, detail = "") {
  results.push(ok);
  console.log(`[${ok ? "OK" : "NG"}] ${name}`);
  if (detail) console.log(`      ${detail}`);
}

async function connect() {
  const client = new pg.Client({ connectionString: CONNECTION });
  await client.connect();
  await client.query("set lock_timeout = '10s'");
  await client.query("set statement_timeout = '15s'");
  const { rows } = await client.query("select pg_backend_pid() as pid");
  client.pid = rows[0].pid;
  return client;
}

// トランザクションの中で、本人の権限に切り替える
async function asUser(client, userId) {
  await client.query("set local role authenticated");
  await client.query(
    "select set_config('request.jwt.claims', json_build_object('sub', $1::text, 'role', 'authenticated')::text, true)",
    [userId],
  );
}

// 投げた問い合わせの結果を、成功・失敗のどちらも値として受け取る
function settle(promise) {
  return promise.then(
    (res) => ({ ok: true, res }),
    (err) => ({ ok: false, err }),
  );
}

async function sleep(ms) {
  await new Promise((resolve) => setTimeout(resolve, ms));
}

// pid の接続がロック待ちになるのを、最大5秒、100ms 間隔で確かめる
async function waitsOnLock(monitor, pid) {
  for (let i = 0; i < 50; i++) {
    const { rows } = await monitor.query(
      "select wait_event_type from pg_stat_activity where pid = $1",
      [pid],
    );
    if (rows[0]?.wait_event_type === "Lock") return true;
    await sleep(100);
  }
  return false;
}

async function recordsLockCount(monitor, pid) {
  const { rows } = await monitor.query(
    "select count(*)::int as n from pg_locks l join pg_class c on c.oid = l.relation where l.pid = $1 and c.relname = 'records' and c.relnamespace = 'public'::regnamespace",
    [pid],
  );
  return rows[0].n;
}

function describe(settled) {
  if (!settled) return "未実行";
  return settled.ok ? "成功" : `失敗: ${settled.err.message}`;
}

const SAVE_SQL =
  "select public.save_record($1, current_date, '{}'::uuid[], '[]'::jsonb) as id";

// A と B を新しく開き、場面を実行する。途中で失敗したら NG として記録し、両方を巻き戻して閉じる
async function scenario(name, body) {
  const a = await connect();
  const b = await connect();
  const pending = [];
  try {
    await body({ a, b, pending });
  } catch (err) {
    check(name, false, `場面の途中で失敗: ${err.message}`);
  } finally {
    await Promise.all(pending.map((p) => p.catch(() => {})));
    for (const client of [a, b]) {
      await client.query("rollback").catch(() => {});
      await client.end().catch(() => {});
    }
  }
}

async function main() {
  const admin = await connect();
  const monitor = await connect();

  // --- 準備 ---
  const email = `p0-2-concurrency-${Date.now()}@example.com`;
  const {
    rows: [user],
  } = await admin.query(
    "insert into auth.users (id, aud, role, email) values (gen_random_uuid(), 'authenticated', 'authenticated', $1) returning id",
    [email],
  );
  const userId = user.id;

  async function addItem(letter, frequency) {
    const { rows } = await admin.query(
      "insert into public.record_items (user_id, name, item_key, frequency, sort_order) values ($1, $2, $3, $4, 10) returning id",
      [userId, `読書${letter.toUpperCase()}`, `reading_${letter}`, frequency],
    );
    return rows[0].id;
  }

  async function addField(itemId, key, valueType) {
    const { rows } = await admin.query(
      "insert into public.record_fields (item_id, user_id, field_key, label, value_type, is_required, sort_order) values ($1, $2, $3, $3, $4, false, 1) returning id",
      [itemId, userId, key, valueType],
    );
    return rows[0].id;
  }

  const readingA = await addItem("a", "multiple");
  const readingB = await addItem("b", "multiple");
  const readingC = await addItem("c", "daily");
  const readingD = await addItem("d", "daily");
  const readingE = await addItem("e", "daily");
  const memoE = await addField(readingE, "memo", "text");
  const readingF = await addItem("f", "daily");
  const pagesF = await addField(readingF, "pages", "number");
  const {
    rows: [recordF],
  } = await admin.query(
    "insert into public.records (user_id, item_id, recorded_on) values ($1, $2, current_date) returning id",
    [userId, readingF],
  );

  console.log("\n=== P0-2: 保存と定義の変更の直列化 ===");

  // 1. 保存が先なら定義の変更は拒否される
  {
    const name = "保存が先なら定義の変更は拒否される";
    await scenario(name, async ({ a, b, pending }) => {
      await a.query("begin");
      await asUser(a, userId);
      const saved = await a.query(SAVE_SQL, [readingA]);
      const recordId = saved.rows[0].id;
      await b.query("begin");
      const update = settle(
        b.query(
          "update public.record_items set frequency = 'daily' where id = $1",
          [readingA],
        ),
      );
      pending.push(update);
      const waited = await waitsOnLock(monitor, b.pid);
      await a.query("commit");
      const result = await update;
      await b.query("rollback");
      const item = await monitor.query(
        "select frequency from public.record_items where id = $1",
        [readingA],
      );
      const record = await monitor.query(
        "select frequency from public.records where id = $1",
        [recordId],
      );
      const itemFrequency = item.rows[0]?.frequency;
      const recordFrequency = record.rows[0]?.frequency;
      check(
        name,
        waited &&
          !result.ok &&
          result.err.message.includes(MSG_ITEM_FREQUENCY) &&
          itemFrequency === "multiple" &&
          recordFrequency === "multiple",
        `B の待ち=${waited} B の update=${describe(result)} 項目=${itemFrequency} 記録=${recordFrequency}`,
      );
    });
  }

  // 2. 定義の変更が先なら新しい頻度で保存される
  {
    const name = "定義の変更が先なら新しい頻度で保存される";
    await scenario(name, async ({ a, b, pending }) => {
      await b.query("begin");
      await b.query(
        "update public.record_items set frequency = 'daily' where id = $1",
        [readingB],
      );
      await a.query("begin");
      await asUser(a, userId);
      const save = settle(a.query(SAVE_SQL, [readingB]));
      pending.push(save);
      const waited = await waitsOnLock(monitor, a.pid);
      const recordsLocks = waited ? await recordsLockCount(monitor, a.pid) : -1;
      await b.query("commit");
      const result = await save;
      if (result.ok) await a.query("commit");
      const recordId = result.ok ? result.res.rows[0].id : null;
      const item = await monitor.query(
        "select frequency from public.record_items where id = $1",
        [readingB],
      );
      const record = await monitor.query(
        "select frequency from public.records where id = $1",
        [recordId],
      );
      const itemFrequency = item.rows[0]?.frequency;
      const recordFrequency = record.rows[0]?.frequency;
      check(
        name,
        waited &&
          recordsLocks === 0 &&
          result.ok &&
          recordId !== null &&
          itemFrequency === "daily" &&
          recordFrequency === "daily",
        `A の待ち=${waited} 待っているあいだの records のロック=${recordsLocks} A の保存=${describe(result)} 項目=${itemFrequency} 記録=${recordFrequency}`,
      );
    });
  }

  // 3. 値の直接書き込みが先なら種類の変更は拒否される
  {
    const name = "値の直接書き込みが先なら種類の変更は拒否される";
    await scenario(name, async ({ a, b, pending }) => {
      await a.query("begin");
      await asUser(a, userId);
      await a.query(
        "insert into public.record_values (record_id, field_id, user_id, value_number) values ($1, $2, $3, 10)",
        [recordF.id, pagesF, userId],
      );
      await b.query("begin");
      const update = settle(
        b.query(
          "update public.record_fields set value_type = 'text' where id = $1",
          [pagesF],
        ),
      );
      pending.push(update);
      const waited = await waitsOnLock(monitor, b.pid);
      await a.query("commit");
      const result = await update;
      await b.query("rollback");
      const field = await monitor.query(
        "select value_type from public.record_fields where id = $1",
        [pagesF],
      );
      const values = await monitor.query(
        "select value_number from public.record_values where record_id = $1 and field_id = $2",
        [recordF.id, pagesF],
      );
      const valueType = field.rows[0]?.value_type;
      const numbers = values.rows.map((r) => Number(r.value_number));
      check(
        name,
        waited &&
          !result.ok &&
          result.err.message.includes(MSG_FIELD_TYPE) &&
          valueType === "number" &&
          numbers.length === 1 &&
          numbers[0] === 10,
        `B の待ち=${waited} B の update=${describe(result)} 種類=${valueType} 値=${JSON.stringify(numbers)}`,
      );
    });
  }

  // 4. 照合のあとのフィールド追加は保存の確定まで待たされる
  {
    const name = "照合のあとのフィールド追加は保存の確定まで待たされる";
    await scenario(name, async ({ a, b, pending }) => {
      await a.query("begin");
      await asUser(a, userId);
      await a.query(SAVE_SQL, [readingC]);
      await b.query("begin");
      await asUser(b, userId);
      // 画面の追加と同じ列 (buildFieldInsert の値に item_id / user_id / sort_order を足したもの)
      const insert = settle(
        b.query(
          `insert into public.record_fields
             (item_id, user_id, sort_order, label, field_key, value_type, is_required,
              min_value, max_value, unit, history_aggregation, max_length)
           values ($1, $2, 1, 'pages', 'pages', 'number', false, null, null, null, 'none', null)`,
          [readingC, userId],
        ),
      );
      pending.push(insert);
      const waited = await waitsOnLock(monitor, b.pid);
      await a.query("commit");
      const result = await insert;
      if (result.ok) await b.query("commit");
      const fields = await monitor.query(
        "select field_key from public.record_fields where item_id = $1 and is_active",
        [readingC],
      );
      const keys = fields.rows.map((r) => r.field_key);
      check(
        name,
        waited && result.ok && keys.length === 1 && keys[0] === "pages",
        `B の待ち=${waited} B の insert=${describe(result)} 有効フィールド=${JSON.stringify(keys)}`,
      );
    });
  }

  // 5. 照合のあとの移し先への移動は保存の確定まで待たされる
  {
    const name = "照合のあとの移し先への移動は保存の確定まで待たされる";
    await scenario(name, async ({ a, b, pending }) => {
      await a.query("begin");
      await asUser(a, userId);
      await a.query(SAVE_SQL, [readingD]);
      await b.query("begin");
      const update = settle(
        b.query("update public.record_fields set item_id = $1 where id = $2", [
          readingD,
          memoE,
        ]),
      );
      pending.push(update);
      const waited = await waitsOnLock(monitor, b.pid);
      await a.query("commit");
      const result = await update;
      if (result.ok) await b.query("commit");
      const field = await monitor.query(
        "select item_id from public.record_fields where id = $1",
        [memoE],
      );
      const itemId = field.rows[0]?.item_id;
      check(
        name,
        waited && result.ok && itemId === readingD,
        `B の待ち=${waited} B の update=${describe(result)} memo の項目=${itemId === readingD ? "reading_d" : itemId === readingE ? "reading_e" : itemId}`,
      );
    });
  }

  await admin.end();
  await monitor.end();

  const passed = results.filter(Boolean).length;
  console.log(
    `\nP0-2: 保存と定義の変更の直列化: ${passed}/${results.length} OK`,
  );
  process.exit(results.every(Boolean) ? 0 : 1);
}

main().catch((err) => {
  console.error(`実行できませんでした: ${err.message}`);
  process.exit(1);
});
