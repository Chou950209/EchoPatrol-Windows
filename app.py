"""聲巡 EchoPatrol: independently developed Streamlit speech authenticity demo."""
import csv
import io
from datetime import datetime, timezone

import matplotlib.pyplot as plt
import streamlit as st

from audio_core import SR, decode_bytes, audio_stats, add_noise, mp3_roundtrip, sha256
from analysis_engine import analyze
from model_engine import load_session, REPO
from plots import waveform_figure, spectrogram_figure, scores_figure
from reports import as_json, as_html, as_pdf

st.set_page_config(page_title='聲巡 EchoPatrol', page_icon='🎙️', layout='wide')

@st.cache_resource(show_spinner='正在載入 ONNX 模型，第一次使用需下載權重…')
def cached_session():
    return load_session()


def csv_download(label, rows, name):
    if not rows:
        return
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0].keys()), extrasaction='ignore')
    writer.writeheader(); writer.writerows(rows)
    st.download_button(label, stream.getvalue().encode('utf-8-sig'), file_name=name, mime='text/csv')


def base_record(filename, content, result, extra=None):
    rec = {'app_version': '2.0.0', 'filename': filename, 'sha256': sha256(content),
           'analyzed_at_utc': datetime.now(timezone.utc).isoformat(),
           'model': REPO, 'model_execution': 'CPUExecutionProvider', 'analysis': result,
           'note': 'Softmax outputs are not calibrated probabilities; research use only.'}
    if extra:
        rec.update(extra)
    return rec


def show_figure(fig):
    try:
        st.pyplot(fig, bbox_inches=None)
    finally:
        plt.close(fig)


def plot_section(samples, result, threshold):
    waveform, spectrum = st.columns(2, gap='medium', border=True)
    duration = len(samples) / SR
    with waveform:
        st.markdown('#### 聲音波形')
        show_figure(waveform_figure(samples))
        st.write('從左到右是播放時間。波形上下起伏越大，代表聲音訊號越強；貼近中線的地方通常較安靜。')
        st.caption(f'顯示範圍為已解碼的 {duration:.2f} 秒。')

    with spectrum:
        st.markdown('#### 聲音頻譜')
        preview = samples[:30 * SR]
        show_figure(spectrogram_figure(preview))
        st.write('從左到右是播放時間，由下往上是低頻到高頻。顏色越亮，表示當時那個頻率的聲音越強。')
        scope = '僅顯示前 30 秒' if len(preview) < len(samples) else f'顯示範圍為已解碼的 {duration:.2f} 秒'
        st.caption(scope + '。亮帶呈現聲音的組成，單靠亮帶無法判斷真假。')

    segments = result['segments']
    count = sum(s['flagged'] for s in segments)
    with st.container(border=True):
        st.markdown('#### 各片段的 AI 分數')
        show_figure(scores_figure(segments, threshold))
        st.write(f'每個藍點代表一段音訊，橫向位置是開始時間。點越高，模型越偏向 AI 合成。灰色虛線是本次判定門檻（{threshold:.2f}）。')
        st.markdown(f'**本次結果**　分析了 {len(segments)} 個片段，其中 **{count} 個**達到門檻。整體判定採用各片段的平均分數。')
        with st.expander('查看各片段的時間與分數'):
            st.dataframe(segments, use_container_width=True, hide_index=True, column_config={
                'start_seconds': st.column_config.NumberColumn('開始時間（秒）', format='%.3f'),
                'end_seconds': st.column_config.NumberColumn('結束時間（秒）', format='%.3f'),
                'spoof_score': st.column_config.NumberColumn('AI 分數', format='%.6f'),
                'flagged': st.column_config.CheckboxColumn('達到門檻'),
            })
    with st.expander('音質診斷'):
        st.json(result['stats'])
        if result['stats']['possible_clipping_percent'] > 0.5:
            st.warning('音訊可能有削波失真，結果可靠性可能降低。')


