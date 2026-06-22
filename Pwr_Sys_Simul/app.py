# -*- coding: utf-8 -*-
"""
동기발전기 1기 무한모선 과도안정도 동적 시뮬레이션 - Flask 웹앱
================================================================
실행:  python app.py   ->  http://127.0.0.1:5000
"""
from flask import Flask, render_template, request, jsonify
from simulation import run_simulation, default_params
import math

app = Flask(__name__)

# 클라이언트에서 받을 수 있는 파라미터와 형변환
NUMERIC_KEYS = {
    'Ra', 'Ll', 'Lad', 'R1d', 'L1d', 'Rfd', 'Lfd', 'Laq', 'L1q', 'R1q',
    'L2q', 'R2q', 'H', 'KD', 'Rt1', 'Xt1', 'Rt2', 'Xt2',
    'Pg', 'Qg', 'Et', 'Beta_deg', 'sec', 'fault_start', 'fault_cycles', 'a',
    'tm_step_pct', 'efd_step_pct', 'KA', 'TA', 'Efd_max', 'Efd_min', 'sample',
}
BOOL_KEYS = {'fault_on', 'exciter_on'}


def _decimate(series, max_points=2000):
    """그래프 전송량 제한을 위한 균등 솎음."""
    n = len(series['t'])
    if n <= max_points:
        return series
    step = math.ceil(n / max_points)
    return {k: v[::step] for k, v in series.items()}


@app.route('/')
def index():
    return render_template('index.html', defaults=default_params())


@app.route('/api/defaults')
def api_defaults():
    return jsonify(default_params())


@app.route('/api/simulate', methods=['POST'])
def api_simulate():
    data = request.get_json(force=True) or {}
    p = default_params()
    for k in NUMERIC_KEYS:
        if k in data and data[k] not in (None, ''):
            try:
                p[k] = float(data[k])
            except (TypeError, ValueError):
                pass
    for k in BOOL_KEYS:
        if k in data:
            p[k] = bool(data[k])

    # 안전한 범위 가드 (수치 발산/과도한 계산 방지)
    p['H'] = max(0.05, min(p['H'], 200.0))
    p['sec'] = max(1.0, min(p['sec'], 30.0))
    p['a'] = max(1.001, min(p['a'], 50.0))
    p['fault_cycles'] = max(1, min(p['fault_cycles'], 1800))

    try:
        res = run_simulation(p)
    except Exception as e:  # 수치/입력 오류를 클라이언트에 전달
        return jsonify({'ok': False, 'error': str(e)}), 400

    res['series'] = _decimate(res['series'])
    res['ok'] = True
    res['params'] = p
    return jsonify(res)


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=9001)
