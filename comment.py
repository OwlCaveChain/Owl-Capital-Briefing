"""오늘의 코멘트: 브리핑 맨 끝에 붙는 요약 평가(섹터 모멘텀 강도와 돈의 흐름 중심).

코멘트 글은 코드가 아니라 아침 실행을 맡은 Claude 가 쓴다. 이 모듈은 그 앞뒤만 맡는다.

  1) write_digest(prepared): briefing.py 가 끝날 때 그날 숫자를 out/digest.md 로 남긴다.
     맨 위에 작성 지침(comment_guide.md), 그 아래 '# 재료'(섹터 모멘텀, 자산·금리, 그 밖의 브리핑 숫자).
     코드가 계산한 숫자와 표시 이름만 넣는다. 블로그 글 제목처럼 바깥에서 온 글은 넣지 않는다.
  2) python comment.py send <파일|->    코멘트를 검사 → 텔레그램 마지막 메시지로 전송 →
                                         사이트 오늘 페이지 맨 아래에 넣고 main 에 커밋·푸시
     python comment.py check <파일|->   검사만
     --dry-run  전송·커밋 없이 텔레그램에 보일 모양을 출력하고 out/site/ 미리보기만 고친다
     --force    검사에 걸리거나 오늘 이미 보냈어도 보낸다

검사: 비어 있지 않을 것, 길이, 오늘 날짜의 재료가 있을 것, 비밀값이 없을 것,
      코멘트에 나온 숫자(소수이거나 32 이상인 수)가 모두 재료에 있을 것,
      ETF 를 짚은 문장의 소수가 그 ETF 의 것일 것(다른 ETF 의 숫자를 잘못 붙이지 않았을 것).
      숫자 검사는 값이 재료에 있는지만 본다. 맞는 항목(1주인지 1개월인지)에 붙었는지까지는 보지 못한다.
종료 코드: 0 성공, 1 전송 또는 사이트 실패, 2 검사에 걸려 보내지 않음.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from briefing_common import OUT_DIR, ROOT, now_kst

NAME = "코멘트"
TITLE = "📝 오늘의 코멘트"
DIGEST = OUT_DIR / "digest.md"
GUIDE = ROOT / "comment_guide.md"
DATA_HEADING = "# 재료"
DATE_PREFIX = "날짜: "
SECTOR_HEADING = "## 1. 섹터 모멘텀"
FAILED = "확인 실패"
MAX_CHARS = 1200
SMALL_INT = 32  # 이보다 작은 정수(순위·개수·날짜)는 숫자 대조에서 뺀다
DASH = "–"
WEEKDAYS = "월화수목금토일"
TOP_MOVES = 3  # 요약에 싣는 순위 급변·거래대금 상하위 개수


# ---------------------------------------------------------------------------
# 표기
# ---------------------------------------------------------------------------


def _none(v) -> bool:
    return v is None or v != v


def _signed(v, dec: int = 1, unit: str = "%") -> str:
    """+1.2% / -1.2% / 0.0% (반올림 뒤 0이면 부호 없음). 값이 없으면 –."""
    if _none(v):
        return DASH
    s = f"{abs(v):,.{dec}f}"
    if float(s.replace(",", "")) == 0:
        return s + unit
    return ("+" if v > 0 else "-") + s + unit


def _step(v) -> str:
    """순위 변화: +3 / -2 / 0."""
    if _none(v):
        return DASH
    return "0" if v == 0 else f"{int(v):+d}"


def _times(v) -> str:
    return DASH if _none(v) else f"{v:.1f}배"


def _avg(v) -> str:
    return DASH if _none(v) else f"{v:.1f}"


def _md(d) -> str:
    return f"{d.month}/{d.day}"


# ---------------------------------------------------------------------------
# 재료 만들기
# ---------------------------------------------------------------------------


def _sector_part(c) -> list[str]:
    from dashboard import GROUPS, PHASES

    ranked = [s for s in (c.sectors if c else []) if s.rank is not None]
    if not ranked or c.sector_date is None:
        return [SECTOR_HEADING, FAILED]
    b = c.bench or {}
    out = [f"{SECTOR_HEADING} — ETF {len(ranked)}개, 기준일 {c.sector_date:%Y-%m-%d}(미국 종가)",
           "순위는 SPY 대비 1개월 상대강도 순이다. 상대강도는 (1 + ETF 수익률) ÷ (1 + SPY 수익률) − 1 로, "
           "+면 그 기간에 SPY보다 강했다는 뜻이다.",
           "순위 변화는 +가 순위 상승이다. 구간은 1개월·1주 상대강도의 부호로 나눈다: "
           "주도(둘 다 +), 둔화(1개월 +, 1주 -), 반등(1개월 -, 1주 +), 부진(둘 다 -).",
           "거래대금(종가 × 거래량)은 금액이 아니라 평소와 견준 배율로만 적는다: 당일 = 오늘 ÷ 직전 20일 평균, "
           "최근 5일 = 최근 5일 평균 ÷ 그 앞 20일 평균, 상승일 비중 = 최근 20일 거래대금 가운데 오른 날에 거래된 비율. "
           "시장 전체가 한산하거나 붐빈 날에는 모든 ETF 배율이 함께 움직이므로 SPY 배율과 견주어 읽는다.",
           ""]
    if b:
        out += ["SPY 수익률: " + ", ".join(f"{label} {_signed(b.get(k))}" for k, label in
                                        (("d1", "1일"), ("w1", "1주"), ("m1", "1개월"), ("m3", "3개월"),
                                         ("ytd", "연초 대비")))]
        if b.get("vol_x") is not None:
            share = DASH if b.get("up_share") is None else f"{b['up_share']:.0f}%"
            out.append(f"SPY 거래대금: 당일 {_times(b['vol_x'])}, 최근 5일 {_times(b.get('vol_x5'))}, 상승일 비중 {share}")
        out.append("")

    has_volume = any(s.vol_x is not None for s in ranked)
    for s in ranked:
        rs_m1 = s.rs_m1 if s.rs_m1 is not None else (None if s.rs is None else s.rs * 100)
        out.append(f"{s.rank}위 {s.ticker} {s.name} | 묶음 {GROUPS[s.group][0]} | 구간 {s.phase or DASH}")
        out.append(f"  순위 변화: 전일 대비 {_step(s.rank_d1)}, 전주 대비 {_step(s.rank_change)}, "
                   f"1개월 전 대비 {_step(s.rank_m1)}")
        out.append(f"  SPY 대비 상대강도: 1주 {_signed(s.rs_w1)}, 1개월 {_signed(rs_m1)}, 3개월 {_signed(s.rs_m3)}")
        out.append(f"  수익률: 1일 {_signed(s.d1)}, 1주 {_signed(s.w1)}, 1개월 {_signed(s.m1)}, "
                   f"3개월 {_signed(s.m3)}, 연초 대비 {_signed(s.ytd)}")
        ma50 = DASH if s.above50 is None else ("위" if s.above50 else "아래") + \
            ("" if s.gap50 is None else f"({_signed(s.gap50)})")
        ma200 = DASH if s.above200 is None else ("위" if s.above200 else "아래")
        out.append(f"  추세: 50일선 {ma50}, 200일선 {ma200}, 52주 고점 대비 {_signed(s.from_high)}")
        if has_volume:
            share = DASH if s.up_share is None else f"{s.up_share:.0f}%"
            out.append(f"  거래대금: 당일 {_times(s.vol_x)}, 최근 5일 {_times(s.vol_x5)}, 상승일 비중 {share}")
    out.append("")

    br = c.breadth or {}
    if br:
        n = br["n"]

        def prev(key):
            return "" if br.get(key) is None else f" (5거래일 전 {br[key]}개)"

        out += [f"### 요약: 폭 (ETF {n}개 가운데)",
                f"- 1일 수익률: 상승 {br['up_d1']}개, 하락 {br['down_d1']}개",
                f"- 1주 수익률: 상승 {br['up_w1']}개, 하락 {br['down_w1']}개",
                f"- 1개월 수익률: 상승 {br['up_m1']}개, 하락 {br['down_m1']}개",
                f"- SPY보다 강한 ETF: 1주 {br['beat_w1']}개, 1개월 {br['beat_m1']}개, 3개월 {br['beat_m3']}개",
                f"- 50일선 위: {br['above50']}개{prev('above50_prev')}",
                f"- 200일선 위: {br['above200']}개{prev('above200_prev')}",
                f"- 52주 고점에서 3% 이내: {br['near_high']}개", ""]

    if any(s.phase for s in ranked):
        out.append("### 요약: 구간별")
        for name in PHASES.values():
            members = [f"{s.ticker}({s.rank}위)" for s in ranked if s.phase == name]
            out.append(f"- {name} {len(members)}개: " + (", ".join(members) or "없음"))
        out.append("")

    if c.groups:
        out.append("### 요약: 묶음별 (평균 순위는 숫자가 작을수록 강하다)")
        for g in c.groups.values():
            out.append(f"- {g['name']} {g['n']}개({', '.join(g['tickers'])}): 평균 순위 {_avg(g['rank'])}"
                       f"(전주 {_avg(g['rank_w1'])}, 1개월 전 {_avg(g['rank_m1'])}), "
                       f"상대강도 평균 1주 {_signed(g['rs_w1'])}·1개월 {_signed(g['rs_m1'])}, "
                       f"50일선 위 {g['above50']}개")
        out.append("")

    def movers(attr: str, label: str) -> None:
        have = [s for s in ranked if getattr(s, attr) is not None]
        ups = sorted([s for s in have if getattr(s, attr) > 0], key=lambda s: -getattr(s, attr))[:TOP_MOVES]
        downs = sorted([s for s in have if getattr(s, attr) < 0], key=lambda s: getattr(s, attr))[:TOP_MOVES]

        def fmt(items):
            return ", ".join(f"{s.ticker} {_step(getattr(s, attr))}(현재 {s.rank}위)" for s in items) or "없음"

        out.append(f"- {label} 상승: {fmt(ups)}")
        out.append(f"- {label} 하락: {fmt(downs)}")

    out.append("### 요약: 순위가 크게 바뀐 곳")
    movers("rank_change", "전주 대비")
    movers("rank_m1", "1개월 전 대비")
    out.append("")

    if has_volume:
        have = sorted([s for s in ranked if s.vol_x is not None], key=lambda s: -s.vol_x)

        def fmt(items):
            return ", ".join(f"{s.ticker} {_times(s.vol_x)}(1일 {_signed(s.d1)})" for s in items)

        spy = "" if b.get("vol_x") is None else f", SPY는 {_times(b['vol_x'])}"
        out += [f"### 요약: 거래대금이 몰린 곳 (당일 배율{spy})",
                f"- 평소보다 많음: {fmt(have[:TOP_MOVES])}",
                f"- 평소보다 적음: {fmt(have[-TOP_MOVES:][::-1])}", ""]
    return out


def _asset_part(c) -> list[str]:
    out = ["## 2. 자산·금리 (값과 1일·1주·1개월 변화)"]
    if c is None:
        return out + [FAILED, ""]
    latest = c.sector_date.date() if c.sector_date is not None else None

    def tag(row) -> str:
        """섹터 기준일보다 오래된 값이면 날짜를 붙인다."""
        if row.asof is None or latest is None or row.asof.date() >= latest:
            return ""
        return f" [{_md(row.asof)} 기준]"

    def changes(row, dec, unit) -> str:
        return (f"1일 {_signed(row.change, dec, unit)}, 1주 {_signed(row.w1, dec, unit)}, "
                f"1개월 {_signed(row.m1, dec, unit)}")

    by_name = {}
    for r in c.overnight:
        by_name[r.name] = r
        out.append(f"- {r.name}: {FAILED}" if r.value is None else
                   f"- {r.name} {r.value:,.{r.decimals}f} ({changes(r, 1, '%')}){tag(r)}")
    base = by_name.get("S&P500")
    for name, label in (("러셀2000", "소형주 − 대형주"), ("나스닥", ""), ("EWY", "한국 − 미국")):
        r = by_name.get(name)
        if r is None or base is None or r.value is None or base.value is None:
            continue
        gaps = []
        for attr, period in (("change", "1일"), ("w1", "1주"), ("m1", "1개월")):
            a, b = getattr(r, attr), getattr(base, attr)
            gaps.append(f"{period} {DASH if _none(a) or _none(b) else _signed(a - b, 1, '%p')}")
        out.append(f"- 차이 {name} − S&P500{f' ({label})' if label else ''}: " + ", ".join(gaps))
    for r in c.liquidity:
        if r.value is None:
            out.append(f"- {r.name}: {FAILED}")
        elif r.kind == "rate":
            out.append(f"- {r.name} {r.value:.2f}% ({changes(r, 2, '%p')}){tag(r)}")
        else:
            out.append(f"- {r.name} {r.value:,.2f} ({changes(r, 1, '%')}){tag(r)}")
    out.append("- 경고: " + ("; ".join(c.warnings) if c.warnings else "없음"))
    return out + [""]


def _one_line(text: str) -> str:
    """여러 줄 캡션을 한 줄로(줄 앞의 '· ' 는 뗀다)."""
    return " / ".join(ln.strip().removeprefix("· ") for ln in text.splitlines() if ln.strip())


def _units_trend() -> list[str]:
    """메모리 ETF 좌수의 1주·1개월 변화(실제 설정·환매). data/ 에 쌓인 기록으로 계산한다."""
    import pandas as pd

    import charts
    from memory import CSOP_PRODUCTS, shares_text

    items = [("DRAM ETF", "roundhill_DRAM_shares")] + [(p.label, f"csop_{p.code}_units") for p in CSOP_PRODUCTS]
    out = []
    for label, key in items:
        s = charts.load_series(key).dropna()
        if len(s) < 2:
            continue
        last, day = float(s.iloc[-1]), s.index[-1]
        parts = []
        for name, days in (("1주 전 대비", 7), ("1개월 전 대비", 30)):
            old = s[s.index <= day - pd.Timedelta(days=days)]
            if old.empty or not float(old.iloc[-1]):
                continue
            before = float(old.iloc[-1])
            diff = last - before
            parts.append(f"{name} 변화 없음" if round(diff / 1e4) == 0 else
                         f"{name} {'+' if diff > 0 else ''}{shares_text(diff)}좌({_signed(diff / before * 100)})")
        if parts:
            out.append(f"  - {label} 좌수 추이({_md(day)} 기준 {shares_text(last)}좌): " + ", ".join(parts))
    return out


def _other_part(prepared: dict) -> list[str]:
    out = ["## 3. 그 밖의 브리핑 숫자 (괄호 안은 직전 값 대비 변화)"]

    fg = prepared.get(1)
    v = fg.data.get("values") if fg else None
    if v:
        out.append(f"- Fear & Greed: 현재 {v['score']}({fg.data.get('zone', '')}), 전일 {v['previous_close']}, "
                   f"1주 전 {v['previous_1_week']}, 1개월 전 {v['previous_1_month']}, 1년 전 {v['previous_1_year']}")
    else:
        out.append(f"- Fear & Greed: {FAILED}")

    gas = prepared.get(4)
    cap = next((m.text for m in gas.messages if m.kind == "photo" and m.text), None) if gas else None
    out.append(f"- 미 천연가스(헨리허브 선물): {cap or FAILED}")

    manifest = OUT_DIR / "charts.json"
    if manifest.exists():
        for item in json.loads(manifest.read_text(encoding="utf-8")):
            out.append(f"- {item['name']}: " + (_one_line(item["text"]) if item["kind"] == "photo" else FAILED))
    else:
        out.append(f"- 차트 6장: {FAILED}")

    mem = prepared.get(6)
    lines = mem.data.get("lines") if mem else None
    if lines:
        out.append("- 메모리 (좌수 변화는 실제 설정·환매다):")
        out += [f"  - {_one_line(block)}" for block in lines]
        try:
            out += _units_trend()
        except Exception as e:  # noqa: BLE001  추이는 덤이라 실패해도 나머지 재료는 그대로 쓴다
            print(f"[경고] 좌수 추이 계산 실패: {type(e).__name__}: {e}"[:200], file=sys.stderr)
    else:
        out.append(f"- 메모리: {FAILED}")
    return out + [""]


def build_digest(prepared: dict) -> str:
    """작성 지침 + 재료. prepared 는 briefing.py 의 {메시지 번호: Prepared}."""
    now = now_kst()
    dash = prepared.get(0)
    c = dash.data.get("collected") if dash else None
    parts = [GUIDE.read_text(encoding="utf-8").rstrip(), "", "---", "", DATA_HEADING,
             f"{DATE_PREFIX}{now:%Y-%m-%d} ({WEEKDAYS[now.weekday()]}요일), 한국시간 {now:%H:%M} 작성", ""]
    for build in (lambda: _sector_part(c), lambda: _asset_part(c), lambda: _other_part(prepared)):
        parts += build()
    return "\n".join(parts).rstrip() + "\n"


def write_digest(prepared: dict) -> str:
    """out/digest.md 를 쓰고 로그용 요약을 돌려준다."""
    text = build_digest(prepared)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    DIGEST.write_text(text, encoding="utf-8")
    failed = f"{SECTOR_HEADING}\n{FAILED}" in text
    return f"{DIGEST.relative_to(ROOT)} ({len(text):,}자" + (", 섹터 재료 없음" if failed else "") + ")"


# ---------------------------------------------------------------------------
# 코멘트 검사
# ---------------------------------------------------------------------------

NUMBER = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")


def clean(text: str) -> str:
    """앞뒤 공백, 제목 줄(자동으로 붙는다), 굵게 표시(**)를 걷어 낸다."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").strip().split("\n")]
    if lines and re.fullmatch(r"\W*오늘의 코멘트\W*", lines[0]):
        lines = lines[1:]
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return re.sub(r"\*\*(.+?)\*\*", r"\1", body)


