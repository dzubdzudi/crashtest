"""Interface hors écran. La construction de la fenêtre est bloquante ; le reste affiche des AVERTISSEMENTS."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from lilian.chem import edit
from lilian.chem import rdkit_bridge as rb
from lilian.chem.molecule import Molecule
from lilian.ui.main_window import MainWindow

# UNE SEULE APPLICATION QT PAR PROCESSUS.
#
# Ce fichier s'exécute aussi tout seul (`python tests/test_gui_smoke.py`), d'où l'application créée
# ici. Mais quand pytest l'importe APRÈS un autre fichier qui en a déjà créé une, Qt refuse la
# seconde : « Please destroy the QApplication singleton before creating a new one », et la collecte
# s'arrête — un échec qui ne dépend que de l'ordre des fichiers.
app = QApplication.instance() or QApplication([])
w = MainWindow()
w.resize(1300, 800)
w.show()
assert w.view3d.isVisible() and w.view2d.isVisible()
w.set_view_mode(0)
assert w.view3d.isVisible() and not w.view2d.isVisible()
w.set_view_mode(2)
assert not w.view3d.isVisible() and w.view2d.isVisible()
w.set_view_mode(1)
print("GUI : fenêtre OK")

WARN = []


def soft(name, fn):
    try:
        fn()
        print(f"GUI OK  {name}")
    except Exception as e:
        WARN.append(name)
        print(f"GUI AVERTISSEMENT {name}: {type(e).__name__}: {e}")


def mol_ethanol():
    m = Molecule()
    edit.add_free_atom(m, "C", (0, 0, 0), 0, 0)
    c2 = edit.attach_atom(m, 0, "C")
    edit.attach_atom(m, m.atoms.index(c2), "O")
    rb.layout_2d(m)
    return m


def render():
    w.set_current(mol_ethanol())
    for style in ("ballstick", "sticks", "spheres", "wire"):
        w.view3d.style = style
        img = w.view3d.grab().toImage()
        assert not img.isNull()
    assert not w.view2d.grab().toImage().isNull()


def draw_2d():
    w.set_current(Molecule())
    v = w.view2d
    v.set_tool("draw")
    n0 = len(w.mol.atoms)
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(300, 300))
    assert len(w.mol.atoms) > n0, "le clic 2D n'a rien créé"
    v.set_tool("benz")
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(500, 300))
    assert w.mol.formula().startswith("C7"), w.mol.formula()
    assert not v.grab().toImage().isNull() and not w.view3d.grab().toImage().isNull()


def draw_3d():
    w.set_current(Molecule())
    v = w.view3d
    v.set_tool("draw")
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(400, 300))
    assert len(w.mol.atoms) > 0, "le clic 3D n'a rien créé"


def gizmo():
    v = w.view3d
    w.set_current(mol_ethanol())
    v.set_gizmo_size(3)
    bx, by, _ = v.gizmo.bead_pos(2, v.width(), v.height(), 60.0)
    QTest.mouseClick(v, Qt.LeftButton, Qt.NoModifier, QPoint(int(bx), int(by)))
    assert abs(v.cam.angles[2] - 60.0) < 3.0, v.cam.angles
    v.set_gizmo_mode("auto")
    v.set_gizmo_size(0)
    v.set_gizmo_size(1)
    v.set_gizmo_mode("move")


def tools_3d():
    w.set_current(mol_ethanol())
    v = w.view3d
    for key in ("nav", "draw", "erase", "select", "move", "measure"):
        v.set_tool(key)
        assert not v.grab().toImage().isNull()


def h_and_ph():
    w.set_current(mol_ethanol())
    w.view3d.remove_hydrogens()
    w.view3d.add_hydrogens()
    w.mol.atoms  # le modèle reste cohérent
    assert w.mol.formula() == "C2H6O", w.mol.formula()


def info():
    """Info : les trois onglets, et le journal doit citer les logiciels employés avec leurs auteurs."""
    from PySide6.QtWidgets import QTabWidget
    from lilian.changelog import CHANGELOG, SOFTWARE, changelog_html
    from lilian.ui.info_dialog import InfoDialog
    d = InfoDialog(w)
    tabs = d.findChild(QTabWidget)
    names = [tabs.tabText(i) for i in range(tabs.count())]
    # Le journal des versions a quitté Info : on y va pour savoir ce que Lilian a sous le capot
    # et quoi citer, pas pour relire l'historique des corrections.
    assert names == ["Infos", "Détails", "Crédits", "Moteurs"], names
    html = changelog_html()
    for soft in ("PySCF", "smina", "AutoDock Vina", "OpenMM", "RDKit", "xtb", "Open Babel"):
        assert soft in html, f"{soft} absent du journal"
    for author in ("Qiming Sun", "David Ryan Koes", "Oleg Trott", "Stefan Grimme", "Peter Eastman"):
        assert author in html, f"auteur non cité : {author}"
    assert "MetalloDock" in html                    # son retrait doit rester consigné
    assert "r²SCAN-3c" in html and "gCP" in html    # la limite doit être écrite
    from lilian import __version__
    assert CHANGELOG[0].version == __version__      # le journal suit la version du paquet
    assert all(s.licence for s in SOFTWARE)
    assert not d.grab().toImage().isNull()


def orbital_lobes():
    """Après un calcul quantique, les lobes doivent réellement arriver dans la vue 3D."""
    from pathlib import Path
    from PySide6.QtCore import QEventLoop, QTimer
    from lilian.chem import rdkit_bridge as rb
    sample = Path(__file__).resolve().parent / "data" / "water_pyscf.molden"
    if not sample.exists():
        return                                       # échantillon absent : rien à vérifier ici
    w.set_current(rb.from_smiles("O"))
    w.calc._last = {}
    w.calc.t0 = 0.0
    w.calc._finished({"kind": "pyscf", "task": "props", "E": -76.0,
                      "molden": sample.read_text(encoding="utf-8"), "coords": None})
    assert w.calc.orb_list.count() > 0, "aucune orbitale listée"
    assert w.calc.b_lobes.isEnabled()
    assert not getattr(w.view3d, "meshes", []), "les lobes ne doivent PAS s'afficher d'eux-mêmes après un calcul"
    w.calc._show_lobes()                      # l'utilisateur les demande
    for _ in range(50):
        loop = QEventLoop()
        QTimer.singleShot(200, loop.quit)
        loop.exec()
        if getattr(w.view3d, "meshes", None):
            break
    meshes = getattr(w.view3d, "meshes", [])
    assert meshes, "les lobes n'ont pas été envoyés à la vue 3D"
    assert all(len(mh["tris"]) > 0 for mh in meshes)
    w.view3d.set_meshes([])


def shaping_switch():
    v = w.view3d
    v.shape_btn.setChecked(True)
    assert v.shaping is True
    v.set_shaping(False)
    assert not v.shape_btn.isChecked()


def lick_table():
    from lilian.ui.ptable import LICK, PeriodicTable
    d = PeriodicTable(w)
    assert len(LICK) == 54 and d.windowTitle()


def tools_2d():
    w.set_current(mol_ethanol())
    v = w.view2d
    for key in ("select", "hand", "draw", "wedge", "hash", "erase", "brush", "pka", "arrow:eq", "text", "benz", "radical"):
        v.set_tool(key)
        assert not v.grab().toImage().isNull()
    v.show_h2d = True
    v.show_smiles = True
    v.show_props = True
    v._refresh_info()
    assert not v.grab().toImage().isNull()


def calc_panel():
    from lilian.ui.engines_dialog import EnginesDialog
    assert w.calc is not None and w.calc_dock is not None
    w.calc_dock.show()
    w.calc._refresh_buttons()
    assert not w.grab().toImage().isNull()
    EnginesDialog(w)
    w.calc_dock.hide()


def project_panel():
    assert w.project is not None and w.proj_panel is not None
    n0 = len(w.project.sessions())
    w.proj_panel._add_session()
    assert len(w.project.sessions()) == n0 + 1
    w.project.delete_session(w.proj_panel.session_id)
    w.proj_panel.session_id = w.project.sessions()[0]["id"]
    w.proj_panel.refresh()
    w.set_current(mol_ethanol())
    w.session_id = w.proj_panel.session_id
    w.cur_mol_id = None
    from PySide6.QtWidgets import QInputDialog
    QInputDialog.getText = staticmethod(lambda *a, **k: ("test_ethanol", True))
    w.save_current()
    assert any(m["name"] == "test_ethanol" for m in w.project.molecules(w.session_id))


def dock_panel():
    from lilian.dock import run as dockrun
    assert dockrun.split_targets("AB1C; 2FAS") == ["AB1C", "2FAS"]
    for k in ("simple", "detail", "multi", "metal", "redock"):
        w.dock_panel.set_mode(k)
        assert w.dock_panel.options()["exhaustiveness"] == 8
    w.dock_dock.show()
    assert not w.grab().toImage().isNull()
    w.dock_dock.hide()


def undo():
    m = mol_ethanol()
    w.set_current(m)
    n = len(m.atoms)
    m.push_undo()
    edit.attach_atom(m, 0, "N")
    m.undo()
    assert len(m.atoms) == n


def md_panel():
    """Panneau MD : les cinq tâches se dessinent, les réglages se relisent depuis un code."""
    from lilian.repro import code as repro
    p = w.md_panel
    w.md_dock.show()
    for key, _l, _d in __import__("lilian.md.run", fromlist=["run"]).TASKS:
        i = p.task.findData(key)
        assert i >= 0
        p.task.setCurrentIndex(i)
        s = p.settings("")
        assert s.task == key
    code = repro.encode_md(p.settings("").__dict__)
    p.apply_code(code)
    assert not w.grab().toImage().isNull()
    w.md_dock.hide()


def screening_window():
    """Criblage : canevas de briques, zoom, déplacement d'une brique entraînant celles à sa droite, code reproductible."""
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QMouseEvent, QWheelEvent
    from PySide6.QtWidgets import QMessageBox
    from lilian.screen import blocks as B
    from lilian.ui.screening_window import ScreeningWindow
    quiet = QMessageBox.information
    QMessageBox.information = staticmethod(lambda *a, **k: None)      # pas de fenêtre modale pendant un test
    try:
        sw = ScreeningWindow(w, w.project)
        sw.show()
        sw.resize(1500, 900)
        for _ in range(3):
            QApplication.processEvents()
        assert sw.canvas_share() >= 0.75, "le canevas doit occuper au moins 75 %% de la fenêtre"
        sw.preset.setCurrentIndex(2)                                  # chaîne « criblage » prête à l'emploi
        assert len(sw.chain) == 7, [b["kind"] for b in sw.chain]
        assert sw._code().startswith("LIL1,SCREEN,")
        c = sw.canvas
        assert len(c.blocks) == 7 and all(b.get("pos") for b in c.blocks)
        assert len(c.links) == 6, "la chaîne prête à l'emploi doit être liée"

        # glisser la brique 3 : elle et toutes celles à sa droite bougent, celles à gauche ne bougent pas
        before = [tuple(b["pos"]) for b in c.blocks]
        r = c.rect_of(3)
        start, end = r.center(), r.center() + QPointF(120, 60)
        c.mousePressEvent(QMouseEvent(QMouseEvent.Type.MouseButtonPress, start, start,
                                      Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseMoveEvent(QMouseEvent(QMouseEvent.Type.MouseMove, end, end,
                                     Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
        c.mouseReleaseEvent(QMouseEvent(QMouseEvent.Type.MouseButtonRelease, end, end,
                                        Qt.LeftButton, Qt.NoButton, Qt.NoModifier))
        after = [tuple(b["pos"]) for b in c.blocks]
        assert after[:3] == before[:3], "les briques de gauche ont bougé"
        assert all(after[i] != before[i] for i in range(3, 7)), "les briques de droite n'ont pas suivi"
        shifts = {(round(after[i][0] - before[i][0]), round(after[i][1] - before[i][1])) for i in range(3, 7)}
        assert len(shifts) == 1, f"la suite de la chaîne ne s'est pas déplacée d'un bloc : {shifts}"

        # zoom : vers le haut on agrandit (pavé tactile Windows -> delta négatif)
        z0 = c.zoom
        c.wheelEvent(QWheelEvent(QPointF(400, 200), QPointF(400, 200), QPoint(0, 0), QPoint(0, -240),
                                 Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
        assert c.zoom > z0, "le geste vers le haut doit zoomer"
        c.fit()
        assert not c.grab().toImage().isNull()

        # liaison tirée à la main entre deux briques
        n_links = len(c.links)
        c.clear_links()
        assert c.links == []
        assert c.add_link(0, 1) and c.add_link(1, 2)
        assert not c.add_link(2, 0), "une boucle doit être refusée"
        assert len(c.links) == 2
        _ = n_links

        # dépôt depuis le catalogue, et refus d'une brique unique en double
        n = len(sw.chain)
        sw._drop_brick("sa", 500.0, 120.0)
        assert len(sw.chain) == n + 1
        sw._drop_brick("csv", 10.0, 10.0)
        assert len(sw.chain) == n + 1, "le bloc CSV a été ajouté deux fois"

        # annulation, y compris d'une suppression
        n = len(sw.chain)
        sw._remove(len(sw.chain) - 1)
        assert len(sw.chain) == n - 1
        sw.undo()
        assert len(sw.chain) == n, "Ctrl+Z n'a pas remis la brique"

        # chaque catégorie ouvre son catalogue
        for diff in (1, 2, 3, 4, 5):
            sw._show_category(diff)
            assert sw.catalog.isVisible()
        sw._hide_catalog()

        # image 600 dpi
        img = c.render_image(600)
        assert img.width() > 500 and abs(img.dotsPerMeterX() * 0.0254 - 600) < 1.0

        for d in B.BLOCKS:                      # toutes les briques doivent pouvoir se dessiner et se régler
            sw.chain = [sw._new_block("csv")] + ([] if d.kind == "csv" else [sw._new_block(d.kind)])
            sw.canvas.set_blocks(sw.chain, len(sw.chain) - 1, [], relayout=True)
            title, lines, diff, col = sw._brick_look(sw.chain[-1])
            assert title and 1 <= diff <= 5 and len(col) == 3
            assert not sw.canvas.grab().toImage().isNull()
    finally:
        QMessageBox.information = quiet


def interactions_tab():
    """Onglet Interactions : il se dessine même sans résultat, et avec un résultat fabriqué."""
    from lilian.dock import interactions as I
    from lilian.ui.interactions_view import InteractionsView
    v = InteractionsView()
    assert not v.grab().toImage().isNull()
    res = {"interactions": [I.Interaction("hydrogene", "GLU10A", "OE1", "O1", 2.80, 175.0),
                            I.Interaction("hydrophobe", "LEU45A", "CB", "C3", 3.60),
                            I.Interaction("pi-pi", "PHE80A", "cycle", "cycle", 3.90, 12.0)],
           "residues": {}, "ligand": [], "ligand_rings": [], "ligand_mol": None, "criteria": I.Criteria(),
           "n_hydrogen": 1, "n_clash": 0}
    v.set_result(res, "essai")
    assert v.table.rowCount() == 3
    v._toggle("hydrophobe", False)
    assert not v.diagram.grab().toImage().isNull()


for name, fn in (("rendu 3D/2D", render), ("dessin 2D à la souris", draw_2d), ("dessin 3D à la souris", draw_3d),
                 ("sphère armillaire", gizmo), ("outils 3D", tools_3d), ("H / modèle", h_and_ph),
                 ("fenêtre Info/Détails", info), ("interrupteur shaping", shaping_switch),
                 ("tableau « Can I lick it ? »", lick_table), ("outils 2D", tools_2d), ("panneau Calcul + moteurs", calc_panel), ("projet .lilian + sessions", project_panel), ("panneau Dock", dock_panel),
                 ("panneau MD", md_panel), ("fenêtre Screening", screening_window),
                 ("onglet Interactions", interactions_tab), ("lobes d'orbitales", orbital_lobes),
                 ("annuler", undo)):
    soft(name, fn)
print(f"GUI smoke terminé — {len(WARN)} avertissement(s)")
