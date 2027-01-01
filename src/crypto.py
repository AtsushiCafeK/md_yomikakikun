"""パスワードベースのファイル暗号化（Fernet + PBKDF2-HMAC-SHA256）。

暗号化ファイルのバイナリ形式:

    MAGIC(8) + SALT(16) + FERNET_TOKEN(...)

Fernet トークンには IV・暗号文・HMAC が含まれるため、復号時に必要な追加情報は
鍵導出用のソルトのみ。ソルトは平文で保存してよい（秘密ではない）。
"""
from __future__ import annotations

import base64
import os

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

# ファイル先頭に付与する識別子（バージョン1）。拡張子に依存せず暗号化ファイルを判定する。
MAGIC = b"MDYKENC1"
_SALT_LEN = 16
_ITERATIONS = 200_000


class DecryptError(Exception):
    """復号に失敗した（パスワード不一致・破損・非暗号化ファイル等）。"""


def _derive_key(password: str, salt: bytes) -> bytes:
    """パスワードとソルトから Fernet 用の 32 バイト鍵（base64）を導出する。"""
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=_ITERATIONS,
    )
    return base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8")))


def is_encrypted(data: bytes) -> bool:
    """バイト列が本アプリの暗号化ファイル形式かどうかをマジックヘッダで判定する。"""
    return data[: len(MAGIC)] == MAGIC


def encrypt(plaintext: str, password: str) -> bytes:
    """平文文字列をパスワードで暗号化し、保存可能なバイト列を返す。"""
    if not password:
        raise ValueError("パスワードが空です。")
    salt = os.urandom(_SALT_LEN)
    key = _derive_key(password, salt)
    token = Fernet(key).encrypt(plaintext.encode("utf-8"))
    return MAGIC + salt + token


def decrypt(data: bytes, password: str) -> str:
    """暗号化バイト列をパスワードで復号し、平文文字列を返す。

    パスワード不一致やデータ破損、非暗号化ファイルの場合は DecryptError を送出する。
    """
    if not is_encrypted(data):
        raise DecryptError("暗号化されたファイルではありません。")
    header = len(MAGIC)
    salt = data[header : header + _SALT_LEN]
    token = data[header + _SALT_LEN :]
    if len(salt) != _SALT_LEN or not token:
        raise DecryptError("暗号化ファイルが破損しています。")
    key = _derive_key(password, salt)
    try:
        plain = Fernet(key).decrypt(token)
    except InvalidToken as exc:
        raise DecryptError("パスワードが正しくないか、ファイルが破損しています。") from exc
    return plain.decode("utf-8")
