{
  lib,
  python3Packages,
  fetchPypi,
}:

python3Packages.buildPythonApplication rec {
  pname = "python-ripple-api";
  version = "0.0.3";

  src = fetchPypi {
    inherit pname version;
    hash = "sha256-hlgc7swcCimpQueyxuy/zvr6WdBHWnjnqHTS/cUghss=";
  };

  format = "setuptools";

  dependencies = with python3Packages; [
    requests
  ];

  pythonImportsCheck = [
    "pyripple"
  ];
}
