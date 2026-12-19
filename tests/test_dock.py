"""Tests de la logique pure du docking (sans réseau, sans Vina) : le script « worker » est exécuté comme module."""
import ast
import unittest

from lilian.dock import run as dockrun
from lilian.dock.worker_src import WORKER
from lilian.repro import code as repro


def _pdb_line(rec, serial, name, resn, ch, resi, x, y, z, el):
    return f"{rec:<6}{serial:5d} {name:<4} {resn:>3} {ch}{resi:4d}    {x:8.3f}{y:8.3f}{z:8.3f}  1.00  0.00          {el:>2}"


PDB = "\n".join([_pdb_line("ATOM", 1, "N", "GLY", "A", 1, 0, 0, 0, "N"), _pdb_line("ATOM", 2, "CA", "GLY", "A", 1, 1.4, 0, 0, "C"),
                 *[_pdb_line("HETATM", 10 + i, f"C{i}", "STI", "A", 501, 10 + i, 10, 10, "C") for i in range(8)],
                 _pdb_line("HETATM", 30, "O", "HOH", "A", 601, 3, 3, 3, "O"),
                 _pdb_line("HETATM", 31, "ZN", "ZN", "A", 602, 5, 5, 5, "ZN"),
                 _pdb_line("HETATM", 32, "S", "SO4", "A", 603, 7, 7, 7, "S")])


