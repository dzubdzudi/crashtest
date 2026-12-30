"""Fenêtre des options de la RMN quantique (GIAO) : conformères, Boltzmann, milieu, H polaires, référence TMS."""
from typing import Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QLabel, QSpinBox, QVBoxLayout, QWidget)

from lilian.nmr import qmnmr
from lilian.qm import pyscfrun

def _tr(s):
    """Traduit une PARTIE d'un libellé composé, avant qu'il ne soit assemblé."""
    from lilian.traduction import tr_texte
    return tr_texte(str(s)) if s else s



class NmrSettingsWidget(QWidget):
    """Réglages de la RMN quantique. Utilisé tel quel par le panneau RMN et par la fenêtre d'options."""

    def __init__(self, parent=None, s: Optional[qmnmr.NmrSettings] = None, cores: int = 2, mem: int = 2,
                 charge: int = 0, mult: int = 1):
        super().__init__(parent)
        s = s or qmnmr.NmrSettings()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        intro = QLabel("Chaque option est activable. L'enchaînement complet : conformères → poids de Boltzmann → "
                       "écrans GIAO → référence TMS calculée au même niveau → δ.")
        intro.setWordWrap(True)
        v.addWidget(intro)

        f = QFormLayout()
        self.level = QComboBox()
        for i, (name, _m, _b, stars, _d3, note) in enumerate(pyscfrun.PYSCF_LEVELS):
            # Le nom et les étoiles traversent tels quels ; seule la NOTE est du français. Composer
            # d'abord et traduire ensuite ne marcherait pas : le texte entier change avec le nombre
            # d'étoiles, et aucune entrée de dictionnaire ne pourrait le suivre.
            self.level.addItem(f"{name}   {'★' * stars}{'☆' * (5 - stars)}   — {_tr(note)}", i)
        self.level.setCurrentIndex(self.level.findData(s.level_index))
        f.addRow("Niveau de théorie", self.level)
        self.model = QComboBox()
        self.model.addItems(pyscfrun.PCM_MODELS)
        self.model.setCurrentText(s.pcm_model if s.pcm_model in pyscfrun.PCM_MODELS else "C-PCM")
        self.solv = QComboBox()
        for k in pyscfrun.SOLVENTS:
            self.solv.addItem(f"{_tr(k)}  (ε = {pyscfrun.eps_of(k):g})", k)
        self.solv.setCurrentIndex(max(0, self.solv.findData(s.solvent)))
        f.addRow("Modèle de solvatation", self.model)
        f.addRow("Milieu", self.solv)
        note = QLabel("Aucun calcul dans le vide : si tu ne choisis rien, le milieu est l'<b>air</b> (ε = 1,00059). "
                      "C'est numériquement très proche de la phase gaz, mais l'état du système est alors écrit noir sur "
                      "blanc dans le compte rendu et dans le Mat & Meth.")
        note.setWordWrap(True)
        note.setTextFormat(Qt.RichText)
        f.addRow(note)
        self.charge = QSpinBox(); self.charge.setRange(-6, 6); self.charge.setValue(charge)
        self.mult = QSpinBox(); self.mult.setRange(1, 11); self.mult.setValue(max(1, mult))
        f.addRow("Charge", self.charge)
        f.addRow("Multiplicité", self.mult)
        self.cores = QSpinBox(); self.cores.setRange(1, 128); self.cores.setValue(cores)
        self.mem = QSpinBox(); self.mem.setRange(1, 256); self.mem.setValue(mem); self.mem.setSuffix(" Go")
        f.addRow("Cœurs", self.cores)
        f.addRow("Mémoire", self.mem)
        v.addLayout(f)

        # 1) conformères
        g1 = QGroupBox("1) Conformères et moyenne de Boltzmann")
        f1 = QFormLayout(g1)
        self.conf = QCheckBox("Chercher les conformères et les tester tous")
        self.conf.setChecked(s.conformers)
        self.nconf = QSpinBox(); self.nconf.setRange(1, 50); self.nconf.setValue(s.n_conf_max)
        self.cut = QDoubleSpinBox(); self.cut.setRange(0.0, 20.0); self.cut.setDecimals(1); self.cut.setValue(s.boltzmann_cut)
        self.cut.setSuffix(" %")
        self.cut.setToolTip("Les conformères dont le poids de Boltzmann est inférieur à ce seuil sont ignorés")
        self.temp = QDoubleSpinBox(); self.temp.setRange(1.0, 1000.0); self.temp.setDecimals(2); self.temp.setValue(s.temperature)
        self.temp.setSuffix(" K")
        self.opt = QCheckBox("Optimiser chaque conformère avant les écrans")
        self.opt.setChecked(s.optimize)
        f1.addRow(self.conf)
        f1.addRow("Nombre maximum de conformères", self.nconf)
        f1.addRow("Seuil de population", self.cut)
        f1.addRow("Température", self.temp)
        f1.addRow(self.opt)
        v.addWidget(g1)

        # 3) H polaires
        g3 = QGroupBox("3) Correction empirique des H polaires")
        f3 = QFormLayout(g3)
        self.polar = QCheckBox("Décaler les H échangeables (O–H, N–H, S–H)")
        self.polar.setChecked(s.polar_correction)
        self.ps: Dict[str, QDoubleSpinBox] = {}
        row = QHBoxLayout()
        for k in ("O-H", "N-H", "S-H"):
            b = QDoubleSpinBox(); b.setRange(-5.0, 5.0); b.setDecimals(2); b.setSingleStep(0.1)
            b.setValue(float(s.polar_shifts.get(k, 0.0)))
            b.setSuffix(" ppm")
            self.ps[k] = b
            row.addWidget(QLabel(k))
            row.addWidget(b)
        w = QWidget(); w.setLayout(row)
        f3.addRow(self.polar)
        f3.addRow("Décalages", w)
        warn = QLabel("Ces décalages sont des valeurs <b>choisies par défaut dans Lilian</b>, pas des paramètres publiés : "
                      "en continuum, un proton échangeable est mal décrit faute de liaison hydrogène explicite. Ajuste-les "
                      "sur tes propres composés, ou décoche la case et ajoute un solvant explicite dans ton modèle.")
        warn.setWordWrap(True)
        warn.setTextFormat(Qt.RichText)
        f3.addRow(warn)
        v.addWidget(g3)

        # 4) TMS
        g4 = QGroupBox("4) Référence et présentation")
        f4 = QFormLayout(g4)
        self.tms = QCheckBox("Calculer le TMS au même niveau (δ exploitables) — mis en cache")
        self.tms.setChecked(s.tms_reference)
        self.avg = QCheckBox("Moyenner les atomes équivalents (les 3 H d'un méthyle = un signal)")
        self.avg.setChecked(s.average_equivalent)
        f4.addRow(self.tms)
        f4.addRow(self.avg)
        # on garde une référence directe sur l'étiquette : la repêcher dans le QFormLayout était faux
        # (une ligne ajoutée avec addRow(widget) ne compte qu'un élément, pas deux) et faisait planter la fenêtre.
        self._cache_label = QLabel("")
        f4.addRow(self._cache_label)
        v.addWidget(g4)

        v.addStretch(1)

    def _refresh_cache_note(self):
        """Dit si la référence TMS de ce niveau est déjà calculée (elle ne l'est qu'une fois, puis mise en cache)."""
        if self._cache_label is None:
            return
        try:
            hit = qmnmr.cached_tms(self.values())
        except Exception:
            hit = None
        self._cache_label.setText(
            _tr("Référence TMS déjà en cache pour ce niveau et ce milieu : ")
            + (_tr("<b>oui</b> (σC %.2f ppm, σH %.2f ppm, calculée le %s)")
               % (hit["C"], hit["H"], hit.get("date", "?")) if hit
               else _tr("<b>non</b> — elle sera calculée une seule fois, puis réutilisée")))
        self._cache_label.setTextFormat(Qt.RichText)
        self._cache_label.setWordWrap(True)

    def values(self) -> qmnmr.NmrSettings:
        return qmnmr.NmrSettings(
            level_index=self.level.currentData(), pcm_model=self.model.currentText(),
            solvent=self.solv.currentData(), charge=self.charge.value(), multiplicity=self.mult.value(),
            threads=self.cores.value(), memory_gb=self.mem.value(),
            conformers=self.conf.isChecked(), n_conf_max=self.nconf.value(), boltzmann_cut=self.cut.value(),
            temperature=self.temp.value(), optimize=self.opt.isChecked(),
            polar_correction=self.polar.isChecked(),
            polar_shifts={k: b.value() for k, b in self.ps.items()},
            tms_reference=self.tms.isChecked(), average_equivalent=self.avg.isChecked())


class QmNmrDialog(QDialog):
    """Fenêtre d'options, conservée : elle embarque le même widget de réglages que le panneau RMN."""

    def __init__(self, parent, s: Optional[qmnmr.NmrSettings] = None, cores: int = 2, mem: int = 2,
                 charge: int = 0, mult: int = 1):
        super().__init__(parent)
        self.setWindowTitle("RMN quantique (GIAO) — options")
        self.resize(640, 680)
        v = QVBoxLayout(self)
        from PySide6.QtWidgets import QScrollArea
        area = QScrollArea()
        area.setWidgetResizable(True)
        self.body = NmrSettingsWidget(self, s, cores, mem, charge, mult)
        area.setWidget(self.body)
        v.addWidget(area, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def values(self) -> qmnmr.NmrSettings:
        return self.body.values()
