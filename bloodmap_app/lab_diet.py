# -*- coding: utf-8 -*-
from typing import Dict, List

def lab_diet_guides(labs: Dict, heme_flag: bool = False) -> List[str]:
    """
    피수치 기반 식이가이드(예시)
    labs: {'Alb':3.1, 'K':3.2, ...}
    heme_flag: 혈액암 카테고리 여부(철분+비타민C 경고)
    """
    # Evidence review: 2026-12-05. Pediatric CPG (2025), DOI: 10.1016/j.eclinm.2025.103093.
    # NCI: https://www.cancer.gov/about-cancer/treatment/side-effects/nutrition
    # NMDP: https://www.nmdp.org/patients/transplant-support/life-after-transplant/physical-recovery/food-safety
    # Local hospital restrictions take precedence; this is not a prescription.
    L: List[str] = []

    def add(title, foods, caution=None):
        if foods:
            L.append(f"{title} → 권장 예시: {', '.join(foods)}")
        if caution:
            L.append(f"주의: {caution}")

    Alb = labs.get("Alb"); K = labs.get("K"); Hb = labs.get("Hb"); Na = labs.get("Na"); Ca = labs.get("Ca")
    Glu = labs.get("Glu"); AST=labs.get("AST"); ALT=labs.get("ALT"); Cr=labs.get("Cr"); BUN=labs.get("BUN")
    UA=labs.get("UA"); CRP=labs.get("CRP"); ANC=labs.get("ANC"); PLT=labs.get("PLT")

    renal = (Cr is not None and Cr > 1.2) or (BUN is not None and BUN > 20)
    low_na = Na is not None and Na < 135
    high_k = K is not None and K > 5.0
    low_k = K is not None and K < 3.5
    neutropenia = ANC is not None and ANC < 500
    # These are legacy screening triggers, not diagnostic or age-specific cutoffs.
    if Alb is not None and Alb < 3.5:
        add("알부민 낮음", ["달걀","연두부","흰살 생선","닭가슴살","귀리죽"], caution="알부민 저하는 염증 등 다른 원인도 있으므로 단백질 보충만으로 해결되지 않을 수 있습니다.")
    if low_k:
        if renal:
            L.append("칼륨 낮음과 신장 수치 상승이 함께 있습니다. 칼륨 식품·보충제 증량 전 의료진에게 확인하세요.")
        else:
            add("칼륨 낮음", ["바나나","감자","호박죽","고구마","오렌지"], caution="음식만으로 교정하지 말고 의료진의 안내를 따르세요.")
    if Hb is not None and Hb < 10:
        add("Hb 낮음(빈혈)", ["소고기","시금치","두부","달걀 노른자","렌틸콩"],
            caution="빈혈이 반드시 철분 부족을 뜻하지 않습니다. 철분제나 고용량 비타민C는 의료진과 상의하세요.")
        if heme_flag:
            L.append("⚠️ 혈액암 환자: 철분제 + 비타민C 병용은 흡수 촉진 → 반드시 주치의와 상의 후 결정")
    if heme_flag and not (Hb is not None and Hb < 10):
        L.append("⚠️ 혈액암 환자: 철분제 및 고용량 비타민C는 임의로 시작하지 말고 주치의와 상의하세요. 처방받은 약은 임의로 중단하지 마세요.")
    if low_na:
        L.append("나트륨 낮음: 원인과 체액 상태에 따라 치료가 다릅니다. 소금, 전해질 음료, 물 섭취량을 임의로 변경하지 마세요.")
    if Ca is not None and Ca < 8.5:
        add("칼슘 낮음", ["연어통조림","두부","케일","브로콜리"], caution="총칼슘은 알부민의 영향을 받습니다. 실제 칼슘 부족 여부와 보충 필요성은 의료진에게 확인하세요. 기존 참깨 제외 안내는 개별 제한 여부를 확인하세요.")
    if Glu is not None and Glu >= 140:
        add("혈당 높음", ["현미/귀리","익힌 두부","채소 수프","닭가슴살","사과(소과)"],
            caution="당분 많은 간식/음료 피하기")
    if renal:
        L.append("신장 수치 상승: 연령, 신장기능(eGFR), 소변량 및 전해질에 따라 식사가 달라집니다. 물·단백질·칼륨을 임의로 늘리거나 제한하지 마세요. 기존 수분 제한과 담당 의료진의 식단을 우선하세요.")
    if (AST is not None and AST >= 50) or (ALT is not None and ALT >= 55):
        add("간수치 상승(AST/ALT)", ["구운 흰살생선","두부","삶은 야채","현미죽(소량)","익힌 채소와 올리브오일"],
            caution="기름진/튀김/술 피하기")
    if UA is not None and UA > 7:
        add("요산 높음", ["살균 우유/요거트","달걀","감자","채소류","과일(체리 등)"],
            caution="내장·멸치·맥주 등 퓨린 높은 음식 제한. 항암 중 요산 상승은 종양용해증후군 가능성도 있어 담당 의료진에게 확인하세요.")
    if CRP is not None and CRP >= 3:
        add("CRP 상승(염증)", ["토마토","브로콜리","블루베리","연어(완전 익히기)","올리브오일"],
            caution="CRP만으로 생식 제한이나 수분 증량을 결정하지 않습니다. 검사 단위와 염증 원인을 의료진에게 확인하세요.")
    if neutropenia:
        add("절대호중구수(ANC) 500 미만", ["흰죽","계란찜(완숙)","가열한 연두부","잘 익힌 고기/생선","통조림 과일(시럽 제거)","멸균우유 또는 살균유"],
            caution="날고기·회·덜 익힌 달걀·생새싹·비살균 유제품은 피하세요. 생채소와 과일은 일률적으로 금지하지 않지만 병원에서 허용한 경우에만 깨끗한 흐르는 물로 씻어 준비하세요. 별도 멸균식·격리식 지시가 있다면 그대로 따르세요.")
        L.append("식품 위생: 손과 조리도구를 씻고 날고기와 다른 식품의 도마를 분리하세요. 상하기 쉬운 음식은 실온 2시간 이내(32℃ 초과 시 1시간 이내)에 냉장(4℃ 이하)하고, 초과하면 버리세요. 남은 음식은 중심부까지 74℃ 이상 재가열하세요. 전자레인지 시간만으로 안전을 판단하지 마세요. 병원의 더 엄격한 보관 지침을 우선하세요.")
        L.append("발열 38℃ 이상 또는 오한 등 감염 의심 증상이 있으면 식이 조절로 기다리지 말고 즉시 담당 의료진에게 연락하세요.")
    if PLT is not None and PLT < 20000:
        add("혈소판 낮음(PLT<20k)", ["계란찜","두부","바나나","오트밀죽","미역국"],
            caution="딱딱/자극 음식·술 피하고, 양치 시 부드러운 칫솔 사용")

    if L:
        if renal or high_k or low_na:
            # Suppress generic food recommendations when electrolyte/renal restrictions
            # may conflict. Preserve the original condition and its caution text.
            L = [line.split(" → 권장 예시:")[0] + " → 다른 검사 이상과 함께 있어 음식 선택은 담당 의료진·영양사와 확인하세요."
                 if " → 권장 예시:" in line and not line.startswith("절대호중구수") else line for line in L]
            if high_k:
                L.append("칼륨 상승: 칼륨 보충제나 칼륨이 많은 식품을 임의로 늘리지 마세요. 검사 결과를 의료진에게 확인하세요.")
            if neutropenia:
                L = [line.split(" → 권장 예시:")[0] + " → 식품 위생 지침을 따르되 음식 종류는 신장·전해질 상태에 맞춰 확인하세요." if line.startswith("절대호중구수") and " → 권장 예시:" in line else line for line in L]
        L.append("식이 안내는 참고용입니다. 소아의 연령별 정상범위, 치료 단계, 알레르기 및 병원별 식단 지시를 우선하세요.")
    elif high_k:
        L.append("칼륨 상승: 칼륨 보충제나 칼륨이 많은 식품을 임의로 늘리지 말고 담당 의료진에게 확인하세요.")
    return L
