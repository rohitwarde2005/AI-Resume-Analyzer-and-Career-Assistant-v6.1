"""One paginated PDF renderer for both browser previews and final downloads."""
import io, re, html, base64
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, KeepTogether, HRFlowable
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
import fitz
THEMES={'Modern':('#2159a1','Helvetica'), 'Professional':('#243447','Times-Roman'), 'Minimal':('#303030','Helvetica'), 'Creative':('#6848a0','Helvetica'), 'Executive':('#174b4b','Helvetica')}
def text(v): return html.escape(str(v or '')[:14000]).replace('\r\n','\n').replace('\n','<br/>')
def make_pdf(data):
    accent,font=THEMES.get(data.get('template'),THEMES['Modern']); bold='Times-Bold' if font=='Times-Roman' else 'Helvetica-Bold'; b=io.BytesIO(); doc=SimpleDocTemplate(b,pagesize=A4,leftMargin=17*mm,rightMargin=17*mm,topMargin=16*mm,bottomMargin=17*mm,title=str(data.get('name') or 'Resume')[:120]+' – Resume',author=str(data.get('name') or '')[:120])
    body=ParagraphStyle('body',fontName=font,fontSize=11 if data.get('template')=='Professional' else 10.5,leading=14.4,textColor=colors.HexColor('#20252d'),spaceAfter=4,splitLongWords=True)
    heading=ParagraphStyle('heading',parent=body,fontName=bold,fontSize=11,leading=15,textColor=colors.HexColor(accent),spaceBefore=10,spaceAfter=4,keepWithNext=True)
    name=ParagraphStyle('name',parent=body,fontName=bold,fontSize=22 if data.get('template')=='Minimal' else 24,leading=29,spaceAfter=6,textColor=colors.HexColor(accent))
    sub=ParagraphStyle('sub',parent=body,fontSize=9.5,leading=13,textColor=colors.HexColor('#45566a'))
    entry=ParagraphStyle('entry',parent=body,fontName=bold,spaceBefore=5,spaceAfter=2,keepWithNext=True)
    story=[Paragraph(text(data.get('name') or 'Your Name'),name)]
    contact='  |  '.join(str(data.get(k)) for k in ['email','phone','location','linkedin','github','portfolio'] if data.get(k))
    if contact: story.append(Paragraph(text(contact),sub))
    story.extend([Spacer(1,4),HRFlowable(width='100%',thickness=1.4,color=colors.HexColor(accent)),Spacer(1,4)])
    def section(title,value):
        if str(value or '').strip(): story.extend([Paragraph(title,heading),Paragraph(text(value),body)])
    section('PROFESSIONAL SUMMARY',data.get('summary')); section('TECHNICAL SKILLS',data.get('skills'))
    for key,title,main,meta,date,detail in [('experience','WORK EXPERIENCE','role','company','dates','details'),('projects','PROJECTS','name','technologies',None,'details'),('education','EDUCATION','degree','college','year','score')]:
        rows=[r for r in (data.get(key) or [])[:50] if isinstance(r,dict) and any(str(v or '').strip() for v in r.values())]
        if not rows: continue
        story.append(Paragraph(title,heading))
        for r in rows:
            label=str(r.get(main) or '').strip(); d=str(r.get(date) or '').strip() if date else ''; m=str(r.get(meta) or '').strip(); det=str(r.get(detail) or '').strip()
            if label: story.append(Paragraph(text(label),entry if m or d or det else body))
            if m or d: story.append(Paragraph(text('  |  '.join(x for x in [m,d] if x)),sub))
            if det: story.append(Paragraph(text(det),body))
    for key,title in [('tools','TOOLS & TECHNOLOGIES'),('certifications','CERTIFICATIONS'),('achievements','ACHIEVEMENTS'),('languages','LANGUAGES'),('soft','SOFT SKILLS')]: section(title,data.get(key))
    def footer(c,d):
        if d.page>1:
            c.setFont(font,8); c.setFillColor(colors.HexColor('#526074')); c.drawRightString(A4[0]-17*mm,9*mm,f'Page {d.page}')
    doc.build(story,onFirstPage=footer,onLaterPages=footer); return b.getvalue()
def preview(data):
    raw=make_pdf(data)
    with fitz.open(stream=raw,filetype='pdf') as d:
        return {'pageCount':len(d),'pages':[base64.b64encode(p.get_pixmap(matrix=fitz.Matrix(1.15,1.15),alpha=False).tobytes('png')).decode() for p in d]}
