"""Build two original illustrative templates. No customer files, logos or signatures are used."""
from pathlib import Path
import sys
from docx import Document
from docx.shared import Pt
from openpyxl import Workbook
from openpyxl.styles import Alignment,Border,Font,PatternFill,Side
from openpyxl.utils import get_column_letter
def build(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    doc=Document();sec=doc.sections[0];sec.header.paragraphs[0].text="册间  /  项目交付资料"
    doc.add_heading("项目交付确认单",0);doc.add_paragraph("项目：{{项目名称}}");doc.add_paragraph("订单号：{{订单号}}")
    tab=doc.add_table(rows=0,cols=2);tab.style="Table Grid"
    for title,val in [("甲方","{{甲方}}"),("乙方","{{乙方}}"),("设备 / 服务","{{设备与服务清单}}"),("交付金额","{{金额}}"),("备注（留给手写）","{{手写备注}}"),("签收","{{签收}}")]:
        row=tab.add_row();row.cells[0].text=title;row.cells[1].text=val
    doc.add_paragraph("填表须知：请核对交付内容；只有获得相应授权时才使用签名图片。")
    doc.save(out/"delivery.docx")
    wb=Workbook();s=wb.active;s.title="报价确认";s.merge_cells("A1:D1");s["A1"]="报价与服务确认";s["A1"].font=Font(size=20,bold=True,color="FFFFFF");s["A1"].fill=PatternFill("solid",fgColor="1F5545");s.row_dimensions[1].height=35
    for r,k,v in [(3,"项目名称","{{项目名称}}"),(4,"订单号","{{订单号}}"),(5,"甲方","{{甲方}}"),(6,"乙方","{{乙方}}"),(8,"报价金额","{{金额}}"),(9,"金额复核（公式）","=B8"),(11,"设备与服务","{{设备与服务清单}}"),(13,"手写说明","{{手写备注}}"),(15,"签收","{{签收}}")]:
        s.cell(r,1,k);s.cell(r,2,v);s.cell(r,1).font=Font(bold=True,color="25513E");s.cell(r,2).alignment=Alignment(vertical="center",wrap_text=True);s.cell(r,2).border=Border(bottom=Side(style="thin",color="B5C5B5"))
    for r in (8,9):s.cell(r,2).number_format='#,##0.00'
    s.column_dimensions["A"].width=23;s.column_dimensions["B"].width=42;s.row_dimensions[11].height=38;s.row_dimensions[13].height=30;s.row_dimensions[15].height=52
    s.print_area="A1:D16";s.sheet_view.showGridLines=False;wb.save(out/"quote.xlsx")
if __name__=="__main__":build(sys.argv[1] if len(sys.argv)>1 else "pm/static/examples")
