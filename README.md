# inha_pwr_sys_modeling

인하대 **전력시스템 모델링** 과제 저장소. 동기발전기 1기 무한모선(SMIB, Single-Machine
Infinite-Bus) 시스템의 시간영역 동적 시뮬레이터 두 개를 Flask 웹앱으로 구현했다.
두 앱 모두 상세 standard model(전기 6상태 + 기계 2상태)을 4차 Runge-Kutta 로 적분한다.

## 구성

| 프로젝트 | 포트 | 성격 |
|----------|------|------|
| [`Pwr_Sys_Simul`](Pwr_Sys_Simul/) | 9001 | 과도안정도(Transient Stability) 시뮬레이터. 블록다이어그램 시각화, 시나리오 프리셋 9종, 선택형 AVR(여자기) 포함 |
| [`Synchronous_Gen_Simul`](Synchronous_Gen_Simul/) | 9002 | `시뮬레이션코드.txt`(MATLAB) 를 그 코드만 근거로 1:1 포팅한 레퍼런스 구현 |

두 앱은 포트가 달라 동시에 실행할 수 있다. 각 프로젝트의 모델 수식·검증 내용·사용법은
해당 폴더의 `README.md` 를 참고한다.

- 세부 문서: [Pwr_Sys_Simul/README.md](Pwr_Sys_Simul/README.md) · [Synchronous_Gen_Simul/README.md](Synchronous_Gen_Simul/README.md)

## 실행

Python 3.8 이상이 필요하다 (검증 환경: 3.13.2). 각 프로젝트는 독립적으로 실행한다.

```bash
# 과도안정도 시뮬레이터
cd Pwr_Sys_Simul
pip install -r requirements.txt
python app.py                     # -> http://127.0.0.1:9001

# MATLAB 포팅 시뮬레이터
cd Synchronous_Gen_Simul
pip install -r requirements.txt
python app.py                     # -> http://127.0.0.1:9002
```

의존성은 `Flask>=3.0`, `numpy>=1.24` 두 개뿐이다 (numpy 1.x / 2.x 모두 호환).
프런트엔드는 Chart.js 4.4.1 을 CDN 으로 불러오므로 최초 실행 시 인터넷 연결이 필요하다.

## 공통 사항

- **모델**: 상태변수 8개 — 전기(자속쇄교) `psi_d, psi_q, psi_fd, psi_1d, psi_1q, psi_2q`
  + 기계(스윙) `omega_r, delta`. 적분 스텝 `Ts = 1/60/64 s` (60 Hz 한 주기를 64분할).
- **네트워크**: PreFault(2회선 Z/2) → Fault(1/a 지점 지락) → PostFault(1회선) 3단계 전환.
- **UI**: 라이트(화이트) 테마. 색상은 각 `static/style.css` 상단의 `:root` CSS 커스텀
  프로퍼티에 모여 있어 그 변수만 고치면 테마 전체가 바뀐다. 화면 폭 1000px 이하에서 1열로 재배치.
- **API**: `POST /api/simulate` 에 파라미터 JSON 을 보내면 시계열 JSON 이 돌아온다.
  전송량 제한을 위해 결과는 최대 2000점으로 균등 솎음되며, 발산 시 조기 종료 후
  `diverged` 플래그와 함께 '불안정' 으로 표시된다.

## 알려진 이슈 / 보정

두 구현 모두 원본 MATLAB 코드의 **로터각 단위 규약 충돌**을 보정했다. 원본은
`Delta_base = 2*pi` 로 δ를 회전수 단위로 저장하지만, 네트워크식 `exp(j(π/2−δ))` 와
출력 `Delta*180/pi` 는 δ를 라디안으로 가정한다. 이 충돌 때문에 정상상태가 발산하므로
라디안 규약(`Delta_base = 1`)으로 통일했다. 자세한 내용은 각 프로젝트 README 의 검증 절 참고.
