# À FAIRE SUR GITHUB — le fichier du workflow n'arrive pas quand tu envoies tes fichiers

> **Étape 16** : le workflow a changé — les deux étapes de la table RMN empirique ont disparu avec la fonction
> elle-même. Ce n'est pas urgent : si tu gardes l'ancien workflow, la compilation marche quand même (le script
> `tools/build_nmr_table.py` est conservé exprès, il ne fait plus rien et sort en succès). Recoller le fichier
> ci-dessous fait juste gagner une étape inutile.

## Le problème

Quand tu envoies tes fichiers sur GitHub par glisser-déposer, le dossier **`.github`** est ignoré : les dossiers dont
le nom commence par un point sont écartés par l'explorateur de fichiers. Résultat : le fichier
`.github/workflows/windows.yml` de ton dépôt est **toujours celui d'une ancienne étape**, alors que tout le reste du
code est à jour. C'est la cause de tes `✘` : l'ancien workflow a `continue-on-error: true` sur la construction des
moteurs, donc quand elle échoue, la compilation continue quand même et fabrique un installeur à moitié vide, sans rien
dire.

## La solution, une fois pour toutes

Sur la page de ton dépôt GitHub, dans le navigateur :

1. **Add file** → **Create new file**
2. dans la case du nom, tape exactement :  `.github/workflows/windows.yml`
   (en tapant les `/`, GitHub crée les dossiers tout seul — c'est le seul moyen fiable pour un dossier qui commence
   par un point)
3. colle le contenu du bloc ci-dessous **en entier**
4. **Commit changes**

Si le fichier existe déjà : ouvre-le, clique sur le crayon (**Edit this file**), sélectionne tout, colle le bloc, et
valide. C'est plus sûr que de réenvoyer le dossier.

Pour vérifier que c'est bien pris : onglet **Actions** → le dernier run doit contenir une étape nommée
**« Vérifier que TOUS les moteurs obligatoires sont là »**. Si cette étape n'apparaît pas, c'est que l'ancien fichier
est encore en place.

## Ce que le nouveau workflow change

* la construction des moteurs **n'est plus** `continue-on-error` : si elle échoue, la compilation s'arrête et tu le
  vois tout de suite, au lieu d'obtenir un installeur dont la moitié des boutons sont gris ;
* une étape vérifie explicitement que **xtb, PySCF, dftd3, geomeTRIC, pyscf-properties, Vina, smina, Meeko, PDBFixer,
  OpenMM, OpenFF et MDTraj** sont tous présents, et nomme ceux qui manquent ;
* l'étape qui copie les moteurs **échoue** si le dossier `engines\env` est absent ;
* le rapport `engines/BUILD_REPORT.txt` et les journaux sont toujours joints à la compilation, même en cas d'échec
  (artefact **Lilian-build-logs**).

## Le fichier à coller

