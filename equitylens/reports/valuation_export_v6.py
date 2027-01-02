"""EquityLens | integrated export for the installed V2 financial model."""
from io import BytesIO
from math import isfinite
from statistics import median
import ast, re, operator as op
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.utils import get_column_letter as col
from openpyxl.formula.tokenizer import Tokenizer
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.pdfmetrics import stringWidth
from equitylens.reports.model_v2 import workbook as baseline

navy='102A43'
deep='092135'
teal='087D77'
mint='9FE8D2'
blue='376CA3'
sand='F9E5BC'
slate='506A80'
fog='F0F5F8'
pale='DBF1ED'
white='FFFFFF'
pct='0.00%;(0.00%);0.00%'
amount='#,##0.00;(#,##0.00);0.00'
fields={5:'Fiscal close (INR)',6:'Ordinary shares (crore)',9:'Equity beta',10:'Risk-free yield (%)',11:'Equity risk premium (%)',8:'Market value of debt (INR cr)',14:'Marginal tax rate (%)',28:'Stable reinvestment (%)',29:'Current credit spread (%)',19:'Excess cash and non-op assets (INR cr)',20:'Other claims incl. NCI (INR cr)',21:'Diluted shares (crore)',23:'Terminal return on new capital (%)'}
ratekeys=(10,11,14,23,28,29)
def num(z):
    return type(z) in (float,int) and isfinite(z)
def clean(x):
    return re.sub(r'[\x00-\x1f]+',' ',str(x)).strip()
def safe(s):
    return "'"+s if s.startswith(('=','+','-','@')) else s
def market(b,h):
    if not {'Stock','Nifty 50'}<=set(h.columns): return []
    return [(dt,float(v.Stock),float(v['Nifty 50'])) for dt,v in h[['Stock','Nifty 50']].dropna().sort_index().iterrows() if dt.date()<=b.dates[-1].date() and v.Stock>0 and v['Nifty 50']>0][-253:]
def automatic(r):
    b=r['book']
    row=b.rows[b.dates[-1]]
    samples=market(b,r['benchmark'])
    result={}
    if row.get('debt')==0: result.update({8:0,29:0})
    for i,key,div in [(5,'price',1),(6,'shares',b.scale)]:
        if row.get(key) and float(row[key])>0: result[i]=float(row[key])/div
    if len(samples)>=61 and (b.dates[-1].date()-samples[-1][0].date()).days<=10:
        if len(set(round(t[2]/s[2],10) for s,t in zip(samples,samples[1:])))>1:
            result[9]='Regression'
    return result

# Evaluate the limited formula vocabulary emitted by this module and V2.
# No uploads, eval, dynamic imports or user-entered expressions.
class Calc:
    def __init__(self,w):
        self.w=w
        self.memo={}
        self.busy=set()
    def __call__(self,s,addr):
        key=(s,addr)
        if key in self.memo: return self.memo[key]
        c=self.w[s][addr]
        if c.data_type!='f': return c.value
        if key in self.busy: raise ValueError('Circular link '+str(key))
        self.busy.add(key)
        try:
            parts=[]
            for t in Tokenizer(c.value).items:
                if t.subtype=='RANGE': parts.append('REF('+repr(t.value)+')')
                elif t.type=='OPERATOR-INFIX': parts.append({'=':'==','^':'**','<>':'!='}.get(t.value,t.value))
                else: parts.append(t.value)
            tree=ast.parse(''.join(parts),mode='eval')
            def get(n):
                if isinstance(n,ast.Constant): return n.value
                if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub): return -get(n.operand)
                if isinstance(n,ast.BinOp):
                    x,y=get(n.left),get(n.right)
                    if x is None or y is None or x=='' or y=='': raise ArithmeticError()
                    return {ast.Add:op.add,ast.Sub:op.sub,ast.Mult:op.mul,ast.Div:op.truediv,ast.Pow:op.pow}[type(n.op)](x,y)
                if isinstance(n,ast.Compare):
                    x,y=get(n.left),get(n.comparators[0])
                    return {ast.Eq:op.eq,ast.Gt:op.gt,ast.Lt:op.lt,ast.GtE:op.ge,ast.LtE:op.le,ast.NotEq:op.ne}[type(n.ops[0])](0 if x in ('',None) else x,y)
                if not isinstance(n,ast.Call) or not isinstance(n.func,ast.Name): raise ValueError('Unsupported formula')
                fn=n.func.id
                a=n.args
                if fn=='REF':
                    q=get(a[0]).replace('$','')
                    tab,rng=q.split('!') if '!' in q else (s,q)
                    if ':' not in rng: return self(tab,rng)
                    return [self(tab,z.coordinate) for row in self.w[tab][rng] for z in row]
                if fn=='IF': return get(a[1] if get(a[0]) else a[2])
                if fn=='IFERROR':
                    try: return get(a[0])
                    except (ArithmeticError,TypeError): return get(a[1])
                if fn=='AND': return all(get(t) for t in a)
                if fn=='COLUMN': return c.column
                args=[get(t) for t in a]
                vals=[v for item in args for v in (item if isinstance(item,list) else [item])]
                numbers=[v for v in vals if num(v)]
                if fn=='LEN': return len(str(args[0] or ''))
                if fn=='MID': return str(args[0] or '')[args[1]-1:args[1]-1+args[2]]
                if fn=='SUBSTITUTE': return str(args[0] or '').replace(args[1],args[2])
                if fn=='ABS': return abs(args[0])
                if fn=='COUNT': return len(numbers)
                if fn=='COUNTA': return sum(v is not None for v in vals)
                if fn=='ISNUMBER': return num(args[0])
                if fn=='SUM': return sum(numbers)
                if fn=='MAX': return max(numbers or [0])
                if fn=='MIN': return min(numbers or [0])
                if fn=='MEDIAN':
                    if not numbers: raise ArithmeticError()
                    return median(numbers)
                if fn=='SLOPE':
                    y,x=args
                    m=sum(x)/len(x)
                    return sum((t-m)*u for t,u in zip(x,y))/sum((t-m)**2 for t in x)
                if fn=='NPV': return sum(u/(1+args[0])**i for i,u in enumerate(args[1],1))
                raise ValueError('Unhandled formula '+fn)
            try: val=get(tree.body)
            except (ArithmeticError,TypeError): val=None
            if isinstance(val,complex): val=None
            self.memo[key]=val
            return val
        finally: self.busy.remove(key)

def fill(c): return PatternFill('solid',fgColor=c)
VIEWS={
 'Operations':(['Cost of sales','Cash operating costs','D&A','Operating profit'],['Income!@6','Income!@8','Income!@10','Income!@11'],'Revenue'),
 'Assets':(['Cash','Receivables + stock','Net PPE','Other assets'],['Balance!@5','Balance!@6+Balance!@7','Balance!@8','Balance!@9'],'Total assets'),
 'Funding':(['Payables','Debt','Other liabilities','Group equity'],['Balance!@11','Balance!@12','Balance!@13','Balance!@15'],'Total funding')}
inks=['173C5B','059588','E6A443','709CC8']
def periods(dates):
    return [str(t.year)+'A' for t in dates]+[str(dates[-1].year+i)+'E' for i in range(1,6)]

def band(s,row,j,end,txt,bg=white,fg=navy,size=11,h=24,align='left',fmt='General',bold=True):
    if end>j: s.merge_cells(start_row=row,end_row=row,start_column=j,end_column=end)
    for z in range(j,end+1): s.cell(row,z).fill=fill(bg)
    c=s.cell(row,j)
    c.value=txt
    c.font=Font(name='Calibri',size=size,bold=bold,color=fg)
    c.number_format=fmt
    c.alignment=Alignment(vertical='center',horizontal=align,indent=0 if align=='center' else 1,wrap_text=h>32 and size<13)
    s.row_dimensions[row].height=h
    return c

