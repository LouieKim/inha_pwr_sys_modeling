# -*- coding: utf-8 -*-
"""
동기발전기 1기 무한모선(SMIB) 과도안정도 동적 시뮬레이션 엔진
=================================================================
시뮬레이션코드.txt(MATLAB) 및 시뮬레이션자료.pdf의 "Standard model"을 Python으로 포팅.

블록다이어그램(Main Flow for Dynamic Simulation) 매핑
  - Synchronous Generator : 전기 상태방정식(6상태) X'=A_red X + D U1  ->  i_d, i_q
  - Conversion δ          : 기계(dq) <-> 네트워크(DQ) 좌표변환  exp(±j(δ-π/2))
  - Network               : 송전선/무한모선, Fault 인가 지점 (PreFault/Fault/PostFault)
  - Excitation System     : E_t -> E_FD (AVR, 옵션)
  - conversion            : E_FD -> e_fd (계자 단위변환)

상태변수
  전기(자속쇄교, p.u.) : X = [psi_d, psi_q, psi_fd, psi_1d, psi_1q, psi_2q]
  기계(스윙)           : W = [omega_r(p.u.), delta(rad)]
수치적분 : 4차 Runge-Kutta, Ts = 1/60/64 s (한 주기 64분할)

검증 중 발견·수정한 이슈:
  원본 txt 는 Delta_base=2*pi 로 δ를 회전수 단위로 저장하나, 네트워크 식
  exp(j(pi/2-δ)) 및 출력 Delta*180/pi 는 δ를 라디안으로 가정한다. 두 규약이
  충돌하여 정상상태가 발산한다. 라디안 규약(Delta_base=1)으로 통일하면 정상상태가
  완전히 평탄(δ=36.81°, P=0.7, Q=0.368, Et=1.05)해져 PDF Base Case와 일치한다.
"""
import numpy as np

W_BASE = 120 * np.pi          # 각속도 base (rad/s), 60Hz
TS = 1.0 / 60.0 / 64.0        # 적분 스텝 (한 주기 64분할)
PRE, FAULT, POST = 1, 2, 3    # 외란 상태


def default_params():
    """시뮬레이션자료.pdf Example 기준 파라미터 (모두 p.u.)"""
    return dict(
        Ra=0.001, Ll=0.10, Lad=1.7, R1d=0.15, L1d=0.15,
        Rfd=0.0005, Lfd=0.17, Laq=1.5, L1q=0.7, R1q=0.005,
        L2q=0.12, R2q=0.03, H=5.0, KD=5.0,
        Rt1=0.05, Xt1=0.20, Rt2=0.05, Xt2=0.20,
        Pg=0.7, Qg=0.368, Et=1.05, Beta_deg=3.32,
        sec=10.0,
        fault_on=True, fault_start=4.0, fault_cycles=35, a=2.0,
        tm_step_pct=0.0, efd_step_pct=0.0,
        # 여자시스템(AVR). Efd_max/Efd_min 은 계자 동작점 Efd0 대비 천장/바닥 배수.
        exciter_on=False, KA=50.0, TA=0.05, Efd_max=2.0, Efd_min=0.0,
        sample=5,
    )


