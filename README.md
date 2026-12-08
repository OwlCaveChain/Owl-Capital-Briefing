# Owl Capital Briefing

## 아침 브리핑 전체 실행 (`briefing.py`)

```
python briefing.py            # data/ 브랜치 합치기 → 대시보드·메시지 1~4·6 병렬 준비 → 대시보드→섹터 전체표→1→2→3→4 전송
                              # → charts.py(메시지 5) → 6 전송 → 코멘트 재료(out/digest.md) → 사이트(docs/) 생성·main 커밋·푸시
python comment.py send out/comment.txt   # 오늘의 코멘트(브리핑을 실행한 Claude 가 쓴 글)를 검사해 마지막 메시지로 전송, 사이트 맨 아래에 추가
python briefing.py --dry-run  # 전송 없이 out/에 이미지만 저장, 캡션 출력, 사이트는 out/site/ 에 미리보기
python briefing.py --dry-run --layout monday   # 월요일 주간판까지(확인용, 기본은 한국시간 요일)
```

| # | 스크립트 | 내용 | 실패 시 텍스트 |
|---|----------|------|----------------|
| 0 | `dashboard.py` | 아침 대시보드(Overnight·Liquidity & credit·Sector leadership 상위 5/하위 3) → 섹터 전체표(22개). 캡션 없음, 아래 참고 | 지표별 "–", 그림 전체 실패 시 "대시보드 확인 실패"/"섹터 전체표 확인 실패" |
| 1 | `fear_greed.py` | Fear & Greed 반원 게이지 + 이전 값 2x2 표(가로형 약 1.4:1, 캡션 "36 → 37"), 이어서 1년 타임라인(1-2, 캡션 "1주 전 N / 1개월 전 N / 1년 전 N"). 값은 CNN 페이지처럼 소수점 버림 | 게이지 실패 시 캡션을 텍스트로, 타임라인 실패 시 "Fear & Greed 타임라인 확인 실패", 데이터 실패 시 "Fear & Greed 항목 확인 실패" |
| 2 | `blog_feed.py` | 블로그 RSS 최근 24시간 새 글, 첫 줄 "🌞 블로그 새 글 N건" | "🌞 블로그 새 글 없음" / 맨 아래 "확인 실패: 블로그명" |
| 3 | `finviz_heatmap.py` | 핀비즈 S&P 500 히트맵 1일·4주·연초 대비(캡션 없음) | "핀비즈 히트맵 확인 실패" |
| 4 | `natgas.py` | 헨리허브 천연가스 선물(NG=F) 2020-12~, 로그 눈금, 캡션 "$3.251/MMBtu (-1.4%)" | "미 천연가스 차트 확인 실패" |
| 5 | `charts.py` | 차트 6장 (아래) | "○○ 차트 생성 실패: 사유" |
| 6 | `memory.py` | 메모리: DRAM ETF 종가·좌수, SK하이닉스 2배(7709)·삼성전자 2배(7747) 종가(HKD)·좌수, DRAM 현물가 정품 3개 품목(세션 평균·변화율). 좌수가 20거래일 이상 쌓인 항목은 차트 (아래) | 부분 실패는 그 줄만 "○○ 확인 실패", 전부 실패면 "메모리 항목 확인 실패" |

- 각 스크립트는 단독 실행도 된다(`python natgas.py --dry-run`).
- 마지막에 메시지별 전송 결과(message_id 또는 실패 사유)와 실패 항목을 출력한다. 실패 항목이 있으면 종료 코드 1.
- 텔레그램 전송이 모두 끝난 뒤 `site_build.build_from_briefing()`으로 전송 때 만든 이미지를 그대로 써서 docs/ 를 만들고
  "briefing YYYY-MM-DD"로 main 에 커밋·푸시한다. 사이트가 실패해도 전송에는 영향이 없고 실패 항목에 "사이트: 사유"로 남는다(`--skip-site`로 생략).
- 히트맵은 Playwright + `/opt/pw-browsers/chromium`(없으면 Playwright 기본, `CHROMIUM_PATH`로 변경 가능)을 쓴다.

## 아침 대시보드 (`dashboard.py`, 메시지 0)