def numbers(text: str) -> list[tuple[str, float]]:
    return [(m.group(), float(m.group().replace(",", ""))) for m in NUMBER.finditer(text)]


def unknown_numbers(body: str, data: str) -> list[str]:
    """코멘트에 나온 숫자 가운데 재료에 없는 것. 작은 정수(순위·개수·날짜)는 보지 않는다."""
    allowed = {round(v, 6) for _, v in numbers(data)}
    bad = [tok for tok, v in numbers(body)
           if ("." in tok or v >= SMALL_INT) and round(v, 6) not in allowed]
    return list(dict.fromkeys(bad))


ETF_HEAD = re.compile(r"^\d+위 (\S+) (\S+) \| 묶음 ")
VALUE = re.compile(r"(\d+(?:,\d{3})*(?:\.\d+)?)(%p|%|배)?")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n")


def _values(text: str) -> set[tuple[float, str]]:
    """글에 나온 (값, 단위) 쌍. 단위는 %p, %, 배, 없음."""
    return {(round(float(n.replace(",", "")), 6), unit) for n, unit in VALUE.findall(text)}


def split_data(data: str) -> tuple[dict[str, tuple[list[str], str]], str]:
    """재료를 ({티커: ([티커, 이름], 그 ETF 블록)}, ETF 블록을 뺀 나머지)로 나눈다."""
    blocks: dict[str, tuple[list[str], list[str]]] = {}
    rest, current = [], None
    for line in data.splitlines():
        head = ETF_HEAD.match(line)
        if head:
            current = head.group(1)
            blocks[current] = ([head.group(1), head.group(2)], [line])
        elif current and line.startswith("  "):
            blocks[current][1].append(line)
        else:
            current = None
            rest.append(line)
    return {t: (keys, "\n".join(lines)) for t, (keys, lines) in blocks.items()}, "\n".join(rest)


