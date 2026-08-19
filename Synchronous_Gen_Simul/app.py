# -*- coding: utf-8 -*-
"""
One Infinite Bus Simulation - Flask 웹앱
'시뮬레이션코드.txt' 1:1 포팅 엔진(smib.py)을 인터랙티브하게 실행한다.
실행:  python app.py  ->  http://127.0.0.1:9002
"""
import math
from flask import Flask, render_template, request, jsonify
from smib import run_simulation, default_params

app = Flask(__name__)

NUMERIC = {'Ra', 'Ll', 'Lad', 'R1d', 'L1d', 'Rfd', 'Lfd', 'Laq', 'L1q', 'R1q',
           'L2q', 'R2q', 'H', 'Rt1', 'Xt1', 'Rt2', 'Xt2', 'Pg', 'Qg', 'Et',
           'Beta_deg', 'KD', 'sec', 'FaultStart', 'FaultPeriod', 'a',
           'Tm_factor', 'Efd_factor'}
BOOL = {'fault_on'}


def decimate(series, maxpts=2000):
    n = len(series['t'])
    if n <= maxpts:
        return series
    step = math.ceil(n / maxpts)
    return {k: v[::step] for k, v in series.items()}


@app.route('/')
def index():
    return render_template('index.html', defaults=default_params())


@app.route('/api/simulate', methods=['POST'])
def simulate():
    data = request.get_json(force=True) or {}
    p = default_params()
    for k in NUMERIC:
        if k in data and data[k] not in (None, ''):
            try:
                p[k] = float(data[k])
            except (TypeError, ValueError):
                pass
    for k in BOOL:
        if k in data:
            p[k] = bool(data[k])

    # 안전 범위
    p['H'] = max(0.05, min(p['H'], 200.0))
    p['sec'] = max(1.0, min(p['sec'], 30.0))
    p['a'] = max(1.001, min(p['a'], 50.0))
    p['FaultPeriod'] = max(1, min(p['FaultPeriod'], 1800))

    try:
        res = run_simulation(p)
    except Exception as e:
        return jsonify({'ok': False, 'error': str(e)}), 400

    res['series'] = decimate(res['series'])
    res['ok'] = True
    return jsonify(res)


if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=9002)
