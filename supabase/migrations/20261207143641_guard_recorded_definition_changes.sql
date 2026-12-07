-- 記録がある定義の意味変更の禁止 (P0-2) と、記録側からの付け替えの禁止 (PR #3 指摘2)
-- 意味を変えたいときは、新しいフィールドを作る。

-- 1. 記録がある項目の頻度・キーは変更できない
create or replace function public.guard_recorded_item_changes()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.frequency is distinct from old.frequency
     and exists (select 1 from public.records where item_id = old.id) then
    raise exception '記録がある項目の頻度は変更できません';
  end if;
  if new.item_key is distinct from old.item_key
     and exists (select 1 from public.records where item_id = old.id) then
    raise exception '記録がある項目のキーは変更できません';
  end if;
  return new;
end;
$$;

comment on function public.guard_recorded_item_changes() is
  'P0-2: 記録済み定義の意味変更の禁止。意味を変えたいときは新しいフィールドを作る';

create trigger guard_recorded_item_changes
  before update on public.record_items
  for each row execute function public.guard_recorded_item_changes();

-- 2. 値があるフィールドの種類・キー・所属項目は変更できない
create or replace function public.guard_recorded_field_changes()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if (new.value_type is distinct from old.value_type
      or new.field_key is distinct from old.field_key
      or new.item_id is distinct from old.item_id)
     and exists (select 1 from public.record_values where field_id = old.id) then
    if new.value_type is distinct from old.value_type then
      raise exception '記録があるフィールドの種類は変更できません。新しいフィールドを追加してください';
    elsif new.field_key is distinct from old.field_key then
      raise exception '記録があるフィールドのキーは変更できません';
    else
      raise exception '記録があるフィールドは別の項目へ移せません';
    end if;
  end if;
  return new;
end;
$$;

comment on function public.guard_recorded_field_changes() is
  'P0-2: 記録済み定義の意味変更の禁止。意味を変えたいときは新しいフィールドを作る';

create trigger guard_recorded_field_changes
  before update on public.record_fields
  for each row execute function public.guard_recorded_field_changes();

-- 3. 記録は別の項目へ移せない
create or replace function public.guard_record_reassign()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.item_id is distinct from old.item_id then
    raise exception '記録は別の項目へ移せません';
  end if;
  return new;
end;
$$;

comment on function public.guard_record_reassign() is
  'PR #3 指摘2: 記録側から所属を付け替えて、定義のガードを外すことを防ぐ。付け直したいときは記録し直して元を消す';

create trigger guard_record_reassign
  before update on public.records
  for each row execute function public.guard_record_reassign();

-- 4. 値は別の記録・別のフィールドへ移せない
create or replace function public.guard_record_value_reassign()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.record_id is distinct from old.record_id then
    raise exception '値は別の記録へ移せません';
  end if;
  if new.field_id is distinct from old.field_id then
    raise exception '値は別のフィールドへ移せません';
  end if;
  return new;
end;
$$;

comment on function public.guard_record_value_reassign() is
  'PR #3 指摘2: 記録側から所属を付け替えて、定義のガードを外すことを防ぐ。付け直したいときは記録し直して元を消す';

create trigger guard_record_value_reassign
  before update on public.record_values
  for each row execute function public.guard_record_value_reassign();
