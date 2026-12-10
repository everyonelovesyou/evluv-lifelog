import type {
  HistoryAggregation,
  RecordField,
  ValueType,
} from "../../types/app";
import { parseKey } from "./keyRules";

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

export const initialNewFieldForm: NewFieldForm = {
  label: "",
  fieldKey: "",
  valueType: "boolean",
  isRequired: false,
  minValue: "",
  maxValue: "",
  unit: "",
  historyAggregation: "none",
  maxLength: "",
};

const MAX_INTEGER = 2147483647;

function requireLabel(label: string): string {
  const trimmed = label.trim();
  if (trimmed === "") {
    throw new Error("表示名を入力してください");
  }
  return trimmed;
}

function parseBound(text: string, name: string): number | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const n = Number(trimmed);
  if (!Number.isFinite(n)) {
    throw new Error(`${name}は数値で入力してください`);
  }
  return n;
}

function parseMaxLength(text: string): number | null {
  const trimmed = text.trim();
  if (trimmed === "") return null;
  const n = Number(trimmed);
  if (!Number.isInteger(n) || n < 1 || n > MAX_INTEGER) {
    throw new Error(
      "文字数の上限は1以上2147483647以下の整数で入力してください",
    );
  }
  return n;
}

function blankToNull(text: string): string | null {
  const trimmed = text.trim();
  return trimmed === "" ? null : trimmed;
}

export function buildFieldInsert(form: NewFieldForm): NewFieldValues {
  const label = requireLabel(form.label);
  const fieldKey = parseKey(form.fieldKey);
  const isNumeric = form.valueType === "number" || form.valueType === "score";

  const minValue = isNumeric ? parseBound(form.minValue, "下限") : null;
  const maxValue = isNumeric ? parseBound(form.maxValue, "上限") : null;
  if (minValue !== null && maxValue !== null && minValue > maxValue) {
    throw new Error("下限は上限以下にしてください");
  }
  const maxLength =
    form.valueType === "text" ? parseMaxLength(form.maxLength) : null;

  return {
    label,
    field_key: fieldKey,
    value_type: form.valueType,
    is_required: form.isRequired,
    min_value: minValue,
    max_value: maxValue,
    unit: isNumeric ? blankToNull(form.unit) : null,
    history_aggregation: isNumeric ? form.historyAggregation : "none",
    max_length: maxLength,
  };
}

// 表示名・単位の変更用
export function normalizeFieldDisplay(
  label: string,
  unit: string,
): { label: string; unit: string | null } {
  return { label: requireLabel(label), unit: blankToNull(unit) };
}

export function nextFieldSortOrder(
  fields: Pick<RecordField, "sort_order">[],
): number {
  return fields.reduce((max, f) => Math.max(max, f.sort_order), 0) + 1;
}
