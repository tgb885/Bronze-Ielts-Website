"""Tests certificate.py with plain made-up forms. They carry the words TEST FIXTURE and no logos.

Run it with:  python test_certificate.py
"""
import glob
import io
import os
import random
import time
import zipfile

from PIL import Image,ImageDraw,ImageFont,ImageFilter
from reportlab.pdfgen import canvas
import certificate as C
F="/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
if not os.path.exists(F):F=glob.glob("/usr/share/fonts/**/*Sans*Regular*.ttf",recursive=True)[0]
D=dict(module="ACADEMIC",centre="BD005",date="02/MAR/2024",cand="001234",family="RAHMAN",first="NADIA",dob="04/03/1999",b=("8.0","7.5","6.5","7.0","7.5"),level="C1",number="24BD001234RAHN005A",extra="")
def items(d):
    y=60;out=[("TEST FIXTURE - NOT A CERTIFICATE",60,30,14,0),("Test Report Form",60,70,30,0),(d["module"],760,75,24,0),
     ("NOTE Admission to undergraduate and post graduate courses should be based on the ACADEMIC Reading and Writing Modules.",60,120,13,0),
     ("GENERAL TRAINING Reading and Writing Modules are not designed to test the full range of language skills required.",60,140,13,0),
     ("Centre Number",60,190,18,0),(d["centre"],230,185,20,1),("Date",400,190,18,0),(d["date"],470,185,20,1),("Candidate Number",660,190,18,0),(d["cand"],860,185,20,1),
     ("Candidate Details",60,250,22,0),("Family Name",60,300,18,0),(d["family"],260,295,20,1),("First Name(s)",60,350,18,0),(d["first"],260,345,20,1),("Candidate ID",60,400,18,0),("XX0000000",260,395,20,1),
     ("Date of Birth",60,460,18,0),(d["dob"],260,455,20,1),("Sex (M/F)",460,460,18,0),("F",570,455,20,1),("Scheme Code",660,460,18,0),("Private Candidate",800,455,18,1),("First Language",60,520,18,0),("BENGALI",260,515,20,1),
     ("Test Results",60,590,22,0)]
    x=60
    for n,v in zip(("Listening","Reading","Writing","Speaking"),d["b"]): out+=[(n,x,650,17,0),(v,x+105,643,22,1)];x+=190
    out+=[("Overall",x+0,636,14,0),("Band",x,652,14,0),("Score",x,668,14,0),(d["b"][4],x+62,643,22,1),("CEFR",x+125,640,14,0),("Level",x+125,658,14,0),(d["level"],x+172,643,22,1)]
    out+=[("Administrator Comments",60,740,16,0),("Centre stamp",620,740,16,0),("Validation stamp",860,740,16,0),(d["extra"],300,800,40,0),("Administrator's Signature",60,900,16,0),("Date",60,960,18,0),("05/03/2024",130,955,20,1),("Test Report Form Number",420,960,17,0),(d["number"],650,955,20,1)]
    return [i for i in out if i[0]]
W,H=1100,1040
def img(d,scale=2):
    im=Image.new("RGB",(W*scale,H*scale),"white");g=ImageDraw.Draw(im)
    for t,x,y,s,box in items(d):
        f=ImageFont.truetype(F,int(s*scale*.92));g.text((x*scale,y*scale),t,fill="#111",font=f)
        if box:
            w=g.textlength(t,font=f);g.rectangle((x*scale-7*scale,y*scale-5*scale,x*scale+w+7*scale,(y+s+7)*scale),outline="#444",width=scale)
    return im
def jpg(im,q=85,**k):
    b=io.BytesIO();im.save(b,"JPEG",quality=q,**k);return b.getvalue()
def pdf(d,producer="Test"):
    b=io.BytesIO();c=canvas.Canvas(b,pagesize=(W*.6,H*.6));c.setProducer(producer)if hasattr(c,"setProducer")else 0;c.setCreator(producer)
    for t,x,y,s,box in items(d):c.setFont("Helvetica",s*.6*.92);c.drawString(x*.6,(H-y-s)*.6,t)
    c.save();return b.getvalue()