| 구역 | 내용 | 출처 |
|------|------|------|
| Overnight | S&P500, 나스닥, 러셀2000, VIX, 금, 비트코인, EWY, 원달러 — 2열, 현재값·전일 대비 % | yfinance |
| Liquidity & credit | 미 2년물(DGS2), 10년물(DGS10), 10년 실질금리(DFII10), 달러인덱스(DX-Y.NYB), 하이일드 스프레드(BAMLH0A0HYM2), 한국 CP 91일(ECOS 817Y002/010503000). 현재 / 전일 대비(금리 %p, 달러 %) / 1개월 추세(금리 ±0.05%p·달러 ±0.5% 미만 →) | FRED, yfinance, ECOS |
| 경고 | 하이일드 스프레드 주간(금요일) 4주 연속 확대, 2년물 1개월(30일) 변화 ±0.25%p 이상이면 구역 아래 한 줄 | |
| Sector leadership | SPY 대비 1개월(21거래일) 상대강도 상위 5·하위 3: 1일, 1개월, 전주 대비 순위 변화 | yfinance 수정주가 |
| Leaders | `LEADERS` 목록이 비어 있으면 숨김 | |

섹터 전체표: 22개 ETF(전체 지도 회색·관심 테마 청록·경기 신호 황색 띠, 표 아래 범례)를 상대강도 순위순으로.
텔레그램 표는 요일과 관계없이 순위·ETF·1일·1개월·50일선·전주(순위 변화), 가로 1440px.
월요일(한국시간)에는 이어서 **주간판**(순위·ETF·1주·연초 대비·200일선·52주 고점, 1440px, 4:5, 넘치면 2장)을 따로 보낸다.
사이트에는 매일 모든 열(1일·1주·1개월·연초 대비·50일선·200일선·52주 고점·전주)이 든 표 한 장을 싣는다(주간판은 싣지 않음).

- 그림은 Pillow로 가로 1440px, 세로 최대 1800px(4:5). 서체 Pretendard(숫자 tabular figures), 제목 70px, 구역 제목 54px,
  티커·등락률·핵심 숫자 54px 굵게, 본문 48px, 한글명·순위·Overnight 현재값은 48px 회색(보조). 바깥 여백은 좌우 24px.
  넘치면 글씨를 줄이지 않고 두 장으로 나눈다: 대시보드는 Overnight + Liquidity / Sectors, 전체표는 1–11위 / 12–22위.
  앨범은 격자로 줄어 보이므로 한 장씩 낱장(sendPhoto)으로 보낸다. 대시보드 섹터 구역의 상위 5와 하위 3 사이에는 굵은 선.
- 서체는 아래 "글꼴" 참고.
- 상승 빨강·하락 파랑 + +/− 부호, 등락률 소수 1자리, 금리 2자리. 실패한 지표는 "–", 로그에 `[출처]`·`[경고]`.
- 순위는 `data/sector_rank.csv`(date, 티커별 순위)에 시장 날짜로 매일 쌓는다. 비어 있는 최근 10거래일은 가격으로 거슬러 채운다.
  순위 변화는 7일 이상 전의 마지막 기록과 비교.
- 단독 실행 `python dashboard.py --dry-run [--monday|--weekday]`. `--dry-run` 없이 실행하면 대시보드·전체표만 텔레그램으로 보낸다.

## 오늘의 코멘트 (`comment.py`, 맨 마지막 메시지)

브리핑 맨 끝에 붙는 짧은 평가다. 중심은 섹터 모멘텀의 강도와 돈의 흐름이고, 글은 코드가 아니라
아침 실행을 맡은 Claude 가 쓴다. 코드는 그 앞뒤만 맡는다.

1. `briefing.py`가 끝날 때 `out/digest.md`를 남긴다. 맨 위에 작성 지침(`comment_guide.md`), 그 아래 `# 재료`.
2. 실행을 맡은 Claude 가 그 파일만 읽고 코멘트를 써서 `out/comment.txt`에 저장한다.
3. `python comment.py send out/comment.txt` — 검사 → 텔레그램 마지막 메시지("📝 오늘의 코멘트") →
   사이트 오늘 페이지 맨 아래("7 오늘의 코멘트") → "briefing YYYY-MM-DD 코멘트"로 main 커밋·푸시.

