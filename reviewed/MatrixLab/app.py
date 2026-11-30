"""MatrixLab desktop workspace. Run with python app.py."""
from dataclasses import replace
from pathlib import Path
from uuid import uuid4
import csv
import json
import multiprocessing as mp
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk

import numpy as np

from computations import calculate, lu, validate_inputs
from project_store import validate_project
from theme import COLORS, OPERATION_HELP, apply_theme

from matrix_files import COO_MARKER, MATRIX_FILE_TYPES, Matrix, number, read_matrix_file, write_matrix_file


def calculation_worker(sender, op, a, b, k):
    try:
        sender.send((True, calculate(op, a, b, k)))
    except Exception as exc:
        sender.send((False, str(exc)))
    finally:
        sender.close()


OPERATIONS=("LU","QR","SVD","Trị riêng","Giải AX = B","Bình phương tối thiểu","A + B","A − B","A × B","Chuyển vị","Liên hợp chuyển vị","Thống kê","Nghịch đảo","Giả nghịch đảo","Cholesky")
BINARY_OPERATIONS = frozenset(OPERATIONS[4:9])
OPERATION_GROUPS = (
    ("Cơ bản", ("A + B", "A − B", "A × B", "Chuyển vị", "Liên hợp chuyển vị", "Thống kê")),
    ("Phân tích", ("LU", "QR", "Cholesky", "SVD")),
    ("Nâng cao", ("Trị riêng", "Giải AX = B", "Bình phương tối thiểu", "Nghịch đảo", "Giả nghịch đảo")),
)