def misplaced_numbers(body: str, data: str) -> list[str]:
    """ETF 를 이름이나 티커로 짚은 문장에 있는 소수 가운데, 그 ETF 블록에도 ETF 밖 재료에도 없는 것.

    다른 ETF 의 숫자를 잘못 옮긴 경우를 잡는다. ETF 를 짚지 않은 문장은 보지 않는다.
    """
    blocks, rest = split_data(data)
    common = _values(rest)
    bad = []
    for sentence in SENTENCE.split(body):
        named = [t for t, (keys, _) in blocks.items() if any(k in sentence for k in keys)]
        if not named:
            continue
        allowed = set(common)
        for t in named:
            allowed |= _values(blocks[t][1])
        plain = {v for v, _ in allowed}
        for num, unit in VALUE.findall(sentence):
            if "." not in num:
                continue
            v = round(float(num.replace(",", "")), 6)
            if not ((v, unit) in allowed if unit else v in plain):
                bad.append(f"{num}{unit}({'·'.join(named)} 문장)")
    return list(dict.fromkeys(bad))


def load_data() -> tuple[str | None, str]:
    """(재료 본문, 문제) — 재료가 없거나 오늘 것이 아니면 본문은 None."""
    if not DIGEST.exists():
        return None, f"재료 파일이 없음({DIGEST.relative_to(ROOT)}). briefing.py 를 먼저 실행해야 한다"
    text = DIGEST.read_text(encoding="utf-8")
    marker = f"\n{DATA_HEADING}\n"
    if marker not in text:
        return None, "재료 파일 형식이 다름('# 재료' 없음)"
    data = text.split(marker, 1)[1]
    today = now_kst().date().isoformat()
    first = data.lstrip().split("\n", 1)[0]
    if not first.startswith(f"{DATE_PREFIX}{today}"):
        return None, f"재료가 오늘({today}) 것이 아님: {first[:40]}"
    if f"{SECTOR_HEADING}\n{FAILED}" in data:
        return None, "섹터 재료가 없어 코멘트를 보내지 않는다"
    return data, ""


