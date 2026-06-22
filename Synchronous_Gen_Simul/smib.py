# -*- coding: utf-8 -*-
"""
One Infinite Bus Simulation  --  '시뮬레이션코드.txt'(MATLAB) 1:1 Python 포팅
============================================================================
원본 MATLAB 코드를 변수명/행렬/적분 절차까지 그대로 옮긴 것이다.
동기발전기 상세모델(전기 6상태 + 기계 2상태), 4차 Runge-Kutta.

  X  = [ Pi_d ; Pi_q ; Pi_fd ; Pi_1d ; Pi_1q ; Pi_2q ]   (자속쇄교, p.u.)
  U1 = [  Ed  ;  Eq  ;  Efd  ;   0   ;   0   ;   0   ]
  U2 = [  Id  ;  Iq  ;  Ifd  ;  I1d  ;  I1q  ;  I2q  ]    (= inv(C)*X)
  W  = [  Wr  ; Delta ]                                   (각속도 p.u., 로터각)

원본의 고장 트리거(if k==FaultTime ...)는 주석 처리되어 있어, 그대로 두면
status 가 PreFault 로 유지되는 'base case' 가 실행된다. 본 포팅에서는 원본의
Fault/PostFault 네트워크 수식과 FaultTime/FaultPeriod 변수를 이용해 고장을
옵션(fault_on)으로 인가할 수 있게 하였다(주석 해제와 동등).

[필수 보정] 원본은 Delta_base=2*pi 로 로터각을 회전수 단위로 저장하나,
네트워크식 exp(j*(pi/2-W2)) 와 출력 Delta*180/pi 는 라디안을 가정하여 단위가
충돌(정상상태 발산)한다. 라디안 규약(Delta_base=1)으로 통일하여 일치시켰다.
"""
import numpy as np


def default_params():
    """원본 txt 의 하드코딩 값."""
    return dict(
        # 발전기 파라미터 (Per Unit)
        Ra=0.001, Ll=0.10, Lad=1.7, R1d=0.15, L1d=0.15,
        Rfd=0.0005, Lfd=0.17, Laq=1.5, L1q=0.7, R1q=0.005,
        L2q=0.12, R2q=0.03, H=5.0,
        # 송전선 파라미터 (Per Unit)
        Rt1=0.05, Xt1=0.20, Rt2=0.05, Xt2=0.20,
        # 운전조건 (Per Unit)
        Pg=0.7, Qg=0.368, Et=1.05, Beta_deg=3.32,
        KD=5.0,
        # 시뮬레이션 시간
        sec=10.0,
        # 고장(원본 FaultTime=4s, FaultPeriod=35cycle, a=2)
        fault_on=False, FaultStart=4.0, FaultPeriod=35, a=2.0,
        # 원본 주석부의 외란(고장시 Tm, Efd 배율). 1.0이면 변화 없음.
        Tm_factor=1.0, Efd_factor=1.0,
    )