class DockTests(unittest.TestCase):
    def setUp(self):
        self.ns = {"__name__": "dockworker"}
        exec(WORKER, self.ns)
        self.atoms = self.ns["parse_pdb"](PDB)

    def test_worker_syntax(self):
        ast.parse(WORKER)

    def test_ligand_and_box(self):
        key, g = self.ns["choose_ligand"](self.atoms)
        self.assertEqual(key, ("STI", "A", "501"))                     # ni eau, ni SO4, ni zinc
        c = self.ns["centroid"](g)
        self.assertAlmostEqual(c[0], 13.5, places=2)
        self.assertEqual(self.ns["choose_ligand"](self.atoms, "ZN")[0][0], "ZN")

    def test_receptor_options(self):
        key, _ = self.ns["choose_ligand"](self.atoms)
        txt, metals, kept = self.ns["receptor_text"](self.atoms, {"keep_water": False, "metals": ["ZN"]}, key, set())
        self.assertNotIn("STI", txt)
        self.assertNotIn("HOH", txt)
        self.assertEqual(len(metals), 1)
        self.assertEqual(kept["metals"], 1)
        self.assertEqual(kept["water"], 0)
        txt2, m2, k2 = self.ns["receptor_text"](self.atoms, {"keep_water": True, "metals": []}, key, set())
        self.assertIn("HOH", txt2)
        self.assertEqual(m2, [])
        self.assertGreater(k2["water"], 0)

    def test_dropped_residues_are_counted(self):
        """Ce qu'on retire de la structure est compté : rien n'est jeté en silence."""
        key, _ = self.ns["choose_ligand"](self.atoms)
        txt, _m, kept = self.ns["receptor_text"](self.atoms, {"drop_residues": ["SO4"]}, key, set())
        self.assertNotIn("SO4", txt)
        self.assertGreaterEqual(kept["dropped_asked"], 1)
        self.assertIn("SO4", kept["dropped_names"])

    def test_cofactors_kept_only_on_request(self):
        key, _ = self.ns["choose_ligand"](self.atoms)
        _t1, _m1, k1 = self.ns["receptor_text"](self.atoms, {}, key, set())
        _t2, _m2, k2 = self.ns["receptor_text"](self.atoms, {"keep_cofactors": True}, key, set())
        self.assertEqual(k1["cofactors"], 0)
        self.assertGreaterEqual(k2["cofactors"], k1["cofactors"])

    def test_vina_output(self):
        r = self.ns["parse_vina"]("REMARK VINA RESULT:   -9.1      0.000      0.000\nREMARK VINA RESULT:   -8.4      1.852      3.201")
        self.assertEqual([x["score"] for x in r], [-9.1, -8.4])

    def test_targets_and_codes(self):
        self.assertEqual(dockrun.split_targets("AB1C; 2FAS; E1FS"), ["AB1C", "2FAS", "E1FS"])
        self.assertEqual(dockrun.split_targets("1IEP"), ["1IEP"])
        o = {"exhaustiveness": 16, "n_poses": 9, "box": 20.0, "seed": 42, "ph": 7.4, "scoring": "vina", "energy_range": 3,
             "metals": ["ZN"], "chains": ["A"], "keep_water": True, "ligand_resn": "STI", "center": [1.0, 2.0, 3.0]}
        c = repro.encode_dock({"mode": "metal", "targets": ["1IEP", "2FAS"], "options": o, "xyz": "abcd1234"})
        q = repro.decode(c)
        self.assertEqual((q["mode"], q["targets"], q["xyz"]), ("metal", ["1IEP", "2FAS"], "abcd1234"))
        self.assertEqual((q["dock_options"]["seed"], q["dock_options"]["metals"], q["dock_options"]["center"]), (42, ["ZN"], [1.0, 2.0, 3.0]))

    def test_smina_metal_code_roundtrip(self):
        """Un dock métalloprotéine (smina) se relit avec son moteur, ses options de structure et son terme métal."""
        o = {"exhaustiveness": 8, "n_poses": 9, "box": 22.0, "seed": 7, "ph": 7.0, "scoring": "vinardo",
             "energy_range": 3, "metals": ["ZN", "MG"], "keep_cofactors": True, "rebuild_loops": True,
             "altloc": "B", "drop_residues": ["NAG"], "keep_water": False, "chains": [], "ligand_resn": "",
             "metal_term": True, "metal_weight": -0.6, "metal_offset": -0.8, "metal_width": 0.45}
        c = repro.encode_dock({"mode": "metal_detail", "targets": ["7OYO"], "options": o, "xyz": "ff001122"})
        self.assertTrue(c.startswith("LIL1,SMINA,"), c)
        q = repro.decode(c)
        self.assertEqual(q["mode"], "metal_detail")
        self.assertEqual(q["engine"], "SMINA")
        d = q["dock_options"]
        self.assertTrue(d["keep_cofactors"] and d["rebuild_loops"])
        self.assertEqual((d["altloc"], d["drop_residues"], d["metals"]), ("B", ["NAG"], ["ZN", "MG"]))
        self.assertTrue(d["metal_term"])
        self.assertAlmostEqual(d["metal_weight"], -0.6)
        self.assertAlmostEqual(d["metal_offset"], -0.8)
        self.assertAlmostEqual(d["metal_width"], 0.45)
        self.assertEqual(d["scoring"], "vinardo")

    def test_metal_term_can_be_switched_off(self):
        o = {"exhaustiveness": 8, "n_poses": 9, "box": 20.0, "seed": 1, "ph": 7.4, "scoring": "vina",
             "energy_range": 3, "metals": [], "keep_water": False, "chains": [], "ligand_resn": "",
             "metal_term": False}
        q = repro.decode(repro.encode_dock({"mode": "metal_simple", "targets": ["1A4L"], "options": o, "xyz": ""}))
        self.assertFalse(q["dock_options"]["metal_term"])