def dashboard(w,r,first,dates):
    from openpyxl.chart import DoughnutChart
    from openpyxl.chart.series import SeriesLabel, DataPoint
    from openpyxl.chart.shapes import GraphicalProperties
    from openpyxl.chart.data_source import AxDataSource, StrRef
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.drawing.spreadsheet_drawing import TwoCellAnchor, AnchorMarker
    s=w.create_sheet('Overview',0)
    w.active=0
    s.sheet_view.zoomScale=75
    for j in range(1,13): s.column_dimensions[col(j)].width=14
    yrs=periods(dates)
    sel=r.get('year_view',yrs[-1])
    view=r.get('mix_view','Operations')
    if sel not in yrs[1:] or view not in VIEWS: raise ValueError('Select a valid fiscal year and view.')
    def tile(*args,**kwargs): return band(s,*args,**kwargs)
    tile(1,1,8,'EQUITYLENS    /    01     +     VALUATION DASHBOARD      ·      '+r['symbol'],deep,mint,10,24)
    tile(1,9,12,'FISCAL CLOSE     /     '+str(dates[-1].date()),deep,white,10,24,'right')
    tile(2,1,8,safe(clean(r['name'])[:55]),navy,white,18,36)
    tile(2,9,12,'FICTIONAL COMPANY     /     DEMO' if r.get('demo') else '=IF(DCF!B22="Scenario","MODEL SCENARIO","DRAFT    /    SEE CAPITAL")',navy,mint,11,36,'right')
    for i in [3,6,9,24,32]: s.row_dimensions[i].height=6
    metrics=[('FISCAL CLOSE    /    INR','Capital!B5',amount),('DCF PER SHARE    /    INR','DCF!B20',amount),('GAP TO CLOSE','DCF!B21',pct),('COST OF CAPITAL','Capital!B17',pct)]
    for n,(title,ref,fmt) in enumerate(metrics):
        j=1+n*3
        alt,altref=['REVENUE    /    INR CR','OPERATING EBIT    /    INR CR','5Y SALES CAGR','MODEL STATUS'][n],['Income!F5','Income!F11','IFERROR((Income!K5/Income!F5)^(1/5)-1,"-")','"Pending"'][n]
        title=f'=IF(DCF!B22="Scenario","{title}","{alt}")'
        tile(4,j,j+2,title,teal if n==1 else fog,white if n==1 else slate,10,21)
        tile(5,j,j+2,f'=IF(DCF!B22="Scenario",{ref},{altref})',teal if n==1 else fog,white if n==1 else deep,18,31,'left',fmt)
    for j,title,value,opts in [(1,'FISCAL YEAR',sel,yrs[1:]),(5,'VIEW',view,list(VIEWS))]:
        tile(7,j,j+1,title,navy,white,10,25)
        ctr=tile(7,j+2,j+3,value,sand,deep,12,25)
        dv=DataValidation(type='list',formula1='"'+','.join(opts)+'"',allow_blank=False,showErrorMessage=True)
        dv.error='Choose from the list.'
        s.add_data_validation(dv)
        dv.add(ctr)
    tile(7,9,12,'A   Reported     /     E   Forecast     /     INR crore',navy,white,10,25)
    tile(8,1,6,'YEAR-ON-YEAR COMPARISON     /     INR CRORE',fog,navy,10,22)
    tile(8,7,12,'=IF(AND(MIN(F26:F29)>=0,F30>0),"SELECTED YEAR    /    SHARE OF TOTAL","MIX HIDDEN    /    CHECK NEGATIVE OR ZERO TOTALS")',fog,navy,10,22)
    for i in range(10,24): s.row_dimensions[i].height=14
    def pick(items):
        z='""'
        for yr,a in reversed(list(zip(yrs[1:],items))): z=f'IF($C$7="{yr}",{a},{z})'
        return z
    def byview(v): return f'IF($G$7="Operations",{v[0]},IF($G$7="Assets",{v[1]},IF($G$7="Funding",{v[2]},"")))'
    for j,end,title in [(1,3,'COMPONENT'),(4,5,'='+pick(['"'+x+'"' for x in yrs[:-1]])),(6,7,'=C7'),(8,9,'CHANGE'),(10,10,'YoY'),(11,12,'MIX')]:
        tile(25,j,end,title,navy,white,10,23,'left' if j==1 else 'right')
    for i in range(26,31):
        total=i==30
        labels=['"'+(v[2] if total else v[0][i-26])+'"' for v in VIEWS.values()]
        bg=pale if total else fog if i%2==0 else white
        tile(i,1,3,'='+byview(labels),bg,teal if total else navy,11,22)
        for j in (4,6):
            if total: formula='SUM('+col(j)+'26:'+col(j)+'29)'
            else: formula=byview([pick([v[1][i-26].replace('@',col(n)) for n in range(first+(j==6),11+(j==6))]) for v in VIEWS.values()])
            tile(i,j,j+1,'='+formula,bg,navy if j==4 else teal,11,22,'right',amount,total or j==6)
        for j,end,formula,fmt in [(8,9,f'F{i}-D{i}',amount),(10,10,f'IF(D{i}>0,H{i}/D{i},"")',pct),(11,12,f'IF(AND(MIN(F26:F29)>=0,F30>0),F{i}/F30,"")',pct)]:
            tile(i,j,end,'=IFERROR('+formula+',"")',bg,navy,10,22,'right',fmt,total)
    for pie in [False,True]:
        ch=DoughnutChart() if pie else BarChart()
        if pie: ch.holeSize=64
        else:
            ch.type='col'
            ch.grouping='clustered'
            ch.gapWidth=60
            ch.y_axis.numFmt='#,##0'
            ch.x_axis.tickLblPos='low'
        for n,j in enumerate([11] if pie else [4,6]):
            ch.add_data(Reference(s,min_col=j,min_row=26,max_row=29))
            ser=ch.series[-1]
            ser.cat=AxDataSource(strRef=StrRef(f="'Overview'!$A$26:$A$29"))
            if pie:
                ser.data_points=[DataPoint(idx=t,spPr=GraphicalProperties(solidFill=h)) for t,h in enumerate(inks)]
            else:
                ser.tx=SeriesLabel(v=['Prior year','Selected year'][n])
                ser.graphicalProperties.solidFill=[inks[0],inks[1]][n]
                ser.graphicalProperties.line.noFill=True
        ch.legend.position='r' if pie else 'b'
        left=6 if pie else 0
        ch.anchor=TwoCellAnchor(_from=AnchorMarker(col=left,row=9),to=AnchorMarker(col=left+6,row=23))
        s.add_chart(ch)
    for n,(label,ref,fmt) in enumerate([('TERMINAL GROWTH','Capital!B18',pct),('TERMINAL SHARE OF EV','DCFGuide!B10',pct),('WACC +1 PP   /   INR','Sensitivity!D11',amount),('IMPLIED Y6 FCFF   /   INR CR','DCFGuide!B20',amount)]):
        j=1+3*n
        alt=['FINAL EBIT MARGIN','FINAL NET MARGIN','FINAL FCFF   /   INR CR','CASH CHECK   /   INR CR'][n]
        other=['Drivers!K6','Income!K17','DCF!K11','CashFlow!F17'][n]
        label=f'=IF(DCF!B22="Scenario","{label}","{alt}")'
        tile(33,j,j+2,label,deep,mint,10,20)
        tile(34,j,j+2,f'=IF(DCF!B22="Scenario",IF(ISNUMBER({ref}),{ref},"n/a"),{other})',deep,white,14,24,'left',fmt)
    tile(35,1,12,'Select the gold cells to update both charts and the table. The valuation date stays fixed. See 08 for stress tests and 09 for implied cash flow.',fog,navy,10,22)
    tile(36,1,12,'Source    /    '+clean(r.get('source','Yahoo Finance via yfinance'))+'     ·     '+str(r['book'].basis)+'     ·     Blue inputs    /    Green links    /    Gold analyst fields',fog,slate,10,22)
    # Selected operating results use the same fiscal control as the charts.
    for n,(title,expr,fmt) in enumerate([
        ('SALES GROWTH','Drivers!@5',pct),('EBIT MARGIN','Drivers!@6',pct),
        ('NET MARGIN','Income!@17',pct),('CFO / PROFIT','IF(Income!@16>0,CashFlow!@8/Income!@16,"n/m")',pct),
        ('CASH CYCLE  /  D','IF(COUNT(Drivers!@10:@@12)=3,Drivers!@10+Drivers!@11-Drivers!@12,"n/m")',amount),
        ('NET DEBT / EBITDA','IF(Income!@9>0,(Balance!@12-Balance!@5)/Income!@9,"n/m")','0.00"x";(0.00"x");0.00"x"')]):
        j=n*2+1
        field=pick([expr.replace('@@', '@').replace('@',col(x)) for x in range(first+1,12)])
        tile(31,j,j+1,title,navy,mint,9,20)
        tile(32,j,j+1,'=IFERROR('+field+',"n/m")',fog,deep,13,25,'left',fmt)
    s.print_area='A1:L61'
    s.freeze_panes='A8'
    tile(37,1,6,'REVENUE    /    REPORTED AND PROJECTED     ·     INR CR',navy,white,10,23)
    tile(37,7,12,'AFTER-TAX OPERATING PROFIT AND FCFF     ·     INR CR',teal,white,10,23)
    for z in range(38,49): s.row_dimensions[z].height=15
    tile(49,1,2,'INR CR    /    RATIOS',deep,mint,10,22)
    trends=[('Revenue','Income',5,amount),('EBIT margin','Drivers',6,pct),('Group profit','Income',16,amount),
            ('Cash from operations','CashFlow',8,amount),('CapEx','CashFlow',9,amount),('NOPAT','DCF',7,amount),
            ('FCFF','DCF',11,amount),('FCFF / NOPAT','DCF',0,pct)]
    for j in range(3,13):
        hdr=yrs[j-1-first] if j>first else ''
        tile(49,j,j,hdr,teal if j>7 else deep,white,10,22,'center')
    for i,(title,tab,idx,fmt) in enumerate(trends,50):
        tile(i,1,2,title,pale if i in (50,56) else fog,deep,10,20)
        for j in range(first,12):
            ref=tab+'!'+col(j)+str(idx) if idx else f'IF(DCF!{col(j)}7>0,DCF!{col(j)}11/DCF!{col(j)}7,"")'
            tile(i,j+1,j+1,'=IFERROR('+ref+',"")',pale if i in (50,56) else fog if j<7 else white,teal if j>6 else navy,10,20,'right',fmt,i in (50,56))
    for group in [0,1]:
        ch=LineChart() if group else BarChart()
        if not group:
            ch.type='col'
            ch.legend=None
            ch.gapWidth=55
        else: ch.legend.position='b'
        lo=8 if group else first+1
        for row in ([55,56] if group else [50]):
            ch.add_data(Reference(s,min_col=lo,max_col=12,min_row=row,max_row=row),from_rows=True)
            ser=ch.series[-1]
            ser.tx=SeriesLabel(v=s.cell(row,1).value)
            ser.cat=AxDataSource(strRef=StrRef(f"'Overview'!${col(lo)}$49:$L$49"))
            if group:
                colour=teal if row==56 else navy
                ser.graphicalProperties.line.solidFill=colour
                ser.graphicalProperties.line.width=28575
                ser.marker.symbol='circle'
                ser.marker.size=5
                ser.marker.graphicalProperties.solidFill=colour
                ser.marker.graphicalProperties.line.solidFill=colour
            else:
                ser.data_points=[DataPoint(idx=u,spPr=GraphicalProperties(solidFill=teal if u+lo>7 else navy)) for u in range(13-lo)]
        ch.y_axis.numFmt='#,##0'
        ch.x_axis.tickLblPos='low'
        ch.anchor=TwoCellAnchor(_from=AnchorMarker(col=group*6,row=37),to=AnchorMarker(col=group*6+6,row=48))
        s.add_chart(ch)
    tile(58,1,12,'ENTERPRISE TO EQUITY    /    INR CRORE     ·     Values appear when the cash, evidence and model checks pass.',navy,white,10,22)
    for n,(label,f) in enumerate([('PV OF 5Y FCFF','DCFGuide!B6'),('+ PV TERMINAL','DCF!B17'),('ENTERPRISE VALUE','DCF!B18'),('+ EXCESS ASSETS','Capital!B19'),('– DEBT & CLAIMS','Capital!B8+Capital!B20'),('COMMON EQUITY','DCF!B19')]):
        j=n*2+1
        tile(59,j,j+1,label,fog,slate,9,20)
        tile(60,j,j+1,f'=IF(DCF!B22="Scenario",{f},"Pending")',pale if n in (2,5) else fog,navy,12,23,'left',amount)
    tile(61,1,12,'Cash cycle uses closing receivable, inventory and payable days. Net debt uses reported cash and book debt. Parentheses indicate negative values. n/m = not meaningful.',fog,slate,10,22)
    return s

steps=[
 ('First forecast FCFF','DCF!G11','Start with after-tax EBIT. Add D&A and subtract capital spending and the increase in trade working capital.'),
 ('PV of years 1 to 5','SUM(DCF!G14:K14)','Discount each annual cash flow at WACC for its year. The model assumes fiscal year-end payments.'),
 ('Reinvestment rate','Capital!B18/Capital!B23','Divide terminal growth by return on new capital. Higher growth requires higher reinvestment.'),
 ('Year 6 FCFF','DCF!B15','Grow year 5 after-tax EBIT by the terminal rate and retain the amount needed to fund that growth.'),
 ('PV of terminal value','DCF!B17','Divide year 6 FCFF by WACC less growth. Discount the resulting value back five years.'),
 ('Terminal share of EV','DCF!B17/DCF!B18','Divide discounted terminal value by enterprise value. A higher share increases reliance on the long run.'),
 ('Equity value','DCF!B19','Add excess cash and other non-operating assets to enterprise value. Deduct debt and other claims.'),
 ('Value per share (INR)','DCF!B20','Divide common equity value in INR crore by diluted shares in crore. Compare it with the fiscal close.')]
reverse=[
 ('Implied equity','Capital!B5*Capital!B21','Multiply the fiscal close by diluted shares to keep the comparison consistent with the DCF.'),
 ('Implied enterprise value','B15+Capital!B8+Capital!B20-Capital!B19','Add debt and other claims, then deduct excess cash and other non-operating assets.'),
 ('Less PV of years 1 to 5','B6','Keep the five explicit cash flows and WACC unchanged.'),
 ('Implied PV of terminal value','B16-B17','The residual is the amount of enterprise value the model must explain beyond the forecast.'),
 ('Implied year 5 terminal value','IF(B18>0,B18/DCF!K13,"")','Undo five years of discounting. A non-positive residual cannot support a positive perpetuity.'),
 ('Required year 6 FCFF','IF(B18>0,B19*(Capital!B17-Capital!B18),"")','Multiply the implied terminal value by WACC less growth. This is conditional on the chosen rates.'),
 ('Model less required FCFF','IF(B18>0,B8-B20,"")','A positive difference means the model projects more sustainable cash flow than the fiscal close requires.')]
def appendices(w,r):
    from openpyxl.formatting.rule import ColorScaleRule
    from openpyxl.styles import Border,Side
    d=w['DCF']
    for rg in list(d.merged_cells.ranges):
        if rg.min_row>=32: d.unmerge_cells(str(rg))
    d.delete_rows(32,10)
    d.column_dimensions['B'].width=20
    d.print_area='A1:K30'
    band(d,25,1,11,'TERMINAL VALUE    /    Fiscal year-end discounting',navy,white)
    for i,label,formula,fmt in [(26,'Terminal reinvestment','DCFGuide!B7',pct),(27,'PV of years 1 to 5','DCFGuide!B6',amount),(28,'Net non-operating adjustments','Capital!B19-Capital!B8-Capital!B20',amount)]:
        band(d,i,1,1,label,fog)
        band(d,i,2,2,'=IF(B22="Scenario",'+formula+',"")',pale,teal,11,24,'right',fmt)
    band(d,29,1,11,'Terminal FCFF = year 5 NOPAT x (1 + growth) x (1 - growth / return on new capital). Verify the reinvestment rate on DCFGuide.',fog)
    band(d,30,1,11,'Check inputs on Capital and confirm review in B22. Inspect the balance sheet and cash flow checks before relying on the model.',fog)
    for title,heading in [('Sensitivity','08    /    Valuation sensitivity'),('DCFGuide','09    /    DCF walkthrough and implied cash flow')]:
        s=w.create_sheet(title)
        s.sheet_view.showGridLines=False
        s.sheet_view.zoomScale=85
        s.sheet_properties.tabColor=teal
        s.sheet_properties.pageSetUpPr.fitToPage=True
        s.page_setup.orientation='landscape'
        s.page_setup.paperSize=s.PAPERSIZE_A3
        s.page_setup.fitToWidth=1
        s.page_setup.fitToHeight=1
        s.column_dimensions['A'].width=36
        for j in 'BCDEF': s.column_dimensions[j].width=22
        band(s,1,1,6,'EQUITYLENS    /    '+r['symbol']+'      ·      '+heading,deep,white,15,34)
        band(s,2,1,6,'=IF(DCF!B22="Scenario","Model scenario     /     Fiscal year-end valuation     /     INR crore unless stated","DRAFT     /     Complete the Capital inputs and review before using the valuation.")',fog,teal)
    s=w['Sensitivity']
    band(s,4,1,6,'INR PER DILUTED SHARE      /      WACC down the rows      ·      Terminal growth across columns      ·      WACC step 50 bp',navy,white)
    band(s,6,1,1,'WACC    /    GROWTH',navy,white,11,30)
    for j in range(2,7):
        for y,x,ref in [(6,j,'Capital!B18'),(j+5,1,'Capital!B17')]:
            increment='MIN(0.005,Capital!B18/2)' if y==6 and j<4 else '0.005'
            band(s,y,x,x,f'=IF(ISNUMBER({ref}),{ref}+({j}-4)*{increment},"")',teal if j==4 else navy,white,12,33,'center',pct)
    for i in range(7,12):
        for j in range(2,7):
            g=col(j)+'$6'
            f=f'=IF(AND(DCF!B22="Scenario",$A{i}>{g},$A{i}>0,{g}>=0,Capital!B23>{g}),(NPV($A{i},DCF!$G$11:$K$11)+DCF!$K$7*(1+{g})*(1-{g}/Capital!B23)/($A{i}-{g})/(1+$A{i})^5+Capital!B19-Capital!B8-Capital!B20)/Capital!B21,"")'
            band(s,i,j,j,f,pale if i==9 and j==4 else fog,navy,12,33,'center',amount)
    edge=Side(style='medium',color=navy)
    s['D9'].border=Border(left=edge,right=edge,top=edge,bottom=edge)
    s.conditional_formatting.add('B7:F11',ColorScaleRule(start_type='min',start_color='F6CFAB',mid_type='percentile',mid_value=50,mid_color='F2F6FA',end_type='max',end_color='73D4BF'))
    band(s,13,1,6,'STRESS TESTS    /    The outlined cell is the base case. Changes below are relative to that value.',navy,white)
    for j,name in enumerate(['Scenario','WACC','Growth','INR per share','Change vs base','Gap to close'],1): band(s,14,j,j,name,fog,navy,10,23,'center')
    for i,(title,t) in enumerate([('Base case','D9'),('WACC up 1 percentage point','D11'),('Lowest growth tested','B9'),('Both changes','B11'),('WACC down 1 point','D7')],15):
        band(s,i,1,1,title,fog)
        for j,q in enumerate(['A'+t[1:],t[0]+'6',t,t+'/$D$9-1',t+'/Capital!B5-1'],2):
            band(s,i,j,j,f'=IFERROR(IF(ISNUMBER({t}),{q},""),"")',pale if j==4 else fog,navy,11,24,'center',amount if j==4 else pct)
    band(s,21,1,6,'Each cell discounts all five cash flows again. Growth changes terminal reinvestment while return on new capital stays fixed.',fog)
    band(s,22,1,6,'Growth steps down by 50 bp or half the base rate, whichever is smaller. Blank prices indicate missing inputs or invalid combinations.',fog)
    s=w['DCFGuide']
    for y,head,seq in [(4,'HOW THE CASH FLOWS BECOME A SHARE PRICE',steps),(14,'REVERSE DCF    /    What year 6 cash flow would justify the fiscal close?',reverse)]:
        band(s,y,1,6,head,teal if y==14 else navy,white)
        for i,(label,f,note) in enumerate(seq,y+1):
            bg=pale if i in (12,20) else fog if i%2 else white
            band(s,i,1,1,label,bg,navy,11,34)
            band(s,i,2,2,f'=IFERROR(IF(DCF!B22="Scenario",{f},""),"")',bg,teal,11,34,'right',pct if i in (7,10) else amount)
            band(s,i,3,6,note,bg,navy,10,34,'left','General',False)
    band(s,23,1,6,'The reverse DCF isolates one unknown. Different discount rates, growth rates or near-term cash flows would change the result.',navy,white,10,28)

