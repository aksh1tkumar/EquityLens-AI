"""A4 equity research brief with measured wrapping and vector financial charts."""

from io import BytesIO
from pathlib import Path
from threading import Lock

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from equitylens.data.market import number
from equitylens.reports.common import (BRAND, BY, TAG, METHODS, NA, clean, owner_rows,
                                       pretty, price_stamp, series, technical_rows)
from equitylens.reports.model import INPUTS

NAVY, INK, MUTED, GREEN, RED, BLUE, LIGHT = map(HexColor, (
    "#102341","#203551","#506780","#00775C","#BA394B","#395FA1","#EDF3FA"))
WHITE = HexColor("#FFFFFF")
W,H = A4
LEFT, WIDTH = 42, W-84
LOCK = Lock()


def fonts():
    if "Lens" in pdfmetrics.getRegisteredFontNames():
        return
    for root, plain, bold in [("C:/Windows/Fonts","segoeui","segoeuib"),
                              ("/usr/share/fonts/truetype/dejavu","DejaVuSans","DejaVuSans-Bold"),
                              ("C:/Windows/Fonts","arial","arialbd")]:
        if not all((Path(root)/(name+".ttf")).exists() for name in (plain,bold)):
            continue
        pair = [TTFont(key, str(Path(root)/(name+".ttf"))) for key,name in zip(("Lens","LensB"),(plain,bold))]
        if all(ord("₹") in f.face.charWidths for f in pair):
            for f in pair:
                pdfmetrics.registerFont(f)
            return
    raise ValueError("A rupee-capable local font is required.")


def wrap(text, width, size, font="Lens"):
    lines = []
    for part in clean(text).splitlines():
        line = ""
        for word in part.split():
            if pdfmetrics.stringWidth((line+" "+word).strip(), font, size) > width:
                if line:
                    lines.append(line)
                    line = ""
                while pdfmetrics.stringWidth(word,font,size) > width:
                    n = max(1,int(len(word)*width/pdfmetrics.stringWidth(word,font,size)))
                    while n>1 and pdfmetrics.stringWidth(word[:n],font,size)>width:
                        n-=1
                    lines.append(word[:n])
                    word = word[n:]
            line = (line+" "+word).strip()
        if line:
            lines.append(line)
    return lines or ["—"]


