import streamlit as st
import pandas as pd
import google.generativeai as genai
from wordcloud import WordCloud
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go
import io
import json
import platform

# ==========================================
# 1. 스타일 및 설정 (TDS + Election Broadcast Style)
# ==========================================
st.set_page_config(page_title="Insight Dashboard", layout="wide")

toss_style = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&display=swap');
    html, body, [data-testid="stAppViewContainer"] { background-color: #101012; color: #E5E5E7; font-family: 'Noto Sans KR', sans-serif !important; }
    [data-testid="stSidebar"] { background-color: #1C1C1E; border-right: 1px solid #2C2C2E; }
    
    .main-title { font-size: 32px; font-weight: 700; color: #FFFFFF; margin-bottom: 30px; border-left: 6px solid #3182F6; padding-left: 15px; }
    .toss-card { background-color: #1C1C1E; padding: 24px; border-radius: 24px; border: 1px solid #2C2C2E; margin-bottom: 20px; box-shadow: 0 8px 16px rgba(0,0,0,0.2); }
    
    .issue-item { border-bottom: 1px solid #2C2C2E; padding: 15px 0; }
    .issue-item:last-child { border-bottom: none; }
    .tag-negative { background-color: rgba(240, 68, 82, 0.1); color: #F04452; padding: 2px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; }
    .metric-box { text-align: center; padding: 15px; background-color: #2C2C2E; border-radius: 16px; }
    </style>
"""
st.markdown(toss_style, unsafe_allow_index=True)

# 한국어 폰트 설정
def get_font_path():
    sys_name = platform.system()
    if sys_name == "Windows": return "malgun.ttf"
    elif sys_name == "Darwin": return "/System/Library/Fonts/Supplemental/AppleGothic.ttf"
    else: return "/usr/share/fonts/truetype/nanum/NanumGothic.ttf"

font_path = get_font_path()

# ==========================================
# 2. 로직 (데이터 처리 및 분석)
# ==========================================
if "data" not in st.session_state: st.session_state.data = None

def run_ai_analysis(df, api_key):
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')
    results = []
    p_bar = st.progress(0)
    for i, text in enumerate(df['후기내용']):
        prompt = f"다음 고객 후기를 분석해 JSON으로만 응답: {{'keywords': '키워드1, 키워드2', 'sentiment': '긍정' 또는 '부정'}}. 후기: {text}"
        try:
            res = model.generate_content(prompt).text.strip()
            clean_res = res.replace('```json', '').replace('```', '').strip()
            data = json.loads(clean_res)
            results.append({"핵심키워드": data['keywords'], "감성분류": data['sentiment']})
        except:
            results.append({"핵심키워드": "분석실패", "감성분류": "중립"})
        p_bar.progress((i + 1) / len(df))
    return pd.DataFrame(results)

# ==========================================
# 3. 사이드바 및 업로드 관리
# ==========================================
with st.sidebar:
    st.markdown("## ⚙️ 설정")
    role = st.radio("접속 권한", ["Admin", "User"])
    api_key = st.text_input("Gemini API Key", type="password")
    st.divider()
    
    if role == "Admin":
        st.markdown("### ⬆️ 데이터 업로드")
        uploaded_file = st.file_uploader("후기 엑셀 업로드 (.xlsx)", type=["xlsx"])
        if uploaded_file and api_key and st.button("🚀 분석 시작"):
            raw_df = pd.read_excel(uploaded_file)
            analysis_df = run_ai_analysis(raw_df, api_key)
            final_df = pd.concat([raw_df, analysis_df], axis=1)
            final_df['작성월'] = pd.to_datetime(final_df['작성월'], errors='coerce')
            st.session_state.data = final_df.sort_values('작성월', ascending=False)
            st.success("데이터 분석 완료!")

# ==========================================
# 4. 메인 대시보드 화면
# ==========================================
if st.session_state.data is not None:
    df = st.session_state.data
    # 최근 3개월 데이터 추출
    recent_months = sorted(df['작성월'].unique(), reverse=True)[:3]
    df_recent = df[df['작성월'].isin(recent_months)].copy()
    df_recent['작성월_str'] = df_recent['작성월'].dt.strftime('%Y-%m')

    st.markdown("<div class='main-title'>통합 후기 분석 대시보드</div>", unsafe_allow_index=True)

    # 섹션 1: 주요 평점 추이
    st.markdown('<div class="toss-card">', unsafe_allow_index=True)
    st.subheader("1. 주요 영역별 평점 추이 (최근 3개월)")
    score_cols = ['총점', '가격및결제', '보험경험', '보상']
    trend_data = df_recent.groupby('작성월_str')[score_cols].mean().reset_index()
    
    fig_score = px.line(trend_data, x='작성월_str', y=score_cols, markers=True,
                        color_discrete_sequence=['#3182F6', '#00D494', '#FFAB00', '#F04452'])
    fig_score.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', 
                            font_color='#E5E5E7', hovermode="x unified")
    st.plotly_chart(fig_score, use_container_width=True)
    st.markdown('</div>', unsafe_allow_index=True)

    col_left, col_right = st.columns(2)

    with col_left:
        # 섹션 2: 긍부정 비율
        st.markdown('<div class="toss-card">', unsafe_allow_index=True)
        st.subheader("2. 긍/부정 평가 비율")
        sentiment_trend = df_recent.groupby(['작성월_str', '감성분류']).size().reset_index(name='count')
        fig_sent = px.bar(sentiment_trend, x='작성월_str', y='count', color='감성분류', 
                           barmode='group', color_discrete_map={'긍정': '#3182F6', '부정': '#F04452'})
        fig_sent.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#E5E5E7')
        st.plotly_chart(fig_sent, use_container_width=True)
        st.markdown('</div>', unsafe_allow_index=True)

    with col_right:
        # 섹션 3: 핵심 키워드
        st.markdown('<div class="toss-card">', unsafe_allow_index=True)
        st.subheader("3. 핵심 키워드 빈도 (Bubble)")
        from collections import Counter
        all_kw = ",".join(df_recent['핵심키워드'].astype(str)).split(",")
        kw_counts = Counter([k.strip() for k in all_kw if k.strip() and k.strip() != '분석실패']).most_common(12)
        kw_df = pd.DataFrame(kw_counts, columns=['word', 'count'])
        
        fig_kw = px.scatter(kw_df, x='word', y='count', size='count', color='count',
                            color_continuous_scale='Blues', size_max=40)
        fig_kw.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)', font_color='#E5E5E7', showlegend=False)
        st.plotly_chart(fig_kw, use_container_width=True)
        st.markdown('</div>', unsafe_allow_index=True)

    # 섹션 4: 주요 이슈 사항
    st.markdown('<div class="toss-card">', unsafe_allow_index=True)
    st.subheader("4. 주요 이슈 사항 (최근 부정 후기 TOP 10)")
    negative_top10 = df[df['감성분류'] == '부정'].head(10)
    
    if not negative_top10.empty:
        for _, row in negative_top10.iterrows():
            st.markdown(f"""
                <div class="issue-item">
                    <div style="display:flex; justify-content:space-between;">
                        <span class="tag-negative">부정적 피드백</span>
                        <span style="color:#8E8E93; font-size:13px;">{row['작성월'].strftime('%Y-%m')} | 증권번호: {row['증권번호']}</span>
                    </div>
                    <div style="margin-top:8px; font-size:15px; color:#FFFFFF;">{row['후기내용']}</div>
                    <div style="margin-top:5px; font-size:13px; color:#3182F6;">핵심이슈: {row['핵심키워드']}</div>
                </div>
            """, unsafe_allow_index=True)
    else:
        st.write("감지된 주요 부정 이슈가 없습니다.")
    st.markdown('</div>', unsafe_allow_index=True)

    # 다운로드 (전 등급 가능)
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False)
    st.download_button("📥 전체 데이터 결과 다운로드", output.getvalue(), "analysis_report.xlsx")

else:
    st.info("데이터가 없습니다. 관리자 계정으로 로그인하여 엑셀 파일을 업로드해 주세요.")