def scan(d):
    b=io.BytesIO();img(d).save(b,"PDF",resolution=200);return b.getvalue()
def photo(d,angle=1.6,blur=1.2):
    im=img(d,2);im=im.rotate(angle,expand=True,fillcolor="#776655",resample=Image.BICUBIC).filter(ImageFilter.GaussianBlur(blur))
    n=Image.effect_noise(im.size,28).convert("RGB");im=Image.blend(im,n,.12);sh=Image.linear_gradient("L").resize(im.size).point(lambda v:150+v*105//255);im=Image.composite(im,Image.new("RGB",im.size,"#554433"),sh);return jpg(im,70)
def docx(d):
    b=io.BytesIO();z=zipfile.ZipFile(b,"w");z.writestr("word/document.xml","<x/>");z.writestr("word/media/image1.jpeg",jpg(img(d)));z.close();return b.getvalue()
def go(label,data,name="Nadia Rahman",dob="1999-03-04"):
    t=time.time()
    try:
        r=C.read(data);k=C.check(r,name,dob);s="OK "+" ".join(f"{b}" for b in r["bands"].values())+f" {r['tested']} {r['number'] and r['number']['number']} | "+str({x:sum(i[0]==x for i in k) for x in("ok","look","none")})+" "+"; ".join(i[1] for i in k if i[0]=="look")
    except C.Unreadable as e:s="NO: "+str(e)
    print(f"{label:22}{time.time()-t:5.1f}s {s}")
if __name__=="__main__":
    go("digital pdf",pdf(D));go("jpg",jpg(img(D)));go("small jpg",jpg(img(D,1)));go("scan pdf",scan(D));go("docx",docx(D));go("photo",photo(D));go("photo -3 deg",photo(D,-3,1));go("sideways",jpg(img(D).rotate(90,expand=True)))
    b=io.BytesIO();img(D).save(b,"PNG");go("png",b.getvalue())
    print("--- wrong ones")
    go("other name",jpg(img(D)),"Sumon Khan");go("other birth date",jpg(img(D)),dob="2000-01-01");go("changed band",jpg(img({**D,"b":("9.0","9.0","9.0","9.0","7.5")})));go("changed bands+overall",jpg(img({**D,"b":("9.0","9.0","9.0","9.0","9.0")})))
    go("changed year",pdf({**D,"date":"02/MAR/2025"}));go("changed name in no.",pdf({**D,"family":"AKTER","first":"NADIA"}),"Nadia Akter");go("photoshop",pdf(D,"Adobe Photoshop 25.0"));go("exif photoshop",jpg(img(D),exif=(lambda e:(e.__setitem__(305,"Adobe Photoshop"),e)[1])(Image.Exif())))
    go("sample",pdf({**D,"extra":"SAMPLE"}));go("a cat",jpg(Image.effect_noise((900,900),90).convert("RGB")));go("text file",b"hello");go("broken pdf",b"%PDF-1.4 zzz");go("empty docx",docx(D)[:200]);go("very blurred",photo(D,2,6))
    # many forms
    random.seed(4);ok=bad=no=0
    from engine import overall
    for i in range(24):
        bs=[random.choice([5,5.5,6,6.5,7,7.5,8,8.5,9,4.5]) for _ in range(4)];o=overall(bs);d={**D,"b":tuple(f"{v:.1f}" for v in(*bs,o)),"level":next((l for m,l in C.LEVELS if o>=m),"B1")}
        data=photo(d,random.uniform(-2.5,2.5),random.uniform(.6,1.8)) if i%2 else jpg(img(d,random.choice([1,2])),random.choice([60,85]))
        try:
            r=C.read(data);C.check(r,"Nadia Rahman","1999-03-04");ok+=list(r["bands"][s] for s in C.SKILLS)==bs and r["bands"]["overall"]==o;bad+=list(r["bands"][s] for s in C.SKILLS)!=bs
        except C.Unreadable as e:no+=1;print("   ",i,str(e)[:110],bs)
    print("24 random forms: right",ok,"wrong",bad,"refused",no)