class Layout:
    def __init__(self, r):
        self.r=r
        self.out=BytesIO()
        self.c=Canvas(self.out,pagesize=A4,pageCompression=1)
        self.c.setTitle(f"{BRAND} | {r['symbol']} | Equity research")
        self.c.setAuthor("Akshit Kumar")
        self.pages=0
        self.y=0

    def text(self,x,y,text,size=10,color=INK,bold=False,right=False):
        self.c.setFont("LensB" if bold else "Lens",size)
        self.c.setFillColor(color)
        draw = self.c.drawRightString if right else self.c.drawString
        draw(x,y,clean(text))

    def rect(self,x,y,w,h,color):
        self.c.setFillColor(color)
        self.c.rect(x,y,w,h,fill=1,stroke=0)

    def page(self,title):
        if self.pages:
            self.c.showPage()
        self.pages += 1
        self.title=title
        self.rect(LEFT,H-39,WIDTH,3,GREEN)
        self.text(LEFT,H-60,BRAND,11,NAVY,True)
        self.text(W-LEFT,H-60,f"{self.r['symbol']}   /   {self.r['generated']:%d %b %Y}",9,MUTED,right=True)
        self.text(LEFT,H-101,title,21,NAVY,True)
        self.rect(LEFT,48,WIDTH,1,LIGHT)
        self.text(LEFT,31,BY,8,MUTED)
        self.text(W-LEFT,31,f"Personal research     /     {self.pages:02d}",8,MUTED,right=True)
        if self.r["label"]:
            self.text(LEFT,59,self.r["label"] if len(self.r["label"])<=88 else "Illustrative assumptions · See cover for scope and limitations",8,RED,True)
        self.y=H-116

    def room(self,height):
        if self.y-height<71:
            self.page(self.title.split("  /  continued")[0]+"  /  continued")

    def para(self,text,size=10,color=INK,bold=False):
        lines=wrap(text,WIDTH,size,"LensB" if bold else "Lens")
        self.room(len(lines)*size*1.43+8)
        for line in lines:
            self.text(LEFT,self.y-size,line,size,color,bold)
            self.y-=size*1.43
        self.y-=8

    def sub(self,title):
        self.room(76)
        self.para(title,12,GREEN,True)

    def table(self,headers,rows,widths=None,numeric=(),size=8.7):
        if not rows:
            self.para(NA)
            return
        widths=widths or [1]*len(headers)
        widths=[x*WIDTH/sum(widths) for x in widths]
        def draw(values,idx):
            head=idx<0
            lines=[wrap(pretty(v),w-12,size,"LensB" if head else "Lens") for v,w in zip(values,widths)]
            height=max(map(len,lines))*size*1.32+6
            if self.y-height < 73:
                self.page(self.title.split("  /  continued")[0]+"  /  continued")
                if not head:
                    draw(headers,-1)
            self.rect(LEFT,self.y-height,WIDTH,height,NAVY if head else LIGHT if idx%2==0 else WHITE)
            x=LEFT
            for j,(parts,w) in enumerate(zip(lines,widths)):
                right=j in numeric
                color=WHITE if head else RED if right and (number(values[j]) or 0)<0 else INK
                for l,part in enumerate(parts):
                    self.text(x+w-6 if right else x+6,self.y-3-size-l*size*1.32,part,size,color,head,right)
                x+=w
            self.y-=height
        self.room(60)
        draw(headers,-1)
        for idx,row in enumerate(rows):
            draw(row,idx)
        self.y-=10

    def plot(self,labels,groups):
        groups=[(key,vals) for key,vals in groups if any(number(v) is not None for v in vals)]
        if not groups:
            return
        self.room(174)
        base=self.y-133
        vals=[number(v) for _,seq in groups for v in seq if number(v) is not None]
        bottom,top=min(0,min(vals)),max(0,max(vals))
        if top==bottom:
            return
        step=(WIDTH-82)/len(labels)
        def y(v):
            return base+99*(v-bottom)/(top-bottom)
        for tick in sorted(set([bottom,0,top])):
            self.rect(LEFT+78,y(tick),WIDTH-78,.55,MUTED)
            self.text(LEFT+71,y(tick)-3,f"{tick:,.1f}",8,MUTED,right=True)
        for j,(name,seq) in enumerate(groups):
            color=[GREEN,BLUE,RED][j]
            self.rect(LEFT+160*j,self.y-11,8,8,color)
            self.text(LEFT+160*j+14,self.y-10,name,9,INK,True)
            w=step*.63/len(groups)
            for i,v in enumerate(seq):
                if number(v) is not None:
                    self.rect(LEFT+80+i*step+.18*step+w*j,min(y(v),y(0)),w-1,abs(y(v)-y(0)),color)
        for i,label in enumerate(labels):
            self.text(LEFT+81+i*step+.18*step,base-15,label,8,MUTED)
        self.y-=168

    def series_table(self,group,keys=None,limit=4):
        dates=self.r["book"].dates[-limit:]
        rows=[[label+" · "+unit,*vals[-limit:]] for k,label,unit,vals,_ in series(self.r,group)
              if keys is None or k in keys]
        self.table(["Measure"]+[str(d.date()) for d in dates],rows,[2.4]+[1]*len(dates),range(1,6),8.1)

    def finish(self):
        self.c.save()
        return self.out.getvalue()


def pdf(r):
    with LOCK:
        fonts()
        return render(r)


