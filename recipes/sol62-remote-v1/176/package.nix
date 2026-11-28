{ python3Packages }:

python3Packages.buildPythonPackage rec {
  pname = "python-ripple-api";
  version = "0.0.3";

  src = python3Packages.fetchPypi {
    inherit pname version;
    hash = "sha256-hlgc7swcCimpQueyxuy/zvr6WdBHWnjnqHTS/cUghss=";
  };

  pyproject = true;
  build-system = with python3Packages; [ setuptools ];

  dependencies = with python3Packages; [ requests ];

  pythonImportsCheck = [ "pyripple" ];
}
