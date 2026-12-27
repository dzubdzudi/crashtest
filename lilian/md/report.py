"""Rapport de dynamique moléculaire : une page HTML autonome, lisible sans Lilian.

Un dossier de sortie plein de .dcd et de .csv ne se relit pas. Cette page rassemble en un seul fichier ce
qu'on regarde après une simulation — système, réglages, courbes, résumé chiffré, méthode — avec des courbes
survolables. Elle n'a besoin d'aucun réseau ni d'aucune bibliothèque : tout est dedans.
"""
import html as _html
import json
from pathlib import Path
from typing import Dict, List

CSS = """
:root{--bg:#fff;--fg:#1d1d1f;--mut:#667;--card:#f4f5f7;--line:#cfd3da;--c1:#1f77b4;--c2:#d62728;--c3:#2ca02c}
@media (prefers-color-scheme:dark){:root{--bg:#15171b;--fg:#e8e9eb;--mut:#9aa1ab;--card:#1e2126;--line:#3a3f48;
--c1:#5aa9e6;--c2:#ff7a7a;--c3:#5fd070}}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:var(--bg);color:var(--fg);font:15px/1.5 "Segoe UI",system-ui,sans-serif;
max-width:1300px}
h1{margin:0 0 4px;font-size:22px}h2{font-size:16px;margin:26px 0 8px}
.sub{color:var(--mut);margin-bottom:16px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.card{background:var(--card);border-radius:10px;padding:12px 14px}
.card .k{color:var(--mut);font-size:12px}.card .v{font-size:21px;font-weight:600}.card .s{color:var(--mut);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(430px,1fr));gap:14px}
.chart{background:var(--card);border-radius:10px;padding:10px}
.chart h3{margin:0 0 2px;font-size:14px}
.tip{position:absolute;pointer-events:none;background:var(--bg);border:1px solid var(--line);border-radius:6px;
padding:4px 8px;font-size:12px;white-space:nowrap;display:none}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:5px 8px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
.note{color:var(--mut);font-size:13px;margin-top:6px}
svg text{fill:var(--mut);font-size:11px}
"""

