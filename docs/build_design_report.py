from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.shared import Pt, Cm, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'deliverables'
ASSETS = OUT / 'assets'
ASSETS.mkdir(parents=True, exist_ok=True)
FONT = 'C:/Windows/Fonts/times.ttf'
BOLD = 'C:/Windows/Fonts/timesbd.ttf'

groups = [
('F1', 'Quản lý dự án', [
('Tạo dự án', 'Tạo không gian làm việc rỗng, tên hợp lệ, không ghi đè dự án khác.'),
('Mở dự án', 'Khôi phục đúng ma trận, tham số và lịch sử; tệp lỗi không làm mất phiên đang mở.'),
('Lưu dự án', 'Lưu nguyên vẹn dữ liệu phức và thưa; lỗi ghi không làm hỏng bản lưu trước.'),
('Khôi phục phiên', 'Phát hiện bản tự lưu, cho xem thời điểm và phục hồi sau khi xác nhận.')]),
('F2', 'Quản lý ma trận', [
('Tạo ma trận', 'Tạo đúng kích thước và kiểu; bộ sinh có seed cho kết quả tái lập.'),
('Sửa dữ liệu', 'Sửa từng ô hoặc dán vùng; báo đúng ô sai, không áp dụng dở dang vùng không hợp lệ.'),
('Đổi tên và mô tả', 'Tên duy nhất trong dự án; đổi tên không làm sai liên kết bằng ID.'),
('Xóa ma trận', 'Xác nhận trước xóa; lịch sử giữ bản chụp đầu vào và không bị mất khả năng xem lại.'),
('Nhập tệp', 'Đọc CSV, MTX, NPZ đúng kích thước, giá trị, kiểu; tệp không hợp lệ bị từ chối có lý do.'),
('Xuất ma trận', 'Đọc lại tệp xuất khớp giá trị trong dung sai; giữ cấu trúc thưa ở MTX hoặc NPZ.')]),
('F3', 'Phép toán cơ bản', [
('Cộng trừ nhân', 'Cộng/trừ cùng kích thước, nhân đúng điều kiện; kết quả khớp bài mẫu độc lập.'),
('Chuyển vị và liên hợp', 'Phân biệt chuyển vị thường và liên hợp; thực hiện hai lần trả về đầu vào.'),
('Thống kê ma trận', 'Hiển thị kích thước, nnz, mật độ, chuẩn; hạng, định thức, số điều kiện theo khả năng backend.'),
('Nghịch đảo và giả nghịch đảo', 'Nghịch đảo chỉ cho ma trận vuông khả nghịch; giả nghịch đảo kiểm tra các đẳng thức Moore–Penrose.')]),
('F4', 'Phân rã ma trận', [
('Phân rã LU', 'Đặc và thưa: tái tạo theo đúng quy ước hoán vị đã hiển thị; không bỏ qua pivot.'),
('Phân rã QR', 'Đặc và thưa SPQR: kiểm tra tái tạo có hoán vị cột và tính trực chuẩn khi áp dụng.'),
('SVD đầy đủ phổ', 'Ma trận đặc: trả đủ min(m,n) giá trị kỳ dị; tái tạo và kiểm tra trực chuẩn.'),
('SVD một phần', 'Ma trận thưa: trả đúng k hợp lệ, sắp thứ tự nhất quán, kiểm tra phần dư từng bộ ba.')]),
('F5', 'Bài toán trị riêng', [
('Toàn bộ trị riêng', 'Ma trận đặc vuông: giữ kết quả phức, ghép đúng vector với trị riêng, phần dư đạt chuẩn.'),
('Một phần trị riêng', 'Ma trận thưa: kiểm tra k và phương pháp; báo chưa hội tụ, không gắn nhãn đầy đủ phổ.')]),
('F6', 'Giải hệ tuyến tính', [
('Giải hệ đặc', 'Giải nhiều vế phải; hệ suy biến báo rõ; phần dư và cảnh báo điều kiện số được lưu.'),
('Giải hệ thưa', 'Chạy bộ giải thưa trực tiếp/lặp; ghi trạng thái hội tụ và tham số; không chuyển đặc ngầm.'),
('Bình phương tối thiểu', 'Hệ chữ nhật/thiếu hạng: kiểm tra điều kiện tối ưu, phần dư và mô tả loại nghiệm.')]),
('F7', 'Trực quan và học tập', [
('Cấu trúc thưa và fill in', 'Biểu diễn đúng vị trí khác 0; so sánh A với nhân tử và ghi rõ quy ước hoán vị.'),
('Phổ giá trị kỳ dị', 'Trục, thứ tự, giá trị và nhãn đầy đủ/một phần khớp kết quả tính toán.'),
('Minh họa vector riêng', 'Chỉ minh họa hình học cho trường hợp thực 2D phù hợp; trường hợp khác giải thích bằng số.'),
('Minh họa LU từng bước', 'Bài nhỏ tối đa 8 × 8: theo dõi pivot, đổi hàng, khử và kiểm tra trạng thái từng bước.')]),
('F8', 'Lịch sử và thực nghiệm', [
('Xem lại phép tính', 'Mở đúng bản chụp đầu vào, tham số, backend và kết quả; sửa A hiện tại không đổi lịch sử.'),
('So sánh phương pháp', 'Cùng dữ liệu và cấu hình đo, có warm up và lặp đo; báo thời gian trung vị và sai số thật.'),
('Xuất báo cáo', 'Báo cáo HTML và dữ liệu CSV chứa đầu vào/tham số/nguồn/backend/kết quả/cảnh báo, đọc độc lập được.')])]

def font(size=56, bold=False): return ImageFont.truetype(BOLD if bold else FONT, size)
def wrap(draw, text, width, f):
    lines=[]
    for para in text.split('\n'):
        line=''
        for word in para.split():
            trial=(line+' '+word).strip()
            if draw.textlength(trial,font=f)>width and line:
                lines.append(line); line=word
            else: line=trial
        lines.append(line)
    return lines

def box(draw, rect, text, fill='#F3F6FA', bold=False, size=56):
    draw.rounded_rectangle(rect, radius=15, fill=fill, outline='#526273', width=3)
    lines=wrap(draw,text,rect[2]-rect[0]-32,font(size,bold))
    height=len(lines)*size*1.2
    y=(rect[1]+rect[3]-height)/2
    for line in lines:
        draw.text(((rect[0]+rect[2]-draw.textlength(line,font=font(size,bold)))/2,y),line,font=font(size,bold),fill='#111111')
        y+=size*1.2

def diagram(name, nodes, edges, height):
    im=Image.new('RGB',(1800,height),'white'); d=ImageDraw.Draw(im)
    for start,end in edges:
        a,b=nodes[start][0],nodes[end][0]
        p=((a[0]+a[2])/2,a[3]); q=((b[0]+b[2])/2,b[1]); mid=(p[1]+q[1])/2
        d.line([p,(p[0],mid),(q[0],mid),q],fill='#526273',width=4)
    for rect,text in nodes: box(d,rect,text)
    path=ASSETS/f'{name}.png'; im.save(path); return path

