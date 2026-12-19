; Inno Setup : crée Lilian-Setup.exe (double-clic, suivant, suivant).
; Tous les moteurs sont inclus : xtb, PySCF, AutoDock Vina, smina, Open Babel, Meeko, PDBFixer, OpenMM, OpenFF, MDTraj.
[Setup]
AppName=Lilian
AppVersion=0.33.0
AppPublisher=Lilian Rouillé
DefaultDirName={autopf}\Lilian
DefaultGroupName=Lilian
OutputDir=installer
OutputBaseFilename=Lilian-Setup
SetupIconFile=assets\lilian.ico
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/max
SolidCompression=yes
LZMAUseSeparateProcess=yes
DiskSpanning=no
[Files]
Source: "dist\Lilian\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Lilian"; Filename: "{app}\Lilian.exe"
Name: "{autodesktop}\Lilian"; Filename: "{app}\Lilian.exe"
[Run]
Filename: "{app}\Lilian.exe"; Description: "Lancer Lilian"; Flags: nowait postinstall skipifsilent
