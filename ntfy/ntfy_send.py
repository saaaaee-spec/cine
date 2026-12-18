#!/usr/bin/env python3
"""ntfy.sh 로 폰에 푸시 알림 보내기 (JSON body 방식).

문서: https://docs.ntfy.sh/publish/#publish-as-json
JSON 방식은 토픽 URL이 아니라 서버 루트(https://ntfy.sh/)로 POST 하고,
토픽 이름은 JSON 안의 "topic" 필드에 넣는다.

토픽 이름은 비밀번호처럼 다뤄야 한다(아는 사람은 누구나 구독/발송 가능).
그래서 코드에 박지 않고 아래 순서로 찾는다:
  1) --topic 인자
  2) 환경변수 NTFY_TOPIC
  3) 이 스크립트 옆의 .ntfy_topic 파일 (git에 올리지 않음)

사용 예:
  python3 ntfy_send.py "빌드 끝났어"
  python3 ntfy_send.py "서버 다운!" -t "경고" -p 5 --tags warning,skull
  python3 ntfy_send.py "결과 보기" --click https://example.com
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_SERVER = "https://ntfy.sh"
TOPIC_FILE = Path(__file__).with_name(".ntfy_topic")


def find_topic(cli_topic):
    if cli_topic:
        return cli_topic
    if os.environ.get("NTFY_TOPIC"):
        return os.environ["NTFY_TOPIC"]
    if TOPIC_FILE.exists():
        return TOPIC_FILE.read_text().strip()
    sys.exit("토픽이 없어요: --topic, NTFY_TOPIC, 또는 .ntfy_topic 파일 중 하나를 지정하세요.")


def send(topic, message, title=None, priority=None, tags=None, click=None,
         markdown=False, server=DEFAULT_SERVER, token=None):
    body = {"topic": topic, "message": message}
    if title:
        body["title"] = title
    if priority:
        body["priority"] = priority          # 1(min) ~ 5(max), 기본 3
    if tags:
        body["tags"] = tags                  # 이모지 단축코드도 됨: warning, tada ...
    if click:
        body["click"] = click                # 알림 탭하면 열 URL
    if markdown:
        body["markdown"] = True

    req = urllib.request.Request(
        server.rstrip("/") + "/",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        sys.exit(f"전송 실패: HTTP {e.code} {e.read().decode('utf-8', 'replace')}")


def main():
    p = argparse.ArgumentParser(description="ntfy.sh JSON 방식 알림 전송")
    p.add_argument("message", help="본문")
    p.add_argument("-t", "--title")
    p.add_argument("-p", "--priority", type=int, choices=range(1, 6))
    p.add_argument("--tags", help="쉼표로 구분 (예: warning,tada)")
    p.add_argument("--click", help="알림 탭 시 열 URL")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--topic")
    p.add_argument("--server", default=os.environ.get("NTFY_SERVER", DEFAULT_SERVER))
    a = p.parse_args()

    result = send(
        topic=find_topic(a.topic),
        message=a.message,
        title=a.title,
        priority=a.priority,
        tags=[t.strip() for t in a.tags.split(",")] if a.tags else None,
        click=a.click,
        markdown=a.markdown,
        server=a.server,
        token=os.environ.get("NTFY_TOKEN"),
    )
    print(f"보냄 ✅ id={result.get('id')} topic={result.get('topic')}")


if __name__ == "__main__":
    main()
