"""Standalone PDF authoring; does not modify the Word document."""
from pathlib import Path
import ast, re, json, html
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A3
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Table,
    TableStyle, Spacer, PageBreak, NextPageTemplate, Flowable, Image, KeepTogether)
from docx import Document
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph as WordParagraph
from docx.table import Table as WordTable

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'deliverables'
PDF=OUT/'MatrixLab_Khao_sat_Thiet_ke_Hoan_chinh.pdf'
for name,file in [('TNR','times.ttf'),('TNRB','timesbd.ttf'),('TNRI','timesi.ttf')]:
    pdfmetrics.registerFont(TTFont(name,'C:/Windows/Fonts/'+file))
pdfmetrics.registerFontFamily('TNR',normal='TNR',bold='TNRB',italic='TNRI',boldItalic='TNRB')
CM=28.3464567
MARGIN=2*CM
WIDTH=A4[0]-2*MARGIN
styles={
 'body':ParagraphStyle('body',fontName='TNR',fontSize=13,leading=18,alignment=TA_JUSTIFY,firstLineIndent=1.27*CM,spaceAfter=7,splitLongWords=True),
 'major':ParagraphStyle('major',fontName='TNRB',fontSize=15,leading=21,spaceBefore=13,spaceAfter=9,keepWithNext=True),
 'minor':ParagraphStyle('minor',fontName='TNRB',fontSize=13,leading=18,spaceBefore=9,spaceAfter=7,keepWithNext=True),
 'cell':ParagraphStyle('cell',fontName='TNR',fontSize=13,leading=16,alignment=TA_CENTER,spaceAfter=0,firstLineIndent=0),
 'headcell':ParagraphStyle('headcell',fontName='TNRB',fontSize=13,leading=16,alignment=TA_CENTER),
 'center':ParagraphStyle('center',fontName='TNR',fontSize=13,leading=18,alignment=TA_CENTER,spaceAfter=8),
 'title':ParagraphStyle('title',fontName='TNRB',fontSize=15,leading=22,alignment=TA_CENTER,spaceAfter=12),
 'tree':ParagraphStyle('tree',fontName='TNR',fontSize=13,leading=18,spaceAfter=0),
}
source=Document(OUT/'MatrixLab_Ho_so_khao_sat_phan_tich_thiet_ke.docx')
ast_tree=ast.parse((ROOT/'build_design_report.py').read_text(encoding='utf-8'))
groups=next(ast.literal_eval(n.value) for n in ast_tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='groups' for t in n.targets))

def esc(s):
    s=s.replace('\u200b','').replace('Times New Roman cỡ 14','Times New Roman cỡ 13').replace('Times New Roman 14','Times New Roman 13')
    return html.escape(s).replace('\n','<br/>')
def para(s,style='body'):
    return Paragraph(esc(s),styles[style])
def page_decoration(canvas,doc):
    size=canvas._pagesize
    canvas.saveState(); canvas.setFont('TNR',13)
    canvas.drawString(MARGIN,size[1]-1.1*CM,'MATRIXLAB — KHẢO SÁT VÀ THIẾT KẾ')
    canvas.drawRightString(size[0]-MARGIN,.95*CM,f'Trang {doc.page}')
    canvas.restoreState()

class Hierarchy(Flowable):
    def __init__(self):
        super().__init__(); self.width=A3[0]-2*MARGIN; self.height=1010
    def draw(self):
        c=self.canv; w=self.width
        # All eight groups share one system spine; each group has its own leaf spine.
        xroot=0; rootw=145; trunk=170; xgroup=198; gw=185; subtrunk=405; leafx=430; leafw=w-leafx
        start=955; step=27; gap=21
        layouts=[]; y=start
        for gid,title,leaves in groups:
            ys=[y-i*step for i in range(len(leaves))]
            layouts.append((gid,title,leaves,ys,(ys[0]+ys[-1])/2))
            y-=len(leaves)*step+gap
        mids=[r[4] for r in layouts]; mid=(mids[0]+mids[-1])/2
        c.setStrokeColor(colors.black); c.setLineWidth(.65)
        c.line(trunk,mids[-1],trunk,mids[0]); c.line(rootw,mid,trunk,mid)
        self.box(0,mid-58,rootw,116,['MATRIXLAB','Tính toán đại số','tuyến tính'],True)
        for gid,title,leaves,ys,gy in layouts:
            c.line(trunk,gy,xgroup,gy); c.line(xgroup+gw,gy,subtrunk,gy)
            c.line(subtrunk,ys[-1],subtrunk,ys[0])
            self.box(xgroup,gy-36,gw,72,[gid]+self.lines(title,gw-12,True),True)
            for i,((label,_),cy) in enumerate(zip(leaves,ys),1):
                c.line(subtrunk,cy,leafx,cy)
                self.box(leafx,cy-11,leafw,22,[f'{gid}.{i}  {label}'])
        c.setFont('TNR',13)
        c.drawCentredString(w/2,5,'8 nhóm chức năng — 30 chức năng cấp lá')
    def lines(self,text,width,bold=False):
        font='TNRB' if bold else 'TNR'; lines=['']
        for word in text.split():
            test=(lines[-1]+' '+word).strip()
            if pdfmetrics.stringWidth(test,font,13)>width: lines.append(word)
            else: lines[-1]=test
        return lines
    def box(self,x,y,w,h,lines,bold=False):
        c=self.canv; c.rect(x,y,w,h,stroke=1,fill=0)
        c.setFont('TNRB' if bold else 'TNR',13)
        baseline=y+h/2+(len(lines)-1)*8-4
        for line in lines:
            c.drawCentredString(x+w/2,baseline,line); baseline-=16