# Diagrams represent the target design, not reverse-engineered existing code.
nodes=[((250,10,1550,180),'MatrixLab\nHệ thống tính toán đại số tuyến tính')]
im=Image.new('RGB',(1800,1100),'white'); draw=ImageDraw.Draw(im)
draw.line([(900,180),(900,950)],fill='#526273',width=4)
for i,(gid,name,_) in enumerate(groups):
    row,col=divmod(i,2); x=20 if col==0 else 1000; y=230+row*210
    rect=(x,y,x+780,y+180)
    draw.line([(900,y+90),(800 if col==0 else 1000,y+90)],fill='#526273',width=4)
    nodes.append((rect,gid+'\n'+name))
for rect,text in nodes: box(draw,rect,text)
overview=ASSETS/'functional-overview.png'; im.save(overview)
for gid,name,leaves in groups:
    ns=[((20,10,1770,155),gid+' '+name)]
    for i,(label,_) in enumerate(leaves):
        y=230+i*150
        ns.append(((500,y,1770,y+125),f'{gid}.{i+1}  {label}'))
    im=Image.new('RGB',(1800,250+len(leaves)*150),'white'); draw=ImageDraw.Draw(im)
    draw.line([(200,155),(200,ns[-1][0][1]+62)],fill='#526273',width=4)
    for rect,_ in ns[1:]: draw.line([(200,rect[1]+62),(500,rect[1]+62)],fill='#526273',width=4)
    for rect,text in ns: box(draw,rect,text)
    im.save(ASSETS/f'tree-{gid}.png')
    lines=['flowchart TD',f'    {gid}["{gid} {name}"]']
    for i,(label,_) in enumerate(leaves): lines.append(f'    {gid} --- {gid}_{i+1}["{gid}.{i+1} {label}"]')
    (ASSETS/f'tree-{gid}.mmd').write_text('\n'.join(lines),encoding='utf-8')

arch=diagram('architecture',[
((430,10,1370,150),'Presentation\nQt Widgets và ViewModel'),
((430,250,1370,390),'Application\nUse case và TaskService'),
((430,490,1370,630),'Domain\nMatrix và Operation và Result'),
((20,760,870,940),'Infrastructure\nSciPy và SPQR adapters'),
((930,760,1780,940),'Infrastructure\nProjectRepository và FileService')],[(0,1),(1,2),(1,3),(1,4)],1000)

classes=diagram('class-model',[
((620,10,1180,160),'Matrix\nshape  dtype  storage'),
((50,260,820,410),'DenseMatrix\nNumPy array'),
((980,260,1750,410),'SparseMatrix\nCSR hoặc CSC'),
((440,540,1360,690),'MatrixOperation\nvalidate  execute  verify'),
((10,810,570,960),'FactorizationOperation\nLU  QR  SVD'),
((620,810,1180,960),'EigenOperation\nToàn bộ hoặc một phần'),
((1230,810,1790,960),'SolveOperation\nDirect hoặc iterative')],[(0,1),(0,2),(3,4),(3,5),(3,6)],1020)

erd=diagram('data-model',[
((510,10,1290,150),'Project\n1 dự án'),
((10,280,820,450),'MatrixRecord\n0 đến nhiều ma trận'),
((980,280,1790,450),'CalculationRun\n0 đến nhiều lần tính'),
((10,610,820,800),'InputSnapshot\n1 đến nhiều đầu vào mỗi lần tính'),
((980,610,1790,800),'ResultArtifact\n0 đến nhiều kết quả mỗi lần tính')],[(0,1),(0,2),(2,3),(2,4)],860)

def wireframe():
    im=Image.new('RGB',(1800,1180),'white'); d=ImageDraw.Draw(im)
    box(d,(10,10,1790,125),'MatrixLab     Tạo dự án   Mở   Lưu   Nhập tệp   Xuất báo cáo',size=40)
    box(d,(10,155,400,1030),'DỰ ÁN\n\nDanh sách ma trận\nA  3 × 3  đặc\nB  3 × 1  đặc\n\nThêm   Đổi tên   Xóa\n\nLịch sử tính toán',size=40)
    box(d,(430,155,1250,610),'CHI TIẾT MA TRẬN A\nTên [ A                  ]\nHàng [3]  Cột [3]\nBảng chỉnh sửa theo ô\n4       1       2\n1       3       0\n2       0       5',size=40)
    box(d,(1280,155,1790,610),'PHÉP TÍNH\n\nNhóm [Phân rã  v]\nPhương pháp [LU  v]\nĐầu vào [A  v]\n\n[Tính toán]',size=40)
    box(d,(430,640,1790,1030),'KẾT QUẢ\n\n[Bảng số] [Kiểm chứng] [Biểu đồ] [Giải thích]\n\nNhân tử và sai số tái tạo\n\n[Lưu thành ma trận]  [Xuất kết quả]',size=40)
    box(d,(10,1060,1790,1170),'Trạng thái tác vụ   |   Thời gian   |   Cảnh báo và thông tin backend',size=40)
    path=ASSETS/'workspace-wireframe.png'; im.save(path); return path
wire=wireframe()