def render(r):
    p=Layout(r)
    s,b,h=r["written"],r["book"],r["health"]
    dates=b.dates[-5:]
    p.page("Equity research report")
    p.para(TAG,10,GREEN,True)
    p.y-=30
    p.para(r["name"],26,NAVY,True)
    p.para(f"{r['exchange']}   /   {r['symbol']}   /   {r['sector'] or NA}   /   {r['industry'] or NA}",12)
    p.y-=22
    cap=r["market_cap"]
    p.table(["Market snapshot","Value"],[
        ["Latest available price", "₹"+pretty(r["quote"].get("price")) if r["quote"] else NA],
        ["Market capitalisation","₹"+pretty(cap/1e7)+" crore" if cap else NA],
        ["Quote time",price_stamp(r)],["Financial year ending",r["fy"]],
        ["Statements",r["unit"]+" · "+b.basis],["Generated",r["generated"].strftime("%d %b %Y %H:%M IST")]],
        [1,1.5],size=11)
    p.y-=22
    p.sub("Reading this report")
    p.para(METHODS[0])
    p.para("Market prices, annual financials, ownership filings and headlines can refer to different dates. "
           "Model estimates depend on the assumptions shown. A dash indicates unavailable evidence.",10,MUTED)
    if r["label"]:
        p.para(r["label"],11,RED,True)
    p.page("Executive summary")
    p.para(f"Fiscal year ending {r['fy']}   /   {r['unit']}   /   Reporting basis · {b.basis}",9,MUTED)
    if b.basis == "Unspecified":
        p.para("The feed does not confirm whether the statements cover the group or the standalone company.",9,MUTED)
    for title in ["Executive summary","Financial performance","Profitability","Cash flow quality",
                  "Major strengths","Major risks","Valuation findings"]:
        p.sub(title)
        p.para(s[title])
    p.page("Business and industry")
    p.sub(r["industry"] or "Business overview")
    p.para((r["business"] or "Provider description unavailable.")[:1800])
    p.para("Revenue segments are unavailable from the current statement feed.",9,MUTED)
    p.sub("Competitive positioning")
    p.para(s["Competitor positioning"])
    p.sub("Questions about expansion")
    p.para(s["Potential growth drivers"])
    if r["news"]:
        p.para("Latest matched headline · "+r["news"][0]["title"][:200])
    if not len(r["holdings"]) and not r["peers"]:
        p.sub("Ownership and valuation coverage")
        p.para(s["Institutional ownership"])
        if not r["model"]:
            p.para(r["restriction"])
    if dates:
        p.page("Financial performance")
        p.para(f"Years ending on the dates below · {r['unit']} · {b.basis}")
        p.sub("Sales and earnings")
        def annual_chart(keys):
            p.plot([str(d.date()) for d in dates],[(title,[b.rows[d][k]/b.scale if k in b.rows[d] else None
                                                         for d in dates]) for k,title in keys])
        annual_chart([("revenue","Revenue"),("ebitda","EBITDA"),("profit","Common profit")])
        p.series_table("Income",{"revenue","ebitda","operating","ebit","profit","eps","nii"})
        p.series_table("Ratios",{"Operating margin","EBITDA margin","Net profit margin","ROE","ROA"})
        p.series_table("Growth",{"YoYrevenue","YoYprofit","YoYebitda","3Y CAGRrevenue"})
        p.para(s["Historical growth"],9,MUTED)
        p.page("Financial statements")
        p.sub("Income statement")
        p.series_table("Income",{"revenue","cogs","gross","operating","ebit","interest","pbt","tax","profit","nii"})
        p.sub("Balance sheet")
        p.series_table("Balance",{"assets","liabilities","equity","debt","cash","ca","cl","loans","deposits"})
        p.sub("Cash flow statement")
        p.series_table("Cash",{"cfo","capex","cfi","cff","fcf","movement","wc_change"})
        p.para("Working capital is current assets less current liabilities. Check receivables, inventory and "
               "payables alongside cash generation. Industrial measures are restricted for financial firms.",9,MUTED)
        p.page("Ratios and cash generation")
        p.series_table("Ratios",{"Operating margin","Net profit margin","ROE","ROCE","ROA","ROIC",
                      "Current ratio","Quick ratio","Working capital","Interest coverage","Debt / equity",
                      "Net debt / EBITDA","Asset turnover","DSO","DIO","DPO","Cash conversion cycle",
                      "CFO / net income","Free cash margin","Gross NPA","Net NPA","Capital adequacy","Net interest margin"})
        if b.industrial:
            annual_chart([("cfo","Operating cash"),("fcf","Free cash flow"),("debt","Debt")])
        p.para(s["Balance sheet strength"])
        p.para(METHODS[6],9,MUTED)
    p.page("Market and technical analysis")
    p.para(s["Stock performance"])
    p.para("Daily observations through "+str(r["market"].get("date",NA)),9,MUTED)
    p.table(["Measure","Value","Unit"],technical_rows(r),[2.7,1,1],[1],8.2)
    p.para(METHODS[4]+" "+METHODS[5],9,MUTED)
    p.para("Pressure is an inference from volume and closing position. It cannot identify participants.",9,MUTED)
    if len(r["holdings"]) or r["peers"]:
        p.page("Ownership and peers")
        p.sub("Ownership disclosures")
        p.para(s["Institutional ownership"])
    if len(r["holdings"]):
        p.table(["Quarter","Promoter %","Public %","Other %","FPI %","DII %","Pledged %"],
                [[*row[:6],row[10]] for row in owner_rows(r)],[1.4,1.2,1,1,1,1,1.2],range(1,7))
        p.para(METHODS[10],9,MUTED)
    if r["peers"]:
        p.sub("Competitor benchmarking")
        p.table(["Ticker","ROE %","Margin %","Sales YoY %","P/E ×","P/B ×"],
                [[code]+[m.get(k) for k in ("ROE","Operating margin","Revenue growth","P/E","P/B")]
                 for code,m in ( {r["symbol"]:r["annual"]} | r["peers"]).items()],[1.6,1,1,1.2,1,1],range(1,6))
        p.table(["Multiple","Company","Median","Implied ₹","Premium %"],
                [[row[k] for k in ("Multiple","Company","Median","Implied ₹","Premium %")] for row in r["relative"]],
                [1.4,1,1,1,1],range(1,5))
        p.para("Margin uses operating profit. "+METHODS[11],9,MUTED)
    elif len(r["holdings"]):
        p.para(s["Competitor positioning"])
    if r["model"]:
        p.page("Discounted cash flow")
        model=r["model"]
        result=model["result"]
        p.para(s["Valuation findings"])
        p.sub("Assumptions and fiscal base")
        values=[(title,pretty(model["inputs"][k]) + ("%" if i<8 else " shares" if k=="shares" else " INR"))
                for i,(k,title) in enumerate(INPUTS[:-1])]
        p.table(["Driver","Assumption","Driver","Assumption"],
                [[*v,*(values[i+8] if i+8<len(values) else ("—","—"))] for i,v in enumerate(values[:8])],
                [1.25,1.7,1.25,1.7],[1,3],8)
        p.sub("Projected operations · ₹ crore")
        frame=result["forecast"]
        p.table(["Forecast",*frame.Year],[[k,*list(frame[k]/1e7)] for k in
                ("Revenue","EBIT","NOPAT","D&A","Capex","Change in WC","FCFF","PV of FCFF")],
                [1.6,1,1,1,1,1],range(1,6),8)
        p.para(" · ".join(f"{label} ₹{result[k]/1e7:,.2f} crore" for k,label in
                         [("terminal","Terminal value"),("pv_terminal","Discounted terminal"),
                          ("enterprise","Enterprise"),("equity","Equity")]))
        g=model["grid"]
        p.sub("Sensitivity · ₹ per share")
        p.table(["WACC / growth"]+[f"{x:.2f}%" for x in g],[[f"{i:.2f}%",*row] for i,row in g.iterrows()],
                [1.6,1,1,1,1,1],range(1,6),8)
    elif len(r["holdings"]) or r["peers"]:
        p.sub("DCF eligibility")
        p.para(r["restriction"])
    p.page("Financial health and risk")
    p.para("Scorecard results compare historical and peer benchmarks. Use individual risk screens to assess absolute exposure.",9,MUTED)
    p.para(s["Executive summary"])
    p.table(["Category","Points / 20"],list(h["scores"].items()),[2,1],[1])
    p.table(["Risk screen","Level","Evidence"],[[x["Category"],x["Level"],x["Evidence"][:125]] for x in r["risks"]],
            [1.4,1.15,2.4],size=8.4)
    p.para(s["Major risks"])
    p.para(METHODS[8],9,MUTED)
    if r["articles"] or r["events"]:
        p.page("News and announcements")
        p.para(r["references"][2])
        for v in r["articles"][:5]:
            p.room(84)
            p.para(f"{v['time']:%d %b %Y}   /   {v['publisher']}   /   {v['tone']} wording",9,GREEN,True)
            p.para(v["title"][:180])
            p.c.linkURL(v["link"],(LEFT,p.y,LEFT+WIDTH,p.y+35),relative=0)
        p.para("Headline links open the original source. Tone uses keyword matching. "+METHODS[9],9,MUTED)
        if r["events"]:
            p.table(["Date","Event","Basis"],[[str(d),title,status] for d,title,status,_ in r["events"][:8]],
                    [1,2.3,1.65])
    p.page("Research conclusion")
    p.para(r["brief"]["mode"] if r["brief"] else "Local analytical mode · deterministic summary",10,GREEN,True)
    if r["brief"] and r["brief"]["mode"].startswith("Generative"):
        p.para(r["brief"]["text"].split("\n\n")[0])
    for title in ["Analytical conclusion","Major strengths","Major risks","Research questions"]:
        p.sub(title)
        p.para(s[title])
    p.sub("Evidence to reconcile")
    for f in r["flags"][:4]:
        p.para(f"{f.severity} · {f.history}. {f.implication}",9)
    if not r["flags"]:
        p.para("No supported additional statement flags. Incomplete tests may hide risks.")
    p.para("Uncertainties include reporting scope, restatements, incomplete corporate actions and sensitivity "
           "to discount rates. Verify against original filings.",10,MUTED)
    p.page("Sources and methodology")
    p.sub("Statement reconciliation")
    p.para("Checks compare reported figures against independent line-item calculations. Differences remain unadjusted.")
    for line in r.get("reconciliation", []):
        p.para(line,9,MUTED)
    for line in r["references"][:4]:
        p.para(line,9)
    for line in METHODS:
        p.para(line,9,MUTED)
    links=[(str(d.date())+" · Ownership", str(url)) for d,url in r["holdings"].get("source",{}).items()]
    linked=set()
    for d,title,_,url in r["events"][:8]:
        if url not in linked:
            links.append((str(d)+" · "+title if "yahoo.com/" not in url else "Provider calendar and actions",url))
            linked.add(url)
    if links:
        p.sub("Source index")
        for i,(label,url) in enumerate(links):
            if i%2==0:
                p.room(21)
                p.y-=18
            x=LEFT+WIDTH/2*(i%2)
            valid=url.startswith("https://") and "Manual" not in r["ownership"].get("source","")
            text=label+"  /  Open source" if valid else label+"  /  See workbook"
            p.text(x,p.y,wrap(text,WIDTH/2-5,8)[0],8,BLUE)
            if valid:
                p.c.linkURL(url,(x,p.y-4,x+WIDTH/2-4,p.y+11),relative=0)
    return p.finish()
