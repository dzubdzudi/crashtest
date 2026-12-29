# -*- coding: utf-8 -*-
"""Rapport final d'une dynamique moléculaire : une page HTML autonome, EN ANGLAIS.

POURQUOI UNE PAGE, ET POURQUOI EN ANGLAIS. Ce fichier est ce qu'on envoie à un collègue, ce qu'on
joint à un rapport d'avancement, ce qu'on rouvre six mois plus tard. Il ne doit donc dépendre de
rien : ni d'Internet, ni d'une bibliothèque de graphiques, ni de Lilian lui-même. Les données sont
écrites dedans, les courbes sont tracées par quelques lignes de script qui ne sortent pas du
fichier, et la page s'ouvre dans n'importe quel navigateur, hors ligne.

Elle est en anglais sans possibilité de choisir : c'est un document qui circule, et il circule entre
gens qui ne lisent pas tous le français. L'interface de Lilian, elle, reste dans la langue choisie.

CE QUE LA PAGE DIT, ET CE QU'ELLE NE DIT PAS. Chaque chiffre est accompagné de ce qui permet de le
lire : combien d'images, sur quelle durée, avec quel seuil. Le MM-GBSA porte sa réserve d'entropie à
côté du nombre, et non dans une note de bas de page : donner un ΔG sans dire qu'il n'en est pas un
serait la seule faute vraiment grave que cette page puisse commettre.
"""
import html
import json
from typing import Dict, Optional

#: Le gabarit. Le corps est volontairement court : des cartes, des courbes, un tableau, une méthode.
GABARIT = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#fff;--fg:#1d1d1f;--mut:#667;--card:#f4f5f7;--line:#cfd3da;
      --c1:#1f77b4;--c2:#d62728;--c3:#2ca02c;--c4:#9467bd;--c5:#e08a00}
