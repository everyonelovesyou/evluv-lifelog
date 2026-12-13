// supabase-js は throwOnError を使わない限り、失敗を Error ではないただのオブジェクトで返す。
// 画面の `err instanceof Error` で DB の例外の文言を出せるよう、Error に包み直す。
// code などの元の情報は cause に残る。
export function toError(error: { message: string }): Error {
  return new Error(error.message, { cause: error });
}