doc=Document()
sec=doc.sections[0]
sec.page_width=Cm(21); sec.page_height=Cm(29.7)
sec.top_margin=Cm(2); sec.bottom_margin=Cm(2); sec.left_margin=Cm(2.5); sec.right_margin=Cm(2)
for style in doc.styles:
    if style.type in (1,2):
        style.font.name='Times New Roman'; style.font.size=Pt(14); style.font.color.rgb=RGBColor(0,0,0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Times New Roman')
    for pp in style.element.findall(qn('w:pPr')):
        for border in list(pp.findall(qn('w:pBdr'))): pp.remove(border)
normal=doc.styles['Normal']; normal.paragraph_format.space_after=Pt(6); normal.paragraph_format.line_spacing=1.12
for name in ['Title','Subtitle','Heading 1','Heading 2','Heading 3']:
    doc.styles[name].font.size=Pt(14)
    doc.styles[name].font.bold=(name!='Subtitle')
    doc.styles[name].paragraph_format.space_before=Pt(9)
    doc.styles[name].paragraph_format.space_after=Pt(7)
    pp=doc.styles[name].element.find(qn('w:pPr'))
    if pp is not None:
        for border in list(pp.findall(qn('w:pBdr'))): pp.remove(border)
header=sec.header.paragraphs[0]; header.text='MATRIXLAB    |    HỒ SƠ KHẢO SÁT VÀ THIẾT KẾ'
header.paragraph_format.space_after=Pt(0)
footer=sec.footer.paragraphs[0]; footer.alignment=WD_ALIGN_PARAGRAPH.RIGHT
footer.add_run('Trang ')
field=OxmlElement('w:fldSimple'); field.set(qn('w:instr'),'PAGE'); footer._p.append(field)
doc.core_properties.title='Hồ sơ khảo sát phân tích và thiết kế MatrixLab'
doc.core_properties.author='Nhóm đồ án OOP'

def p(text='',bold=False):
    a=doc.add_paragraph(); a.add_run(text).bold=bold; return a
def h(text,level=1): return doc.add_heading(text,level)
def page(title): doc.add_page_break(); h(title)
def pic(path,width=16.1):
    a=doc.add_paragraph(); a.alignment=WD_ALIGN_PARAGRAPH.CENTER
    a.add_run().add_picture(str(path),width=Cm(width))
def table(headers,rows,widths=None):
    t=doc.add_table(rows=1,cols=len(headers)); t.style='Table Grid'; t.autofit=False
    if widths:
        for c,w in zip(t.columns,widths): c.width=Cm(w)
    for index,(cell,text) in enumerate(zip(t.rows[0].cells,headers)):
        if widths: cell.width=Cm(widths[index])
        cell.text=text
        for r in cell.paragraphs[0].runs: r.bold=True
        shade=OxmlElement('w:shd'); shade.set(qn('w:fill'),'E8EEF3'); cell._tc.get_or_add_tcPr().append(shade)
    prop=OxmlElement('w:tblHeader'); t.rows[0]._tr.get_or_add_trPr().append(prop)
    for row in rows:
        cells=t.add_row().cells
        if widths:
            for c,w in zip(cells,widths): c.width=Cm(w)
        for c,value in zip(cells,row):
            c.text=str(value)
            for para in c.paragraphs:
                para.paragraph_format.space_after=Pt(3); para.paragraph_format.space_before=Pt(2)
                para.paragraph_format.line_spacing=1.0
        pr=OxmlElement('w:cantSplit'); t.rows[-1]._tr.get_or_add_trPr().append(pr)
    p()
    return t

title=doc.add_paragraph('HỒ SƠ KHẢO SÁT PHÂN TÍCH VÀ THIẾT KẾ MATRIXLAB','Title'); title.alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Đề tài 52  Ứng dụng khoa học tính toán',True).alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Ứng dụng tính toán đại số tuyến tính\nMa trận thưa  Phân rã LU QR SVD  Trị riêng').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Môn học Lập trình hướng đối tượng\nNhóm thực hiện 2 thành viên\nPhiên bản thiết kế 1.0\nNgày lập 17 tháng 11 năm 2026').alignment=WD_ALIGN_PARAGRAPH.CENTER
h('Mục đích tài liệu',2)
p('Tài liệu chốt phương án khảo sát, phạm vi sản phẩm, bộ công nghệ và thiết kế mục tiêu của MatrixLab dựa trên GOAL.md. Đây là cơ sở để nhóm triển khai, giải thích thiết kế OOP và nghiệm thu từng chức năng cấp lá.')
p('Quyết định chính: phát triển ứng dụng desktop Python dùng PySide6 và Qt Widgets, tính toán bằng NumPy và SciPy; bổ sung SPQR cho QR thưa. Khảo sát chính là MatrixCalc.net. Giao diện tổ chức theo Master–Detail và một vùng tác vụ tính toán có kiểm chứng.')
p('Tài liệu mô tả thiết kế đích. Mã nguồn hiện có chưa được xác nhận đáp ứng thiết kế này; không có kết quả kiểm thử ứng dụng nào được tuyên bố trong hồ sơ. Việc lập hồ sơ không tự khởi động lại giai đoạn cài đặt.',True)

page('Danh mục nội dung')
for text in ['1 Cơ sở và kết luận khảo sát','2 Phạm vi và yêu cầu hệ thống mới','3 Bộ công nghệ được chốt','4 Cây phân cấp chức năng','5 Kiến trúc và thiết kế OOP','6 Mô hình dữ liệu và lưu trữ','7 Thiết kế giao diện và điều khiển','8 Coding convention và Solution convention','9 Kế hoạch kiểm thử theo mục tiêu cấp lá','10 Điều kiện chuyển giai đoạn và tài liệu tham khảo']:
    p(text)
h('Quy ước đọc tài liệu',2)
p('Mã F1 đến F8 là nhóm chức năng; mã F1.1, F1.2 và tương tự là cấp lá. Mã UI định danh màn hình; TC định danh ca kiểm thử. Các sơ đồ thể hiện phương án thiết kế mới, không phải sơ đồ trích từ mã hiện hành.')
p('Thông tin khảo sát được phân biệt thành: công bố của hệ thống, nhận định phân tích của nhóm và nội dung chưa thử nghiệm. Trạng thái Chưa thực hiện trong kiểm thử là trạng thái kế hoạch, không đồng nghĩa Đạt.')
p('Font của hồ sơ Word là Times New Roman cỡ 14, kể cả tiêu đề và bảng. Phông chữ ứng dụng được quy định riêng tại phần giao diện để phù hợp thao tác bảng số.')

page('1 Cơ sở và kết luận khảo sát')
h('1.1 Đối tượng và phương pháp',2)
p('Người dùng mục tiêu là sinh viên học đại số tuyến tính hoặc phương pháp tính và giảng viên chuẩn bị ví dụ. Nhóm cần một công cụ thao tác trực tiếp, giải thích được đầu ra, xử lý ma trận thưa và lưu lại thực nghiệm. Đây là giả định thiết kế cần được kiểm tra trong đánh giá khả dụng sau này.')
p('Phương pháp hiện tại là khảo sát tài liệu và trang chức năng công khai ngày 17/11/2026. Chưa phỏng vấn người dùng và chưa kiểm thử tương tác đầy đủ các hệ thống đối chiếu. Không suy diễn việc thiếu mô tả trong tài liệu thành thiếu chức năng.')
table(['Hệ thống','Vai trò trong khảo sát'],[
('MatrixCalc.net','Đối tượng khảo sát chính: công cụ nhập ma trận và tính toán trực tiếp trên trình duyệt [S1, S2].'),
('MatrixCalc.org','Đối chiếu bổ sung về nhập biểu thức và phép phân rã; là website khác MatrixCalc.net [S3].'),
('GNU Octave','Đối chiếu năng lực số học và ma trận thưa; không dùng để tuyên bố thiếu LU, QR, SVD [S4].')],[4.2,12.3])
h('1.2 Quy trình của hệ thống đối chiếu',2)
p('Người dùng chọn kích thước A và B, nhập các phần tử, chọn phép toán, xem kết quả và mở lời giải từng bước khi được hỗ trợ. Các điểm mạnh cần kế thừa là thao tác không cần lập trình, có giải thích toán học và không yêu cầu tài khoản [S1, S2].')