# Source text is a record supplied by an analyst, not external verification.
def documented(z):
    from datetime import date
    parts=clean(z or '').split('|',2)
    if len(parts)!=3 or not all(item.strip() for item in parts): return False
    try:
        return date.fromisoformat(parts[0].strip()).isoformat()==parts[0].strip()
    except ValueError: return False

def evidence(r,w,auto,inputs,refs,dates,first,overrides,reason):
    k,a,cf,d=w['Capital'],w['Drivers'],w['CashFlow'],w['DCF']
    # Keep the regression schedule below the capital input register.
    issues=[]
    k['A8']='Debt at market value (INR cr)'
    k['A13']='Pre-tax debt cost'
    k['A14']='Marginal tax rate'
    k['A18']='Terminal growth'
    k['A28']='Stable reinvestment rate'
    k['A29']='Borrowing spread over risk-free'
    if 29 in auto: k['C29']='No financing debt at the valuation date. Debt carries zero weight.'
    k['A30']='Debt per balance sheet'
    k['B30']='=Balance!F12'
    k['B30'].number_format=amount
    k['A31']='After-tax debt cost'
    k['B31']='=IF(COUNT(B13:B14)=2,B13*(1-B14),"")'
    k['B31'].number_format=pct
    k['A32']='Cost of equity contribution'
    k['B32']='=IF(COUNT(B12,B15)=2,B12*B15,"")'
    k['A33']='Debt contribution'
    k['B33']='=IF(COUNT(B16,B31)=2,B16*B31,"")'
    for i in (32,33): k['B'+str(i)].number_format=pct
    k['B17']='=IF(COUNT(B32:B33)=2,SUM(B32:B33),"")'
    k['B13']='=IF(B8=0,IF(ISNUMBER(B8),0,""),IF(COUNT(B10,B29)=2,B10+B29,""))'
    k['B18']='=IF(COUNT(B23,B28)=2,B23*B28,"")'
    k['B18'].number_format=pct
    k['B18'].fill=fill(pale)
    k['C18']='Stable reinvestment rate x terminal return on new capital. Compare with long-run nominal growth in INR.'
    k['C13']='=IF(B8=0,"No interest-bearing debt or valuation pending","Risk-free yield plus current issuer spread. See row 29.")'
    for i in [13,30,31,32,33]:
        k.merge_cells(start_row=i,end_row=i,start_column=3,end_column=11)
    k['C30']='Book debt is shown for comparison. Use a traded debt value or a supported estimate for row 8.'
    k['C31']='The marginal tax rate assumes the tax shield is usable. Document any limitations in the input register.'
    k['C32']='Equity weight times cost of equity. The equity weight uses ordinary market capitalisation.'
    k['C33']='Debt weight times after-tax borrowing cost. Add this to the equity contribution to derive WACC.'
    k['A25']='Use values at the fiscal date. Debt cost for WACC uses an issuer spread. Forecast interest uses opening debt and its own borrowing rate.'
    k['A24']='Gold = analyst input. Enter each citation as YYYY-MM-DD | source or filing page | calculation or reason. Verify it before sign-off.'
    for i in (28,29):
        k.merge_cells(start_row=i,end_row=i,start_column=3,end_column=11)
        k.row_dimensions[i].height=32
    for i in fields:
        u='B'+str(i)
        if i in auto: continue
        note=clean(refs.get(i,''))
        if inputs.get(i) is not None and (not documented(note) or len(note)<=15):
            issues.append('Check date, source and basis for '+fields[i])
        k[u].fill=fill(sand)
        k[u].font=Font(name='Calibri',color=blue,bold=True,size=11)
        k['C'+str(i)].alignment=Alignment(vertical='center',wrap_text=True)
        k.row_dimensions[i].height=34
    for i in (8,14,28,29): k['A'+str(i)].font=Font(name='Calibri',color=navy,bold=True)
    k['C22']='Confirm pricing date, underlying filings, tax shield, bridge items and feasibility of stable growth.'
    # Cash differences are matched to signed, sourced reconciling amounts.
    scope=r.get('scope',{})
    for i,label in [(24,'Documented scope adjustment'),(25,'Unreconciled cash difference'),(26,'Documented other cash movement'),(27,'Unreconciled other movement')]:
        band(cf,i,1,1,label,navy if i%2 else fog,white if i%2 else navy,10,22)
    band(cf,29,1,11,'CASH NOTES     /     Signed reconciliations in INR crore. Verify cash definitions, FX, restricted cash and overdrafts.',navy,white)
    for j in range(first,7):
        x=col(j)
        year=dates[j-first].year
        adj,other,why=scope.get(year,(None,None,''))
        if any(z is not None and not num(z) for z in (adj,other)): raise ValueError('Cash adjustments must be numeric.')
        cf[x+'23']=f'=IF(ISNUMBER({x}22),{x}18-{x}22,{x}18)'
        for i,z in [(24,adj),(26,other)]:
            band(cf,i,j,j,z,sand,blue,10,22,'right',amount)
        for i,src in [(25,17),(27,23)]:
            band(cf,i,j,j,f'={x}{src}-SUM({x}{i-1})',pale,navy,10,22,'right',amount)
        ri=30+j-first
        band(cf,ri,1,1,str(year)+'    /    Evidence',fog)
        band(cf,ri,2,11,safe(clean(why)) if why else None,sand,navy,10,32,'left','General',False)
        if (adj or other) and not documented(why): issues.append(str(year)+' cash adjustment needs dated evidence')
    cf['A23']='Other movement incl. unreported FX'
    cf['A21']='Scope difference = cash flow closing cash less balance sheet cash. A signed adjustment must explain any difference.'
    cf.merge_cells('A21:K21')
    base=clean(r.get('basis_note',''))
    if not documented(base) or len(base)<=15: issues.append('Dated forecast rationale and reporting basis')
    if overrides and not documented(reason): issues.append('Dated forecast override explanation')
    band(a,36,1,11,'FORECAST REVIEW     /     Check the historical range and sample size before accepting each forecast.',navy,white)
    band(a,37,1,11,safe(base) if base else None,sand,navy,11,45,'left','General',False)
    for j,(label,end) in enumerate([('Operating driver',1),('Periods',2),('Low',3),('Median',4),('High',5),('Year 1',6),('Year 5',7),('Method',9)],1):
        band(a,38,j,end,label,teal,white,10,22)
    band(a,38,10,11,'Range check',teal,white,10,22)
    for i in range(5,17):
        row=i+34
        hist='B'+str(i)+':F'+str(i)
        fmt=amount if i in (10,11,12,16) else pct
        band(a,row,1,1,a['A'+str(i)].value,fog,navy,10,22)
        for j,expr in enumerate([f'COUNT({hist})',f'MIN({hist})',f'MEDIAN({hist})',f'MAX({hist})',f'G{i}',f'K{i}'],2):
            if 3<=j<=5: expr=f'IF(B{row}>0,{expr},"")'
            band(a,row,j,j,'='+expr,pale if j in (4,6,7) else fog,navy,10,22,'right','0' if j==2 else fmt)
        method='Analyst override' if any(t[0]==i for t in (overrides or {})) else 'Opening debt test' if i==14 else 'Historical median'
        band(a,row,8,9,method,fog,blue,10,22)
        band(a,row,10,11,f'=IF(B{row}=0,"No history",IF(AND(MIN(G{i}:K{i})>=C{row},MAX(G{i}:K{i})<=E{row}),"Within range","Review deviation"))',fog,teal,10,22)
    # Keep evidence and cash gates live after Excel edits as well.
    parts=['ISNUMBER(Capital!B28)','Capital!B28>=0','Capital!B28<1','Capital!B14>=0','Capital!B14<=1','Capital!B8>=0','Capital!B29>=0','Capital!B18<=Capital!B10','Capital!B21>=Capital!B6','MAX(Drivers!G8:K8)<=1','MAX(Drivers!G15:K15)<=1','MIN(Balance!G9:K9)>=0','MIN(Balance!G13:K13)>=0','IF(Balance!F12>0,Capital!B8>0,Capital!B8=0)']
    def record(addr):
        return f'AND(LEN({addr})>15,MID({addr},5,1)="-",MID({addr},8,1)="-",LEN({addr})-LEN(SUBSTITUTE({addr},"|",""))>=2)'
    for i in fields:
        if i not in auto: parts.append(record('Capital!C'+str(i)))
    parts.append(record('Drivers!A37'))
    if overrides: parts.append(record('Drivers!B34'))
    for j in range(first,7):
        x=col(j)
        parts.extend([f'ABS(CashFlow!{x}25)<0.01',f'ABS(CashFlow!{x}27)<0.01',f'IF(ABS(SUM(CashFlow!{x}24))+ABS(SUM(CashFlow!{x}26))>0,{record("CashFlow!B"+str(30+j-first))},1)'])
    # Use historical operating data as a cross-check, never as an automatic terminal assumption.
    band(a,52,1,11,'REINVESTMENT     /     Compare the terminal inputs with observed and forecast capital requirements.',navy,white)
    band(a,53,1,1,'INR crore unless stated',deep,white,10,22)
    for j in range(first,12): band(a,53,j,j,w['Income'].cell(4,j).value,teal if j>6 else deep,white,10,22,'center')
    for idx,label in enumerate(['After-tax EBIT proxy','Net CapEx','Change in trade NWC','Operating reinvestment','Reinvestment / after-tax EBIT','Change in after-tax EBIT','Prior-year reinvestment return proxy'],54):
        band(a,idx,1,1,label,fog,navy,10,22)
    for j in range(first,12):
        x,p=col(j),col(j-1)
        spec={54:f'IF(AND(ISNUMBER({x}7),{x}7>=0,{x}7<=1),Income!{x}11-MAX(0,Income!{x}11)*{x}7,"")',
              55:f'CashFlow!{x}9-Income!{x}10'}
        if j>first:
            spec.update({56:f'{x}26',57:f'{x}55+{x}56',58:f'IF(AND(ISNUMBER({x}54),{x}54>0),{x}57/{x}54,"")',
                         59:f'IF(COUNT({p}54:{x}54)=2,{x}54-{p}54,"")'})
        if j>first+1: spec[60]=f'IF(AND({p}57>0,ISNUMBER({x}59)),{x}59/{p}57,"")'
        for idx,expr in spec.items():
            band(a,idx,j,j,'=IFERROR('+expr+',"")',pale if idx in (58,60) else fog,navy,10,22,'right',pct if idx in (58,60) else amount,idx in (58,60))
    for idx,label,row,ref in [(62,'Reinvestment rate',58,'Capital!B28'),(63,'Return on new capital',60,'Capital!B23')]:
        band(a,idx,1,1,label,navy,white,10,24)
        for left,txt,f in [(2,'Historical median',f'MEDIAN(B{row}:F{row})'),(5,'Forecast median',f'MEDIAN(G{row}:K{row})'),(8,'Terminal input',f'IF(ISNUMBER({ref}),{ref},"")')]:
            band(a,idx,left,left+1,txt,fog,slate,10,24)
            band(a,idx,left+2,left+2,'=IFERROR('+f+',"")',pale,teal,10,24,'right',pct)
    band(a,65,1,11,'Row 60 divides the annual change in after-tax EBIT by prior positive reinvestment. One-year lags, tax changes and acquisitions can distort this proxy.',fog,navy,10,26)
    band(a,66,1,11,'Compare the historical and forecast figures with mature project economics. Explain the chosen long-run return and reinvestment in Capital rows 23 and 28.',fog,navy,10,26)
    for j in range(7,12):
        x=col(j)
        band(d,24,j,j,f'={x}11-(Drivers!{x}54-Drivers!{x}57)',pale,navy,10,21,'right',amount)
    band(d,24,1,1,'FCFF reconciliation difference',navy,white,10,21)
    parts.extend(['COUNT(G24:K24)=5','MIN(G24:K24)>-0.01','MAX(G24:K24)<0.01'])
    if issues: k['B22']='NO'
    d['B22']=d['B22'].value.replace('B23=0','B23=0,'+','.join(parts)).replace('COUNTA(Capital!C5:C6,Capital!C9:C11,Capital!C18:C21)=9','COUNTA(Capital!C5:C6,Capital!C9:C11,Capital!C19:C21)=8')
    if len(d['B22'].value)>8100: raise ValueError('The review formula is too long.')
    band(k,35,1,11,'LONG-RUN CHECKS   /   Growth cannot exceed the INR risk-free yield in this model. WACC and return on new capital must exceed growth.',navy,white,10,24)
    band(k,36,1,11,'Use a dated basis for all forward inputs. The source format is checked automatically. Verify the figures against the source before approval.',fog,navy,10,24)
    band(k,37,1,11,'Forecast payout and D&A / opening PPE must be within 0–100%. Check any special distributions, dilution or atypical capital intensity separately.',fog,navy,10,24)
    return issues

