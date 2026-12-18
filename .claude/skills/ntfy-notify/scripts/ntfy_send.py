#!/usr/bin/env python3
"""ntfy.sh 로 폰에 푸시 알림 보내기 (JSON body 방식).

문서: https://docs.ntfy.sh/publish/#publish-as-json
JSON 방식은 토픽 URL이 아니라 서버 루트(https://ntfy.sh/)로 POST 하고,
토픽 이름은 JSON 안의 "topic" 필드에 넣는다.

토픽 이름은 비밀번호처럼 다뤄야 한다(아는 사람은 누구나 구독/발송 가능).
그래서 코드에 박지 않고 아래 순서로 찾는다:
  1) --topic 인자
  2) 환경변수 NTFY_TOPIC
  3) ~/.config/ntfy.sh/topic 파일

종료 코드: 0 성공, 2 토픽 없음, 1 전송 실패

사용 예:
  python3 ntfy_send.py "빌드 끝났어"
  python3 ntfy_send.py "서버 다운!" -t "경고" -p 5 --tags warning,skull
  python3 ntfy_send.py "결과 보기" --click https://example.com
  python3 ntfy_send.py "물 마실 시간" --delay 30m
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_SERVER = "https://ntfy.sh"
TOPIC_FILE = Path.home() / ".config" / "ntfy.sh" / "topic"
BULLETS = set("☐☑✓✔＋+•·-▸→✅❌⚠")


def find_topic(cli_topic):
    if cli_topic:
        return cli_topic
    if os.environ.get("NTFY_TOPIC"):
        return os.environ["NTFY_TOPIC"]
    if TOPIC_FILE.exists():
        topic = TOPIC_FILE.read_text().strip()
        if topic:
            return topic
    print(f"토픽이 없어요: --topic, NTFY_TOPIC, 또는 {TOPIC_FILE} 중 하나가 필요해요.",
          file=sys.stderr)
    sys.exit(2)


def send(topic, message, title=None, priority=None, tags=None, click=None,
         markdown=False, delay=None, attach=None, icon=None, actions=None,
         server=DEFAULT_SERVER, token=None):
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
    if delay:
        body["delay"] = delay                # 예약 발송: "30m", "2h", "tomorrow 9am"
    if attach:
        body["attach"] = attach              # 외부 파일/이미지 URL 첨부
    if icon:
        body["icon"] = icon                  # 알림 아이콘 (JPEG/PNG URL, 안드로이드만)
    if actions:
        body["actions"] = actions            # 버튼 최대 3개

    req = urllib.request.Request(
        server.rstrip("/") + "/",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    # ntfy.sh 무료 한도(하루 250건)는 IP 기준이라, 클라우드처럼 IP를 여럿이 함께 쓰면
    # 남이 다 써서 429가 날 수 있다. 다른 출구 IP로 나가길 기대하며 몇 번 다시 시도한다.
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            if e.code == 429 and attempt < 4:
                time.sleep(20)
                continue
            print(f"전송 실패: HTTP {e.code} {detail}", file=sys.stderr)
        except urllib.error.URLError as e:
            print(f"전송 실패: 서버에 연결할 수 없어요 ({e.reason})", file=sys.stderr)
        break
    sys.exit(1)


def main():
    p = argparse.ArgumentParser(description="ntfy.sh JSON 방식 알림 전송")
    p.add_argument("message", nargs="?", default="", help="본문 (생략하고 -i 항목만 써도 됨)")
    p.add_argument("-i", "--item", action="append", default=[],
                   help="말머리표(•) 항목 한 줄 (여러 번 반복 가능)")
    p.add_argument("-t", "--title")
    p.add_argument("-p", "--priority", type=int, choices=range(1, 6))
    p.add_argument("--tags", help="쉼표로 구분 (예: warning,tada)")
    p.add_argument("--click", help="알림 탭 시 열 URL")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--delay", help="예약 발송 (예: 30m, 2h, 'tomorrow 9am'; 최소 10초, 최대 3일)")
    p.add_argument("--attach", help="첨부할 외부 파일 URL")
    p.add_argument("--icon", help="알림 아이콘 JPEG/PNG URL (안드로이드만)")
    p.add_argument("--action", action="append", default=[], metavar="라벨=URL",
                   help="누르면 URL을 여는 버튼 (최대 3번 반복 가능)")
    p.add_argument("--topic")
    p.add_argument("--server", default=os.environ.get("NTFY_SERVER", DEFAULT_SERVER))
    a = p.parse_args()
    lines = [a.message] if a.message else []
    # 항목이 이미 말머리표(☐ ☑ ＋ 등)로 시작하면 그대로, 아니면 "• "를 붙인다
    lines += [it if it[:1] in BULLETS else f"• {it}" for it in a.item]
    message = "\n".join(lines)
    if not message:
        p.error("본문(message)이나 -i 항목 중 하나는 있어야 해요.")
    if len(a.action) > 3:
        p.error("버튼(--action)은 최대 3개까지예요.")
    actions = []
    for item in a.action:
        label, sep, url = item.partition("=")
        if not sep or not label.strip() or not url.strip():
            p.error(f"--action 형식은 '라벨=URL' 이에요: {item!r}")
        actions.append({"action": "view", "label": label.strip(), "url": url.strip()})

    result = send(
        topic=find_topic(a.topic),
        message=message,
        title=a.title,
        priority=a.priority,
        tags=[t.strip() for t in a.tags.split(",")] if a.tags else None,
        click=a.click,
        markdown=a.markdown,
        delay=a.delay,
        attach=a.attach,
        icon=a.icon,
        actions=actions or None,
        server=a.server,
        token=os.environ.get("NTFY_TOKEN"),
    )
    print(f"보냄 ✅ id={result.get('id')}")


if __name__ == "__main__":
    main()