class SminaScoring(unittest.TestCase):
    """Fichiers de score smina : les poids de base doivent être ceux de smina, et le terme métal bien formé.

    Les valeurs de référence viennent de « smina --score_only », relevées en exécutant réellement smina.
    """

    def test_vina_weights_are_sminas_own(self):
        from lilian.dock import smina_score as S
        txt = S.scoring_file("vina", None)
        self.assertIn("-0.035579 gauss(o=0,_w=0.5,_c=8)", txt)
        self.assertIn("0.840245 repulsion(o=0,_c=8)", txt)
        self.assertIn("-0.587439 non_dir_h_bond(g=-0.7,_b=0,_c=8)", txt)
        self.assertIn("1.923 num_tors_div", txt)
        self.assertEqual(len(txt.strip().splitlines()), 6)

    def test_vinardo_weights(self):
        from lilian.dock import smina_score as S
        txt = S.scoring_file("vinardo", None)
        self.assertIn("-0.045 gauss(o=0,_w=0.8,_c=8)", txt)
        self.assertIn("-0.6 non_dir_h_bond(g=-0.6,_b=0,_c=8)", txt)

    def test_metal_terms_cover_every_pair(self):
        from lilian.dock import smina_score as S
        txt = S.scoring_file("vina", {"weight": -0.5}, None)
        added = [l for l in txt.splitlines() if "atom_type_gaussian" in l]
        self.assertEqual(len(added), len(S.METAL_TYPES) * len(S.DONOR_TYPES))
        self.assertTrue(all(l.startswith("-0.5 ") for l in added))
        self.assertIn("t1=Zinc,t2=NitrogenXSAcceptor", txt)

    def test_pdb_metal_names_are_translated(self):
        from lilian.dock import smina_score as S
        self.assertEqual(S.smina_types(["ZN"]), ["Zinc", "GenericMetal"])
        self.assertIn("Magnesium", S.smina_types(["MG"]))
        self.assertEqual(S.smina_types(["NI"]), ["GenericMetal"])      # métal non typé par smina
        self.assertEqual(S.smina_types(["ALL"]), S.METAL_TYPES)
        self.assertEqual(S.smina_types(None), S.METAL_TYPES)

    def test_offset_matches_the_requested_distance(self):
        """L'interface demande une distance ; le terme emploie la distance de SURFACE (− 2,9 Å)."""
        from lilian.dock import smina_score as S
        txt = S.scoring_file("vina", {"weight": -0.5, "offset": round(2.05 - 2.9, 3)}, ["ZN"])
        self.assertIn("o=-0.85", txt)
        self.assertIn("2.05 Å", S.describe("vina", {"weight": -0.5, "offset": -0.85}))

    def test_description_states_the_weight_is_lilians_choice(self):
        from lilian.dock import smina_score as S
        d = S.describe("vina", {"weight": -0.5})
        self.assertIn("choix de Lilian", d)
        self.assertIn("pas un paramètre publié", d)


