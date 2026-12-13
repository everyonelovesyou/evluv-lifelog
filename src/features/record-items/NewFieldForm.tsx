import { type FormEvent, useState } from "react";
import type { HistoryAggregation, ValueType } from "../../types/app";
import {
  buildFieldInsert,
  initialNewFieldForm,
  type NewFieldForm as NewFieldFormState,
  type NewFieldValues,
} from "./buildFieldInsert";

type Props = {
  onSubmit: (values: NewFieldValues) => Promise<void>;
};

export function NewFieldForm({ onSubmit }: Props) {
  const [form, setForm] = useState<NewFieldFormState>(initialNewFieldForm);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const isNumeric = form.valueType === "number" || form.valueType === "score";

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onSubmit(buildFieldInsert(form));
      setForm(initialNewFieldForm);
    } catch (err) {
      setError(err instanceof Error ? err.message : "追加に失敗しました");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form className="new-item-form" onSubmit={handleSubmit}>
      <h2>フィールドを追加</h2>
      <label>
        表示名
        <input
          type="text"
          value={form.label}
          onChange={(e) => setForm({ ...form, label: e.target.value })}
          required
        />
      </label>
      <label>
        キー (半角英数)
        <input
          type="text"
          value={form.fieldKey}
          onChange={(e) => setForm({ ...form, fieldKey: e.target.value })}
          pattern="[a-z0-9_-]+"
          title="半角小文字英数とハイフン・アンダースコアのみ"
          required
        />
      </label>
      <label>
        値の種類
        <select
          value={form.valueType}
          onChange={(e) =>
            setForm({ ...form, valueType: e.target.value as ValueType })
          }
        >
          <option value="boolean">はい / いいえ</option>
          <option value="number">数値</option>
          <option value="text">テキスト</option>
          <option value="score">点数</option>
        </select>
      </label>
      <label className="checkbox-label">
        <input
          type="checkbox"
          checked={form.isRequired}
          onChange={(e) => setForm({ ...form, isRequired: e.target.checked })}
        />
        必須
      </label>
      {isNumeric && (
        <>
          <label>
            下限
            <input
              type="text"
              inputMode="decimal"
              value={form.minValue}
              onChange={(e) => setForm({ ...form, minValue: e.target.value })}
            />
          </label>
          <label>
            上限
            <input
              type="text"
              inputMode="decimal"
              value={form.maxValue}
              onChange={(e) => setForm({ ...form, maxValue: e.target.value })}
            />
          </label>
          <label>
            単位
            <input
              type="text"
              value={form.unit}
              onChange={(e) => setForm({ ...form, unit: e.target.value })}
            />
          </label>
          <label>
            集約
            <select
              value={form.historyAggregation}
              onChange={(e) =>
                setForm({
                  ...form,
                  historyAggregation: e.target.value as HistoryAggregation,
                })
              }
            >
              <option value="none">なし</option>
              <option value="sum">合計</option>
            </select>
          </label>
        </>
      )}
      {form.valueType === "text" && (
        <label>
          文字数の上限
          <input
            type="text"
            inputMode="numeric"
            value={form.maxLength}
            onChange={(e) => setForm({ ...form, maxLength: e.target.value })}
          />
        </label>
      )}
      {error && <p className="error">{error}</p>}
      <button type="submit" disabled={submitting}>
        追加する
      </button>
    </form>
  );
}
