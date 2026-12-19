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
 if(!xs.length){box.innerHTML+='<div class="note">Pas de données.</div>';return;}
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
    """Écrit le rapport et renvoie son chemin."""
    t_ns = [x / 1000.0 for x in (res.get("time_ps") or [])]
    prot = [x * 10.0 for x in (res.get("rmsd_nm") or [])]            # nm -> Å
    lig = [x * 10.0 for x in (res.get("rmsd_ligand_nm") or [])]
    rg = [x * 10.0 for x in (res.get("rg_nm") or [])]
    contacts = res.get("contacts") or []
    rmsf = [x * 10.0 for x in (res.get("rmsf_nm") or [])]
    resid = res.get("residues") or list(range(1, len(rmsf) + 1))
    sp, sl, sc = _stats(prot), _stats(lig), _stats([float(x) for x in contacts])

    cards = []
    if sl:
        cards.append(_card("Écart quadratique du ligand", "%.2f ± %.2f Å" % (sl["mean"], sl["sd"]),
                           "maximum %.2f Å · seconde moitié %.2f Å" % (sl["max"], sl["second_half"])))
    if sp:
        cards.append(_card("Écart quadratique de la protéine", "%.2f ± %.2f Å" % (sp["mean"], sp["sd"]),
                           "maximum %.2f Å" % sp["max"]))
    if sc:
        cards.append(_card("Contacts ligand–protéine", "%.1f ± %.1f" % (sc["mean"], sc["sd"]),
                           "atomes lourds à moins de 4,0 Å"))
    cards.append(_card("Durée analysée", "%.3f ns" % (t_ns[-1] if t_ns else 0.0),
                       "%d images enregistrées" % len(t_ns)))

    charts = []
    if t_ns and (prot or lig):
        series = []
        if prot:
            series.append({"name": "Protéine (squelette)", "x": t_ns, "y": prot})
        if lig:
            series.append({"name": "Ligand (ajusté sur la protéine)", "x": t_ns, "y": lig})
        charts.append({"title": "Écart quadratique au cours du temps", "xlabel": "Temps (ns)",
                       "ylabel": "Écart (Å)", "xname": "t =", "unit": " Å", "series": series})
    if t_ns and contacts:
        charts.append({"title": "Contacts ligand–protéine", "xlabel": "Temps (ns)",
                       "ylabel": "Nombre d'atomes", "xname": "t =", "yd": 0,
                       "series": [{"name": "Contacts", "x": t_ns, "y": [float(x) for x in contacts]}]})
    if rmsf:
        charts.append({"title": "Fluctuation par résidu (RMSF)", "xlabel": "Résidu", "ylabel": "RMSF (Å)",
                       "xname": "résidu", "xd": 0, "unit": " Å",
                       "series": [{"name": "Cα", "x": [float(x) for x in resid], "y": rmsf}]})
    if t_ns and rg:
        charts.append({"title": "Rayon de giration", "xlabel": "Temps (ns)", "ylabel": "Rg (Å)",
                       "xname": "t =", "unit": " Å", "series": [{"name": "Rg", "x": t_ns, "y": rg}]})

    hb = res.get("hbonds") or []
    hb_txt = ("Liaisons hydrogène ligand–protéine présentes dans au moins 10 % des images : " + " ; ".join(hb)
              if hb else "Aucune liaison hydrogène ligand–protéine au-dessus du seuil d'occupation.")

    rows = [("Durée de production", "%g ns" % params.get("production_ns", 0)),
            ("Pas d'intégration", "%g fs" % params.get("timestep_fs", 0)),
            ("Température", "%g K" % params.get("temperature", 0)),
            ("Champ de forces", str(params.get("protein_ff", ""))),
            ("Modèle d'eau", str(params.get("water_model", ""))),
            ("Champ de forces du ligand", str(params.get("ligand_ff", "")) or "—"),
            ("Forme de la boîte", str(params.get("box_shape", ""))),
            ("Marge de solvatation", "%g nm" % params.get("box_padding", 0)),
            ("Force ionique", "%g mol/L" % params.get("ion_concentration", 0)),
            ("Graine aléatoire", str(params.get("seed", "")))]
    table = "".join("<tr><td>%s</td><td>%s</td></tr>" % (_html.escape(a), _html.escape(b)) for a, b in rows)

    method = (
        "Écart quadratique : chaque image est superposée sur la première en ajustant le squelette de la "
        "protéine. Le ligand n'est PAS réajusté ensuite : la valeur indiquée répond donc à « le ligand "
        "a-t-il bougé dans la poche », et non à « sa forme a-t-elle changé ». Contacts : atomes lourds de la "
        "protéine à moins de 4,0 Å d'un atome lourd du ligand. RMSF : fluctuation de chaque Cα autour de sa "
        "position moyenne, sur toute la production. Les liaisons hydrogène sont détectées par le critère de "
        "Baker–Hubbard, avec un seuil d'occupation de 10 % des images.")

    data = json.dumps({"charts": charts}, ensure_ascii=False)
    sub = ("%s · %s / %s · %s" % (res.get("system_note", ""), params.get("protein_ff", ""),
                                  params.get("water_model", ""), res.get("generated", "")))
    doc = (
        "<!DOCTYPE html><html lang='fr'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        "<title>Rapport de dynamique moléculaire</title><style>%s</style></head><body>"
        "<h1>Rapport de dynamique moléculaire</h1><div class='sub'>%s</div>"
        "<div class='cards'>%s</div><div class='note'>%s</div>"
        "<h2>Courbes <span class='note'>(survoler pour lire les valeurs image par image)</span></h2>"
        "<div class='grid' id='charts'></div>"
        "<h2>Réglages</h2><table>%s</table>"
        "<h2>Méthode</h2><div class='note'>%s</div>"
        "<script id='data' type='application/json'>%s</script><script>%s</script></body></html>"
        % (CSS, _html.escape(sub), "".join(cards), _html.escape(hb_txt), table, _html.escape(method), data, JS))
    Path(out_path).write_text(doc, encoding="utf-8")
    return str(out_path)