st.title('🎙️ 聲巡 EchoPatrol｜AI 語音真假辨識')
st.caption('獨立實作・Spectra-AASIST3 INT8・ONNX Runtime CPU')
st.warning('此系統用於研究與教學。AI softmax 分數不是「造假的機率」，不能當作司法、身分驗證或安全決策的唯一依據。')
with st.sidebar:
    page = st.radio('選擇功能', ['單檔分析', '批次分析', '抗干擾測試', '技術與限制', '關於系統'])
    threshold = st.slider('AI 分數判定閾值（研究參考）', min_value=0.05, max_value=0.99, value=0.50, step=0.01)
    max_windows = st.slider('最多分析片段數', 1, 24, 16)
    st.caption('模型固定 4.0375 秒一段；較長音檔最多解碼前 120 秒。')

if page == '單檔分析':
    st.subheader('單檔分析與可疑時段定位')
    uploaded = st.file_uploader('音訊或含音軌的影片（最大 40 MB）', type=['wav','mp3','m4a','flac','ogg','mp4','mov','webm','aac'], key='single_result_upload')
    mic = st.audio_input('也可以直接錄製麥克風音訊', key='single_result_mic')
    f = mic if mic is not None else uploaded
    if f:
        data = f.getvalue()
        st.caption(f'檔名：{f.name}｜SHA-256：`{sha256(data)}`')
        try:
            st.audio(data)
        except Exception:
            st.caption('此格式可能無法在瀏覽器預覽，但仍可使用 FFmpeg 解碼。')
        if st.button('🔍 開始完整分析', type='primary'):
            try:
                with st.spinner('音訊處理與模型分析中…'):
                    samples = decode_bytes(data, f.name)
                    result = analyze(cached_session(), samples, threshold, max_windows)
                    rec = base_record(f.name, data, result)
                    st.session_state['single_result'] = (f.name, sha256(data), samples, result, rec, threshold)
            except Exception as e:
                st.error(f'分析失敗：{e}')
    saved=st.session_state.get('single_result')
    if saved:
        filename, digest, samples, result, rec, used_threshold = saved
        st.divider()
        st.subheader('分析結果｜' + filename)
        m1,m2,m3=st.columns(3)
        m1.metric('平均 AI 分數', f"{result['summary']['mean_spoof_score']:.3f}")
        m2.metric('最大單段 AI 分數', f"{result['summary']['max_spoof_score']:.3f}")
        m3.metric('分析片段數', result['summary']['segments_analyzed'])
        st.info('研究型結論：' + result['summary']['decision'])
        if result['stats']['duration_seconds'] >= 120:
            st.warning('最多解碼前 120 秒，後續內容未涵蓋。')
        plot_section(samples, result, used_threshold)
        c1,c2,c3=st.columns(3)
        c1.download_button('下載 JSON', as_json(rec), file_name='echopatrol_report.json', mime='application/json')
        c2.download_button('下載 HTML', as_html(rec), file_name='echopatrol_report.html', mime='text/html')
        c3.download_button('下載 PDF', as_pdf(rec), file_name='echopatrol_report.pdf', mime='application/pdf')

elif page == '批次分析':
    st.subheader('批次分析')
    st.write('一次處理最多 8 個音訊／影片檔。逐檔執行，避免一次載入過多模型工作。')
    files=st.file_uploader('選取多個檔案', type=['wav','mp3','m4a','flac','ogg','mp4','mov','webm','aac'], accept_multiple_files=True)
    if files and st.button('開始批次分析', type='primary'):
        rows=[]
        progress=st.progress(0)
        for i,f in enumerate(files[:8]):
            try:
                content=f.getvalue()
                samples=decode_bytes(content, f.name)
                result=analyze(cached_session(), samples, threshold, max_windows)
                rows.append({'filename': f.name, 'sha256': sha256(content), 'seconds': result['stats']['duration_seconds'],
                             'mean_ai_score': result['summary']['mean_spoof_score'],
                             'peak_ai_score': result['summary']['max_spoof_score'],
                             'segment_count': result['summary']['segments_analyzed'],
                             'decision': result['summary']['decision'], 'error': ''})
            except Exception as e:
                rows.append({'filename': f.name, 'sha256': '', 'seconds': '', 'mean_ai_score': '',
                             'peak_ai_score': '', 'segment_count': '', 'decision': '', 'error': str(e)[:200]})
            progress.progress((i+1)/min(len(files),8))
        if len(files)>8: st.warning('已限制為前 8 個檔案。')
        st.session_state['batch_rows']=rows
    if st.session_state.get('batch_rows'):
        st.dataframe(st.session_state['batch_rows'],use_container_width=True)
        csv_download('下載批次 CSV',st.session_state['batch_rows'],'batch_results.csv')