def run_simulation(p):
    # ---- 발전기 파라미터 ----
    Ra = p['Ra']; Ll = p['Ll']; Lad = p['Lad']
    R1d = p['R1d']; L1d = p['L1d']; Rfd = p['Rfd']; Lfd = p['Lfd']
    Laq = p['Laq']; L1q = p['L1q']; R1q = p['R1q']; L2q = p['L2q']; R2q = p['R2q']
    H = p['H']
    # ---- 송전선 ----
    Rt1 = p['Rt1']; Xt1 = p['Xt1']; Rt2 = p['Rt2']; Xt2 = p['Xt2']
    # ---- 운전조건 ----
    Pg = p['Pg']; Qg = p['Qg']; Et = p['Et']
    Beta = p['Beta_deg'] * np.pi / 180.0
    KD = p['KD']

    # ---- 파라미터 계산 ----
    Ld = Lad + Ll
    Lq = Laq + Ll
    Lffd = Lfd + Lad
    Lf1d = Lad
    L11d = L1d + Lad
    L11q = L1q + Laq
    L22q = L2q + Laq

    W_base = 120 * np.pi
    Wr = 1.0
    Xd = Ld; Xq = Lq; Xad = Lad; Xaq = Laq

    # ---- 상태방정식 행렬 (Electrical) : X' = A_red*X + D*U1 ----
    A = np.array([
        [0,           W_base*Wr, 0, 0, 0, 0],
        [-W_base*Wr,  0,         0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0]], float)
    B = np.array([
        [W_base*Ra, 0, 0, 0, 0, 0],
        [0, W_base*Ra, 0, 0, 0, 0],
        [0, 0, -W_base*Rfd, 0, 0, 0],
        [0, 0, 0, -W_base*R1d, 0, 0],
        [0, 0, 0, 0, -W_base*R1q, 0],
        [0, 0, 0, 0, 0, -W_base*R2q]], float)
    C = np.array([
        [-Ld,  0,   Lad,  Lad,  0,    0],
        [0,   -Lq,  0,    0,    Laq,  Laq],
        [-Lad, 0,   Lffd, Lf1d, 0,    0],
        [-Lad, 0,   Lf1d, L11d, 0,    0],
        [0,   -Laq, 0,    0,    L11q, Laq],
        [0,   -Laq, 0,    0,    Laq,  L22q]], float)
    D = np.array([
        [W_base, 0, 0, 0, 0, 0],
        [0, W_base, 0, 0, 0, 0],
        [0, 0, W_base, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0],
        [0, 0, 0, 0, 0, 0]], float)
    Cinv = np.linalg.inv(C)
    A_red = A + B @ Cinv

    # ---- 초기값 (steady-state) ----
    I1d = 0.0; I1q = 0.0; I2q = 0.0
    It = np.sqrt(Pg**2 + Qg**2) / Et
    Pf_angle = np.arccos(Pg / (Et * It))
    Delta_int1 = np.arctan((Xq*It*np.cos(Pf_angle) - Ra*It*np.sin(Pf_angle)) /
                           (Et + Ra*It*np.cos(Pf_angle) + Xq*It*np.sin(Pf_angle)))
    Delta_base = 1.0                       # (원본 2*pi -> 라디안 통일)
    Delta1 = (Delta_int1 + Beta) / Delta_base

    Ed = Et*np.sin(Delta_int1)
    Eq = Et*np.cos(Delta_int1)
    Id = It*np.sin(Delta_int1 + Pf_angle)
    Iq = It*np.cos(Delta_int1 + Pf_angle)

    Ifd = (Eq + Xd*Id + Ra*Iq) / Xad
    Efd = Rfd*Ifd
    Pi_d = -Ld*Id + Lad*Ifd
    Pi_q = -Lq*Iq
    Pi_fd = Lffd*Ifd - Lad*Id
    Pi_1d = Lf1d*Ifd - Lad*Id
    Pi_1q = -Laq*Iq
    Pi_2q = -Laq*Iq

    Te = Pi_d*Iq - Pi_q*Id
    Tm = Te                                # 정상상태 Tm=Te
    X = np.array([Pi_d, Pi_q, Pi_fd, Pi_1d, Pi_1q, Pi_2q], float)
    U1 = np.array([Ed, Eq, Efd, 0, 0, 0], float)

    # 초기치 검증 (계산치)
    P_cal = float(((Ed + 1j*Eq)*(Id - 1j*Iq)).real)
    Q_cal = float(((Ed + 1j*Eq)*(Id - 1j*Iq)).imag)
    Et_cal = float(np.sqrt(Ed**2 + Eq**2))

    # ---- Swing Equation (Mechanical) : W' = A_sw*W + U_sw ----
    A_sw = np.array([[-KD/(2*H), 0.0], [W_base, 0.0]])
    U_sw = np.array([(Tm - Te + KD)/(2*H), -W_base])
    W = np.array([Wr, Delta1], float)

    # ---- 시간/외란 변수 ----
    sec = p['sec']
    Ts = 1.0/60.0/64.0
    N = int(round(sec / Ts))
    q = 5
    FaultTime = round(p['FaultStart'] / Ts)
    FaultPeriod = p['FaultPeriod']
    FaultClearedTime = FaultTime + round(FaultPeriod * 1.0/60.0 / Ts)
    a = p['a']
    fault_on = bool(p['fault_on'])
    Tm_factor = p['Tm_factor']
    Efd_factor = p['Efd_factor']

    PreFault, Fault, PostFault = 1, 2, 3
    status = PreFault

    # ---- 샘플링 초기화 ----
    out = {k: [] for k in ['t', 'Delta', 'W', 'Te', 'Et', 'P', 'Q']}

    def sample(idx_t, Wv, Xv, U1v):
        U2v = Cinv @ Xv
        out['t'].append(idx_t)
        out['Delta'].append(float(Wv[1] * 180.0/np.pi))
        out['W'].append(float(Wv[0]))
        out['Te'].append(float(Xv[0]*U2v[1] - Xv[1]*U2v[0]))
        out['Et'].append(float(np.sqrt(U1v[0]**2 + U1v[1]**2)))
        out['P'].append(float(((U1v[0] + 1j*U1v[1])*(U2v[0] - 1j*U2v[1])).real))
        out['Q'].append(float(((U1v[0] + 1j*U1v[1])*(U2v[0] - 1j*U2v[1])).imag))

    sample(0.0, W, X, U1)
    events = {'fault_start': None, 'fault_clear': None}
    diverged = False

    # ---- Main procedure : RK4 1 step update ----
    for k in range(1, N + 1):
        # 전기 상태
        X_k1 = Ts*(A_red @ X + D @ U1)
        X_k2 = Ts*(A_red @ (X + X_k1/2) + D @ U1)
        X_k3 = Ts*(A_red @ (X + X_k2/2) + D @ U1)
        X_k4 = Ts*(A_red @ (X + X_k3) + D @ U1)
        X_up = X + (X_k1 + 2*X_k2 + 2*X_k3 + X_k4)/6.0

        # 기계 상태
        W_k1 = Ts*(A_sw @ W + U_sw)
        W_k2 = Ts*(A_sw @ (W + W_k1/2) + U_sw)
        W_k3 = Ts*(A_sw @ (W + W_k2/2) + U_sw)
        W_k4 = Ts*(A_sw @ (W + W_k3) + U_sw)
        W_up = W + (W_k1 + 2*W_k2 + 2*W_k3 + W_k4)/6.0

        U2 = Cinv @ X_up
        Idq = U2[0] + 1j*U2[1]
        I_DQ = Idq * np.exp(1j*(W[1] - np.pi/2))

        # 외란 종류/상태 결정 (원본 주석부와 동등)
        if fault_on and k == FaultTime:
            status = Fault
            events['fault_start'] = k*Ts
            Tm = Tm * Tm_factor
            Efd = Efd * Efd_factor
        if fault_on and k == FaultClearedTime:
            status = PostFault
            events['fault_clear'] = k*Ts

        # Network equation -> Edq, E_DQ
        Z = Rt1 + 1j*Xt1
        if status == PreFault:
            Edq = np.exp(1j*(np.pi/2 - W[1])) * ((I_DQ*(Rt1 + 1j*Xt1)/2) + 1)
        elif status == Fault:
            Edq = np.exp(1j*(np.pi/2 - W[1])) * \
                  ((I_DQ*((Rt1 + 1j*Xt1)*(Rt1 + 1j*Xt1)/a) + (Rt1 + 1j*Xt1)/a) /
                   ((Rt1 + 1j*Xt1)/a + (Rt1 + 1j*Xt1)))
        else:  # PostFault
            Edq = np.exp(1j*(np.pi/2 - W[1])) * ((I_DQ*(Rt1 + 1j*Xt1)) + 1)

        U1[0] = Edq.real
        U1[1] = Edq.imag
        U1[2] = Efd

        # Te, Omega, Delta 갱신
        Te = X[0]*U2[1] - X[1]*U2[0]
        U_sw = np.array([(Tm - Te + KD)/(2*H), -W_base])
        W = W_up
        X = X_up

        # A 갱신 (Wr 변화 반영) 후 A_red 재계산
        A[0, 1] = W_base*W[0]
        A[1, 0] = -W_base*W[0]
        A_red = A + B @ Cinv

        # 수치 발산 보호
        if not np.all(np.isfinite(X)) or abs(W[1]) > 200*np.pi:
            diverged = True
            if k % q != 0:
                sample(k*Ts, W, X, U1)
            break

        if k % q == 0:
            sample(k*Ts, W, X, U1)

    diag = dict(Delta_int1_deg=float(Delta_int1*180/np.pi),
                Delta0_deg=float(Delta1*180/np.pi),
                Ifd=float(Ifd), Efd0=float(Rfd*((Eq + Xd*Id + Ra*Iq)/Xad)),
                Te0=float(Pi_d*Iq - Pi_q*Id),
                P_cal=P_cal, Q_cal=Q_cal, Et_cal=Et_cal, diverged=bool(diverged))

    return {'series': out, 'diag': diag, 'events': events,
            'Ts': Ts, 'N': N, 'samples': len(out['t'])}


if __name__ == '__main__':
    import numpy as np
    print('=== base case ===')
    r = run_simulation(default_params())
    s = r['series']
    print('init P=%.4f Q=%.4f Et=%.4f Delta0=%.3f' %
          (r['diag']['P_cal'], r['diag']['Q_cal'], r['diag']['Et_cal'], r['diag']['Delta0_deg']))
    for kk in ['Delta', 'W', 'Te', 'Et', 'P', 'Q']:
        arr = np.array(s[kk])
        print(' %-6s init=%.4f final=%.4f min=%.4f max=%.4f' %
              (kk, arr[0], arr[-1], arr.min(), arr.max()))
    print('=== fault case ===')
    pf = default_params(); pf['fault_on'] = True
    rf = run_simulation(pf); df = np.array(rf['series']['Delta'])
    print(' fault events:', rf['events'], 'Delta max=%.1f final=%.1f' % (df.max(), df[-1]))