class App:
    def __init__(self, root):
        self.root=root
        self.matrices={}
        self.runs=[]
        self.path=None
        self.worker=None
        self.poll_id=None
        self.displayed_run=None
        self.drawn_matrix = None
        self.draw_timer = None
        root.title("MatrixLab | Phòng thực hành đại số tuyến tính")
        root.geometry("1280x820")
        root.minsize(1000,680)
        root.configure(bg="#f4f2ee")
        self.zoom = 0
        self.fonts = {
            "ui": tkfont.Font(root, family="Segoe UI", size=11),
            "heading": tkfont.Font(root, family="Segoe UI", size=14, weight="bold"),
            "title": tkfont.Font(root, family="Segoe UI", size=24, weight="bold"),
            "matrix": tkfont.Font(root, family="Consolas", size=11),
            "plot": tkfont.Font(root, family="Segoe UI", size=11, weight="bold"),
        }
        self.base_sizes = {key: font["size"] for key, font in self.fonts.items()}
        style=ttk.Style(root)
        style.theme_use("clam")
        style.configure(".",font=self.fonts["ui"])
        style.configure("TPanedwindow",background="#e1ddd5",sashthickness=9)
        root.option_add("*TCombobox*Listbox.font", str(self.fonts["ui"]))
        style.configure("TFrame",background="#ffffff")
        style.configure("TLabel",background="#ffffff",foreground="#23364b")
        style.configure("TButton",padding=(10,6))
        style.configure("Accent.TButton",background="#c87509",foreground="white")
        style.map("Accent.TButton",background=[("active","#a55e05"),("disabled","#758d90")])
        style.configure("Nav.TFrame",background="#f4f2ee")
        style.configure("Nav.TLabel",background="#f4f2ee",foreground="#726a5f")
        style.configure("Nav.TRadiobutton",background="#f4f2ee",foreground="#292620",padding=(6,5))
        style.map("Nav.TRadiobutton",background=[("selected","#f4e6d1"),("active","#eeeae3")])
        style.configure("Cell.TEntry",fieldbackground="#f4f2ee",padding=4)
        apply_theme(root, self.fonts, style)
        self.op=tk.StringVar(value="Cholesky")
        brand=ttk.Frame(root,padding=(20,12));brand.pack(fill="x")
        ttk.Label(brand,text="MatrixLab",font=self.fonts["title"]).pack(side="left")
        ttk.Label(brand,text="PHÒNG THỰC HÀNH ĐẠI SỐ TUYẾN TÍNH",style="Muted.TLabel").pack(side="left",padx=20)
        header=ttk.Frame(root,padding=(16,0,16,8));header.pack(fill="x")
        self.page_title=tk.StringVar()
        menu=tk.Menu(root)
        project=tk.Menu(menu,tearoff=False)
        self.toolbar = {}
        commands = (
            ("Dự án mới", self.new, "Ctrl+N", "<Control-n>"),
            ("Mở dự án", self.open, "Ctrl+O", "<Control-o>"),
            ("Lưu dự án", self.save, "Ctrl+S", "<Control-s>"),
            ("Nhập ma trận", self.import_matrix, "", None),
            ("Xuất ma trận", self.export_matrix, "", None),
            ("Xuất báo cáo", self.report, "", None),
        )
        for label, command, shortcut, sequence in commands:
            button = ttk.Button(header, text=label, width=0, command=command)
            button.pack(side="left", padx=2)
            self.toolbar[label] = button
            project.add_command(label=label, command=button.invoke, accelerator=shortcut)
            if sequence:
                def invoke_shortcut(event, target=button):
                    target.invoke()
                    return "break"
                root.bind(sequence, invoke_shortcut)
        self.project_menu = project
        menu.add_cascade(label="Tệp",menu=project);root.configure(menu=menu)
        self.status=tk.StringVar(value="Sẵn sàng")
        footer=ttk.Frame(root,padding=(16,4));footer.pack(side="bottom",fill="x")
        ttk.Label(footer,textvariable=self.status).pack(side="left")
        self.progress=ttk.Progressbar(footer,mode="indeterminate",length=100)
        ttk.Label(footer,text="Ctrl+Shift +/−   ·   Ctrl+0").pack(side="right",padx=6)
        self.zoom_label=tk.StringVar(value="10 pt")
        for label,delta in [("+",1),("100%",0),("−",-1)]:
            ttk.Button(footer,text=label,width=4,command=lambda d=delta:self.change_zoom(d)).pack(side="right")
        ttk.Label(footer,textvariable=self.zoom_label).pack(side="right",padx=5)
        work=self.workspace=ttk.Panedwindow(root,orient="horizontal")
        work.pack(fill="both",expand=True,padx=10,pady=8)
        side=ttk.Notebook(work)
        main=ttk.Frame(work,padding=(10,0))
        work.add(side,weight=0);work.add(main,weight=1)
        navigation=ttk.Frame(side,style="Nav.TFrame",padding=7)
        library=ttk.Frame(side,padding=8)
        side.add(navigation,text="Phép tính");side.add(library,text="Dự án")
        nav_canvas=tk.Canvas(navigation,bg=COLORS["input"],highlightthickness=0,width=195,height=240)
        nav_scroll=ttk.Scrollbar(navigation,command=nav_canvas.yview)
        nav_scroll.pack(side="right",fill="y");nav_canvas.pack(side="left",fill="both",expand=True)
        nav_canvas.configure(yscrollcommand=nav_scroll.set)
        nav_list=ttk.Frame(nav_canvas,style="Nav.TFrame")
        nav_window=nav_canvas.create_window(0,0,window=nav_list,anchor="nw")
        nav_list.bind("<Configure>",lambda e:nav_canvas.configure(scrollregion=nav_canvas.bbox("all")))
        nav_canvas.bind("<Configure>",lambda e:nav_canvas.itemconfigure(nav_window,width=e.width))
        def scroll_operations(event):
            nav_canvas.yview_scroll(-1 if event.delta>0 else 1,"units")
            return "break"
        nav_canvas.bind("<MouseWheel>",scroll_operations)
        for group,operations in OPERATION_GROUPS:
            label=ttk.Label(nav_list,text=group.upper(),style="Nav.TLabel")
            label.pack(anchor="w",pady=(6,0))
            label.bind("<MouseWheel>",scroll_operations)
            for op in operations:
                choice=ttk.Radiobutton(nav_list,text=op,variable=self.op,value=op,style="Nav.TRadiobutton")
                choice.pack(fill="x")
                choice.bind("<MouseWheel>",scroll_operations)
        self.library=tk.Listbox(library,width=21,height=8,borderwidth=0,bg="#f4f2ee",font=self.fonts["ui"],exportselection=False)
        self.library.pack(fill="x");self.library.bind("<<ListboxSelect>>",self.select)
        ttk.Button(library,text="Ma trận mới",command=self.create_matrix).pack(fill="x",pady=(4,0))
        ttk.Button(library,text="Đổi tên",command=self.rename_matrix).pack(fill="x")
        ttk.Button(library,text="Xóa ma trận",command=self.delete).pack(fill="x")
        self.heading(library,"Lịch sử")
        self.history=tk.Listbox(library,width=21,bg="#f4f2ee",borderwidth=0,font=self.fonts["ui"],exportselection=False)
        self.history.pack(fill="both",expand=True);self.history.bind("<<ListboxSelect>>",self.show_history)
        ttk.Label(main,textvariable=self.page_title,font=self.fonts["heading"]).pack(anchor="w",padx=8,pady=(4,2))
        self.operation_help=tk.StringVar()
        help_label=ttk.Label(main,textvariable=self.operation_help,style="Muted.TLabel",wraplength=720)
        help_label.pack(fill="x",padx=8,pady=(0,8))
        main.bind("<Configure>",lambda e:help_label.configure(wraplength=max(250,e.width-24)))
        stages=self.form_split=ttk.Panedwindow(main,orient="vertical")
        stages.pack(fill="both",expand=True)
        data_panel=ttk.Frame(stages,padding=8)
        result_panel=ttk.Frame(stages,padding=8)
        stages.add(data_panel,weight=3);stages.add(result_panel,weight=2)
        self.name=tk.StringVar(value="A");self.sparse=tk.BooleanVar()
        self.b=tk.StringVar();self.k=tk.StringVar(value="0");self.digits=tk.IntVar(value=7)
        self.rows=tk.IntVar(value=3);self.columns=tk.IntVar(value=3)
        self.show_steps=tk.BooleanVar(value=True)
        top=ttk.Frame(data_panel);top.pack(fill="x",pady=(0,5))
        self.grid_tools=ttk.Frame(top)
        self.grid_tools.pack(side="left")
        self.raw_size_label=ttk.Label(top,text="Kích thước theo dữ liệu văn bản")
        ttk.Label(self.grid_tools,text="Kích thước ma trận A").pack(side="left",padx=(0,10))
        for label,var in (("Hàng",self.rows),("Cột",self.columns)):
            ttk.Label(self.grid_tools,text=label).pack(side="left",padx=(4,0))
            spin=ttk.Spinbox(self.grid_tools,from_=1,to=16,width=4,textvariable=var,command=self.resize_grid)
            spin.pack(side="left",padx=2)
            spin.bind("<Return>",lambda event:self.resize_grid())
        ttk.Button(self.grid_tools,text="Đổi cỡ",command=self.resize_grid).pack(side="left",padx=5)
        self.name_entry=ttk.Entry(top,textvariable=self.name,width=9)
        self.name_entry.pack(side="right")
        ttk.Label(top,text="Tên A").pack(side="right",padx=5)
        controls=ttk.Frame(data_panel);controls.pack(side="bottom",fill="x")
        run_bar=ttk.Frame(controls);run_bar.pack(side="bottom",fill="x",pady=(4,0))
        self.run_btn=ttk.Button(run_bar,text="Tính toán  ·  Ctrl+Enter",command=self.run,style="Accent.TButton")
        self.run_btn.pack(side="left",fill="x",expand=True)
        self.cancel_btn=ttk.Button(run_bar,text="Hủy",width=6,command=self.cancel_run,state="disabled")
        self.cancel_btn.pack(side="left",padx=(4,0))
        settings=ttk.Frame(controls);settings.pack(fill="x")
        ttk.Checkbutton(settings,text="Giải thích",variable=self.show_steps,command=self.update_steps).pack(side="left")
        ttk.Label(settings,text="Chữ số").pack(side="left",padx=(8,4))
        ttk.Spinbox(settings,from_=2,to=12,width=3,textvariable=self.digits).pack(side="left")
        self.k_group=ttk.Frame(settings)
        ttk.Label(self.k_group,text="k (0 = tất cả)").pack(side="left",padx=(8,4))
        self.k_entry=ttk.Spinbox(self.k_group,from_=0,to=900,textvariable=self.k,width=4)
        self.k_entry.pack(side="left")
        self.k_entry.bind("<FocusOut>",lambda event:self.validate_k())
        ttk.Button(settings,text="Lưu A",command=self.store).pack(side="right")
        self.input_error=tk.StringVar(value="")
        ttk.Label(controls,textvariable=self.input_error,style="Error.TLabel",wraplength=650).pack(fill="x",pady=(2,0))
        self.input_split=ttk.Panedwindow(data_panel,orient="horizontal")
        self.input_split.pack(fill="both",expand=True,pady=(0,5))
        left_input=ttk.Frame(self.input_split);right_input=ttk.Frame(self.input_split,padding=5)
        self.input_split.add(left_input,weight=3)
        self.second_panel=right_input
        actions=ttk.Frame(left_input);actions.pack(fill="x",pady=(0,3))
        self.input_tabs=ttk.Notebook(left_input);self.input_tabs.pack(fill="both",expand=True)
        matrix_tab=ttk.Frame(self.input_tabs,padding=4);raw_tab=ttk.Frame(self.input_tabs,padding=4)
        self.grid_tab=matrix_tab
        self.input_tabs.add(matrix_tab,text="Ma trận A");self.input_tabs.add(raw_tab,text="Văn bản / COO")
        for label,fn in [("Sao chép",self.copy_input),("Dán",self.paste_input)]:
            ttk.Button(actions,text=label,command=fn).pack(side="left",padx=(0,4))
        self.paste_region_btn=ttk.Button(actions,text="Dán vùng",command=self.paste_region)
        self.paste_region_btn.pack(side="left",padx=(0,4))
        self.clear_cell_btn=ttk.Button(actions,text="Xóa ô",command=self.clear_cell)
        self.clear_cell_btn.pack(side="left",padx=(0,4))
        self.expand_btn=ttk.Button(actions,text="Mở rộng",command=self.expand_input)
        self.expand_btn.pack(side="left")
        area=ttk.Frame(matrix_tab);area.pack(fill="both",expand=True)
        canvas=tk.Canvas(area,background="white",height=120,highlightthickness=0)
        scroll_y=ttk.Scrollbar(area,command=canvas.yview)
        scroll_x=ttk.Scrollbar(area,orient="horizontal",command=canvas.xview)
        canvas.configure(yscrollcommand=scroll_y.set,xscrollcommand=scroll_x.set)
        scroll_y.pack(side="right",fill="y");scroll_x.pack(side="bottom",fill="x");canvas.pack(fill="both",expand=True)
        self.cell_grid=ttk.Frame(canvas,padding=4)
        grid_item=canvas.create_window(4,4,window=self.cell_grid,anchor="nw")
        def align_grid(event=None):
            canvas.coords(grid_item,max(4,(canvas.winfo_width()-self.cell_grid.winfo_reqwidth())//2),4)
            canvas.configure(scrollregion=canvas.bbox("all"))
        self.cell_grid.bind("<Configure>",align_grid);canvas.bind("<Configure>",align_grid)
        self.cells=[]
        self.resize_grid()
        self.input_mode=str(matrix_tab)
        self.input_tabs.bind("<<NotebookTabChanged>>",self.switch_input)
        ttk.Checkbutton(raw_tab,text="COO: dòng đầu là hàng cột; tọa độ bắt đầu từ 1",variable=self.sparse).pack(anchor="w")
        self.editor=self.text(raw_tab,28,6,expand=True)
        ttk.Label(right_input,text="Ma trận B từ danh mục").pack(anchor="w")
        self.b_combo=ttk.Combobox(right_input,textvariable=self.b,state="readonly",width=12)
        self.b_combo.pack(fill="x");self.b_combo.bind("<<ComboboxSelected>>",self.show_second_input)
        self.b_preview=self.text(right_input,15,5,expand=True,readonly=True)
        output_bar=ttk.Frame(result_panel);output_bar.pack(fill="x",pady=(0,3))
        ttk.Label(output_bar,text="Kết quả",font=self.fonts["heading"]).pack(side="left")
        self.component = ttk.Combobox(output_bar,state="disabled",width=19)
        self.component.pack(side="left",padx=8)
        self.component.bind("<<ComboboxSelected>>",self.show_component)
        self.store_result_btn=ttk.Button(output_bar,text="Lưu thành ma trận",command=self.store_result,state="disabled")
        self.store_result_btn.pack(side="left")
        self.export_result_btn=ttk.Button(output_bar,text="Xuất kết quả",command=self.export_result,state="disabled")
        self.export_result_btn.pack(side="left",padx=4)
        book=ttk.Notebook(result_panel);book.pack(fill="both",expand=True)
        self.result_book=book
        self.views={}
        for label in ("Kết quả","Thành phần","Kiểm chứng","Giải thích","Cấu trúc thưa"):
            frame=ttk.Frame(book,padding=4);book.add(frame,text=label)
            if label=="Cấu trúc thưa":
                self.plot=tk.Canvas(frame,bg="white",highlightthickness=0,height=120);self.plot.pack(fill="both",expand=True)
                self.plot.bind("<Configure>",self.schedule_draw)
            else:
                self.views[label]=self.text(frame,42,8,expand=True,readonly=True)
        self.op.trace_add("write",self.select_operation)
        self.select_operation()
        root.bind("<Control-Return>",lambda event:self.run())
        root.bind("<Escape>",lambda event:self.cancel_run())
        self.sample()
        self.revision = 0
        self.checkpoint()
        self.update_commands()
        self.set_result_text("Kết quả","Chưa có kết quả.\n\n1. Nhập hoặc chọn ma trận A.\n2. Chọn phép tính ở bên trái; chọn B nếu cần.\n3. Nhấn Tính toán hoặc Ctrl+Enter.\n\nDữ liệu mẫu A, B và S đã có trong tab Dự án.")
        for sequence,delta in (
            ("<Control-Shift-plus>",1),("<Control-Shift-equal>",1),("<Control-KP_Add>",1),
            ("<Control-Shift-underscore>",-1),("<Control-Shift-minus>",-1),("<Control-KP_Subtract>",-1),
            ("<Control-0>",0),("<Control-Shift-0>",0),("<Control-Shift-parenright>",0),
        ):
            root.bind(sequence,lambda event,d=delta:self.change_zoom(d))
        root.protocol("WM_DELETE_WINDOW",self.close)

    def select_operation(self,*_):
        op=self.op.get()
        self.k_entry.configure(state="normal" if op in ("SVD","Trị riêng") else "disabled")
        if op in ("SVD","Trị riêng"):
            self.k_group.pack(side="left")
        else:
            self.k_group.pack_forget()
        self.operation_help.set(OPERATION_HELP.get(op,""))
        self.page_title.set(f"Phân tích {op}" if op in OPERATION_GROUPS[1][1] else op)
        present=str(self.second_panel) in self.input_split.panes()
        if op in BINARY_OPERATIONS and not present:
            self.input_split.add(self.second_panel,weight=1)
        elif op not in BINARY_OPERATIONS and present:
            self.input_split.forget(self.second_panel)

    def validate_cell(self,row,col):
        if not hasattr(self,"input_error") or row>=len(self.cells) or col>=len(self.cells[row]):
            return True
        entry=self.cells[row][col]
        try:
            number(entry.get().strip() or "0")
        except ValueError:
            entry.configure(style="Invalid.Cell.TEntry")
            self.input_error.set(f"Ô ({row+1}, {col+1}): nhập số hữu hạn, ví dụ 2.5 hoặc 1+2j.")
            return False
        entry.configure(style="Cell.TEntry")
        self.input_error.set("")
        return True

    def validate_k(self):
        if self.op.get() not in ("SVD","Trị riêng"):
            return True
        try:
            value=int(self.k.get())
            limit=min(self.current().shape)
            if not 0<=value<=limit:
                raise ValueError(f"k phải từ 0 đến {limit}.")
        except ValueError as exc:
            self.k_entry.configure(style="Invalid.TSpinbox")
            self.input_error.set(str(exc) if self.k.get().isdigit() else "k phải là số nguyên không âm; 0 là toàn phổ.")
            return False
        self.k_entry.configure(style="TSpinbox")
        self.k_entry.configure(to=limit)
        self.input_error.set("")
        return True

    def resize_grid(self):
        try:
            rows,cols=self.rows.get(),self.columns.get()
            if not (1<=rows<=16 and 1<=cols<=16):
                raise ValueError
        except (tk.TclError,ValueError):
            self.status.set("Lưới nhận từ 1 đến 16 hàng và cột.")
            return
        if hasattr(self,"editor") and self.input_tabs.select()!=str(self.grid_tab):
            self.status.set("Chọn tab Ma trận A để đổi kích thước lưới.")
            return
        values=[[entry.get() for entry in row] for row in self.cells]
        if values and (rows<len(values) or cols<len(values[0])):
            if any(v.strip() not in ("","0") for i,row in enumerate(values) for j,v in enumerate(row)
                   if i>=rows or j>=cols):
                if not messagebox.askyesno("Thu nhỏ ma trận","Bỏ các ô nằm ngoài kích thước mới?"):
                    self.rows.set(len(values));self.columns.set(len(values[0]))
                    return
        self.build_grid(rows,cols,values)

    def build_grid(self,rows,cols,values):
        for widget in self.cell_grid.winfo_children():
            widget.destroy()
        self.cells=[]
        self.active_cell = (0,0)
        self.rows.set(rows);self.columns.set(cols)
        for j in range(cols):
            ttk.Label(self.cell_grid,text=str(j+1),style="Muted.TLabel",anchor="center").grid(row=0,column=j+1,pady=(0,4))
        for i in range(rows):
            ttk.Label(self.cell_grid,text=str(i+1),style="Muted.TLabel").grid(row=i+1,column=0,padx=(0,6))
            row=[]
            for j in range(cols):
                entry=ttk.Entry(self.cell_grid,width=7,justify="center",font=self.fonts["matrix"],style="Cell.TEntry")
                entry.grid(row=i+1,column=j+1,padx=3,pady=3)
                entry.insert(0,values[i][j] if i<len(values) and j<len(values[i]) else "0")
                entry.bind("<FocusIn>",lambda event,r=i,c=j:self.select_cell(r,c))
                entry.bind("<FocusOut>",lambda event,r=i,c=j:self.validate_cell(r,c))
                for key,di,dj in (("Up",-1,0),("Down",1,0),("Left",0,-1),("Right",0,1)):
                    entry.bind(f"<{key}>",lambda event,r=i+di,c=j+dj:self.focus_cell(r,c))
                row.append(entry)
            self.cells.append(row)

    def select_cell(self,row,col):
        self.active_cell = (row,col)

    def focus_cell(self,row,col):
        if 0<=row<len(self.cells) and 0<=col<len(self.cells[row]):
            entry=self.cells[row][col]
            entry.focus_set()
            entry.selection_range(0,"end")
        return "break"

    def grid_source(self):
        return "\n".join(" ".join(entry.get().strip() or "0" for entry in row) for row in self.cells)

    def input_source(self):
        return self.grid_source() if self.input_tabs.select()==str(self.grid_tab) else self.editor.get("1.0","end")

    def set_input(self,matrix):
        self.editor.delete("1.0","end");self.editor.insert("1.0",matrix.source())
        self.sparse.set(matrix.sparse)
        if matrix.sparse or max(matrix.shape)>16:
            self.input_tabs.select(1)
        else:
            self.build_grid(*matrix.shape,[[str(v) for v in row] for row in matrix.values])
            self.input_tabs.select(0)
        self.input_mode=self.input_tabs.select()

    def switch_input(self,event=None):
        selected=self.input_tabs.select()
        grid = selected==str(self.grid_tab)
        self.paste_region_btn.configure(state="normal" if grid else "disabled")
        self.clear_cell_btn.configure(state="normal" if grid else "disabled")
        if grid:
            self.raw_size_label.pack_forget()
            self.grid_tools.pack(side="left")
        else:
            self.grid_tools.pack_forget()
            self.raw_size_label.pack(side="left")
        if selected==self.input_mode:
            return
        if selected!=str(self.grid_tab):
            self.sparse.set(False)
            self.editor.delete("1.0","end");self.editor.insert("1.0",self.grid_source())
        else:
            try:
                matrix=Matrix.parse(self.name.get(),self.editor.get("1.0","end"),self.sparse.get())
                if matrix.sparse or max(matrix.shape)>16:
                    raise ValueError("Dùng tab Văn bản / COO cho dữ liệu thưa hoặc ma trận lớn hơn 16×16.")
            except ValueError as exc:
                self.input_tabs.select(1);self.status.set(str(exc))
                return
            self.build_grid(*matrix.shape,[[str(v) for v in row] for row in matrix.values])
        self.input_mode=selected

    def copy_input(self):
        if self.input_tabs.select()==str(self.grid_tab):
            source="\n".join("\t".join(entry.get().strip() or "0" for entry in row) for row in self.cells)
        else:
            source=self.input_source().rstrip("\n")
            if self.sparse.get():
                source=COO_MARKER+"\n"+source
        self.root.clipboard_clear()
        self.root.clipboard_append(source)
        self.status.set("Đã sao chép ma trận A")

    def paste_input(self):
        try:
            raw=self.input_tabs.select()!=str(self.grid_tab)
            source=self.root.clipboard_get()
            first, _, remainder=source.partition("\n")
            marked=first.strip()==COO_MARKER
            matrix=Matrix.parse(self.name.get(),remainder if marked else source,marked or (raw and self.sparse.get()))
        except (tk.TclError,ValueError) as exc:
            messagebox.showerror("Dán ma trận",str(exc))
            return
        self.set_input(matrix)

    def paste_region(self):
        row, col = self.active_cell
        try:
            region = Matrix.parse("Vùng dán",self.root.clipboard_get(),False)
            if row+region.shape[0]>len(self.cells) or col+region.shape[1]>len(self.cells[0]):
                raise ValueError("Vùng dán vượt kích thước lưới. Đổi cỡ lưới hoặc dùng Dán để thay cả ma trận.")
        except (tk.TclError,ValueError) as exc:
            messagebox.showerror("Dán vùng",str(exc))
            return
        for i, values in enumerate(region.values, row):
            for j, value in enumerate(values, col):
                entry = self.cells[i][j]
                entry.delete(0,"end")
                entry.insert(0,str(value))
        self.focus_cell(row,col)
        self.status.set(f"Đã dán vùng {region.shape[0]} × {region.shape[1]} từ ô ({row+1}, {col+1})")

    def clear_cell(self):
        row,col=self.active_cell
        entry=self.cells[row][col]
        entry.delete(0,"end");entry.insert(0,"0")
        self.focus_cell(row,col)

    def expand_input(self):
        if hasattr(self,"saved_split"):
            previous=self.saved_split
            del self.saved_split
            self.form_split.sashpos(0,previous)
            self.expand_btn.configure(text="Mở rộng")
        else:
            self.saved_split=self.form_split.sashpos(0)
            self.form_split.sashpos(0,max(0,self.form_split.winfo_height()-95))
            self.expand_btn.configure(text="Thu gọn")

    def change_zoom(self,delta):
        self.zoom = min(6,max(-3,self.zoom+delta)) if delta else 0
        for key,font in self.fonts.items():
            font.configure(size=self.base_sizes[key]+self.zoom)
        self.zoom_label.set(f"{self.fonts['ui']['size']} pt")
        return "break"

    def heading(self,parent,text):
        ttk.Label(parent,text=text,font=self.fonts["heading"]).pack(anchor="w",pady=(4,10))

    def text(self,parent,width,height,expand=False,readonly=False):
        holder=ttk.Frame(parent);holder.pack(fill="both" if expand else "x",expand=expand)
        w=tk.Text(holder,width=width,height=height,wrap="none",bg=COLORS["input"],fg=COLORS["text"],relief="flat",padx=12,pady=12,font=self.fonts["matrix"],highlightthickness=1,highlightbackground=COLORS["border"],highlightcolor=COLORS["primary"],insertbackground=COLORS["text"])
        y=ttk.Scrollbar(holder,command=w.yview);x=ttk.Scrollbar(holder,orient="horizontal",command=w.xview)
        w.configure(yscrollcommand=y.set,xscrollcommand=x.set)
        y.pack(side="right",fill="y");x.pack(side="bottom",fill="x");w.pack(fill="both",expand=True)
        if readonly:w.configure(state="disabled")
        return w

    def sample(self):
        a=Matrix.parse("A","4 1 2\n1 3 0\n2 0 5",False)
        b=Matrix.parse("B","1\n2\n3",False)
        s=Matrix.parse("S","5 5\n1 1 4\n2 2 3\n3 3 2\n4 4 1\n5 5 5\n1 5 2",True)
        self.matrices={m.name:m for m in (a,b,s)}
        self.refresh();self.load_editor(a)

    def refresh(self):
        self.library.delete(0,"end")
        for m in self.matrices.values():
            self.library.insert("end",f"{m.name}    {m.shape[0]}×{m.shape[1]}"+(" · COO" if m.sparse else ""))
        self.b_combo.configure(values=tuple(self.matrices))
        if self.b.get() not in self.matrices:self.b.set("B" if "B" in self.matrices else "")
        self.show_second_input()
        self.history.delete(0,"end")
        for run in self.runs:self.history.insert("end",f"{run['op']} · {run['a']['name']}")
        if self.displayed_run is not None:
            for index, item in enumerate(self.runs):
                if item is self.displayed_run:
                    self.history.selection_set(index)
                    break

    def show_second_input(self,event=None):
        matrix=self.matrices.get(self.b.get())
        if matrix is None:
            preview="Chưa chọn B"
        elif matrix.sparse:
            preview=f"{matrix.shape[0]} × {matrix.shape[1]} · COO\n"+ "\n".join(
                f"{i+1} {j+1} {value}" for i,j,value in matrix.values[:12])
        else:
            preview="\n".join(" ".join(map(str,row[:12])) for row in matrix.values[:12])
        if matrix and (max(matrix.shape)>12 or matrix.sparse and matrix.nnz>12):
            preview+="\n… (xem trước)"
        self.b_preview.configure(state="normal")
        self.b_preview.delete("1.0","end")
        self.b_preview.insert("1.0",preview)
        self.b_preview.configure(state="disabled")

    def current(self):
        name=self.name.get().strip()
        if not 1<=len(name)<=64:raise ValueError("Tên ma trận cần từ 1 đến 64 ký tự.")
        if any(n.casefold()==name.casefold() and n!=name for n in self.matrices):
            raise ValueError("Tên ma trận trùng khi bỏ phân biệt hoa thường.")
        if self.input_tabs.select()!=str(self.grid_tab):
            return Matrix.parse(name,self.input_source(),self.sparse.get())
        values = []
        for i,row in enumerate(self.cells):
            parsed = []
            for j,entry in enumerate(row):
                try:
                    parsed.append(number(entry.get().strip() or "0"))
                except ValueError as exc:
                    entry.configure(style="Invalid.Cell.TEntry")
                    entry.focus_set()
                    raise ValueError(f"Ô ({i+1}, {j+1}) cần một số hữu hạn.") from exc
            values.append(tuple(parsed))
        return Matrix(name,(len(values),len(values[0])),tuple(values))

    def store(self):
        try:
            m=self.current();self.matrices[m.name]=m;self.refresh();self.draw(m)
            self.revision += 1
            self.loaded_editor=self.editor_state()
            self.status.set(f"Đã lưu {m.name} trong phiên · nnz = {m.nnz}")
        except ValueError as exc:messagebox.showerror("Dữ liệu ma trận",str(exc))

    def load_editor(self,m):
        self.name.set(m.name);self.sparse.set(m.sparse)
        self.set_input(m)
        self.draw(m)
        self.input_error.set("")
        self.loaded_editor=self.editor_state()

    def select(self,_):
        ids=self.library.curselection()
        if ids and self.can_replace_editor():self.load_editor(list(self.matrices.values())[ids[0]])

    def can_replace_editor(self):
        keys=("name","source","raw","sparse","cells")
        current=self.editor_state()
        if not hasattr(self,"loaded_editor") or all(current.get(key)==self.loaded_editor.get(key) for key in keys):
            return True
        return messagebox.askyesno("Thay vùng nhập", "Vùng nhập đã thay đổi. Thay bằng ma trận khác? Dữ liệu chưa lưu trong danh mục sẽ bị thay thế.",parent=self.root)

    def create_matrix(self):
        if self.can_replace_editor():
            self.clear_editor()

    def clear_editor(self):
        self.load_editor(Matrix.parse(self.available_name("A"), "0 0 0\n0 0 0\n0 0 0", False))

    def available_name(self, base):
        names = {name.casefold() for name in self.matrices}
        name = base[:64]
        index = 1
        while name.casefold() in names:
            suffix = f"_{index}"
            name = base[:64-len(suffix)] + suffix
            index += 1
        return name

    def ask_name(self, title, initial, previous=None):
        name = simpledialog.askstring(title, "Tên ma trận", initialvalue=initial, parent=self.root)
        if name is None:
            return None
        name = name.strip()
        if not 1 <= len(name) <= 64 or any(
                n != previous and n.casefold() == name.casefold() for n in self.matrices):
            messagebox.showerror(title, "Nhập tên riêng từ 1 đến 64 ký tự.")
            return None
        return name

    def rename_matrix(self):
        previous = self.name.get()
        if previous not in self.matrices:
            self.status.set("Chọn ma trận đã lưu trong danh mục để đổi tên.")
            return
        name = self.ask_name("Đổi tên ma trận", previous, previous)
        if not name or name == previous:
            return
        matrix = self.matrices.pop(previous)
        self.matrices[name] = replace(matrix, name=name)
        if self.b.get() == previous:
            self.b.set(name)
        self.name.set(name)
        self.revision += 1
        self.refresh()
        self.status.set(f"Đã đổi tên {previous} thành {name}")

    def delete(self):
        n=self.name.get()
        if n in self.matrices and messagebox.askyesno("Xóa ma trận",f"Xóa {n} khỏi danh mục?"):
            del self.matrices[n];self.refresh();self.clear_editor()
            self.revision += 1

    def draw(self,m):
        self.drawn_matrix=m
        c=self.plot;c.delete("all")
        w=max(c.winfo_width(),80); h=max(c.winfo_height(),80)
        c.create_text(16,18,anchor="w",text=f"{m.name}   {m.shape[0]} × {m.shape[1]}   |   nnz = {m.nnz}",fill="#17324d",font=self.fonts["plot"])
        mrows,ncols=m.shape; side=max(1,min(w-55,h-65)); step=side/max(m.shape)
        c.create_rectangle(25,42,25+ncols*step,42+mrows*step,outline="#b6c8d6")
        pts=m.values if m.sparse else ((i,j,v) for i,row in enumerate(m.values) for j,v in enumerate(row) if v)
        for count,(i,j,_) in enumerate(pts):
            if count==15000:
                c.create_text(16,h-12,anchor="w",text="Xem tối đa 15.000 vị trí",fill="#17324d")
                break
            x,y=25+j*step,42+i*step
            c.create_rectangle(x,y,x+max(step,1),y+max(step,1),fill="#087f79",outline="")

    def schedule_draw(self,event=None):
        if self.draw_timer is not None:
            self.root.after_cancel(self.draw_timer)
        self.draw_timer=self.root.after(100,self.redraw_plot)

    def redraw_plot(self):
        self.draw_timer=None
        if self.drawn_matrix is not None:
            self.draw(self.drawn_matrix)

    def run(self):
        if self.worker is not None:return
        try:
            a=self.current();op=self.op.get()
            b=self.matrices.get(self.b.get()) if op in BINARY_OPERATIONS else None
            k=int(self.k.get()) if op in ("SVD","Trị riêng") else 0
            validate_inputs(op,a,b,k)
        except ValueError as exc:
            self.input_error.set(str(exc))
            messagebox.showerror("Kiểm tra đầu vào",str(exc));return
        self.input_error.set("")
        self.draw(a)
        try:
            digits=min(12,max(2,self.digits.get()))
        except tk.TclError:
            digits=7
        self.result_book.select(0)
        context = mp.get_context("spawn")
        try:
            reader, sender = context.Pipe(duplex=False)
        except OSError as exc:
            messagebox.showerror("Chạy phép tính", str(exc))
            return
        worker = context.Process(target=calculation_worker, args=(sender, op, a, b, k), daemon=True)
        try:
            worker.start()
        except (OSError, RuntimeError) as exc:
            reader.close()
            messagebox.showerror("Chạy phép tính", str(exc))
            return
        finally:
            sender.close()
        self.worker, self.reader = worker, reader
        self.pending = dict(id=str(uuid4()), op=op, a=a.record(), b=b.record() if b else None,
                            k=k, digits=digits, backend=f"NumPy {np.__version__}")
        self.status.set(f"Đang tính {op}…")
        self.update_commands()
        self.poll_id = self.root.after(35, self.poll_worker)

    def poll_worker(self):
        self.poll_id = None
        if not self.reader.poll() and self.worker.is_alive():
            self.poll_id = self.root.after(35, self.poll_worker)
            return
        try:
            ok, payload = self.reader.recv()
        except (EOFError, OSError):
            ok, payload = False, "Tiến trình tính toán đã dừng trước khi trả kết quả."
        if not ok:
            self.finish_run("Lỗi", str(payload))
            return
        parts, metrics, steps, ms = payload
        item = self.pending
        if item["a"]["sparse"] or (item["b"] and item["b"]["sparse"]):
            steps = "COO được chuyển sang dạng đặc trong giới hạn của bản này.\n" + steps
        if item["k"]:
            steps = "Tính phổ bằng NumPy, sau đó chọn k thành phần.\n" + steps
        preview = "\n\n".join(f"{name}\n{np.array2string(np.asarray(value), precision=item['digits'], threshold=220, max_line_width=100)}"
                              for name, value in parts.items())
        components = {name: Matrix.from_array(name, value).record() for name, value in parts.items()}
        verify = "\n".join(f"{name}: {value:.4e}" for name, value in metrics.items())
        self.finish_run("Hoàn tất", preview, verify or "Phép tính này chưa có chỉ số kiểm chứng tự động.",
                        steps, ms, components)

    def stop_worker(self, terminate=True):
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        if terminate and self.worker.is_alive():
            self.worker.terminate()
        self.worker.join()
        self.worker.close()
        self.reader.close()
        self.worker = None

    def cancel_run(self):
        worker = self.worker
        if (worker is not None and messagebox.askyesno("Hủy phép tính", f"Dừng phép tính {self.pending['op']}?")
                and self.worker is worker):
            self.finish_run("Đã hủy", "Người dùng đã hủy phép tính.")

    def finish_run(self, status, result, verify="", details="", ms=None, components=None):
        self.stop_worker(terminate=status=="Đã hủy")
        item = self.pending
        item.update(status=status, result=result, verify=verify, details=details,
                    ms=ms, components=components or {})
        self.runs.append(item)
        self.revision += 1
        self.display(item)
        self.refresh()

    def update_commands(self):
        for label in ("Dự án mới", "Mở dự án", "Xuất báo cáo"):
            enabled = bool(self.displayed_run) if label == "Xuất báo cáo" else self.worker is None
            state = "normal" if enabled else "disabled"
            self.toolbar[label].configure(state=state)
            self.project_menu.entryconfigure(label, state=state)
        self.run_btn.configure(state="normal" if self.worker is None else "disabled")
        self.cancel_btn.configure(state="normal" if self.worker is not None else "disabled")
        if self.worker is not None:
            self.run_btn.configure(text="Đang tính toán…")
            self.progress.pack(side="right",padx=8)
            self.progress.start(15)
        else:
            self.run_btn.configure(text="Tính toán  ·  Ctrl+Enter")
            self.progress.stop()
            self.progress.pack_forget()

    def update_steps(self):
        item = self.displayed_run
        if item is not None:
            text = item["details"] or "Không có bước minh họa cho phép tính này."
            self.set_result_text("Giải thích", text if self.show_steps.get() else "Đã ẩn giải thích.")

    def set_result_text(self, label, text):
        view = self.views[label]
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", text)
        view.configure(state="disabled")

    def display(self,item):
        self.displayed_run = item
        names = tuple(item.get("components", {})) if item else ()
        self.component.configure(values=names, state="readonly" if names else "disabled")
        self.component.set(names[0] if names else "")
        for button in (self.store_result_btn, self.export_result_btn):
            button.configure(state="normal" if names else "disabled")
        self.update_commands()
        if item is None:
            for label in self.views:
                self.set_result_text(label, "")
            return
        header=f"{item['op']}  /  {item['a']['name']}\n{item['backend']}\n\n"
        preview = item["result"]
        if item["status"] == "Hoàn tất" and "components" not in item:
            preview += "\n\nPhiên cũ chỉ lưu bản xem trước. Chạy lại với cùng đầu vào để xuất các thành phần."
        self.set_result_text("Kết quả",header+preview)
        self.set_result_text("Kiểm chứng",item["verify"])
        self.update_steps()
        self.show_component()
        self.status.set(item["status"]+(f" · {item['ms']:.2f} ms" if item['ms'] is not None else ""))

    def show_component(self,event=None):
        if not self.displayed_run or not self.component.get():
            self.set_result_text("Thành phần","Phiên này chưa có thành phần để xuất.")
            return
        part=self.selected_result()
        text=f"{part.name} · {part.shape[0]} × {part.shape[1]}\n\n"
        values=part.dense()
        text+=np.array2string(values,precision=self.displayed_run.get("digits",7),threshold=220,max_line_width=100)
        text+="\n\nBản xem trước được làm tròn. Lưu / xuất sử dụng dữ liệu đầy đủ."
        self.set_result_text("Thành phần",text)
        if event is not None:
            self.result_book.select(1)

    def show_history(self,_):
        if self.history.curselection():
            item=self.runs[self.history.curselection()[0]]
            self.display(item)
            a=item["a"];self.draw(Matrix.parse(a["name"],a["source"],a["sparse"]))

    def selected_result(self):
        part = self.displayed_run["components"][self.component.get()]
        return Matrix.parse(part["name"], part["source"], part["sparse"])

    def store_result(self):
        matrix = self.selected_result()
        name = self.ask_name("Lưu thành ma trận", self.available_name(matrix.name))
        if name:
            self.matrices[name] = replace(matrix, name=name)
            self.revision += 1
            self.refresh()
            self.status.set(f"Đã thêm {name} vào danh mục")

    def export_result(self):
        self.choose_export(self.selected_result(), "Xuất thành phần kết quả")

    def new(self):
        if self.worker is not None or not self.can_leave_project():
            return
        self.path=None;self.matrices.clear();self.runs.clear();self.display(None)
        self.refresh();self.clear_editor()
        self.k.set("0");self.op.set("Cholesky")
        self.plot.delete("all");self.status.set("Dự án mới")
        self.checkpoint()

    def editor_state(self):
        raw = self.input_tabs.select() != str(self.grid_tab)
        state = dict(name=self.name.get(), source=self.input_source().rstrip("\n"), raw=raw,
                    sparse=raw and self.sparse.get(), op=self.op.get(), b=self.b.get(), k=self.k.get())
        if not raw:
            state["cells"] = [[entry.get() for entry in row] for row in self.cells]
        return state

    def checkpoint(self):
        self.saved_revision = self.revision
        self.saved_editor = self.editor_state()

    def can_leave_project(self):
        if self.revision == self.saved_revision and self.editor_state() == self.saved_editor:
            return True
        answer = messagebox.askyesnocancel("Dự án MatrixLab", "Lưu thay đổi trước khi rời dự án hiện tại?")
        return answer is False or (answer is True and self.save())

    def restore_editor(self, state, matrix):
        if state["raw"]:
            self.name.set(state["name"])
            self.editor.delete("1.0","end")
            self.editor.insert("1.0", state["source"])
            self.sparse.set(state["sparse"])
            self.input_tabs.select(1)
        else:
            self.name.set(state["name"])
            self.sparse.set(False)
            self.build_grid(len(matrix), len(matrix[0]), matrix)
            self.input_tabs.select(0)
        self.input_mode=self.input_tabs.select()
        self.k.set(state["k"]);self.op.set(state["op"])
        self.b.set(state["b"]);self.show_second_input()
        try:
            self.draw(self.current())
        except ValueError:
            self.plot.delete("all")

    def save(self):
        path=self.path or filedialog.asksaveasfilename(defaultextension=".matrixlab",filetypes=[("MatrixLab","*.matrixlab")])
        if not path:return False
        p=Path(path);tmp=p.with_name(p.name+"."+uuid4().hex+".tmp")
        try:
            editor = self.editor_state()
            tmp.write_text(json.dumps(dict(schema_version=1,matrices=[m.record() for m in self.matrices.values()],
                                           runs=self.runs,editor=editor),ensure_ascii=False),encoding="utf-8")
            tmp.replace(p);self.path=str(p);self.status.set(f"Đã lưu {p.name}")
            self.checkpoint()
            return True
        except OSError as exc:messagebox.showerror("Lưu dự án",str(exc))
        finally:tmp.unlink(missing_ok=True)

    def open(self):
        if self.worker is not None:return
        path=filedialog.askopenfilename(filetypes=[("MatrixLab","*.matrixlab")])
        if not path or not self.can_leave_project():return
        try:
            payload=json.loads(Path(path).read_text(encoding="utf-8"))
            matrices, runs, editor, cells = validate_project(payload, OPERATIONS)
        except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
            messagebox.showerror("Mở dự án",str(exc));return
        self.path=path;self.matrices={m.name:m for m in matrices};self.runs=runs
        self.display(runs[-1] if runs else None);self.refresh()
        if editor is not None:
            self.restore_editor(editor,cells)
        elif matrices:
            self.load_editor(matrices[0])
        else:
            self.clear_editor()
        self.checkpoint()
        self.status.set(f"Đã mở {Path(path).name}")

    def import_matrix(self):
        path=filedialog.askopenfilename(title="Nhập ma trận",filetypes=MATRIX_FILE_TYPES)
        if not path:return
        try:
            matrix = read_matrix_file(path)
            if not self.can_replace_editor():
                return
            matrix = replace(matrix,name=self.available_name(matrix.name))
            self.matrices[matrix.name]=matrix
            self.revision += 1
            self.refresh();self.load_editor(matrix)
            self.status.set(f"Đã nhập {matrix.name} · {matrix.shape[0]} × {matrix.shape[1]} · nnz = {matrix.nnz}")
        except (OSError,ValueError) as exc:messagebox.showerror("Nhập ma trận",str(exc))

    def export_matrix(self):
        try:
            self.choose_export(self.current(), "Xuất ma trận")
        except ValueError as exc:messagebox.showerror("Xuất ma trận",str(exc))

    def choose_export(self, matrix, title):
        filename = "".join(c if c.isalnum() or c in "-_" else "_" for c in matrix.name)
        path = filedialog.asksaveasfilename(title=title, initialfile=filename,
                                             defaultextension=".csv",filetypes=MATRIX_FILE_TYPES)
        if not path:return
        try:
            write_matrix_file(matrix,path)
            self.status.set(f"Đã xuất {matrix.name} → {Path(path).name}")
        except (OSError,ValueError) as exc:messagebox.showerror(title,str(exc))

    def report(self):
        item=self.displayed_run
        if item is None:
            self.status.set("Hãy chạy một phép tính trước.");return
        path=filedialog.asksaveasfilename(defaultextension=".html",filetypes=[("HTML","*.html"),("CSV","*.csv")])
        if not path:return
        from html import escape
        body=f"{item['status']}\n{item['backend']}\nk = {item['k']}\nThời gian (ms): {item['ms']}\n\nA: {item['a']['name']}\n{item['a']['source']}\n"
        if item["b"]:body+=f"\nB: {item['b']['name']}\n{item['b']['source']}\n"
        body+="\n"+item["result"]+"\n\n"+item["verify"]+"\n\n"+item["details"]
        try:
            if Path(path).suffix.lower() == ".csv":
                with Path(path).open("w",newline="",encoding="utf-8-sig") as stream:
                    writer=csv.writer(stream)
                    writer.writerow(("Mã phiên","Phép tính","Trạng thái","Thư viện","k","Thời gian (ms)",
                                     "Tên A","A (COO)","Dữ liệu A","Tên B","B (COO)","Dữ liệu B",
                                     "Kết quả (xem trước)","Kiểm chứng","Giải thích"))
                    a,b=item["a"],item["b"] or {}
                    writer.writerow((item["id"],item["op"],item["status"],item["backend"],item["k"],item["ms"],
                                     a["name"],a["sparse"],a["source"],b.get("name"),b.get("sparse"),b.get("source"),
                                     item["result"],item["verify"],item["details"]))
            else:
                Path(path).write_text(f'<!doctype html><html lang="vi"><meta charset="utf-8"><title>MatrixLab</title><style>body{{font:16px Segoe UI,sans-serif;margin:3rem;color:#17324d}}pre{{background:#edf3f8;padding:1rem;overflow:auto}}</style><h1>MatrixLab · {escape(item["op"])}</h1><p>{escape(item["id"])}</p><pre>{escape(body)}</pre></html>',encoding="utf-8")
            self.status.set("Đã xuất báo cáo")
        except OSError as exc:messagebox.showerror("Xuất báo cáo",str(exc))

    def close(self):
        if self.worker is not None:
            if not messagebox.askyesno("Đóng MatrixLab","Dừng phép tính đang chạy và đóng cửa sổ?"):
                return
            if self.worker is not None:
                self.finish_run("Đã hủy", "Người dùng đã hủy phép tính.")
        if not self.can_leave_project():
            return
        self.root.destroy()


if __name__=="__main__":
    root=tk.Tk()
    App(root)
    root.mainloop()
