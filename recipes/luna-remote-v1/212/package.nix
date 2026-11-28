{
  lib,
  python3Packages,
  fetchFromGitHub,
}:

python3Packages.buildPythonApplication rec {
  pname = "lzfse";
  version = "0.4.2";

  src = fetchFromGitHub {
    owner = "m1stadev";
    repo = "lzfse";
    tag = "v${version}";
    fetchSubmodules = true;
    hash = "sha256-ER+Hr/WrGCB0uYwsSgB4U8sCPeZ4JlOHoeb5YEGUFFM=";
  };

  pyproject = true;
  build-system = with python3Packages; [ setuptools ];

  dependencies = with python3Packages; [
  ];

  pythonImportsCheck = [
    "lzfse"
  ];
}
