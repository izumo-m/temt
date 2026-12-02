"""冗長モードのテスト。知らせる行の形と、有効にする方法を確かめる。"""

import sys
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.awsrequest import AWSResponse
from botocore.compat import HTTPHeaders
from botocore.stub import Stubber
from conftest import REGION

from temt import aws, conf, proc, verbose
from temt.names import Service

INSTANCE = "i-0123456789abcdef0"


@pytest.fixture
def credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    """本物の Session が資格情報を探しに行かないよう、環境変数で与える。"""
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "x")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "y")


def describe(session: boto3.Session) -> None:
    """session から作ったクライアントで、AWS につながずに describe-instances を呼ぶ。"""
    ec2 = session.client("ec2")
    with Stubber(ec2) as stub:
        stub.add_response("describe_instances", {"Reservations": []})
        _ = ec2.describe_instances(InstanceIds=[INSTANCE])


def test_it_is_off_by_default(credentials: None, capsys: pytest.CaptureFixture[str]) -> None:
    _ = credentials
    assert not verbose.enabled()
    describe(aws.env_session(REGION))
    verbose.command(["ssh", "-G", "temt-web"])
    assert capsys.readouterr() == ("", "")


def test_an_empty_variable_is_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(verbose.ENV, "")
    assert not verbose.enabled()


