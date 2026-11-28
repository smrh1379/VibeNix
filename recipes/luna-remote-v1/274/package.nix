{
  lib,
  python3Packages,
  fetchFromGitHub,
  git,
}:

python3Packages.buildPythonApplication rec {
  pname = "raspyrfm-client";
  version = "1.2.8";

  src = fetchFromGitHub {
    owner = "markusressel";
    repo = "raspyrfm-client";
    tag = "v${version}";
    hash = "sha256-WiL69bb4h8xVdMYxAVU0NHEfTWyW2NVR86zigsr5dmk=";
  };

  pyproject = true;

  build-system = with python3Packages; [
    setuptools
  ];

  nativeBuildInputs = [ git ];

  # Match setup.py's expected beta branch so its computed version is valid.
  postPatch = ''
    git init
    git config user.email nix@example.invalid
    git config user.name Nix
    git add .
    git commit -m "Source snapshot"
    git checkout -b beta
  '';

  dependencies = with python3Packages; [
  ];

  pythonImportsCheck = [
  ];
}