def build(r,inputs,refs,review=False,overrides=None,reason=''):
    b=r['book']
    if not b.industrial or not b.annual or b.source.currency!='INR':
        raise ValueError('The FCFF model requires annual INR data for a non-financial issuer.')
    w=load_workbook(BytesIO(baseline(r)))
    dash,a,inc,bs,cf,k,d=w.worksheets
    dates=b.dates[-5:]
    first=7-len(dates)
    auto=automatic(r)
    old=k.max_row
    k.move_range('A29:E'+str(old),rows=11,cols=0,translate=True)
    if 9 in auto: k['B9']=f'=IFERROR(SLOPE(D42:D{old+11},E42:E{old+11}),"")'
    for i,label in fields.items():
        if i in auto: continue
        val=inputs.get(i)
        note=clean(refs.get(i,''))
        if val is not None and (not num(val) or not note): raise ValueError('Enter a value and dated source for '+label)
        k['B'+str(i)].value=val
        k['C'+str(i)].value=safe(note) if note else None
        k['B'+str(i)].number_format=pct if i in ratekeys else amount
        k['B'+str(i)].fill=fill(sand)
        if i in (5,6,8,14,23): k.merge_cells(start_row=i,end_row=i,start_column=3,end_column=11)
    for i in (5,6,8,29):
        if i in auto:
            if i in (8,29): k['B'+str(i)]=0
            if i==29: continue
            k.merge_cells(start_row=i,end_row=i,start_column=3,end_column=11)
            k['C'+str(i)]=safe(clean(r.get('source','Yahoo Finance via yfinance'))+'   /   '+str(dates[-1].date()))
    k['A23']='Terminal return on new capital'
    k['B22']='YES' if review else 'NO'
    k['A24']='Yellow cells require dated sources. Review the cash scope, rates, claims and forecasts before entering YES in B22.'
    k['C22']='Review includes cash scope, accounting basis, reinvestment, historical rates and forecast drivers.'
    k['A9']='Regression beta' if 9 in auto else 'Analyst beta'
    k['A22']='Inputs and scope confirmed?'
    k['A7']='Market equity'
    k['B7']='=IF(COUNT(B5:B6)=2,B5*B6,"")'
    k['B15']='=IFERROR(IF(COUNT(B7:B8)=2,B7/(B7+B8),""),"")'
    k['B16']='=IF(ISNUMBER(B15),1-B15,"")'
    for i in (5,6,9,10,11,18,19,20,21,23):
        k['C'+str(i)].alignment=Alignment(wrap_text=True,vertical='center')
        k.row_dimensions[i].height=31
    a['B34'].alignment=Alignment(wrap_text=True,vertical='center')
    a.row_dimensions[34].height=43
    k['A27']='If market history is insufficient or stale, supply and source an independent beta. NO in B22 withholds the price.'
    if not b.rows[dates[-1]].get('debt') and b.rows[dates[-1]].get('debt')==0:
        for j in range(7,12):
            a.cell(14,j).value='=IF('+col(j)+'21=0,0,IFERROR(MEDIAN(B14:F14),""))'
    d['A15']='Steady-state FCFF'
    d['B15']='=IF(B22="Scenario",K7*(1+Capital!B18)*(1-Capital!B18/Capital!B23),"")'
    cf['A17']='Cash less balance sheet cash'
    cf['A18']='FX and other cash movements'
    cf['A19']='Cash roll-forward difference'
    cf['A20']='Actual closing cash may differ from balance sheet cash. Verify the cash definitions before review. Forecast starts from balance sheet cash.'
    cf['A21']='Cash scope check • actuals'
    a['A27']='Profit less cash dividends'
    a['A30']='Historical medians are a starting point. Gold forecast cells are manual inputs. See the driver review below and document deviations.'
    a['A32']='D&A uses opening PPE. Trade NWC only. Check leases, NCI, loss years and reinvestment. Interest uses opening debt.'
    cf['A22']='Reported FX movement'
    cf['A23']='Unexplained / other movement'
    bs['A18']='Group equity roll-forward check'
    k.column_dimensions['B'].width=20
    for i in (5,6,9,10,11,18,19,20,21,22,23):
        k['B'+str(i)].font=Font(name='Calibri',bold=True,size=11,color=blue if i not in auto else navy)
    a['A34']='Forecast rationale'
    a.merge_cells('B34:K34')
    a['B34']=safe(clean(reason)) if reason else 'Historical medians. No individual forecast overrides.'
    for j in range(first,12):
        x=col(j)
        if j<=6:
            cf[x+'18']=f'={x}14-{x}8-{x}10-{x}13'
            fx=b.rows[dates[j-first]].get('fx')
            if fx is not None and isfinite(float(fx)): cf[x+'22']=float(fx)/b.scale
            cf[x+'23']=f'=IF(ISNUMBER({x}22),{x}18-{x}22,"")'
        else:
            cf[x+'17']=f'={x}16-Balance!{x}5'
            cf[x+'18']='=0'
            bs[x+'18']=f'={x}15-{col(j-1)}15-Income!{x}16+CashFlow!{x}11'
        cf[x+'19']=f'={x}16-{x}15-{x}8-{x}10-{x}13-{x}18'
        for h in (17,18,19,22,23): cf[x+str(h)].number_format=amount
        bs[x+'18'].number_format=amount
    if overrides and not clean(reason): raise ValueError('Document the forecast changes.')
    for (i,j),v in (overrides or {}).items():
        if i not in range(5,17) or j not in range(7,12) or not num(v): raise ValueError('Invalid forecast cell.')
        a.cell(i,j).value=v
        a.cell(i,j).fill=fill(sand)
    # Never display a price for a broken model. Historical cash scope requires explicit analyst review.
    gate=d['B22'].value.replace('CashFlow!B17:K17','CashFlow!G17:K19').replace('CashFlow!G17:K19','CashFlow!G17:K19,Balance!G18:K18')
    gate=gate.replace('K11>0','K11>0,K7>0,ISNUMBER(Capital!B23),COUNTA(Capital!C23)=1,Capital!B23>Capital!B18,Capital!B18>=0,Capital!B10>=0,Capital!B11>0,Capital!B19>=0,Capital!B20>=0,MIN(Drivers!G8:K13)>=0,MIN(Drivers!G14:K15)>=0,MIN(Income!G5:K5)>0,MIN(Balance!G11:K11)>=0')
    d['B22']=gate.replace('COUNTA(Capital!C9:C11,Capital!C18:C21)=7','COUNTA(Capital!C5:C6,Capital!C9:C11,Capital!C18:C21)=9')
    # New dashboard. All forecast numbers refer to the original linked schedules.
    w.remove(dash)
    dash=dashboard(w,r,first,dates)
    checks=[]
    for tab,ids in [('Income',[5,6,10,11,12,14,15,16]),('Balance',[5,6,7,8,10,11,12,14,15]),('CashFlow',[8,9,10,11,13,15,16])]:
        checks.extend('COUNT('+tab+'!'+col(first)+str(i)+':F'+str(i)+')' for i in ids)
    d['B23']='='+str(len(dates)*len(checks))+'-'+'-'.join(checks)
    appendices(w,r)
    for s in w:
        s.sheet_view.showGridLines=False
        s.sheet_properties.pageSetUpPr.fitToPage=True
        s.page_setup.orientation='landscape'
        s.page_setup.paperSize=s.PAPERSIZE_A3
        s.page_setup.fitToWidth=1
        s.page_setup.fitToHeight=1 if s!=k else 0
        s.sheet_properties.tabColor=teal if s in (dash,d) else navy
        if s==dash or s.title in ('Sensitivity','DCFGuide'): continue
        s['A2']=s['A2'].value.replace('Yahoo Finance via yfinance',r.get('source','Yahoo Finance via yfinance'))
        s.column_dimensions['A'].width=41
        s.row_dimensions[1].height=31
        s['A1'].font=Font(name='Calibri',size=14,bold=True,color=white)
        s.freeze_panes='B5'
        for i in range(5,min(42,s.max_row+1)):
            if s==d and i>23: continue
            if i in ([9,11,16] if s==inc else [10,14,16,17] if s==bs else [8,10,13,16,19] if s==cf else [7,11,14,18,20] if s==d else [12,17] if s==k else [20,22,25]):
                for cell in s[i]:
                    cell.fill=fill(pale)
                    cell.font=Font(name='Calibri',bold=True,size=11,color=navy)
            if not s.row_dimensions[i].height: s.row_dimensions[i].height=19
    pending=evidence(r,w,auto,inputs,refs,dates,first,overrides,reason)
    reference_rows(r,w)
    # Keep spreadsheet, cached values and PDF status in agreement.
    for sheet in w:
        for row in sheet:
            for cell in row:
                if cell.data_type=='f' and 'Reviewed' in cell.value: cell.value=cell.value.replace('Reviewed','Scenario')
    k['A22']='Enable scenario calculation?'
    k['C22']='YES enables calculation if the checks pass. It does not imply human approval. Type NO to suppress a price.'
    k['A27']='Beta requires 60 aligned returns and a recent observation at the fiscal date. Missing observations require dated evidence.'
    k['C31']='A historical effective tax rate is a proxy. Check the marginal rate and tax shield before relying on the result.'
    k['C30']='The default is a book debt proxy where available. Replace it with a supported market value for a final model.'
    k['A36']='Green linked estimates may contain proxies. Open the evidence links near row 82. Verify the figures independently.'
    k['C13']='=IF(B8=0,"No debt or input pending","Risk-free yield plus spread. See row 29 for the method.")'
    d['A22']='Calculation status'
    d['A30']='Review the Capital evidence and the CashFlow reconciliation. A scenario is an estimate based on the stated assumptions.'
    if r.get('moments'):
        k['A27']='The connected app prefers its own fiscal-date return history when available. Adjusted returns may produce a different beta.'
    if r.get('formulas',{}).get(23):
        k['C18']='Median reinvestment x terminal return. New investment is assumed to earn the base WACC unless overridden.'
    if r.get('formulas',{}).get(14): k['A14']='Effective tax proxy'
    if r.get('moments'): k['A9']='Price regression beta'
    if r.get('formulas',{}).get(29): k['A29']='Synthetic spread over INR rate' if r.get('tcs_bridge') else 'Historical spread proxy'
    if r.get('formulas',{}).get(8): k['A8']='Debt carrying value proxy'
    if r.get('formulas',{}).get(23):
        k['C18']='Stable reinvestment x base WACC. Sensitivity holds this base return on new capital constant.'
    if r.get('trace'):
        cf['A20']='TCS filing totals matched to reported assets and cash flow closing balances. CashFlow rows 36–41 retain provider values.'
    if r.get('formulas',{}).get(9): k['A9']='Price regression beta'
    if 9 in auto: k['C9']='Yahoo adjusted TCS and Nifty 50 returns through '+str(market(b,r['benchmark'])[-1][0].date()) if r['symbol']=='TCS.NS' else 'Yahoo aligned stock and Nifty 50 returns through '+str(market(b,r['benchmark'])[-1][0].date())


    a.sheet_view.zoomScale=75
    from openpyxl.worksheet.pagebreak import Break
    a.row_breaks.append(Break(id=35))
    a.page_setup.fitToHeight=0
    a.print_title_rows='1:2'
    k.print_title_rows='1:2'
    if 9 in auto: k.row_breaks.append(Break(id=39))
    # Historical reconstruction uses the same tax convention as Drivers 54.
    band(d,3,1,11,'Historical tax uses the effective rate. N/M = unavailable (opening trade NWC or tax base). N/A = no historical discounting.',fog,navy,10,23)
    for j in range(first,12):
        x=col(j)
        band(d,31,j,j,f'=Income!{x}5',pale if j>6 else fog,teal,10,22,'right',amount)
        if j>6: continue
        formulas=[f'=Income!{x}11',
                  f'=IF(ISNUMBER(Drivers!{x}54),{x}5-Drivers!{x}54,"N/M")',
                  f'=IF(ISNUMBER({x}6),{x}5-{x}6,"N/M")',
                  f'=Income!{x}10', f'=CashFlow!{x}9',
                  'N/M' if j==first else f'=Drivers!{x}26',
                  f'=IF(COUNT({x}7:{x}10)=4,{x}7+{x}8-{x}9-{x}10,"N/M")',
                  'N/A','N/A','N/A']
        for i,formula in enumerate(formulas,5):
            band(d,i,j,j,formula,pale if i in (7,11) else fog,slate if i>=12 else navy,10,20,'right',amount,i in (7,11))
        check=f'=IF(ISNUMBER({x}11),{x}11-(Drivers!{x}54-Drivers!{x}57),"N/M")'
        band(d,24,j,j,check,pale,navy,10,21,'right',amount)
    band(d,31,1,1,'Revenue for reference',navy,white,10,22)
    d.print_area='A1:K31'
    calc=Calc(w)
    gaps=[s.title+' '+s.cell(4,j).value+' '+s.cell(i,1).value for j in range(first,7) for s,ids in [(inc,[5,6,10,11,12,14,15,16]),(bs,[5,6,7,8,10,11,12,14,15]),(cf,[8,9,10,11,13,15,16])] for i in ids if not num(s.cell(i,j).value)]
    if gaps: raise ValueError('Required historical data missing. Check the filing for '+', '.join(gaps[:6]))
    for j in range(7,12):
        for i in range(5,17):
            if not num(calc('Drivers',col(j)+str(i))): raise ValueError('Supply a documented forecast for '+a.cell(i,1).value)
    issues=pending+[fields[i] for i in fields if not num(calc('Capital','B'+str(i)))]
    for j in range(first,7):
        if any(abs(calc('CashFlow',col(j)+str(i)))>=.01 for i in (25,27)):
            issues.append(str(dates[j-first].year)+' cash reconciliation')
    def cap(n): return calc('Capital','B'+str(n))
    if num(cap(18)):
        if num(cap(10)) and cap(18)>cap(10): issues.append('Terminal growth exceeds the model risk-free ceiling')
        if num(cap(17)) and cap(18)>=cap(17): issues.append('WACC must exceed growth')
    if num(cap(21)) and num(cap(6)) and cap(21)<cap(6): issues.append('Check share dilution against ordinary shares')
    if 23 in r.get('formulas',{}) and fields[23] in issues and not num(cap(17)) and len(issues)>1: issues.remove(fields[23])
    if not review: issues.append('Scenario disabled')
    if calc('DCF','B22')!='Scenario' and not issues: issues.append('Check rates, balance sheet, cash and terminal economics')
    for j in range(7,12):
        if calc('Balance',col(j)+'5')<0: issues.append('Cash shortfall in '+str(dates[-1].year+j-6))
    if calc('DCF','B22')=='Scenario':
        if issues: raise ValueError('Resolve pending review items first.')
        if abs(calc('Sensitivity','D9')-calc('DCF','B20'))>0.001: raise ValueError('Base sensitivity does not reconcile.')
    return w,calc,issues

