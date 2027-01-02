"""Standalone installer and seven-sheet annual model for EquityLens AI."""
from io import BytesIO
from math import isfinite
from pathlib import Path
import subprocess
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.chart import LineChart, Reference

P='0.00%;(0.00%);0.00%'
N='#,##0.00;(#,##0.00);0.00'
def workbook(r):
    b=r['book']
    dates=b.dates[-5:]
    if not b.industrial or b.source.currency!='INR' or not b.annual:
        raise ValueError('Requires a non-financial company with INR annual accounts.')
    if len(dates)<2 or any(not 350<=(y-x).days<=380 for x,y in zip(dates,dates[1:])):
        raise ValueError('Need at least two consecutive annual reports.')
    w=Workbook()
    w.remove(w.active)
    w.calculation.fullCalcOnLoad=True
    w.calculation.calcMode='auto'
    def put(s,i,j,v,fmt=N,head=False):
        c=s.cell(i,j,v)
        c.number_format=fmt
        form=c.data_type=='f'
        color='FFFFFF' if head else ('087660' if form and '!' in v else '152941' if form or isinstance(v,str) else '1756B0')
        c.font=Font(name='Calibri',size=11,bold=head,color=color)
        c.fill=PatternFill('solid',fgColor=('09786F' if j>=7 else '153451') if head else ('EDF6FB' if i%2==0 else 'FFFFFF'))
    def band(s,i,title):
        s.merge_cells(start_row=i,end_row=i,start_column=1,end_column=11)
        put(s,i,1,title,'General',True)
        s.row_dimensions[i].height=23
    def sheet(name,title,labels):
        s=w.create_sheet(name)
        s.freeze_panes='B5'
        s.sheet_view.showGridLines=False
        s.column_dimensions['A'].width=37
        for col in 'BCDEFGHIJK': s.column_dimensions[col].width=16
        band(s,1,'EQUITYLENS    /    '+r['symbol']+'     •     '+title)
        band(s,2,f"Fiscal base {dates[-1].date()}   |   INR crore unless stated   |   Yahoo Finance via yfinance   |   {b.basis}")
        for i,l in enumerate(labels.split('|'),5): put(s,i,1,l,'General')
        return s
    dash=sheet('Overview','01    /    Valuation review','Review status|Fiscal close · INR|DCF per share · INR|Gap vs fiscal close|Enterprise value|Common equity value|WACC|Terminal growth')
    a=sheet('Drivers','02    /    Historical analysis and schedules','Sales growth|Operating EBIT margin|Tax / pre-tax profit|D&A / opening net PPE|CapEx / revenue|Receivable days|Inventory days|Payable days|COGS / sales|Interest / opening debt|Payout ratio|Net borrowing · ₹ cr|Opening net PPE|Capital expenditure|Depreciation proxy|Closing net PPE|Opening debt|Closing debt|Interest expense|Cash dividends|Operating NWC|Change in NWC|Retained profit movement|Revenue CAGR · history')
    inc=sheet('Income','03    /    Income statement','Revenue|Cost of sales|Gross profit|Other operating costs excl. D&A|Operating EBITDA|D&A|Operating EBIT|Interest|Other pretax items, net|Pretax profit|Tax|Group profit|Net margin|Reported EPS · INR')
    bs=sheet('Balance','04    /    Balance sheet','Cash|Receivables|Inventory|Net PPE|Other assets|Assets|Trade payables|Debt|Other liabilities|Total liabilities|Group equity|Liabilities + equity|Balance difference')
    cf=sheet('CashFlow','05    /    Cash flows','Group profit|D&A|Change in trade NWC · use (+)|Operating cash flow|CapEx · spend (+)|Investing cash flow|Dividends · paid (+)|Net borrowing|Financing cash flow|Net cash movement incl. FX|Opening cash|Closing cash|Cash vs balance sheet')
    k=sheet('Capital','06    /    CAPM and cost of capital','Fiscal close · INR|Ordinary shares · crore|Market equity|Debt · book proxy|Beta · daily returns|Risk-free rate|India equity risk premium|Cost of equity|Borrowing cost proxy|Tax shield rate|Equity weight|Debt weight|WACC|Terminal growth|Excess cash + other assets · ₹ cr|Non-debt claims incl. NCI · ₹ cr|Diluted shares · crore|Review confirmed · type YES')
    d=sheet('DCF','07    /    Free cash flow valuation','EBIT|Tax on operations|NOPAT|D&A|CapEx|Change in trade NWC|FCFF|Discount period|PV factor|Present value|Terminal FCFF|Terminal value|PV of terminal value|Enterprise value|Common equity|Intrinsic price · INR|Gap vs fiscal close|Review status')
    for s in [a,inc,bs,cf,d]:
        put(s,4,1,'Fiscal year ending',head=True)
        for j,t in enumerate(dates,7-len(dates)): put(s,4,j,t.strftime('%b %Y A'),'General',True)
        for j in range(7,12): put(s,4,j,str(dates[-1].year+j-6)+' E','General',True)
    def block(s,j,start,values,pcts=()):
        for i,v in enumerate(values,start):
            if v is not None: put(s,i,j,v,P if i in pcts else N)
    def raw(*keys):
        for key in keys:
            z=row.get(key)
            if z is not None and isfinite(float(z)): return float(z)/(1 if key in ('price','eps') else b.scale)
    def mag(key):
        z=raw(key)
        return abs(z) if z is not None else None
    first=7-len(dates)
    for j in range(first,12):
        x,y=chr(64+j),chr(63+j)
        hist=j<=6
        def f(expr): return '='+expr.replace('@',x).replace('~',y)
        def series(s,start,expr,pcts=()):
            block(s,j,start,[f(z) if z else None for z in expr.split('|')],pcts)
        if hist:
            row=b.rows[dates[j-first]]
            block(inc,j,5,[raw('revenue'),mag('cogs'),f('@5-@6'),f('@7-@9'),f('@11+@10'),raw('da','cash_da'),raw('operating'),mag('interest'),f('@14-@11+@12'),raw('pbt'),raw('tax'),raw('pat','profit'),f('IFERROR(@16/@5,"")'),raw('eps')],[17])
            block(bs,j,5,[raw('cash'),raw('receivables'),raw('inventory'),raw('ppe'),f('@10-SUM(@5:@8)'),raw('assets'),raw('payables'),raw('debt'),f('@14-@11-@12'),raw('liabilities'),raw('group_equity','equity'),f('@14+@15'),f('@10-@16')])
            block(cf,j,5,[f('Income!@16'),f('Income!@10'),f('Drivers!@26') if j>first else None,raw('cfo'),mag('capex'),raw('cfi'),mag('dividends'),f('Balance!@12-Balance!~12') if j>first else None,raw('cff'),f('@16-@15'),raw('opening'),raw('closing'),f('@16-Balance!@5')])
            ratios=['Income!@5/Income!~5-1','Income!@11/Income!@5','Income!@15/Income!@14','Income!@10/Balance!~8','CashFlow!@9/Income!@5','Balance!@6*365/Income!@5','Balance!@7*365/Income!@6','Balance!@11*365/Income!@6','Income!@6/Income!@5','Income!@12/Balance!~12','CashFlow!@11/Income!@16']
            for i,z in enumerate(ratios,5):
                if '~' in z and j==first: continue
                put(a,i,j,f('IFERROR('+z+',"")'),N if 10<=i<=12 else P)
            series(a,16,'CashFlow!@12|Balance!~8|CashFlow!@9|Income!@10|Balance!@8|Balance!~12|Balance!@12|Income!@12|CashFlow!@11')
            if j==first:
                for i in [16,17,21]: a.cell(i,j).value=None
        else:
            for i in range(5,17):
                put(a,i,j,'=IFERROR(MEDIAN(B%d:F%d),"")'%(i,i),N if i in (10,11,12,16) else P)
            series(a,17,'Balance!~8|Income!@5*@9|@17*@8|@17+@18-@19|Balance!~12|@21+@16|@21*@14|MAX(0,Income!@16)*@15')
            series(inc,5,'~5*(1+Drivers!@5)|@5*Drivers!@13|@5-@6|@7-@9|@11+@10|Drivers!@19|@5*Drivers!@6|Drivers!@23|0|@11-@12+@13|MAX(0,@14)*Drivers!@7|@14-@15|IFERROR(@16/@5,"")',[17])
            series(bs,5,'CashFlow!@16|Income!@5*Drivers!@10/365|Income!@6*Drivers!@11/365|Drivers!@20|~9|SUM(@5:@9)|Income!@6*Drivers!@12/365|Drivers!@22|~13|SUM(@11:@13)|~15+Drivers!@27|@14+@15|@10-@16')
            series(cf,5,'Income!@16|Income!@10|Drivers!@26|@5+@6-@7|Drivers!@18|-@9|Drivers!@24|Drivers!@16|@12-@11|@8+@10+@13|Balance!~5|@15+@14|@16-@15-@8-@10-@13')
            series(d,5,'Income!@11|MAX(0,@5)*Drivers!@7|@5-@6|Income!@10|CashFlow!@9|Drivers!@26|@7+@8-@9-@10|COLUMN()-6|IF(ISNUMBER(Capital!B17),1/(1+Capital!B17)^@12,"")|IFERROR(@11*@13,"")')
        series(a,25,'Balance!@6+Balance!@7-Balance!@11')
        if j>first: put(a,26,j,f('@25-~25'))
        put(a,27,j,f('Income!@16-CashFlow!@11'))
    put(a,28,6,f'=IFERROR((Income!F5/Income!{chr(64+first)}5)^(1/{len(dates)-1})-1,"")',P)
    band(a,30,'G5:K16 use historical medians. Replace individual forecasts after review. Days use ending balances and 365 days.')
    band(a,31,'Assumes flat other assets/liabilities, no new shares, FX or other pretax items. Debt change proxies borrowing.')
    band(a,32,'D&A applied to opening PPE. Trade NWC only. Check leases, NCI, loss years and reinvestment before use.')
    band(a,33,'Document forecast overrides and supporting sources below.')
    band(cf,20,'Actual cash movement = closing less opening. Forecast check tests roll-forward. Debt changes may include noncash items.')
    band(inc,20,'Operating profit used as EBIT. Group profit falls back to common profit if unavailable. EPS shown for actuals only.')
    hist=r['benchmark']
    samples=[]
    if {'Stock','Nifty 50'}<=set(hist.columns):
        samples=[(dt,float(v.Stock),float(v['Nifty 50'])) for dt,v in hist[['Stock','Nifty 50']].dropna().sort_index().iterrows() if dt.date()<=dates[-1].date() and v.Stock>0 and v['Nifty 50']>0][-253:]
    band(k,24,'Yellow inputs require review. Enter rates as percentages, e.g. 6%. Document each source and date in column C.')
    band(k,25,'Use the fiscal base date. Validate tax shield, debt proxy, diluted shares, sustainable growth and terminal reinvestment.')
    band(k,26,'Beta uses up to 252 aligned daily returns ending by the fiscal base. Nifty 50 price index may exclude dividends.')
    band(k,27,'If fewer than 60 returns, supply a researched beta in B9 and document it in C9. Do not assume zero for missing data.')
    for j,v in enumerate(['Trading day','Stock adj.','Nifty 50','Stock return','Index return'],1): put(k,29,j,v,head=True)
    for i,(dt,u,v) in enumerate(samples,30):
        put(k,i,1,str(dt.date()),'General')
        put(k,i,2,u); put(k,i,3,v)
        if i>30:
            for j,x in [(4,'B'),(5,'C')]: put(k,i,j,f'={x}{i}/{x}{i-1}-1',P)
    end=29+len(samples)
    beta=f'=IFERROR(SLOPE(D31:D{end},E31:E{end}),"")' if len(samples)>=61 else None
    block(k,2,5,[raw('price'),raw('shares'),'=B5*B6','=Balance!F12',beta,None,None,'=IF(COUNT(B9:B11)=3,B10+B9*B11,"")','=Drivers!G14','=Drivers!G7','=IFERROR(B7/(B7+B8),"")','=IFERROR(1-B15,"")','=IFERROR(B12*B15+B13*(1-B14)*B16,"")'],[10,11,12,13,14,15,16,17])
    for i in [9,10,11,18,19,20,21,22]:
        k.merge_cells(start_row=i,end_row=i,start_column=3,end_column=11)
        if i==9 and beta:
            put(k,i,3,'Yahoo Finance • daily slope through '+str(samples[-1][0].date()),'General')
            continue
        for j in [2,3]:
            put(k,i,j,None,P if i in [10,11,18] and j==2 else 'General')
            k.cell(i,j).fill=PatternFill('solid',fgColor='FFF1B8')
    missing=[]
    for j in range(first,7):
        for s,ids in [(inc,[5,6,10,11,12,14,15,16]),(bs,[5,6,7,8,10,11,12,14,15]),(cf,[8,9,10,11,13,15,16])]:
            for i in ids:
                if s.cell(i,j).value is None: missing.append(s.title+'!'+s.cell(i,j).coordinate)
    band(dash,14,'Review model   /   Open in Excel with automatic calculation. See Drivers and Capital before using results.')
    band(dash,15,'Historical annual data • missing required cells are listed below. Preliminary schedules can be incomplete.')
    if not missing: band(dash,16,'No missing required statement cells detected. Check reporting scope and confirm source filings.')
    for i in range(0,len(missing),8): band(dash,16+i//8,', '.join(missing[i:i+8]))
    put(d,23,1,'Missing historical cells',head=True)
    checks=[]
    for addr in missing: checks.append('COUNT('+addr+')')
    # Compact range checks instead of a deeply nested formula.
    for i in range(0,len(checks),20): put(d,24+i//20,2,'='+str(len(checks[i:i+20]))+'-'+'-'.join(checks[i:i+20]))
    put(d,23,2,'=SUM(B24:B30)')
    valid='AND(B23=0,COUNT(Capital!B5:B21)=17,Capital!B5>0,Capital!B6>0,Capital!B21>0,Capital!B17>Capital!B18,Capital!B17>0,Capital!B18>-1,Capital!B22="YES",COUNTA(Capital!C9:C11,Capital!C18:C21)=7,COUNT(Drivers!G5:K16)=60,MIN(Drivers!G7:K7)>=0,MAX(Drivers!G7:K7)<=1,MIN(Balance!G5:K8,Balance!G12:K12)>=0,MAX(Balance!B17:K17,CashFlow!B17:K17)<0.01,MIN(Balance!B17:K17,CashFlow!B17:K17)>-0.01,COUNT(G14:K14)=5,K11>0)'
    put(d,22,2,'=IFERROR(IF('+valid+',"Reviewed","Check inputs"),"Check inputs")','General')
    for i,z in enumerate(['K11*(1+Capital!B18)','B15/(Capital!B17-Capital!B18)','B16*K13','SUM(G14:K14)+B17','B18+Capital!B19-Capital!B8-Capital!B20','B19/Capital!B21','B20/Capital!B5-1'],15):
        put(d,i,2,'=IF(B22="Reviewed",'+z+',"")',P if i==21 else N)
    band(d,32,'Price sensitivity   /   row = WACC, column = terminal growth   •   0.5 percentage point increments')
    for j in range(2,7):
        put(d,33,j,f'=Capital!B18+({j-4})*0.005',P)
        put(d,32+j,1,f'=Capital!B17+({j-4})*0.005',P)
    for i in range(34,39):
        for j in range(2,7):
            g=chr(64+j)+'33'
            put(d,i,j,f'=IF(AND(B22="Reviewed",A{i}>{g},A{i}>0),(NPV(A{i},G11:K11)+K11*(1+{g})/(A{i}-{g})/(1+A{i})^5+Capital!B19-Capital!B8-Capital!B20)/Capital!B21,"")')
    band(d,40,'End-year discounting from fiscal close. Requires positive final FCFF. Check terminal margin and reinvestment.')
    band(d,41,'Check inputs: review Capital sources, rates and YES, missing cells, negative cash or debt, and both row 17 checks.')
    for i,z in enumerate(['DCF!B22','Capital!B5','DCF!B20','DCF!B21','DCF!B18','DCF!B19','Capital!B17','Capital!B18'],5):
        put(dash,i,2,'=IF(ISNUMBER('+z+'),'+z+',"")' if i>5 else '='+z,P if i in [8,11,12] else 'General' if i==5 else N)
    chart=LineChart()
    chart.title='Revenue • actual and forecast (₹ crore)'
    chart.add_data(Reference(inc,min_row=5,max_row=5,min_col=first,max_col=11),from_rows=True)
    chart.set_categories(Reference(inc,min_row=4,max_row=4,min_col=first,max_col=11))
    chart.legend=None
    chart.height=4.6
    dash.add_chart(chart,'D4')
    for j in range(first,12):
        put(dash,36,j,inc.cell(4,j).value,head=True)
        for i,(label,ref,num) in enumerate([('Revenue','Income',5),('Operating EBITDA','Income',9),('Group profit','Income',16),('Operating cash flow','CashFlow',8),('FCFF · forecast','DCF',11)],37):
            put(dash,i,1,label,'General')
            if j>=7 or i!=41: put(dash,i,j,f'={ref}!{chr(64+j)}{num}')
    buf=BytesIO()
    w.save(buf)
    return buf.getvalue()