elif page == '抗干擾測試':
    st.subheader('抗雜訊與壓縮測試')
    st.write('使用同一份音檔比較原始、20 dB SNR、10 dB SNR 和 64 kbps MP3 再編碼後的模型分數。')
    f=st.file_uploader('上傳一段有明顯語音的音檔',type=['wav','mp3','m4a','flac','ogg'],key='robustness_upload')
    if f and st.button('執行抗干擾測試',type='primary'):
        try:
            source=decode_bytes(f.getvalue(),f.name)
            conditions=[('原始',source),('白雜訊 SNR 20 dB',add_noise(source,20)),
                        ('白雜訊 SNR 10 dB',add_noise(source,10)),('MP3 64kbps',mp3_roundtrip(source))]
            rows=[]
            with st.spinner('執行四種條件測試…'):
                for name,wave in conditions:
                    a=analyze(cached_session(),wave,threshold,max_windows)
                    rows.append({'condition':name, 'mean_ai_score':a['summary']['mean_spoof_score'],
                                 'max_ai_score':a['summary']['max_spoof_score'], 'decision':a['summary']['decision']})
            st.session_state['robustness_rows']=rows
        except Exception as e:
            st.error(f'抗干擾測試失敗：{e}')
    if st.session_state.get('robustness_rows'):
        st.dataframe(st.session_state['robustness_rows'],use_container_width=True)
        st.bar_chart(st.session_state['robustness_rows'],x='condition',y='mean_ai_score')
        csv_download('下載抗干擾 CSV',st.session_state['robustness_rows'],'robustness.csv')

elif page == '技術與限制':
    st.subheader('運作流程與研究限制')
    st.markdown('''**處理流程：** FFmpeg 解碼 → 16 kHz 單聲道 → 全音檔 pre-emphasis 0.97 → 64,600 samples 分窗 → ONNX CPU 推論 → 分段分數與平均分數。\n\n**長音檔：** 以約 3 秒滑動視窗分析；當音訊較長、片段數大於設定上限時，均勻抽樣部分片段，不保證每個時間點都被分析。\n\n**研究限制：** 模型對語種、音訊壓縮、麥克風環境和未見過的合成方法可能不穩定；使用者可調的 0.5 閾值只作展示，沒有保證通用準確率。\n\n**隱私：** 本站在伺服器上處理音檔，解碼期間建立暫存檔後刪除；沒有資料庫或自動永久存檔功能。公開部署仍應加上隱私政策及使用流量限制。''')
    st.write('模型與授權來源：', 'https://huggingface.co/'+REPO)

elif page == '關於系統':
    st.subheader('聲巡 EchoPatrol')
    st.markdown('''聲巡 EchoPatrol 使用 AI 工具協助開發，整合公開模型進行語音分析。應用程式碼採 MIT 授權，模型與 FFmpeg 等第三方元件各依其授權。\n\n**快速提示**：第一次模型載入約需下載數百 MB 權重。請先安裝 Python 3.12、FFmpeg，並執行 `setup_windows.cmd`。網站可以透過 Windows 桌面捷徑啟動。''')
    st.write('第三方授權詳見 THIRD_PARTY_NOTICES.md。')