class InteractionTests(unittest.TestCase):
    """Détection géométrique des interactions : critères vérifiés sur des géométries construites à la main."""

    def test_angle_and_normal(self):
        import numpy as np
        from lilian.dock import interactions as I
        self.assertAlmostEqual(I._angle(np.array([1.0, 0, 0]), np.zeros(3), np.array([0, 1.0, 0])), 90.0, places=5)
        pts = np.array([[0.0, 0, 0], [1.0, 0, 0], [0.0, 1.0, 0], [1.0, 1.0, 0]])
        n = I.plane_normal(pts)
        self.assertAlmostEqual(abs(float(n[2])), 1.0, places=5)

    def test_hbond_needs_angle_when_h_present(self):
        import numpy as np
        from lilian.dock import interactions as I
        donor = I.Atom(el="N", name="N", resn="GLY", chain="A", resi="1", xyz=np.array([0.0, 0, 0]))
        donor.donor = True
        acc = I.Atom(el="O", name="O1", resn="LIG", chain="L", resi="1", xyz=np.array([2.9, 0, 0]))
        acc.acceptor = True
        donor.hs = [np.array([1.0, 0.0, 0.0])]                      # H aligné : angle 180°
        found = I.detect([donor], [], [acc], [])
        self.assertTrue(any(i.kind == "hydrogene" and i.angle and i.angle > 170 for i in found))
        donor.hs = [np.array([-1.0, 0.0, 0.0])]                     # H à l'opposé : angle ~0°, pas de liaison
        found = I.detect([donor], [], [acc], [])
        self.assertFalse(any(i.kind == "hydrogene" for i in found))

    def test_hbond_without_hydrogens_is_flagged(self):
        import numpy as np
        from lilian.dock import interactions as I
        donor = I.Atom(el="N", name="N", resn="GLY", chain="A", resi="1", xyz=np.array([0.0, 0, 0]))
        donor.donor = True
        acc = I.Atom(el="O", name="O1", resn="LIG", chain="L", resi="1", xyz=np.array([3.0, 0, 0]))
        acc.acceptor = True
        found = [i for i in I.detect([donor], [], [acc], []) if i.kind == "hydrogene"]
        self.assertEqual(len(found), 1)
        self.assertIsNone(found[0].angle)
        self.assertIn("angle non vérifié", found[0].note)

    def test_salt_bridge_and_repulsion(self):
        import numpy as np
        from lilian.dock import interactions as I
        pos = I.Atom(el="N", name="NZ", resn="LYS", chain="A", resi="10", xyz=np.array([0.0, 0, 0]))
        pos.charge = 1.0
        neg = I.Atom(el="O", name="O1", resn="LIG", chain="L", resi="1", xyz=np.array([3.5, 0, 0]))
        neg.charge = -1.0
        self.assertTrue(any(i.kind == "pont-salin" for i in I.detect([pos], [], [neg], [])))
        neg.charge = +1.0
        self.assertTrue(any(i.kind == "defavorable" for i in I.detect([pos], [], [neg], [])))

    def test_pi_stacking_parallel_and_t(self):
        import numpy as np
        from lilian.dock import interactions as I
        rec = I.Ring(center=np.zeros(3), normal=np.array([0.0, 0, 1.0]), residue="PHE80A", side="rec")
        par = I.Ring(center=np.array([0.0, 0, 3.8]), normal=np.array([0.0, 0, 1.0]), residue="LIG", side="lig")
        tsh = I.Ring(center=np.array([0.0, 0, 4.8]), normal=np.array([1.0, 0, 0.0]), residue="LIG", side="lig")
        self.assertTrue(any(i.kind == "pi-pi" for i in I.detect([], [rec], [], [par])))
        self.assertTrue(any(i.kind == "pi-pi-T" for i in I.detect([], [rec], [], [tsh])))

    def test_metal_coordination(self):
        import numpy as np
        from lilian.dock import interactions as I
        zn = I.Atom(el="ZN", name="ZN", resn="ZN", chain="A", resi="1", xyz=np.zeros(3))
        n = I.Atom(el="N", name="N3", resn="LIG", chain="L", resi="1", xyz=np.array([2.1, 0, 0]))
        n.acceptor = True
        found = I.detect([zn], [], [n], [])
        self.assertTrue(any(i.kind == "metal" for i in found))

    def test_explicit_hydrogens_still_give_a_donor(self):
        """Régression : avec des H explicites dans le fichier, RDKit renvoie GetTotalNumHs() = 0 ;
        il faut includeNeighbors=True, sinon aucun donneur du ligand n'est reconnu."""
        import tempfile
        from pathlib import Path
        from rdkit import Chem
        from rdkit.Chem import AllChem
        from lilian.dock import interactions as I
        m = Chem.AddHs(Chem.MolFromSmiles("Oc1ccccc1"))
        AllChem.EmbedMolecule(m, randomSeed=7)
        AllChem.MMFFOptimizeMolecule(m)
        f = Path(tempfile.mkdtemp()) / "phenol.sdf"
        Chem.MolToMolFile(m, str(f))
        atoms, rings, _mol = I.read_ligand(f)
        oxygens = [a for a in atoms if a.el == "O"]
        self.assertEqual(len(oxygens), 1)
        self.assertTrue(oxygens[0].donor)
        self.assertTrue(oxygens[0].hs)                    # l'hydrogène du OH est bien rattaché
        self.assertTrue(rings)

    def test_summary_is_readable(self):
        import numpy as np
        from lilian.dock import interactions as I
        res = {"interactions": [I.Interaction("hydrogene", "GLY1A", "N", "O1", 2.9, 175.0)],
               "criteria": I.Criteria()}
        self.assertIn("Liaison hydrogène", I.summary(res))



