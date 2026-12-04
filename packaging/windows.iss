[Setup]
AppId=ai.imaginy.preview
AppName=Imaginy 3D Preview
AppVersion=1.0
DefaultDirName={localappdata}\Programs\Imaginy 3D Preview
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
Compression=lzma2
SolidCompression=yes
OutputDir=..\artifacts
OutputBaseFilename=imaginy-3d-preview-windows-x64-setup
UninstallDisplayIcon={app}\Imaginy 3D Preview.exe

[Files]
Source: "..\dist\Imaginy 3D Preview\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userprograms}\Imaginy 3D Preview"; Filename: "{app}\Imaginy 3D Preview.exe"