@pytest.mark.parametrize("value", ["1", "0", "yes"])
def test_a_variable_that_is_not_empty_turns_it_on(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv(verbose.ENV, value)
    assert verbose.enabled()


def test_an_api_call_is_told_with_its_parameters(
    credentials: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """--svc の無いコマンドの Session。標準出力には書かない。"""
    _ = credentials
    verbose.enable()
    describe(aws.env_session(REGION))
    assert capsys.readouterr() == (
        "",
        f'temt: aws: ec2 describe-instances {{"InstanceIds": ["{INSTANCE}"]}}\n',
    )


def test_the_session_of_a_service_tells_too(
    credentials: None, configured: Service, capsys: pytest.CaptureFixture[str]
) -> None:
    _ = credentials
    verbose.enable()
    describe(aws.session(conf.load(configured)))
    assert capsys.readouterr().err == (
        f'temt: aws: ec2 describe-instances {{"InstanceIds": ["{INSTANCE}"]}}\n'
    )


def test_a_call_without_parameters_has_only_its_name(
    credentials: None, capsys: pytest.CaptureFixture[str]
) -> None:
    _ = credentials
    verbose.enable()
    sts = aws.env_session(REGION).client("sts")
    with Stubber(sts) as stub:
        stub.add_response("get_caller_identity", {"Account": "123456789012"})
        _ = sts.get_caller_identity()
    assert capsys.readouterr().err == "temt: aws: sts get-caller-identity\n"


def test_the_parameters_stay_on_one_line(
    credentials: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """改行は JSON の形で、日本語はそのまま、ほかの表示できない文字は ? で出す。"""
    _ = credentials
    verbose.enable()
    ssm = aws.env_session(REGION).client("ssm")
    with Stubber(ssm) as stub:
        stub.add_response("put_parameter", {"Version": 1})
        _ = ssm.put_parameter(Name="/temt/web/a", Value="日本語\n‮", Type="String")
    assert capsys.readouterr().err == (
        'temt: aws: ssm put-parameter {"Name": "/temt/web/a", "Value": "日本語\\n?", '
        '"Type": "String"}\n'
    )


def test_a_value_json_cannot_hold_is_told_as_text(
    credentials: None, capsys: pytest.CaptureFixture[str]
) -> None:
    _ = credentials
    verbose.enable()
    ec2 = aws.env_session(REGION).client("ec2")
    with Stubber(ec2) as stub:
        stub.add_response("import_key_pair", {})
        _ = ec2.import_key_pair(KeyName="k", PublicKeyMaterial=b"ssh-ed25519 AAAA")
    assert capsys.readouterr().err == (
        'temt: aws: ec2 import-key-pair {"KeyName": "k", '
        '"PublicKeyMaterial": "b\'ssh-ed25519 AAAA\'"}\n'
    )


# ロールを引き受ける AWS のプロファイル。SDK は、最初の API を呼ぶ前に、資格情報を得るために
# 自分で sts assume-role を呼ぶ
ROLE_PROFILES = """\
[profile base]
aws_access_key_id = x
aws_secret_access_key = y

[profile work]
role_arn = arn:aws:iam::123456789012:role/work
source_profile = base
"""
ASSUMED = b"""\
<AssumeRoleResponse xmlns="https://sts.amazonaws.com/doc/2011-06-15/"><AssumeRoleResult>
<Credentials><AccessKeyId>a</AccessKeyId><SecretAccessKey>s</SecretAccessKey>
<SessionToken>t</SessionToken><Expiration>2099-01-01T00:00:00Z</Expiration></Credentials>
</AssumeRoleResult></AssumeRoleResponse>"""
DESCRIBED = b"""\
<DescribeInstancesResponse xmlns="http://ec2.amazonaws.com/doc/2016-11-15/">
<reservationSet/></DescribeInstancesResponse>"""


class Body:
    """AWS の応答の本文の代わり。"""

    def __init__(self, data: bytes) -> None:
        self.data = data

    def stream(self, **_: Any) -> Any:
        yield self.data


def test_the_calls_the_sdk_makes_for_credentials_are_not_told(
    temporary_home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """SDK が資格情報を得るために自分で呼ぶ API は、トークンを渡すものがあるので知らせない。"""
    (temporary_home / ".aws").mkdir()
    (temporary_home / ".aws" / "config").write_text(ROLE_PROFILES, encoding="utf-8")
    monkeypatch.setattr(conf, "OPTION_PROFILE", "work")
    verbose.enable()
    session = aws.env_session(REGION)
    sent: list[str] = []

    def send(request: Any, **_: Any) -> Any:
        """AWS につながずに応答を返す。SDK が自分で作るクライアントの要求も、ここを通る。"""
        assumes = "AssumeRole" in str(request.body)
        sent.append("assume-role" if assumes else "describe-instances")
        body = Body(ASSUMED if assumes else DESCRIBED)
        return AWSResponse(request.url, 200, HTTPHeaders(), body)

    session.events.register("before-send", send)
    _ = session.client("ec2").describe_instances(InstanceIds=[INSTANCE])
    assert sent == ["assume-role", "describe-instances"]
    assert capsys.readouterr().err == (
        f'temt: aws: ec2 describe-instances {{"InstanceIds": ["{INSTANCE}"]}}\n'
    )


def test_a_command_is_told_as_typed_in_a_shell(capsys: pytest.CaptureFixture[str]) -> None:
    verbose.enable()
    verbose.command(["ssh", "-T", "temt-web", "sudo -n cat /var/lib/x"])
    assert capsys.readouterr() == ("", "temt: run: ssh -T temt-web 'sudo -n cat /var/lib/x'\n")


def test_a_command_is_told_without_unprintable_characters(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """読めないバイトを含むパスや、改行を含む引数でも、1 行で知らせる。"""
    verbose.enable()
    verbose.command(["ssh-keygen", "-f", "/k/a\udcffb", "-C", "a\nb"])
    assert capsys.readouterr().err == "temt: run: ssh-keygen -f '/k/a?b' -C 'a?b'\n"


def test_enabling_reaches_the_commands_it_runs(capsys: pytest.CaptureFixture[str]) -> None:
    """--verbose は環境変数を立てるので、temt が実行する ssh と、その先の proxy にも届く。"""
    verbose.enable()
    show = f"import os; print(os.environ.get('{verbose.ENV}'))"
    assert proc.run([sys.executable, "-c", show]) == "1\n"
    assert capsys.readouterr().err.startswith(f"temt: run: {sys.executable} -c ")