def show(z,style='n'):
    if not num(z): return '—'
    if abs(z)<1e-7: z=0
    a=abs(z)
    txt={'p':f'{a:.2%}','n':f'{a:,.0f}','f':f'{a:,.2f}','d':f'{a:,.1f}','x':f'{a:.3f}'}[style]
    return '('+txt+')' if z<0 else txt

def report(r,w,C,issues):
    buf=BytesIO()
    H=840
    p=canvas.Canvas(buf,pagesize=(960,H))
    p.setTitle(r['name']+' | Financial model and valuation')
    p.setAuthor('EquityLens AI')
    b=r['book']
    dates=b.dates[-5:]
    start=7-len(dates)
    years=list(range(start,12))
    base=str(dates[-1].date())
    source=r.get('source','Yahoo Finance via yfinance')
    def V(s,i,j=2): return C(s,col(j)+str(i))
    def X(i): return V('Capital',i)
    def D(i): return V('DCF',i)
    good=D(22)=='Scenario'
    demo=r.get('demo',False)
    def box(x,y,w,h,c):
        p.setFillColor(HexColor('#'+c))
        p.rect(x,H-y-h,w,h,stroke=0,fill=1)
    def text(x,y,z,size=11,color=navy,b=False,align='l',limit=None):
        z=clean(z).replace('₹','INR ').replace('×','x').replace('−','-').replace('•','·')
        font='Helvetica-Bold' if b else 'Helvetica'
        if limit:
            size=max(8,min(size,limit*size/max(.1,stringWidth(z,font,size))))
            if stringWidth(z,font,size)>limit:
                while stringWidth(z+'...',font,size)>limit: z=z[:-1]
                z+='...'
        p.setFont(font,size)
        p.setFillColor(HexColor('#'+color))
        {'l':p.drawString,'r':p.drawRightString,'c':p.drawCentredString}[align](x,H-y,z)
    def line(x,y,x1,y1,color='D6E0E8',lw=.7):
        p.setLineWidth(lw)
        p.setStrokeColor(HexColor('#'+color))
        p.line(x,H-y,x1,H-y1)
    def header(i,title,topic):
        box(0,0,960,H,white)
        box(0,0,960,38,deep)
        box(29,12,4,13,mint)
        box(36,9,4,16,mint)
        box(43,6,4,19,mint)
        text(55,23,'EQUITYLENS   /   AI',11,white,True)
        text(185,23,topic.upper(),9,mint,True)
        text(928,23,('ILLUSTRATIVE COMPANY     /     ' if demo else '')+r['symbol']+'     /     '+base+'     /     '+f'{i:02}    OF    09',10,white,True,'r')
        text(30,78,title,26,deep,True,limit=618)
        text(928,64,'INR CRORE    /    EXCEPT PER SHARE AND RATIOS',9,slate,True,'r')
        text(928,81,'A   Reported period      /      E   Model forecast',10,teal,True,'r')
        line(30,97,930,97)
        line(30,H-36,930,H-36)
        text(30,H-18,source+'    /    '+str(b.basis),9,slate,limit=535)
        text(930,H-18,('FICTIONAL DATA   /   FORMAT EXAMPLE' if demo else 'VALUATION SCENARIO   /   FISCAL CLOSE' if good else 'DRAFT   /   VALUATION WITHHELD'),9,teal if good else '99591D',True,'r')
    def note(y,title,body):
        box(30,y,900,49,fog)
        box(30,y,3,49,teal)
        text(44,y+18,title,11,navy,True,limit=860)
        text(44,y+36,body,10,slate,limit=866)
    def Y(j):
        return str(dates[j-start].year)+'A' if j<=6 else str(dates[-1].year+j-6)+'E'
    def table(s,rows,hi,perc=(),y=111,height=22,cols=None,labels=None,dec=()):
        cols=cols or years
        width=670/len(cols)
        box(30,y,900,24,navy)
        text(40,y+16,'INR crore' if s!='Drivers' else 'Forecast assumption',10,white,True)
        for u,j in enumerate(cols):
            x=260+width*u
            if j>6: box(x,y,width,24,teal)
            text(x+width-8,y+16,Y(j),10,white,True,'r')
        for n,i in enumerate(rows):
            yy=y+24+n*height
            bold=i in hi
            if bold or n%2==0: box(30,yy,900,height,pale if bold else fog)
            text(40,yy+height*.68,(labels or {}).get(i,w[s].cell(i,1).value),10.5,navy,bold,limit=213)
            for u,j in enumerate(cols):
                x=260+width*u
                val=V(s,i,j)
                text(x+width-8,yy+height*.68,val if val in ('N/A','N/M') else show(val,'p' if i in perc else 'f' if i in dec else 'n'),10.5,teal if j>6 else navy,bold,'r',width-12)
        line(260+width*sum(j<=6 for j in cols),y+24,260+width*sum(j<=6 for j in cols),y+24+height*len(rows),'ADCACB')
    def pair(x,y,width,label,value,em=False):
        if em: box(x,y,width,22,pale)
        else: line(x,y+22,x+width,y+22)
        text(x+7,y+15,label,10.5,slate if not em else navy,em,limit=width*.65)
        text(x+width-8,y+15,value,11,navy,True,'r',width*.32)
    def growth(i,n=5):
        u=V('Income',i,6)
        return (V('Income',i,11)/u)**(1/n)-1 if u>0 and V('Income',i,11)>0 else None
    header(1,r['name'],'Valuation dashboard')
    if good:
        cards=[('DCF PER SHARE',show(D(20),'f'),'INR per diluted share'),('FISCAL CLOSE',show(X(5),'f'),'INR per listed share'),('IMPLIED GAP',show(D(21),'p'),'Relative to fiscal close'),('COST OF CAPITAL',show(X(17),'p'),'Terminal growth   '+show(X(18),'p'))]
    else:
        cards=[('REVENUE',show(V('Income',5,6)),Y(6)+'   /   INR cr'),('OPERATING EBIT',show(V('Income',11,6)),Y(6)+'   /   INR cr'),('FORECAST SALES CAGR',show(growth(5),'p'),'Five-year projection'),('VALUATION','Pending','See inputs on page 6')]
    for j,(label,val,unit) in enumerate(cards):
        x=30+227*j
        box(x,111,219,88,deep if j==0 else fog)
        text(x+13,132,label,9,mint if j==0 else slate,True)
        text(x+13,162,val,24,white if j==0 else navy,True,limit=191)
        text(x+13,186,unit,10,white if j==0 else slate)
    def O(a): return C('Overview',a)
    text(30,222,O('G7')+'    /    '+O('F25')+' versus '+O('D25'),13,deep,True)
    text(930,222,'FISCAL YEAR     '+O('F25')+'       /       VIEW     '+O('G7').upper(),9,teal,True,'r')
    rows=list(range(26,30))
    prev=[O('D'+str(i)) for i in rows]
    values=[O('F'+str(i)) for i in rows]
    labels=[O('A'+str(i)) for i in rows]
    box(30,235,440,184,fog)
    box(481,235,449,184,fog)
    for n,ref in enumerate(['D25','F25']):
        box(46+n*76,249,9,9,inks[n])
        text(60+n*76,257,O(ref),10,navy,True)
    text(454,257,'INR crore',9,slate,True,'r')
    hi=max(values+prev+[0])
    lo=min(values+prev+[0])
    def yy(v): return 279+100*(hi-v)/max(hi-lo,.00001)
    line(43,yy(0),457,yy(0),'AAC1CB')
    for n,(label,v,u) in enumerate(zip(labels,prev,values)):
        x=94+104*n
        for h,z in enumerate([v,u]):
            xx=x-20+40*h
            box(xx-15,min(yy(0),yy(z)),30,abs(yy(z)-yy(0)),inks[h])
            text(xx,yy(z)-5 if z>=0 else yy(z)+11,show(z),9,navy,True,'c',38)
        text(x,405,label,9,navy,True,'c',100)
    total=O('F30')
    valid=min(values)>=0 and total>0
    text(496,257,O('F25')+'    /    '+('Allocation of revenue' if O('G7')=='Operations' else O('A30')+' mix') if valid else 'Composition unavailable for negative or zero totals',11,navy,True)
    if valid:
        theta=90
        for n,numv in enumerate(values):
            arc=360*numv/total
            p.setFillColor(HexColor('#'+inks[n]))
            if arc: p.wedge(509,H-402,639,H-272,theta,-arc,stroke=0,fill=1)
            theta-=arc
        p.setFillColor(HexColor('#'+fog))
        p.circle(574,H-337,42,fill=1,stroke=0)
        text(574,334,show(total),15,deep,True,'c',73)
        text(574,350,'INR crore',9,slate,False,'c')
    else: text(574,340,'See amounts below',10,slate,True,'c')
    for n,label in enumerate(labels):
        y=292+n*30
        box(666,y-9,9,9,inks[n])
        text(683,y,label,10.5,navy,limit=149)
        text(912,y,show(O('K'+str(26+n)),'p'),11,navy,True,'r')
        if n<3: line(666,y+9,912,y+9)
    box(30,431,900,21,navy)
    for x,h in zip([42,375,511,654,778,915],['INR CRORE',O('D25'),O('F25'),'CHANGE','YoY','MIX']):
        text(x,445,h,9.5,white,True,'l' if x==42 else 'r')
    for i in range(26,31):
        y=452+(i-26)*17
        if i%2==0: box(30,y,900,17,pale if i==30 else fog)
        text(42,y+12,O('A'+str(i)),10,navy,i==30)
        for x,ref in zip([375,511,654,778,915],'DFHJK'):
            text(x,y+12,show(O(ref+str(i)),'p' if ref in 'JK' else 'd'),10,teal if ref=='F' else navy,i==30 or ref=='F','r',115)
    def asmetric(z,style):
        return show(z,style) if num(z) else 'n/m'
    for idx,(label,stl) in enumerate([('SALES GROWTH','p'),('EBIT MARGIN','p'),('NET MARGIN','p'),('CFO / PROFIT','p'),('CASH CYCLE  /  DAYS','d'),('NET DEBT / EBITDA','f')]):
        x=30+idx*150
        z=O(col(2*idx+1)+'32')
        box(x,547,149,44,deep)
        text(x+10,561,label,8.5,mint,True)
        text(x+10,581,asmetric(z,stl)+('x' if idx==5 and num(z) else ''),14,white,True,limit=130)
    box(30,601,440,138,fog)
    box(481,601,449,138,fog)
    text(42,620,'Revenue    /    INR cr',11,navy,True)
    text(455,620,'5Y forecast CAGR    '+show(growth(5),'p'),10,teal,True,'r')
    rev=[V('Income',5,j) for j in years]
    step=410/len(rev)
    vmax=max(rev+[0.01])
    vmin=min(rev+[0])
    def py(t):return 706-64*(t-vmin)/(vmax-vmin)
    line(45,py(0),455,py(0))
    for idx,j in enumerate(years):
        xx=45+(idx+.5)*step
        z=rev[idx]
        box(xx-step*.32,min(py(0),py(z)),step*.64,abs(py(z)-py(0)),navy if j<=6 else teal)
        text(xx,py(z)-4 if z>=0 else py(z)+10,show(z),8.5,navy,True,'c',step-3)
        text(xx,729,Y(j),8.5,slate,True,'c')
    text(494,620,'Forecast cash generation    /    INR cr',11,navy,True)
    for idx,(label,hue) in enumerate([('NOPAT',navy),('FCFF',teal)]):
        xx=792+idx*69
        box(xx,613,7,7,hue)
        text(xx+11,620,label,9,hue,True)
    series=[[V('DCF',row,j) for j in range(7,12)] for row in (7,11)]
    ceiling=max(series[0]+series[1]+[.01])
    bottom=min(series[0]+series[1]+[0])
    def yc(t): return 702-63*(t-bottom)/(ceiling-bottom)
    line(494,yc(0),916,yc(0))
    for idx in range(5):
        xx=525+idx*90
        text(xx,729,Y(7+idx),9,slate,True,'c')
        for n,(data,hue) in enumerate(zip(series,[navy,teal])):
            yy=yc(data[idx])
            if idx: line(xx-90,yc(data[idx-1]),xx,yy,hue,1.9)
            p.setFillColor(HexColor('#'+hue))
            p.circle(xx,H-yy,3.2,fill=1,stroke=0)
            above=data[idx]>series[1-n][idx] or (n==0 and data[idx]==series[1][idx])
            text(xx,yy-7 if above else yy+13,show(data[idx]),9,hue,True,'c',63)
    if good:
        stress=C('Sensitivity','D11')
        note(749,'A one percentage point increase in WACC reduces value from INR '+show(D(20),'f')+' to INR '+show(stress,'f')+' per share.' if stress<D(20) else 'At one point higher WACC, value is INR '+show(stress,'f')+' per share.',
             'Terminal value is '+show(C('DCFGuide','B10'),'p')+' of enterprise value. Year 6 FCFF is INR '+show(D(15),'f')+' cr.'+(' The closing price implies INR '+show(C('DCFGuide','B20'),'f')+' cr under the same assumptions.' if num(C('DCFGuide','B20')) else ' See page 9 for the reverse DCF.'))
    else:
        unresolved=[Y(j) for j in range(start,7) if any(abs(V('CashFlow',i,j))>=.01 for i in (25,27))]
        note(749,'Valuation withheld. '+('Cash differences require evidence for '+', '.join(unresolved)+'.' if unresolved else 'Check the input register and valuation conditions.'),'The forecasts are provisional. Review the historical drivers on page 2, the cash adjustments on page 5 and the valuation inputs on page 6.')
    p.showPage()
    H=640
    p.setPageSize((960,H))
    header(2,'Forecast drivers and supporting schedules','Model assumptions')
    table('Drivers',range(5,17),[5,6,9,16],[5,6,7,8,9,13,14,15],height=20,dec=[10,11,12])
    text(30,405,'Forecast schedules   /   INR crore',12,navy,True)
    table('Drivers',[18,19,20,22,24,25,26],[20,22,26],y=416,height=14.7,cols=list(range(7,12)))
    note(555,'Base forecast uses the median of available annual observations. Days use year-end balances and 365 days.',(r.get('basis_note') or 'Document the reporting basis and why historical ratios remain relevant.')+'    /    '+V('Drivers',34))
    p.showPage()
    header(3,'Income statement','Integrated statements    /    1 of 3')
    table('Income',range(5,19),[5,7,9,11,14,16],[17],height=24,dec=[18])
    note(491,'Growth and profitability','Five-year sales CAGR is '+show(growth(5),'p')+'. Forecast EBIT margin moves from '+show(V('Drivers',6,6),'p')+' to '+show(V('Drivers',6,11),'p')+'. Operating income supplies EBIT.')
    note(548,'Forecast conventions','D&A follows opening net PPE. Interest uses opening debt. Other pretax income is held at zero. The model does not recognise a tax benefit on losses.')
    p.showPage()
    header(4,'Balance sheet','Integrated statements    /    2 of 3')
    table('Balance',range(5,19),[10,14,15,16,17],height=24,dec=[17,18])
    note(491,'Reconciliation','Assets less liabilities and group equity should equal zero. Equity changes by profit less dividends. Other assets and liabilities remain at their last reported levels.')
    note(548,'Capital structure','Debt changes use the historical median net movement unless overridden. The forecast excludes acquisitions, new equity and foreign exchange movements.')
    p.showPage()
    header(5,'Cash flow statement','Integrated statements    /    3 of 3')
    table('CashFlow',list(range(5,20))+[22,23,24,25,26,27],[8,10,13,16,17,19,25,27],height=16.6,dec=[17,19,23,24,25,26,27])
    note(491,'Cash definition check   /   '+Y(6)+' difference of INR '+show(V('CashFlow',17,6),'f')+' crore','For matched TCS years, cash follows consolidated note 8(c). The provider values and filing links are in CashFlow rows 36–41.' if r.get('trace') else 'Unexplained differences block valuation. Check any cash adjustments against the filing.')
    note(548,'Operating working capital','Trade receivables plus inventory less trade payables. Cash movement includes reported FX and other residuals in actuals. Future FX is held at zero.')
    p.showPage()
    header(6,'Cost of capital and input sources','Discount rate')
    text(30,124,'Equity and funding costs',13,navy,True)
    text(493,124,'Capital mix and terminal economics',13,navy,True)
    for x,seq in [(30,[5,6,7,8,9,10,11,12,29,13]),(493,[14,15,16,17,28,23,18,19,20,21])]:
        for u,i in enumerate(seq):
            pair(x,129+21*u,437,klabel(w,i),show(X(i),'p' if i in [10,11,12,13,14,15,16,17,18,23,28,29] else 'x' if i==9 else 'f'),i in [12,17])
    text(30,359,'Input register   /   dated evidence and analyst judgement',12,navy,True)
    for u,i in enumerate(fields):
        y=369+u*13.6
        if not u%2: box(30,y,900,13.6,fog)
        text(37,y+10,klabel(w,i),9,slate,True,limit=220)
        txt=V('Capital',i,3) or (source+'   /   '+base if i in (5,6) and num(X(i)) else 'Required before valuation')
        text(265,y+10,txt,9,navy if num(X(i)) else '965819',limit=645)
    note(551,'Cost of equity = risk-free rate + beta x total equity risk premium. WACC weights equity and after-tax debt costs.','Debt cost = risk-free rate + credit spread. Growth = reinvestment x return on new capital. See Capital for debt and tax proxies.')
    p.showPage()
    header(7,'Free cash flow and equity value','Valuation')
    table('DCF',[31]+list(range(5,15)),[7,11,14],y=105,height=16,dec=[13])
    text(30,318,'N/M = missing prior working capital or tax basis. N/A = historical periods are excluded from discounting. Historical NOPAT uses effective tax.',9,slate)
    text(30,339,'Enterprise to equity bridge',12,navy,True)
    text(476,339,'Discount rate and terminal economics',12,navy,True)
    for u,(label,z) in enumerate([('Steady-state FCFF',D(15)),('Terminal value at year 5',D(16)),('PV of terminal value',D(17)),('Enterprise value',D(18)),('Add excess cash and assets',X(19)),('Less debt and other claims',X(8)+X(20) if num(X(20)) else None),('Common equity value',D(19)),('Diluted shares (crore)',X(21)),('INR per share',D(20))]):
        pair(30,351+21*u,414,label,show(z,'f' if u>=7 else 'n'),u in [3,6,8])
    for i,(label,val,fmt) in enumerate([('WACC',X(17),'p'),('Terminal growth',X(18),'p'),('Return on new capital',X(23),'p'),('Terminal reinvestment',V('DCFGuide',7),'p'),('PV of forecast cash flows',V('DCFGuide',6),'f'),('PV of terminal value',D(17),'f'),('Terminal share of enterprise value',V('DCFGuide',10),'p'),('Fiscal close in INR',X(5),'f'),('Gap to fiscal close',D(21),'p')]):
        pair(476,351+21*i,454,label,show(val,fmt),i in [3,6,8])
    note(551,'Year-end discounting from '+base+'   /   Growth requires reinvestment.','Year 6 free cash flow equals year 5 after-tax operating profit times (1 + growth) times (1 - growth / return on new capital).')
    p.showPage()
    header(8,'How sensitive is the share price?','Valuation risk')
    text(30,123,'Implied INR per share    /    WACC step of 50 basis points',13,navy,True)
    text(930,123,'Columns show terminal growth. Rows show WACC.',10,slate,True,'r')
    if good:
        vals=[V('Sensitivity',i,j) for i in range(7,12) for j in range(2,7) if num(V('Sensitivity',i,j))]
        for i in range(6):
            for j in range(6):
                x=30+j*150
                y=139+i*38
                val=V('Sensitivity',6+i,1+j)
                ishead=min(i,j)==0
                center=i==j==3
                shade='EFF4F6'
                if not ishead and num(val):
                    shade=['F5CFAA','FBE7CD','E7F0F4','C4E9E2','8CD5C7'][round((val-min(vals))/max(.000001,max(vals)-min(vals))*4)]
                box(x,y,149,37,navy if ishead else teal if center else shade)
                text(x+74,y+23,'WACC  /  growth' if not i+j else show(val,'p' if ishead else 'f'),12,white if ishead or center else deep,True,'c',143)
        text(30,392,'Stress tests against the base case',13,navy,True)
        for i in range(14,20):
            y=403+22*(i-14)
            box(30,y,900,22,navy if i==14 else pale if i==15 else fog if i%2 else white)
            for j,x in enumerate([42,398,512,662,793,915],1):
                v=V('Sensitivity',i,j)
                text(x,y+15,v if j==1 or i==14 else show(v,'f' if j==4 else 'p'),10,white if i==14 else navy,i<=15 or j==4,'l' if j==1 else 'r',240 if j==1 else 108)
    else:
        box(30,145,900,384,fog)
        text(50,184,'Inputs or checks still needed for sensitivity analysis',16,deep,True)
        for i,z in enumerate(issues[:20]): text(51,207+i*16,z,11,slate)
    note(548,'Each cell discounts the five cash flows again and recalculates reinvestment at a fixed return on new capital.','The centre is the base case. Growth steps down by 50 bp or half the base growth rate, whichever is smaller. Invalid combinations stay blank.')
    p.showPage()
    header(9,'What cash flow does the market price imply?','DCF walkthrough')
    for y,title,seq,startrow in [(110,'01    /    How cash flow becomes a share price',steps,5),(332,'02    /    Reverse DCF at the fiscal close',reverse,15)]:
        box(30,y,900,24,navy if y==110 else teal)
        text(40,y+16,title,11,white,True)
        for index,(label,_,why) in enumerate(seq):
            row=startrow+index
            yy=y+24+index*23
            if row%2==0: box(30,yy,900,23,pale if row in (12,20) else fog)
            text(40,yy+15,label,10,navy,True,limit=166)
            text(279,yy+15,show(V('DCFGuide',row),'p' if row in (7,10) else 'f'),10,teal,True,'r',72)
            text(300,yy+15,why,10,navy,limit=620)
    required=V('DCFGuide',20)
    if num(required):
        insight='The fiscal close implies year 6 FCFF of INR '+show(required,'f')+' crore. The model projects INR '+show(D(15),'f')+' crore.'
    else: insight='The implied year 6 cash flow needs a reviewed valuation and a positive residual terminal value.'
    note(542,insight,'This calculation holds the first five years, WACC and growth fixed. A different combination of these inputs could justify the same price.')
    p.showPage()
    p.save()
    return buf.getvalue()

