"""Create a standalone functional hierarchy without editing the Word report."""
import ast
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root = Path(__file__).resolve().parent
tree = ast.parse((root / 'build_design_report.py').read_text(encoding='utf-8'))
groups = next(ast.literal_eval(n.value) for n in tree.body
              if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'groups' for t in n.targets))
W = 2940
leaf_h, step, gap = 86, 108, 68
top = 290
layout = []
y = top
for gid, title, leaves in groups:
    centers = [y + i * step + leaf_h / 2 for i in range(len(leaves))]
    layout.append((gid, title, leaves, centers))
    y += len(leaves) * step + gap
H = y + 75
image = Image.new('RGB', (W, H), '#FFFFFF')
d = ImageDraw.Draw(image)
def f(size, bold=False):
    return ImageFont.truetype('C:/Windows/Fonts/seguisb.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf', size)
def center(text, rect, size=48, color='#152E42', bold=False):
    lines = text.split('\n')
    height = size * 1.35 * len(lines)
    cy = (rect[1] + rect[3] - height) / 2
    for line in lines:
        x = (rect[0]+rect[2]-d.textlength(line,font=f(size,bold)))/2
        d.text((x,cy),line,font=f(size,bold),fill=color)
        cy += size*1.35
def panel(rect, fill, border):
    d.rounded_rectangle(rect,radius=16,fill=fill,outline=border,width=3)
def line(points): d.line(points,fill='#76959E',width=5,joint='curve')

d.text((90,62),'MATRIXLAB',font=f(38,True),fill='#0F766E')
d.text((90,122),'SƠ ĐỒ PHÂN CẤP CHỨC NĂNG',font=f(72,True),fill='#102E40')
d.text((92,225),'Hệ thống',font=f(34),fill='#536B7A')
d.text((800,225),'Nhóm chức năng',font=f(34),fill='#536B7A')
d.text((1660,225),'Chức năng cấp lá',font=f(34),fill='#536B7A')

group_centers=[(c[0]+c[-1])/2 for _,_,_,c in layout]
mid=(group_centers[0]+group_centers[-1])/2
root_rect=(65,mid-210,545,mid+210)
line([(545,mid),(660,mid)])
line([(660,group_centers[0]),(660,group_centers[-1])])
for (gid,title,leaves,centers),gy in zip(layout,group_centers):
    group_rect=(785,gy-104,1385,gy+104)
    line([(660,gy),(785,gy)])
    line([(1385,gy),(1490,gy)])
    line([(1490,centers[0]),(1490,centers[-1])])
    for i,((label,_),cy) in enumerate(zip(leaves,centers),1):
        line([(1490,cy),(1600,cy)])
        rect=(1600,cy-leaf_h/2,2845,cy+leaf_h/2)
        panel(rect,'#F5F8FA','#C7D6DC')
        d.rounded_rectangle((1613,cy-31,1788,cy+31),radius=10,fill='#E2EFEE')
        center(f'{gid}.{i}',(1613,cy-33,1788,cy+33),39,'#0F655E',True)
        d.text((1820,cy-35),label,font=f(46),fill='#193548')
        assert d.textlength(label,font=f(46)) < 1000
    panel(group_rect,'#E8F2F1','#82AAA8')
    d.text((815,gy-88),gid,font=f(34,True),fill='#0F766E')
    words=title.split(); rows=['']
    for word in words:
        test=(rows[-1]+' '+word).strip()
        if d.textlength(test,font=f(49,True))>530: rows.append(word)
        else: rows[-1]=test
    center('\n'.join(rows),(800,gy-45,1370,gy+94),49,bold=True)
panel(root_rect,'#0F766E','#0F766E')
center('MATRIXLAB\n\nTính toán đại số\ntuyến tính',root_rect,48,'#FFFFFF',True)
d.text((90,H-85),'8 NHÓM CHỨC NĂNG  ·  30 CHỨC NĂNG CẤP LÁ',font=f(36,True),fill='#536B7A')
path=root/'deliverables'/'MatrixLab_So_do_phan_cap_chuc_nang.png'
image.save(path,dpi=(240,240))
print(path.name, image.size)
