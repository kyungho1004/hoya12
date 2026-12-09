"""Prescription review only; legacy automatic dosing remains disabled."""
import math

def review(weight, concentration, volume, previous_mg, elapsed, drug):
    vals=(weight,concentration,volume,previous_mg,elapsed)
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v) for v in vals) or min(weight,concentration,volume)<=0 or min(previous_mg,elapsed)<0: raise ValueError('Invalid input')
    if drug not in ('APAP','IBU'): raise ValueError('Unknown drug')
    mg=concentration*volume/5
    if not math.isfinite(mg): raise ValueError('Invalid dose')
    # Conservative screening ceilings, not prescribing recommendations.
    single, daily, interval, absolute, absolute_daily=(15,60,4,1000,3000) if drug=='APAP' else (10,30,6,400,1200)
    flags=[]
    if mg>min(single*weight,absolute): flags.append('1회 검토 상한 초과')
    if previous_mg+mg>min(daily*weight,absolute_daily): flags.append('최근 24시간 합계 검토 상한 초과')
    if elapsed<interval: flags.append('최소 간격 미충족')
    return mg,flags

def render_review(st,wkey,weight):
    with st.expander('처방 해열제 안전 검토 (자동 투약 지시 아님)'):
        st.caption('실측 체중과 의료진 처방을 사용하세요. 교차복용 및 자동 알림은 중지 유지. 모든 복합제의 동일 성분을 합산해야 합니다.')
        drug=st.selectbox('성분',['APAP','IBU'],key=wkey('guard_drug'))
        age=st.number_input('확인된 월령',0,215,0,key=wkey('guard_age'))
        c=st.number_input('제품 농도(mg/5mL)',0.0,1000.0,0.0,key=wkey('guard_c'))
        v=st.number_input('처방된 1회량(mL)',0.0,100.0,0.0,key=wkey('guard_v'))
        prev=st.number_input('직전 24시간 동일 성분 총량(mg)',0.0,100000.0,0.0,key=wkey('guard_prev'))
        elapsed=st.number_input('직전 동일 성분 투약 후 경과시간(h), 첫 투약이면 24',0.0,1000.0,0.0,key=wkey('guard_elapsed'))
        ok=st.checkbox('실측 체중·처방·전체 투약기록 확인, 항암/면역저하·탈수·간/신장질환·출혈·알레르기 등 금기 없음 확인',key=wkey('guard_ok'))
        if not ok or age<3 or (drug=='IBU' and age<6):
            st.warning('검토 보류: 연령 및 금기 확인 필요. 항암 중 발열은 즉시 치료팀 연락.')
        else:
            try:
                mg,flags=review(weight,c,v,prev,elapsed,drug)
                st.write(f'입력한 처방량 환산: {mg:.1f} mg')
                if flags: st.error(' / '.join(flags)+' — 투약 전 의료진 확인')
                else: st.info('입력값에서 설정된 검토 상한 초과 미검출. 투약 가능 판정이 아닙니다.')
            except ValueError: st.warning('입력값 확인 필요')


# P0: informational interval clock, independent of dose calculation.
from datetime import datetime, timedelta, timezone
KST = timezone(timedelta(hours=9))

def interval_end(drug, last, now, prescribed_hours=None):
    if drug not in ('APAP', 'IBU'):
        raise ValueError('Unknown drug')
    if last.tzinfo is None or now.tzinfo is None or last > now:
        raise ValueError('Invalid last dose time')
    minimum = 4 if drug == 'APAP' else 6
    if prescribed_hours is not None:
        if not math.isfinite(prescribed_hours) or prescribed_hours < minimum or prescribed_hours > 48:
            raise ValueError('Invalid prescribed interval')
        minimum = prescribed_hours
    return last + timedelta(hours=minimum)

def temperature_guidance(raw):
    from bloodmap_vital_p0 import number
    t = number(raw)
    if t is None or not 20 <= t <= 45:
        return '체온 미확인 또는 입력 오류: 재측정 후 판단. 자동 투약 금지.'
    if t < 35:
        return '저체온: 응급 평가 필요. 해열제 고려 대상 아님.'
    if t < 37.5:
        return '37.5℃ 미만: 체온만으로 해열제를 권장하지 않습니다. 측정 부위와 증상 확인.'
    return '37.5℃ 이상: 불편감과 처방에 따라 해열제 고려 가능. 자동 투약 권장 아님. 항암 중 발열은 치료팀 지침 우선; 응급 평가를 지연하지 마세요.'


def render_interval_reference(st):
    st.caption('37.5℃ 이상은 불편감 및 처방에 따라 해열제 고려 안내 기준이며, 투약 적응증이나 응급도 기준이 아닙니다.')
    st.markdown('**일반 소아 속방형 해열제 복용 간격**: 아세트아미노펜 4~6시간 / 이부프로펜 6~8시간')
    st.caption('제품 설명서·처방의 간격과 최대 횟수 우선. 생후 3개월 미만은 의료진 확인, 이부프로펜은 생후 6개월 미만 또는 탈수·신장질환·출혈 위험 시 임의 사용 금지. 동일 성분 중복 주의.')
    st.warning('항암치료 중 발열 또는 생후 3개월 미만에서 38℃ 이상이면 해열제로 기다리지 말고 즉시 의료진에게 연락하세요. 심한 호흡곤란·의식저하는 즉시 119.')

def render_interval_clock(st,wkey):
    render_interval_reference(st)
    with st.expander('마지막 복용 시각으로 최소 간격 확인 (선택)', expanded=False):
        drug=st.selectbox('복용한 성분', ['APAP','IBU'], format_func=lambda x: '아세트아미노펜' if x=='APAP' else '이부프로펜', key=wkey('interval_drug'))
        now=datetime.now(KST)
        day=st.date_input('마지막 복용 날짜 (한국시간)', value=None, max_value=now.date(), key=wkey('interval_day'))
        clock=st.text_input('마지막 복용 시각 (24시간제)', placeholder='예: 14:30', key=wkey('interval_clock'))
        prescribed=st.text_input('제품·처방에 명시된 최소 간격 (시간, 선택)', placeholder='예: 6', key=wkey('interval_prescribed'))
        if day is None or not clock.strip():
            st.caption('실제 복용 날짜와 시각을 입력하세요. 모르면 계산하지 않습니다.')
            return
        try:
            t=datetime.strptime(clock.strip(), '%H:%M').time()
            last=datetime.combine(day,t,tzinfo=KST)
            end=interval_end(drug,last,now,float(prescribed) if prescribed.strip() else None)
        except (ValueError, TypeError, OverflowError):
            st.warning('복용 시각 또는 처방 간격을 확인하세요. 미래 시각은 입력할 수 없습니다.')
            return
        st.write(f'최소 간격 경과 시각: **{end:%Y-%m-%d %H:%M} (KST)**')
        if now < end:
            st.warning('최소 간격이 아직 지나지 않았습니다.')
        else:
            st.info('시간 기준 최소 간격 경과. 복용 가능 판정은 아닙니다.')
        st.caption('입력한 성분의 시간만 계산합니다. 연령·금기·제품별 간격·최근 24시간 누적량·복용 횟수는 별도 확인하세요. 자동 투약 알림이나 교차복용 일정은 생성하지 않습니다.')