JS = r"""
const D=JSON.parse(document.getElementById('data').textContent);
const C=['var(--c1)','var(--c2)','var(--c3)'];
const f=(v,n)=>(v==null||isNaN(v))?'—':(+v).toFixed(n==null?2:n);
function ticks(lo,hi,n){const s=(hi-lo)||1,r=s/n,p=Math.pow(10,Math.floor(Math.log10(r))),q=r/p;
 const st=(q<1.5?1:q<3?2:q<7?5:10)*p,o=[];
 for(let v=Math.ceil(lo/st-1e-9)*st;v<=hi+st*1e-6;v+=st)o.push(+v.toFixed(10));return o;}
function chart(box,cfg){
 box.innerHTML='<h3>'+cfg.title+'</h3><div class="note">'+cfg.series.map((s,i)=>
  '<span style="color:'+C[i%3]+'">■</span> '+s.name).join(' &nbsp; ')+'</div>';
 const W=Math.max(320,box.clientWidth-20),H=230,m={l:52,r:10,t:8,b:32};
 let xs=[],ys=[];cfg.series.forEach(s=>{xs=xs.concat(s.x);ys=ys.concat(s.y)});
 if(!xs.length){box.innerHTML+='<div class="note">No data.</div>';return;}
 const x0=Math.min(...xs),x1=Math.max(...xs)||x0+1;
 let y0=Math.min(...ys),y1=Math.max(...ys);if(y1===y0)y1=y0+1;const pad=(y1-y0)*0.08;y0-=pad;y1+=pad;
 const sx=v=>m.l+(v-x0)/((x1-x0)||1)*(W-m.l-m.r),sy=v=>H-m.b-(v-y0)/((y1-y0)||1)*(H-m.t-m.b);
 let g='';
 ticks(y0,y1,5).forEach(v=>{g+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+sy(v)+'" y2="'+sy(v)+
  '" style="stroke:var(--line);stroke-width:.6"/><text x="'+(m.l-5)+'" y="'+(sy(v)+4)+'" text-anchor="end">'+
  (+v.toPrecision(4))+'</text>';});
 ticks(x0,x1,7).forEach(v=>{g+='<text x="'+sx(v)+'" y="'+(H-m.b+15)+'" text-anchor="middle">'+
  (+v.toPrecision(4))+'</text>';});
 g+='<text x="'+((W+m.l)/2)+'" y="'+(H-3)+'" text-anchor="middle">'+cfg.xlabel+'</text>';
 g+='<text transform="translate(12,'+(H/2)+') rotate(-90)" text-anchor="middle">'+cfg.ylabel+'</text>';
 cfg.series.forEach((s,i)=>{const pts=s.x.map((x,k)=>sx(x).toFixed(1)+','+sy(s.y[k]).toFixed(1)).join(' ');
  g+='<polyline fill="none" points="'+pts+'" style="stroke:'+C[i%3]+';stroke-width:1.5"/>';});
 g+='<line id="cur" y1="'+m.t+'" y2="'+(H-m.b)+'" style="stroke:var(--mut);stroke-width:.8;display:none"/>';
 cfg.series.forEach((s,i)=>{g+='<circle r="3.5" style="fill:'+C[i%3]+';display:none"/>';});
 const wrap=document.createElement('div');wrap.style.position='relative';
 wrap.innerHTML='<svg width="100%" viewBox="0 0 '+W+' '+H+'">'+g+'</svg><div class="tip"></div>';
 box.appendChild(wrap);
 const svg=wrap.querySelector('svg'),tip=wrap.querySelector('.tip'),cur=svg.querySelector('#cur'),
       dots=svg.querySelectorAll('circle');
 svg.addEventListener('mousemove',e=>{
  const r=svg.getBoundingClientRect(),px=(e.clientX-r.left)*W/r.width;
  if(px<m.l||px>W-m.r){tip.style.display='none';cur.style.display='none';
   dots.forEach(d=>d.style.display='none');return;}
  const xv=x0+(px-m.l)/(W-m.l-m.r)*(x1-x0);const out=[];let xr=null;
  cfg.series.forEach((s,i)=>{let b=0,bd=1e300;s.x.forEach((x,k)=>{const d=Math.abs(x-xv);if(d<bd){bd=d;b=k}});
   if(i===0)xr=s.x[b];
   out.push('<span style="color:'+C[i%3]+'">■</span> '+s.name+' : '+f(s.y[b],cfg.yd)+(cfg.unit||''));
   dots[i].setAttribute('cx',sx(s.x[b]));dots[i].setAttribute('cy',sy(s.y[b]));dots[i].style.display='';});
  cur.setAttribute('x1',sx(xr));cur.setAttribute('x2',sx(xr));cur.style.display='';
  tip.innerHTML='<b>'+cfg.xname+' '+f(xr,cfg.xd==null?3:cfg.xd)+'</b><br>'+out.join('<br>');
  tip.style.display='block';let tx=px/W*r.width+12;if(tx>r.width-210)tx-=220;
  tip.style.left=tx+'px';tip.style.top='10px';});
 svg.addEventListener('mouseleave',()=>{tip.style.display='none';cur.style.display='none';
  dots.forEach(d=>d.style.display='none');});
}
function render(){
 const g=document.getElementById('charts');g.innerHTML='';
 (D.charts||[]).forEach(c=>{const b=document.createElement('div');b.className='chart';g.appendChild(b);chart(b,c);});
}
let rz;addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(render,200)});
render();
"""


def _card(k: str, v: str, s: str = "") -> str:
    return ('<div class="card"><div class="k">%s</div><div class="v">%s</div><div class="s">%s</div></div>'
            % (_html.escape(k), _html.escape(v), _html.escape(s)))


def _stats(xs: List[float]):
    if not xs:
        return None
    n = len(xs)
    mean = sum(xs) / n
    sd = (sum((x - mean) ** 2 for x in xs) / max(1, n - 1)) ** 0.5
    half = xs[n // 2:]
    return {"mean": mean, "sd": sd, "max": max(xs), "final": xs[-1],
            "second_half": sum(half) / len(half) if half else mean}


def build(res: Dict, params: Dict, out_path) -> str:
    """Écrit le rapport et renvoie son chemin.

    UN SEUL CONSTRUCTEUR, DÉSORMAIS. Deux modules bâtissaient le rapport en parallèle : celui-ci,
    et `rapport_html`, qui est celui que la fenêtre du logiciel emploie. Ils ont divergé — un
    MM-GBSA, un RMSD de protéine à part et des explications par figure ajoutés ici ne sont jamais
    apparus à l'écran, puisque l'écran lisait l'autre. Cette fonction n'est plus qu'une façade :
    ce qui s'affiche dans le logiciel et ce qui part dans le fichier viennent du même endroit, et
    ne peuvent plus se contredire.
    """
    from lilian.md import rapport_html
    sous = []
    if params.get("protein_ff"):
        sous.append(str(params["protein_ff"]).replace("-all.xml", ""))
    if params.get("water_model"):
        sous.append(str(params["water_model"]))
    if params.get("production_ns"):
        sous.append("%g ns production" % float(params["production_ns"]))
    if res.get("generated"):
        sous.append(str(res["generated"]))
    return rapport_html.ecrire(out_path, res, params, sous_titre=" \u00b7 ".join(sous))