page('1.3 Hạn chế và cơ hội cải tiến')
table(['Căn cứ khảo sát','Tác động và cải tiến'],[
('Tối đa 50 × 50 theo FAQ [S1].','Giới hạn dữ liệu thực nghiệm; dùng lưu trữ thưa, bảng ảo và kiểm soát tài nguyên thay vì hứa kích thước vô hạn.'),
('Lời giải từng bước tối đa 8 × 8 [S1].','Không phù hợp hiển thị mọi bước cho bài lớn. Giữ minh họa LU nhỏ; bài lớn trả nhân tử, sai số và tóm tắt.'),
('FAQ nói đóng tab làm mất dữ liệu; có chia sẻ bằng liên kết [S1].','Bổ sung dự án lưu trên máy và khôi phục phiên; không khẳng định hệ thống không thể chia sẻ phép tính.'),
('Không có từng bước trị riêng theo FAQ [S1].','Bổ sung kiểm chứng phần dư và thông tin hội tụ khi backend cung cấp; không tạo các bước giả cho thuật toán thư viện.'),
('Danh sách 10 ngôn ngữ không có tiếng Việt [S2].','Giao diện tiếng Việt, thuật ngữ Anh kèm theo tại trợ giúp và kết quả.')],[7.0,9.5])
p('Các khoảng trống chưa xác minh: QR/SVD hiện hành, nhập MTX, quản lý CSR/CSC và báo cáo thực nghiệm. Đây là nhu cầu mở rộng của MatrixLab, chưa phải bằng chứng MatrixCalc.net hoàn toàn thiếu các chức năng đó.')
p('Không có căn cứ để kết luận MatrixLab nhanh hơn hoặc chính xác hơn hệ thống đối chiếu. So sánh hiệu năng chỉ được báo cáo sau khi đo trên cùng đầu vào và công bố điều kiện chạy.')

page('2 Phạm vi và yêu cầu hệ thống mới')
h('2.1 Phạm vi sản phẩm',2)
p('Chốt sản phẩm desktop cục bộ phục vụ học tập và thực nghiệm đại số tuyến tính. Một người dùng làm việc trên dự án chứa nhiều ma trận có tên, chạy phép toán, kiểm chứng, trực quan và xuất kết quả. Không giới hạn thiết kế theo bảy ngày.')
p('Phạm vi gồm F1 đến F8 ở phần 4. Hỗ trợ số thực và số phức hữu hạn; ma trận đặc và ma trận thưa; giải hệ nhiều vế phải; phân biệt toàn bộ phổ và một phần phổ. QR thưa là yêu cầu của bản đầy đủ và phải vượt qua cổng backend trước nghiệm thu.')
p('Ngoài phạm vi phiên bản này: tài khoản và phân quyền, cộng tác trực tuyến, tính toán GPU/phân tán, đại số ký hiệu tổng quát, OCR ảnh ma trận và chatbot tích hợp. Những chức năng này không cần cho mục tiêu môn học hiện tại.')
h('2.2 Quy tắc dữ liệu',2)
p('Ma trận không rỗng, kích thước nguyên dương. Không chấp nhận NaN hoặc vô cực. Ô trống khi đang nhập được coi là chưa hoàn tất, không tự đổi thành 0. Nhập COO phải khai báo gốc chỉ số 0 hoặc 1; tọa độ trùng được cộng gộp sau khi thông báo. Số 0 tường minh trong dạng thưa được loại bỏ.')
p('Tên ma trận dài 1–64 ký tự, duy nhất trong dự án sau khi bỏ khoảng trắng đầu/cuối và so sánh không phân biệt hoa thường. Liên kết dùng UUID, không dùng tên hiển thị. Đầu vào của lần tính là bản chụp bất biến.')
h('2.3 Yêu cầu chất lượng',2)
p('Tính toán không khóa vòng sự kiện giao diện. Tác vụ báo trạng thái và lỗi có thể xử lý. Lưu dự án nguyên tử; tệp lỗi không phá phiên đang mở. Sai số hiển thị không thay đổi dữ liệu gốc. Tất cả chức năng cấp lá phải có mục tiêu và bằng chứng nghiệm thu.')

page('3 Bộ công nghệ được chốt')
table(['Thành phần','Quyết định và vai trò'],[
('Python 3.12 64 bit','Baseline triển khai ban đầu; khóa bản vá và phụ thuộc sau kiểm chứng tích hợp, không tự nâng phiên bản trong bản phát hành.'),
('PySide6 và Qt Widgets','Ứng dụng desktop, bảng Model/View, form và signal/slot. Qt Designer thiết kế các form .ui [S5].'),
('NumPy và SciPy','Mảng đặc, CSR/CSC, LU/QR/SVD, trị riêng, giải hệ và đọc Matrix Market [S6, S7].'),
('scikit-sparse 0.5 và SuiteSparse SPQR','Adapter QR thưa. Tài liệu có sksparse.spqr; cần kiểm chứng bộ gói thực tế trên Windows trước khi khóa bản phát hành [S8].'),
('Matplotlib','Nhúng FigureCanvasQTAgg, cấu trúc thưa, phổ kỳ dị và đồ thị thực nghiệm [S9].'),
('pytest và pytest-qt','Kiểm thử số học, nghiệp vụ, lưu trữ và tương tác Qt; không so sánh vòng tròn cùng hàm backend.'),
('Jupyter Notebook','Thử nghiệm và lưu phân tích; không làm giao diện chính của sản phẩm.'),
('PyInstaller','Đóng gói Windows; xây dựng và thử trên máy đích sạch. Không giả định biên dịch chéo [S10].')],[4.8,11.7])
p('Chốt thêm: Git quản lý phiên bản; Ruff định dạng và lint; mypy kiểm tra kiểu; logging chuẩn của Python. Tệp dự án ZIP gồm manifest JSON và payload ma trận; không cần máy chủ hoặc cơ sở dữ liệu SQL.')

page('3.1 Chính sách backend và tài nguyên')
table(['Bài toán','Backend và quy tắc'],[
('LU','Đặc: scipy.linalg.lu. Thưa vuông: splu; lưu hoán vị hàng/cột và quy ước tái tạo.'),
('QR','Đặc: scipy.linalg.qr. Thưa: SPQR; tránh dựng Q tường minh lớn, dùng toán tử Q khi có thể.'),
('SVD','Đặc: scipy.linalg.svd, dạng rút gọn mặc định nhưng đủ phổ. Thưa: svds, lựa chọn k theo ràng buộc solver.'),
('Trị riêng','Đặc: eig hoặc eigh khi đủ điều kiện. Thưa: eigs/eigsh; ghi rõ phần phổ và trạng thái hội tụ.'),
('Giải hệ','Đặc: solve/lstsq. Thưa: spsolve, GMRES, CG khi Hermitian xác định dương; LSQR/LSMR cho bình phương tối thiểu.')],[4,12.5])
p('Chính sách tài nguyên: ước lượng bộ nhớ đầu vào, đầu ra và workspace trước chạy; ngân sách ban đầu 512 MiB mỗi tác vụ là tham số cấu hình cần hiệu chỉnh. Chặn chuyển đặc khi vượt ngân sách. Không cam kết thời gian hay kích thước tối đa khi chưa đo trên máy tham chiếu.')
p('Tác vụ thư viện dài chạy ở tiến trình worker do TaskService quản lý; luồng Qt điều phối truyền trạng thái. Tác vụ ngắn có thể dùng QThreadPool. Không cập nhật widget từ worker. Hủy bằng kết thúc tiến trình có kiểm soát, không ghi dữ liệu dự án từ worker; mọi đầu ra chỉ được nhận sau kiểm tra ID tác vụ.')
p('Cổng QR thưa: chạy tái tạo, hoán vị, bài chữ nhật/thiếu hạng, bộ nhớ và đóng gói. Nếu SPQR chưa hoạt động, F4.2 chưa đạt cho bản đầy đủ; không âm thầm hạ yêu cầu hoặc gắn nhãn QR thưa cho QR đặc.')

