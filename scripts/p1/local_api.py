"""P1 検証スクリプト共通: ローカル Supabase の Auth / REST API を標準ライブラリで呼ぶ。

ローカル専用。接続先は既定で http://127.0.0.1:54321 (supabase start の既定値)。
ローカル以外の URL が渡された場合は、何もせずに終了する。

環境変数で上書きできるもの:
    LOCAL_SUPABASE_URL      既定: http://127.0.0.1:54321
    LOCAL_ANON_KEY          既定: supabase start が表示するローカル共通の ANON_KEY
    P1_EMAIL / P1_PASSWORD  テストユーザー (いなければ作る)
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

URL = os.environ.get("LOCAL_SUPABASE_URL", "http://127.0.0.1:54321")
ANON_KEY = os.environ.get(
    "LOCAL_ANON_KEY",
    # ローカルの supabase start が全員に同じ値を配る既定キー (秘密ではない)
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6ImFub24iLCJleHAiOjE5ODM4MTI5OTZ9.CRXP1A7WOeoJeXxjNni43kdQwgnWNReilDMblYTn_I0",
)
SERVICE_ROLE_KEY = os.environ.get(
    "LOCAL_SERVICE_ROLE_KEY",
    # ローカルの supabase start が全員に同じ値を配る既定キー (秘密ではない)。
    # ユーザー削除 (管理者 API) にだけ使う
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1kZW1vIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImV4cCI6MTk4MzgxMjk5Nn0.EGIM96RAZx35lJzdJsyH-qQwv8Hdp7fsn3W0YpN81IU",
)
EMAIL = os.environ.get("P1_EMAIL", "p1-user-a@example.com")
PASSWORD = os.environ.get("P1_PASSWORD", "p1-local-password-a")

if not URL.startswith(("http://127.0.0.1", "http://localhost")):
    sys.exit(f"ローカル以外の接続先は拒否します: {URL}")


def request(method, path, body=None, token=None, extra_headers=None, apikey=None):
    """(status, parsed_json) を返す。HTTP エラーも例外にせず返す。"""
    headers = {"apikey": apikey or ANON_KEY, "Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(URL + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as res:
            raw = res.read()
            return res.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, raw.decode(errors="replace")


def login(email=EMAIL, password=PASSWORD):
    """テストユーザーでログインし、access_token を返す。いなければサインアップする。"""
    status, body = request(
        "POST", "/auth/v1/token?grant_type=password", {"email": email, "password": password}
    )
    if status == 200:
        return body["access_token"]
    status, body = request("POST", "/auth/v1/signup", {"email": email, "password": password})
    if status == 200 and body.get("access_token"):
        return body["access_token"]
    sys.exit(f"ログインもサインアップもできませんでした: {status} {body}")


def new_user(label):
    """実行のたびに新しいテストユーザーを作り、(access_token, user_id, email) を返す。

    メールアドレスに時刻を含めるため、ほかの実行や手作業のデータと混ざらない。
    サインアップ時に DB トリガーが初期3項目 (外出 / 純アルコール量 / 歯磨き) を作る。
    """
    email = f"p1-{label}-{time.time_ns()}@example.com"
    password = f"p1-local-{label}"
    status, body = request("POST", "/auth/v1/signup", {"email": email, "password": password})
    if status != 200 or not body.get("access_token"):
        sys.exit(f"テストユーザーを作れませんでした: {status} {body}")
    return body["access_token"], body["user"]["id"], email


def delete_user(user_id):
    """管理者 API でユーザーを削除し、(status, body) を返す。"""
    return request(
        "DELETE",
        f"/auth/v1/admin/users/{user_id}",
        token=SERVICE_ROLE_KEY,
        apikey=SERVICE_ROLE_KEY,
    )


def patch(token, table, row_id, values):
    """本人として1行を更新し、(status, body) を返す。"""
    return request(
        "PATCH",
        f"/rest/v1/{table}?id=eq.{row_id}",
        values,
        token=token,
        extra_headers={"Prefer": "return=representation"},
    )


def delete(token, table, row_id):
    """本人として1行を削除し、(status, body) を返す。消えた行は body に入る。"""
    return request(
        "DELETE",
        f"/rest/v1/{table}?id=eq.{row_id}",
        token=token,
        extra_headers={"Prefer": "return=representation"},
    )


def insert(token, table, values):
    """本人として1行を追加し、(status, 追加した行) を返す。"""
    status, body = request(
        "POST",
        f"/rest/v1/{table}",
        values,
        token=token,
        extra_headers={"Prefer": "return=representation"},
    )
    if status == 201 and isinstance(body, list):
        return status, body[0]
    return status, body


def history(token, before=None, limit=30):
    """get_record_history RPC を呼び、(status, rows) を返す。"""
    return request(
        "POST",
        "/rest/v1/rpc/get_record_history",
        {"p_before": before, "p_limit": limit},
        token=token,
    )


def message_of(body):
    """PostgREST のエラー本文から message を取り出す。"""
    if isinstance(body, dict):
        return body.get("message")
    return str(body)


class Checker:
    """確認結果を OK/NG で表示し、集計する。"""

    def __init__(self, title):
        self.title = title
        self.results = []
        print(f"\n=== {title} ===")

    def check(self, name, ok, detail=""):
        self.results.append(ok)
        print(f"[{'OK' if ok else 'NG'}] {name}")
        if detail:
            print(f"      {detail}")
        return ok

    def expect_error(self, name, status, body, expected_message):
        message = message_of(body)
        return self.check(
            name,
            status >= 400 and expected_message in (message or ""),
            f"status={status} message={message!r} (期待: {expected_message!r} を含む)",
        )

    @property
    def ok(self):
        return all(self.results)

    def summary(self):
        return f"{self.title}: {sum(self.results)}/{len(self.results)} OK"


def load_ids(token):
    """ログイン中のユーザーの (item_key -> item id, field_key -> field id) を返す。"""
    status, body = request(
        "GET", "/rest/v1/record_items?select=id,item_key,record_fields(id,field_key)", token=token
    )
    if status != 200:
        sys.exit(f"項目を取得できませんでした: {status} {body}")
    items, fields = {}, {}
    for item in body:
        items[item["item_key"]] = item["id"]
        for f in item["record_fields"]:
            fields[f["field_key"]] = f["id"]
    return items, fields


def save(token, item_id, values, recorded_on, field_ids=None):
    """save_record RPC を呼び、(status, body) を返す。成功時の body は record id。

    field_ids は画面が読み込んだ有効フィールドの ID の一覧 (p_field_ids)。
    省くと、その時点の項目の有効フィールドを取り直して渡す。
    他人の項目や存在しない項目では空の一覧になるが、save_record は照合の前に
    項目の存在を確かめるので、従来どおり not found で断られる。
    """
    if field_ids is None:
        status, body = request(
            "GET",
            f"/rest/v1/record_fields?select=id&item_id=eq.{item_id}&is_active=eq.true",
            token=token,
        )
        if status != 200:
            sys.exit(f"有効フィールドを取得できませんでした: {status} {body}")
        field_ids = [f["id"] for f in body]
    return request(
        "POST",
        "/rest/v1/rpc/save_record",
        {
            "p_item_id": item_id,
            "p_recorded_on": recorded_on,
            "p_field_ids": field_ids,
            "p_values": values,
        },
        token=token,
    )