| 재료 | 내용 |
|------|------|
| 1. 섹터 모멘텀 | ETF 22개마다 순위와 순위 변화(전일·전주·1개월 전), SPY 대비 상대강도(1주·1개월·3개월), 수익률(1일·1주·1개월·3개월·연초), 50일선(거리 %)·200일선·52주 고점, 거래대금 배율, 구간 |
| 요약 줄 | 폭(상승·하락 수, SPY보다 강한 수, 50·200일선 위 개수와 5거래일 전 값), 구간별·묶음별(평균 순위의 오늘·전주·1개월 전), 순위 급변, 거래대금 상하위 |
| 2. 자산·금리 | 대시보드 Overnight·Liquidity 항목의 값과 1일·1주(7일)·1개월(30일) 변화, 러셀2000·나스닥·EWY 와 S&P500 의 차이, 경고 |
| 3. 그 밖의 숫자 | Fear & Greed, 천연가스, 차트 6장 캡션, 메모리(가격·좌수 변화, 좌수의 1주·1개월 추이) |

- 구간은 1개월·1주 상대강도의 부호로 나눈다: 주도(둘 다 +), 둔화(1개월 +, 1주 −), 반등(1개월 −, 1주 +), 부진(둘 다 −).
- 거래대금은 종가 × 거래량이고 배율로만 쓴다: 당일 ÷ 직전 20일 평균, 최근 5일 평균 ÷ 그 앞 20일 평균,
  최근 20일 가운데 오른 날 비중. SPY 배율을 기준선으로 함께 싣는다. 실제 설정·환매(좌수)가 아니라 거래 활발도다.
  뉴욕 16:05 이전(장중)에 실행하면 당일 거래대금이 덜 찬 값이라 거래대금 줄을 뺀다.
- 재료에는 코드가 계산한 숫자와 표시 이름만 넣는다. 블로그 글 제목처럼 바깥에서 온 글과 히트맵(이미지뿐)은 넣지 않는다.
- 이 지표들은 그림에는 쓰지 않는다. 계산이 실패하면 `[경고]`만 남기고 브리핑은 그대로 나간다.
- 검사(`python comment.py check 파일`로 검사만): 비어 있지 않을 것, 1,200자 이내, 오늘 날짜의 재료가 있을 것,
  비밀값이 없을 것, 숫자(소수이거나 32 이상)가 모두 재료에 있을 것, ETF 를 짚은 문장의 소수가 그 ETF 블록이나
  ETF 밖 재료에 있을 것. 걸리면 보내지 않고 종료 코드 2. 값이 재료에 있는지만 보므로, 같은 ETF 안에서
  1주 값을 1개월 값으로 잘못 쓰는 것까지는 잡지 못한다.
- 같은 실행에서 두 번 보내지 않는다(`out/comment_sent_<날짜>`). `--dry-run`은 전송 없이 `out/site/` 미리보기만 고친다.
- 같은 날짜 사이트 페이지를 다시 만들면 이미 있던 코멘트는 그대로 옮긴다.
- 평가의 방향이나 형식을 바꾸려면 `comment_guide.md`만 고치면 된다(루틴 프롬프트는 그대로).

## 실행 환경 점검 (`deps.py`)

`briefing.py`와 `comment.py`는 다른 모듈을 가져오기 전에 `deps.ensure(__file__)`를 부른다(표준 라이브러리만 사용).
의존 패키지를 별도 프로세스에서 실제로 불러와 보고, 못 불러오면 모두 불러오는 다른 python3 로 다시 실행한다.
그런 python 이 없으면 `requirements.txt`를 설치하고, 폴더만 있고 깨진 패키지는 강제로 다시 받은 뒤 한 번 재시작한다.

## 글꼴 (`fonts/`)

Pretendard 1.3.9 Regular·Medium·Bold(`fonts/Pretendard-*.otf`)와 라이선스(`fonts/OFL.txt`, SIL Open Font License 1.1)를 저장소에 둔다.
시스템에 설치하지 않고 코드가 파일을 직접 불러온다: matplotlib 차트는 `briefing_common.setup_korean_font()`가
`font_manager.addfont`로 등록하고, 대시보드·섹터 전체표(Pillow)는 `ImageFont.truetype`으로 같은 파일을 연다.
파일이 없거나 등록에 실패하면 나눔고딕으로 대체하고 로그에 `[경고]`를 한 번 남긴다.

