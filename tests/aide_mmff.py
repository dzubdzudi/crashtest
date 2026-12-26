"""Moteur MMFF94 à la place de xtb : vraies énergies, vrais gradients, sans binaire externe."""
import numpy as np
from rdkit import Chem
from rdkit.Chem import AllChem
HK, BOHR = 627.509474, 0.52917721092


def moteur_mmff(reference):
    """Fabrique un moteur geomeTRIC qui calcule avec MMFF94 sur la molécule de référence."""
    from geometric.engine import Engine

    class _M(Engine):
        def __init__(self, mol):
            super().__init__(mol)
            self.appels = 0

        def calc_new(self, coords, dirname):
            self.appels += 1
            xyz = np.asarray(coords, float).reshape(-1, 3) * BOHR
            m = Chem.Mol(reference)
            c = m.GetConformer()
            for i, p in enumerate(xyz):
                c.SetAtomPosition(i, [float(p[0]), float(p[1]), float(p[2])])
            ff = AllChem.MMFFGetMoleculeForceField(m, AllChem.MMFFGetMoleculeProperties(m))
            return {"energy": ff.CalcEnergy() / HK,
                    "gradient": (np.array(ff.CalcGrad()).reshape(-1, 3) / HK * BOHR).ravel()}
    return _M