page('4 Cây phân cấp chức năng')
p('Sơ đồ tổng quan dành cho người đọc xác định phạm vi. Các đường nối là quan hệ phân rã chức năng, không biểu diễn thứ tự chạy. Cấp lá và tiêu chí nghiệm thu được trình bày ở các trang tiếp theo.')
pic(overview)
p('Hình 1  Tám nhóm chức năng của MatrixLab').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Cây có 30 chức năng cấp lá. Không tách nút bấm thành chức năng nghiệp vụ nếu nó chỉ là một bước thao tác. Những lựa chọn thuật toán bên trong cùng cấp lá vẫn phải có ca kiểm thử riêng cho từng biến thể đã công bố hỗ trợ.')

for gid,name,leaves in groups:
    page(f'4.{gid[1:]} {gid} {name}')
    pic(ASSETS/f'tree-{gid}.png',width=16.1)
    table(['Mã lá','Mục tiêu và tiêu chí đạt'],[(f'{gid}.{i+1}',goal) for i,(_,goal) in enumerate(leaves)],[2.1,14.4])

page('5 Kiến trúc và thiết kế OOP')
p('Sơ đồ kiến trúc đích dành cho nhóm triển khai. Đường nối thể hiện hướng điều phối; các adapter hạ tầng thực thi hợp đồng do lõi định nghĩa, tránh để domain phụ thuộc PySide6 hoặc hệ thống tệp.')
pic(arch,width=14.5)
p('Hình 2  Phân tầng giao diện nghiệp vụ miền và hạ tầng').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Presentation chỉ nhận thao tác và hiển thị trạng thái. Application điều phối use case và tác vụ. Domain định nghĩa ma trận, yêu cầu tính và kết quả. Infrastructure bọc SciPy/SPQR, hệ thống tệp và tiến trình. Composition root tạo và kết nối các thành phần.')

page('5.1 Mô hình lớp và trách nhiệm')
p('Mô hình lớp thiết kế dùng hai phân cấp độc lập. Đường từ lớp cha xuống lớp con trong hình là kế thừa; quan hệ sử dụng được mô tả bên dưới để tránh nhầm với quan hệ thực thể lưu trữ.')
pic(classes,width=14.3)
p('Hình 3  Phân cấp mô hình ma trận và chiến lược phép toán').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Matrix cung cấp shape, dtype, thao tác nhân vector và chuyển đổi có ngân sách. DenseMatrix/SparseMatrix đóng gói dữ liệu; không cho giao diện sửa buffer trực tiếp. MatrixOperation định nghĩa validate, execute, verify; các lớp cụ thể dùng backend được truyền vào.')
p('CalculationService kết hợp MatrixOperation với TaskService và VerificationService. ProjectRepository quản lý dữ liệu lưu; MatrixTableModel ánh xạ ma trận vào QTableView. CalculationRun chứa bản chụp, cấu hình và ResultArtifact.')

page('5.2 Luồng tính toán và trạng thái')
table(['Bước','Trách nhiệm'],[
('1 Nhận yêu cầu','Đọc ID ma trận, phép toán, solver và tham số; kiểm tra trường bắt buộc.'),
('2 Kiểm tra','Kiểm tra kích thước, điều kiện toán học, khả năng backend và tài nguyên.'),
('3 Chụp đầu vào','Tạo snapshot bất biến và mã tác vụ; ghi phiên bản thư viện, seed, thời điểm.'),
('4 Thực hiện','Gửi worker; UI nhận trạng thái. Sửa ma trận hiện tại không làm đổi snapshot.'),
('5 Kiểm chứng','Tính chỉ số phù hợp; phân biệt sai số thuật toán và sai số xấp xỉ.'),
('6 Ghi nhận','Lưu run hoàn tất hoặc thất bại; chỉ nhận kết quả đúng task_id, hiển thị cảnh báo.'),
('7 Hủy và đóng','Yêu cầu dừng worker; chờ xác nhận đã dừng trước giải phóng hoặc đóng ứng dụng.')],[4.2,12.3])
p('Trạng thái thiết kế: Draft → Validating → Queued → Running → Verifying → Succeeded. Nhánh lỗi chuyển Failed; yêu cầu hủy chuyển Cancelling → Cancelled. Tác vụ thư viện không cung cấp tiến độ dùng thanh tiến độ không xác định; không hiển thị phần trăm giả.')
p('Sai sót đầu vào được báo ngay cạnh trường. Lỗi nghiệp vụ dùng thông điệp dễ hiểu. Nhật ký giữ chi tiết kỹ thuật theo run_id, không hiển thị traceback cho người dùng thông thường. Không bắt mọi ngoại lệ rồi tiếp tục như đã tính thành công.')

page('6 Mô hình dữ liệu và lưu trữ')
p('Đây là mô hình thực thể logic cho tệp dự án, không yêu cầu hệ quản trị cơ sở dữ liệu. Mỗi nhãn mô tả số lượng bản ghi con trên một bản ghi cha.')
pic(erd,width=15)
p('Hình 4  Quan hệ dữ liệu của một dự án').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Project có 0..n MatrixRecord và 0..n CalculationRun. Mỗi run có 1..n InputSnapshot và 0..n ResultArtifact; run thất bại có thể chưa có kết quả. Snapshot lưu dữ liệu độc lập nên vẫn xem lại được khi MatrixRecord bị xóa.')
p('Quan hệ nhiều–nhiều giữa ma trận và lần tính được biểu diễn bằng đầu vào có vai trò. InputSnapshot lưu run_id, source_matrix_id tùy chọn, vai trò A/B, phiên bản dữ liệu và checksum; không chỉ lưu một liên kết đến ma trận có thể thay đổi.')

page('6.1 Thuộc tính và định dạng dự án')
table(['Thực thể','Thuộc tính chính'],[
('Project','id, name, schema_version, created_at, modified_at, settings.'),
('MatrixRecord','id, name, description, shape, dtype, storage, payload_path, checksum, source, revision.'),
('CalculationRun','id, operation, solver, parameters, seed, started_at, duration, status, backend_versions, warnings.'),
('InputSnapshot','id, run_id, role, source_matrix_id, source_revision, payload_path, checksum.'),
('ResultArtifact','id, run_id, name, kind, payload_path, metrics, verification_status.')],[4.7,11.8])
p('Tệp .matrixlab là ZIP với manifest.json theo schema có phiên bản, arrays/*.npy cho dữ liệu đặc và sparse/*.npz cho CSR/CSC. Tải NumPy với allow_pickle=False. Khi nhập ZIP phải chặn đường dẫn vượt thư mục, kiểm tra kích thước giải nén và checksum; không thực thi nội dung tệp.')
p('Lưu qua tệp tạm cùng ổ đĩa, kiểm tra hoàn tất rồi thay thế nguyên tử; tự lưu tách khỏi tệp người dùng. Khi mở phải xác thực đầy đủ vào vùng tạm trước khi thay phiên hiện tại. Dự án không hỗ trợ hai tiến trình ghi đồng thời; phát hiện khóa và cho mở chỉ đọc.')
p('CSV dùng dấu phẩy, dấu chấm thập phân và j cho số phức; MTX theo Matrix Market; NPZ dành cho dữ liệu thưa. Dữ liệu minh họa phải ghi nguồn hoặc công thức sinh và seed. Báo cáo xuất HTML có thể mở offline, không tự chạy nội dung người dùng nhập.')