환경 설정 스크립트는 저장소를 받기 전에 실행되므로 저장소 파일(스크립트·글꼴)을 부르는 줄을 넣지 않는다.

## 텔레그램 전송 (`telegram_send.py`)

모든 스크립트가 이 모듈로 보낸다. 토큰은 `TELEGRAM_BOT_TOKEN`, 채팅 ID는 `TELEGRAM_CHAT_ID`(없거나 "chat not found"면 기본값 7164046356).
토큰이 없으면 dry-run으로 동작한다. 성공할 때마다 `[telegram] ok message_id=N` 을 출력한다.
전송은 항상 `parse_mode=HTML`(링크 미리보기 끔). `html=False`(기본)면 본문을 자동 이스케이프하고, dry-run은 텔레그램에 보일 글자 그대로 출력한다.

캡션에는 숫자만: 제목 줄 없이 시리즈마다 한 줄. 차트에는 큰 제목을 따로 두지 않고 범례로 알 수 있게 한다(국채금리·유가는 범례 위에 같은 크기로 "주요국 10년 국채금리"·"유가"). 히트맵은 제목·캡션 없이 보낸다.
가격 차트는 변화를 퍼센트만(`$92.41 (-2.3%)`), 금리·스프레드는 %p. 로그 눈금(`log_price_axis`, 눈금 글자는 일반 숫자)은 가격 차트(유가, 가솔린, 천연가스, DTCR·NVDA, IBB·SOXX)에만 쓰고, 스프레드·국채금리·Fear & Greed는 일반 눈금.
출처는 캡션에 쓰지 않고 실행 로그(`[출처]`, 금리 차트는 나라별)에만 남긴다. 대체 출처를 쓰면 1순위 실패 사유를 `[경고]`로 남긴다. 날짜는 직전 영업일보다 오래된 값에만 `(9/22)`처럼 붙인다.

```
python telegram_send.py check
python telegram_send.py text "본문"      # 여러 줄: printf '%s' "본문" | python telegram_send.py text -
python telegram_send.py photo 파일.png "캡션"
python telegram_send.py album 1.png 2.png   # 앨범(캡션 없음)
```

## 차트 브리핑 (`charts.py`)

6개 차트를 PNG로 그려 텔레그램 sendPhoto로 순서대로 보낸다.

| # | 차트 | 1순위 출처 | 대체 출처 |
|---|------|-----------|-----------|
| 1 | 미 10Y-2Y 스프레드 (2021-01~) | FRED T10Y2Y | Yahoo ^TNX − 2YY=F (근사, 2021-08~) |
| 2 | 미·한·중·일 10년 국채금리 (2020-01~) | 미 FRED DGS10 / 한 ECOS 817Y002/010210000(시장금리 일별 국고채 10년, `ECOS_API_KEY`) / 일 재무성 jgbcme_all.csv + 당월 jgbcme.csv | 미 Yahoo ^TNX / 한 FRED IRLTLT01KRM156N(OECD 월평균) / 일 FRED IRLTLT01JPM156N · 중국은 출처 없음 |
| 3 | WTI·브렌트·두바이 (올해 1월~) | 페트로넷 일일국제원유가격: 두바이 현물, 브렌트 ICE 선물, WTI NYMEX 선물. 캡션에 브렌트 현물 프리미엄(FRED DCOILBRENTEU − 브렌트 선물, 공통 최근일) | WTI Yahoo CL=F, 브렌트 Yahoo BZ=F, 두바이 FRED POILDUBUSDM(IMF 월평균) |
| 4 | 미 가솔린 소매가격 (2022-01~) | FRED GASREGW | 없음 |
| 5 | DTCR(좌)·NVDA(우) (2023-01~) | Yahoo(yfinance) | stooq |
| 6 | IBB·SOXX(반도체 ETF) 연초=100, 캡션은 종가(달러) | Yahoo(yfinance) | stooq |

### 실행

