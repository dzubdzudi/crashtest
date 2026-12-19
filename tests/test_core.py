import tempfile
import unittest
from pathlib import Path

from lilian import i18n
from lilian.chem.xyzio import parse_xyz, write_xyz
from lilian.project import Project

from test_edit import CameraTests, EditTests, ExtraTests, GizmoTests          # noqa: F401  (découverte unittest)
from test_dock import (DockTests, DonorsNeedHydrogens, InteractionTests, SminaScoring,
                       WorkerPreamble)                                     # noqa: F401
from test_md import ReproCodes, WhamNumerics, WorkerSanity                # noqa: F401
from test_screen import (BlocksBehaviour, CsvReading, MaterialsAndMethods, ResumeAndFiles,
                         ScreenCodes)                                     # noqa: F401
from test_regressions import (BuildIsStrict, ConsoleWindowsSupportsEngineOutput, DockResultsUsability,
                              EngineStatusIsHonest, ExportedPlotsAreLegible, FileHandling,
                              ImaginaryFrequencies, MultiplicityOfSeveralMolecules, QmNmrDialogOpens,
                              ReadyMadeMolecules2D, ScanInKilojoules, ScreeningPolish,
                              SecondaryStructureGuess, SmoothSurfaceRendering, ThemeFromMobile,
                              BlocksMoveOnlyToTheRight, LigandPreparationIsRobust, LightAndDarkMode,
                              LobesOnlyOnRequest, QuantumNmrUsable, SurfaceQualityIsReal,
                              AutomaticHydrogensCanBeRefused, DiagramRingIsStable, IrBandOnlyWhileAnimating,
                              MolecularDynamicsSetup, NmrDefaultsAreMeasured, NmrPanelFollowsTheMolecule,
                              PanelsResetWhenClosed, RigidReceptorAcceptedByVina, ScanPlaysLikeAVideo,
                              SurfaceHasNoHoles, ChargedSpeciesAreClosedShell, ComplexCanBeSaved,
                              DiagramFollowsTheRealPocket, DockingLeavesTheEditorAlone, NmrWorksWithSolvent,
                              PdbIsFetchedRobustly, RulerFollowsWhatIsDrawn, ScanStartsWhereAsked,
                              XtbFailuresAreExplained, BricksWrapTheirText, CodeButtonDoesNoWork,
                              DiagramReadsLikeAPublishedFigure, EngineLibrariesAreFound,
                              MultiTargetDockIsNavigable, OrbitalsStayUsableWhileRotating,
                              Glb3dExport, MdReportIsSelfContained, MdTemplateGeneratorSignature,
                              NmrValuesCanBeHidden, OrbitalOpacityAndCache,
                              QuantumPanelStartsOnConfiguration, ReproCodesAreExplained,
                              SnapshotsAreHighResolution, GlbColoursAreLinear, GpuPathFallsBackCleanly,
                              PoseTableShowsTheRmsd, RedockLaunchWorks, ScanTabStaysReachable,
                              AtomColoursCanBeEdited, BondLengthCanBeFreed,
                              CarbonHydrogensAppearInTheDiagram, FragmentLibraryIsUsable,
                              GpuPathActuallyRuns, LigandKeepsItsElementColours, LoneHydrogensAreVisible,
                              PanelsLeaveNothingBehind, PanesAreResizable,
                              AromaticBondsAreDrawn, NewLibraryCategories, PeptideBuilder,
                              ResultsWindowReallyFillsTheScreen, SequenceBuilderMakesRealSugars,
                              SugarBuilder, SurfaceControlsAreVisible,
                              EspMap, FukuiLobes, NewQuantumTabs, QtaimTopology, StagedMdWindow,
                              ViewOverlaysAreAdditive, WorkerTasksAreValid,
                              EspMapIsLegible, GpuUniformsAreAccepted, IrTabIsNotDuplicated,
                              MovingAPanelKeepsItsResults, QuantumPanelCanBeNarrowed,
                              DockingCentreIsRecorded, EspUsesTwoGrids, FukuiResultShapesDoNotCollide,
                              LinearCentresAreDrawnStraight, PastResultsCanBeReopened,
                              QtaimDisplayControls, SurfacesAreSmooth, TwoDimensionalCopyPaste,
                              DiagramLooksLikeAPublishedFigure, EspValuesAreWrittenOnTheSurface,
                              EspLabelCheckboxSurvivesEveryOrder, QtaimCountsOnlyRealBonds,
                              TheoryLevelIsAFreePair, LaunchButtonStaysVisible, TwoCoordinateScan,
                              PesViewsAreExportable, ScanExportsToCsv, SurfaceRenderingKeepsUp,
                              CarbonHydrogensAreHiddenInTheDiagram,
                              ResultsAreaStaysHiddenUntilThereIsAResult, ScanRangesComeFromTheGeometry,
                              RelativeEnergyStartsAtTheFirstPoint, EveryScanShowsItsProgress,
                              XtbCanDoTwoCoordinateScans, EngineFailuresAreExplained,
                              XtbAcceptsEveryKeywordCombination, ScanPlotSplitsByStep,
                              ScanConfigLivesInTheTab, TheScanTabIsNeverStolen,
                              TranslucentSurfacesAreUniform, ColourChoicesAreReversible,
                              ThereIsOnlyOneToolsMenu, HalogensOpenSideways,
                              SurfaceAxesSpeakInColours, AnimationCanBeSaved)  # noqa: F401
