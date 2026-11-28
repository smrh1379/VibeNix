{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

let
  pname = "pytest-gitconfig";
  version = "0.8.0";
  src = fetchFromGitHub {
    owner = "noirbizarre";
    repo = "pytest-gitconfig";
    rev = version;
    sha256 = "sha256-5DfG74mEvsWHH2xPyG1mNcWp9/DgpveLbaSEOoRzD+g=";
  };
in

python3Packages.buildPythonPackage rec {
  inherit pname version src;

  nativeBuildInputs = [ (python3Packages."pdm-backend") ];

  propagatedBuildInputs = with python3Packages; [ pytest ];

  doCheck = false;

  pyproject = true;
  # Do not override the build-system; rely on the project's pyproject.toml (pdm.backend)
}