def klabel(w,i): return w['Capital'].cell(i,1).value

def excel(w,C):
    """Cache the same computed cells for previews. Excel recalculates on edit."""
    from zipfile import ZipFile, ZIP_DEFLATED
    from xml.sax.saxutils import escape
    from openpyxl.chart.data_source import NumData, NumVal, StrData, StrVal
    for chart in w['Overview']._charts:
        for series in chart.series:
            data=series.val.numRef
            def getref(ref):
                return [C('Overview',cell.coordinate) for group in w['Overview'][ref.split('!')[1].replace('$','')] for cell in group]
            vals=getref(data.f)
            cats=getref(series.cat.strRef.f)
            data.numCache=NumData(ptCount=len(vals),pt=[NumVal(idx=i,v=x) for i,x in enumerate(vals) if num(x)])
            series.cat.strRef.strCache=StrData(ptCount=len(cats),pt=[StrVal(idx=i,v=str(v)) for i,v in enumerate(cats)])
    raw=BytesIO()
    w.save(raw)
    out=BytesIO()
    with ZipFile(raw) as src, ZipFile(out,'w',ZIP_DEFLATED) as dest:
        for path in src.namelist():
            data=src.read(path)
            n=re.fullmatch(r'xl/worksheets/sheet(\d+)\.xml',path)
            if n:
                s=w.worksheets[int(n.group(1))-1]
                def cache(m):
                    z=C(s.title,m[2])
                    if z is None or z=='': return m[0]
                    h=m[1]
                    if not num(z): h=h[:-1]+' t="str">'
                    return h+m[3]+escape(str(z))+'</v></c>'
                data=re.sub(r'(<c r="([A-Z]+[0-9]+)"[^>]*>)(<f>[^<]*</f><v>)</v></c>',cache,data.decode()).encode()
            dest.writestr(path,data)
    return out.getvalue()