page('7 Thiết kế giao diện và điều khiển')
p('Chốt bố cục desktop Master–Detail: danh sách ma trận và lịch sử bên trái; chi tiết ma trận ở giữa; cấu hình phép toán bên phải; kết quả bên dưới. Các vùng co giãn bằng splitter. Phác thảo dưới đây là thiết kế đích, không phải ảnh chụp ứng dụng đã hoàn thành.')
pic(wire)
p('Hình 5  Phác thảo không gian làm việc chính').alignment=WD_ALIGN_PARAGRAPH.CENTER
p('Màn hình UI01 quản lý dự án; UI02 danh mục ma trận; UI03 tạo/sửa/nhập ma trận; UI04 cấu hình phép tính; UI05 kết quả và kiểm chứng; UI06 lịch sử/thực nghiệm/báo cáo. Mỗi màn hình có ID ổn định để liên kết đặc tả và ca kiểm thử.')
p('Google Stitch chỉ dùng tham khảo hoặc tạo phương án mockup; UI UX Pro Max cung cấp hướng dẫn UX. Không có mẫu Stitch cụ thể được chọn trong hồ sơ này. Thiết kế Qt được đánh giá theo thao tác thật của ứng dụng bảng số.')

page('7.1 Style và typography của ứng dụng')
table(['Hạng mục','Quy ước được chốt'],[
('Phong cách','Workspace dữ liệu rõ ràng, nền sáng, panel cân đối, ít trang trí; không dùng animation cản trở nhập liệu.'),
('Font UI','Segoe UI trên Windows; fallback Noto Sans. Nội dung 11 pt, nhãn/tiêu đề nhóm 12 pt, tiêu đề màn hình 16 pt; kiểm tra dấu tiếng Việt và DPI.'),
('Số liệu','Bảng số dùng chữ số đồng độ rộng khi font hỗ trợ; căn phải, hiển thị dạng khoa học khi cần. Giữ chính xác nội bộ.'),
('Màu','Nền #F8FAFC; panel #FFFFFF; chữ #0F172A; màu chính #0F766E; lỗi #B91C1C; cảnh báo #92400E. Màu luôn kèm nhãn hoặc biểu tượng.'),
('Khoảng cách','Lưới 8 DIP; khoảng 8/16/24; control cao tối thiểu 32 DIP; bo góc 6 DIP. Hỗ trợ phóng to chữ và DPI 100–200%.'),
('Khả dụng','Focus nhìn thấy; nhãn gắn với control; Tab theo luồng đọc; không dựa riêng vào hover. Kiểm tra tương phản chữ ít nhất 4.5:1.'),
('Màn hình','Thiết kế ở 1440 × 900; kiểm thử từ 1280 × 720. Khi thiếu chỗ, thu gọn panel và cuộn vùng dữ liệu, không cắt nhãn.')],[4,12.5])
p('Times New Roman 14 là chuẩn của hồ sơ Word. Font UI tách riêng nhằm giữ tính dễ đọc trong điều khiển desktop. Hướng dẫn UI UX Pro Max về dashboard và lỗi cạnh trường được điều chỉnh cho Qt; không áp dụng mẫu landing page hoặc menu bán hàng vào ứng dụng.')

page('7.2 Đặc tả textbox và ô nhập số')
table(['Control và dữ liệu','Ràng buộc và tương tác'],[
('matrix_name_edit\nQLineEdit','Tên 1–64 ký tự, duy nhất; kiểm tra khi rời ô và khi lưu; lỗi ngay dưới ô, giữ nguyên nội dung để sửa.'),
('description_edit\nQPlainTextEdit','Ghi chú nhiều dòng, tối đa 2000 ký tự; văn bản thuần, không diễn giải HTML.'),
('rows_spin và cols_spin\nQSpinBox','Số nguyên dương; mặc định 3. Giới hạn bởi ngân sách tài nguyên, không nhập qua textbox tự do.'),
('matrix_table\nQTableView và delegate','Mỗi ô chấp nhận số thực/phức hữu hạn và ký hiệu khoa học. Không dùng một widget textbox riêng cho mọi ô.'),
('paste_text_edit\nQPlainTextEdit','Chỉ trong hộp thoại dán dữ liệu; xem trước kích thước và dấu phân cách trước Áp dụng.'),
('tolerance_edit\nQLineEdit có validator','Cho dạng 1e-8; số dương hữu hạn. Bản nháp như 1e- không bị báo lỗi liên tục khi người dùng đang gõ.'),
('max_iter_spin và k_spin\nQSpinBox','Số nguyên; max_iter mặc định 1000; k tính theo backend và n, không cắt ngầm về giá trị khác.')],[5.3,11.2])
p('Chính sách nhập chung: nhãn luôn nhìn thấy, placeholder chỉ là ví dụ. Không dùng eval để đọc số hoặc biểu thức. Chấp nhận i hoặc j ở lớp phân tích đầu vào nhưng chuẩn hóa thành j khi lưu. Dấu phẩy thập phân không được lẫn với dấu phân cách CSV; thông báo quy ước ở hộp nhập.')

page('7.3 Đặc tả combo box và trạng thái form')
table(['Control','Quy tắc lựa chọn'],[
('operation_group_combo','Chọn nhóm nghiệp vụ; danh sách ngắn, không cho nhập giá trị tùy ý.'),
('operation_combo','Chỉ liệt kê phép toán thuộc nhóm; thay đổi phép toán cập nhật các trường tham số liên quan.'),
('input_a_combo và input_b_combo','Chọn theo UUID; hiển thị tên, kích thước và kiểu. Có tìm kiếm. Ma trận không tương thích vẫn có lý do rõ ràng, không tự chọn thay.'),
('solver_combo','Các backend thực sự sẵn sàng. Backend thiếu bị vô hiệu hóa và giải thích cách khắc phục; không nhận lựa chọn thành công giả.'),
('storage_radio','Hai chế độ Đặc/Thưa hiển thị bằng radio. Chuyển kiểu có xem trước dung lượng; không đổi ngầm khi chọn phép toán.'),
    ('show_steps_check','Bật minh họa LU nhỏ; độc lập với kết quả số. Vô hiệu hóa có lý do khi bài lớn hoặc backend không cung cấp bước.')],[6,10.5])
