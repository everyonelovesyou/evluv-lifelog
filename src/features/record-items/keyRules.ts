// 入力欄の pattern 属性に渡す値。ブラウザは v フラグで解釈するため、ハイフンをエスケープする
export const KEY_INPUT_PATTERN = "[a-z0-9_\\-]+";

const KEY_REGEX = /^[a-z0-9_-]+$/;

// 入力のまま ^[a-z0-9_-]+$ に合えばその値を返す (前後の空白も除かない)
export function parseKey(raw: string): string {
  if (!KEY_REGEX.test(raw)) {
    throw new Error("キーは半角英小文字・数字・_・- で入力してください");
  }
  return raw;
}