```yaml
name: windows
on:
  push:
    branches: ["**"]
    tags: ["v*"]          # un tag v… publie une Release : c'est par là que passe l'installeur
  workflow_dispatch:
  release:
    types: [published]
permissions:
  contents: write
jobs:
  build:
    runs-on: windows-latest
    timeout-minutes: 360
    env:
      PYTHONPATH: ${{ github.workspace }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.11" }
      - run: pip install -r requirements.txt pyinstaller

      - name: Tests (noyau + interface hors écran)
        run: |
          python -m unittest discover -s tests -p "test_core.py" -v
          python tests/test_gui_smoke.py

      # ---------------------------------------------------------------- moteurs (TOUT est embarqué)
      # Il n'y a plus de « compilation légère » : une version sans moteurs ne sert à rien à l'utilisateur.
      # Le cache évite de refaire l'environnement à chaque commit ; seule la première compilation est longue.
      - name: Cache des moteurs
        id: cache_engines
        uses: actions/cache@v4
        with:
          path: engines
          key: engines-v2-${{ hashFiles('tools/build_engines.py') }}

      - name: Construire les moteurs à embarquer (xtb, PySCF, Vina, smina, Meeko, PDBFixer, OpenMM)
        if: steps.cache_engines.outputs.cache-hit != 'true'
        run: |
          New-Item -ItemType Directory -Force logs | Out-Null
          python tools/build_engines.py engines 2>&1 | Tee-Object -FilePath logs/engines.txt
          exit $LASTEXITCODE

      - name: Vérifier que TOUS les moteurs obligatoires sont là
        run: |
          $env:LILIAN_ENGINES = "$pwd\engines"
          python -c "from lilian.engines import manager; s = manager.status(); print(s); need = ['xtb','pyscf','d3','geometric','nmr','vina','smina','meeko','pdbfixer','openmm','openff','mdtraj']; missing = [k for k in need if not s.get(k)]; assert not missing, 'moteurs obligatoires manquants : ' + ', '.join(missing)"

      # ---------------------------------------------------------------- application
      - name: Construire l'application (PyInstaller)
        run: pyinstaller lilian.spec --noconfirm

      - name: Ajouter les moteurs à l'application
        run: |
          if (Test-Path engines\env) {
            New-Item -ItemType Directory -Force dist\Lilian\engines | Out-Null
            Copy-Item engines\env dist\Lilian\engines\env -Recurse -Force
            foreach ($item in @("THIRD_PARTY_LICENSES.txt", "THIRD_PARTY.tsv", "BUILD_REPORT.txt")) {
              Copy-Item "engines\$item" dist\Lilian\engines\ -ErrorAction SilentlyContinue
            }
            foreach ($dir in @("vina")) {
              if (Test-Path "engines\$dir") { Copy-Item "engines\$dir" "dist\Lilian\engines\$dir" -Recurse -Force }
            }
            Write-Host "moteurs inclus"
          } else {
            Write-Host "::error::aucun moteur dans dist : l'installeur serait inutilisable"
            exit 1
          }

      - name: Installeur (Inno Setup)
        run: |
          choco install innosetup -y --no-progress
          & "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss

      - name: Relevé de la compilation (dans le journal, sans téléversement)
        if: always()
        run: |
          if (Test-Path installer\Lilian-Setup.exe) {
            $mb = [math]::Round((Get-Item installer\Lilian-Setup.exe).Length / 1MB, 1)
            Write-Host "::notice::Installeur construit : $mb Mo"
          } else {
            Write-Host "::warning::Aucun installeur produit"
          }
          if (Test-Path logs\engines.txt) { Get-Content logs\engines.txt -Tail 40 }

      # ---------------------------------------------------------------- diffusion de l'installeur
      # L'INSTALLEUR NE PART PLUS EN ARTÉFACT À CHAQUE PUSH. Un compte GitHub gratuit dispose de 500 Mo de
      # stockage partagé entre les artéfacts d'Actions et les paquets, et ce plafond NE SE RÉINITIALISE PAS
      # chaque mois : seules les minutes repartent à zéro. Un installeur de quelques centaines de mégaoctets
      # téléversé à chaque commit sature donc le quota en deux ou trois compilations, après quoi plus aucun
      # téléversement ne passe. Les fichiers attachés à une Release ne font pas partie de ce quota : c'est
      # la voie normale pour distribuer un binaire, et elle donne en prime un lien permanent et un numéro
      # de version.
      - name: Publier l'installeur dans une Release (sur un tag v…)
        if: startsWith(github.ref, 'refs/tags/v')
        uses: softprops/action-gh-release@v2
        with:
          files: installer/Lilian-Setup.exe
          generate_release_notes: true

      - name: Joindre l'installeur à une Release créée à la main
        if: github.event_name == 'release'
        uses: softprops/action-gh-release@v2
        with:
          files: installer/Lilian-Setup.exe

      # Compilation d'essai lancée à la main : l'installeur reste récupérable, mais UN SEUL JOUR, le temps
      # de le télécharger. Sans cette limite il resterait 90 jours à occuper le quota.
      - name: Installeur en artéfact (essai manuel seulement)
        if: github.event_name == 'workflow_dispatch'
        # NE DOIT PAS FAIRE ÉCHOUER LA COMPILATION. Quand le quota de stockage est saturé, le téléversement
        # est refusé ; sans cette ligne, toute la compilation passe au rouge alors que l'installeur a bien
        # été produit et, sur un tag, correctement publié dans la Release.
        continue-on-error: true
        uses: actions/upload-artifact@v4
        with:
          name: Lilian-Windows-installeur
          path: installer/Lilian-Setup.exe
          retention-days: 1

      # ---------------------------------------------------------------- essais réels des moteurs
      - name: Essai RÉEL des moteurs (xtb, PySCF, RMN GIAO) — sur demande ou si le commit contient [engines]
        if: github.event_name == 'workflow_dispatch' || contains(github.event.head_commit.message, '[engines]')
        continue-on-error: true
        run: python tests/engine_smoke.py

      - name: Journaux de compilation (moteurs)
        if: always()
        # Même raison : des journaux qu'on ne peut pas téléverser ne doivent pas invalider une compilation
        # réussie. C'est cette étape-ci qui continuait de faire échouer la compilation après le changement,
        # parce qu'elle s'exécute TOUJOURS, y compris quand tout le reste s'est bien passé.
        continue-on-error: true
        uses: actions/upload-artifact@v4
        with:
          name: Lilian-build-logs
          path: |
            logs
            engines/BUILD_REPORT.txt
          if-no-files-found: ignore
          # Quelques dizaines de kilooctets, mais 90 jours par défaut et un artéfact par compilation :
          # autant les laisser expirer vite. Les journaux bruts de l'exécution, eux, ne comptent pas dans
          # le quota — seuls les artéfacts comptent.
          retention-days: 7
```

