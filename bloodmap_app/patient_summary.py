"""Display-only summary using the existing reference interpretation."""

def summarize(labs, raw, names, status_fn):
    groups = {'범위 내': [], '확인 필요': [], '판정 보류': [], '미입력': []}
    for name in dict.fromkeys(names):
        value = labs.get(name)
        if value is None or value == '':
            group = '판정 보류' if raw.get(name) is not None and str(raw.get(name)).strip() else '미입력'
        else:
            status = status_fn(name, value)
            if status.startswith('간이 범위 내'):
                group = '범위 내'
            elif status.startswith(('⬇️', '⬆️', '낮을 가능성')):
                group = '확인 필요'
            else:
                group = '판정 보류'
        groups[group].append(name)
    return groups


def render(st, groups, severity):
    st.markdown('### 검사 결과 한눈에 보기')
    if severity >= 2:
        st.error('응급 평가가 필요합니다. 아래 참고범위 요약으로 응급 경보를 낮추지 마세요.')
    cols = st.columns(4)
    for col, (label, names) in zip(cols, groups.items()):
        col.metric(label, len(names))
        if names:
            col.caption(', '.join(names))
    st.caption('일반 혈액검사 간이 기준 요약입니다. 범위 내는 건강 또는 안전을 보장하지 않습니다. 특수검사와 응급 판정은 별도 확인하세요.')
