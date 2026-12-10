import { type FormEvent, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { FieldTable } from "../features/record-items/FieldTable";
import { NewFieldForm } from "../features/record-items/NewFieldForm";
import { useRecordItems } from "../features/record-items/useRecordItems";
import type { RecordItemWithFields } from "../types/app";

function RenameForm({
  item,
  onRename,
}: {
  item: RecordItemWithFields;
  onRename: (name: string) => Promise<void>;
}) {
  const [name, setName] = useState(item.name);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setName(item.name);
  }, [item.name]);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSaving(true);
    try {
      await onRename(name);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存に失敗しました");
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSubmit}>
      <label>
        項目名
        <input
          type="text"
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </label>
      <button type="submit" disabled={saving}>
        名前を保存
      </button>
      {error && <p className="error">{error}</p>}
    </form>
  );
}

export function RecordItemDetailPage() {
  const { id } = useParams();
  const {
    items,
    loading,
    loaded,
    error,
    renameItem,
    addField,
    updateFieldDisplay,
    toggleFieldActive,
  } = useRecordItems();
  const item = items.find((i) => i.id === id);
  const backLink = <Link to="/items">項目の一覧へ戻る</Link>;

  if (loading) {
    return (
      <div className="items-page">
        {backLink}
        <p>読み込み中…</p>
      </div>
    );
  }

  if (!loaded && error) {
    return (
      <div className="items-page">
        {backLink}
        <p className="error">
          項目を読み込めませんでした。画面を読み込み直してください。
        </p>
        <p className="error">{error}</p>
      </div>
    );
  }

  if (!item) {
    return (
      <div className="items-page">
        {backLink}
        <p>項目が見つかりません。</p>
      </div>
    );
  }

  return (
    <div className="items-page">
      {backLink}
      {error && (
        <>
          <p className="error">
            保存しましたが、最新の状態を読み込めませんでした。画面を読み込み直してください。
          </p>
          <p className="error">{error}</p>
        </>
      )}
      <h1>{item.name}</h1>
      <RenameForm item={item} onRename={(name) => renameItem(item.id, name)} />
      <p>
        キー: {item.item_key} / 頻度:{" "}
        {item.frequency === "daily" ? "1日1回" : "1日に複数回"}{" "}
        (作成後は変更できません)
      </p>
      <FieldTable
        fields={item.record_fields}
        onSaveDisplay={updateFieldDisplay}
        onToggleActive={toggleFieldActive}
      />
      <p>
        作成後に変えられるのは、フィールドの表示名と単位だけです。単位を変えると、過去の記録の履歴にも新しい単位が付きます。表記の言い換え
        (例: グラム → g)
        にだけ使ってください。意味を変えたいときは、新しいフィールドを追加して、古いフィールドを無効にしてください。古いフィールドの値を引き継ぎたいときは、SQL
        で行ってください。
      </p>
      <NewFieldForm onSubmit={(values) => addField(item.id, values)} />
    </div>
  );
}