# Exact-date data only. These archived observations never roll forward.
NYU='https://pages.stern.nyu.edu/~adamodar/New_Home_Page/datafile/'
TCS_URL='https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/'
ARCHIVE={
 '2026-03-31':('2026-03-30',0.070345,'2026-01-05',0.0187,0.0708,
 'https://www.reuters.com/world/india/india-bonds-plunge-worst-fiscal-since-2023-mideast-war-outweighs-rbi-largesse-2026-03-30/')
}
TCS_CASH={
 2023:(143651,7115,7123),2024:(146449,9007,9016),
 2025:(159629,8331,8342),2026:(182372,6405,6417)}
def profile(r):
    from copy import copy
    # Preserve the original evidence and app cache. Only this export gets filing corrections.
    b=copy(r['book'])
    b.rows={day:dict(row) for day,row in b.rows.items()}
    r=dict(r,book=b)
    dates=b.dates[-5:]
    dt=dates[-1]
    end=str(dt.date())
    source=r.get('source') or 'Yahoo Finance via yfinance'
    symbol=r['symbol'].upper()
    tcs=symbol in ('TCS.NS','532540.BO') and not r.get('demo') and 'standalone' not in str(b.basis).lower()
    trace=[]
    notes={}
    matched=set()
    links=[]
    scope={}
    for t in dates:
        row=b.rows[t]
        y=t.year
        if tcs and y in TCS_CASH and (t.month,t.day)==(3,31):
            assets,vendor,reported=TCS_CASH[y]
            def near(key,z):
                return row.get(key) is not None and abs(float(row[key])/b.scale-z)<.005
            if near('assets',assets) and near('closing',reported) and (near('cash',vendor) or near('cash',reported)):
                matched.add(y)
                original=row['cash']/b.scale
                row['cash']=reported*b.scale
                url=TCS_URL+('2023-24/q4/IND%20AS/Consolidated.pdf' if y<=2024 else '2025-26/ar/annual-report-2025-2026.pdf')
                trace.append((y,original,reported,url))
                notes[y]=f'{t.date()} | TCS consolidated note 8(c) | Provider {original:,.2f} cr. Filing and closing cash {reported:,} cr. See source below.'
        # Do not infer an adjustment from an unexplained gap.
        keys=('opening','closing','cfo','cfi','cff','adjustments')
        if all(row.get(q) is not None for q in keys):
            diff=(row['closing']-row['opening']-row['cfo']-row['cfi']-row['cff']-(row.get('fx') or 0))/b.scale
            adj=row['adjustments']/b.scale
            if abs(adj)>=.01 and abs(diff-adj)<.01:
                notes[y]=notes.get(y,'')+f' {t.date()} | {source} | Reported other cash adjustments match residual after FX.'
                scope[y]=(None,float(adj),notes[y].strip())
        if y in notes and y not in scope: scope[y]=(None,None,notes[y])
    if len(matched)==len(dates): b.basis='Consolidated totals matched to TCS filings'
    refs={}
    formulas={}
    def add(i,formula,source_note):
        formulas[i]=formula
        refs[i]=source_note
    if not r.get('demo') and symbol.endswith(('.NS','.BO')) and end in ARCHIVE and b.source.currency=='INR':
        day,bond,asof,spread,erp,url=ARCHIVE[end]
        r['archive']=ARCHIVE[end]
        add(10,'=I72-I73',f'{day} | Reuters, NYU Stern | INR 10Y government yield less India default spread. See Capital rows 72–74.')
        add(11,'=I74',f'{asof} | NYU Stern, India | Total equity risk premium, country risk already included.')
        links.extend([('India 10Y benchmark close',url),('NYU country risk, Jan 2026',NYU+'ctryprem.html')])
    last=b.rows[dt]
    if not r.get('demo'):
        # Only use separately disclosed amounts. Do not treat missing claims as zero.
        def usable(key):
            return last.get(key) is not None and isfinite(float(last[key])) and last[key]>=0
        if usable('liquid_investments') and usable('common') and usable('group_equity') and last['group_equity']>=last['common']:
            r['bridge_proxies']=(float(last['liquid_investments'])/b.scale,float(last['common'])/b.scale)
            add(19,'=I101',end+' | Balance sheet | Other short-term investments proxy. Operating cash retained. Check restrictions and long-term stakes.')
            add(20,'=Balance!F15-I102',end+' | Balance sheet | Group less common book equity as a non-common claims proxy. Check preferred claims.')
        if usable('shares') and last.get('diluted') and last.get('eps')==last.get('diluted') and last['diluted']>0:
            add(21,'=B6',end+' | Annual earnings | Basic and diluted EPS agree. Ordinary shares proxy for dilution. Verify options and convertibles.')
        add(28,'=IF(COUNT(Drivers!G58:K58)=5,MEDIAN(Drivers!G58:K58),"")',end+' | Drivers row 58 | Median of five forecast reinvestment rates. No clipping of infeasible rates.')
        add(23,'=IF(ISNUMBER(B17),B17,"")',end+' | Steady state scenario | New investment earns WACC. No permanent excess return.')
        if len(dates)>=3 and all((b.rows[d].get('pbt') or 0)>0 for d in dates):
            add(14,'=IF(COUNT(Drivers!B7:F7)>=3,MEDIAN(Drivers!B7:F7),"")',end+' | Drivers row 7 | Effective tax median as a tax shield proxy. Replace with the marginal rate when known.')
        if (last.get('debt') or 0)>0:
            add(8,'=Balance!F12',end+' | Balance F12 | Reported carrying value as a debt proxy. No traded debt quote used.')
    # A matched TCS case can use documented bridge items. Other issuers never inherit them.
    def check(k,value):
        return last.get(k) is not None and abs(last[k]/b.scale-value)<.005
    if (end=='2026-03-31' and 2026 in matched and check('debt',11283) and check('group_equity',108478)
            and check('minority',1238) and check('shares',361.8087518) and check('revenue',267021)):
        r['tcs_bridge']=True
        if symbol=='TCS.NS':
            auto=automatic(r)
            if 5 not in auto:
                add(5,'=I90','2026-03-30 | EquityPandit NSE close | Last session of the fiscal year. See Capital I90.')
            if 9 not in auto:
                add(9,'=IFERROR((I94-I92*I93/I91)/(I95-I92^2/I91),"")','2026-03-30 | EquityPandit | 252 daily price returns against Nifty 50. See rows 89–97. Dividends excluded.')
                r['moments']=True
            links.extend([('NSE TCS price history','https://www.equitypandit.com/historical-data/TCS'),
                          ('Nifty 50 price history','https://www.equitypandit.com/share-price/today/nifty-50-historical-data')])
        add(19,'=SUM(I76:I77)',end+' | TCS consolidated notes 8(a), 8(c) | Investment portfolio only. Cash and bank deposits retained for operations.')
        add(20,'=SUM(I78:I79)',end+' | TCS consolidated balance sheet | Carrying values of non-controlling interests and Class B preferences.')
        if last.get('diluted') and last.get('eps')==last.get('diluted'):
            add(21,'=B6',end+' | TCS EPS note | Basic and diluted EPS coincide. Closing ordinary shares proxy for diluted shares.')
        if (last.get('interest') or 0)>0 and (last.get('operating') or 0)/last['interest']>8.5:
            add(29,'=IFERROR(IF(Income!F11/Income!F12>8.5,I80+I73,""),"")',end+' | NYU Jan 2026 | Coverage above 8.5x. US large-firm proxy plus India spread, not an issuer quote.')
            links.append(('NYU synthetic spreads, Jan 2026',NYU+'ratings.html'))
    for y,_,_,url in trace:
        if not any(a==url for _,a in links): links.append(('TCS cash note 8(c), FY'+str(2024 if y<=2024 else 2026),url))
    if (not r.get('demo') and not r.get('tcs_bridge') and 'archive' in r
            and (last.get('interest') or 0)>0 and len(dates)>1
            and (b.rows[dates[-2]].get('debt') or 0)>0 and (last.get('debt') or 0)>0):
        add(29,'=IFERROR(IF(AND(ISNUMBER(B10),Drivers!F14>=B10),Drivers!F14-B10,""),"")',end+' | Drivers F14 | Historical interest / opening debt less INR risk-free proxy. Not a current market spread. Replace if refinancing.')
    r.update(formulas=formulas,source_notes=refs,scope=scope,trace=trace,links=links,source=source)
    r['basis_note']=r.get('basis_note') or (end+' | '+source+' | '+str(b.basis)+'. Annual medians of available history project five years. Flat residual balances, no new equity, FX or other pretax income. Mechanical scenario only.')
    return r