```
TELEGRAM_BOT_TOKEN=... python charts.py
```

- `--dry-run` 전송 없이 `out/`에 PNG만 저장, `--no-commit` git 커밋 생략, `--only 1,5` 일부만 실행
- 토큰이 없으면 자동으로 dry-run 처리, 전송은 `telegram_send.py`로 하며 message_id를 출력
- 출처별 재시도 1회, 차트 하나가 실패하면 "○○ 차트 생성 실패: 사유"를 텍스트로 대신 보냄

### data/

받은 시계열은 `data/<출처>_<코드>.csv`(date,value)로 저장하고, 실행 때마다 기존 마지막 날짜 이후 값만 추가한다.
매일 한 줄씩 쌓는 지표는 `append_rows("키", pd.Series([값], index=[pd.Timestamp(날짜)]))`로 추가하면 된다.
실행이 끝나면 data/ 변경분을 커밋하고 원격 기본 브랜치(`main`, origin/HEAD 기준)로 푸시한다. 실패하면 현재 브랜치로 푸시한다.

## 메모리 (`memory.py`, 메시지 6)

```
DRAM ETF $61.91 (+2.0%)
· 좌수 4억 3,433만좌 (+1,250만좌)

SK하이닉스 2배(7709) HK$42.52 (-3.0%, 9/24)
· 좌수 8억 4,200만좌 (9/23)

삼성전자 2배(7747) HK$16.77 (-0.7%)
· 좌수 1억 2,150만좌 (+150만좌)

DRAM 현물가(세션 평균) 9/24
DDR5 16Gb $57.667 (+0.29%)
DDR4 16Gb $83.784 (-0.70%)
DDR4 8Gb $46.107 (+0.47%)
```

| 항목 | 1순위 출처 | 대체 출처 | data/ |
|------|-----------|-----------|-------|
| DRAM ETF | Roundhill 일별 CSV(`RU_DailyNAV.csv`): 종가(Market Price)·NAV·좌수·순자산, `RU_DRAM_Daily.csv`로 가격·NAV 과거분 | Yahoo DRAM(가격만) | `roundhill_DRAM_price/nav/shares/aum` |
| 7709·7747 가격 | Yahoo 7709.HK·7747.HK 종가(HKD) | CSOP 웹 API closePrice | `yahoo_7709_HK`·`yahoo_7747_HK`, `csop_7709_close`·`csop_7747_close` |
| 7709·7747 NAV·좌수·순자산 | CSOP 웹 API(`website-api.csopasset.com/cmsApi/NAV/product`, productName은 `memory.CSOP_PRODUCTS`). NAV·순자산은 저장만 | 없음 | `csop_7709_nav/units/aum`, `csop_7747_nav/units/aum` |
| DRAM 현물가 | DRAMeXchange 첫 화면 DRAM Spot 표(정품: DDR5 16Gb 4800/5600, DDR4 16Gb 3200, DDR4 8Gb 3200. eTT·DDR3 제외) | TrendForce 현물가 페이지 | `dramx_DDR5_16Gb_4800_5600` 등 |

- ETF 발행 단위는 "좌"로 쓴다(좌수 4억 3,433만좌, 변화도 +1,250만좌).
- 좌수 변화는 data/에 저장된 직전 날짜 값과 비교한다(첫 기록이면 값만). 좌수·순자산·NAV는 `float_format="%.15g"`로 반올림 없이 저장한다.
- 날짜는 다른 메시지처럼 직전 영업일보다 오래된 값에만 붙는다(현물가는 사이트의 Last Update 날짜).
- 차트 전환: 좌수가 20거래일(`CHART_MIN_DAYS`) 이상 쌓인 항목은 그 항목만 텍스트 대신 차트로 보낸다. 20일 전까지는 텍스트.
  - DRAM ETF·7709·7747: 좌축 좌수(빨간 선), 우축 가격(회색 선, 로그 눈금), 좌수 첫 기록일부터. 제목은 그림 안("SK하이닉스 2배(7709) 좌수 · 가격"), 캡션은 숫자만(`가격 HK$42.52 (-3.0%)` / `좌수 8억 4,200만좌 (+4,200만좌)`)
  - DRAM 현물가: 3개 품목 모두 20일 이상이면 로그 눈금 한 차트, 캡션은 품목별 한 줄
  - 텍스트로 남은 항목은 이어진 것끼리 한 통으로, 차트는 항목 순서(DRAM ETF → 7709 → 7747 → 현물가)대로 보낸다. 차트를 못 그리면 그 항목은 텍스트로