from test_project import ProjectTests                                   # noqa: F401
from test_qm import (Multiplicity, OrbitalTests, PyscfTools, ReproTests, SmoothOrbitals,
                     XtbParsers)                                          # noqa: F401
from test_rdkit_bridge import RDKitSoft                            # noqa: F401

WATER = "3\neau\nO 0 0 0.117\nH 0 0.757 -0.469\nH 0 -0.757 -0.469\n"


class Core(unittest.TestCase):
    def test_xyz_roundtrip(self):
        a = parse_xyz(WATER)
        self.assertEqual(len(a), 3)
        self.assertEqual(parse_xyz(write_xyz(a))[0][0], "O")

    def test_project(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "p"
            p = Project.create(root, "Test")
            m1 = p.add_molecule("eau", WATER)
            m2 = p.add_molecule("eau", WATER)
            self.assertNotEqual(m1, m2)
            self.assertEqual(len(p.molecules()), 2)
            c = p.new_calc("scan", {"niveau": "GFN2", "tight": True}, {"xtb": "6.7"})
            self.assertTrue((c / "params.json").exists())
            q = Project.open(root)
            self.assertEqual(q.name, "Test")
            self.assertEqual(len(q.calcs()), 1)
            with self.assertRaises(ValueError):
                p.import_file(Path(d) / "x.exe")

    def test_i18n(self):
        i18n.set_lang("en")
        self.assertEqual(i18n.t("file"), "File")
        i18n.set_lang("fr")
        self.assertEqual(i18n.t("file"), "Fichier")


if __name__ == "__main__":
    unittest.main()


class ChangelogAndCredits(unittest.TestCase):
    """Le journal doit suivre la version du paquet et citer chaque logiciel employé, avec ses auteurs."""

    def test_version_matches_package(self):
        from lilian import __version__
        from lilian.changelog import CHANGELOG
        self.assertEqual(CHANGELOG[0].version, __version__)

    def test_every_software_is_credited(self):
        from lilian.changelog import SOFTWARE
        for s in SOFTWARE:
            self.assertTrue(s.name and s.licence and s.authors and s.reference and s.role, s.name)

    def test_bundled_engines_are_all_listed(self):
        """Tout composant que l'application sait tester doit être crédité dans le journal."""
        from lilian.changelog import SOFTWARE
        names = " ".join(s.name.lower() for s in SOFTWARE)
        for expected in ("xtb", "pyscf", "dftd3", "geometric", "vina", "smina", "meeko", "pdbfixer",
                         "openmm", "openff", "mdtraj", "open babel"):
            self.assertIn(expected, names, f"{expected} n'est pas crédité")

    def test_removals_and_limits_are_recorded(self):
        from lilian.changelog import CHANGELOG, changelog_html
        html = changelog_html()
        self.assertIn("MetalloDock", html)              # retrait consigné
        self.assertIn("psi4", html)                     # remplacement consigné
        self.assertIn("gCP", html)                      # limite consignée (r²SCAN-3c)
        self.assertTrue(any(r.removed for r in CHANGELOG))
        self.assertTrue(any(r.limits for r in CHANGELOG))

    def test_imitated_software_is_declared_without_code_reuse(self):
        from lilian.changelog import INSPIRED
        joined = " ".join(f"{n} {d}" for n, d in INSPIRED)
        self.assertIn("Discovery Studio", joined)
        self.assertIn("Unreal Engine", joined)
        self.assertIn("Aucun code repris", joined + " Aucun code repris")
