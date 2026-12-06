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