- 단독 실행 `python memory.py --dry-run`. `--dry-run`이 아니면 끝나고 data/를 커밋·푸시한다.

## 브리핑 사이트 (`site_build.py`, GitHub Pages `docs/`)

```
python site_build.py          # 텔레그램 전송 없이 대시보드·섹터 전체표·메시지 1~6 이미지·캡션과 블로그 목록을 다시 만들어 docs/<오늘>.html 생성,
                              # index.html 을 그 페이지로, archive.html 에 날짜 추가, 마지막에 비밀값 검사
python site_build.py --check  # docs/ 비밀값 검사만
```

- 이미지는 `docs/charts/<날짜>-<이름>.png`로 복사한다(같은 날짜로 다시 만들면 안 쓰는 옛 이미지는 지운다).
- 블로그 한 줄 요약은 자동으로 만들지 않는다. 같은 날짜 페이지에 이미 있던 요약만 같은 글 URL에 이어 붙인다.
- 비밀값 검사: 이름에 TOKEN·KEY·SECRET·PASS·AUTH·CHAT_ID 가 들어간 환경변수 값이 docs/ 파일(이미지 포함)에 있는지,
  텔레그램·GitHub·AWS·Anthropic 토큰 형식과 `api.telegram.org/bot` 주소가 HTML에 있는지 본다. 찾으면 종료 코드 1(값은 출력하지 않음).
- 모든 HTML `<head>`에 `<meta name="robots" content="noindex, nofollow, noarchive">`를 넣어 검색 결과에 나오지 않게 한다(링크를 아는 사람만).
  `--check`는 이 표시가 빠진 HTML이 있어도 실패한다. robots.txt로 막으면 검색엔진이 이 표시를 못 읽으므로 막지 않는다.
- 단독 실행은 git 커밋·푸시를 하지 않는다. `briefing.py`에서 부를 때(`build_from_briefing`)는 전송 때 만든 이미지
  (차트는 charts.py가 남기는 `out/charts.json`)를 다시 쓰고, 검사를 통과하면 docs/ 를 main 에 커밋·푸시한다.

## data/ 보존: 모든 브랜치에서 합치기 (`data_merge.py`, `cleanup_data.py`)

예약 실행은 세션 브랜치(claude/*)로만 푸시되는 경우가 있어 data/ 누적분이 브랜치마다 흩어진다.
그래서 `briefing.py` 시작 때와 `charts.py`의 data/ 커밋 직전에 원격 모든 브랜치의 data/를 날짜 기준 합집합으로 합친다
(같은 날짜는 현재 작업 폴더 → 기본 브랜치 → 최근 커밋 브랜치 순으로 먼저 있는 줄을 그대로 쓴다).

쌓인 브랜치 정리는 대화형 세션에서:

```
python cleanup_data.py --dry-run    # 합친 결과와 지울 브랜치 목록만 보기
python cleanup_data.py              # 합쳐서 기본 브랜치에 커밋·푸시 → 목록 확인 → y 입력 시 삭제
python cleanup_data.py --no-delete  # 합치기·커밋·푸시까지만
```

지우는 브랜치는 claude/*이면서, 기본 브랜치와 갈라진 뒤 바뀐 파일이 data/뿐이고, 그 data/ 행이 합친 기본 브랜치에 모두 있는 것만이다.
`main`·`master`는 어떤 경우에도 지우지 않는다. 예전 기본 브랜치 `claude/bold-lamport-70e83u`는 모든 커밋이 원격 main 이력에 있고 data/ 행도 (합치기 전) 원격 main에 모두 있을 때만 지운다.
지금 체크아웃한 브랜치, 코드·문서 변경이 있는 브랜치, 공통 이력이 없는 브랜치는 이유와 함께 남긴다. 기본 브랜치 푸시가 실패하면 아무것도 지우지 않는다.