def run_simulation(p):
    """동적 시뮬레이션 실행. p: dict. 반환: 시계열 + 초기치 진단."""
    Ra, Ll, Lad = p['Ra'], p['Ll'], p['Lad']
    R1d, L1d, Rfd, Lfd = p['R1d'], p['L1d'], p['Rfd'], p['Lfd']
    Laq, L1q, R1q, L2q, R2q = p['Laq'], p['L1q'], p['R1q'], p['L2q'], p['R2q']
    H, KD = p['H'], p['KD']
    Rt1, Xt1 = p['Rt1'], p['Xt1']
    Pg, Qg, Et = p['Pg'], p['Qg'], p['Et']
    Beta = p['Beta_deg'] * np.pi / 180.0

    # 인덕턴스 합성
    Ld = Lad + Ll; Lq = Laq + Ll
    Lffd = Lfd + Lad; Lf1d = Lad
    L11d = L1d + Lad; L11q = L1q + Laq; L22q = L2q + Laq
    Xd, Xq, Xad = Ld, Lq, Lad

    # 상태방정식 행렬 (전기)
    B = np.diag([W_BASE*Ra, W_BASE*Ra, -W_BASE*Rfd,
                 -W_BASE*R1d, -W_BASE*R1q, -W_BASE*R2q])
    C = np.array([
        [-Ld,  0,   Lad,  Lad,  0,    0],
        [0,   -Lq,  0,    0,    Laq,  Laq],
        [-Lad, 0,   Lffd, Lf1d, 0,    0],
        [-Lad, 0,   Lf1d, L11d, 0,    0],
        [0,   -Laq, 0,    0,    L11q, Laq],
        [0,   -Laq, 0,    0,    Laq,  L22q]], float)
    D = np.zeros((6, 6)); D[0, 0] = W_BASE; D[1, 1] = W_BASE; D[2, 2] = W_BASE
    Cinv = np.linalg.inv(C)

    def A_of(w1):
        A = np.zeros((6, 6)); A[0, 1] = W_BASE*w1; A[1, 0] = -W_BASE*w1
        return A

    # 초기치 (Power-flow 기반 steady state)
    It = np.sqrt(Pg**2 + Qg**2) / Et
    Pf = np.arccos(Pg / (Et*It))
    Delta_int = np.arctan((Xq*It*np.cos(Pf) - Ra*It*np.sin(Pf)) /
                          (Et + Ra*It*np.cos(Pf) + Xq*It*np.sin(Pf)))
    delta0 = Delta_int + Beta
    Ed = Et*np.sin(Delta_int); Eq = Et*np.cos(Delta_int)
    Id = It*np.sin(Delta_int + Pf); Iq = It*np.cos(Delta_int + Pf)
    Ifd = (Eq + Xd*Id + Ra*Iq) / Xad
    Efd0 = Rfd * Ifd
    psi_d = -Ld*Id + Lad*Ifd; psi_q = -Lq*Iq
    psi_fd = Lffd*Ifd - Lad*Id; psi_1d = Lf1d*Ifd - Lad*Id
    psi_1q = -Laq*Iq; psi_2q = -Laq*Iq
    Te = psi_d*Iq - psi_q*Id
    Tm0 = Te

    diag = dict(
        delta0_deg=float(delta0*180/np.pi), Delta_int_deg=float(Delta_int*180/np.pi),
        Ifd=float(Ifd), Efd0=float(Efd0), Te0=float(Te),
        P_cal=float(((Ed+1j*Eq)*(Id-1j*Iq)).real),
        Q_cal=float(((Ed+1j*Eq)*(Id-1j*Iq)).imag),
        Et_cal=float(np.sqrt(Ed**2+Eq**2)),
    )

    X = np.array([psi_d, psi_q, psi_fd, psi_1d, psi_1q, psi_2q], float)
    U1 = np.array([Ed, Eq, Efd0, 0, 0, 0], float)
    W = np.array([1.0, delta0], float)
    Efd = Efd0; Tm = Tm0

    sec = p['sec']; N = int(round(sec / TS)); q = max(1, int(p['sample']))
    fault_on = bool(p['fault_on'])
    Ft = round(p['fault_start'] / TS)
    Fclr = Ft + round(p['fault_cycles'] * (1.0/60.0) / TS)
    a = p['a']
    tm_step = p['tm_step_pct'] / 100.0
    efd_step = p['efd_step_pct'] / 100.0
    exciter_on = bool(p.get('exciter_on', False))
    KA, TA = p['KA'], p['TA']
    Efd_max, Efd_min = p['Efd_max'], p['Efd_min']
    Z1 = Rt1 + 1j*Xt1

    status = PRE
    A_red = A_of(W[0]) + B @ Cinv
    out = {k: [] for k in ['t', 'delta', 'omega', 'Te', 'Et', 'P', 'Q', 'Efd']}
    events = {'fault_start': None, 'fault_clear': None}
    diverged = False

    def sample_now(k, W, X, U1):
        U2 = Cinv @ X
        out['t'].append(k * TS)
        out['delta'].append(float(W[1] * 180/np.pi))
        out['omega'].append(float(W[0]))
        out['Te'].append(float(X[0]*U2[1] - X[1]*U2[0]))
        out['Et'].append(float(np.sqrt(U1[0]**2 + U1[1]**2)))
        out['P'].append(float(((U1[0]+1j*U1[1])*(U2[0]-1j*U2[1])).real))
        out['Q'].append(float(((U1[0]+1j*U1[1])*(U2[0]-1j*U2[1])).imag))
        out['Efd'].append(float(U1[2]))

    sample_now(0, W, X, U1)

    for k in range(1, N + 1):
        # 전기 상태 RK4
        k1 = TS*(A_red @ X + D @ U1)
        k2 = TS*(A_red @ (X + k1/2) + D @ U1)
        k3 = TS*(A_red @ (X + k2/2) + D @ U1)
        k4 = TS*(A_red @ (X + k3) + D @ U1)
        X_up = X + (k1 + 2*k2 + 2*k3 + k4) / 6.0

        # 기계(스윙) RK4
        A_sw = np.array([[-KD/(2*H), 0.0], [W_BASE, 0.0]])
        U_sw = np.array([(Tm - Te + KD) / (2*H), -W_BASE])
        w1 = TS*(A_sw @ W + U_sw)
        w2 = TS*(A_sw @ (W + w1/2) + U_sw)
        w3 = TS*(A_sw @ (W + w2/2) + U_sw)
        w4 = TS*(A_sw @ (W + w3) + U_sw)
        W_up = W + (w1 + 2*w2 + 2*w3 + w4) / 6.0

        # 좌표변환 δ : 기계(dq) -> 네트워크(DQ)
        U2 = Cinv @ X_up
        Idq = U2[0] + 1j*U2[1]
        I_DQ = Idq * np.exp(1j*(W[1] - np.pi/2))

        # 외란 스케줄링
        if fault_on and k == Ft:
            status = FAULT; events['fault_start'] = k * TS
            if tm_step: Tm = Tm0 * (1.0 + tm_step)
            if efd_step: Efd = Efd0 * (1.0 + efd_step)
        if fault_on and k == Fclr:
            status = POST; events['fault_clear'] = k * TS

        # 네트워크 방정식 : I_DQ -> e_D,e_Q -> 좌표역변환 -> e_d,e_q
        if status == PRE:                 # 2회선 병렬 Z/2, 무한모선 1∠0
            Edq = np.exp(1j*(np.pi/2 - W[1])) * ((I_DQ * Z1/2) + 1)
        elif status == FAULT:             # 1/a 지점 지락 (a 클수록 발전기측=가혹)
            Edq = np.exp(1j*(np.pi/2 - W[1])) * \
                  ((I_DQ*(Z1*Z1/a) + (Z1/a)) / ((Z1/a) + Z1))
        else:                             # POST : 고장회선 차단 -> 1회선
            Edq = np.exp(1j*(np.pi/2 - W[1])) * ((I_DQ * Z1) + 1)
        U1[0] = Edq.real; U1[1] = Edq.imag

        # 여자시스템(AVR) : E_t -> E_FD -> conversion -> e_fd
        # 계자전압 e_fd=Rfd*ifd 스케일(Efd0~6e-4)에 맞춰 동작점 기준 비례제어.
        # Rfd≈0 이라 적분형은 발산하므로 [Efd_min,Efd_max]*Efd0 밴드로 제한(anti-windup).
        if exciter_on:
            Et_now = np.sqrt(U1[0]**2 + U1[1]**2)
            Vref = Et
            Efd_cmd = Efd0 * (1.0 + KA * (Vref - Et_now))
            ceil_ = Efd_max * abs(Efd0); floor_ = Efd_min * abs(Efd0)
            Efd_cmd = min(max(Efd_cmd, floor_), ceil_)
            Efd = Efd + (Efd_cmd - Efd) * min(1.0, TS / TA)
            Efd = min(max(Efd, floor_), ceil_)
        U1[2] = Efd

        # Te, 상태 갱신
        Te = X[0]*U2[1] - X[1]*U2[0]
        W = W_up; X = X_up
        A_red = A_of(W[0]) + B @ Cinv

        # 수치 안전장치 : 발산(NaN/Inf 또는 과대) 시 깔끔히 중단
        if not np.all(np.isfinite(X)) or abs(W[1]) > 200*np.pi:
            diverged = True
            if k % q != 0:
                sample_now(k, W, X, U1)
            break

        if k % q == 0:
            sample_now(k, W, X, U1)

    # 안정도 판정(휴리스틱)
    d = np.array(out['delta'])
    half = len(d) // 2
    finite = np.all(np.isfinite(d))
    stable = bool((not diverged) and finite and d.max() < 360 and abs(d[-1]) < 200 and
                  (np.ptp(d[half:]) <= np.ptp(d[:half]) + 5))
    diag['stable'] = stable
    diag['diverged'] = bool(diverged)

    return {'series': out, 'diag': diag, 'events': events,
            'Ts': TS, 'N': N, 'samples': len(out['t'])}


if __name__ == '__main__':
    r = run_simulation(default_params())
    print('diag:', {k: (round(v, 4) if isinstance(v, float) else v)
                    for k, v in r['diag'].items()})
    print('samples:', r['samples'], 'events:', r['events'])