p('Trước tính: báo trường thiếu và focus vào lỗi đầu tiên. Khi chạy: vô hiệu nút gửi trùng, cho xem dữ liệu và kết quả cũ; thay đầu vào tạo bản nháp mới. Khi xong: kết quả gắn nhãn run và thời điểm. Khi lỗi: giữ đầu vào và cung cấp hành động sửa. Khi hủy: không đưa đầu ra chưa hoàn tất vào lịch sử thành công.')
p('Phím tắt: Ctrl+N tạo dự án; Ctrl+O mở; Ctrl+S lưu; Ctrl+Enter tính khi form hợp lệ; Esc đóng hộp thoại hoặc yêu cầu hủy có xác nhận. Không gán Delete toàn cục để xóa ma trận khi đang sửa ô.')

page('8 Coding convention và Solution convention')
table(['Đối tượng','Chuẩn và ví dụ'],[
('Package và module','snake_case, chữ ASCII: matrixlab, calculation_service.py.'),
('Lớp','PascalCase: DenseMatrix, CalculationService, ProjectRepository.'),
('Hàm và biến','snake_case: validate_input, matrix_id; dùng tên theo ý nghĩa, tránh a1/temp2 ngoài phạm vi thuật toán ngắn.'),
('Hằng và enum','UPPER_SNAKE_CASE cho hằng; enum có tên trạng thái rõ ràng: RunStatus.SUCCEEDED.'),
('Control','Tên theo vai trò và loại: matrix_name_edit, input_a_combo, calculate_button; không dùng textBox1 hoặc comboBox2.'),
('Test','test_<hành_vi>; metadata leaf_id liên kết F*. Test số học dùng bất biến/toán học hoặc đáp án độc lập.'),
('Mã và tài liệu','Tên API tiếng Anh; nhãn UI tiếng Việt. Comment giải thích lý do, không lặp lại câu lệnh.')],[4.5,12])
p('Theo PEP 8 với dòng tối đa 100 ký tự; Ruff format/lint là cổng tự động. API công khai có type hint và docstring mô tả shape, dtype, ngoại lệ và quy ước hoán vị. Bắt ngoại lệ cụ thể ở biên use case; giữ nguyên nguyên nhân cho logging. Không hardcode đường dẫn tuyệt đối hoặc phiên bản máy cá nhân.')
p('Không thêm lớp chỉ để tăng số lượng. Dùng kế thừa khi hợp đồng thay thế được; composition cho backend và dịch vụ. Domain không import Qt. ViewModel không gọi trực tiếp scipy.linalg. Lưu cấu hình qua đối tượng cấu hình có kiểm tra, không qua biến toàn cục tùy ý.')

page('8.1 Cấu trúc solution và quản lý thay đổi')
table(['Thư mục hoặc tệp','Trách nhiệm'],[
('pyproject.toml và lockfile','Metadata, dependencies, công cụ lint/type/test; khóa bản chính xác của bản phát hành.'),
('src/matrixlab/domain','Matrix, Operation, Result, quy tắc và ngoại lệ miền.'),
('src/matrixlab/application','Use case, TaskService, VerificationService, hợp đồng repository/backend.'),
('src/matrixlab/infrastructure','Adapter SciPy/SPQR, worker process, tệp dự án, import/export và logging.'),
('src/matrixlab/presentation','View, ViewModel, model bảng, delegate, form .ui và tài nguyên .qrc.'),
('src/matrixlab/bootstrap.py','Composition root nối adapter với use case và UI; điểm vào ứng dụng.'),
('tests/unit và integration','Kiểm tra domain, adapter và vòng lưu/mở; không dùng dữ liệu mạng cho test bắt buộc.'),
('tests/ui và acceptance','Kiểm tra control, luồng UI, truy vết F1.1 đến F8.3.'),
('docs và datasets','Thiết kế, sơ đồ, biên bản đo; dữ liệu nhỏ có nguồn/seed và giấy phép.'),
('packaging','Spec đóng gói, tài nguyên, giấy phép phụ thuộc và hướng dẫn phát hành.')],[6,10.5])
p('Nhánh Git dùng codex/ hoặc feature/ theo quy ước nhóm; commit ghi mục đích và mã chức năng. Review kiểm tra phạm vi, nghiệp vụ, UI, test và nguồn thư viện. Thay đổi cây chức năng phải cập nhật đặc tả, bảng truy vết và tiêu chí nghiệm thu cùng lần sửa. Không coi cấu trúc mã hiện hành là đã phù hợp solution đích này.')

page('9 Kế hoạch kiểm thử theo mục tiêu cấp lá')
p('Nguyên tắc nghiệm thu: kiểm thử toàn bộ 30 cấp lá và tất cả biến thể được công bố hỗ trợ. Bảng mục tiêu ở phần 4 là oracle nghiệp vụ; mỗi lá có tối thiểu ca hợp lệ, dữ liệu sai, biên và xử lý lỗi thích hợp. Kiểm thử tích hợp xác nhận luồng hoàn chỉnh; không chỉ kiểm tra hàm thư viện có trả dữ liệu.')
table(['Nhóm','Bộ kiểm tra bắt buộc'],[
('F1 và F2','Lưu/mở vòng tròn đặc/thưa/phức; Unicode, tọa độ trùng, tệp hỏng, tệp quá lớn, lỗi ghi; khôi phục sau đóng bất thường.'),
('F3 và F4','Bài có đáp án biết trước, ma trận chữ nhật, 0, suy biến, gần suy biến, cần pivot; chuẩn tái tạo và trực chuẩn.'),
('F5 và F6','Phổ phức, bội trị riêng, ma trận Hermitian, nhiều vế phải, thiếu hạng, không hội tụ, k ngoài miền; kiểm tra phần dư/điều kiện tối ưu.'),
('F7','Nhãn và trục đúng dữ liệu, không bịa điểm/vòng lặp; đối chiếu bước LU, cấu trúc thưa và hoán vị.'),
('F8','Snapshot bất biến, phép đo tái lập cùng cấu hình, HTML mở offline và CSV đọc lại đúng.')],[3,13.5])
p('Sai số số học được đánh giá bằng chuẩn và dung sai tuyệt đối/tương đối theo bài toán, dtype và điều kiện số. Không buộc mọi ma trận đạt một ngưỡng cố định. Bài chuẩn điều kiện tốt float64 dùng rtol 1e-10, atol 1e-12 làm mốc ban đầu; trường hợp khó có tiêu chí riêng và cảnh báo.')

