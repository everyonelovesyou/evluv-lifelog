import { useCallback, useEffect, useState } from "react";
import type { RecordItemWithFields } from "../../types/app";
import {
  addField as addFieldApi,
  createItem,
  fetchAllItemsWithFields,
  type NewItemInput,
  renameItem as renameItemApi,
  setFieldActive,
  setItemActive,
  swapSortOrder,
  updateFieldDisplay as updateFieldDisplayApi,
} from "./api";
import type { NewFieldValues } from "./buildFieldInsert";

type RecordItemsState = {
  items: RecordItemWithFields[];
  loading: boolean;
  loaded: boolean;
  error: string | null;
  addItem: (input: NewItemInput) => Promise<string>;
  toggleActive: (itemId: string) => Promise<void>;
  moveItem: (itemId: string, direction: "up" | "down") => Promise<void>;
  renameItem: (itemId: string, name: string) => Promise<void>;
  addField: (itemId: string, values: NewFieldValues) => Promise<void>;
  updateFieldDisplay: (
    fieldId: string,
    label: string,
    unit: string | null,
  ) => Promise<void>;
  toggleFieldActive: (fieldId: string) => Promise<void>;
};

export function useRecordItems(): RecordItemsState {
  const [items, setItems] = useState<RecordItemWithFields[]>([]);
  const [loading, setLoading] = useState(true);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    try {
      setItems(await fetchAllItemsWithFields());
      setLoaded(true);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "読み込みに失敗しました");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const addItem = useCallback(
    async (input: NewItemInput) => {
      const id = await createItem(input);
      await reload();
      return id;
    },
    [reload],
  );

  const toggleActive = useCallback(
    async (itemId: string) => {
      const item = items.find((i) => i.id === itemId);
      if (!item) return;
      await setItemActive(itemId, !item.is_active);
      await reload();
    },
    [items, reload],
  );

  const moveItem = useCallback(
    async (itemId: string, direction: "up" | "down") => {
      const index = items.findIndex((i) => i.id === itemId);
      if (index < 0) return;
      const targetIndex = direction === "up" ? index - 1 : index + 1;
      if (targetIndex < 0 || targetIndex >= items.length) return;
      await swapSortOrder(items[index], items[targetIndex]);
      await reload();
    },
    [items, reload],
  );

  const renameItem = useCallback(
    async (itemId: string, name: string) => {
      await renameItemApi(itemId, name);
      await reload();
    },
    [reload],
  );

  const addField = useCallback(
    async (itemId: string, values: NewFieldValues) => {
      const item = items.find((i) => i.id === itemId);
      if (!item) throw new Error("項目が見つかりません");
      await addFieldApi(item, values);
      await reload();
    },
    [items, reload],
  );

  const updateFieldDisplay = useCallback(
    async (fieldId: string, label: string, unit: string | null) => {
      await updateFieldDisplayApi(fieldId, label, unit);
      await reload();
    },
    [reload],
  );

  const toggleFieldActive = useCallback(
    async (fieldId: string) => {
      const field = items
        .flatMap((i) => i.record_fields)
        .find((f) => f.id === fieldId);
      if (!field) return;
      await setFieldActive(fieldId, !field.is_active);
      await reload();
    },
    [items, reload],
  );

  return {
    items,
    loading,
    loaded,
    error,
    addItem,
    toggleActive,
    moveItem,
    renameItem,
    addField,
    updateFieldDisplay,
    toggleFieldActive,
  };
}
