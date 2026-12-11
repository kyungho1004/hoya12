"""Shared scalar validation. Provisional software rules, not clinical reference ranges."""
def validate_labs(labs):
    from emergency_engine import number
    clean, errors = {}, []
    for key, raw in (labs or {}).items():
        n = number(raw)
        if raw is not None and str(raw).strip() and n is None:
            errors.append(f'{key} 입력 오류: 음수 또는 숫자 형식 오류 — 임상 판정 제외')
        # Narrow, provisional gross unit/decimal error screen. Never exclude K 12.
        if key == 'K' and n is not None and n > 30:
            errors.append(f'K {n:g} mmol/L 입력 타당성 확인: 소수점·단위·검체 즉시 확인 및 치료팀 연락; 실제 중증 이상 가능성을 배제하지 않으며 증상/ECG 이상 시 응급 평가 지연 금지. 해당 수치 기반 정량 판정 보류.')
            n = None
        clean[key] = n
    return clean, errors


def normalize_crp(raw, unit):
    from emergency_engine import number
    if raw is None or not str(raw).strip(): return None, None
    n = number(raw)
    if n is None: return None, 'CRP 숫자 형식 확인 필요'
    if unit not in ('mg/L', 'mg/dL'):
        return None, 'CRP 단위 미확인 — 정상/상승 판정 보류; 원본 확인'
    n = number(n * (10 if unit == 'mg/dL' else 1))
    return (n, None) if n is not None else (None, 'CRP 환산 범위 오류 — 원본 확인')


def calcium_normalize(raw, unit, *, analyte):
    """Explicit units only; canonical Ca mg/dL, iCa mmol/L. No inference."""
    from decimal import Decimal
    from emergency_engine import number
    if analyte not in ('Ca', 'iCa'):
        raise ValueError('unknown calcium analyte')
    result = {'raw': raw, 'unit': unit, 'value': None, 'status': 'MISSING'}
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return result
    n = number(raw)
    if n is None:
        result['status'] = 'INVALID'
        return result
    if unit not in ('mg/dL', 'mmol/L', 'mEq/L'):
        result['status'] = 'HOLD_UNIT'
        return result
    d = Decimal(str(n))
    factor = Decimal('4.0078')
    if unit == 'mEq/L':
        d /= 2
        unit = 'mmol/L'
    if analyte == 'Ca' and unit == 'mmol/L': d *= factor
    if analyte == 'iCa' and unit == 'mg/dL': d /= factor
    value = number(d)
    result.update(value=value, status='VALID' if value is not None else 'INVALID')
    return result


def calcium_pair_status(ca, ica, *, comparable=None):
    """Canonical units only. Unknown comparability is not confirmed contradiction."""
    from decimal import Decimal
    from emergency_engine import number
    ca, ica = number(ca), number(ica)
    if ca is None or ica is None: return 'MISSING'
    if comparable is False: return 'NOT_COMPARABLE'
    if Decimal(str(ica)) * Decimal('4.0078') > Decimal(str(ca)):
        return 'DISCORDANCE_CANDIDATE' if comparable is True else 'POSSIBLE_DISCORDANCE'
    return 'NO_EXCESS_DETECTED'
