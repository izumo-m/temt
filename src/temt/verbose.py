"""冗長モード。temt が呼ぶ AWS の API と、実行する外部コマンドを、1 行ずつ知らせる。

--verbose か環境変数 TEMT_VERBOSE で有効にする。有効かどうかは環境変数で持つ。--verbose は
環境変数を立てるだけなので、deploy と app remove が実行する ssh と、その ProxyCommand の
proxy にも引き継がれる。ssh は自分の環境変数を ProxyCommand に渡すので、TEMT_VERBOSE=1
ssh <名前> で proxy のしていることも見える。

行は標準エラー出力に書く。表や diff の変更のように、ほかのプログラムが読む標準出力を
変えないためである。AWS の応答は出さない。

知らせる API は、temt が作ったクライアントが呼ぶものだけである。AWS のプロファイルが
ロールや SSO を使うとき、SDK は資格情報を得るために自分でも API を呼び、その
パラメータにはトークンが入る。これは知らせない。

boto3 が無くても AWS を呼ばないコマンドは動くので、botocore はここでは読み込まず、
API を知らせるときに読み込む。
"""

from __future__ import annotations

import json
import os
import shlex
from typing import TYPE_CHECKING, Any

from temt import msg
from temt.table import printable

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from botocore.client import BaseClient
    from botocore.model import OperationModel

# 冗長モードを有効にする環境変数。無いか空なら無効で、空でなければ有効
ENV = "TEMT_VERBOSE"
# --verbose が環境変数に入れる値
ON = "1"
# botocore が、API に渡すパラメータを確かめる前に出すイベント。後ろに API の名前が続き、
# 頭だけを登録すれば、すべての API のものを受け取る。ページ送りと waiter の呼び出しでも出る
EVENT = "before-parameter-build"


def enable() -> None:
    """冗長モードを有効にする。--verbose が呼ぶ。これから実行する外部コマンドにも引き継ぐ。"""
    os.environ[ENV] = ON


def enabled() -> bool:
    """冗長モードが有効か。"""
    return bool(os.environ.get(ENV))


def command(argv: Sequence[str]) -> None:
    """実行する外部コマンドを、引数をシェルの形で囲んで知らせる。

    1 行で知らせるので、引数の中の改行は、ほかの表示できない文字と同じく置き換わる。
    """
    if enabled():
        msg.trace(f"run: {printable(shlex.join(argv))}")


def _call(params: Mapping[str, Any], model: OperationModel, **_: Any) -> None:
    """呼ぶ API を、aws-cli のサブコマンドの名前で知らせる。パラメータは 1 行の JSON で添える。

    JSON は改行などの制御文字を \\n の形にするので、ユーザーデータやポリシーも 1 行に
    収まる。日本語はそのまま出し、残る表示できない文字は置き換える。JSON にできない値
    （バイト列、時刻）は文字列にする。
    """
    from botocore import xform_name

    text = f"aws: {model.service_model.service_name} {xform_name(model.name, '-')}"
    if params:
        text += f" {printable(json.dumps(params, ensure_ascii=False, default=str))}"
    msg.trace(text)


def watch[T: BaseClient](client: T) -> T:
    """冗長モードなら、client が呼ぶ API を知らせるようにする。

    Session ではなくクライアントに登録する。Session に登録すると、SDK が資格情報を得る
    ために自分で作るクライアントにも写り、トークンを渡す呼び出しまで知らせてしまう。
    """
    if enabled():
        client.meta.events.register(EVENT, _call)
    return client
