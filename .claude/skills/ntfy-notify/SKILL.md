---
name: ntfy-notify
description: Send a push notification to the user's phone through ntfy.sh (JSON body publishing). Use this whenever the user asks to be notified, pinged or alerted on their phone — "폰으로 알림 보내줘", "끝나면 알려줘", "알림 쏴줘", "30분 뒤에 알려줘", "notify me when the build finishes", "ping my phone" — and also when they ask you to run something long and tell them when it's done. Also use it to set up or change their ntfy topic.
---

# ntfy-notify: 폰으로 푸시 알림 보내기

The user subscribes to a private ntfy.sh topic in the ntfy phone app. Anything published to that
topic shows up on their phone right away. Send it with the bundled script, which uses ntfy's
JSON publishing (POST to `https://ntfy.sh/` with `{"topic": ..., "message": ..., ...}`), so Korean text
and emoji survive without header-encoding problems.

## Sending

```bash
python3 <this-skill-dir>/scripts/ntfy_send.py "본문" [-t 제목] [-p 1-5] [--tags a,b] \
    [--click URL] [--markdown] [--delay 30m] [--attach URL]
```

Exit code 0 means ntfy.sh accepted it (`보냄 ✅ id=...`). That is not proof the phone showed it, so
when it matters (first use, a new device) ask the user whether it arrived.

Pick options from what the user wants, not by default:

| Want | Option |
|---|---|
| Title line | `-t "빌드 완료"` |
| Urgency: 1 min, 2 low, 3 default, 4 high, 5 max (long vibration, pops up) | `-p 5` only for things that really are urgent, so 5 keeps meaning something |
| Emoji before the title | `--tags tada` / `warning` / `white_check_mark` / `rotating_light` / `x` (emoji shortcodes) |
| Open a link when tapped | `--click https://...` |
| Schedule ("10분 뒤에 알려줘") | `--delay 10m` (also `2h`, `"tomorrow 9am"`; 10s to 3 days, held on the server) |
| Show an image or file | `--attach https://.../image.png` |
| Buttons that open a link (up to 3) | `--action "📄 전체 보기=https://..."` (repeat the flag) |
| Icon next to the notification (Android only, JPEG/PNG) | `--icon https://.../icon.png` |
| Rich formatting | `--markdown`: headings, bold/italic, lists, quotes, code, links. Rendered only in the Android app and the web app; iPhone shows the raw symbols, so skip it there |

A message holds at most 4,096 bytes (about 1,300 Korean characters); anything longer arrives as
a text-file attachment. For long content, put it on a web page and send a short summary with a
`--action` button (or `--click`) pointing at it.

## Default format (the user's phone is an iPhone, so no markdown)

The user wants every notification short and in three parts:

1. **Emoji + title** in `-t`: one emoji that tells the outcome at a glance (✅ ❌ ⚠️ ⏰ 📊), then a few words.
2. **Bullet items** with `-i`, one per fact, each a short phrase. Two to four bullets is the sweet spot;
   the script prefixes `• ` itself.
3. **Link / button**: `--action "📄 자세히 보기=URL"` for the button and the same URL in `--click`
   so tapping the notification itself works too. Leave both out when there's nothing to link.

```bash
python3 .../ntfy_send.py -t "✅ 빌드 완료" -i "테스트 42/42 통과" -i "소요 1분 12초" \
    --action "📄 로그 보기=https://..." --click "https://..."
```

Use the emoji in the title instead of `--tags`, and don't add `--markdown`: the iPhone app shows `**` and `#`
literally. For a failure, put what failed in the first bullet.

For "끝나면 알려줘" on a long command, run the command, then send success or failure based on
its exit status, so the user isn't told "done" when it crashed:

```bash
if npm test; then python3 .../ntfy_send.py "테스트 통과" -t "✅ 완료" --tags white_check_mark
else python3 .../ntfy_send.py "테스트 실패: 로그 확인 필요" -t "❌ 실패" -p 4 --tags x; fi
```

## The topic name

The script looks for the topic in this order: `--topic`, the `NTFY_TOPIC` environment variable, then
`~/.config/ntfy.sh/topic`.

The topic is the only lock on the user's notifications (ntfy.sh has no login), so treat it like a
password: don't print it in summaries, commit it to a repo, or put it in URLs to other services.

In Claude Code cloud sessions the home directory is wiped between sessions, so the topic should
live in the cloud environment's `NTFY_TOPIC` variable, which every new session gets automatically.

If the script exits with code 2 (no topic found), ask the user for their topic. Don't make up a
new one: the phone is subscribed to their existing topic, and a new one would just send into
the void. Then save it:

```bash
mkdir -p ~/.config/ntfy.sh && chmod 700 ~/.config/ntfy.sh
printf '%s\n' "<topic>" > ~/.config/ntfy.sh/topic && chmod 600 ~/.config/ntfy.sh/topic
```

In a cloud session, also offer to save it as `NTFY_TOPIC` on the environment (the
environment-update tool) so the next session doesn't ask again.

Only if they don't have one yet (or want to rotate it because it leaked), generate a random one and
walk them through subscribing in the app (install "ntfy", tap +, paste the topic, Subscribe, allow
notifications), then send a test:

```bash
python3 -c "import secrets,string;a=string.ascii_lowercase+string.digits;print('noti-'+''.join(secrets.choice(a) for _ in range(24)))"
```

## What not to send

Messages pass through the public ntfy.sh server. Don't put passwords, API keys, tokens or
personal data in a notification; say "배포 키 만료됨" rather than pasting the key.

## When sending fails

- `서버에 연결할 수 없어요` / proxy 403 in a cloud session: the environment's network doesn't
  allow `ntfy.sh`. Ask for it to be added to the allowed hosts (in Claude Code on the web, use the
  environment-update tool), then retry.
- HTTP 429: rate limited (ntfy.sh allows a burst of about 60, then roughly one every 5 seconds).
  Wait and batch updates into one message instead of many.
- HTTP 4xx with a JSON error: read the `error` field; usually a bad `delay` format or a
  topic with characters outside `A-Z a-z 0-9 _ -`.
