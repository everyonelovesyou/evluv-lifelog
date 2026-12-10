import { useState } from "react";
import type { RecordField } from "../../types/app";
import { normalizeFieldDisplay } from "./buildFieldInsert";

type Props = {
  fields: RecordField[];
  onSaveDisplay: (
    fieldId: string,
    label: string,
    unit: string | null,
  ) => Promise<void>;
  onToggleActive: (fieldId: string) => Promise<void>;
};

const VALUE_TYPE_LABELS: Record<string, string> = {
  boolean: "はい / いいえ",
  number: "数値",
  text: "テキスト",
  score: "点数",
};

function rangeText(field: RecordField): string {
  if (field.min_value === null && field.max_value === null) return "";
  return `${field.min_value ?? ""} 〜 ${field.max_value ?? ""}`;
}

export function FieldTable({ fields, onSaveDisplay, onToggleActive }: Props) {
  // 編集中の表示名・単位 (未編集の行は fields の値を使う)
  const [drafts, setDrafts] = useState<
    Record<string, { label: string; unit: string }>
  >({});
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busyIds, setBusyIds] = useState<ReadonlySet<string>>(new Set());

  if (fields.length === 0) {
    return <p>フィールドはありません。</p>;
  }

  const setError = (fieldId: string, message: string | null) =>
    setErrors((prev) => {
      const next = { ...prev };
      if (message === null) delete next[fieldId];
      else next[fieldId] = message;
      return next;
    });

  const run = async (
    fieldId: string,
    failureMessage: string,
    action: () => Promise<void>,
  ) => {
    setError(fieldId, null);
    setBusyIds((prev) => new Set(prev).add(fieldId));
    try {
      await action();
    } catch (err) {
      setError(fieldId, err instanceof Error ? err.message : failureMessage);
    } finally {
      setBusyIds((prev) => {
        const next = new Set(prev);
        next.delete(fieldId);
        return next;
      });
    }
  };

  const handleSave = (field: RecordField) =>
    run(field.id, "保存に失敗しました", async () => {
      const draft = drafts[field.id] ?? {
        label: field.label,
        unit: field.unit ?? "",
      };
      const { label, unit } = normalizeFieldDisplay(draft.label, draft.unit);
      await onSaveDisplay(field.id, label, unit);
      setDrafts((prev) => {
        const next = { ...prev };
        delete next[field.id];
        return next;
      });
    });

  const handleToggle = (field: RecordField) =>
    run(field.id, "切り替えに失敗しました", () => onToggleActive(field.id));

  return (
    <div className="table-wrapper">
      <table className="item-table">
        <thead>
          <tr>
            <th>表示名</th>
            <th>キー</th>
            <th>種類</th>
            <th>必須</th>
            <th>範囲</th>
            <th>文字数</th>
            <th>単位</th>
            <th>集約</th>
            <th>状態</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          {fields.flatMap((field) => {
            const draft = drafts[field.id] ?? {
              label: field.label,
              unit: field.unit ?? "",
            };
            const isNumeric =
              field.value_type === "number" || field.value_type === "score";
            const busy = busyIds.has(field.id);
            const rows = [
              <tr key={field.id} className={field.is_active ? "" : "inactive"}>
                <td>
                  <input
                    type="text"
                    aria-label="表示名"
                    value={draft.label}
                    onChange={(e) => {
                      const value = e.target.value;
                      setDrafts((prev) => ({
                        ...prev,
                        [field.id]: { ...draft, label: value },
                      }));
                    }}
                  />
                </td>
                <td>{field.field_key}</td>
                <td>
                  {VALUE_TYPE_LABELS[field.value_type] ?? field.value_type}
                </td>
                <td>{field.is_required ? "必須" : ""}</td>
                <td>{rangeText(field)}</td>
                <td>{field.max_length ?? ""}</td>
                <td>
                  {isNumeric ? (
                    <input
                      type="text"
                      aria-label="単位"
                      value={draft.unit}
                      onChange={(e) => {
                        const value = e.target.value;
                        setDrafts((prev) => ({
                          ...prev,
                          [field.id]: { ...draft, unit: value },
                        }));
                      }}
                    />
                  ) : null}
                </td>
                <td>{field.history_aggregation === "sum" ? "合計" : "なし"}</td>
                <td>{field.is_active ? "有効" : "無効"}</td>
                <td>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleSave(field)}
                  >
                    保存
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleToggle(field)}
                  >
                    {field.is_active ? "無効にする" : "有効にする"}
                  </button>
                </td>
              </tr>,
            ];
            if (errors[field.id]) {
              rows.push(
                <tr key={`${field.id}-error`}>
                  <td colSpan={10}>
                    <p className="error">{errors[field.id]}</p>
                  </td>
                </tr>,
              );
            }
            return rows;
          })}
        </tbody>
      </table>
    </div>
  );
}