class WorkerPreamble(unittest.TestCase):
    """« failed while importing openmm : le module spécifié est introuvable » — le docking ne démarrait pas.

    Cause : depuis Python 3.8, Windows n'utilise plus le PATH pour résoudre les DLL des modules compilés. Les
    scripts de MD et de PySCF déclaraient leurs dossiers de DLL avec `os.add_dll_directory` ; celui du docking,
    non. PDBFixer importe OpenMM, donc la préparation du récepteur échouait d'emblée.
    """

    def test_every_worker_declares_its_dll_directories_and_utf8(self):
        from lilian.dock.worker_src import WORKER as DOCK
        from lilian.md.worker_src import WORKER as MD
        from lilian.qm.pyscfrun import WORKER as QM
        for name, src in (("dock", DOCK), ("md", MD), ("pyscf", QM)):
            with self.subTest(worker=name):
                self.assertIn("add_dll_directory", src)
                self.assertIn("LILIAN_DLLS", src)
                self.assertIn('reconfigure(encoding="utf-8"', src)
                compile(src, name, "exec")

    def test_the_preamble_comes_first(self):
        """Le préambule doit précéder tout import de paquet compilé, sinon il ne sert à rien."""
        from lilian.dock.worker_src import WORKER as DOCK
        self.assertLess(DOCK.index("add_dll_directory"), DOCK.index("import gzip, json"))

    def test_environment_exposes_the_dll_directories(self):
        from lilian.engines import manager
        self.assertIn("LILIAN_DLLS", manager.child_env())

    def test_external_tools_get_absolute_paths(self):
        """Meeko, Vina et smina tournent avec le dossier de la cible comme répertoire courant : un chemin relatif
        s'y résolvait une deuxième fois (« Meeko n'a pas pu préparer le récepteur » sur un fichier existant)."""
        from lilian.dock.worker_src import WORKER
        self.assertIn("work = work.resolve()", WORKER)
        self.assertIn("pdb, out_base = Path(pdb).resolve(), Path(out_base).resolve()", WORKER)

    def test_poses_export_has_fallbacks(self):
        """Sans SDF, pas de pose en 3D ni d'interactions : l'export ne doit pas dépendre d'une seule interface."""
        from lilian.dock.worker_src import WORKER
        self.assertNotIn("is_dock=True", WORKER)         # mot-clé supprimé de Meeko 0.8
        self.assertIn("obabel-poses", WORKER)
        self.assertIn("fix_bond_orders", WORKER)

    def test_metals_are_kept_by_default(self):
        from lilian.dock import run as dockrun
        self.assertEqual(dockrun.DEFAULTS["metals"], ["ALL"])
        from lilian.dock.worker_src import WORKER
        self.assertIn('if not keep_metals and opts.get("metal_site")', WORKER)

    def test_pdbfixer_failure_does_not_stop_the_docking(self):
        from lilian.dock.worker_src import WORKER
        self.assertIn("fix_fallback", WORKER)
        self.assertIn("preparation_warning", WORKER)


class DonorsNeedHydrogens(unittest.TestCase):
    """Chaque liaison hydrogène apparaissait deux fois : tout oxygène était donneur, C=O de squelette compris."""

    def test_backbone_carbonyl_is_not_a_donor_on_a_protonated_structure(self):
        import tempfile
        from pathlib import Path
        from lilian.dock import interactions as I
        pdb = ["ATOM      1  N   ALA A   1       0.000   0.000   0.000  1.00  0.00           N",
               "ATOM      2  H   ALA A   1       0.400   0.900   0.000  1.00  0.00           H",
               "ATOM      3  C   ALA A   1       2.000   0.000   0.000  1.00  0.00           C",
               "ATOM      4  O   ALA A   1       3.000   0.000   0.000  1.00  0.00           O",
               "END"]
        f = Path(tempfile.mkdtemp()) / "p.pdb"
        f.write_text("\n".join(pdb))
        atoms = I.read_receptor(f)
        by_name = {a.name: a for a in atoms}
        self.assertTrue(by_name["N"].donor, "l'azote de squelette porte un H : c'est un donneur")
        self.assertFalse(by_name["O"].donor, "le C=O de squelette n'a pas d'hydrogène : ce n'est pas un donneur")
        self.assertTrue(by_name["O"].acceptor)

if __name__ == "__main__":
    unittest.main()