@media (prefers-color-scheme:dark){:root{--bg:#15171b;--fg:#e8e9eb;--mut:#9aa1ab;--card:#1e2126;
      --line:#3a3f48;--c1:#5aa9e6;--c2:#ff7a7a;--c3:#5fd070;--c4:#b99aff;--c5:#ffb347}}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:var(--bg);color:var(--fg);
     font:15px/1.5 "Segoe UI",system-ui,sans-serif;max-width:1300px}
h1{margin:0 0 4px;font-size:22px}h2{font-size:16px;margin:28px 0 8px}
.sub{color:var(--mut);margin-bottom:16px;word-break:break-word}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.card{background:var(--card);border-radius:10px;padding:12px 14px}
.card .k{color:var(--mut);font-size:12px}.card .v{font-size:21px;font-weight:600}
.card .s{color:var(--mut);font-size:12px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(430px,1fr));gap:14px}
.chart{background:var(--card);border-radius:10px;padding:10px}
.chart h3{margin:0 0 2px;font-size:14px}
.leg{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--mut);margin:2px 0 4px}
.leg i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}
.tip{position:absolute;pointer-events:none;background:var(--bg);border:1px solid var(--line);
     border-radius:6px;padding:4px 8px;font-size:12px;white-space:nowrap;display:none;z-index:2}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{text-align:right;padding:5px 8px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
.note{color:var(--mut);font-size:13px;margin-top:6px}
.warn{color:#b35c00;font-size:13px;margin-top:6px}
svg text{fill:var(--mut);font-size:11px}
</style></head><body>
<h1>__TITLE__</h1><div class="sub">__SUB__</div>
<div class="cards" id="cards"></div>
<div class="note" id="hb"></div>
<div class="warn" id="warn"></div>
<h2>Curves <span class="note">(hover a curve to read the values frame by frame)</span></h2>
<div class="grid" id="charts"></div>
<h2>Settings that produced this run</h2><div id="params"></div>
<h2>Method</h2><div class="note" id="method"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const $=i=>document.getElementById(i);
const f=(v,n)=>(v===null||v===undefined||isNaN(v))?'\\u2014':Number(v).toFixed(n===undefined?2:n);
const COL=['var(--c1)','var(--c2)','var(--c3)','var(--c4)','var(--c5)'];
function ticks(lo,hi,n){const span=(hi-lo)||1,raw=span/n,p=Math.pow(10,Math.floor(Math.log10(raw))),
 q=raw/p,step=(q<1.5?1:q<3?2:q<7?5:10)*p,out=[];
 for(let v=Math.ceil(lo/step-1e-9)*step;v<=hi+step*1e-6;v+=step)out.push(+v.toFixed(10));return out;}
function draw(box,cfg){
 box.innerHTML='<h3>'+cfg.title+'</h3><div class="leg">'+cfg.series.map((s,i)=>
  '<span><i style="background:'+COL[i%COL.length]+'"></i>'+s.name+'</span>').join('')+'</div>';
 const W=Math.max(300,box.clientWidth-20),H=230,m={l:52,r:10,t:8,b:32};
 let xs=[],ys=[];
 cfg.series.forEach(s=>{s.x.forEach(v=>{if(v!==null)xs.push(v)});
                        s.y.forEach(v=>{if(v!==null)ys.push(v)})});
 if(!xs.length||!ys.length){box.innerHTML+='<div class="note">No data.</div>';return;}
 let x0=Math.min.apply(null,xs),x1=Math.max.apply(null,xs);
 let y0=cfg.signed?Math.min.apply(null,ys):Math.min(0,Math.min.apply(null,ys));
 let y1=Math.max.apply(null,ys);
 if(x1===x0)x1=x0+1; y1+=((y1-y0)*0.06)||1;
 const sx=x=>m.l+(x-x0)/(x1-x0)*(W-m.l-m.r),sy=y=>H-m.b-(y-y0)/(y1-y0)*(H-m.t-m.b);
 let g='';
 ticks(y0,y1,5).forEach(v=>{g+='<line x1="'+m.l+'" x2="'+(W-m.r)+'" y1="'+sy(v)+'" y2="'+sy(v)+
  '" style="stroke:var(--line);stroke-width:.6"/><text x="'+(m.l-5)+'" y="'+(sy(v)+4)+
  '" text-anchor="end">'+(+v.toPrecision(4))+'</text>';});
 ticks(x0,x1,7).forEach(v=>{g+='<text x="'+sx(v)+'" y="'+(H-m.b+15)+'" text-anchor="middle">'+
  (+v.toPrecision(4))+'</text>';});
 g+='<text x="'+((W+m.l)/2)+'" y="'+(H-3)+'" text-anchor="middle">'+cfg.xlabel+'</text>';
 g+='<text transform="translate(12,'+(H/2)+') rotate(-90)" text-anchor="middle">'+cfg.ylabel+'</text>';
 cfg.series.forEach((s,i)=>{const pts=[];
  s.x.forEach((x,k)=>{if(s.y[k]!==null)pts.push(sx(x).toFixed(1)+','+sy(s.y[k]).toFixed(1));});
  g+='<polyline fill="none" points="'+pts.join(' ')+'" style="stroke:'+COL[i%COL.length]+
     ';stroke-width:1.5"/>';});
 g+='<line id="cur" y1="'+m.t+'" y2="'+(H-m.b)+'" style="stroke:var(--mut);stroke-width:.8;display:none"/>';
 cfg.series.forEach((s,i)=>{g+='<circle r="3.5" style="fill:'+COL[i%COL.length]+';display:none"/>';});
 const wrap=document.createElement('div');wrap.style.position='relative';
 wrap.innerHTML='<svg width="100%" viewBox="0 0 '+W+' '+H+'">'+g+'</svg><div class="tip"></div>';
 box.appendChild(wrap);
 const svg=wrap.querySelector('svg'),tip=wrap.querySelector('.tip'),
       cur=svg.querySelector('#cur'),dots=svg.querySelectorAll('circle');
 function hide(){tip.style.display='none';cur.style.display='none';
                 dots.forEach(d=>{d.style.display='none'});}
 svg.addEventListener('mousemove',e=>{
  const r=svg.getBoundingClientRect(),px=(e.clientX-r.left)*W/r.width;
  if(px<m.l||px>W-m.r){hide();return;}
  const xv=x0+(px-m.l)/(W-m.l-m.r)*(x1-x0);const lines=[];let xs0=null,b0=0;
  cfg.series.forEach((s,i)=>{let b=0,bd=1e300;
   s.x.forEach((x,k)=>{const d=Math.abs(x-xv);if(d<bd){bd=d;b=k}});
   if(i===0){xs0=s.x[b];b0=b;}
   const y=s.y[b];
   lines.push('<span style="color:'+COL[i%COL.length]+'">\\u25a0</span> '+s.name+' : '+
              f(y,cfg.yd===undefined?2:cfg.yd)+(cfg.unit||''));
   if(y!==null){dots[i].setAttribute('cx',sx(s.x[b]));dots[i].setAttribute('cy',sy(y));
                dots[i].style.display='';}});
  cur.setAttribute('x1',sx(xs0));cur.setAttribute('x2',sx(xs0));cur.style.display='';
  tip.innerHTML='<b>'+cfg.xname+' '+f(xs0,cfg.xd===undefined?3:cfg.xd)+
                (cfg.frames?' \\u00b7 frame '+(b0+1):'')+'</b><br>'+lines.join('<br>');
  tip.style.display='block';
  let tx=(px/W*r.width)+12;if(tx>r.width-200)tx-=220;tip.style.left=tx+'px';tip.style.top='10px';});
 svg.addEventListener('mouseleave',hide);
}
function render(){
 $('cards').innerHTML=D.cards.map(c=>'<div class="card"><div class="k">'+c[0]+
  '</div><div class="v">'+c[1]+'</div><div class="s">'+c[2]+'</div></div>').join('');
 $('hb').textContent=D.hbonds_text||'';
 $('warn').textContent=D.warning||'';
 const ch=$('charts');ch.innerHTML='';
 D.charts.forEach(cfg=>{const b=document.createElement('div');b.className='chart';
                        ch.appendChild(b);draw(b,cfg);});
 let tb='<table><tr><th>Setting</th><th>Value</th></tr>';
 D.params.forEach(p=>{tb+='<tr><td>'+p[0]+'</td><td>'+p[1]+'</td></tr>';});
 $('params').innerHTML=tb+'</table>';
 $('method').textContent=D.method;
}
let rz;window.addEventListener('resize',()=>{clearTimeout(rz);rz=setTimeout(render,200);});
render();
</script></body></html>
"""


def _nm_to_a(serie):
    """Les RMSD sont calculés en nanomètres et se lisent en ångströms."""
    return [None if v is None else float(v) * 10.0 for v in (serie or [])]


def _stat(serie):
    vals = [float(v) for v in (serie or []) if v is not None]
    if not vals:
        return None
    n = len(vals)
    moy = sum(vals) / n
    ec = (sum((v - moy) ** 2 for v in vals) / (n - 1)) ** 0.5 if n > 1 else 0.0
    moitie = vals[n // 2:]
    return {"mean": moy, "sd": ec, "max": max(vals), "min": min(vals), "final": vals[-1],
            "mean_2nd_half": sum(moitie) / len(moitie) if moitie else moy}


def _lire_l_ecart_du_ligand(sl, sc, report):
    """Dit ce qu'un grand écart du ligand signifie, en le confrontant aux contacts.

    POURQUOI CETTE PHRASE EXISTE. Un écart de plusieurs ångströms se lit spontanément comme « le
    ligand est parti », et c'est souvent faux : il peut avoir glissé, pivoté, ou changé d'image
    périodique sans jamais quitter le site. Le rapport donnait les deux chiffres côte à côte — un
    grand écart ET des contacts stables — en laissant le lecteur conclure, alors qu'ils se
    contredisent en apparence et que leur rapprochement est précisément ce qui tranche.
    """
    if not sl or sl.get("max") is None:
        return ""
    bouge = float(sl["max"]) >= 3.0
    recolle = int(report.get("ligand_recolle") or 0)
    bouts = []
    if recolle:
        bouts.append("The ligand crossed the periodic box on %d frame(s) and was brought back "
                     "into the image of the protein before the RMSD was measured; without that "
                     "correction its deviation would have been read as a displacement of several "
                     "nanometres." % recolle)
    if bouge and sc and float(sc.get("min", 0.0) or 0.0) > 0.0:
        bouts.append("The ligand moved up to %.1f \u00c5 relative to the site, yet the contact "
                     "count never fell below %d: it slid or rotated INSIDE the site rather than "
                     "leaving it. Read the ligand-fitted curve to tell a change of shape from a "
                     "change of place." % (float(sl["max"]), int(sc["min"])))
    elif bouge:
        bouts.append("The ligand moved up to %.1f \u00c5 relative to the site. Check the contact "
                     "curve: a count that collapses means it left the pocket, a count that holds "
                     "means it slid or rotated inside it." % float(sl["max"]))
    return " ".join(bouts)


def _ms(s, chiffres=2):
    return "\u2014" if not s else "%.*f \u00b1 %.*f" % (chiffres, s["mean"], chiffres, s["sd"])


def construire(report: Dict, reglages: Optional[Dict] = None, titre: str = "") -> Dict:
    """Prépare les données de la page, sans écrire quoi que ce soit.

    Séparé de l'écriture pour être vérifiable : ce qui peut se tromper ici — une conversion en
    ångströms, une statistique, une carte qui annonce une valeur absente — se contrôle sur un
    dictionnaire, pas sur un fichier HTML.
    """
    report = report or {}
    reglages = dict(reglages or {})
    temps_ns = [v / 1000.0 for v in (report.get("time_ps") or [])]
    rmsd_lig_soi = _nm_to_a(report.get("rmsd_ligand_self_nm"))
    rmsd_prot = _nm_to_a(report.get("rmsd_nm"))
    rmsd_lig = _nm_to_a(report.get("rmsd_ligand_nm"))
    rg = _nm_to_a(report.get("rg_nm"))
    rmsf = _nm_to_a(report.get("rmsf_nm"))
    contacts = [float(v) for v in (report.get("contacts") or [])]
    if not temps_ns and rmsd_prot:
        temps_ns = list(range(1, len(rmsd_prot) + 1))
    # L'AXE SE RECONSTRUIT ICI SI LA DURÉE EST CONNUE.
    #
    # Le rapport s'accumule d'une étape à l'autre dans un fichier du dossier de travail, et il
    # survit aux versions : un axe faux calculé par une version antérieure reste en place et
    # continue d'annoncer un dixième de la durée vraie, même une fois le calcul corrigé en amont.
    # La durée produite et le nombre de points sont ici sous la main ; on ne laisse pas l'affichage
    # contredire ce qu'on sait du calcul.
    duree = 0.0
    for source in (reglages, report):
        try:
            duree = float(source.get("production_ns") or 0.0)
        except Exception:
            duree = 0.0
        if duree > 0:
            break
    n_points = len(rmsd_prot or rmsd_lig or contacts or temps_ns)
    if duree > 0 and n_points > 1:
        attendu = [duree * (i + 1) / float(n_points) for i in range(n_points)]
        if not temps_ns or abs(temps_ns[-1] - duree) > 0.05 * duree:
            temps_ns = attendu

    sp, sl, sc = _stat(rmsd_prot), _stat(rmsd_lig), _stat(contacts)
    mg = report.get("mmgbsa") or {}

    cards = []
    # UN RAPPORT QUI OMET DOIT DIRE QU'IL OMET.
    #
    # Sans ligand identifié, trois sections disparaissaient — écart du ligand, contacts, liaisons
    # hydrogène — et la page paraissait seulement incomplète : rien n'indiquait s'il n'y avait pas
    # de ligand, si l'analyse avait échoué, ou si le logiciel était en défaut. On le dit.
    if report.get("ligand_absent"):
        cards.append(["Ligand", "not identified",
                      "no separate molecule found beside the receptor, so ligand RMSD, contacts "
                      "and hydrogen bonds do not apply to this system"])
    # Le NOM du ligand ne mérite pas une vignette : il ne s'y lit rien. « UNK » est le nom que
    # portent la plupart des ligands dans un PDB, il est connu de qui a préparé le système, et il
    # occupait la première place devant les chiffres qu'on vient chercher. Dire qu'il MANQUE, en
    # revanche, explique trois sections absentes — c'est le cas ci-dessus, et il reste.
    if sl:
        cards.append(["Ligand RMSD (protein-fitted)", _ms(sl) + " \u00c5",
                      "max %.2f \u00c5 \u00b7 2nd half %.2f \u00c5" % (sl["max"], sl["mean_2nd_half"])])
    ss = _stat(rmsd_lig_soi)
    if ss:
        cards.append(["Ligand RMSD (ligand-fitted)", _ms(ss) + " \u00c5",
                      "internal shape change \u00b7 max %.2f \u00c5" % ss["max"]])
    if sp:
        cards.append(["Protein RMSD (backbone)", _ms(sp) + " \u00c5",
                      "max %.2f \u00c5" % sp["max"]])
    if sc:
        cards.append(["Ligand\u2013protein contacts", "%.1f \u00b1 %.1f" % (sc["mean"], sc["sd"]),
                      "contact distance %.2f nm" % float(report.get("contact_nm") or 0.0)])
    if mg and mg.get("frames"):
        # L'INCERTITUDE EST CELLE QUE LE CALCUL REND.
        #
        # La carte lisait « sem_kj », une clé que le calcul n'écrit pas : l'incertitude affichée
        # valait donc 0,0 quoi qu'il arrive, ce qui donnait à une moyenne bruitée l'allure d'une
        # valeur sûre. Le calcul rend `dG_sd` (écart-type, en kJ/mol) et le nombre d'images : on
        # en tire l'erreur sur la moyenne.
        sd_kcal = float(mg.get("dG_sd", 0.0) or 0.0) / 4.184
        n_img = max(1, int(mg.get("frames", 0)))
        sem = float(mg.get("sem_kj", 0.0) or 0.0) / 4.184 or sd_kcal / (n_img ** 0.5)
        sous = "mean \u00b1 standard error \u00b7 %d frames \u00b7 spread %.1f kcal/mol" % (n_img, sd_kcal)
        # UN RÉSULTAT PROCHE DE ZÉRO EST MONTRÉ AVEC SES TROIS TERMES.
        #
        # Une différence de trois grandes énergies qui tombe à zéro ne veut pas dire « pas
        # d'affinité » : elle veut presque toujours dire que l'un des trois systèmes n'a pas été
        # construit comme on croit. Affiché seul, ce zéro n'apprend rien ; avec les termes, on voit
        # tout de suite lequel cloche.
        if abs(float(mg.get("dG_kcal", 0.0))) < 0.5 and mg.get("e_complex") is not None:
            sous = ("complex %.1f \u2212 receptor %.1f \u2212 ligand %.1f kJ/mol \u00b7 %d frames"
                    % (mg.get("e_complex", 0.0), mg.get("e_receptor", 0.0),
                       mg.get("e_ligand", 0.0), n_img))
        elif mg.get("contact_min_nm") is not None:
            sous += (" \u00b7 closest protein\u2013ligand approach %.2f nm"
                     % float(mg["contact_min_nm"]))
        # LE VERDICT SUR UN ΔE NUL PASSE AVANT LES TROIS ÉNERGIES.
        #
        # Une différence nulle lue sans explication ressemble à une panne. Le moteur a mesuré la
        # distance protéine–ligand, qui dit laquelle des deux lectures est la bonne : ligand parti
        # (zéro est juste) ou ligand au contact (zéro est faux). C'est cela qu'il faut lire en
        # premier, et non le détail des trois énergies.
        if mg.get("alerte"):
            sous = str(mg["alerte"])
        cards.append(["MM-GBSA \u0394E (no entropy term)",
                      "%.1f \u00b1 %.1f kcal/mol" % (mg.get("dG_kcal", 0.0), sem), sous])
        if mg.get("TdS_kcal") is not None:
            dg = float(mg["dG_kcal"]) - float(mg["TdS_kcal"])
            cards.append(["Binding free energy \u0394G", "%.1f kcal/mol" % dg,
                          "\u0394E minus T\u00b7\u0394S = %.1f \u2212 (%.1f)"
                          % (mg.get("dG_kcal", 0.0), mg.get("TdS_kcal", 0.0))])
    elif mg.get("error"):
        cards.append(["MM-GBSA", "not computed", str(mg.get("error"))[:110]])

    charts = []
    if rmsd_prot or rmsd_lig:
        series = []
        if rmsd_prot:
            series.append({"name": "Protein (backbone)", "x": temps_ns, "y": rmsd_prot})
        if rmsd_lig:
            series.append({"name": "Ligand (protein-fitted)", "x": temps_ns, "y": rmsd_lig})
        charts.append({"title": "RMSD over time", "xlabel": "Time (ns)", "ylabel": "RMSD (\u00c5)",
                       "xname": "t =", "unit": " \u00c5", "frames": True, "series": series,
                       "help": "Each frame is superposed on the first by fitting the protein "
                               "backbone. A plateau means the structure has settled; a steady "
                               "rise means it has not.",
                       "skippable": True})
    if rmsd_lig_soi:
        # LA DÉFORMATION INTERNE DU LIGAND A AUSSI SA FIGURE.
        #
        # Mêlée aux autres elle serait illisible : un ligand se tord de quelques dixièmes
        # d'ångström quand il se déplace de plusieurs. Or c'est elle qui distingue un ligand
        # rigide qui glisse d'un ligand qui change de conformation sans quitter sa place.
        charts.append({"title": "Ligand internal RMSD over time", "xlabel": "Time (ns)",
                       "ylabel": "RMSD (\u00c5)", "xname": "t =", "unit": " \u00c5",
                       "frames": True, "signed": True, "skippable": True,
                       "series": [{"name": "Ligand (ligand-fitted)", "x": temps_ns,
                                   "y": rmsd_lig_soi}],
                       "help": "The ligand superposed on ITSELF, not on the protein. This shows "
                               "only its change of shape: a rigid ligand sliding across the "
                               "pocket stays flat here while the protein-fitted curve rises."})
    if rmsd_prot and rmsd_lig:
        # LE RMSD DE LA PROTÉINE A SA PROPRE FIGURE.
        #
        # Sur les mêmes axes que celui du ligand il s'écrase : le ligand bouge de plusieurs
        # ångströms là où le squelette varie de quelques dixièmes, et la courbe de la protéine
        # devient une ligne plate collée à l'axe — ce qui revient à ne pas l'avoir.
        charts.append({"title": "Protein RMSD over time", "xlabel": "Time (ns)",
                       "ylabel": "RMSD (\u00c5)", "xname": "t =", "unit": " \u00c5", "frames": True,
                       "signed": True, "skippable": True,
                       "help": "The protein backbone alone, on its own scale. Read the plateau: "
                               "its height says how far the fold has settled, its flatness says "
                               "whether it has settled at all.",
                       "series": [{"name": "Protein (backbone)", "x": temps_ns, "y": rmsd_prot}]})
    serie_gb = [float(x) for x in (mg.get("dG_frames_kcal") or [])]
    if serie_gb:
        # Le MM-GBSA n'a pas forcément une valeur par image de trajectoire : on étale sa série sur
        # la même durée plutôt que de supposer une correspondance qui n'existe pas.
        if len(serie_gb) == len(temps_ns):
            xs = temps_ns
        elif len(temps_ns) > 1:
            pas = (temps_ns[-1] - temps_ns[0]) / max(1, len(serie_gb) - 1)
            xs = [temps_ns[0] + i * pas for i in range(len(serie_gb))]
        else:
            xs = list(range(len(serie_gb)))
        charts.append({"title": "MM-GBSA \u0394E per frame", "xlabel": "Time (ns)",
                       "ylabel": "\u0394E (kcal/mol)", "xname": "t =", "unit": " kcal/mol",
                       "frames": True, "signed": True,
                       "help": "Complex minus receptor minus ligand, each in implicit GBn2 "
                               "solvent, frame by frame. Judge the mean by the SPREAD: a value "
                               "that drifts across the trajectory is not converged. There is no "
                               "entropy term unless you asked for one, so this ranks ligands on "
                               "one protein rather than giving an absolute affinity.",
                       "series": [{"name": "\u0394E", "x": xs, "y": serie_gb}]})
    if contacts:
        charts.append({"title": "Ligand\u2013protein contacts", "xlabel": "Time (ns)",
                       "ylabel": "Protein heavy atoms", "xname": "t =", "yd": 0, "frames": True,
                       "help": "Protein heavy atoms within the contact distance of a ligand "
                               "heavy atom. A count that collapses to zero means the ligand "
                               "has left the pocket.",
                       "series": [{"name": "Contacts", "x": temps_ns, "y": contacts}]})
    if rg:
        # « signed » veut dire : garder l'étendue des données au lieu de partir de zéro. Un rayon de
        # giration vaut une quinzaine d'ångströms et ne varie que de quelques dixièmes : tracé
        # depuis zéro, il devient une ligne droite, et c'est précisément sa variation qu'on regarde
        # pour savoir si la protéine se compacte ou se déplie.
        charts.append({"title": "Radius of gyration", "xlabel": "Time (ns)",
                       "ylabel": "Rg (\u00c5)", "xname": "t =", "unit": " \u00c5", "frames": True,
                       "signed": True,
                       "help": "Overall compactness of the protein. A sudden rise means the "
                               "fold is opening up; a slow drift may simply be the box settling.",
                       "series": [{"name": "Rg", "x": temps_ns, "y": rg}]})
    if rmsf:
        residus = [float(r) for r in (report.get("residues") or range(1, len(rmsf) + 1))]
        charts.append({"title": "C\u03b1 RMSF", "xlabel": "Residue", "ylabel": "RMSF (\u00c5)",
                       "xname": "residue", "xd": 0, "unit": " \u00c5",
                       "help": "How much each C-alpha moves around its own mean position. "
                               "Peaks are loops and chain ends; a rigid core stays low.",
                       "series": [{"name": "C\u03b1 RMSF", "x": residus, "y": rmsf}]})

    hb = report.get("hbonds") or []
    seuil = float(report.get("hbond_occupancy") or 0.0)
    if hb:
        noms = [" \u2013 ".join(str(x) for x in h) if isinstance(h, (list, tuple)) else str(h)
                for h in hb]
        hb_txt = ("Ligand\u2013protein hydrogen bonds present in at least %d %% of the frames: %s"
                  % (round(100 * seuil), "; ".join(noms)))
    else:
        hb_txt = "No ligand\u2013protein hydrogen bond above the occupancy threshold."

    ordre = [("task", "Task"), ("protein_ff", "Protein force field"),
             ("water_model", "Water model"), ("ligand_ff", "Ligand force field"),
             ("box_shape", "Box shape"), ("box_padding", "Solvation padding (nm)"),
             ("ion_concentration", "Ionic strength (mol/L)"), ("ph", "Preparation pH"),
             ("temperature", "Temperature (K)"), ("pressure_bar", "Pressure (bar)"),
             ("timestep_fs", "Integration step (fs)"),
             ("hydrogen_mass_repartition", "Hydrogen mass repartitioning"),
             ("nonbonded_cutoff", "Non-bonded cut-off (nm)"),
             ("nvt_ps", "NVT heating (ps)"), ("npt_ps", "NPT equilibration (ps)"),
             ("production_ns", "Production (ns)"), ("seed", "Random seed"),
             ("contact_nm", "Contact distance (nm)"),
             ("hbond_occupancy", "Minimum H-bond occupancy"),
             ("skip_ns", "Discarded start of trajectory (ns)")]
    params = [[lib, str(reglages[cle])] for cle, lib in ordre if cle in reglages]

    method = (
        "Protein RMSD: backbone atoms, each frame superposed on the first frame of the production. "
        "Ligand RMSD: ligand heavy atoms, measured after superposing the protein, so it reports the "
        "movement of the ligand RELATIVE to the site and not the drift of the whole system. "
        "Contacts: protein heavy atoms within %.2f nm of a ligand heavy atom. "
        "RMSF: fluctuation of each C\u03b1 about its mean position over the frames kept. "
        "Values in \u00e5ngstr\u00f6ms, mean \u00b1 standard deviation."
        % float(report.get("contact_nm") or 0.0))
    if mg:
        method += (
            " MM-GBSA: single-trajectory binding enthalpy in implicit solvent (GBn2), computed as "
            "\u27e8E_complex\u27e9 \u2212 \u27e8E_protein\u27e9 \u2212 \u27e8E_ligand\u27e9 on the "
            "same coordinates. It contains NO entropy term \u2014 neither the configurational "
            "entropy of the solute nor the cost of immobilising the ligand \u2014 so it is not a "
            "binding free energy and its absolute value carries no meaning. Use it to RANK ligands "
            "on the same protein and the same protocol.")
    # COMMENT LES LIAISONS HYDROGÈNE SONT DÉTECTÉES : une occupation sans son critère ne se
    # compare à rien, ni d'une étude à l'autre, ni avec la littérature.
    method += (" Hydrogen bonds are detected with the criterion of Baker-Hubbard, kept when "
               "present in at least %d %% of the frames." % round(100 * seuil))

    avert = report.get("skip_warning") or ""
    verdict = _lire_l_ecart_du_ligand(sl, sc, report)
    if verdict:
        avert = (avert + "  " + verdict).strip()
    if report.get("analysis_error"):
        avert = (avert + " " if avert else "") + str(report["analysis_error"])

    return {"title": titre or "Molecular dynamics report",
            "cards": cards, "charts": charts, "params": params,
            "hbonds_text": hb_txt, "warning": avert, "method": method,
            "frames": int(report.get("frames") or 0)}


def ecrire(chemin, report: Dict, reglages: Optional[Dict] = None, sous_titre: str = "",
           titre: str = "") -> str:
    """Écrit la page et rend son chemin."""
    donnees = construire(report, reglages, titre)
    page = (GABARIT
            .replace("__TITLE__", html.escape(donnees["title"]))
            .replace("__SUB__", html.escape(sous_titre))
            .replace("__DATA__", json.dumps(donnees, ensure_ascii=False)))
    with open(chemin, "w", encoding="utf-8") as f:
        f.write(page)
    return str(chemin)