def problems(body: str) -> list[str]:
    out = []
    if not body:
        return ["코멘트가 비어 있음"]
    if len(body) > MAX_CHARS:
        out.append(f"너무 김: {len(body)}자(최대 {MAX_CHARS}자)")
    data, why = load_data()
    if data is None:
        out.append(why)
    else:
        bad = unknown_numbers(body, data)
        if bad:
            out.append("재료에 없는 숫자: " + ", ".join(bad) + " (재료에 적힌 값 그대로 쓰거나 빼야 한다)")
        wrong = misplaced_numbers(body, data)
        if wrong:
            out.append("그 ETF 의 재료에 없는 숫자: " + ", ".join(wrong)
                       + " (값을 그 ETF 블록에 적힌 대로 고치거나, 숫자가 속한 ETF 의 이름·티커를 같은 문장에 쓴다)")
    try:
        import site_build

        if any(value.strip() in body for _, value in site_build.secret_values()) or \
                any(re.search(pat, body) for pat, _ in site_build.SECRET_PATTERNS):
            out.append("비밀값으로 보이는 글자가 들어 있음")
    except Exception as e:  # noqa: BLE001
        out.append(f"비밀값 검사 실패: {type(e).__name__}: {e}"[:160])
    return out


# ---------------------------------------------------------------------------
# 전송
# ---------------------------------------------------------------------------