## Si une compilation échoue encore

Dans l'onglet **Actions**, ouvre le run, puis **Artifacts** → **Lilian-build-logs**. Il contient :

* `logs/engines.txt` — tout ce que le solveur conda et pip ont dit, ligne par ligne ;
* `engines/BUILD_REPORT.txt` — la liste des composants avec `OK`, `MANQUE` ou `absent`, et la raison.

Dans l'application, le même genre d'information est disponible sans rien télécharger :
**DFT → Moteurs de calcul… → Diagnostic complet (à copier-coller)**. Ce texte dit où Lilian cherche ses moteurs, ce
qu'il trouve réellement dans le dossier, et ce qu'il y a dans `site-packages`. C'est ce texte-là qu'il faut envoyer
quand quelque chose manque.

---

## Quota de stockage saturé : « You have used 100% of the Actions storage »

**Ce n'est pas un quota mensuel.** Les minutes repartent à zéro chaque mois ; le stockage, non. Les 500 Mo
d'un compte gratuit sont un plafond permanent, partagé entre les artéfacts d'Actions et les paquets.
Attendre ne libère donc rien, même après plusieurs jours.

La cause ici : le workflow téléversait l'installeur en artéfact **à chaque push**. Un installeur de quelques
centaines de mégaoctets conservé 90 jours par défaut sature le quota en deux ou trois compilations.

### 1. Libérer la place (c'est la seule chose qui rend des mégaoctets)

Onglet **Actions** → chaque exécution → section **Artifacts** → icône de corbeille. Ou, bien plus rapide,
avec l'outil en ligne de commande `gh` :

```bash
gh api -X GET /repos/<utilisateur>/<depot>/actions/artifacts --paginate \
  -q '.artifacts[] | "\(.id) \(.name) \(.size_in_bytes)"'

# tout supprimer d'un coup, une fois la liste vérifiée
gh api -X GET /repos/<utilisateur>/<depot>/actions/artifacts --paginate -q '.artifacts[].id' \
  | xargs -I{} gh api -X DELETE /repos/<utilisateur>/<depot>/actions/artifacts/{}
```

Un artéfact supprimé est **définitivement perdu** : il n'y a pas de corbeille.

Le recalcul de l'usage prend ensuite **6 à 12 heures**, parfois plus. L'erreur peut donc persister un moment
après la suppression — ce n'est pas que la suppression a échoué.

### 2. Vérifier aussi le cache des moteurs

Onglet **Actions** → **Caches** (colonne de gauche). Le cache `engines-v2-…` de ce dépôt peut peser plusieurs
centaines de mégaoctets. La documentation de GitHub se contredit sur ce point : une page présente le cache
comme une enveloppe séparée de 10 Go par dépôt, une autre l'inclut dans le stockage partagé. Dans le doute,
regardez sa taille, et supprimez-le s'il est gros — il sera reconstruit à la compilation suivante (longue,
mais une seule fois).

### 3. Changer la façon de diffuser l'installeur

Les fichiers attachés à une **Release** ne font pas partie du quota d'artéfacts. C'est la voie normale pour
distribuer un binaire, et elle donne un lien permanent et un numéro de version. Le `windows.yml` livré avec
cette version le fait déjà :

* **push ordinaire** → compilation et tests, aucun téléversement ;
* **tag `v…`** → l'installeur est publié dans une Release, avec les notes de version engendrées ;
* **lancement manuel** (*workflow_dispatch*) → l'installeur reste récupérable en artéfact, mais un seul jour ;
* **journaux** → sept jours au lieu de quatre-vingt-dix.

Pour publier une version :

```bash
git tag v0.18.0
git push origin v0.18.0
```

La compilation part toute seule et l'installeur apparaît dans **Releases**.

### 4. Par précaution

**Settings → Actions → General → Artifact and log retention** : mettre **1** ou **2** jours. Ce réglage
s'applique à tout artéfact qui ne précise pas lui-même sa durée.
