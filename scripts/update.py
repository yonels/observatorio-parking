import json, re, urllib.request, urllib.parse, hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from html.parser import HTMLParser
from concurrent.futures import ThreadPoolExecutor

docs = Path(__file__).resolve().parents[1] / "docs"
archive = docs / "archive"
archive.mkdir(exist_ok=True)
now = datetime.now(ZoneInfo("America/Santiago"))
today = now.date().isoformat()
providers = {
 "SKIDATA":"https://www.skidata.com/", "AMANO":"https://www.amanomcgann.com/",
 "Scheidt & Bachmann":"https://www.scheidt-bachmann.de/", "HUB Parking":"https://www.hubparking.com/",
 "TIBA":"https://www.tibaparking.com/", "DESIGNA":"https://www.designa.com/",
 "CAME Parkare":"https://www.cameparkare.com/", "Flowbird":"https://www.flowbird.group/",
 "EasyPark":"https://www.easyparkgroup.com/", "ParkMobile":"https://parkmobile.io/",
 "FLASH":"https://www.flashparking.com/", "ParkHelp":"https://www.parkhelp.com/",
 "Hikvision":"https://www.hikvision.com/", "KEYTOP":"https://www.ikeytop.com/",
 "NICE":"https://www.niceforyou.com/"
}
rules = [
 ("Hardware","LPR y reconocimiento de patentes",r"\blpr\b|\banpr\b|license plate|number plate","Ambos"),
 ("Hardware","Barreras y control de acceso",r"barrier|gate controller|access control","Off Street"),
 ("Hardware","Sensores y guiado",r"lidar|sensor|parking guidance","Ambos"),
 ("Hardware","Terminales y lectores",r"kiosk|terminal|qr reader|ticket dispenser|intercom","Off Street"),
 ("Software","Inteligencia artificial",r"artificial intelligence|\bai\b|machine learning","Ambos"),
 ("Software","Tarifas dinámicas",r"dynamic pricing|dynamic tariff","Ambos"),
 ("Software","Analítica y predicción",r"analytics|predictive|occupancy|dashboard","Ambos"),
 ("Software","Integraciones y plataformas",r"\bapi\b|cloud|integration|software|platform","Ambos"),
 ("Software","Pagos y acceso sin ticket",r"payment|ticketless|cashless|mobile app","Ambos"),
 ("Software","Fiscalización",r"enforcement|permit management","On Street")
]
class Links(HTMLParser):
 def __init__(self):
  super().__init__(); self.href=None; self.parts=[]; self.links=[]
 def handle_starttag(self,tag,attrs):
  if tag=="a": self.href=dict(attrs).get("href"); self.parts=[]
 def handle_data(self,data):
  if self.href: self.parts.append(data)
 def handle_endtag(self,tag):
  if tag=="a" and self.href:
   self.links.append((self.href," ".join(" ".join(self.parts).split())))
   self.href=None
def read(path,default):
 try: return json.loads(path.read_text())
 except (OSError,ValueError): return default
previous=read(docs/"technology-state.json",{})
old=previous.get("seen",{})
def scan(pair):
 name,base=pair
 try:
  req=urllib.request.Request(base,headers={"User-Agent":"Mozilla/5.0"})
  with urllib.request.urlopen(req,timeout=25) as res:
   final=res.geturl(); html=res.read(3000000).decode("utf-8","replace")
  parser=Links(); parser.feed(html)
  found={}
  for href,title in parser.links:
   url=urllib.parse.urljoin(final,href).split("#")[0]
   host=urllib.parse.urlparse(url).hostname or ""
   root=urllib.parse.urlparse(final).hostname or ""
   if urllib.parse.urlparse(url).scheme not in ("https","http") or host.removeprefix("www.")!=root.removeprefix("www."): continue
   if len(title)<4 or len(title)>220: continue
   match=next((r for r in rules if re.search(r[2],title+" "+urllib.parse.unquote(url),re.I)),None)
   if not match: continue
   kind,topic,_,segment=match
   key=hashlib.sha256((name+"|"+url+"|"+title.casefold()).encode()).hexdigest()
   found[key]={"company":name,"title":title,"url":url,"source":name,"category":kind,"topic":topic,"segment":segment,"published":None,"detected":today,"status":"Oferta identificada; novedad y disponibilidad por verificar","recommendation":"Evaluar "+topic.lower()+" frente a las capacidades actuales de ParkFacil."}
  return name,found,None
 except Exception as e: return name,{},str(e)[:200]
with ThreadPoolExecutor(max_workers=5) as pool: results=list(pool.map(scan,providers.items()))
coverage=[]; seen=dict(old); items=[]
for name,found,error in results:
 coverage.append({"company":name,"url":providers[name],"ok":not error,"matches":len(found),"error":error})
 for key,item in found.items():
  if key not in old:
   item["status"]="Referencia inicial; fecha de lanzamiento desconocida" if not previous.get("initialized") else "Referencia nueva detectada; lanzamiento no confirmado"
   items.append(item); seen[key]=item
if not any(c["ok"] for c in coverage): raise RuntimeError("No se pudo consultar ningún fabricante")
if not items:
 prior=read(docs/"latest.json",{})
 if prior.get("date")==today and prior.get("schema")==2: items=prior.get("items",[])
report={"schema":2,"date":today,"generated_at":now.isoformat(),"items":items,"coverage":coverage,"monitored_companies":list(providers),"note":"Seguimiento de enlaces tecnológicos en sitios oficiales. No equivale a una confirmación de lanzamiento; no se consultan aún todas las páginas internas ni se usa IA."}
for path,data in [(docs/"technology-state.json",{"initialized":True,"seen":seen}),(docs/"latest.json",report),(archive/(today+".json"),report)]:
 path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
(docs/"archive-index.json").write_text(json.dumps(sorted((x.stem for x in archive.glob("????-??-??.json")),reverse=True)),encoding="utf-8")
print("Referencias tecnológicas:",len(items),"Cobertura:",sum(c["ok"] for c in coverage),"/",len(providers))
