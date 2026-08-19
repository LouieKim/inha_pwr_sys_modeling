# One Infinite Bus Simulation — Flask 웹앱

`시뮬레이션코드.txt`(MATLAB)를 **그 코드만 근거로** Python/Flask 로 1:1 포팅한 인터랙티브 시뮬레이터.
동기발전기 1기 무한모선(SMIB) 상세모델의 시간영역 응답을 파라미터를 바꿔가며 계산한다.

## 모델
- 상태변수: 전기 6개 `[Pi_d, Pi_q, Pi_fd, Pi_1d, Pi_1q, Pi_2q]` + 기계 2개 `[Wr, Delta]`
- 상태방정식: `X' = A_red·X + D·U1` (`A_red=A+B·C⁻¹`, `U2=C⁻¹·X`), 스윙 `W' = A_sw·W + U_sw`
- 적분: 4차 Runge-Kutta, `Ts = 1/60/64 s`
- 네트워크: PreFault(2회선 Z/2) / Fault(1/a 지점 지락) / PostFault(1회선) — 원본 수식 그대로
- 출력: `Delta, W, Te, Et, P, Q` 6개 시계열

원본 txt 변수명·행렬·RK4 절차를 그대로 옮겼다. 원본의 고장 트리거(`if k==FaultTime ...`)는
주석 처리되어 있어, 본 앱에서는 동일한 Fault/PostFault 수식과 FaultTime/FaultPeriod 를
**고장 인가 옵션**으로 노출하였다(주석 해제와 동등).

## 파일
```
Synchronous_Gen_Simul/
├── app.py            # Flask 서버 / /api/simulate (포트 9002)
├── smib.py           # 시뮬레이션코드.txt 1:1 포팅 엔진
├── templates/
│   └── index.html    # 파라미터 UI + 그래프
├── static/
│   ├── app.js        # fetch, Chart.js 렌더링, 안정도 판정
│   └── style.css     # 라이트(화이트) 테마 스타일
├── requirements.txt
└── README.md
```

## 실행
```bash
cd Synchronous_Gen_Simul
pip install -r requirements.txt
python app.py
```
브라우저에서 **http://127.0.0.1:9002** 접속. (`app.py` 는 `port=9002`, `host=0.0.0.0` 으로 기동한다.)

> Chart.js 4.4.1 은 CDN 에서 로드하므로 최초 실행 시 인터넷 연결이 필요하다.
> 과도안정도 시나리오 프리셋과 블록다이어그램이 필요하면 함께 들어 있는
> `Pwr_Sys_Simul` (포트 9001) 을 사용한다. 두 앱은 포트가 달라 동시에 띄울 수 있다.

### REST 엔드포인트
| 메서드 | 경로 | 설명 |
|--------|------|------|
| `GET` | `/` | 시뮬레이터 페이지 |
| `POST` | `/api/simulate` | 파라미터 JSON → 시계열 결과 JSON |

응답 시계열은 서버에서 최대 2000점으로 균등 솎음(`decimate`)하여 전송하며,
`H∈[0.05,200]`, `sec∈[1,30]`, `a∈[1.001,50]`, `FaultPeriod∈[1,1800]` 로 클램프된다.

## 사용법
좌측에서 발전기·송전선·운전조건 파라미터와 고장(발생시각·지속 cycle·위치 a·Tm/Efd 배율)을
수정 후 **실행**. 6개 그래프가 갱신되고, 상단에 안정/불안정 판정과 초기치 검증값이 표시된다.
- 고장 위치 `a`: 선로를 a로 보고 1/a 지점 지락 (a=2: 중앙, a 클수록 발전기측=가혹)
- Tm/Efd 배율: 고장 시점에 적용되는 외란(원본 주석부 `Tm*1.8`, `Efd*1.5` 대응, 1.0=변화없음)

## 화면 구성 (UI)

**라이트(화이트) 테마**이며, 색상은 `static/style.css` 상단의 CSS 커스텀 프로퍼티(`:root`)에
모두 모여 있다 — `--bg #f2f5f9`, `--panel #ffffff`, `--line #d6dee8`,
`--txt #17222e`, `--muted #5c6b7a`, `--accent #1668c4`. 테마 변경 시 이 변수만 고치면 된다.

- 좌측 파라미터 패널(발전기 14개 / 송전선·운전조건 9개 / 고장 5개), 우측 6개 그래프.
- 그래프 계열색은 `static/app.js` 의 `COLORS` 에 정의 — 흰 배경 대비를 위해 어두운 채도를 쓴다
  (Delta `#1f6fd0`, W `#0f8a4d`, Te `#c07000`, Et `#c53b78`, P `#6144c4`, Q `#0b8b93`).
- 상단 우측 배지가 대기 / 계산 중 / 안정 / 불안정 상태를 표시한다.
- 화면 폭 1000px 이하에서는 1열로 재배치된다.

## 검증
- 초기치 역산이 입력과 일치: `P=0.700, Q=0.368, Et=1.050, δ₀=36.81°`
- 고장 미인가 시 모든 변수 정상상태 수렴(완전 평탄)
- 35cycle 고장 시 δ가 진동 후 감쇠(안정), 장시간 고장/큰 Tm 외란 시 동기탈조(발산)
- 임의 입력에서 발산 시 NaN 전파 없이 조기 종료 후 '불안정' 표시

### 원본 대비 유일한 보정
원본은 `Delta_base=2*pi` 로 로터각을 회전수 단위로 저장하지만, 네트워크식
`exp(j(π/2−δ))` 및 출력 `Delta*180/pi` 는 라디안을 가정하여 단위가 충돌(정상상태 발산)한다.
라디안 규약(`Delta_base=1`)으로 통일하여 정상상태가 평탄해지도록 한 것 외에는 원본 그대로다.