page('9.1 Kiểm chứng toán học và bằng chứng')
table(['Phép tính','Oracle kiểm thử'],[
('LU và QR','So sánh tái tạo với A sau đúng hoán vị; QR dùng chuyển vị liên hợp khi dữ liệu phức.'),
('SVD đủ phổ','Tái tạo U nhân Sigma nhân V liên hợp chuyển vị; kiểm tra trực chuẩn và giá trị kỳ dị không âm.'),
('SVD một phần','Kiểm tra A nhân v gần sigma nhân u và A liên hợp chuyển vị nhân u gần sigma nhân v. Sai số tái tạo cắt hạng không mặc nhiên là lỗi solver.'),
('Trị riêng','Kiểm tra A nhân v gần lambda nhân v theo chuẩn hóa phù hợp. Không so sánh dấu hoặc từng vector trong không gian riêng bội.'),
('Giải hệ','Kiểm tra phần dư và sai số ngược chuẩn hóa theo A, x và b; cảnh báo điều kiện số.'),
('Bình phương tối thiểu','Kiểm tra phần dư và A liên hợp chuyển vị nhân phần dư gần 0; trường hợp thiếu hạng kiểm tra loại nghiệm đã công bố.')],[4,12.5])
p('Mỗi bản ghi kiểm thử lưu leaf_id, case_id, phiên bản build, tiền điều kiện, dữ liệu, thao tác, kết quả mong đợi, thực tế, log/ảnh/báo cáo và trạng thái. Các trạng thái: Chưa thực hiện, Đạt, Không đạt, Bị chặn. Chỉ Đạt được tính hoàn thành.')
p('Ví dụ định danh: TC-F4.2-01 kiểm tra QR đặc chữ nhật; TC-F4.2-02 kiểm tra SPQR có hoán vị; TC-F4.2-03 kiểm tra thiếu backend. Ca thiếu backend báo lỗi đúng không thay thế bằng chứng QR thưa chạy đúng.')

page('9.2 Truy vết đủ các chức năng cấp lá')
rows=[]
for gid,name,leaves in groups:
    for i,(label,_) in enumerate(leaves):
        code=f'{gid}.{i+1}'
        rows.append((code,label,f'TC-{code}-*','Chưa thực hiện'))
table(['Mã','Chức năng','Nhóm ca kiểm thử','Trạng thái'],rows[:16],[1.7,6.2,4,4.6])
page('9.3 Truy vết các chức năng cấp lá tiếp theo')
table(['Mã','Chức năng','Nhóm ca kiểm thử','Trạng thái'],rows[16:],[1.7,6.2,4,4.6])
p('Tổng cộng 30 cấp lá. Mọi hàng hiện ở trạng thái Chưa thực hiện vì hồ sơ này chốt thiết kế và kế hoạch kiểm thử. Bằng chứng thực tế phải được ghi vào biên bản nghiệm thu sau triển khai.')

page('10 Điều kiện chuyển giai đoạn')
table(['Cổng','Điều kiện hoàn thành'],[
('G1 Khảo sát','Có nguồn, giới hạn đã xác minh và giả thuyết riêng; ghi nhận phản hồi người dùng khi có.'),
('G2 Thiết kế','Cây 30 lá, mục tiêu, backend, kiến trúc, dữ liệu, form và quy ước được rà soát nhất quán.'),
('G3 Khả thi công nghệ','Kiểm chứng Python/Qt/SciPy/SPQR trên Windows; khóa phụ thuộc; thử đóng gói QR thưa sớm.'),
('G4 Cài đặt','Từng lá có mã, kiểm tra đầu vào và tích hợp; không tự đánh dấu hoàn tất từ số lượng lớp hoặc màn hình.'),
('G5 Nghiệm thu','Toàn bộ cấp lá và biến thể đạt; kiểm thử hồi quy, DPI/bàn phím, lỗi tệp, tác vụ nền và bản đóng gói trên máy sạch.')],[4,12.5])
p('Phân công gợi ý cho hai thành viên: một người phụ trách domain/backend/kiểm chứng số học; một người phụ trách UI/lưu trữ/báo cáo. Hai người cùng thiết kế hợp đồng, review chéo và kiểm thử tích hợp. Không ấn định lịch bảy ngày trong phạm vi này.')
p('Trạng thái hồ sơ: đã chốt thiết kế baseline 1.0 theo yêu cầu lập tài liệu; các cổng khả thi và nghiệm thu là việc phải làm ở giai đoạn tiếp theo. Không tuyên bố đã có ứng dụng hoàn chỉnh. Mọi thay đổi phạm vi cần cập nhật GOAL.md, số lá và bảng truy vết tương ứng.')

page('Tài liệu tham khảo')
sources=[
('S1','MatrixCalc.net — trang chức năng và FAQ','https://matrixcalc.net/'),
('S2','MatrixCalc.net — giới thiệu và ngôn ngữ','https://matrixcalc.net/about'),
('S3','MatrixCalc.org — công cụ đối chiếu','https://matrixcalc.org/'),
('S4','GNU Octave — các phân rã ma trận','https://docs.octave.org/interpreter/Matrix-Factorizations.html'),
('S5','Qt for Python — Model View Programming','https://doc.qt.io/qtforpython-6/overviews/qtwidgets-model-view-programming.html'),
('S6','SciPy — đại số tuyến tính đặc','https://docs.scipy.org/doc/scipy/reference/linalg.html'),
('S7','SciPy — đại số tuyến tính thưa','https://docs.scipy.org/doc/scipy/reference/sparse.linalg.html'),
('S8','scikit-sparse — SPQR','https://scikit-sparse.readthedocs.io/en/latest/reference/spqr.html'),
('S9','Matplotlib — nhúng vào Qt','https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_qt_sgskip.html'),
('S10','PyInstaller — hướng dẫn đóng gói','https://pyinstaller.org/en/stable/'),
('S11','Google Stitch — nguồn tham khảo thiết kế','https://stitch.google.com/'),
('S12','UI UX Pro Max — skill hỗ trợ rà soát thiết kế','https://github.com/nextlevelbuilder/ui-ux-pro-max-skill')]
for code,title,url in sources:
    breakable=url.replace('/', '/\u200b').replace('-', '-\u200b').replace('_', '_\u200b')
    a=p(f'[{code}] {title}\n{breakable}')
    a.paragraph_format.keep_together=True
p('Ngày đối chiếu nguồn trực tuyến chính: 17/11/2026. Các trang phần mềm có thể thay đổi; cần lưu phiên bản/ảnh khảo sát khi nhóm thực hiện kiểm thử tương tác. Nguồn yêu cầu nội bộ: GOAL.md và các ảnh bài giảng do người dùng cung cấp.')

# Enforce user typography on all authored runs, including tables and headers.
def enforce(paragraph):
    for r in paragraph.runs:
        r.font.name='Times New Roman'; r.font.size=Pt(14)
        r._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'Times New Roman')
for para in doc.paragraphs: enforce(para)
for t in doc.tables:
    for row in t.rows:
        for c in row.cells:
            for para in c.paragraphs: enforce(para)
for section in doc.sections:
    for para in section.header.paragraphs+section.footer.paragraphs: enforce(para)
path=OUT/'MatrixLab_Ho_so_khao_sat_phan_tich_thiet_ke.docx'
doc.save(path)
(OUT/'leaf_manifest.json').write_text(json.dumps({f'{gid}.{i+1}': {'name':label,'acceptance':goal} for gid,_,leaves in groups for i,(label,goal) in enumerate(leaves)},ensure_ascii=False,indent=2),encoding='utf-8')
print(path.name)
print('Leaf count:',sum(len(leaves) for _,_,leaves in groups))