def reference_rows(r,w):
    k=w['Capital']
    cf=w['CashFlow']
    if r.get('trace'):
        band(cf,36,1,11,'FILING CHECK    /    Original provider cash is retained here. Balance uses the matched consolidated filing.',navy,white)
        for j,title in enumerate(['Fiscal year','Provider','Filing','Change'],1): band(cf,37,j,j,title,teal,white,10,22)
        band(cf,37,5,11,'Consolidated accounts    /    Note 8(c)',teal,white,10,22)
        for i,(yr,original,reported,url) in enumerate(r['trace'],38):
            band(cf,i,1,1,str(yr),fog)
            for j,v in enumerate([original,reported,f'=C{i}-B{i}'],2): band(cf,i,j,j,v,pale,navy,10,23,'right',amount)
            band(cf,i,5,11,'TCS consolidated financial statements    /    Open filing',fog,blue,10,23).hyperlink=url
    if not r.get('formulas'): return
    for i,expr in r['formulas'].items():
        k['B'+str(i)]=expr
        k['B'+str(i)].font=Font(name='Calibri',bold=True,color=teal)
        k['B'+str(i)].fill=fill(pale)
    for i,desc in [(8,'Debt carrying value proxy'),(14,'Tax shield rate proxy'),(21,'Diluted share proxy (crore)'),(23,'Terminal return = WACC'),(29,'Synthetic credit spread')]:
        if i in r['formulas']: k['A'+str(i)]=desc
    # Place references beside, not on top of, the raw beta observations.
    band(k,70,6,11,'DATA SOURCES    /    Fiscal-date inputs',navy,white,10,23)
    entries=[]
    if r.get('archive'):
        day,bond,asof,spread,erp,url=r['archive']
        entries.extend([(72,'10Y INR government bond',bond,day),(73,'India default spread',spread,asof),(74,'India total ERP',erp,asof)])
    if r.get('tcs_bridge'):
        entries.extend([(76,'Current investments',33770,'2026-03-31'),(77,'Noncurrent investments',218,'2026-03-31'),(78,'Non-controlling interests',1238,'2026-03-31'),(79,'Class B preference claims',126,'2026-03-31'),(80,'Coverage spread proxy',.004,'Jan 2026')])
    if r.get('tcs_bridge') and r['symbol'].upper()=='TCS.NS':
        band(k,89,6,11,'ARCHIVED PRICE INPUTS     /     TCS.NS     ·     21 Mar 2025 to 30 Mar 2026',navy,white,10,23)
        band(k,90,6,8,'Fiscal closing price (INR)',fog,navy,10)
        band(k,90,9,9,2358.90,pale,blue,10,23,'right',amount)
        band(k,90,10,11,'2026-03-30',fog,navy,10)
        if r.get('moments'):
            k['A9']='Regression beta (price returns)'
            moments=[252,-0.03538935511179331,-0.3935581851435165,0.013722111613301365,0.018438043252075927]
            for i,(lab,z) in enumerate(zip(['Paired trading sessions','Sum of index returns','Sum of TCS returns','Sum of cross-products','Sum of squared index returns'],moments),91):
                band(k,i,6,8,lab,fog,navy,10,23)
                band(k,i,9,11,z,pale,blue,10,23,'right','0' if i==91 else '0.0000000000')
            band(k,96,6,11,'Each return is close / previous close minus one. Both series exclude dividends.',fog,navy,10,33)
            band(k,97,6,11,'Beta = centred cross-product / centred index sum of squares. See B9 and the linked histories.',fog,navy,10,37)
            k['A26']='Archived beta from 253 aligned NSE TCS and Nifty 50 closes. See Capital rows 89–97 for the regression calculation.'
    if r.get('bridge_proxies') and not r.get('tcs_bridge'):
        for i,(name,val) in enumerate(zip(['Short-term investments','Common equity'],r['bridge_proxies']),101):
            band(k,i,6,8,name,fog,navy,10,23)
            band(k,i,9,11,val,pale,blue,10,23,'right',amount)
    for i,label,v,day in entries:
        band(k,i,6,8,label,navy,white,10,22)
        band(k,i,9,9,v,pale,blue,10,22,'right',pct if i in (72,73,74,80) else amount)
        band(k,i,10,11,day,fog,slate,10,22)
    for i,(name,url) in enumerate(r.get('links',[]),82):
        band(k,i,6,11,name+'    /    Open source',fog,blue,10,22).hyperlink=url
    band(k,81,6,11,'EVIDENCE LINKS     /     Archived rates may differ from current pages',teal,white,10,23)
    band(k,71,6,11,'Fiscal reference values in column I',fog,navy,10,22)

def generate(r,inputs=None,refs=None,changes=None,note=''):
    r=profile(r)
    inputs=dict(inputs or {})
    refs=dict(refs or {})
    r['formulas']={k:v for k,v in r['formulas'].items() if k not in inputs}
    manual=refs
    refs={**r['source_notes'],**refs}
    for i in inputs:
        if not documented(manual.get(i)): raise ValueError('Add dated evidence for '+fields[i]+' or clear the override.')
    if changes and not documented(note): raise ValueError('Add a dated forecast rationale or clear the overrides.')
    if r.get('extra_scope'): r['scope'].update(r['extra_scope'])
    try:
        w,c,issues=build(r,inputs,refs,True,changes,note)
    except ValueError as exc:
        if str(exc).startswith(('Required historical data','Supply a documented forecast','Need at least two consecutive')):
            return limited(r,str(exc))
        raise
    pdf=report(r,w,c,issues)
    book=excel(w,c)
    stats=[('Revenue (INR cr)',show(c('Income','F5'))),('EBIT margin',show(c('Drivers','F6'),'p')),('Operating cash (INR cr)',show(c('CashFlow','F8')))]
    if not issues:
        stats=[('DCF scenario (INR)',show(c('DCF','B20'),'f')),('WACC',show(c('Capital','B17'),'p')),('Gap to fiscal close',show(c('DCF','B21'),'p'))]
    return dict(pdf=pdf,book=book,issues=issues,stats=stats,limited=False,trace=r['trace'])

def limited(r,why):
    # A history-only report never fills missing statements with estimated zeroes.
    from openpyxl import Workbook
    b=r['book']
    ds=b.dates[-5:]
    w=Workbook()
    s=w.active
    s.title='Available history'
    s.sheet_view.showGridLines=False
    s.column_dimensions['A'].width=36
    for i in 'BCDEF': s.column_dimensions[i].width=18
    title='EquityLens    /    '+r['symbol']+'     ·     Historical data only'
    band(s,1,1,6,title,deep,white,16,38)
    band(s,2,1,6,'No price or forecast. '+why,sand,deep,10,40)
    band(s,3,1,6,'Provider data in INR crore. Blank cells mean unavailable. Cash reflects matched statement corrections where identified.',fog,navy,10,35)
    band(s,4,1,1,'Fiscal period',navy,white)
    buf=BytesIO()
    p=canvas.Canvas(buf,pagesize=(880,620))
    def line(x,y,t,size=11,colour=navy,bold=False):
        p.setFillColor(HexColor('#'+colour))
        p.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
        p.drawString(x,y,clean(t))
    line(36,572,title,20,deep,True)
    line(36,540,'Forecast and valuation withheld',13,teal,True)
    import textwrap
    for i,t in enumerate(textwrap.wrap(why,115)[:3]): line(36,520-i*14,t,10)
    line(36,465,'INR crore',11,navy,True)
    for j,day in enumerate(ds,2):
        band(s,4,j,j,str(day.date()),navy,white,10)
        line(260+(j-2)*119,465,str(day.date()),10,teal,True)
    for i,(label,key) in enumerate([('Revenue','revenue'),('Operating profit','operating'),('Interest','interest'),('Pretax profit','pbt'),('Income tax','tax'),('Group profit','pat'),('Total assets','assets'),('Cash','cash'),('Debt','debt'),('Liabilities','liabilities'),('Equity','group_equity'),('Cash from operations','cfo'),('Investing flow','cfi'),('Financing flow','cff'),('CapEx as reported','capex')],5):
        bg=fog if i%2 else white
        y=440-(i-5)*23
        band(s,i,1,1,label,bg,navy,10,22)
        line(36,y,label,11)
        for j,day in enumerate(ds,2):
            z=b.rows[day].get(key)
            v=float(z)/b.scale if z is not None and isfinite(float(z)) else None
            band(s,i,j,j,v,bg,blue,10,22,'right',amount,False)
            line(260+(j-2)*119,y,show(v,'f'),10)
    source=r['source']+'   /   '+str(b.basis)
    line(36,75,source[:110],10,slate)
    line(36,52,'Dashes indicate unavailable amounts. No valuation inferred.',10,slate)
    band(s,21,1,6,safe(source),fog,navy,10,32)
    for n,(year,old,v,url) in enumerate(r.get('trace',[]),22):
        band(s,n,1,6,f'{year}    /    Cash {old:,.2f} to {v:,} per consolidated note 8(c). Open filing.',pale,blue,10).hyperlink=url
    p.showPage()
    p.save()
    raw=BytesIO()
    w.save(raw)
    return dict(pdf=buf.getvalue(),book=raw.getvalue(),limited=True,stats=[],issues=[why],trace=r.get('trace',[]))

def panel(r):
    import streamlit as st
    from hashlib import sha256
    b=r['book']
    if not b.industrial or b.source.currency!='INR' or not b.annual or not len(b.dates):
        st.info('This model needs annual INR statements from a non-financial company.')
        return
    date=b.dates[-1].date()
    tag='el6_'+r['symbol']+'_'+str(date)
    slot='el6_result'
    st.caption(f"{r['name']}   /   Fiscal close {date}   /   Excel and PDF")
    st.caption('Generate from the available data. Missing valuation evidence keeps the price blank.')
    go=st.button('Generate Excel & PDF',type='primary',key=tag+'go')
    inputs,refs,changes,extra={},{},{},{}
    note=''
    errors=[]
    choices=periods(b.dates[-5:])[1:]
    with st.expander('Advanced settings (optional)',expanded=False):
        left,right=st.columns(2)
        year=left.selectbox('Dashboard year',choices,index=len(choices)-1,key=tag+'fy')
        view=right.selectbox('Financial view',list(VIEWS),key=tag+'view')
        r=dict(r,year_view=year,mix_view=view)
        st.caption('Leave settings off for the automatic scenario. Use YYYY-MM-DD | source | rationale for a manual change.')
        if st.checkbox('Add or replace valuation inputs',key=tag+'cap'):
            st.caption('Enter 6.5 for 6.5%. Use INR crore and crore shares. Empty inputs keep the automatic values.')
            auto=automatic(r)
            for i,label in fields.items():
                if i in auto: continue
                left,right=st.columns([2,3])
                v=left.number_input(label,value=None,format='%.6f',key=tag+'val'+str(i))
                z=right.text_input('Date | source | rationale',key=tag+'ref'+str(i),max_chars=200)
                if v is not None:
                    inputs[i]=v/(100 if i in ratekeys else 1)
                    refs[i]=z
                    if not documented(z): errors.append('Provide dated evidence for '+label)
        if st.checkbox('Change forecast assumptions',key=tag+'forecast'):
            st.caption('One number for all five years or five comma-separated values. Enter percentages in points.')
            for i,label in enumerate(['Sales growth (%)','EBIT margin (%)','Operating tax (%)','D&A / opening PPE (%)','CapEx / sales (%)','Receivable days','Inventory days','Payable days','Cost of sales (%)','Borrowing cost (%)','Payout (%)','Net borrowing (INR cr)'],5):
                raw=st.text_input(label,key=tag+'f'+str(i)).strip()
                if raw:
                    try:
                        values=[float(z) for z in raw.split(',')]
                        if len(values)==1: values*=5
                        if len(values)!=5 or not all(num(z) for z in values): raise ValueError()
                        for j,z in enumerate(values,7): changes[i,j]=z/(1 if i in (10,11,12,16) else 100)
                    except ValueError: errors.append('Check '+label)
            note=st.text_input('Forecast date | source | rationale',key=tag+'reason',max_chars=320)
            if changes and not documented(note): errors.append('Add a dated explanation for the forecast changes.')
        if st.checkbox('Document a cash reconciliation',key=tag+'recon'):
            st.caption('Use signed, filing-supported adjustments in INR crore. Leave blank for automatic matching.')
            for t in b.dates[-5:]:
                yr=str(t.year)
                a,h=st.columns(2)
                adj=a.number_input(yr+' scope',value=None,format='%.5f',key=tag+'adj'+yr)
                other=h.number_input(yr+' other movement',value=None,format='%.5f',key=tag+'other'+yr)
                if adj is not None or other is not None:
                    why=st.text_input(yr+' date | cash note | explanation',key=tag+'why'+yr)
                    if not documented(why): errors.append(yr+' needs a dated cash note.')
                    extra[t.year]=(adj,other,why)
        r['extra_scope']=extra
    key=sha256(repr((tag,r.get('name'),b.basis,b.rows,r['benchmark'].to_json(),year,view,inputs,refs,changes,note,extra,errors)).encode()).hexdigest()
    if st.session_state.get(slot,{}).get('key')!=key: st.session_state.pop(slot,None)
    if go:
        st.session_state.pop(slot,None)
        if errors: st.warning(errors[0])
        else:
            try:
                with st.spinner('Checking statements and preparing both downloads…'):
                    result=generate(r,inputs,refs,changes,note)
                    st.session_state[slot]=dict(result,key=key)
            except ValueError as ex: st.warning(str(ex))
            except Exception as ex:
                import traceback
                traceback.print_exc()
                st.error('Export failed. Check the terminal for '+type(ex).__name__+'.')
    if slot in st.session_state:
        out=st.session_state[slot]
        draft=bool(out['issues'])
        if out['limited']: st.info('History only. Some statements needed for forecasting are missing.')
        elif draft: st.info('Draft ready. The valuation is withheld until the remaining checks pass.')
        else: st.success('Scenario ready. Review the assumptions and proxy inputs before relying on the valuation.')
        if out['stats']:
            for cell,(label,v) in zip(st.columns(3),out['stats']): cell.metric(label,v)
        prefix=r['symbol']+'_'+str(date)+('_History' if out['limited'] else '_Draft' if draft else '_Scenario')
        a,h=st.columns(2)
        a.download_button('Download Excel history' if out['limited'] else 'Download Excel model',out['book'],prefix+'.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',on_click='ignore')
        h.download_button('Download PDF report',out['pdf'],prefix+'.pdf',mime='application/pdf',on_click='ignore')
        with st.expander('Data sources and checks',expanded=False):
            if out['issues']: st.text('Open items\n'+'\n'.join(out['issues']))
            for year,old,v,url in out['trace']: st.write(f'{year} | Cash per provider {old:,.2f} cr. Filing {v:,} cr. '+url)
            if not out['limited']: st.caption('Annual medians drive the forecast. Capital documents fiscal-date benchmarks and estimates. No analyst approval is implied.')
            if r.get('notices'): st.text('\n'.join(r['notices']))
    elif r.get('notices'):
        with st.expander('Data availability',expanded=False): st.text('\n'.join(r['notices']))
