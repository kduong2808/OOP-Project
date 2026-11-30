from pathlib import Path
import pypdfium2 as pdfium
from PIL import Image, ImageDraw

root=Path(__file__).resolve().parent/'deliverables'
out=root/'qa'; out.mkdir(exist_ok=True)
pdf=pdfium.PdfDocument(root/'MatrixLab_Ho_so_khao_sat_phan_tich_thiet_ke.pdf')
pages=[]
texts=[]
for i in range(len(pdf)):
    page=pdf[i]
    img=page.render(scale=1.5).to_pil().convert('RGB')
    img.save(out/f'page-{i+1}.png')
    texts.append(f'PAGE {i+1}\n'+page.get_textpage().get_text_range())
    thumb=img.copy(); thumb.thumbnail((298,430))
    pages.append(thumb)
for start in range(0,len(pages),9):
    sheet=Image.new('RGB',(930,1380),'#d4d8de'); draw=ImageDraw.Draw(sheet)
    for offset,img in enumerate(pages[start:start+9]):
        x=(offset%3)*310; y=(offset//3)*460
        sheet.paste(img,(x,y+25)); draw.text((x+8,y+6),str(start+offset+1),fill='black')
    sheet.save(out/f'contact-{start//9+1}.png')
(out/'page-text.txt').write_text('\n\n'.join(texts),encoding='utf-8')
print('Rendered pages:',len(pages))