doc=BaseDocTemplate(str(PDF),pagesize=A4,leftMargin=MARGIN,rightMargin=MARGIN,
    topMargin=1.8*CM,bottomMargin=1.8*CM,title='MatrixLab Khảo sát và thiết kế hoàn chỉnh',author='Nhóm đồ án OOP')
portrait=PageTemplate(id='portrait',frames=[Frame(MARGIN,1.8*CM,WIDTH,A4[1]-3.6*CM,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=page_decoration,pagesize=A4)
large=PageTemplate(id='diagram',frames=[Frame(MARGIN,1.8*CM,A3[0]-2*MARGIN,A3[1]-3.6*CM,leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=page_decoration,pagesize=A3)
doc.addPageTemplates([portrait,large])
story=[]
roman={1:'I',2:'II',3:'III',4:'IV',5:'V',6:'VI',7:'VII',8:'VIII',9:'IX',10:'X'}

def library_tree():
    story.append(PageBreak())
    story.append(para('3.2 Cây thư viện và công cụ','minor'))
    story.append(para('Cây dưới đây phân biệt thư viện chạy cùng sản phẩm với công cụ phục vụ phát triển. Một ngôn ngữ điều phối là Python; các backend số học dùng mã biên dịch của thư viện. Đường dẫn thể hiện quan hệ sử dụng trong project, không khẳng định quan hệ phụ thuộc bắc cầu của các gói.'))
    rows=[('MatrixLab','Python 3.12 64 bit'),
      ('  1. Giao diện','PySide6 → QtCore, QtGui, QtWidgets; Qt Designer → .ui; pyside6-rcc → .qrc'),
      ('  2. Tính toán đặc','NumPy → ndarray; scipy.linalg → LU, QR, SVD, eig/eigh, solve/lstsq'),
      ('  3. Tính toán thưa','scipy.sparse → CSR/CSC; scipy.sparse.linalg → splu, eigs/eigsh, svds, bộ giải'),
      ('  4. QR thưa','scikit-sparse → sksparse.spqr → SuiteSparse SPQR'),
      ('  5. Trực quan','Matplotlib → Figure, FigureCanvasQTAgg → nhúng vào Qt'),
      ('  6. Tệp và cấu hình','scipy.io.mmread/mmwrite; NumPy/SciPy I/O; thư viện chuẩn json, zipfile, pathlib'),
      ('  7. Tác vụ và nhật ký','Thư viện chuẩn multiprocessing, concurrent.futures, logging; Qt signal/slot'),
      ('  8. Phát triển','pytest, pytest-qt, Ruff, mypy, Jupyter Notebook, Git'),
      ('  9. Phát hành','PyInstaller; manifest phiên bản và thông báo giấy phép đi kèm')]
    for label,detail in rows:
        story.append(para(label,'minor' if not label.startswith(' ') else 'tree'))
        story.append(para(detail))
    story.append(para('Không thêm dependency chỉ để triển khai một thao tác có sẵn trong thư viện chuẩn. Phiên bản chính xác được khóa sau thử nghiệm tích hợp và đóng gói; scikit-sparse/SPQR có cổng tương thích riêng, chưa được xem là đã chạy thành công trên máy đích.'))

def solution_tree():
    story.append(PageBreak())
    story.append(para('8.2 Cây thư mục solution mục tiêu','minor'))
    entries=[
    (0,'matrixlab/'),(1,'pyproject.toml — cấu hình project và công cụ'),(1,'lockfile — khóa phiên bản phụ thuộc'),
    (1,'src/'),(2,'matrixlab/'),(3,'__main__.py — điểm khởi chạy'),(3,'bootstrap.py — khởi tạo và nối thành phần'),
    (3,'domain/'),(4,'matrices/ — Matrix, DenseMatrix, SparseMatrix'),(4,'operations/ — các hợp đồng và phép toán'),(4,'models/ — Run, Snapshot, Result và lỗi miền'),
    (3,'application/'),(4,'use_cases/ — điều phối các chức năng cấp lá'),(4,'ports/ — hợp đồng backend và repository'),(4,'services/ — TaskService, VerificationService'),
    (3,'infrastructure/'),(4,'numerical/ — adapter SciPy và SPQR'),(4,'storage/ — dự án, nhập xuất và khôi phục'),(4,'workers/ — tiến trình tính toán'),
    (3,'presentation/'),(4,'views/ và viewmodels/ — màn hình và trạng thái'),(4,'models/ và delegates/ — bảng ma trận'),(4,'forms/ và resources/ — .ui, .qrc, icon và style'),
    (1,'tests/'),(2,'unit/  integration/  ui/  acceptance/'),(1,'docs/ — đặc tả và bằng chứng kiểm thử'),
    (1,'datasets/ — dữ liệu có nguồn hoặc seed'),(1,'packaging/ — spec và giấy phép')]
    for depth,text in entries:
        st=ParagraphStyle('tree'+str(depth),parent=styles['tree'],leftIndent=depth*16)
        story.append(Paragraph(esc(text),st))
    story.append(Spacer(1,9))

image_map={}
rels=source.part.rels
for rel in rels.values():
    if 'image' in rel.reltype:
        image_map[rel.rId]=rel.target_part.blob
asset_counter=0
skip_toc=False; inserted_library=False; inserted_solution=False; heading_count=0
for child in source.element.body:
    if child.tag==qn('w:p'):
        wp=WordParagraph(child,source)
        text=wp.text.strip()
        # Replace all split functional diagrams with one connected vector diagram.
        blips=child.findall('.//'+qn('a:blip'))
        if blips:
            asset_counter+=1
            if asset_counter<=9: continue
            # Existing Times New Roman diagrams and wireframe remain supplementary illustrations.
            import io
            from PIL import Image as PILImage
            raw=image_map.get(blips[0].get(qn('r:embed')))
            if raw:
                im=PILImage.open(io.BytesIO(raw)); ww=WIDTH; hh=ww*im.height/im.width
                image_flow=Image(io.BytesIO(raw),width=ww,height=hh)
                image_flow.keepWithNext=True
                story.append(image_flow)
            continue
        if not text: continue
        if text=='Danh mục nội dung': skip_toc=True; continue
        if skip_toc and text=='1 Cơ sở và kết luận khảo sát' and wp.style.name=='Heading 1': skip_toc=False
        if skip_toc: continue
        if text.startswith('Hình 1 '): continue
        if text.startswith('Font của hồ sơ'): continue
        if text.startswith('Mọi hàng hiện') or text.startswith('Tổng cộng 30 cấp lá. Mọi hàng'): pass
        if text=='4 Cây phân cấp chức năng' and not inserted_library:
            library_tree(); inserted_library=True
        if text.startswith('9 Kế hoạch') and not inserted_solution:
            solution_tree(); inserted_solution=True
        if text=='4 Cây phân cấp chức năng':
            story.extend([NextPageTemplate('diagram'),PageBreak(),para('IV. CÂY PHÂN CẤP CHỨC NĂNG','major'),
              para('Sơ đồ liền mạch từ hệ thống đến tám nhóm và ba mươi chức năng cấp lá. Trang A3 giữ toàn bộ cây trên một trang; có thể phóng to để đọc hoặc in khổ A3. Các đường nối thể hiện quan hệ phân cấp.','center'),Hierarchy(),NextPageTemplate('portrait'),PageBreak()])
            story.append(para('Chi tiết mục tiêu của từng chức năng cấp lá','minor'))
            continue
        if text.startswith('Sơ đồ tổng quan dành'): continue
        if text.startswith('HỒ SƠ KHẢO SÁT'):
            story.append(para('HỒ SƠ KHẢO SÁT VÀ THIẾT KẾ MATRIXLAB','title')); continue
        if text.startswith('Môn học Lập trình'):
            text=text.replace('Phiên bản thiết kế 1.0','Phiên bản hồ sơ PDF 1.1')
        if text.startswith('Trạng thái hồ sơ:'):
            text=text.replace('baseline 1.0','baseline thiết kế 1.0, trình bày PDF 1.1')
        if text.startswith('Mã nguồn hiện'):
            pass
        # Top-level Roman headings, bold 15 pt. Subheadings remain bold 13 pt.
        major_match=re.match(r'^(\d+) (.+)$',text)
        if wp.style.name=='Heading 1' and major_match:
            n=int(major_match.group(1))
            if n in roman:
                if n==1: story.append(PageBreak())
                text=f'{roman[n]}. {major_match.group(2).upper()}'
                story.append(para(text,'major')); continue
        if text=='Tài liệu tham khảo':
            story.append(PageBreak())
            story.append(para('XI. TÀI LIỆU THAM KHẢO','major')); continue
        if wp.style.name.startswith('Heading'):
            story.append(para(text,'minor')); continue
        if text.startswith('Hình '):
            story.append(para(text,'center')); continue
        if text.startswith('[S'):
            lines=text.split('\n')
            title=html.escape(lines[0]); url=lines[-1].replace('\u200b','')
            # Break very long URLs while retaining an actual clickable link.
            label=html.escape(url).replace('/','/\u200b').replace('_','_\u200b').replace('-','-\u200b')
            story.append(Paragraph(title+'<br/><link href="'+html.escape(url,quote=True)+'">'+label+'</link>',styles['body'])); continue
        # Reword outdated formatting and tooling statements for this new deliverable.
        text=text.replace('phần giao diện để phù hợp thao tác bảng số','phần giao diện để phù hợp thao tác bảng số')
        if text.startswith('Google Stitch chỉ dùng'):
            text='Google Stitch có thể dùng làm nguồn tham khảo mockup. Phác thảo trong hồ sơ này chưa dựa trên mẫu Stitch cụ thể; các quy tắc thiết kế được đặc tả trực tiếp cho ứng dụng Qt.'
        if text.startswith('Times New Roman 14') or text.startswith('Times New Roman 13'):
            text='Hồ sơ PDF dùng Times New Roman cỡ 13; mục lớn cỡ 15 in đậm. Font của giao diện ứng dụng được quy định riêng. Không áp dụng bố cục trang quảng bá vào không gian nhập liệu và tính toán.'
        # Cover-like metadata is centered; prose uses a one-tab first-line indent.
        sty='center' if text.startswith(('Đề tài 52','Ứng dụng tính toán đại số','Môn học Lập trình')) else 'body'
        story.append(para(text,sty))
    elif child.tag==qn('w:tbl'):
        wt=WordTable(child,source)
        rows=[[c.text for c in r.cells] for r in wt.rows]
        count=len(rows[0])
        if count==2:
            widths=[WIDTH*.33,WIDTH*.67]
            if rows[0][0]=='Mã lá': widths=[WIDTH*.13,WIDTH*.87]
        else: widths=[WIDTH*.12,WIDTH*.39,WIDTH*.25,WIDTH*.24]
        data=[[para(cell,'headcell' if ri==0 else 'cell') for cell in row] for ri,row in enumerate(rows)]
        table=Table(data,colWidths=widths,repeatRows=1,hAlign='CENTER')
        table.setStyle(TableStyle([
            ('GRID',(0,0),(-1,-1),.65,colors.black),
            ('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(0,0),(-1,-1),'CENTER'),
            ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
            ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),
        ]))
        measured=table.wrap(WIDTH,10000)[1]
        if measured < A4[1]-3.6*CM-50:
            table.split=lambda _width,_height: []
            story.extend([table,Spacer(1,10)])
        else:
            story.extend([table,Spacer(1,10)])

doc.build(story)
print(PDF.name)

# Render the actual output and retain page text for verification.
import pypdfium2 as pdfium
from PIL import Image as PILImage, ImageDraw
qa=OUT/'pdf_v11_qa'; qa.mkdir(exist_ok=True)
pdf=pdfium.PdfDocument(PDF); thumbs=[]; texts=[]
for i in range(len(pdf)):
    pg=pdf[i]; im=pg.render(scale=1.4).to_pil().convert('RGB'); im.save(qa/f'page-{i+1}.png')
    thumb=im.copy(); thumb.thumbnail((330,460)); thumbs.append(thumb)
    texts.append(f'PAGE {i+1}\n'+pg.get_textpage().get_text_range())
for first in range(0,len(thumbs),9):
    sheet=PILImage.new('RGB',(1050,1500),'#DDDDDD'); draw=ImageDraw.Draw(sheet)
    for j,im in enumerate(thumbs[first:first+9]):
        x=(j%3)*350; y=(j//3)*500; sheet.paste(im,(x,y+24)); draw.text((x+7,y+5),str(first+j+1),fill='black')
    sheet.save(qa/f'contact-{first//9+1}.png')
(qa/'page-text.txt').write_text('\n\n'.join(texts),encoding='utf-8')
full=' '.join(texts)
manifest=json.loads((OUT/'leaf_manifest.json').read_text(encoding='utf-8'))
missing=[k for k in manifest if k not in full]
assert not missing,missing
print('Pages:',len(pdf),'Leaves:',len(manifest),'Missing:',len(missing))
