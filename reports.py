"""Portable JSON, HTML, and PDF reports; do not include uploaded media."""
import html
import io
import json
from datetime import datetime, timezone


def as_json(record: dict) -> bytes:
    return json.dumps(record, ensure_ascii=False, indent=2).encode('utf-8')


def as_html(record: dict) -> bytes:
    name = html.escape(str(record.get('filename', 'Audio')))
    meta = record.get('analysis', {})
    summary = meta.get('summary', {})
    segs = meta.get('segments', [])
    table = ''.join(f'<tr><td>{s["start_seconds"]:.2f}–{s["end_seconds"]:.2f}</td><td>{s["spoof_score"]:.4f}</td></tr>' for s in segs)
    page = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>聲巡 EchoPatrol 分析報告</title>
<style>body{{font-family:system-ui;margin:3rem;max-width:900px}} table{{border-collapse:collapse;width:100%}} td,th{{border:1px solid #ddd;padding:10px}} th{{background:#eef}}</style></head>
<body><h1>聲巡 EchoPatrol 音訊分析報告</h1><p>檔案：{name}</p><p>SHA-256：{html.escape(str(record.get('sha256', '')))}</p>
<p>平均 AI 分數：{summary.get('mean_spoof_score', 0):.4f}；結論：{html.escape(str(summary.get('decision', '未分析')))}</p>
<h2>分段結果</h2><table><tr><th>秒數區間</th><th>AI 分數</th></tr>{table}</table>
<p>研究性質：softmax 分數不是已校準的真實機率；不能作為鑑識或身分驗證的唯一依據。</p></body></html>'''
    return page.encode('utf-8')


def as_pdf(record: dict) -> bytes:
    from reportlab.pdfgen import canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(595, 842))
    c.setTitle('聲巡 EchoPatrol Audio Analysis')
    y = 795
    def line(value, size=11):
        nonlocal y
        if y < 75:
            c.showPage(); y = 795
        c.setFont('STSong-Light', size)
        c.drawString(45, y, str(value)[:85]); y -= size + 10
    line('聲巡 EchoPatrol 語音真假辨識分析報告', 18)
    line('檔案：' + str(record.get('filename', '')))
    line('SHA-256：' + str(record.get('sha256', ''))[:64], 9)
    result = record.get('analysis', {})
    summary = result.get('summary', {})
    line('結果：' + str(summary.get('decision', '無資料')))
    line('平均 AI softmax 分數：' + str(summary.get('mean_spoof_score', 'N/A')))
    line('判斷閾值：' + str(summary.get('threshold', 'N/A')))
    line('分段分析：')
    for item in result.get('segments', []):
        line(f"{item['start_seconds']:.2f}–{item['end_seconds']:.2f} 秒：{item['spoof_score']:.4f}", 10)
    y -= 12
    line('注意：分數未校準，僅供研究與教學；不能當作真假確證。', 10)
    c.save()
    return buffer.getvalue()
