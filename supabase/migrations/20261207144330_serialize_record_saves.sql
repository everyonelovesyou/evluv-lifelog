-- 保存と定義の変更の直列化 (PR #3 指摘1) と、保存時のフィールド構成の照合 (PR #3 指摘3)
--
-- 保存側は共有ロック (for share) を2か所で取る。
--   - save_record の入口: 項目の行と、その項目のフィールドの行すべて
--   - 既存トリガー sync_record_frequency / validate_record_value: 定義の行
-- 定義の変更のガード (guard_recorded_item_changes / guard_recorded_field_changes) にはロックを足さない。
-- 定義の変更 (update) は行の排他ロックを取るため、保存の共有ロックと競合して直列化される。
-- フィールドの追加と別の項目からの移動は、新設トリガー lock_item_for_field_change が
-- 追加先・移し先の項目の行を for no key update でロックし、照合を通った保存の確定まで待たせる。

-- 1. save_record: 必須の引数 p_field_ids を足し、入口でロックを取ってから構成を照合する
--    旧シグネチャは例外だけを投げる関数としても残さない
drop function public.save_record(uuid, date, jsonb, timestamptz);

--    20261107131505_protect_history_from_definition_delete.sql の定義から変更したのは次の4か所のみ。
--    (1) p_field_ids が null なら拒否する
--    (2) 入口の項目の読み取りを for share にする
--    (3) その項目のフィールドの行を、有効・無効を問わず for share でロックする
--    (4) 現在の有効フィールドの ID の集合と p_field_ids の集合を比べ、違えば拒否する
create function public.save_record(
  p_item_id uuid,
  p_recorded_on date,
  p_field_ids uuid[],
  p_values jsonb default '[]'::jsonb,
  p_recorded_at timestamptz default now()
)
returns uuid
language plpgsql
security invoker
set search_path = ''
as $$
declare
  v_item public.record_items%rowtype;
  v_record_id uuid;
  v_value jsonb;
  v_field public.record_fields%rowtype;
  v_missing_field text;
begin
  -- (1) 構成の一覧がない保存は受け付けない
  if p_field_ids is null then
    raise exception 'p_field_ids is required';
  end if;

  -- (2) 頻度の分岐と構成の照合を、確定した定義に対して行うため、項目の行を共有ロックする
  select * into v_item from public.record_items where id = p_item_id for share;
  if not found then
    raise exception 'record item % not found', p_item_id;
  end if;
  if not v_item.is_active then
    raise exception 'record item % is inactive', v_item.item_key;
  end if;

  -- (3) フィールドの行を有効・無効を問わずロックする
  --     (is_active で絞ると、再有効化の途中の行を待たずに素通りするため)
  perform 1 from public.record_fields where item_id = p_item_id for share;

  -- (4) 画面が読み込んだ構成と、現在の有効フィールドの集合を比べる (並び順と重複は問わない)
  if exists (
       select f.id from public.record_fields f
         where f.item_id = p_item_id and f.is_active
       except
       select unnest(p_field_ids)
     )
     or exists (
       select unnest(p_field_ids)
       except
       select f.id from public.record_fields f
         where f.item_id = p_item_id and f.is_active
     ) then
    raise exception '項目の設定が変わりました。画面を読み込み直してから保存してください';
  end if;

  if v_item.frequency = 'daily' then
    select id into v_record_id
      from public.records
      where item_id = p_item_id and recorded_on = p_recorded_on;

    if v_record_id is not null then
      update public.records set recorded_at = p_recorded_at where id = v_record_id;
      -- 無効フィールドの既存値は削除しない (入力に現れず再登録されないため)
      delete from public.record_values v
      where v.record_id = v_record_id
        and exists (
          select 1 from public.record_fields f
          where f.id = v.field_id and f.is_active
        );
    end if;
  end if;

  if v_record_id is null then
    insert into public.records (user_id, item_id, recorded_on, recorded_at)
      values (auth.uid(), p_item_id, p_recorded_on, p_recorded_at)
      returning id into v_record_id;
  end if;

  for v_value in select * from jsonb_array_elements(p_values) loop
    -- フィールドを引いて送信値の扱いを決める
    select * into v_field from public.record_fields
      where id = (v_value ->> 'field_id')::uuid;

    -- 存在しない field_id はエラー (RLS のため他ユーザーのフィールドも not found になる)
    if not found then
      raise exception 'record field % not found', v_value ->> 'field_id';
    end if;

    -- 別項目の field_id はエラー
    if v_field.item_id <> p_item_id or v_field.user_id <> auth.uid() then
      raise exception 'field % does not belong to item %', v_field.id, p_item_id;
    end if;

    -- 正当な無効フィールドの送信値だけを無視する (既存値は削除の対象外で保持される)
    if not v_field.is_active then
      continue;
    end if;

    -- すべての値が空の要素はスキップ (空メモなど)
    if v_value ->> 'value_bool' is null
      and v_value ->> 'value_number' is null
      and nullif(v_value ->> 'value_text', '') is null then
      continue;
    end if;

    insert into public.record_values (record_id, field_id, user_id, value_bool, value_number, value_text)
    values (
      v_record_id,
      (v_value ->> 'field_id')::uuid,
      auth.uid(),
      (v_value ->> 'value_bool')::boolean,
      (v_value ->> 'value_number')::numeric,
      nullif(v_value ->> 'value_text', '')
    );
  end loop;

  -- 必須フィールドがすべて揃っているか検証
  select f.field_key into v_missing_field
    from public.record_fields f
    where f.item_id = p_item_id
      and f.is_required
      and f.is_active
      and not exists (
        select 1 from public.record_values v
        where v.record_id = v_record_id and v.field_id = f.id
      )
    limit 1;

  if v_missing_field is not null then
    raise exception 'required field % is missing', v_missing_field;
  end if;

  return v_record_id;
end;
$$;

grant execute on function public.save_record(uuid, date, uuid[], jsonb, timestamptz) to authenticated;

comment on function public.save_record(uuid, date, uuid[], jsonb, timestamptz) is
  'PR #3 指摘1・3: 入口で項目の行とフィールドの行を for share でロックし、頻度の分岐と構成の照合を確定した定義に対して行う。'
  '画面が読み込んだ有効フィールドの ID (p_field_ids) が現在の有効フィールドと違えば保存を断る。'
  'トリガー側 (sync_record_frequency / validate_record_value) のロックは save_record を経由しない直接書き込みを守るためで、どちらも消さないこと';

-- 2. sync_record_frequency: 頻度の読み取りを for share にする
create or replace function public.sync_record_frequency()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  v_frequency text;
begin
  select frequency into v_frequency
    from public.record_items
    where id = new.item_id
    for share;

  if v_frequency is null then
    raise exception 'record item % not found', new.item_id;
  end if;

  new.frequency := v_frequency;
  return new;
end;
$$;

comment on function public.sync_record_frequency() is
  'records.frequency を項目定義から転記する。PR #3 指摘1: save_record を経由しない直接書き込みでも定義の変更と直列化するため、項目の行を for share でロックする。'
  'save_record の入口のロック (頻度の分岐を確定した定義に対して行うため) と、このロックの両方が要る';

-- 3. validate_record_value: フィールドの読み取りを for share にする
create or replace function public.validate_record_value()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  v_field public.record_fields%rowtype;
  v_record public.records%rowtype;
begin
  select * into v_field from public.record_fields where id = new.field_id for share;
  if not found then
    raise exception 'record field % not found', new.field_id;
  end if;

  select * into v_record from public.records where id = new.record_id;
  if not found then
    raise exception 'record % not found', new.record_id;
  end if;

  if v_field.item_id <> v_record.item_id then
    raise exception 'field % does not belong to the item of record %', new.field_id, new.record_id;
  end if;

  if new.user_id <> v_record.user_id or new.user_id <> v_field.user_id then
    raise exception 'user_id mismatch between record_values, records and record_fields';
  end if;

  case v_field.value_type
    when 'boolean' then
      if new.value_bool is null then
        raise exception 'field % (boolean) requires value_bool', v_field.field_key;
      end if;
    when 'number' then
      if new.value_number is null then
        raise exception 'field % (number) requires value_number', v_field.field_key;
      end if;
    when 'score' then
      if new.value_number is null then
        raise exception 'field % (score) requires value_number', v_field.field_key;
      end if;
    when 'text' then
      if new.value_text is null then
        raise exception 'field % (text) requires value_text', v_field.field_key;
      end if;
  end case;

  if new.value_number is not null then
    if v_field.min_value is not null and new.value_number < v_field.min_value then
      raise exception 'field % value % is below minimum %', v_field.field_key, new.value_number, v_field.min_value;
    end if;
    if v_field.max_value is not null and new.value_number > v_field.max_value then
      raise exception 'field % value % exceeds maximum %', v_field.field_key, new.value_number, v_field.max_value;
    end if;
  end if;

  if new.value_text is not null
    and v_field.max_length is not null
    and char_length(new.value_text) > v_field.max_length then
    raise exception 'field % text exceeds max length %', v_field.field_key, v_field.max_length;
  end if;

  return new;
end;
$$;

comment on function public.validate_record_value() is
  'record_values の整合性 (所属・所有者・種類・範囲) を検証する。PR #3 指摘1: save_record を経由しない直接書き込みでも定義の変更と直列化するため、フィールドの行を for share でロックする。'
  'save_record の入口のロック (構成の照合を確定した定義に対して行うため) と、このロックの両方が要る';

-- 4. lock_item_for_field_change: フィールドの追加・移動で、追加先・移し先の項目の行をロックする
create function public.lock_item_for_field_change()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  if tg_op = 'UPDATE' and new.item_id is not distinct from old.item_id then
    return new;
  end if;

  perform 1 from public.record_items where id = new.item_id for no key update;
  return new;
end;
$$;

comment on function public.lock_item_for_field_change() is
  'PR #3 再レビュー指摘3′: 新しいフィールドの行は save_record の入口でロックできないため、親の項目の行で止める。'
  '追加先・移し先の項目の行を for no key update でロックし、save_record の入口の for share と競合させて、'
  '照合を通った保存の確定までフィールドの追加・移動を待たせる';

create trigger lock_item_for_field_change
  before insert or update of item_id on public.record_fields
  for each row execute function public.lock_item_for_field_change();
