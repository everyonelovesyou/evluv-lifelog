import { supabase } from "../../lib/supabase/client";
import { toError } from "../../lib/supabase/toError";
import type {
  Frequency,
  RecordItem,
  RecordItemWithFields,
} from "../../types/app";
import { type NewFieldValues, nextFieldSortOrder } from "./buildFieldInsert";

export type NewItemInput = {
  name: string;
  itemKey: string;
  frequency: Frequency;
};

export async function fetchAllItemsWithFields(): Promise<
  RecordItemWithFields[]
> {
  const { data, error } = await supabase
    .from("record_items")
    .select("*, record_fields(*)")
    .order("sort_order")
    .order("sort_order", { referencedTable: "record_fields" });
  if (error) throw error;
  return data;
}

export async function createItem(input: NewItemInput): Promise<string> {
  const { data: userData, error: userError } = await supabase.auth.getUser();
  if (userError) throw userError;
  const user = userData.user;
  if (!user) throw new Error("ログインしていません");

  const { data: last, error: lastError } = await supabase
    .from("record_items")
    .select("sort_order")
    .order("sort_order", { ascending: false })
    .limit(1)
    .maybeSingle();
  if (lastError) throw lastError;

  const { data: item, error: itemError } = await supabase
    .from("record_items")
    .insert({
      user_id: user.id,
      name: input.name,
      item_key: input.itemKey,
      frequency: input.frequency,
      sort_order: (last?.sort_order ?? 0) + 1,
    })
    .select("id")
    .single();
  if (itemError) throw toError(itemError);
  return item.id;
}

export async function setItemActive(
  itemId: string,
  isActive: boolean,
): Promise<void> {
  const { error } = await supabase
    .from("record_items")
    .update({ is_active: isActive })
    .eq("id", itemId);
  if (error) throw error;
}

// 上下ボタンによる並べ替え: 隣接する2項目の sort_order を入れ替える
export async function swapSortOrder(
  a: Pick<RecordItem, "id" | "sort_order">,
  b: Pick<RecordItem, "id" | "sort_order">,
): Promise<void> {
  const { error: errorA } = await supabase
    .from("record_items")
    .update({ sort_order: b.sort_order })
    .eq("id", a.id);
  if (errorA) throw errorA;

  const { error: errorB } = await supabase
    .from("record_items")
    .update({ sort_order: a.sort_order })
    .eq("id", b.id);
  if (errorB) throw errorB;
}

export async function renameItem(itemId: string, name: string): Promise<void> {
  const trimmed = name.trim();
  if (trimmed === "") throw new Error("項目名を入力してください");
  const { error } = await supabase
    .from("record_items")
    .update({ name: trimmed })
    .eq("id", itemId);
  if (error) throw toError(error);
}

export async function addField(
  item: RecordItemWithFields,
  values: NewFieldValues,
): Promise<void> {
  const { data: userData, error: userError } = await supabase.auth.getUser();
  if (userError) throw toError(userError);
  const user = userData.user;
  if (!user) throw new Error("ログインしていません");

  const { error } = await supabase.from("record_fields").insert({
    ...values,
    item_id: item.id,
    user_id: user.id,
    sort_order: nextFieldSortOrder(item.record_fields),
  });
  if (error) throw toError(error);
}

// label と unit を1回の update で変える
export async function updateFieldDisplay(
  fieldId: string,
  label: string,
  unit: string | null,
): Promise<void> {
  const { error } = await supabase
    .from("record_fields")
    .update({ label, unit })
    .eq("id", fieldId);
  if (error) throw toError(error);
}

export async function setFieldActive(
  fieldId: string,
  isActive: boolean,
): Promise<void> {
  const { error } = await supabase
    .from("record_fields")
    .update({ is_active: isActive })
    .eq("id", fieldId);
  if (error) throw toError(error);
}