def send(body: str, dry_run: bool = False, force: bool = False) -> int:
    """텔레그램 마지막 메시지 + 사이트 맨 아래. 둘은 따로 시도하고, 하나라도 실패하면 1."""
    import site_build
    from telegram_send import TelegramError, enabled, send_text

    dry = dry_run or not enabled()
    today = now_kst().date().isoformat()
    marker = OUT_DIR / f"comment_sent_{today}"  # 같은 실행에서 두 번 보내지 않게
    message = f"{TITLE}\n{body}"
    rc = 0

    if dry:
        send_text(message, dry_run=True)
        print(f"[{NAME}] 텔레그램: dry-run")
    elif marker.exists() and not force:
        print(f"[{NAME}] 텔레그램: 오늘 이미 보냄(다시 보내지 않음)")
    else:
        try:
            mid = send_text(message)
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            marker.write_text(str(mid), encoding="utf-8")
            print(f"[{NAME}] 텔레그램: message_id={mid}")
        except (TelegramError, OSError) as e:
            print(f"[{NAME}] 텔레그램: 실패: {e}", file=sys.stderr)
            rc = 1

    try:
        docs = site_build.PREVIEW if dry else site_build.DOCS
        page = site_build.add_comment(body, docs)
        if site_build.report_secrets(docs) != 0:
            raise RuntimeError("비밀값·noindex 검사 실패(커밋하지 않음)")
        result = f"미리보기 {page.relative_to(ROOT)}" if dry else site_build.publish(page.stem, " 코멘트")
        print(f"[{NAME}] 사이트: {result}")
    except Exception as e:  # noqa: BLE001
        print(f"[{NAME}] 사이트: 실패: {type(e).__name__}: {e}"[:300], file=sys.stderr)
        rc = 1
    return rc


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="오늘의 코멘트 검사·전송")
    ap.add_argument("command", choices=["send", "check"])
    ap.add_argument("file", help="코멘트 글 파일(- 는 표준 입력)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args(argv)

    raw = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    body = clean(raw)
    found = problems(body)
    for p in found:
        print(f"[{NAME}] 검사: {p}", file=sys.stderr)
    if found and not args.force:
        print(f"[{NAME}] 보내지 않음(검사 {len(found)}건)")
        return 2
    lines = body.count("\n") + 1
    if args.command == "check":
        print(f"[{NAME}] 검사 통과({len(body)}자, {lines}줄)")
        return 0
    print(f"[{NAME}] 검사 " + ("통과" if not found else f"{len(found)}건 무시(--force)") + f"({len(body)}자, {lines}줄)")
    return send(body, args.dry_run, args.force)


if __name__ == "__main__":
    import deps

    deps.ensure(__file__)
    sys.exit(main(sys.argv[1:]))
